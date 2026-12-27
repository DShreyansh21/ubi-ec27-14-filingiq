"""Bronze layer: download the latest 10-K documents per company from SEC EDGAR.
Run from repo root: python -m pipelines.filings_download
Idempotent: files already on disk are skipped."""
import json
from pathlib import Path

from pipelines import config, sec_client

SUBMISSIONS_DIR = Path("pipelines/raw/submissions")
FILINGS_DIR = Path("pipelines/raw/filings")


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
    FILINGS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = []
    for ticker, cik in config.companies().items():
        path = SUBMISSIONS_DIR / f"CIK{cik:010d}.json"
        data = json.loads(path.read_text(encoding="utf-8"))

        for f in latest_10k(data, config.filings_per_company()):
            acc_nodash = f["accession_number"].replace("-", "")
            url = (
                f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/"
                f"{f['primary_document']}"
            )
            out_path = FILINGS_DIR / f"{cik}_{acc_nodash}.htm"

            if out_path.exists():
                print(f"skip  {ticker} {f['accession_number']} (already downloaded)")
            else:
                resp = sec_client.get(url)
                out_path.write_bytes(resp.content)
                print(f"saved {ticker} {f['accession_number']} ({len(resp.content) // 1024} KB)")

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
