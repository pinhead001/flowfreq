"""New Brunswick's 2011 regional equations, refitted from the report's own tables.

Aucoin and others (2011) print each station's drainage area (Table 1) and GEV parameters
(Table 6), and the regressions of the GEV quantiles on area (Table 7). Refitting from the
first two reproduces the third, which checks both the transcription and the form.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from flowfreq.regression import new_brunswick as nb
from flowfreq.regression.equations import OutOfRangeError

STATIONS = pd.read_csv(
    Path(__file__).parent / "fixtures" / "canada_ffa" / "nb_aucoin_2011_tables_1_and_6.csv"
)


def area_only(period: int) -> dict:
    (equation,) = [
        e
        for e in nb.load_library()["equations"]
        if e.get("return_period") == period and e["predictors"] == "area"
    ]
    return equation


@pytest.mark.parametrize("period", nb.RETURN_PERIODS)
def test_area_only_equations_refit_from_the_station_tables(period: int) -> None:
    assert len(STATIONS) == 56
    # The report's GEV (its equation 4): F(x) = exp(-(1 + shape (x - loc) / scale) ** (-1 / shape)).
    y = -np.log(1.0 - 1.0 / period)
    shape = STATIONS["gev_shape"]
    quantile = STATIONS["gev_location"] + STATIONS["gev_scale"] / shape * (y**-shape - 1.0)
    slope, intercept = np.polyfit(np.log(STATIONS["drainage_area_km2"]), np.log(quantile), 1)
    printed = area_only(period)
    assert slope == pytest.approx(printed["b1"], abs=0.0006)  # printed to three decimals
    assert np.exp(intercept) == pytest.approx(printed["a"], rel=0.002)


def test_table_7_as_printed() -> None:
    assert (area_only(100)["a"], area_only(100)["b1"]) == (1.580312, 0.824)
    table = nb.estimate(1000.0)
    assert list(table["return_period"]) == [2, 10, 20, 50, 100]
    assert table["flow_cms"].iloc[-1] == pytest.approx(1.580312 * 1000.0**0.824)
    two = nb.estimate(1000.0, 1100.0, return_periods=[100])
    assert two["flow_cms"].iloc[0] == pytest.approx(7.0216e-08 * 1000.0**0.886 * 1100.0**2.360)
    assert two["predictors"].iloc[0] == "area_precipitation"
    assert nb.mean_annual_flood(1000.0) == pytest.approx(0.463476 * 1000.0**0.884)


def test_it_says_the_flood_is_daily_and_gives_no_limits() -> None:
    table = nb.estimate(500.0)
    assert table.attrs["flow_kind"] == "daily mean flood, not an instantaneous peak"
    assert not [c for c in table.columns if "lower" in c or "upper" in c]
    assert "no limits" in table.attrs["notes"][-1]


def test_range_of_application() -> None:
    with pytest.raises(OutOfRangeError, match="DA = 2"):
        nb.estimate(2.0)
    with pytest.raises(OutOfRangeError, match="MAP = 800"):
        nb.estimate(500.0, 800.0)
    with pytest.raises(OutOfRangeError):
        nb.mean_annual_flood(50000.0)
    table = nb.estimate(2.0, allow_extrapolation=True)
    assert "extrapolation" in table.attrs["notes"][0]


def test_bad_input() -> None:
    with pytest.raises(ValueError, match="return period"):
        nb.estimate(500.0, return_periods=[25])
    with pytest.raises(ValueError, match="DA must be positive"):
        nb.estimate(-1.0)
