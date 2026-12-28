"""The coverage table of Canadian regional regression equations."""

from __future__ import annotations

import importlib

from flowfreq.regression import canada, library


def test_every_province_and_territory_has_a_row() -> None:
    table = canada.coverage()
    assert sorted(table["code"]) == sorted(
        ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"]
    )
    assert set(table["status"]) == {"built", "partial", "none"}
    assert table.attrs["checked"] == "2026-12-28"
    assert (table["note"].str.len() > 0).all()


def test_built_rows_name_a_module_that_estimates() -> None:
    table = canada.coverage()
    built = table[table["status"] == "built"]
    assert sorted(built["code"]) == ["BC", "NB", "NL", "ON"]
    for where in built["where"]:
        assert callable(importlib.import_module(where).estimate)
    assert (table.loc[table["status"] == "none", "where"] == "").all()


def test_partial_rows_point_at_a_library_that_holds_the_study() -> None:
    table = canada.coverage().set_index("code")
    for code, state, report in (("MB", "MN", "2019-5012"), ("YT", "AK", "2016-5024")):
        assert f"'{state}'" in table.loc[code, "where"]
        assert report in table.loc[code, "source"]
        cited = " ".join(r["citation"] for r in library.load_state(state).source_reports)
        assert report in cited


def test_estimate_dispatches_to_the_province() -> None:
    from flowfreq.regression import canada, new_brunswick, ontario

    by_code = canada.estimate("nb", drainage_area_km2=500.0)
    direct = new_brunswick.estimate(500.0)
    assert by_code["flow_cms"].tolist() == direct["flow_cms"].tolist()
    assert by_code.attrs["jurisdiction"] == "NB"
    ontario_table = canada.estimate(
        "ON", region="BS", drainage_area_km2=500.0, water_area_km2=25.0, precipitation_mm=800.0
    )
    assert ontario_table["flow_cms"].tolist() == (
        ontario.estimate("BS", 500.0, 25.0, 800.0)["flow_cms"].tolist()
    )


def test_estimate_refuses_a_jurisdiction_without_equations() -> None:
    import pytest

    from flowfreq.regression import canada

    with pytest.raises(LookupError, match="Alberta.*runoff_supply_bound"):
        canada.estimate("AB", drainage_area_km2=100.0)
    with pytest.raises(ValueError, match="not a Canadian province"):
        canada.estimate("WA")
