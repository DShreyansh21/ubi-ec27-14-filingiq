# ADR 1: Keep vectors in Postgres with pgvector

**Status:** accepted

## Context
The assistant needs similarity search over 10-K chunks, filtered by company and section. The app also
needs normal tables for facts, ratios, users, notes and the audit log. It must run on an 8 GB laptop.

## Decision
Store embeddings in the `filing_sections` table, in a pgvector column. Do not add a separate vector database.

## Why
- One SQL query filters by company and section and sorts by similarity.
- One service to run, back up and secure.
- The data is small (ten companies, two filings each), so an exact scan is fast enough.

## Alternatives
- **Chroma or Qdrant:** another service to run, and company data would live in two places.
- **FAISS file:** fast, but metadata filters and updates would be our own code.

## Consequences
- There is no approximate index. With many more companies we would add an HNSW index.
- The database image must include pgvector.
