import pytest
import requests

from backend.db import get_connection
from backend.services import rag_service
from tests.conftest import make_chunk


def ask(client, headers, question="Where are the suppliers?", **extra):
    return client.post("/chat", json={"question": question, **extra}, headers=headers)


def test_chat_requires_login(client):
    assert client.post("/chat", json={"question": "hello there"}).status_code == 401


def test_answer_has_citation(client, analyst_headers, fake_rag):
    data = ask(client, analyst_headers).json()
    assert data["grounded"] is True
    cited = data["citations"][0]
    assert (cited["ticker"], cited["section"], cited["source_id"]) == ("AAPL", "1A", 1)
    assert cited["url"] == "https://www.sec.gov/Archives/edgar/data/320193/000032019325000001/"


def test_only_used_sources_are_cited(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(), make_chunk(cik=789019, ticker="MSFT")]
    fake_rag.reply = "Only the second source matters [2], and [9] does not exist."
    data = ask(client, analyst_headers).json()
    assert [c["ticker"] for c in data["citations"]] == ["MSFT"]
    assert "[9]" not in data["answer"]


def test_weak_matches_never_reach_the_llm(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(score=0.1)]
    data = ask(client, analyst_headers).json()
    assert data == {"answer": rag_service.NOT_FOUND, "grounded": False, "citations": []}
    assert fake_rag.prompts == []


def test_llm_says_not_found(client, analyst_headers, fake_rag):
    fake_rag.reply = rag_service.NOT_FOUND
    assert ask(client, analyst_headers).json()["citations"] == []


def test_answer_without_citation_is_not_grounded(client, analyst_headers, fake_rag):
    fake_rag.reply = "Suppliers are in Asia."
    assert ask(client, analyst_headers).json()["grounded"] is False


def test_llm_down_gives_503(client, analyst_headers, fake_rag):
    fake_rag.reply = requests.ConnectionError("refused")
    assert ask(client, analyst_headers).status_code == 503


@pytest.mark.parametrize("question, ciks, sections", [
    ("What are Intel's risk factors?", [50863], ["1A"]),
    ("Summarise IBM's MD&A", [51143], ["7"]),
    ("Compare Apple and Microsoft on AI", [320193, 789019], None),
    ("What about metadata and pineapples?", None, None),
])
def test_detect_filters(question, ciks, sections):
    assert rag_service.detect_filters(question) == (ciks, sections)


def test_user_filter_wins_over_detected(client, analyst_headers, fake_rag):
    ask(client, analyst_headers, "What does Apple say?", ciks=[789019])
    assert fake_rag.searches[0]["ciks"] == [789019]


def test_vector_search_in_postgres(monkeypatch):
    """Use a stored vector as the query: that same chunk must come back first."""
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, cik, section, embedding::text FROM filing_sections LIMIT 1")
        row = cur.fetchone()
    if row is None:
        pytest.skip("no filing chunks in this database")
    chunk_id, cik, section, vector = row
    monkeypatch.setattr(rag_service, "embed_query", lambda text: vector)
    found = rag_service.search_chunks("anything", ciks=[cik], sections=[section], top_k=2)
    assert found[0]["id"] == chunk_id
    assert found[0]["score"] == pytest.approx(1, abs=1e-3)
    assert {c["cik"] for c in found} == {cik}
    assert {c["section"] for c in found} == {section}


def test_call_llm_request(monkeypatch):
    sent = {}

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": " hi "}}

    def post(url, json, timeout):
        sent.update(json, url=url, timeout=timeout)
        return Reply()

    monkeypatch.setattr(rag_service.requests, "post", post)
    assert rag_service.call_llm("s", "u", timeout=5) == "hi"
    assert sent["url"].endswith("/api/chat")
    assert sent["options"]["temperature"] == 0
    assert sent["timeout"] == 5
