"""Pipeline logic that needs no network and no database."""
from pipelines.run_all import plan_steps
from pipelines.silver import derive_liabilities, extract_tags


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
    assert plan_steps(True, True) == ["pipelines.silver", "pipelines.gold"]
    assert plan_steps(False, False)[0] == "pipelines.bronze"
    assert plan_steps(False, False)[-1] == "pipelines.filings_embed"
