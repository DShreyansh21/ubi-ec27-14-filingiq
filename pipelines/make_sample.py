"""
Make the small sample of raw SEC data that is committed to Git (the full files are too large).
Run once after Bronze, from repo root:  python -m pipelines.make_sample
"""
import json
from pathlib import Path

from pipelines.silver import CONCEPT_MAP

CIK = 320193  # Apple
SOURCE = Path(f"pipelines/raw/companyfacts/CIK{CIK:010d}.json")
TARGET = Path(f"pipelines/sample/companyfacts_CIK{CIK:010d}.json")
FROM_YEAR = "2023"


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    wanted = {tag for tags in CONCEPT_MAP.values() for tag in tags}
    facts = {}
    for tag, body in data["facts"]["us-gaap"].items():
        rows = [r for r in body["units"].get("USD", []) if r["form"] == "10-K" and r["end"] >= FROM_YEAR]
        if tag in wanted and rows:
            facts[tag] = {**body, "units": {"USD": rows}}
    sample = {"cik": data["cik"], "entityName": data["entityName"], "facts": {"us-gaap": facts}}
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_text(json.dumps(sample, indent=1), encoding="utf-8")
    print(f"{TARGET}: {TARGET.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
