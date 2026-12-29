"""Chunk Item 1A/7 text, embed with all-MiniLM-L6-v2, load into filing_sections.
Run from repo root: python -m pipelines.filings_embed
Idempotent: old chunks of a filing+section are replaced, and filings outside this run are removed."""
import json
import os
import re
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from sentence_transformers import SentenceTransformer  # noqa: E402

from backend.db import get_connection  # noqa: E402

SECTIONS_PATH = Path("pipelines/raw/filings/sections.json")
MANIFEST_PATH = SECTIONS_PATH.with_name("manifest.json")
MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_CHARS = 1000
OVERLAP_CHARS = 150


def chunk_text(text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(". ", start + size // 2, end)
            if cut != -1:
                end = cut + 1
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def to_pgvector(vec) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def main():
    sections = json.loads(SECTIONS_PATH.read_text(encoding="utf-8"))
    model = SentenceTransformer(MODEL_NAME)
    total = 0

    with get_connection() as conn:
        with conn.cursor() as cur:
            manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            cur.execute(
                "DELETE FROM filing_sections WHERE cik = ANY(%s) AND NOT accession_number = ANY(%s)",
                (list({f["cik"] for f in manifest}), [f["accession_number"] for f in manifest]),
            )
            for s in sections:
                chunks = chunk_text(s["content"])
                vectors = model.encode(chunks, batch_size=64, normalize_embeddings=True)
                cur.execute(
                    "DELETE FROM filing_sections WHERE accession_number = %s AND section = %s",
                    (s["accession_number"], s["section"]),
                )
                cur.executemany(
                    """
                    INSERT INTO filing_sections
                      (cik, accession_number, fiscal_year, section, chunk_index, content, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                    """,
                    [
                        (s["cik"], s["accession_number"], s["fiscal_year"], s["section"],
                         i, chunk, to_pgvector(vec))
                        for i, (chunk, vec) in enumerate(zip(chunks, vectors))
                    ],
                )
                total += len(chunks)
                print(f"{s['ticker']:5} {s['fiscal_year']} Item {s['section']:2}  {len(chunks):>4} chunks")
    print(f"Done: {total} chunks loaded")


if __name__ == "__main__":
    main()
