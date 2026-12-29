"""Bronze layer: download the latest 10-K documents per company from SEC EDGAR.
Run from repo root: python -m pipelines.filings_download
Idempotent: files already on disk are skipped."""
import json
from pathlib import Path

from bs4 import BeautifulSoup

from pipelines import config, sec_client

SUBMISSIONS_DIR = Path("pipelines/raw/submissions")
FILINGS_DIR = Path("pipelines/raw/filings")


def latest_10k(submissions: dict, n: int, to_year: int | None = None) -> list[dict]:
    r = submissions["filings"]["recent"]
    found = []
    for form, acc, doc, report_date in zip(
        r["form"], r["accessionNumber"], r["primaryDocument"], r["reportDate"]
    ):
        if form == "10-K" and (to_year is None or int(report_date[:4]) <= to_year):
            found.append(
                {"accession_number": acc, "primary_document": doc, "report_date": report_date}
            )
        if len(found) == n:
            break
    return found


def annual_report_link(html: bytes) -> str | None:
    """File name of Exhibit 13 (Annual Report to Security Holders) when it is part of this filing."""
    if b"annual report to security holders" not in html.lower():
        return None  # cheap test first, parsing a 10-K takes seconds
    for link in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        row = link.find_parent("tr")
        label = " ".join(row.get_text(" ").split()).lower() if row else ""
        if "annual report to security holders" in label and "/" not in link["href"]:
            return link["href"]
    return None


def download(url: str, path: Path, label: str):
    if path.exists():
        print(f"skip  {label} (already downloaded)")
        return
    path.write_bytes(sec_client.get(url).content)
    print(f"saved {label} ({path.stat().st_size // 1024} KB)")


def main():
    FILINGS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = []
    for ticker, cik in config.companies().items():
        path = SUBMISSIONS_DIR / f"CIK{cik:010d}.json"
        data = json.loads(path.read_text(encoding="utf-8"))

        for f in latest_10k(data, config.filings_per_company(), config.to_year()):
            acc_nodash = f["accession_number"].replace("-", "")
            folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/"
            url = folder + f["primary_document"]
            out_path = FILINGS_DIR / f"{cik}_{acc_nodash}.htm"
            download(url, out_path, f"{ticker} {f['accession_number']}")

            exhibit = annual_report_link(out_path.read_bytes())
            exhibit_path = FILINGS_DIR / f"{cik}_{acc_nodash}_ex13.htm"
            if exhibit:
                download(folder + exhibit, exhibit_path, f"{ticker} {f['accession_number']} annual report")

            manifest.append(
                {
                    "cik": cik,
                    "ticker": ticker,
                    "fiscal_year": int(f["report_date"][:4]),
                    "file": out_path.name,
                    "exhibit_file": exhibit_path.name if exhibit else None,
                    "url": url,
                    **f,
                }
            )

    manifest_path = FILINGS_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done: {len(manifest)} filings, manifest at {manifest_path}")


if __name__ == "__main__":
    main()
