# Databricks notebook source
# MAGIC %md
# MAGIC # Gold: ratios, peer ranking and data quality checks

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "filingiq")
db = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('schema')}"

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {db}.gold_annual_ratios AS
WITH wide AS (
  SELECT cik, fy,
    CAST(MAX(CASE WHEN concept = 'revenue' THEN value END) AS DOUBLE)           AS revenue,
    CAST(MAX(CASE WHEN concept = 'net_income' THEN value END) AS DOUBLE)        AS net_income,
    CAST(MAX(CASE WHEN concept = 'total_liabilities' THEN value END) AS DOUBLE) AS liabilities,
    CAST(MAX(CASE WHEN concept = 'equity' THEN value END) AS DOUBLE)            AS equity
  FROM {db}.silver_financial_facts
  GROUP BY cik, fy
),
with_prev AS (
  SELECT *,
    LAG(revenue) OVER (PARTITION BY cik ORDER BY fy) AS prev_revenue,
    LAG(fy)      OVER (PARTITION BY cik ORDER BY fy) AS prev_fy
  FROM wide
)
SELECT cik, fy,
  net_income / NULLIF(revenue, 0)  AS net_margin,
  CASE WHEN equity > 0 THEN liabilities / equity END AS debt_to_equity,
  CASE WHEN prev_fy = fy - 1 THEN (revenue - prev_revenue) / NULLIF(prev_revenue, 0) END AS revenue_growth
FROM with_prev
WHERE prev_fy IS NOT NULL
""")

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {db}.gold_peer_comparison AS
WITH latest AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY cik ORDER BY fy DESC) AS rn FROM {db}.gold_annual_ratios
)
SELECT c.name, l.cik, l.fy, l.net_margin, l.debt_to_equity, l.revenue_growth,
  RANK() OVER (ORDER BY l.net_margin DESC NULLS LAST)     AS net_margin_rank,
  RANK() OVER (ORDER BY l.revenue_growth DESC NULLS LAST) AS growth_rank,
  RANK() OVER (ORDER BY l.debt_to_equity ASC NULLS LAST)  AS leverage_rank
FROM latest l JOIN {db}.silver_companies c USING (cik)
WHERE l.rn = 1
""")

# COMMAND ----------

checks = spark.sql(f"""
WITH duplicates AS (
  SELECT cik, concept, fy FROM {db}.silver_financial_facts GROUP BY cik, concept, fy HAVING COUNT(*) > 1
),
balance AS (
  SELECT ABS(a.value - (l.value + e.value)) <= 0.01 * a.value AS ok
  FROM {db}.silver_financial_facts a
  JOIN {db}.silver_financial_facts l ON l.cik = a.cik AND l.fy = a.fy AND l.concept = 'total_liabilities'
  JOIN {db}.silver_financial_facts e ON e.cik = a.cik AND e.fy = a.fy AND e.concept = 'equity'
  WHERE a.concept = 'total_assets' AND l.source_tag NOT LIKE 'derived%'
),
years AS (SELECT cik, COUNT(*) AS n FROM {db}.gold_annual_ratios GROUP BY cik),
sections AS (
  SELECT (SELECT COUNT(*) FROM {db}.silver_filing_sections) AS found,
         (SELECT 2 * COUNT(*) FROM {db}.bronze_filings) AS expected
)
SELECT 'no_duplicate_facts' AS check_name, COUNT(*) = 0 AS passed, CONCAT('duplicates: ', COUNT(*)) AS details
FROM duplicates
UNION ALL
SELECT 'units_are_usd', COUNT(*) = 0, CONCAT('other units: ', COUNT(*))
FROM {db}.silver_financial_facts WHERE unit <> 'USD'
UNION ALL
SELECT 'balance_sheet_identity', AVG(CASE WHEN ok THEN 1.0 ELSE 0.0 END) >= 0.9,
       CONCAT(ROUND(100 * AVG(CASE WHEN ok THEN 1.0 ELSE 0.0 END), 1), '% within 1%') FROM balance
UNION ALL
SELECT 'five_years_of_ratios', MIN(n) >= 5, CONCAT('fewest years: ', MIN(n)) FROM years
UNION ALL
SELECT 'revenue_positive', COUNT(*) = 0, CONCAT('bad rows: ', COUNT(*))
FROM {db}.silver_financial_facts WHERE concept = 'revenue' AND value <= 0
UNION ALL
SELECT 'filing_sections_complete', found = expected, CONCAT(found, ' of ', expected, ' sections') FROM sections
""")
checks.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{db}.gold_quality_checks")
display(spark.table(f"{db}.gold_quality_checks"))
display(spark.table(f"{db}.gold_peer_comparison").orderBy("net_margin_rank"))

failed = [r.check_name for r in spark.table(f"{db}.gold_quality_checks").collect() if not r.passed]
assert not failed, f"Quality checks failed: {failed}"
