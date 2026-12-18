"""Tests for flowfreq.core LP3 utility functions not already covered elsewhere.

kfactor and grubbs_beck_critical_value have existing coverage under
tests/test_bulletin17c.py::TestUtilities (added alongside bulletin17c.py).
This file covers the PeakFQ-style exact-gamma LP3 functions, which had none.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from flowfreq.core import (
    YEAR_TYPES,
    EMAParameters,
    FlowInterval,
    assign_year_label,
    compute_ci_lp3,
    grubbs_beck_critical_value,
    log_pearson3_cdf,
    log_pearson3_pdf,
    log_pearson3_ppf,
    lp3_frequency_factor_peakfq,
    lp3_quantile_peakfq,
)


class TestAssignYearLabel:
    """Tests for the year-definition labeling shared by lowflow and regime.

    Used under two public names -- flowfreq.lowflow.LOW_FLOW_YEAR_TYPES is
    an alias of YEAR_TYPES defined here -- so this is the single place these
    boundary rules are pinned down.
    """

    def test_climatic_year_labeled_by_starting_calendar_year(self) -> None:
        """Apr 1 Y - Mar 31 Y+1 is climatic year Y (majority-of-months convention)."""
        dates = pd.DatetimeIndex(
            ["1999-04-01", "1999-12-31", "2000-01-01", "2000-03-31", "2000-04-01"]
        )
        labels = assign_year_label(dates, "climatic")
        assert list(labels) == [1999, 1999, 1999, 1999, 2000]

    def test_water_year_matches_usgs_download_peak_flow_convention(self) -> None:
        """Must agree with the inline water_year logic in usgs.download_peak_flow:
        Oct 1 (Y-1) - Sep 30 Y is water year Y."""
        dates = pd.DatetimeIndex(
            ["1998-10-01", "1998-12-31", "1999-01-01", "1999-09-30", "1999-10-01"]
        )
        labels = assign_year_label(dates, "water")
        assert list(labels) == [1999, 1999, 1999, 1999, 2000]

    def test_calendar_year_is_trivial(self) -> None:
        dates = pd.DatetimeIndex(["2020-01-01", "2020-12-31"])
        assert list(assign_year_label(dates, "calendar")) == [2020, 2020]

    def test_unknown_year_type_raises(self) -> None:
        with pytest.raises(ValueError, match="year_type must be one of"):
            assign_year_label(pd.DatetimeIndex(["2020-01-01"]), "fiscal")

    def test_year_types_tuple_contents(self) -> None:
        assert set(YEAR_TYPES) == {"climatic", "water", "calendar"}


def _exact_k(p: float, skew: float) -> float:
    """Reference implementation: reflect explicitly rather than sharing code
    with lp3_frequency_factor_peakfq, so this doesn't just check the function
    agrees with itself."""
    if abs(skew) < 1e-8:
        return stats.norm.ppf(p)
    alpha = 4.0 / skew**2
    if skew > 0:
        return (skew / 2.0) * (stats.gamma.ppf(p, alpha) - alpha)
    return (skew / 2.0) * (stats.gamma.ppf(1.0 - p, alpha) - alpha)


class TestLp3FrequencyFactorPeakfq:
    """Regression tests for the negative-skew sign inversion.

    Before the fix, lp3_frequency_factor_peakfq(p, skew) evaluated
    gamma.ppf(p, alpha) unconditionally. For skew < 0 the correct quantile
    needs gamma.ppf(1 - p, alpha) instead (the Pearson III lower tail maps to
    the gamma distribution's upper tail once skew flips sign) -- so for any
    negative-skew fit the function returned a K-factor that DECREASED as the
    non-exceedance probability increased, i.e. quantiles ran backwards.
    """

    @pytest.mark.parametrize("skew", [-1.2, -0.6, -0.302, -0.05, 0.0, 0.05, 0.302, 0.6, 1.2])
    def test_matches_exact_reflection(self, skew: float) -> None:
        """Matches an independently-written reflected gamma quantile, for both signs."""
        for p in (0.01, 0.02, 0.10, 0.30, 0.50, 0.70, 0.90, 0.98, 0.99):
            assert lp3_frequency_factor_peakfq(p, skew) == pytest.approx(
                _exact_k(p, skew), abs=1e-9
            )

    @pytest.mark.parametrize("skew", [-1.2, -0.6, -0.302, -0.05, 0.0, 0.05, 0.302, 0.6, 1.2])
    def test_monotonic_increasing_in_p(self, skew: float) -> None:
        """K must increase with non-exceedance probability regardless of skew sign.

        This is the direct symptom of the bug: a negative-skew K-factor that
        decreases with p silently inverts every quantile computed from it.
        """
        p = np.linspace(0.001, 0.999, 200)
        K = np.array([lp3_frequency_factor_peakfq(pi, skew) for pi in p])
        assert np.all(np.diff(K) > 0)

    def test_negative_skew_100yr_factor_is_positive(self) -> None:
        """Concrete symptom check at the national B17C regional skew (-0.302).

        A 100-year (non-exceedance p=0.99) K-factor must be positive -- it
        multiplies std_log to produce a flow ABOVE the mean. The pre-fix code
        returned a large negative K here.
        """
        K = lp3_frequency_factor_peakfq(0.99, -0.302)
        assert K > 0

    def test_zero_skew_matches_normal_quantile(self) -> None:
        """Zero skew is the shared boundary case between the two branches."""
        K = lp3_frequency_factor_peakfq(0.98, 0.0)
        assert K == pytest.approx(stats.norm.ppf(0.98))

    def test_positive_and_negative_skew_are_mirror_images(self) -> None:
        """K(p, -G) should equal -K(1-p, G): flipping skew sign and the tail
        together is a symmetry of the Pearson III family."""
        for p in (0.02, 0.10, 0.50, 0.90, 0.98):
            assert lp3_frequency_factor_peakfq(p, -0.6) == pytest.approx(
                -lp3_frequency_factor_peakfq(1 - p, 0.6), abs=1e-9
            )


class TestLp3QuantilePeakfq:
    """Tests for the quantile (flow-value) wrapper, both skew signs."""

    def test_increasing_with_return_period_positive_skew(self) -> None:
        vals = [lp3_quantile_peakfq(3.0, 0.25, 0.4, T) for T in (2, 10, 50, 100)]
        assert vals == sorted(vals)

    def test_increasing_with_return_period_negative_skew(self) -> None:
        """The case that was broken: negative skew must still increase with T."""
        vals = [lp3_quantile_peakfq(3.0, 0.25, -0.6, T) for T in (2, 10, 50, 100)]
        assert vals == sorted(vals)

    def test_median_flow_near_mean_for_symmetric_case(self) -> None:
        """T=2 (median) with zero skew should recover 10**mu."""
        q = lp3_quantile_peakfq(3.0, 0.25, 0.0, 2)
        assert q == pytest.approx(10**3.0, rel=1e-3)


class TestComputeCiLp3:
    """Tests for confidence-interval computation, both skew signs."""

    def test_lower_below_estimate_below_upper_negative_skew(self) -> None:
        """The CI must bracket the point estimate -- this fails silently
        under the pre-fix sign bug for negative skew."""
        estimate, lower, upper = compute_ci_lp3(3.0, 0.25, -0.6, n=40, T=100)
        assert lower < estimate < upper

    def test_lower_below_estimate_below_upper_positive_skew(self) -> None:
        estimate, lower, upper = compute_ci_lp3(3.0, 0.25, 0.6, n=40, T=100)
        assert lower < estimate < upper

    def test_wider_ci_for_longer_return_period(self) -> None:
        _, lower10, upper10 = compute_ci_lp3(3.0, 0.25, -0.302, n=40, T=10)
        _, lower100, upper100 = compute_ci_lp3(3.0, 0.25, -0.302, n=40, T=100)
        assert (upper100 - lower100) > (upper10 - lower10)


class TestLogPearson3Ppf:
    """``p`` is a non-exceedance probability: 0.99 is the 1% AEP flood."""

    def test_matches_the_peakfq_quantile_at_the_same_aep(self) -> None:
        assert log_pearson3_ppf(0.99, 3.0, 0.25, -0.302) == pytest.approx(
            lp3_quantile_peakfq(3.0, 0.25, -0.302, 100), rel=1e-9
        )

    def test_zero_skew_median_is_ten_to_the_mean(self) -> None:
        assert log_pearson3_ppf(0.5, 3.0, 0.25, 0.0) == pytest.approx(1000.0, rel=1e-9)

    def test_larger_p_gives_larger_flow(self) -> None:
        assert log_pearson3_ppf(0.99, 3.0, 0.25, 0.4) > log_pearson3_ppf(0.9, 3.0, 0.25, 0.4)


@pytest.mark.parametrize(
    "skew",
    [
        -1.2,
        -0.3,
        pytest.param(
            0.002,
            marks=pytest.mark.xfail(
                strict=True,
                reason="log_pearson3_pdf overflows to NaN just above the 0.001 "
                "switch: alpha = 4/skew**2 = 1e6, so y ** (alpha - 1) and "
                "exp(gammaln(alpha)) are evaluated separately in float64",
            ),
        ),
        0.4,
        1.5,
    ],
)
def test_lp3_pdf_matches_scipy_pearson3(skew: float) -> None:
    mean, std = 3.5, 0.25
    for log_q in np.linspace(mean - 2 * std, mean + 2 * std, 9):
        want = stats.pearson3.pdf(log_q, skew, loc=mean, scale=std)
        assert log_pearson3_pdf(log_q, mean, std, skew) == pytest.approx(want, rel=1e-6, abs=1e-12)


def test_lp3_pdf_below_the_switch_is_the_normal_pdf() -> None:
    # |skew| < 0.001 uses the normal density by design (an O(skew) difference
    # from Pearson III)
    for log_q in (3.0, 3.5, 3.9):
        assert log_pearson3_pdf(log_q, 3.5, 0.25, 0.0005) == pytest.approx(
            stats.norm.pdf(log_q, 3.5, 0.25), rel=1e-12
        )


@pytest.mark.parametrize(
    "skew, log_q",
    [
        (1.5, 3.5 - 2 * 0.25 / 1.5 - 0.01),
        (-1.2, 3.5 + 2 * 0.25 / 1.2 + 0.01),
    ],
)
def test_lp3_pdf_is_zero_outside_the_support(skew: float, log_q: float) -> None:
    assert log_pearson3_pdf(log_q, 3.5, 0.25, skew) == 0.0


@pytest.mark.parametrize("skew", [-1.2, -0.3, 0.4])
def test_lp3_cdf_matches_scipy_pearson3(skew: float) -> None:
    for x in (1500.0, 3162.0, 6000.0):
        want = stats.pearson3.cdf(np.log10(x), skew, loc=3.5, scale=0.25)
        assert log_pearson3_cdf(x, 3.5, 0.25, skew) == pytest.approx(want, rel=1e-6, abs=1e-12)


def test_grubbs_beck_interpolates_between_table_rows() -> None:
    assert grubbs_beck_critical_value(12) == pytest.approx(2.036 + 0.4 * (2.247 - 2.036))
    assert grubbs_beck_critical_value(5) == 2.036
    n = 150
    assert grubbs_beck_critical_value(n) == pytest.approx(
        -0.9043 + 3.345 * np.sqrt(np.log10(n)) - 0.4046 * np.log10(n)
    )


def test_flow_interval_from_peak_is_an_exact_systematic_value() -> None:
    iv = FlowInterval.from_peak(1234.0, 1990)
    assert (iv.lower, iv.upper, iv.year) == (1234.0, 1234.0, 1990)
    assert iv.is_systematic


def test_ema_parameters_year_counts() -> None:
    p = EMAParameters(
        systematic_start=1950,
        systematic_end=1999,
        historical_start=1900,
        historical_end=1949,
    )
    assert p.systematic_years == 50
    assert p.historical_years == 50
    assert EMAParameters(1950, 1999).historical_years == 0


def test_lp3_cdf_edges() -> None:
    assert log_pearson3_cdf(0.0, 3.5, 0.25, 0.4) == 0.0
    assert log_pearson3_cdf(3162.0, 3.5, 0.25, 0.0005) == pytest.approx(
        stats.norm.cdf(np.log10(3162.0), 3.5, 0.25)
    )
    # outside the support: below the lower bound (positive skew), above the
    # upper bound (negative skew)
    assert log_pearson3_cdf(10 ** (3.5 - 2 * 0.25 / 1.5 - 0.01), 3.5, 0.25, 1.5) == 0.0
    assert log_pearson3_cdf(10 ** (3.5 + 2 * 0.25 / 1.2 + 0.01), 3.5, 0.25, -1.2) == 1.0
