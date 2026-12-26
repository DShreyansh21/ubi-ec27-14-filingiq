"""
Gold layer: Silver facts -> ratios table, analyst views, and data quality checks.
Run from repo root (venv active):  python -m pipelines.gold
"""
import json
from datetime import datetime, timezone

from backend.db import get_connection

# ---------- 1. Ratios ----------
# Turn long rows (one per concept) into one row per company-year, then compute ratios.
RATIOS_SQL = """
WITH wide AS (
    SELECT cik, fy,
        MAX(value) FILTER (WHERE concept = 'revenue')           AS revenue,
        MAX(value) FILTER (WHERE concept = 'net_income')        AS net_income,
        MAX(value) FILTER (WHERE concept = 'total_liabilities') AS liabilities,
        MAX(value) FILTER (WHERE concept = 'equity')            AS equity
    FROM financial_facts
    WHERE fp = 'FY'
    GROUP BY cik, fy
),
with_prev AS (
    SELECT wide.*,
        LAG(revenue) OVER (PARTITION BY cik ORDER BY fy) AS prev_revenue,
        LAG(fy)      OVER (PARTITION BY cik ORDER BY fy) AS prev_fy
    FROM wide
)
INSERT INTO ratios (cik, fy, net_margin, debt_to_equity, revenue_growth)
SELECT cik, fy,
    net_income / NULLIF(revenue, 0),
    liabilities / NULLIF(equity, 0),
    CASE WHEN prev_fy = fy - 1
         THEN (revenue - prev_revenue) / NULLIF(prev_revenue, 0)
    END
FROM with_prev
WHERE prev_fy IS NOT NULL   -- oldest year is only the base for growth, not a ratio year
ON CONFLICT (cik, fy) DO UPDATE SET
    net_margin     = EXCLUDED.net_margin,
    debt_to_equity = EXCLUDED.debt_to_equity,
    revenue_growth = EXCLUDED.revenue_growth
"""

# ---------- 2. Views for the app ----------
VIEWS_SQL = [
    """
    CREATE OR REPLACE VIEW annual_ratios AS
    SELECT c.ticker, c.name, r.cik, r.fy,
           r.net_margin, r.debt_to_equity, r.revenue_growth
    FROM ratios r JOIN companies c USING (cik)
    """,
    """
    CREATE OR REPLACE VIEW peer_comparison AS
    WITH latest AS (
        SELECT DISTINCT ON (cik) * FROM ratios ORDER BY cik, fy DESC
    )
    SELECT c.ticker, c.name, l.cik, l.fy,
           l.net_margin, l.debt_to_equity, l.revenue_growth,
           RANK() OVER (ORDER BY l.net_margin DESC NULLS LAST)     AS net_margin_rank,
           RANK() OVER (ORDER BY l.revenue_growth DESC NULLS LAST) AS growth_rank,
           RANK() OVER (ORDER BY l.debt_to_equity ASC NULLS LAST)  AS leverage_rank
    FROM latest l JOIN companies c USING (cik)
    """,
]

# ---------- 3. Data quality checks ----------
def scalar(cur, sql):
    """Run a query that returns one number, and return that number."""
    cur.execute(sql)
    return cur.fetchone()[0]


def run_quality_checks(cur):
    results = []

    dup = scalar(cur, """
        SELECT COUNT(*) FROM (
            SELECT 1 FROM financial_facts
            GROUP BY cik, concept, fy, fp HAVING COUNT(*) > 1
        ) d
    """)
    results.append(("no_duplicate_facts", dup == 0, {"duplicate_groups": dup}))

    non_usd = scalar(cur, "SELECT COUNT(*) FROM financial_facts WHERE unit <> 'USD'")
    results.append(("units_are_usd", non_usd == 0, {"non_usd_rows": non_usd}))

    incomplete = scalar(cur, """
        SELECT COUNT(*) FROM (
            SELECT cik, fy FROM financial_facts
            GROUP BY cik, fy HAVING COUNT(DISTINCT concept) < 6
        ) m
    """)
    results.append(("all_concepts_present", incomplete == 0,
                    {"company_years_missing_a_concept": incomplete}))

    # Assets = Liabilities + Equity, within 1%. Derived liabilities are excluded,
    # because they were built from this same formula and would always pass.
    cur.execute("""
        SELECT COUNT(*),
               COUNT(*) FILTER (WHERE ABS(a.value - (l.value + e.value)) <= 0.01 * a.value)
        FROM financial_facts a
        JOIN financial_facts l ON l.cik = a.cik AND l.fy = a.fy AND l.concept = 'total_liabilities'
        JOIN financial_facts e ON e.cik = a.cik AND e.fy = a.fy AND e.concept = 'equity'
        WHERE a.concept = 'total_assets'
          AND (l.source_tag IS NULL OR l.source_tag NOT LIKE 'derived%%')
    """)
    checked, within = cur.fetchone()
    derived = scalar(cur, "SELECT COUNT(*) FROM financial_facts WHERE source_tag LIKE 'derived%%'")
    pct = round(100 * within / checked, 1) if checked else 0.0
    results.append(("balance_sheet_identity", pct >= 90, {
        "checked": checked, "within_1pct": within, "pass_pct": pct,
        "derived_rows_excluded": derived,
    }))

    short = scalar(cur, """
        SELECT COUNT(*) FROM companies c
        WHERE (SELECT COUNT(*) FROM ratios r WHERE r.cik = c.cik) < 5
    """)
    results.append(("five_years_of_ratios", short == 0, {"companies_with_under_5_years": short}))

    bad_rev = scalar(cur, """
        SELECT COUNT(*) FROM financial_facts WHERE concept = 'revenue' AND value <= 0
    """)
    results.append(("revenue_positive", bad_rev == 0, {"rows_with_revenue_lte_0": bad_rev}))

    return results


def main():
    run_at = datetime.now(timezone.utc)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(RATIOS_SQL)
            print(f"Ratios upserted: {cur.rowcount} rows")

            for sql in VIEWS_SQL:
                cur.execute(sql)
            print("Views ready: annual_ratios, peer_comparison")

            print("Quality checks:")
            for name, passed, details in run_quality_checks(cur):
                cur.execute(
                    "INSERT INTO data_quality_checks (run_at, check_name, passed, details) "
                    "VALUES (%s, %s, %s, %s)",
                    (run_at, name, passed, json.dumps(details)),
                )
                print(f"  {'PASS' if passed else 'FAIL'}  {name}: {details}")
    print("Gold done.")


if __name__ == "__main__":
    main()
