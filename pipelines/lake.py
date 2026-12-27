"""
Write the Silver and Gold tables as Delta tables on local disk (pipelines/lake).
This is the local copy of the Databricks tables, for reviewers without a Databricks account.
Run from repo root (venv active):  python -m pipelines.lake
"""
from pathlib import Path

import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

from backend.db import get_connection

LAKE_DIR = Path("pipelines/lake")

# Delta table -> query. Numbers are cast to float because Delta has no unlimited NUMERIC.
TABLES = {
    "silver/financial_facts": """
        SELECT cik, concept, unit, fy, fp, value::float8 AS value, form, filed, accession_number, source_tag
        FROM financial_facts ORDER BY cik, concept, fy""",
    "silver/filing_sections": """
        SELECT cik, accession_number, fiscal_year, section, chunk_index, content
        FROM filing_sections ORDER BY cik, accession_number, section, chunk_index""",
    "gold/annual_ratios": """
        SELECT ticker, name, cik, fy, net_margin::float8 AS net_margin,
               debt_to_equity::float8 AS debt_to_equity, revenue_growth::float8 AS revenue_growth
        FROM annual_ratios ORDER BY ticker, fy""",
    "gold/peer_comparison": """
        SELECT ticker, name, cik, fy, net_margin::float8 AS net_margin,
               debt_to_equity::float8 AS debt_to_equity, revenue_growth::float8 AS revenue_growth,
               net_margin_rank, growth_rank, leverage_rank
        FROM peer_comparison ORDER BY ticker""",
}
ARROW_TYPES = {"int8": pa.int64(), "int4": pa.int64(), "float8": pa.float64(), "date": pa.date32()}


def main():
    with get_connection() as conn, conn.cursor() as cur:
        for name, sql in TABLES.items():
            cur.execute(sql)
            columns = [(c.name, ARROW_TYPES.get(c.type_display, pa.string())) for c in cur.description]
            rows = cur.fetchall()
            table = pa.table(
                [pa.array([row[i] for row in rows], type=kind) for i, (_, kind) in enumerate(columns)],
                names=[column for column, _ in columns],
            )
            # Overwrite: running it again gives the same table, never duplicates.
            write_deltalake(str(LAKE_DIR / name), table, mode="overwrite", schema_mode="overwrite")
            version = DeltaTable(str(LAKE_DIR / name)).version()
            print(f"{name}: {len(rows)} rows (Delta version {version})")


if __name__ == "__main__":
    main()
