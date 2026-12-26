"""
One command for the whole local pipeline.
  Structured data: Bronze -> Silver -> Gold
  Filing text:     download 10-Ks -> extract Item 1A / 7 -> chunk + embed

Usage (repo root, venv active):
    python -m pipelines.run_all                 # full run, downloads from SEC
    python -m pipelines.run_all --skip-bronze   # reuse JSON already in pipelines/raw
    python -m pipelines.run_all --skip-filings  # ratios only, no 10-K text
    python -m pipelines.run_all --if-empty      # do nothing when the database is already loaded
"""
import argparse
import subprocess
import sys

from backend.db import get_connection

BRONZE = ["pipelines.bronze"]
CORE = ["pipelines.silver", "pipelines.gold"]
FILINGS = ["pipelines.filings_download", "pipelines.filings_extract", "pipelines.filings_embed"]


def database_loaded() -> bool:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT EXISTS (SELECT 1 FROM ratios) AND EXISTS (SELECT 1 FROM filing_sections)"
        )
        return cur.fetchone()[0]


def plan_steps(skip_bronze: bool, skip_filings: bool) -> list[str]:
    steps = [] if skip_bronze else list(BRONZE)
    steps += CORE
    if not skip_filings:
        steps += FILINGS
    return steps


def main():
    parser = argparse.ArgumentParser(description="Run the FilingIQ data pipeline.")
    parser.add_argument("--skip-bronze", action="store_true",
                        help="Do not download companyfacts; use files already in pipelines/raw")
    parser.add_argument("--skip-filings", action="store_true",
                        help="Do not process 10-K text")
    parser.add_argument("--if-empty", action="store_true",
                        help="Exit early when ratios and filing chunks already exist")
    args = parser.parse_args()

    if args.if_empty and database_loaded():
        print("Database already loaded; nothing to do.")
        return

    for module in plan_steps(args.skip_bronze, args.skip_filings):
        print(f"\n=== Running {module} ===", flush=True)
        subprocess.run([sys.executable, "-m", module], check=True)
    print("\nPipeline finished.")


if __name__ == "__main__":
    main()
