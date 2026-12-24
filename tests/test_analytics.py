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
    assert len(checks) == 6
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