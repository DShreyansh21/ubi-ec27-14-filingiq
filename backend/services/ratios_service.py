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