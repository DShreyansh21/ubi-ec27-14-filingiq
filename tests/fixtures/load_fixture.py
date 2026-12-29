"""Fill an EMPTY test database with small synthetic data, then run the real Gold step.
Used by GitHub Actions, where the real SEC data is not available.

    python -m tests.fixtures.load_fixture

The numbers are invented. The script refuses to run on a database that already has facts,
so it can never overwrite real data.
"""
import random

from backend.db import get_connection
from backend.reference import TICKER_BY_CIK
from pipelines import gold, quality

YEARS = range(2020, 2026)  # 6 years of facts -> 5 years of ratios


def fake_vector(rng) -> str:
    values = [rng.gauss(0, 1) for _ in range(384)]
    norm = sum(v * v for v in values) ** 0.5
    return "[" + ",".join(f"{v / norm:.6f}" for v in values) + "]"


def main():
    rng = random.Random(7)
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT EXISTS (SELECT 1 FROM financial_facts)")
        if cur.fetchone()[0]:
            raise SystemExit("financial_facts is not empty: refusing to load synthetic data")

        for n, (cik, ticker) in enumerate(TICKER_BY_CIK.items(), start=1):
            cur.execute(
                "INSERT INTO companies VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (cik, ticker, ticker)
            )
            for i, fy in enumerate(YEARS):
                revenue = 1_000_000 * n * (1 + 0.1 * i)
                assets, liabilities = revenue * 2, revenue * (0.6 + 0.05 * n)
                facts = {
                    "revenue": revenue,
                    "net_income": revenue * (0.05 + 0.02 * n),
                    "total_assets": assets,
                    "total_liabilities": liabilities,
                    "equity": assets - liabilities,
                    "operating_cash_flow": revenue * 0.2,
                }
                for concept, value in facts.items():
                    cur.execute(
                        "INSERT INTO financial_facts (cik, concept, unit, fy, fp, value, form, source_tag) "
                        "VALUES (%s, %s, 'USD', %s, 'FY', %s, '10-K', 'synthetic')",
                        (cik, concept, fy, value),
                    )
            for fy in (2024, 2025):
                for section in ("1A", "7"):
                    for chunk in range(3):
                        cur.execute(
                            "INSERT INTO filing_sections (cik, accession_number, fiscal_year, section, "
                            "chunk_index, content, embedding) VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                            (cik, f"{cik:010d}-{fy % 100}-000001", fy, section, chunk,
                             f"Synthetic {ticker} text for item {section}, part {chunk}.", fake_vector(rng)),
                        )
    gold.main()
    quality.main()


if __name__ == "__main__":
    main()
