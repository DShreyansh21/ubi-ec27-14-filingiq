"""
Bronze layer: raw companyfacts and submissions JSON from SEC, saved exactly as received.
Run from repo root (venv active):  python -m pipelines.bronze
"""
from pathlib import Path

from pipelines import config, sec_client

RAW_DIR = Path("pipelines/raw")
SOURCES = {
    "companyfacts": "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
    "submissions": "https://data.sec.gov/submissions/CIK{cik:010d}.json",
}


def main():
    for ticker, cik in config.companies().items():
        for source, url in SOURCES.items():
            path = RAW_DIR / source / f"CIK{cik:010d}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(sec_client.get(url.format(cik=cik)).content)
        print(f"{ticker}: saved")


if __name__ == "__main__":
    main()
