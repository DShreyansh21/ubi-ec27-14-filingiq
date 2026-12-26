"""Download the latest two 10-K documents per company from SEC EDGAR.
Run from repo root: python -m pipelines.filings_download
Idempotent: files already on disk are skipped."""
import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

SUBMISSIONS_DIR = Path("pipelines/raw/submissions")
FILINGS_DIR = Path("pipelines/raw/filings")
FILINGS_PER_COMPANY = 2
SLEEP_SECONDS = 0.2  # max 5 requests/sec, under SEC's 10/sec limit


def latest_10k(submissions: dict, n: int) -> list[dict]:
    r = submissions["filings"]["recent"]
    found = []
    for form, acc, doc, report_date in zip(
        r["form"], r["accessionNumber"], r["primaryDocument"], r["reportDate"]
    ):
        if form == "10-K":
            found.append(
                {"accession_number": acc, "primary_document": doc, "report_date": report_date}
            )
        if len(found) == n:
            break
    return found


def main():
    user_agent = os.getenv("SEC_USER_AGENT")
    if not user_agent:
        raise SystemExit("Missing SEC_USER_AGENT in .env")
    headers = {"User-Agent": user_agent}
    FILINGS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = []
    for path in sorted(SUBMISSIONS_DIR.glob("CIK*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        cik = int(data["cik"])
        ticker = (data.get("tickers") or ["?"])[0]

        for f in latest_10k(data, FILINGS_PER_COMPANY):
            acc_nodash = f["accession_number"].replace("-", "")
            url = (
                f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/"
                f"{f['primary_document']}"
            )
            out_path = FILINGS_DIR / f"{cik}_{acc_nodash}.htm"

            if out_path.exists():
                print(f"skip  {ticker} {f['accession_number']} (already downloaded)")
            else:
                resp = requests.get(url, headers=headers, timeout=60)
                resp.raise_for_status()
                out_path.write_bytes(resp.content)
                print(f"saved {ticker} {f['accession_number']} ({len(resp.content) // 1024} KB)")
                time.sleep(SLEEP_SECONDS)

            manifest.append(
                {
                    "cik": cik,
                    "ticker": ticker,
                    "fiscal_year": int(f["report_date"][:4]),
                    "file": out_path.name,
                    "url": url,
                    **f,
                }
            )

    manifest_path = FILINGS_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done: {len(manifest)} filings, manifest at {manifest_path}")


if __name__ == "__main__":
    main()
