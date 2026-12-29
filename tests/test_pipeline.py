"""Pipeline logic that needs no network and no database."""
import json
from types import SimpleNamespace

import pytest

from backend.db import get_connection
from pipelines import config, quality, sec_client
from pipelines.filings_download import annual_report_link, latest_10k
from pipelines.filings_extract import find_section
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
    assert plan_steps(True, True) == [
        "pipelines.silver", "pipelines.gold", "pipelines.lake", "pipelines.quality"]
    assert plan_steps(False, False)[0] == "pipelines.bronze"
    assert plan_steps(False, False)[-3:] == ["pipelines.filings_embed", "pipelines.lake", "pipelines.quality"]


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


LONG = "The company could be harmed by many events. " * 60


def test_section_with_item_numbers():
    text = f"Item 1A. Risk Factors 5\nItem 1B. x\nItem 1A. Risk Factors\n{LONG}\nItem 1B. Unresolved"
    content, way = find_section("1A", text)
    assert way == "items"
    assert content.count("could be harmed") == 60  # the chapter, not the table of contents


def test_section_with_plain_headings():
    """Intel: chapters have a heading but no item number."""
    text = (
        "Management's Discussion and Analysis\n14\nRisk Factors\n31\nSales and Marketing\n45\n"
        f"Management's Discussion and Analysis\nMDA {LONG}\nRisk Factors and Other Key Information\n"
        f"Risk Factors\nRISK {LONG} See the risk factors above.\nSales and Marketing\nMore text"
    )
    risks, risks_way = find_section("1A", text)
    discussion, discussion_way = find_section("7", text)
    assert (risks_way, discussion_way) == ("headings", "headings")
    assert "RISK" in risks and "MDA" not in risks
    assert "MDA" in discussion and "RISK" not in discussion


def test_discussion_in_the_annual_report_exhibit():
    """IBM: Item 7 only refers to the annual report, which is Exhibit 13."""
    text = ("Item 7. Management's Discussion and Analysis: Refer to pages 6 to 38 of the Annual Report.\n"
            "Item 7A. Market Risk")
    exhibit = f"MANAGEMENT DISCUSSION\nManagement Discussion\n{LONG}\nReport of Management\nother"
    assert find_section("7", text, exhibit)[1] == "exhibit"
    assert find_section("7", text) == ("", "missing")


def test_annual_report_link():
    row = b"<tr><td>(13)</td><td>Annual Report to Security Holders</td><td><a href='%s'>13</a></td></tr>"
    assert annual_report_link(b"<table>" + row % b"ibm_d2.htm" + b"</table>") == "ibm_d2.htm"
    assert annual_report_link(b"<table>" + row % b"https://sec.gov/old.htm" + b"</table>") is None
    assert annual_report_link(b"<p>nothing</p>") is None


def test_last_year_also_limits_the_filings():
    recent = {"form": ["10-K", "10-Q", "10-K", "10-K"], "accessionNumber": list("abcd"),
              "primaryDocument": list("abcd"),
              "reportDate": ["2025-12-31", "2025-09-30", "2024-12-31", "2023-12-31"]}
    found = latest_10k({"filings": {"recent": recent}}, 2, to_year=2024)
    assert [f["accession_number"] for f in found] == ["c", "d"]


@pytest.fixture
def rollback():
    """Change data freely: everything is undone after the test."""
    conn = get_connection()
    with conn.cursor() as cur:
        yield cur
    conn.rollback()
    conn.close()


def checks(cur, **options):
    return {name: (passed, details) for name, passed, details in quality.run_quality_checks(cur, **options)}


def test_quality_passes_on_complete_data(rollback):
    assert all(passed for passed, _ in checks(rollback).values())


def test_missing_section_fails_the_check(rollback):
    rollback.execute("DELETE FROM filing_sections WHERE cik = 50863 AND section = '1A'")
    passed, details = checks(rollback)["filing_sections_complete"]
    assert not passed
    assert "INTC 1A: 0 of 2" in details["missing"]
    assert "filing_sections_complete" not in checks(rollback, with_filings=False)


def test_missing_and_empty_years_fail_the_check(rollback):
    rollback.execute(
        "DELETE FROM ratios r WHERE cik = 320193 AND fy = (SELECT max(fy) FROM ratios WHERE cik = r.cik)"
    )
    rollback.execute("UPDATE ratios SET net_margin = NULL WHERE cik = 789019")
    details = checks(rollback)["five_years_of_ratios"][1]
    assert "AAPL: 4 of 5 years" in details["incomplete_companies"]
    assert "MSFT: empty ratio" in details["incomplete_companies"]


def test_failed_check_stops_the_run(monkeypatch):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT coalesce(max(id), 0) FROM data_quality_checks")
        last = cur.fetchone()[0]
    failing = [("units_are_usd", False, {})]
    monkeypatch.setattr(quality, "run_quality_checks", lambda cur, with_filings: failing)
    try:
        with pytest.raises(SystemExit, match="units_are_usd"):
            quality.main()
        with get_connection() as conn, conn.cursor() as cur:  # the result is stored all the same
            cur.execute("SELECT passed FROM data_quality_checks WHERE id > %s", (last,))
            assert cur.fetchall() == [(False,)]
    finally:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM data_quality_checks WHERE id > %s", (last,))
