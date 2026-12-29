"""
One command for the whole local pipeline.
  Structured data: Bronze -> Silver -> Gold
  Filing text:     download 10-Ks -> extract Item 1A / 7 -> chunk + embed
  Local Delta:     copy Silver and Gold to pipelines/lake
  Quality:         store the check results; a failed check fails the run

Usage (repo root, venv active):
    python -m pipelines.run_all                 # full run, downloads from SEC
    python -m pipelines.run_all --skip-bronze   # reuse JSON already in pipelines/raw
    python -m pipelines.run_all --skip-filings  # ratios only, no 10-K text
    python -m pipelines.run_all --if-empty      # do nothing when the database is already loaded
    python -m pipelines.run_all --companies AAPL,MSFT --years 3 --to-year 2024

Running the same command again never creates duplicates: every table is merged on its key.
Years and filings outside the run are removed for the companies in the run. Other companies stay as they are.
"""
import argparse
import os
import subprocess
import sys

from pipelines import config, quality

BRONZE = ["pipelines.bronze"]
CORE = ["pipelines.silver", "pipelines.gold"]
FILINGS = ["pipelines.filings_download", "pipelines.filings_extract", "pipelines.filings_embed"]
LAST = ["pipelines.lake", "pipelines.quality"]


def plan_steps(skip_bronze: bool, skip_filings: bool) -> list[str]:
    steps = [] if skip_bronze else list(BRONZE)
    steps += CORE
    if not skip_filings:
        steps += FILINGS
    return steps + LAST


def run_settings(args) -> dict[str, str]:
    """Command line options as the environment variables that pipelines/config.py reads."""
    values = {
        "PIPELINE_COMPANIES": args.companies,
        "PIPELINE_YEARS": args.years,
        "PIPELINE_TO_YEAR": args.to_year,
        "PIPELINE_FILINGS": args.filings,
        "PIPELINE_SKIP_FILINGS": 1 if args.skip_filings else None,
    }
    return {name: str(value) for name, value in values.items() if value is not None}


def main():
    parser = argparse.ArgumentParser(description="Run the FilingIQ data pipeline.")
    parser.add_argument("--skip-bronze", action="store_true",
                        help="Do not download companyfacts; use files already in pipelines/raw")
    parser.add_argument("--skip-filings", action="store_true",
                        help="Do not process 10-K text")
    parser.add_argument("--if-empty", action="store_true",
                        help="Exit early when every company, year and filing section is already loaded")
    parser.add_argument("--companies", help="Tickers, comma separated (default: all ten)")
    parser.add_argument("--years", type=int, help="Years of ratios per company (default: 5)")
    parser.add_argument("--to-year", type=int, help="Last fiscal year to load (default: the latest)")
    parser.add_argument("--filings", type=int, help="10-K filings per company (default: 2)")
    args = parser.parse_args()
    os.environ.update(run_settings(args))  # the steps below inherit these
    config.companies()  # stop now if a ticker is unknown

    if args.if_empty and quality.is_complete():
        print("Database already loaded; nothing to do.")
        return

    for module in plan_steps(args.skip_bronze, args.skip_filings):
        print(f"\n=== Running {module} ===", flush=True)
        if subprocess.run([sys.executable, "-m", module]).returncode != 0:
            raise SystemExit(f"\nPipeline FAILED in {module}. The message is above.")
    print("\nPipeline finished.")


if __name__ == "__main__":
    main()
