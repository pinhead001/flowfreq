"""Ontario's Unified Ontario Flood Method against its own verification table.

Sehgal (2016), Tables 11 and 12: eight stations, five return periods each, with the estimate
and its lower and upper limit in m3/s. The worked example of section 4.2 is station 02AE001.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from flowfreq.peak_sources import CFS_PER_CMS
from flowfreq.regression import ontario
from flowfreq.regression.equations import OutOfRangeError

PUBLISHED = pd.read_csv(
    Path(__file__).parent / "fixtures" / "canada_ffa" / "on_uofm_2016_table_12_verification.csv"
).set_index("station")
PERIODS = (2, 10, 25, 50, 100)


def published(station: str, prefix: str) -> list:
    return [float(PUBLISHED.loc[station, f"{prefix}{t}"]) for t in PERIODS]


def tolerance(value: float, rel: float) -> float:
    # Printed to the unit, or to two decimals below 3 m3/s, from inputs printed to two decimals.
    return rel * value + (0.5 if value > 3.0 else 0.006)


@pytest.mark.parametrize("station", list(PUBLISHED.index))
def test_verification_station(station: str) -> None:
    row = PUBLISHED.loc[station]
    # Two of the eight are at or just outside the calibration range (05QD017's water area of
    # 0.01 km2 is below the Boreal Shield minimum of 0.168); the thesis computes them anyway.
    table = ontario.estimate(
        row["region"],
        row["area_km2"],
        row["water_area_km2"],
        row["precipitation_mm"],
        allow_extrapolation=True,
    )
    assert list(table["return_period"]) == list(PERIODS)
    for ours, theirs in zip(table["flow_cms"], published(station, "q")):
        assert ours == pytest.approx(theirs, abs=tolerance(theirs, 0.006))
    # The thesis applies its rounded percentages (Table 10) to the rounded estimate.
    for ours, theirs in zip(table["lower_cms"], published(station, "low")):
        assert ours == pytest.approx(theirs, abs=2 * tolerance(theirs, 0.01))
    for ours, theirs in zip(table["upper_cms"], published(station, "up")):
        assert ours == pytest.approx(theirs, abs=2 * tolerance(theirs, 0.01))


def test_worked_example_02ae001() -> None:
    table = ontario.estimate("Boreal Shield", 605.47, 54.15, 827)
    assert [round(q) for q in table["flow_cms"]] == [56, 94, 113, 127, 139]
    assert table.attrs["lake_attenuation_index"] == pytest.approx(1 + 54.15 / 605.47)
    assert table.attrs["region"] == "BS"
    assert table.attrs["notes"] == []
    assert list(table.columns) == [
        "return_period",
        "aep",
        "flow_cms",
        "lower_cms",
        "upper_cms",
        "flow_cfs",
        "se_log10",
    ]
    assert table["flow_cfs"].iloc[0] == pytest.approx(table["flow_cms"].iloc[0] * CFS_PER_CMS)


def test_the_range_is_one_standard_error_as_table_10_prints_it() -> None:
    table = ontario.estimate("BS", 605.47, 54.15, 827).set_index("return_period")
    up = table["upper_cms"] / table["flow_cms"] - 1.0
    down = table["lower_cms"] / table["flow_cms"] - 1.0
    assert [round(100 * v) for v in up] == [44, 49, 52, 55, 57]
    assert [round(100 * v) for v in down] == [-31, -33, -34, -35, -36]
    mwp = ontario.estimate("MWP", 462.02, 4.90, 1071).set_index("return_period")
    assert [round(100 * v) for v in mwp["upper_cms"] / mwp["flow_cms"] - 1.0] == [
        40,
        46,
        50,
        53,
        57,
    ]


def test_lakes_and_wetlands_lower_the_flood() -> None:
    dry = ontario.estimate("MWP", 200.0, 1.0, 950.0)
    wet = ontario.estimate("MWP", 200.0, 40.0, 950.0)
    assert (wet["flow_cms"] < dry["flow_cms"]).all()
    assert ontario.lake_attenuation_index(200.0, 0.0) == 1.0


def test_outside_the_calibration_range() -> None:
    with pytest.raises(OutOfRangeError, match="A = 5000"):
        ontario.estimate("BS", 5000.0, 500.0, 850.0)
    with pytest.raises(OutOfRangeError, match="P = 700"):
        ontario.estimate("MWP", 200.0, 10.0, 700.0)
    table = ontario.estimate("MWP", 200.0, 10.0, 700.0, allow_extrapolation=True)
    assert any("extrapolation" in note for note in table.attrs["notes"])


def test_bad_input() -> None:
    with pytest.raises(ValueError, match="region"):
        ontario.estimate("Hudson Plains", 200.0, 10.0, 900.0)
    with pytest.raises(ValueError, match="return period"):
        ontario.estimate("BS", 200.0, 10.0, 900.0, return_periods=[200])
    with pytest.raises(ValueError, match="lakes and wetlands"):
        ontario.estimate("BS", 200.0, 300.0, 900.0)
    with pytest.raises(ValueError, match="drainage area"):
        ontario.estimate("BS", 0.0, 0.0, 900.0)
    with pytest.raises(ValueError, match="precipitation"):
        ontario.estimate("BS", 200.0, 10.0, -1.0)


def test_the_library_is_complete() -> None:
    library = ontario.load_library()
    assert set(library["regions"]) == {"BS", "MWP"}
    assert library["regions"]["BS"]["n_stations"] == 43
    assert library["regions"]["MWP"]["n_stations"] == 75
    for region in library["regions"].values():
        assert [e["return_period"] for e in region["equations"]] == list(PERIODS)
