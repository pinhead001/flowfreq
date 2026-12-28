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
