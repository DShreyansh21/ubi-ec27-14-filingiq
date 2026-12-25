import os
import re


import requests

from functools import lru_cache

from fastapi import HTTPException, status
from psycopg.rows import dict_row

from backend.db import get_connection
from functools import lru_cache

from psycopg.rows import dict_row

from backend.db import get_connection

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

MODEL_NAME = "all-MiniLM-L6-v2"
DEFAULT_TOP_K = 3
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
NOT_FOUND = "Not found in the available sources."
MIN_SCORE = 0.30

SYSTEM_PROMPT = (
    "You are a financial filings assistant. Answer ONLY using the numbered sources provided. "
    "Cite every claim with its source number in square brackets, like [1] or [2]. "
    f"If the sources do not contain the answer, reply exactly: {NOT_FOUND} "
    "Do not use outside knowledge. Keep the answer under 150 words."
)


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

def _source_label(c) -> str:
    return f"{c['ticker']} FY{c['fiscal_year']} 10-K Item {c['section']}"


def _filing_url(c) -> str:
    acc = c["accession_number"].replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{c['cik']}/{acc}/"


def call_llm(system: str, user: str) -> str:
    resp = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": OLLAMA_MODEL,
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 2048},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        },
        timeout=180,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"].strip()


def answer_question(question, ciks=None, sections=None, top_k=DEFAULT_TOP_K) -> dict:
    chunks = [
        c for c in search_chunks(question, ciks, sections, None, top_k) if c["score"] >= MIN_SCORE
    ]
    if not chunks:
        return {"answer": NOT_FOUND, "grounded": False, "citations": []}

    context = "\n\n".join(
        f"[{i}] ({_source_label(c)})\n{c['content']}" for i, c in enumerate(chunks, start=1)
    )
    try:
        answer = call_llm(SYSTEM_PROMPT, f"Sources:\n{context}\n\nQuestion: {question}")
    except requests.RequestException:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "LLM service unavailable. Is Ollama running?"
        )

    if NOT_FOUND.lower().rstrip(".") in answer.lower():
        return {"answer": NOT_FOUND, "grounded": False, "citations": []}

    used = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 1 <= int(n) <= len(chunks)})
    citations = [
        {
            "source_id": i,
            "ticker": chunks[i - 1]["ticker"],
            "cik": chunks[i - 1]["cik"],
            "fiscal_year": chunks[i - 1]["fiscal_year"],
            "section": chunks[i - 1]["section"],
            "accession_number": chunks[i - 1]["accession_number"],
            "chunk_index": chunks[i - 1]["chunk_index"],
            "score": round(float(chunks[i - 1]["score"]), 3),
            "url": _filing_url(chunks[i - 1]),
            "snippet": chunks[i - 1]["content"][:300],
        }
        for i in used
    ]
    return {"answer": answer, "grounded": bool(citations), "citations": citations}
if __name__ == "__main__":
    import sys

    question = " ".join(sys.argv[1:]) or "What are the main supply chain risks?"
    for r in search_chunks(question):
        print(
            f"{r['score']:.3f}  {r['ticker']:5} FY{r['fiscal_year']} Item {r['section']:2} "
            f"#{r['chunk_index']:<4} {r['content'][:100]}..."
        )