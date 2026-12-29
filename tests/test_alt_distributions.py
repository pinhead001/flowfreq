"""Three-parameter lognormal fit, against Ontario's published CFA parameters.

"Flood Flow Statistics for the Great Lakes Watershed System - User Guide" (Ontario MNRF),
Appendix C, gives the sample statistics of annual instantaneous peaks to 2012 and the
three-parameter lognormal parameters A, M and S that Environment Canada's Consolidated
Frequency Analysis (CFA 3.1) fitted by maximum likelihood, at 297 gauges.

HYDAT has been revised since, so a station is acceptance only where today's record gives the
published number of years, mean and standard deviation to the printed digit. Of those 18, CFA's
parameters are reproduced to three decimals at 11. The other seven are strict xfails by name.

The table's Q100/Q2 column is not tested: it is not the ratio its own A, M and S give to the
printed digit (02GA043: 2.48 from the parameters, 2.49 printed).
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from flowfreq.alt_distributions import (
    AltDistributionError,
    GEVFit,
    LN3Fit,
    compare_distributions,
    fit_gev,
    fit_ln3,
)
from flowfreq.bulletin17c import Bulletin17C

FIXTURES = Path(__file__).parent / "fixtures" / "canada_ffa"
PUBLISHED = pd.read_csv(FIXTURES / "on_flood_flow_statistics_appendix_c.csv").set_index("station")
_PEAKS = pd.read_csv(FIXTURES / "hydat_on_instantaneous_peaks.csv.gz")
_PEAKS = _PEAKS[_PEAKS["year"] <= 2012]

#: Half a unit of the table's third decimal, and a little for the table's own rounding.
PRINTED = 0.00051

#: Positive skew: A is a lower bound, the fit is to ln(x - A).
LOWER_BOUND = (
    "02BA005",
    "02ED013",
    "02FE014",
    "02GA043",
    "02HA024",
    "02HB021",
    "02HK011",
    "02KF016",
)
#: Negative skew: CFA's A is above the largest peak, the fit is to ln(A - x).
UPPER_BOUND = ("02EA018", "02GH004", "02HC049")
#: The record reproduces the published statistics, the fit does not reproduce CFA's parameters.
#: Looked at again on 2026-12-29. At five of them (02DC012, 02HB027, 02ED027, 02FE011, 02HB023)
#: CFA's parameters have a slightly lower likelihood on the record than this fit's (by 0.01 to
#: 0.1 log units), which fits a search that stopped early on a flat likelihood. At 02BA006 and
#: 02KF015 CFA's bound A lies above the record's smallest peak, so its fit cannot be to the
#: whole record; dropping the lowest peaks does not reproduce it, nor does a moment fit.
NOT_REPRODUCED = ("02BA006", "02DC012", "02HB027", "02ED027", "02FE011", "02HB023", "02KF015")


def peaks(station: str) -> np.ndarray:
    return _PEAKS.loc[_PEAKS["station"] == station, "peak_cms"].to_numpy()


def _cases() -> list[object]:
    marked = pytest.mark.xfail(strict=True, reason="CFA's published parameters not reproduced")
    return [*LOWER_BOUND, *UPPER_BOUND, *(pytest.param(s, marks=marked) for s in NOT_REPRODUCED)]


@pytest.mark.parametrize("station", [*LOWER_BOUND, *UPPER_BOUND, *NOT_REPRODUCED])
def test_record_is_the_published_one(station: str) -> None:
    x = peaks(station)
    row = PUBLISHED.loc[station]
    assert len(x) == row["years"]
    assert x.mean() == pytest.approx(row["mean_cms"], abs=PRINTED)
    assert x.std(ddof=1) == pytest.approx(row["sd_cms"], abs=PRINTED)


@pytest.mark.parametrize("station", _cases())
def test_ln3_parameters_match_cfa(station: str) -> None:
    fit = fit_ln3(peaks(station))
    row = PUBLISHED.loc[station]
    assert fit.location == pytest.approx(row["ln3_a"], abs=PRINTED)
    assert fit.log_mean == pytest.approx(row["ln3_m"], abs=PRINTED)
    assert fit.log_sd == pytest.approx(row["ln3_s"], abs=PRINTED)


@pytest.mark.parametrize("station", [*LOWER_BOUND, *UPPER_BOUND])
def test_bound_follows_the_skew(station: str) -> None:
    fit = fit_ln3(peaks(station))
    assert fit.bound == ("lower" if station in LOWER_BOUND else "upper")
    x = peaks(station)
    assert fit.location < x.min() if fit.bound == "lower" else fit.location > x.max()


def test_quantiles_are_the_lognormal_formula() -> None:
    fit = fit_ln3(peaks("02BA005"), aeps=[0.5, 0.1, 0.01])
    assert isinstance(fit, LN3Fit)
    assert fit.method == "mle"
    assert fit.n == 22
    assert list(fit.quantiles["aep"]) == [0.5, 0.1, 0.01]
    expected = fit.location + np.exp(fit.log_mean + fit.log_sd * norm.ppf(1 - 0.01))
    assert fit.quantiles["flow"].iloc[2] == pytest.approx(expected)
    assert fit.quantile(0.5) == pytest.approx(fit.location + np.exp(fit.log_mean))
    assert fit.quantiles["flow"].is_monotonic_increasing


def test_upper_bound_quantiles_stay_below_the_bound() -> None:
    fit = fit_ln3(peaks("02EA018"), aeps=[0.5, 0.01, 0.002])
    assert fit.bound == "upper"
    assert fit.quantiles["flow"].is_monotonic_increasing
    assert fit.quantiles["flow"].iloc[-1] < fit.location


def test_upper_bound_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="flowfreq.alt_distributions"):
        fit_ln3(peaks("02EA018"))
    assert "upper bound" in caplog.text


def test_anderson_darling_is_reported() -> None:
    fit = fit_ln3(peaks("02BA005"))
    assert 0.0 < fit.anderson_darling < 2.0


def test_moments_method_reproduces_the_sample_moments() -> None:
    x = peaks("02KF016")
    fit = fit_ln3(x, method="moments")
    assert fit.method == "moments"
    variance = (np.exp(fit.log_sd**2) - 1.0) * np.exp(2 * fit.log_mean + fit.log_sd**2)
    mean = fit.location + np.exp(fit.log_mean + 0.5 * fit.log_sd**2)
    assert mean == pytest.approx(x.mean())
    assert variance == pytest.approx(x.var(ddof=1))


@pytest.mark.parametrize(
    "values, message",
    [
        ([1.0, 2.0, 3.0], "at least 10"),
        ([5.0] * 12, "identical"),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, np.nan], "finite"),
        ([0.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0], "zero"),
        ([-1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0], "negative"),
    ],
)
def test_refusals(values: list[float], message: str) -> None:
    with pytest.raises(AltDistributionError, match=message):
        fit_ln3(values)


def test_unknown_method_and_bad_aep_are_refused() -> None:
    with pytest.raises(AltDistributionError, match="method"):
        fit_ln3(peaks("02BA005"), method="lmoments")
    with pytest.raises(AltDistributionError, match="between 0 and 1"):
        fit_ln3(peaks("02BA005"), aeps=[1.5])


def test_no_interior_maximum_is_refused_not_returned_at_the_boundary() -> None:
    # Evenly spaced values have zero skew: the lognormal likelihood has no interior maximum.
    with pytest.raises(AltDistributionError, match="no interior maximum"):
        fit_ln3(np.arange(10.0, 30.0))


class TestCompare:
    def _b17c(self, x: np.ndarray):  # type: ignore[no-untyped-def]
        return Bulletin17C(x, np.arange(1900, 1900 + len(x))).run_analysis()

    def test_one_row_per_aep_with_named_columns(self) -> None:
        x = peaks("02KF016")
        table = compare_distributions(self._b17c(x), x, aeps=[0.5, 0.1, 0.01])
        assert list(table.columns) == [
            "aep",
            "bulletin17c",
            "ln3",
            "ln3_over_bulletin17c",
            "gev",
            "gev_over_bulletin17c",
        ]
        np.testing.assert_allclose(
            table["gev"], fit_gev(x, aeps=[0.5, 0.1, 0.01]).quantiles["flow"]
        )
        assert table.attrs["gev"] == fit_gev(x, aeps=[0.5, 0.1, 0.01])
        assert list(table["aep"]) == [0.5, 0.1, 0.01]
        fit = fit_ln3(x, aeps=[0.5, 0.1, 0.01])
        np.testing.assert_allclose(table["ln3"], fit.quantiles["flow"])
        np.testing.assert_allclose(
            table["ln3_over_bulletin17c"], table["ln3"] / table["bulletin17c"]
        )
        assert table.attrs["ln3"] == fit

    def test_aeps_written_differently_are_paired(self) -> None:
        x = peaks("02KF016")
        table = compare_distributions(self._b17c(x), x, aeps=[0.667, 0.01])
        assert table["bulletin17c"].notna().all()

    def test_an_aep_the_fit_lacks_is_refused(self) -> None:
        x = peaks("02KF016")
        with pytest.raises(AltDistributionError, match="0.3"):
            compare_distributions(self._b17c(x), x, aeps=[0.3])

    def test_low_outliers_are_warned_about(self, caplog: pytest.LogCaptureFixture) -> None:
        x = np.append(peaks("02KF016"), 0.05)
        result = self._b17c(x)
        assert result.n_low_outliers > 0
        with caplog.at_level(logging.WARNING, logger="flowfreq.alt_distributions"):
            table = compare_distributions(result, x, aeps=[0.01])
        assert "low outlier" in caplog.text
        assert table.attrs["notes"]

    def test_a_fit_with_no_solution_is_a_blank_column_and_a_note(self) -> None:
        # Evenly spaced peaks: the lognormal has no solution, the GEV has.
        x = np.arange(10.0, 40.0)
        table = compare_distributions(self._b17c(x), x, aeps=[0.5, 0.01])
        assert table["ln3"].isna().all()
        assert table["gev"].notna().all()
        assert table.attrs["ln3"] is None
        assert any("no interior maximum" in note for note in table.attrs["notes"])


# --- GEV: Caissie, Goguen and El-Jabi (2021), Table 2 ------------------------

GEV_PUBLISHED = pd.read_csv(FIXTURES / "nb_caissie_2021_table_2_gev_quantiles.csv").set_index(
    "station"
)
_NB_DAILY = pd.read_csv(FIXTURES / "hydat_nb_daily_maxima.csv.gz")
GEV_RETURN_PERIODS = (2, 5, 10, 20, 50, 100)
GEV_COLUMNS = ("q2", "q5", "q10", "q20", "q50", "q100")


def nb_daily_maxima(station: str) -> np.ndarray:
    """Annual maximum daily flows over the report's period (its Table 1)."""
    row = GEV_PUBLISHED.loc[station]
    rows = _NB_DAILY[
        (_NB_DAILY["station"] == station)
        & (_NB_DAILY["year"] >= row["first_year"])
        & (_NB_DAILY["year"] <= row["last_year"])
    ]
    return rows["max_daily_cms"].to_numpy()


@pytest.mark.parametrize("station", list(GEV_PUBLISHED.index))
def test_gev_quantiles_match_caissie_2021(station: str) -> None:
    """Fisheries and Oceans Canada Tech. Rep. 3443: GEV on annual maximum daily flows."""
    x = nb_daily_maxima(station)
    fit = fit_gev(x, aeps=[1.0 / t for t in GEV_RETURN_PERIODS])
    published = GEV_PUBLISHED.loc[station, list(GEV_COLUMNS)].to_numpy(dtype=float)
    # Three printed digits: half a unit of the third is at most 0.5 percent.
    np.testing.assert_allclose(fit.quantiles["flow"], published, rtol=0.005)


def test_gev_record_lengths_are_the_reports() -> None:
    counts = {s: len(nb_daily_maxima(s)) for s in GEV_PUBLISHED.index}
    # Castaway Stream has 21 years, 1972-1981 and 1983-1993, as the report's Table 1 says.
    assert counts == GEV_PUBLISHED["years"].to_dict()


def test_gev_fit_fields_and_formula() -> None:
    x = nb_daily_maxima("01AK006")
    fit = fit_gev(x, aeps=[0.5, 0.01])
    assert isinstance(fit, GEVFit)
    assert fit.method == "mle" and fit.n == 51
    # Caissie's equation 4, with shape positive for a heavy upper tail.
    p = 0.99
    expected = fit.location + fit.scale / fit.shape * ((-np.log(p)) ** -fit.shape - 1.0)
    assert fit.quantile(0.01) == pytest.approx(expected)
    assert fit.quantiles["flow"].is_monotonic_increasing
    assert fit.anderson_darling > 0.0


def test_gev_lmoments_recover_a_known_distribution() -> None:
    # Quantiles of a GEV at the plotting positions are a sample whose L-moments are close
    # to the distribution's; the L-moment fit has to give its parameters back.
    from scipy.stats import genextreme

    location, scale, shape = 100.0, 30.0, 0.1
    probabilities = (np.arange(1, 2001) - 0.5) / 2000
    x = genextreme.ppf(probabilities, -shape, loc=location, scale=scale)
    fit = fit_gev(x, method="lmoments")
    assert fit.method == "lmoments"
    assert fit.location == pytest.approx(location, rel=0.01)
    assert fit.scale == pytest.approx(scale, rel=0.02)
    assert fit.shape == pytest.approx(shape, abs=0.01)


def test_gev_refusals() -> None:
    with pytest.raises(AltDistributionError, match="at least 10"):
        fit_gev([1.0, 2.0, 3.0])
    with pytest.raises(AltDistributionError, match="method"):
        fit_gev(nb_daily_maxima("01AK006"), method="moments")
    with pytest.raises(AltDistributionError, match="zero"):
        fit_gev([0.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
