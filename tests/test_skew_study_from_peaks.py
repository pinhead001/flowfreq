"""A regional skew study from peaks (``station_table``, ``peak_correlations``, ``fit_from_table``).

The peaks are HYDAT's at the crosswalk fixture's boundary stations. Nothing here is a
published skew: the tests check that the tool passes the stations to the study's own
functions unchanged.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from flowfreq import skew_study, wsc

_PEAKS = pd.read_csv(
    Path(__file__).parent / "fixtures" / "crosswalk" / "candidate_peaks.csv.gz",
    dtype={"site": str},
    parse_dates=["peak_date"],
)
_WSC = _PEAKS[_PEAKS["agency"] == "wsc"]
PEAKS = {
    site: pd.DataFrame(
        {"water_year": rows["peak_date"].dt.year, "peak_flow_cfs": rows["peak_flow_cfs"]}
    ).drop_duplicates("water_year")
    for site, rows in _WSC.groupby("site")
}
_LISTED = wsc.load_stations()
COORDINATES = {
    site: (float(_LISTED.at[site, "latitude"]), float(_LISTED.at[site, "longitude"]))
    for site in PEAKS
}


@pytest.fixture(scope="module")
def table() -> pd.DataFrame:
    return skew_study.station_table(PEAKS, COORDINATES, min_prl=20)


def test_station_table_rows_are_station_skew(table: pd.DataFrame) -> None:
    assert list(table.attrs["refused"]) == ["08NH021"]  # eleven peaks
    assert "under 20" in table.attrs["refused"]["08NH021"]
    assert len(table) == len(PEAKS) - 1
    site = "05AE027"
    direct = skew_study.station_skew(site, PEAKS[site].assign(qualification_code=""))
    assert table.at[site, "skew"] == pytest.approx(direct.skew)
    assert table.at[site, "prl"] == pytest.approx(direct.prl)
    assert (table.at[site, "latitude"], table.at[site, "longitude"]) == COORDINATES[site]


def test_fit_from_table_is_the_study_fit(table: pd.DataFrame) -> None:
    independent = skew_study.fit_from_table(table)
    direct = skew_study.fit_regional_skew(table["skew"], table["prl"])
    assert independent.summary() == pytest.approx(direct.summary())
    correlated = skew_study.fit_from_table(table, skew_study.PNW_CORRELATION_MODEL)
    # Correlated stations carry less information: the constant is less certain.
    assert correlated.summary()["sd_constant"] > independent.summary()["sd_constant"]


def test_peak_correlations(table: pd.DataFrame) -> None:
    pairs = skew_study.peak_correlations(PEAKS, COORDINATES, min_concurrent=40)
    assert set(pairs.columns) == {
        "site_a",
        "site_b",
        "distance_miles",
        "correlation",
        "n_concurrent",
    }
    assert len(pairs) > 3 and (pairs["n_concurrent"] >= 40).all()
    assert pairs["correlation"].between(-1, 1).all() and (pairs["distance_miles"] > 0).all()
    row = pairs.iloc[0]
    both = PEAKS[row["site_a"]].merge(PEAKS[row["site_b"]], on="water_year")
    expected = np.corrcoef(np.log10(both["peak_flow_cfs_x"]), np.log10(both["peak_flow_cfs_y"]))
    assert row["correlation"] == pytest.approx(expected[0, 1])
    assert skew_study.peak_correlations(PEAKS, COORDINATES, min_concurrent=500).empty


def test_bad_input(table: pd.DataFrame) -> None:
    with pytest.raises(KeyError):
        skew_study.station_table(PEAKS, {})
    with pytest.raises(ValueError, match="cannot fit"):
        skew_study.fit_from_table(table.head(2))
