import pytest
import requests

from ai import agent_service
from backend.db import get_connection

BODY = {"ciks": [320193, 789019, 1652044], "focus": "AI investment and competition risks"}
STEPS = ["get_ratios", "compute_rank", "search_filings", "save_note_draft"]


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
    assert all(t["status"] == "ok" and t["chosen_by"] == "model" for t in trace)
    assert note["by_agent"] is True

    saved = client.get(f"/agent/runs/{note['id']}", headers=analyst_headers).json()
    assert saved["trace"] == trace
    audit = client.get(f"/notes/{note['id']}/audit", headers=analyst_headers).json()
    assert [(a["action"], a["username"]) for a in audit] == [("create", "analyst")]


def test_agent_note_needs_approver(client, analyst_headers, approver_headers, fake_rag):
    note_id = client.post("/agent/peer-note", json=BODY, headers=analyst_headers).json()["note"]["id"]
    client.post(f"/notes/{note_id}/submit", headers=analyst_headers)
    assert client.post(f"/notes/{note_id}/publish", headers=analyst_headers).status_code == 403
    assert client.post(f"/notes/{note_id}/publish", headers=approver_headers).status_code == 200


def run(client, headers):
    return client.post("/agent/peer-note", json=BODY, headers=headers)


def tools(resp):
    return [(t["tool"], t["chosen_by"]) for t in resp.json()["trace"]]


def test_model_decides_order_and_arguments(client, analyst_headers, fake_rag):
    """Another plan from the model gives another run: search first and twice, rank only leverage."""
    fake_rag.plan = [("search_filings", "debt covenants"), ("get_ratios", ""),
                     ("search_filings", "borrowing"), ("compute_rank", "debt_to_equity"),
                     ("save_note_draft", "")]
    resp = run(client, analyst_headers)
    trace = resp.json()["trace"]
    assert [t["tool"] for t in trace] == [
        "search_filings", "get_ratios", "search_filings", "compute_rank", "save_note_draft"]
    assert trace[0]["input"]["query"] == "debt covenants"
    assert trace[3]["input"] == {"metric": "debt_to_equity"}
    assert "Net margin: 1." not in resp.json()["note"]["body"]


def test_model_is_only_offered_tools_that_make_sense(client, analyst_headers, fake_rag):
    run(client, analyst_headers)
    assert fake_rag.offered == [
        ["get_ratios", "search_filings"],
        ["compute_rank", "search_filings"],
        ["compute_rank", "search_filings"],
        ["compute_rank", "search_filings", "save_note_draft"],
    ]


@pytest.mark.parametrize("bad", ["not json", '{"tool": "publish_note", "argument": ""}', "[]"])
def test_unusable_choice_falls_back_and_is_marked(client, analyst_headers, fake_rag, bad):
    fake_rag.plan = [bad, *fake_rag.plan[1:]]
    resp = run(client, analyst_headers)
    assert resp.status_code == 201
    assert tools(resp)[0] == ("get_ratios", "fallback")


def test_tool_error_is_reported_to_the_model(client, analyst_headers, fake_rag, monkeypatch):
    real, calls = agent_service.search_filings, []

    def flaky(query, ciks):
        calls.append(query)
        if len(calls) == 1:
            raise RuntimeError("database busy")
        return real(query, ciks)

    monkeypatch.setattr(agent_service, "search_filings", flaky)
    fake_rag.plan.insert(3, ("search_filings", "AI competition"))
    resp = run(client, analyst_headers)
    assert resp.status_code == 201
    assert [t["status"] for t in resp.json()["trace"]] == ["ok", "ok", "error", "ok", "ok"]


def test_tool_that_keeps_failing_stops_the_run(client, analyst_headers, fake_rag, monkeypatch):
    def broken(ciks, years):
        raise RuntimeError("no database")

    monkeypatch.setattr(agent_service, "get_ratios", broken)
    fake_rag.plan = [("get_ratios", "")] * 5
    resp = run(client, analyst_headers)
    assert resp.status_code == 502
    assert resp.json()["error"] == "agent_failed"


def test_steps_run_out_only_after_the_note_is_saved(client, analyst_headers, fake_rag):
    """A model that never wants to save is forced to finish inside the step limit."""
    fake_rag.plan = [("get_ratios", ""), ("search_filings", "a"), ("search_filings", "b"),
                     *[("compute_rank", m) for m in agent_service.METRICS], ("save_note_draft", "")]
    resp = run(client, analyst_headers)
    assert resp.status_code == 201
    assert len(resp.json()["trace"]) <= agent_service.MAX_STEPS


def test_llm_down_gives_503_and_keeps_trace(client, analyst_headers, fake_rag, monkeypatch):
    def broken(*args):
        raise requests.ConnectionError("refused")

    monkeypatch.setattr(agent_service, "summarise_company", broken)
    assert run(client, analyst_headers).status_code == 503
    note_id, trace = last_trace()
    assert note_id is None
    assert (trace[-1]["tool"], trace[-1]["status"]) == ("save_note_draft", "error")


@pytest.mark.parametrize("limit, value", [("MAX_STEPS", 0), ("TIMEOUT_SECONDS", 0)])
def test_limits_give_504(client, analyst_headers, fake_rag, monkeypatch, limit, value):
    monkeypatch.setattr(agent_service, limit, value)
    assert run(client, analyst_headers).status_code == 504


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


def test_search_results_are_merged_and_numbered():
    def found(label, score, ticker="AAPL"):
        return {"label": label, "score": score, "ticker": ticker}

    old = [found("a", 0.5), found("b", 0.4)]
    merged = agent_service.merge_sources(old, [found("a", 0.5), found("c", 0.9), found("d", 0.3, "MSFT")])
    assert [(s["source_id"], s["label"]) for s in merged] == [(1, "c"), (2, "a"), (3, "d")]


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


def test_same_company_twice_is_rejected(client, analyst_headers):
    body = {**BODY, "ciks": [320193, 320193]}
    assert client.post("/agent/peer-note", json=body, headers=analyst_headers).status_code == 422


def test_failed_run_can_be_read(client, analyst_headers, fake_rag, monkeypatch):
    def broken(ciks, years):
        raise RuntimeError("no database")

    monkeypatch.setattr(agent_service, "get_ratios", broken)
    fake_rag.plan = [("get_ratios", "")] * 5
    run(client, analyst_headers)
    assert client.get("/agent/failed-runs").status_code == 401
    newest = client.get("/agent/failed-runs?limit=1", headers=analyst_headers).json()[0]
    assert [t["status"] for t in newest["trace"]] == ["error", "error"]


def test_note_keeps_its_trace_when_the_last_write_fails(client, analyst_headers, fake_rag, monkeypatch):
    real, calls = agent_service.save_trace, []

    def fails_at_the_end(run_id, trace):
        calls.append(run_id)
        if len(calls) > 1:
            raise RuntimeError("connection lost")
        real(run_id, trace)

    monkeypatch.setattr(agent_service, "save_trace", fails_at_the_end)
    assert run(client, analyst_headers).status_code == 500
    note_id, trace = last_trace()
    assert note_id is not None
    assert [t["tool"] for t in trace] == ["get_ratios", "compute_rank", "search_filings"]
