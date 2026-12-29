import csv
import io

from fastapi import HTTPException, status
from psycopg.rows import dict_row

from backend.db import get_connection


def _fetch_all(sql, params=()):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def list_companies():
    return _fetch_all("SELECT cik, ticker, name FROM companies ORDER BY ticker")


def get_company_ratios(cik: int):
    company = _fetch_all("SELECT cik, ticker, name FROM companies WHERE cik = %s", (cik,))
    if not company:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Company not found")
    ratios = _fetch_all(
        """
        SELECT fy, net_margin, debt_to_equity, revenue_growth
        FROM ratios WHERE cik = %s ORDER BY fy
        """,
        (cik,),
    )
    return {**company[0], "ratios": ratios}


def ratio_history():
    """Every ratio year of every company, in one query for the dashboard."""
    return _fetch_all(
        "SELECT cik, fy, net_margin, debt_to_equity, revenue_growth FROM ratios ORDER BY cik, fy"
    )


def compare_peers(ciks: list[int] | None):
    if ciks:
        return _fetch_all(
            "SELECT * FROM peer_comparison WHERE cik = ANY(%s) ORDER BY net_margin_rank",
            (ciks,),
        )
    return _fetch_all("SELECT * FROM peer_comparison ORDER BY net_margin_rank")


def latest_quality_checks():
    return _fetch_all(
        """
        SELECT check_name, passed, details, run_at
        FROM data_quality_checks
        WHERE run_at = (SELECT max(run_at) FROM data_quality_checks)
        ORDER BY check_name
        """
    )


RATIO_DEFINITIONS = [
    {
        "key": "net_margin",
        "name": "Net margin",
        "formula": "net income / revenue",
        "meaning": "Profit kept from each dollar of sales.",
        "better": "higher",
    },
    {
        "key": "debt_to_equity",
        "name": "Debt to equity (liabilities / equity)",
        "formula": "total liabilities / stockholders' equity",
        "meaning": "How much the company relies on obligations compared with owners' money. "
        "Uses total liabilities, not only borrowings. Not shown for a year with negative equity.",
        "better": "lower",
    },
    {
        "key": "revenue_growth",
        "name": "Revenue growth",
        "formula": "(revenue - previous year revenue) / previous year revenue",
        "meaning": "Change in sales compared with the previous fiscal year.",
        "better": "higher",
    },
]


def get_company_facts(cik: int):
    get_company_ratios(cik)  # 404 when the company does not exist
    return _fetch_all(
        """
        SELECT concept, fy, value, unit, source_tag, accession_number
        FROM financial_facts WHERE cik = %s AND fp = 'FY' ORDER BY concept, fy
        """,
        (cik,),
    )


def concept_mapping():
    """Which SEC tags feed each of our concepts, and for which companies."""
    return _fetch_all(
        """
        SELECT f.concept, coalesce(f.source_tag, 'unknown') AS source_tag,
               coalesce(f.source_tag LIKE 'derived%%', false) AS derived,
               array_agg(DISTINCT c.ticker ORDER BY c.ticker) AS companies,
               count(*) AS facts
        FROM financial_facts f JOIN companies c USING (cik)
        GROUP BY 1, 2, 3 ORDER BY 1, 5 DESC
        """
    )


def ratios_csv(ciks: list[int] | None) -> str:
    rows = _fetch_all(
        """
        SELECT ticker, name, cik, fy, net_margin, debt_to_equity, revenue_growth
        FROM annual_ratios
        WHERE (%(ciks)s::bigint[] IS NULL OR cik = ANY(%(ciks)s))
        ORDER BY ticker, fy
        """,
        {"ciks": ciks},
    )
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        ["ticker", "name", "cik", "fiscal_year", "net_margin", "debt_to_equity", "revenue_growth"]
    )
    writer.writerows(row.values() for row in rows)
    return out.getvalue()
