from deltalake import DeltaTable

from pipelines import lake


def test_delta_tables_are_overwritten_not_duplicated(monkeypatch, tmp_path):
    monkeypatch.setattr(lake, "LAKE_DIR", tmp_path)
    lake.main()
    first = {name: DeltaTable(str(tmp_path / name)).count() for name in lake.TABLES}
    lake.main()
    second = {name: DeltaTable(str(tmp_path / name)).count() for name in lake.TABLES}
    assert first == second
    assert first["gold/peer_comparison"] == 10
    assert first["gold/annual_ratios"] >= 50
