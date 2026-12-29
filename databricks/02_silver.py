# Databricks notebook source
# MAGIC %md
# MAGIC # Silver: one clean row per company, concept and fiscal year
# MAGIC Same rules as `pipelines/silver.py`: 10-K yearly values in USD, SEC tags in priority order,
# MAGIC the latest filing wins, and missing liabilities are calculated with the source recorded.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "filingiq")
db = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('schema')}"

# COMMAND ----------

from pyspark.sql import Window
from pyspark.sql import functions as F

YEARS_TO_KEEP = 6
EQUITY = "StockholdersEquity"
EQUITY_TOTAL = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"

# concept -> SEC tags, best first
CONCEPT_MAP = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "equity": [EQUITY, EQUITY_TOTAL],
    "operating_cash_flow": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ],
    # Helpers, used only to calculate liabilities
    "_total_l_and_e": ["LiabilitiesAndStockholdersEquity"],
    "_equity_total": [EQUITY_TOTAL, EQUITY],
}
FLOW_CONCEPTS = ["revenue", "net_income", "operating_cash_flow"]

mapping = spark.createDataFrame(
    [(c, t, p) for c, tags in CONCEPT_MAP.items() for p, t in enumerate(tags)],
    "concept string, tag string, priority int",
)

# COMMAND ----------

fact = "struct<`start`:string,`end`:string,val:decimal(38,4),accn:string,fp:string,form:string,filed:string>"
json_schema = (
    "struct<entityName:string,facts:struct<`us-gaap`:map<string,struct<units:map<string,array<"
    + fact + ">>>>>>"
)

parsed = spark.table(f"{db}.bronze_companyfacts").select(
    "cik", F.from_json("raw_json", json_schema).alias("j")
)
companies = parsed.select("cik", F.col("j.entityName").alias("name"))

yearly = (
    parsed.select("cik", F.explode(F.col("j.facts").getField("us-gaap")).alias("tag", "body"))
    .join(F.broadcast(mapping), "tag")
    .select("cik", "concept", "tag", "priority", F.explode(F.col("body.units")["USD"]).alias("f"))
    .select("cik", "concept", "tag", "priority", "f.*")
    .where("form = '10-K' AND fp = 'FY'")
    .withColumn("days", F.datediff(F.to_date("end"), F.to_date("start")))
    .where(~F.col("concept").isin(FLOW_CONCEPTS) | F.col("days").between(350, 380))
    .withColumn("fy", F.year(F.to_date("end")))
)

# Best tag first, then the most recent filing (a restated value replaces the old one)
best = Window.partitionBy("cik", "concept", "fy").orderBy("priority", F.desc("filed"))
picked = yearly.withColumn("rn", F.row_number().over(best)).where("rn = 1").select(
    "cik", "concept", "fy", F.col("val").alias("value"), "form", F.to_date("filed").alias("filed"),
    F.col("accn").alias("accession_number"), F.col("tag").alias("source_tag"),
)

# COMMAND ----------

# Companies that never report total liabilities: liabilities = (liabilities + equity) - equity
reported = picked.where("concept = 'total_liabilities'").select("cik").distinct()
equity_total = picked.where("concept = '_equity_total'").select(
    "cik", "fy", F.col("value").alias("equity_value"), F.col("source_tag").alias("equity_tag")
)
derived = (
    picked.where("concept = '_total_l_and_e'")
    .join(reported, "cik", "left_anti")
    .join(equity_total, ["cik", "fy"])
    .select(
        "cik", F.lit("total_liabilities").alias("concept"), "fy",
        (F.col("value") - F.col("equity_value")).cast("decimal(38,4)").alias("value"),
        "form", "filed", "accession_number",
        F.concat(F.lit("derived: LiabilitiesAndStockholdersEquity - "), "equity_tag").alias("source_tag"),
    )
)

latest = Window.partitionBy("cik", "concept")
silver = (
    picked.where(~F.col("concept").startswith("_"))
    .unionByName(derived)
    .withColumn("latest_fy", F.max("fy").over(latest))
    .where(F.col("fy") > F.col("latest_fy") - YEARS_TO_KEEP)
    .drop("latest_fy")
    .withColumn("unit", F.lit("USD"))
)

companies.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{db}.silver_companies")
silver.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{db}.silver_financial_facts")

# COMMAND ----------

facts = spark.table(f"{db}.silver_financial_facts")
assert facts.count() == facts.select("cik", "concept", "fy").distinct().count(), "Duplicate facts found"
display(facts.groupBy("concept").agg(F.countDistinct("cik").alias("companies"), F.count("*").alias("rows")))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Filing sections
# MAGIC Item 1A and Item 7 as clean text, with the same patterns as `pipelines/filings_extract.py`.

# COMMAND ----------

import html as html_lib
import re

MIN_CHARS = 2000  # shorter than this is a table of contents entry, not the section


def loose(word):
    """'risk' also matches 'R ISK', which small capitals produce."""
    return r"\s*".join(word)


SEP = r"[\s.\-–—:]*"
ITEM = loose("item")
PATTERNS = {
    "1A": (
        rf"{ITEM}\s*1\s*a{SEP}{loose('risk')}\s*{loose('factors')}",
        rf"{ITEM}\s*1\s*b|{ITEM}\s*1\s*c|{ITEM}\s*2{SEP}{loose('properties')}",
    ),
    "7": (
        rf"{ITEM}\s*7{SEP}{loose('management')}['’]?\s*s\s*{loose('discussion')}",
        rf"{ITEM}\s*7\s*a|{ITEM}\s*8{SEP}{loose('financial')}\s*{loose('statements')}",
    ),
}


# Used when a filing has no item numbers (Intel), and for the annual report exhibit (IBM)
HEADINGS = {
    "1A": (
        r"^[ ]*Risk Factors[ ]*$",
        r"^[ ]*(?:Sales and Marketing|Other Key Information|Unresolved Staff Comments|Cybersecurity)[ ]*$",
    ),
    "7": (
        r"^[ ]*Management['’]s Discussion and Analysis[ ]*$",
        r"^[ ]*Risk Factors(?: and Other Key Information)?[ ]*$",
    ),
}
EXHIBIT_7 = (r"^[ ]*Management Discussion[ ]*$", r"^[ ]*Report of Management[ ]*$")


def html_to_text(raw):
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    text = html_lib.unescape(re.sub(r"(?s)<[^>]+>", "\n", text)).replace("\xa0", " ")
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", text))


def longest(text, patterns, flags):
    """The longest text between a start and the next end. A table of contents gives only short ones."""
    end_re, best = re.compile(patterns[1], flags), ""
    for start in re.finditer(patterns[0], text, flags):
        end = end_re.search(text, start.end())
        if end and end.start() - start.start() > len(best):
            best = text[start.start():end.start()].strip()
    return best


def extract_sections(raw, exhibit):
    """Filing HTML -> list of (section, text). The next way is used only when the one before finds nothing."""
    text, found = html_to_text(raw), []
    for section in PATTERNS:
        best = longest(text, PATTERNS[section], re.IGNORECASE)
        if len(best) < MIN_CHARS:
            best = longest(text, HEADINGS[section], re.MULTILINE)
        if len(best) < MIN_CHARS and section == "7" and exhibit:
            best = longest(html_to_text(exhibit), EXHIBIT_7, re.MULTILINE)
        if len(best) >= MIN_CHARS:
            found.append((section, best))
    return found


extract_udf = F.udf(extract_sections, "array<struct<section:string,content:string>>")

sections = (
    spark.table(f"{db}.bronze_filings")
    .withColumn("s", F.explode(extract_udf("raw_html", "exhibit_html")))
    .select("cik", "ticker", "fiscal_year", "accession_number", "url", "s.section", "s.content")
    .withColumn("characters", F.length("content"))
)
sections.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{db}.silver_filing_sections")
display(
    spark.table(f"{db}.silver_filing_sections")
    .select("ticker", "fiscal_year", "section", "characters")
    .orderBy("ticker", "fiscal_year", "section")
)
