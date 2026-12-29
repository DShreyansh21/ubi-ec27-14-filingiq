"""
Data quality checks. The last pipeline step: it stores the results and fails the run when a check fails.
Run from repo root (venv active):  python -m pipelines.quality

The checks cover the companies, years and filings that the run asked for (see pipelines/config.py).
"""
import json
import os
from datetime import datetime, timezone

from backend.db import get_connection
from pipelines import config

SECTIONS = ("1A", "7")


def scalar(cur, sql, params=None):
    """Run a query that returns one number, and return that number."""
    cur.execute(sql, params)
    return cur.fetchone()[0]


def year_problems(cur) -> dict[str, str]:
    """Companies whose ratios are not complete: ticker -> what is wrong."""
    wanted, problems = config.ratio_years(), {}
    for ticker, cik in config.companies().items():
        cur.execute(
            """
            SELECT r.fy, r.net_margin IS NULL OR r.revenue_growth IS NULL
                         OR (r.debt_to_equity IS NULL AND coalesce(e.value, 1) > 0)
            FROM ratios r
            LEFT JOIN financial_facts e ON e.cik = r.cik AND e.fy = r.fy AND e.concept = 'equity'
            WHERE r.cik = %s ORDER BY r.fy
            """,
            (cik,),
        )
        rows = cur.fetchall()
        years = [fy for fy, _ in rows]
        if len(years) < wanted:
            problems[ticker] = f"{len(years)} of {wanted} years"
        elif years != list(range(years[0], years[0] + len(years))):
            problems[ticker] = "a year is missing in between"
        elif empty := [fy for fy, is_empty in rows if is_empty]:
            problems[ticker] = f"empty ratio in {empty}"
    return problems


def filing_gaps(cur) -> tuple[int, int, list[str]]:
    """(sections found, sections expected, what is missing)."""
    filings, missing, found = config.filings_per_company(), [], 0
    for ticker, cik in config.companies().items():
        for section in SECTIONS:
            count = scalar(
                cur,
                "SELECT COUNT(DISTINCT accession_number) FROM filing_sections "
                "WHERE cik = %s AND section = %s",
                (cik, section),
            )
            found += min(count, filings)
            if count < filings:
                missing.append(f"{ticker} {section}: {count} of {filings}")
    return found, len(config.companies()) * len(SECTIONS) * filings, missing


def is_complete() -> bool:
    """True when the database already holds everything this run would load."""
    with get_connection() as conn, conn.cursor() as cur:
        return not year_problems(cur) and not filing_gaps(cur)[2]


def run_quality_checks(cur, with_filings=True):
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

    problems = year_problems(cur)
    results.append(("five_years_of_ratios", not problems, {
        "years_expected": config.ratio_years(),
        "incomplete_companies": "; ".join(f"{t}: {p}" for t, p in problems.items()) or "none",
    }))

    bad_rev = scalar(cur, """
        SELECT COUNT(*) FROM financial_facts WHERE concept = 'revenue' AND value <= 0
    """)
    results.append(("revenue_positive", bad_rev == 0, {"rows_with_revenue_lte_0": bad_rev}))

    if with_filings:
        found, expected, missing = filing_gaps(cur)
        results.append(("filing_sections_complete", not missing, {
            "sections_found": found, "sections_expected": expected,
            "missing": "; ".join(missing) or "none",
        }))
    return results


def main():
    run_at, failed = datetime.now(timezone.utc), []
    with_filings = os.getenv("PIPELINE_SKIP_FILINGS") != "1"
    with get_connection() as conn, conn.cursor() as cur:
        print("Quality checks:")
        for name, passed, details in run_quality_checks(cur, with_filings):
            cur.execute(
                "INSERT INTO data_quality_checks (run_at, check_name, passed, details) "
                "VALUES (%s, %s, %s, %s)",
                (run_at, name, passed, json.dumps(details)),
            )
            print(f"  {'PASS' if passed else 'FAIL'}  {name}: {details}")
            if not passed:
                failed.append(name)
    # Leave only after the results are saved, so that the app shows which check failed.
    if failed:
        raise SystemExit(f"Quality checks failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
