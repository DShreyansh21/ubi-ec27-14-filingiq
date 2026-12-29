"""
Silver layer: raw companyfacts JSON (Bronze) -> clean long-format rows in PostgreSQL.
Run from repo root (venv active):  python -m pipelines.silver
"""
import json
from datetime import date
from pathlib import Path

from backend.db import get_connection
from backend.reference import TICKER_BY_CIK
from pipelines import config

RAW_DIR = Path("pipelines/raw")

# Our standard name -> SEC tags to try, in priority order
CONCEPT_MAP = {
    "revenue": [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
    ],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "operating_cash_flow": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ],
}

# "Flow" = measured over a full year. The others are a snapshot on one date.
FLOW_CONCEPTS = {"revenue", "net_income", "operating_cash_flow"}


def is_full_year(row):
    """True if the row covers roughly 12 months (350-380 days)."""
    if "start" not in row:
        return False
    days = (date.fromisoformat(row["end"]) - date.fromisoformat(row["start"])).days
    return 350 <= days <= 380


def extract_tags(us_gaap, tags, is_flow):
    """Return {fiscal_year: row}, trying each SEC tag in priority order."""
    by_year = {}
    for tag in tags:
        rows = us_gaap.get(tag, {}).get("units", {}).get("USD", [])
        for row in rows:
            if row.get("form") != "10-K" or row.get("fp") != "FY":
                continue
            if is_flow and not is_full_year(row):
                continue
            fy = int(row["end"][:4])  # fiscal year = year of the period END date
            if fy in by_year and by_year[fy]["tag"] != tag:
                continue  # a higher-priority tag already gave us this year
            if fy not in by_year or row["filed"] > by_year[fy]["filed"]:
                by_year[fy] = {**row, "tag": tag}  # latest filing wins (restatements)
    return by_year


def derive_liabilities(us_gaap):
    """Fallback: Liabilities = (Total liabilities and equity) - Total equity incl. minority interest."""
    totals = extract_tags(us_gaap, ["LiabilitiesAndStockholdersEquity"], is_flow=False)
    equity = extract_tags(us_gaap, [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "StockholdersEquity",
    ], is_flow=False)
    result = {}
    for fy, total_row in totals.items():
        if fy in equity:
            eq_row = equity[fy]
            result[fy] = {
                **total_row,
                "val": total_row["val"] - eq_row["val"],
                "tag": f"derived: LiabilitiesAndStockholdersEquity - {eq_row['tag']}",
            }
    return result


def years_to_keep(by_year) -> list[int]:
    """The latest years up to PIPELINE_TO_YEAR, plus one older year that is the base for growth."""
    last = config.to_year()
    years = sorted(fy for fy in by_year if last is None or fy <= last)
    if not years:
        return []
    return [fy for fy in years if fy > years[-1] - (config.ratio_years() + 1)]


UPSERT_COMPANY = """
    INSERT INTO companies (cik, ticker, name) VALUES (%s, %s, %s)
    ON CONFLICT (cik) DO UPDATE SET ticker = EXCLUDED.ticker, name = EXCLUDED.name
"""

UPSERT_FACT = """
    INSERT INTO financial_facts
        (cik, concept, unit, fy, fp, value, form, filed, accession_number, source_tag)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (cik, concept, fy, fp) DO UPDATE SET
        value = EXCLUDED.value,
        unit = EXCLUDED.unit,
        form = EXCLUDED.form,
        filed = EXCLUDED.filed,
        accession_number = EXCLUDED.accession_number,
        source_tag = EXCLUDED.source_tag
"""


def main():
    selected = [RAW_DIR / "companyfacts" / f"CIK{cik:010d}.json" for cik in config.companies().values()]
    files = [path for path in selected if path.exists()]
    if not files:
        print(f"No companyfacts files found in {RAW_DIR}. Run bronze first.")
        return

    with get_connection() as conn:
        with conn.cursor() as cur:
            for path in files:
                data = json.loads(path.read_text(encoding="utf-8"))
                cik = int(data["cik"])
                name = data["entityName"]
                ticker = TICKER_BY_CIK[cik]
                cur.execute(UPSERT_COMPANY, (cik, ticker, name))

                us_gaap = data["facts"].get("us-gaap", {})
                count, kept = 0, set()
                for concept, tags in CONCEPT_MAP.items():
                    by_year = extract_tags(us_gaap, tags, concept in FLOW_CONCEPTS)
                    if not by_year and concept == "total_liabilities":
                        by_year = derive_liabilities(us_gaap)
                        if by_year:
                            print(f"  ~ {ticker}: total_liabilities derived (total L+E minus equity)")
                    if not years_to_keep(by_year):
                        print(f"  ! {ticker}: no data found for {concept}")
                        continue
                    for fy in years_to_keep(by_year):
                        row = by_year[fy]
                        cur.execute(UPSERT_FACT, (
                            cik, concept, "USD", fy, "FY", row["val"],
                            row["form"], row["filed"], row["accn"], row["tag"],
                        ))
                        count += 1
                        kept.add(fy)
                # The run decides which years exist: drop years that an earlier, wider run loaded.
                cur.execute(
                    "DELETE FROM financial_facts WHERE cik = %s AND NOT fy = ANY(%s)", (cik, list(kept))
                )
                print(f"{ticker:6} {name}: {count} rows, {cur.rowcount} old rows removed")
    print("Silver done.")


if __name__ == "__main__":
    main()
