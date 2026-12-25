import os
from functools import lru_cache

from psycopg.rows import dict_row

from backend.db import get_connection

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

MODEL_NAME = "all-MiniLM-L6-v2"
DEFAULT_TOP_K = 5


@lru_cache(maxsize=1)
def get_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def embed_query(text: str) -> str:
    vec = get_model().encode([text], normalize_embeddings=True)[0]
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def search_chunks(query, ciks=None, sections=None, fiscal_years=None, top_k=DEFAULT_TOP_K):
    where, params = [], []
    if ciks:
        where.append("f.cik = ANY(%s)")
        params.append(list(ciks))
    if sections:
        where.append("f.section = ANY(%s)")
        params.append(list(sections))
    if fiscal_years:
        where.append("f.fiscal_year = ANY(%s)")
        params.append(list(fiscal_years))
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    qvec = embed_query(query)
    sql = f"""
        SELECT f.id, c.ticker, f.cik, f.accession_number, f.fiscal_year,
               f.section, f.chunk_index, f.content,
               1 - (f.embedding <=> %s::vector) AS score
        FROM filing_sections f
        JOIN companies c USING (cik)
        {where_sql}
        ORDER BY f.embedding <=> %s::vector
        LIMIT %s
    """
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, [qvec, *params, qvec, top_k])
        return cur.fetchall()


if __name__ == "__main__":
    import sys

    question = " ".join(sys.argv[1:]) or "What are the main supply chain risks?"
    for r in search_chunks(question):
        print(
            f"{r['score']:.3f}  {r['ticker']:5} FY{r['fiscal_year']} Item {r['section']:2} "
            f"#{r['chunk_index']:<4} {r['content'][:100]}..."
        )