"""
One command for the whole local pipeline: Bronze -> Silver -> Gold.
Usage (repo root, venv active):
    python -m pipelines.run_all                # download fresh data from SEC, then build everything
    python -m pipelines.run_all --skip-bronze  # reuse files already in pipelines/raw
"""
import argparse
import subprocess
import sys

STEPS = ["pipelines.bronze", "pipelines.silver", "pipelines.gold"]


def main():
    parser = argparse.ArgumentParser(description="Run the FilingIQ data pipeline.")
    parser.add_argument("--skip-bronze", action="store_true",
                        help="Do not download from SEC; use files already in pipelines/raw")
    args = parser.parse_args()

    steps = STEPS[1:] if args.skip_bronze else STEPS
    for module in steps:
        print(f"\n=== Running {module} ===")
        subprocess.run([sys.executable, "-m", module], check=True)
    print("\nPipeline finished.")


if __name__ == "__main__":
    main()