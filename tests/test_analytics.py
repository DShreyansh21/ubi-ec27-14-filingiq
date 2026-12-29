import pytest

from backend.db import get_connection


def test_requires_login(client):
    assert client.get("/companies").status_code == 401


def test_companies(client, analyst_headers):
    assert len(client.get("/companies", headers=analyst_headers).json()) == 10


def test_company_ratios(client, analyst_headers):
    data = client.get("/companies/320193/ratios", headers=analyst_headers).json()
    assert data["ticker"] == "AAPL"
    assert len(data["ratios"]) == 5


def test_unknown_company(client, analyst_headers):
    assert client.get("/companies/1/ratios", headers=analyst_headers).status_code == 404


def test_peers_compare(client, analyst_headers):
    resp = client.get("/peers/compare?ciks=320193,789019", headers=analyst_headers)
    assert len(resp.json()) == 2


def test_peers_bad_input(client, analyst_headers):
    assert client.get("/peers/compare?ciks=abc", headers=analyst_headers).status_code == 400


def test_data_quality_all_pass(client, analyst_headers):
    checks = client.get("/data-quality", headers=analyst_headers).json()
    assert len(checks) == 7
    assert all(c["passed"] for c in checks)


@pytest.mark.parametrize("cik", [320193, 789019, 1018724])  # AAPL, MSFT, AMZN
def test_net_margin_matches_hand_calc(cik):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
              (SELECT value FROM financial_facts WHERE cik=%s AND fy=2025 AND concept='net_income'),
              (SELECT value FROM financial_facts WHERE cik=%s AND fy=2025 AND concept='revenue'),
              (SELECT net_margin FROM ratios WHERE cik=%s AND fy=2025)
            """,
            (cik, cik, cik),
        )
        net_income, revenue, stored = cur.fetchone()
    assert abs(float(net_income) / float(revenue) - float(stored)) < 1e-9


def test_ratio_history(client, analyst_headers):
    rows = client.get("/ratios", headers=analyst_headers).json()
    assert len(rows) == 50
    apple = [r["fy"] for r in rows if r["cik"] == 320193]
    assert apple == sorted(apple) and len(apple) == 5


def test_csv_export(client, analyst_headers):
    resp = client.get("/ratios/export?ciks=320193", headers=analyst_headers)
    lines = resp.text.strip().split("\n")
    assert "attachment" in resp.headers["content-disposition"]
    assert lines[0].startswith("ticker,name,cik,fiscal_year")
    assert len(lines) == 6
    assert client.get("/ratios/export?ciks=x", headers=analyst_headers).status_code == 400


def test_definitions_mapping_and_facts(client, analyst_headers):
    keys = {d["key"] for d in client.get("/ratios/definitions", headers=analyst_headers).json()}
    assert keys == {"net_margin", "debt_to_equity", "revenue_growth"}
    concepts = {m["concept"] for m in client.get("/concepts/mapping", headers=analyst_headers).json()}
    assert len(concepts) == 6
    facts = client.get("/companies/320193/facts", headers=analyst_headers).json()
    assert {f["concept"] for f in facts} == concepts


def test_cors_and_request_id(client):
    resp = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert resp.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert resp.headers["x-request-id"]


def test_unexpected_error_is_json_500(client, analyst_headers, monkeypatch):
    def broken():
        raise RuntimeError("secret detail")

    monkeypatch.setattr("backend.services.ratios_service.list_companies", broken)
    headers = {**analyst_headers, "Origin": "http://localhost:5173", "X-Request-ID": "abc"}
    resp = client.get("/companies", headers=headers)
    assert resp.status_code == 500
    assert resp.json() == {
        "error": "server_error", "message": "Something went wrong on the server",
        "request_id": "abc", "details": [],
    }
    assert resp.headers["access-control-allow-origin"] == "http://localhost:5173"
