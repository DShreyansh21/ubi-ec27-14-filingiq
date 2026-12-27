"""Pipeline logic that needs no network and no database."""
import json
from types import SimpleNamespace

import pytest

from pipelines import config, sec_client
from pipelines.run_all import plan_steps
from pipelines.silver import derive_liabilities, extract_tags, years_to_keep


def fact(val, fy, filed, start=None):
    row = {"form": "10-K", "fp": "FY", "end": f"{fy}-12-31", "val": val, "filed": filed, "accn": "x"}
    return {**row, "start": start} if start else row


def usd(*rows):
    return {"units": {"USD": list(rows)}}


def test_latest_filing_wins_and_quarters_are_dropped():
    gaap = {"Revenues": usd(
        fact(100, 2024, "2025-02-01", "2024-01-01"),
        fact(105, 2024, "2026-02-01", "2024-01-01"),  # restated later
        fact(30, 2024, "2026-03-01", "2024-10-01"),  # one quarter only
    )}
    assert extract_tags(gaap, ["Revenues"], is_flow=True)[2024]["val"] == 105


def test_first_tag_has_priority():
    gaap = {"A": usd(fact(1, 2024, "2025-01-01")), "B": usd(fact(2, 2024, "2026-01-01"),
                                                            fact(3, 2023, "2024-01-01"))}
    found = extract_tags(gaap, ["A", "B"], is_flow=False)
    assert (found[2024]["val"], found[2023]["val"]) == (1, 3)


def test_derived_liabilities_keep_lineage():
    gaap = {
        "LiabilitiesAndStockholdersEquity": usd(fact(500, 2024, "2025-01-01")),
        "StockholdersEquity": usd(fact(200, 2024, "2025-01-01")),
    }
    row = derive_liabilities(gaap)[2024]
    assert row["val"] == 300
    assert row["tag"].startswith("derived:")


def test_run_all_steps():
    assert plan_steps(True, True) == ["pipelines.silver", "pipelines.gold", "pipelines.lake"]
    assert plan_steps(False, False)[0] == "pipelines.bronze"
    assert plan_steps(False, False)[-2:] == ["pipelines.filings_embed", "pipelines.lake"]


def test_companies_and_years_can_be_chosen(monkeypatch):
    assert len(config.companies()) == 10
    monkeypatch.setenv("PIPELINE_COMPANIES", "aapl, MSFT")
    assert config.companies() == {"AAPL": 320193, "MSFT": 789019}
    monkeypatch.setenv("PIPELINE_COMPANIES", "TSLA")
    with pytest.raises(SystemExit):
        config.companies()

    facts = dict.fromkeys(range(2015, 2027))
    assert years_to_keep(facts) == [2021, 2022, 2023, 2024, 2025, 2026]
    monkeypatch.setenv("PIPELINE_YEARS", "2")
    monkeypatch.setenv("PIPELINE_TO_YEAR", "2024")
    assert years_to_keep(facts) == [2022, 2023, 2024]


def test_sec_client_sends_user_agent_waits_retries_and_logs(monkeypatch, tmp_path):
    sent, sleeps, statuses = [], [], [503, 200, 200]

    def fake_get(url, headers, timeout):
        sent.append(headers["User-Agent"])

        def raise_for_status():
            pass

        return SimpleNamespace(status_code=statuses.pop(0), raise_for_status=raise_for_status,
                               request=SimpleNamespace(headers=headers))

    monkeypatch.setenv("SEC_USER_AGENT", "Test test@example.com")
    monkeypatch.setattr(sec_client, "LOG_PATH", tmp_path / "log.jsonl")
    monkeypatch.setattr(sec_client.requests, "get", fake_get)
    monkeypatch.setattr(sec_client.time, "sleep", sleeps.append)
    sec_client.get("https://data.sec.gov/a")
    sec_client.get("https://data.sec.gov/b")

    log = (tmp_path / "log.jsonl").read_text()
    assert sent == ["Test test@example.com"] * 3
    assert "example.com" not in log  # the address itself is not logged
    assert max(sleeps) >= 2  # waited before the retry
    assert sec_client.summary(log.splitlines())["with_user_agent"] == 3


def test_sec_log_summary_finds_the_busiest_second():
    def entry(second):
        return json.dumps({"time": f"2026-12-27T10:00:{second:06.3f}+00:00", "status": 200,
                           "user_agent_sent": True})

    result = sec_client.summary([entry(0), entry(0.4), entry(0.9), entry(1.1), entry(5)])
    assert (result["requests"], result["max_per_second"]) == (5, 3)


def test_sec_client_needs_a_contact(monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "python-requests")
    with pytest.raises(SystemExit):
        sec_client.user_agent()
