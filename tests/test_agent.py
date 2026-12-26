import pytest
import requests

from backend.db import get_connection
from backend.services import agent_service

BODY = {"ciks": [320193, 789019, 1652044], "focus": "AI investment and competition risks"}
STEPS = ["get_ratios", "compute_rank", "search_filings", "write_note", "save_note_draft"]


def last_trace():
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT note_id, trace FROM agent_runs ORDER BY id DESC LIMIT 1")
        return cur.fetchone()


def test_requires_login(client):
    assert client.post("/agent/peer-note", json=BODY).status_code == 401


def test_agent_creates_draft_with_trace(client, analyst_headers, fake_rag):
    resp = client.post("/agent/peer-note", json=BODY, headers=analyst_headers)
    assert resp.status_code == 201, resp.text
    note, trace = resp.json()["note"], resp.json()["trace"]
    assert note["status"] == "draft"
    assert agent_service.DISCLAIMER in note["body"]
    assert "**AAPL:** Suppliers are concentrated in Asia. [1]" in note["body"]
    assert "## Sources\n[1] AAPL FY2025 10-K Item 1A, passage 5" in note["body"]
    assert [t["tool"] for t in trace] == STEPS
    assert all(t["status"] == "ok" for t in trace)

    saved = client.get(f"/agent/runs/{note['id']}", headers=analyst_headers).json()
    assert saved["trace"] == trace
    audit = client.get(f"/notes/{note['id']}/audit", headers=analyst_headers).json()
    assert [(a["action"], a["username"]) for a in audit] == [("create", "analyst")]


def test_agent_note_needs_approver(client, analyst_headers, approver_headers, fake_rag):
    note_id = client.post("/agent/peer-note", json=BODY, headers=analyst_headers).json()["note"]["id"]
    client.post(f"/notes/{note_id}/submit", headers=analyst_headers)
    assert client.post(f"/notes/{note_id}/publish", headers=analyst_headers).status_code == 403
    assert client.post(f"/notes/{note_id}/publish", headers=approver_headers).status_code == 200


def test_llm_down_gives_503_and_keeps_trace(client, analyst_headers, fake_rag):
    fake_rag.reply = requests.ConnectionError("refused")
    assert client.post("/agent/peer-note", json=BODY, headers=analyst_headers).status_code == 503
    note_id, trace = last_trace()
    assert note_id is None
    assert (trace[-1]["tool"], trace[-1]["status"]) == ("write_note", "error")


@pytest.mark.parametrize("limit", ["MAX_STEPS", "TIMEOUT_SECONDS"])
def test_limits_give_504(client, analyst_headers, fake_rag, monkeypatch, limit):
    monkeypatch.setattr(agent_service, limit, 2 if limit == "MAX_STEPS" else 0)
    assert client.post("/agent/peer-note", json=BODY, headers=analyst_headers).status_code == 504


def test_unknown_company(client, analyst_headers, fake_rag):
    body = {**BODY, "ciks": [320193, 1]}
    assert client.post("/agent/peer-note", json=body, headers=analyst_headers).status_code == 404


def test_needs_two_companies(client, analyst_headers):
    body = {**BODY, "ciks": [320193]}
    assert client.post("/agent/peer-note", json=body, headers=analyst_headers).status_code == 422


def test_run_not_found(client, analyst_headers):
    assert client.get("/agent/runs/999999", headers=analyst_headers).status_code == 404


def test_compute_rank_directions():
    def company(ticker, margin, leverage):
        return {"ticker": ticker, "ratios": [
            {"fy": 2025, "net_margin": margin, "debt_to_equity": leverage, "revenue_growth": None}]}

    peers = [company("A", 0.1, 3.0), company("B", 0.3, 1.0)]
    assert [r["ticker"] for r in agent_service.compute_rank("net_margin", peers)] == ["B", "A"]
    assert [r["ticker"] for r in agent_service.compute_rank("debt_to_equity", peers)] == ["B", "A"]
    assert agent_service.compute_rank("revenue_growth", peers) == []


def source(source_id, ticker="AAPL", text="Revenue grew 12.5% on AI demand."):
    return {"source_id": source_id, "ticker": ticker, "text": text}


def test_summary_is_cited_to_the_passages_it_was_given(fake_rag):
    fake_rag.reply = "AI demand grew 12.5% and then 40% [9]."
    text, unknown = agent_service.summarise_company("AAPL", "AI", [source(2), source(5)], 60)
    assert text == "**AAPL:** AI demand grew 12.5% and then 40%. [2][5]"
    assert unknown == ["40%"]


def test_summary_without_evidence_has_no_citation(fake_rag):
    fake_rag.reply = "Not covered."
    assert "[" not in agent_service.summarise_company("AAPL", "AI", [source(1)], 60)[0]
    fake_rag.prompts.clear()
    assert "No relevant passage" in agent_service.summarise_company("INTC", "AI", [], 60)[0]
    assert fake_rag.prompts == []  # the LLM is not asked when there is nothing to read


def test_ratio_summary_is_plain_facts():
    rankings = {
        "net_margin": [{"ticker": "MSFT", "fy": 2026, "value": 0.403},
                       {"ticker": "GOOGL", "fy": 2025, "value": 0.3}],
        "debt_to_equity": [{"ticker": "GOOGL", "fy": 2025, "value": 0.4},
                           {"ticker": "MSFT", "fy": 2026, "value": 0.71}],
    }
    text = agent_service.ratio_summary(rankings)
    assert "MSFT is highest at 40.3% and GOOGL is lowest at 30.0%" in text
    assert "GOOGL is lowest at 0.40x and MSFT is highest at 0.71x" in text
    assert "MSFT FY2026, GOOGL FY2025" in text
