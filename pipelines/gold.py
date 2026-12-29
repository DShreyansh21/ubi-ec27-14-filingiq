"""
Gold layer: Silver facts -> ratios table and analyst views. The checks are in pipelines/quality.py.
Run from repo root (venv active):  python -m pipelines.gold
"""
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
    CASE WHEN equity > 0 THEN liabilities / equity END,  -- no meaning when equity is negative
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

# A year without facts, or without an older year to compare with, is not a ratio year any more.
DELETE_OLD_SQL = """
DELETE FROM ratios r
WHERE NOT EXISTS (SELECT 1 FROM financial_facts f WHERE f.cik = r.cik AND f.fy = r.fy)
   OR NOT EXISTS (SELECT 1 FROM financial_facts f WHERE f.cik = r.cik AND f.fy < r.fy)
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

def main():
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(RATIOS_SQL)
        print(f"Ratios upserted: {cur.rowcount} rows")
        cur.execute(DELETE_OLD_SQL)
        print(f"Ratios outside the loaded years removed: {cur.rowcount} rows")
        for sql in VIEWS_SQL:
            cur.execute(sql)
        print("Views ready: annual_ratios, peer_comparison")
    print("Gold done.")


if __name__ == "__main__":
    main()
