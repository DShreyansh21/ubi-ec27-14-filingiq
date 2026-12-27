import json
import os

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from ai import rag_service
from backend.db import get_connection
from backend.main import app

load_dotenv()


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


@pytest.fixture(scope="session", autouse=True)
def remove_test_rows():
    """Delete the notes, audit rows and agent runs that this test session created."""
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT (SELECT coalesce(max(id), 0) FROM notes), (SELECT coalesce(max(id), 0) FROM agent_runs)"
        )
        last_note, last_run = cur.fetchone()
    yield
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM agent_runs WHERE id > %s", (last_run,))
        cur.execute("DELETE FROM audit_log WHERE note_id > %s", (last_note,))
        cur.execute("DELETE FROM notes WHERE id > %s", (last_note,))


def _login(client, username, password):
    resp = client.post("/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture(scope="session")
def analyst_headers(client):
    return _login(client, "analyst", os.environ["SEED_ANALYST_PASSWORD"])


@pytest.fixture(scope="session")
def approver_headers(client):
    return _login(client, "approver", os.environ["SEED_APPROVER_PASSWORD"])


def make_chunk(cik=320193, ticker="AAPL", section="1A", score=0.7, content="Suppliers are in Asia."):
    return {
        "id": 1, "ticker": ticker, "cik": cik, "accession_number": "0000320193-25-000001",
        "fiscal_year": 2025, "section": section, "chunk_index": 4, "content": content, "score": score,
    }


@pytest.fixture
def fake_rag(monkeypatch):
    """Replace the embedding search and the LLM, so tests need no model and no Ollama."""

    class Fake:
        # What the model answers when the agent asks for the next tool: (tool, argument)
        plan = [("get_ratios", ""), ("compute_rank", "Net margin"),
                ("search_filings", "AI competition"), ("save_note_draft", "")]
        chunks = [make_chunk()]
        reply = "Suppliers are concentrated in Asia [1]."
        searches: list = []
        prompts: list = []

    fake = Fake()
    fake.searches, fake.prompts, fake.plan = [], [], list(Fake.plan)
    fake.offered = []  # the tools the agent could choose from at each step

    def search(query, ciks=None, sections=None, fiscal_years=None, top_k=3):
        fake.searches.append({"query": query, "ciks": ciks, "sections": sections, "top_k": top_k})
        return fake.chunks

    def llm(system, user, **kwargs):
        if isinstance(fake.reply, Exception):
            raise fake.reply
        if kwargs.get("schema"):
            fake.offered.append(kwargs["schema"]["properties"]["tool"]["enum"])
            step = fake.plan.pop(0)
            if isinstance(step, str):
                return step
            return json.dumps({"reason": "test", "tool": step[0], "argument": step[1]})
        fake.prompts.append(user)
        return fake.reply

    monkeypatch.setattr(rag_service, "search_chunks", search)
    monkeypatch.setattr(rag_service, "call_llm", llm)
    return fake
