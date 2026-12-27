"""Which companies and years a pipeline run covers.

run_all.py sets these variables from its command line options. They can also be set by hand:
  PIPELINE_COMPANIES=AAPL,MSFT  PIPELINE_YEARS=5  PIPELINE_TO_YEAR=2025  PIPELINE_FILINGS=2
"""
import os

from backend.reference import COMPANIES


def companies() -> dict[str, int]:
    """Selected companies as ticker -> CIK. All companies when nothing is set."""
    wanted = [t.strip().upper() for t in os.getenv("PIPELINE_COMPANIES", "").split(",") if t.strip()]
    unknown = [t for t in wanted if t not in COMPANIES]
    if unknown:
        raise SystemExit(f"Unknown ticker: {', '.join(unknown)}. Known: {', '.join(COMPANIES)}")
    return {ticker: COMPANIES[ticker][0] for ticker in (wanted or COMPANIES)}


def ratio_years() -> int:
    return int(os.getenv("PIPELINE_YEARS", "5"))


def to_year() -> int | None:
    value = os.getenv("PIPELINE_TO_YEAR")
    return int(value) if value else None


def filings_per_company() -> int:
    return int(os.getenv("PIPELINE_FILINGS", "2"))
