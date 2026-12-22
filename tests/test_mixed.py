"""Mixed populations: seasonal maxima and the probability union."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from flowfreq.mixed import combine, seasonal_maxima


def lognormal(mean, sd):
    return lambda flow: float(norm.sf((math.log10(flow) - mean) / sd))


def quantile(mean, sd, aep):
    return 10 ** (mean + sd * norm.isf(aep))


CURVE, STEEP = lognormal(3.0, 0.2), lognormal(2.6, 0.45)
SEASONS = {"rain": [10, 11, 12, 1, 2, 3], "melt": [4, 5, 6, 7, 8, 9]}


def test_two_identical_populations():
    out = combine({"a": CURVE, "b": CURVE}, [0.01])
    assert CURVE(out.loc[0.01, "flow"]) == pytest.approx(1 - 0.99**0.5, rel=1e-9)


def test_a_negligible_population_changes_nothing():
    out = combine({"a": CURVE, "b": lambda flow: 0.0}, [0.5, 0.01, 0.002])
    expected = [quantile(3.0, 0.2, a) for a in (0.5, 0.01, 0.002)]
    assert out["flow"].to_numpy() == pytest.approx(expected, rel=1e-9)


def test_union_exceeds_both_and_is_not_their_mean():
    qa, qb = quantile(3.0, 0.2, 0.002), quantile(2.6, 0.45, 0.002)
    flow = combine({"a": CURVE, "b": STEEP}, [0.002]).loc[0.002, "flow"]
    assert flow > max(qa, qb)
    assert flow != pytest.approx((qa + qb) / 2, rel=0.01)


def test_the_published_merced_river_example():
    """Crippen (1978, USGS OFR 78-352), Merced River at Happy Isles Bridge: at 2,000 cfs
    snowmelt 0.760 and storm 0.116 combine to 0.788, a recurrence interval of 1.27 years."""
    snowmelt = lognormal(math.log10(2000) + 0.15 * norm.ppf(0.760), 0.15)
    storm = lognormal(math.log10(2000) + 0.5 * norm.ppf(0.116), 0.5)
    assert (snowmelt(2000), storm(2000)) == pytest.approx((0.760, 0.116))
    out = combine({"snowmelt": snowmelt, "storm": storm}, [0.788])
    assert out.loc[0.788, "flow"] == pytest.approx(2000, rel=5e-4)
    assert 1 / 0.788 == pytest.approx(1.27, abs=0.005)


def test_union_matches_a_simulated_record():
    rng = np.random.default_rng(5)
    n = 2_000_000
    larger = np.maximum(rng.normal(3.0, 0.2, n), rng.normal(2.6, 0.45, n))
    flow = combine({"a": CURVE, "b": STEEP}, [0.01]).loc[0.01, "flow"]
    assert np.mean(larger > math.log10(flow)) == pytest.approx(0.01, rel=0.03)


def test_no_confidence_limits():
    out = combine({"a": CURVE}, [0.01])
    assert list(out.columns) == ["flow", "p_a"]
    assert "no confidence limits" in out.attrs["caution"]


def test_combine_refusals():
    with pytest.raises(ValueError, match="no curves"):
        combine({}, [0.01])
    with pytest.raises(ValueError, match="in \\(0, 1\\)"):
        combine({"a": CURVE}, [1.0])
    with pytest.raises(ValueError, match="exceedance probability"):
        combine({"a": lambda flow: 1.2}, [0.01])
    with pytest.raises(ValueError, match="no flow at"):
        combine({"a": lambda flow: 0.001}, [0.01])


@pytest.fixture
def daily():
    days = pd.date_range("2000-10-01", "2003-09-30")
    flow = pd.Series(100.0, index=days)
    flow["2000-12-05"], flow["2001-05-20"] = 900.0, 400.0
    flow["2001-10-01"], flow["2001-09-30"] = 700.0, 650.0
    return flow


def test_seasonal_maxima_by_water_year(daily):
    out = seasonal_maxima(daily, SEASONS)
    assert out.index.tolist() == [2001, 2002, 2003]
    assert out.loc[2001].to_dict() == {"rain": 900.0, "melt": 650.0}
    assert out.loc[2002, "rain"] == 700.0
    assert "daily mean" in out.attrs["caution"]


def test_a_season_across_october_1_is_split_by_water_year(daily):
    seasons = {"fall": [9, 10, 11], "rest": [12, 1, 2, 3, 4, 5, 6, 7, 8]}
    out = seasonal_maxima(daily, seasons)
    assert out.loc[2001, "fall"] == 650.0 and out.loc[2002, "fall"] == 700.0


def test_an_incomplete_season_is_missing(daily):
    daily = daily.drop(pd.date_range("2002-05-01", "2002-05-03"))
    assert np.isnan(seasonal_maxima(daily, SEASONS).loc[2002, "melt"])
    assert seasonal_maxima(daily, SEASONS, max_missing_days=3).loc[2002, "melt"] == 100.0


def test_a_partial_first_year_is_missing(daily):
    out = seasonal_maxima(daily["2001-01-01":], SEASONS)
    assert np.isnan(out.loc[2001, "rain"]) and out.loc[2001, "melt"] == 650.0


def test_seasonal_refusals(daily):
    with pytest.raises(ValueError, match="each month"):
        seasonal_maxima(daily, {"rain": [10, 11], "melt": [4, 5]})
    with pytest.raises(TypeError, match="DatetimeIndex"):
        seasonal_maxima(daily.reset_index(drop=True), SEASONS)
    with pytest.raises(ValueError, match="twice"):
        seasonal_maxima(pd.concat([daily, daily.head(1)]), SEASONS)
