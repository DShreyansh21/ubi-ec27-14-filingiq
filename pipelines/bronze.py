import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

USER_AGENT = os.getenv("SEC_USER_AGENT")
RAW_DIR = Path("pipelines/raw")

# 10 peer companies: ticker -> CIK (EDGAR company ID)
COMPANIES = {
    "AAPL": 320193,
    "MSFT": 789019,
    "GOOGL": 1652044,
    "AMZN": 1018724,
    "META": 1326801,
    "NVDA": 1045810,
    "INTC": 50863,
    "ORCL": 1341439,
    "CSCO": 858877,
    "IBM": 51143,
}


def fetch_json(url: str) -> dict:
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
    response.raise_for_status()
    time.sleep(0.2)  # stay well under the SEC limit of 10 requests/second
    return response.json()


def save_json(data: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def run_bronze(companies: dict = COMPANIES) -> None:
    if not USER_AGENT:
        raise ValueError("Set SEC_USER_AGENT in .env")

    for ticker, cik in companies.items():
        padded = f"{cik:010d}"  # 320193 -> 0000320193

        facts_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{padded}.json"
        subs_url = f"https://data.sec.gov/submissions/CIK{padded}.json"

        facts = fetch_json(facts_url)
        subs = fetch_json(subs_url)

        save_json(facts, RAW_DIR / "companyfacts" / f"CIK{padded}.json")
        save_json(subs, RAW_DIR / "submissions" / f"CIK{padded}.json")

        print(f"{ticker}: saved ({facts.get('entityName')})")


if __name__ == "__main__":
    run_bronze()
