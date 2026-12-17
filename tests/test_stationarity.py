"""Stationarity screening (roadmap section 6.1; methow item 8) and the mixed-population
seasonality screen (methow item 9).

Reference values are computed by hand from the textbook formulas (Mann 1945, Kendall 1975,
Sen 1968, Pettitt 1979, Hamed and Rao 1998) or cross-checked against scipy.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from flowfreq.stationarity import (
    mann_kendall,
    mixed_population_screen,
    pettitt,
    sens_slope,
    spearman_trend,
    stationarity_screen,
)


def test_mann_kendall_increasing_series_by_hand() -> None:
    r = mann_kendall([1.0, 2.0, 3.0, 4.0, 5.0])
    assert r.s == 10
    assert r.var_s == pytest.approx(5 * 4 * 15 / 18)
    z = (10 - 1) / math.sqrt(5 * 4 * 15 / 18)
    assert r.z == pytest.approx(z)
    assert r.p_value == pytest.approx(2 * (1 - stats.norm.cdf(z)))
    assert r.tau == pytest.approx(1.0)
    assert r.trend == "increasing"


def test_mann_kendall_tie_correction() -> None:
    x = [1.0, 2.0, 2.0, 3.0, 3.0, 3.0]
    r = mann_kendall(x)
    n = 6
    ties = (2 * 1 * 9) + (3 * 2 * 11)  # sum t (t-1) (2t+5) over tie groups of 2 and 3
    assert r.var_s == pytest.approx((n * (n - 1) * (2 * n + 5) - ties) / 18)
    # Without ties the statistic agrees with scipy's Kendall tau.
    y = np.random.default_rng(1).normal(size=30)
    tau, _ = stats.kendalltau(np.arange(30), y)
    assert mann_kendall(y).tau == pytest.approx(tau)


def test_mann_kendall_no_trend_and_decreasing() -> None:
    assert mann_kendall([3.0, 1.0, 3.0, 1.0, 3.0, 1.0]).trend == "no trend"
    assert mann_kendall(np.arange(20.0)[::-1]).trend == "decreasing"


def test_hamed_rao_inflates_the_variance_for_autocorrelated_series() -> None:
    rng = np.random.default_rng(4)
    e = rng.normal(size=200)
    x = np.zeros(200)
    for t in range(1, 200):
        x[t] = 0.7 * x[t - 1] + e[t]  # AR(1), no trend
    plain = mann_kendall(x)
    corrected = mann_kendall(x, method="hamed_rao")
    assert corrected.var_s > plain.var_s
    assert corrected.p_value > plain.p_value
    white = rng.normal(size=200)
    ratio = mann_kendall(white, method="hamed_rao").var_s / mann_kendall(white).var_s
    assert 0.7 < ratio < 1.5


def test_sens_slope_by_hand() -> None:
    years = np.array([2000, 2001, 2002, 2003, 2004])
    x = np.array([1.0, 3.0, 2.0, 5.0, 4.0])
    slopes = [(x[j] - x[i]) / (years[j] - years[i]) for i in range(5) for j in range(i + 1, 5)]
    slope, intercept = sens_slope(x, years)
    assert slope == pytest.approx(np.median(slopes))
    assert intercept == pytest.approx(np.median(x - slope * years))


def test_spearman_matches_scipy() -> None:
    y = np.random.default_rng(2).normal(size=25) + 0.05 * np.arange(25)
    rho, p = spearman_trend(y)
    ref = stats.spearmanr(np.arange(25), y)
    assert rho == pytest.approx(ref.statistic) and p == pytest.approx(ref.pvalue)


def test_pettitt_step_change_by_hand() -> None:
    x = [1.0] * 5 + [5.0] * 5
    r = pettitt(x, years=range(1990, 2000))
    assert r.index == 5 and r.year == 1995  # first year of the second segment
    assert r.k == 25  # t (n - t) for a clean step
    assert r.p_value == pytest.approx(2 * math.exp(-6 * 25**2 / (10**3 + 10**2)))
    assert r.shift == "up"


def test_screen_summarizes_and_flags() -> None:
    years = np.arange(1960, 2020)
    rng = np.random.default_rng(5)
    flat = pd.Series(np.exp(rng.normal(8, 0.4, 60)), index=years)
    out = stationarity_screen(flat)
    assert set(out) >= {"n", "mann_kendall", "sens_slope_log10_per_year", "spearman", "pettitt",
                        "flags"}  # fmt: skip
    assert out["n"] == 60 and out["flags"] == []
    stepped = flat.copy()
    stepped.loc[1990:] *= 3.0
    flagged = stationarity_screen(stepped)
    assert any("change point" in f for f in flagged["flags"])
    assert flagged["pettitt"]["year"] in range(1985, 1996)


@pytest.mark.parametrize("bad", [[1.0, 2.0], [1.0, float("nan"), 2.0, 3.0]])
def test_screen_refuses_short_or_missing_series(bad) -> None:
    with pytest.raises(ValueError):
        mann_kendall(bad)


def test_mixed_population_screen() -> None:
    snow = pd.to_datetime([f"{y}-05-20" for y in range(1980, 2010)])
    out = mixed_population_screen(snow)
    assert out["cool_season_share"] == 0.0 and not out["mixed"]
    mixed_dates = pd.to_datetime(
        [f"{y}-05-20" for y in range(1980, 1995)] + [f"{y}-11-15" for y in range(1995, 2010)]
    )
    out = mixed_population_screen(mixed_dates)
    assert out["cool_season_share"] == pytest.approx(0.5)
    assert out["mixed"] and "mixed" in out["message"]
    # The circular mean date's concentration drops when peaks split between seasons.
    assert mixed_population_screen(snow)["concentration"] > out["concentration"]


# ----------------------------------------------------------------------------
# Field significance and CUSUM (roadmap section 6.1)
# ----------------------------------------------------------------------------


def test_benjamini_hochberg_by_hand() -> None:
    from flowfreq.stationarity import field_significance

    p = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216]
    out = field_significance(p, alpha=0.05)
    # BH: largest k with p_(k) <= k alpha / m is k = 2 (0.008 <= 0.01; 0.039 > 0.015).
    assert out["fdr_reject"] == [True, True] + [False] * 8
    assert out["fdr_threshold"] == pytest.approx(0.008)
    m = len(p)
    assert out["walker_p"] == pytest.approx(1 - (1 - 0.001) ** m)
    assert out["walker_significant"] is (out["walker_p"] < 0.05)
    assert out["n_sites"] == 10 and out["n_locally_significant"] == 5


def test_field_significance_none_rejected_and_checks() -> None:
    from flowfreq.stationarity import field_significance

    out = field_significance([0.3, 0.5, 0.9])
    assert not any(out["fdr_reject"]) and math.isnan(out["fdr_threshold"])
    with pytest.raises(ValueError):
        field_significance([0.5, 1.2])


def test_cusum_step_and_permutation_p() -> None:
    from flowfreq.stationarity import cusum

    x = [1.0] * 15 + [4.0] * 15
    r = cusum(x, years=range(1990, 2020), n_permutations=999, seed=0)
    assert r.year == 2005 and r.index == 15
    dev = np.cumsum(np.asarray(x) - np.mean(x))
    assert r.max_abs == pytest.approx(np.max(np.abs(dev)))
    assert r.p_value < 0.01
    flat = cusum(np.random.default_rng(3).normal(size=40), n_permutations=999, seed=0)
    assert flat.p_value > 0.05


# ----------------------------------------------------------------------------
# Attribution overlay (roadmap section 6.1)
# ----------------------------------------------------------------------------


def test_attribution_finds_regulation_codes_and_caller_events() -> None:
    from flowfreq.stationarity import attribute_change_point

    years = list(range(1960, 2000))
    codes = ["" if y < 1975 else "6" for y in years]
    codes[30] = "6C"  # 1990: urbanization noted
    out = attribute_change_point(1976, years, codes, events=[("Dam X completed", 1974)])
    labels = [c["label"] for c in out["candidates"]]
    assert labels[0].startswith("regulation or diversion (peak code 5/6)")
    assert out["candidates"][0]["year"] == 1975 and out["candidates"][0]["offset"] == -1
    assert "Dam X completed" in labels
    assert all(abs(c["offset"]) <= 5 for c in out["candidates"])
    assert "urbanization" not in " ".join(labels)  # 1990 is outside the window
    assert out["explained"]


def test_attribution_with_nothing_nearby() -> None:
    from flowfreq.stationarity import attribute_change_point

    years = list(range(1960, 2000))
    out = attribute_change_point(1980, years, [""] * len(years))
    assert out["candidates"] == [] and not out["explained"]
    with pytest.raises(ValueError):
        attribute_change_point(1980, years, [""] * 3)


def test_screen_names_candidate_causes_in_its_flag() -> None:
    years = np.arange(1960, 2020)
    rng = np.random.default_rng(5)
    s = pd.Series(np.exp(rng.normal(8, 0.4, 60)), index=years)
    s.loc[1990:] *= 3.0
    codes = ["" if y < 1989 else "6" for y in years]
    out = stationarity_screen(s, peak_codes=codes)
    flag = next(f for f in out["flags"] if "change point" in f)
    assert "peak code 5/6" in flag and out["attribution"]["explained"]


class TestHamedRaoFactorNotPositive:
    """About 1.2 % of white-noise records of 20-40 values have a Hamed-Rao factor of zero
    or less. Clamped to 1e-12 it shrank var_s to nothing and reported p ~ 0, a trend in
    noise; the uncorrected variance is used instead, and the result says so."""

    @pytest.mark.parametrize("seed", [112, 142, 270])
    def test_noise_is_not_called_a_trend(self, seed):
        from flowfreq.stationarity import _hamed_rao_factor

        x = np.random.default_rng(seed).normal(size=20)
        assert _hamed_rao_factor(x) <= 0
        hr = mann_kendall(x, method="hamed_rao")
        plain = mann_kendall(x)
        assert hr.p_value == pytest.approx(plain.p_value, rel=1e-12)
        assert hr.var_s == pytest.approx(plain.var_s, rel=1e-12)
        assert hr.trend == "no trend"
        assert hr.variance_factor == 1.0
        assert "not positive" in hr.variance_factor_note

    def test_a_positive_factor_is_applied_and_reported(self):
        from flowfreq.stationarity import _hamed_rao_factor

        x = np.cumsum(np.random.default_rng(4).normal(size=40))  # strongly autocorrelated
        factor = _hamed_rao_factor(x)
        assert factor > 1
        hr = mann_kendall(x, method="hamed_rao")
        assert hr.variance_factor == pytest.approx(factor)
        assert hr.var_s == pytest.approx(mann_kendall(x).var_s * factor)
        assert hr.variance_factor_note == ""
