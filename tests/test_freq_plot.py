"""Tests for flowfreq.freq_plot."""

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from flowfreq.bulletin17c import Bulletin17C
from flowfreq.freq_plot import _lp3_quantiles, plot_frequency_curve, plot_peak_flows_with_thresholds

matplotlib.use("Agg")


@pytest.fixture
def big_sandy_b17c():
    """Create a Bulletin17C instance from Big Sandy fixture data."""
    from tests.fixtures.big_sandy import (
        HISTORICAL_PEAKS,
        REGIONAL_SKEW,
        REGIONAL_SKEW_SD,
        SYSTEMATIC_PEAKS,
    )

    years = np.array(sorted(SYSTEMATIC_PEAKS.keys()))
    flows = np.array([SYSTEMATIC_PEAKS[y] for y in years])
    historical = [(y, q) for y, q in HISTORICAL_PEAKS.items()]

    b17c = Bulletin17C(
        peak_flows=flows,
        water_years=years,
        regional_skew=REGIONAL_SKEW,
        regional_skew_mse=REGIONAL_SKEW_SD**2,
        historical_peaks=historical,
    )
    b17c.run_analysis(method="ema")
    return b17c


def test_returns_figure(big_sandy_b17c):
    """Verify function returns a matplotlib Figure."""
    fig = plot_frequency_curve(big_sandy_b17c)
    assert isinstance(fig, plt.Figure)
    plt.close(fig)


def test_axes_labels(big_sandy_b17c):
    """Verify y-axis label contains discharge info."""
    fig = plot_frequency_curve(big_sandy_b17c)
    ax = fig.axes[0]
    ylabel = ax.get_ylabel()
    assert "cfs" in ylabel.lower() or "discharge" in ylabel.lower()
    plt.close(fig)


def test_with_big_sandy_data(big_sandy_b17c):
    """Run with Big Sandy fixture; verify no exception and plot elements exist."""
    fig = plot_frequency_curve(
        big_sandy_b17c,
        site_name="Big Sandy River at Bruceton, TN",
        site_no="03606500",
    )
    ax = fig.axes[0]
    # Should have scatter + line + fill + CI dashes at minimum
    assert len(ax.collections) >= 1  # scatter + fill
    assert len(ax.lines) >= 1  # fitted curve
    assert ax.get_yscale() == "log"
    plt.close(fig)


class TestExtraCurves:
    """Overlay curves carrying their own moments, not just their own skew.

    Ported from the `dev` branch, the one library delta on it that main had not
    superseded. `skew_curves` varies only the skew of the fit already on the
    axes; showing the effect of a *refit* -- a PILF-threshold override, a
    perception-threshold-aware EMA -- needs its own mean and standard
    deviation too.
    """

    OVERLAY = {"Threshold-aware EMA": (3.72, 0.29, -0.16, 44)}

    def test_overlay_adds_a_curve_and_a_band(self, big_sandy_b17c):
        base = plot_frequency_curve(big_sandy_b17c)
        n_lines, n_collections = len(base.axes[0].lines), len(base.axes[0].collections)
        plt.close(base)

        fig = plot_frequency_curve(big_sandy_b17c, extra_curves=self.OVERLAY)
        ax = fig.axes[0]
        # the curve itself plus two dotted bounds, and one filled band
        assert len(ax.lines) == n_lines + 3
        assert len(ax.collections) == n_collections + 1
        plt.close(fig)

    def test_overlay_is_labelled_for_the_legend(self, big_sandy_b17c):
        fig = plot_frequency_curve(big_sandy_b17c, extra_curves=self.OVERLAY)
        labels = [ln.get_label() for ln in fig.axes[0].lines]
        assert "Threshold-aware EMA" in labels
        plt.close(fig)

    def test_overlay_uses_its_own_moments(self, big_sandy_b17c):
        """A different mean must move the curve; otherwise the parameter is decorative."""
        low = plot_frequency_curve(big_sandy_b17c, extra_curves={"low": (3.0, 0.29, -0.16, 44)})
        high = plot_frequency_curve(big_sandy_b17c, extra_curves={"high": (4.0, 0.29, -0.16, 44)})
        y_low = [ln for ln in low.axes[0].lines if ln.get_label() == "low"][0].get_ydata()
        y_high = [ln for ln in high.axes[0].lines if ln.get_label() == "high"][0].get_ydata()
        assert np.all(y_high > y_low)
        plt.close(low)
        plt.close(high)

    def test_none_and_empty_are_no_ops(self, big_sandy_b17c):
        base = plot_frequency_curve(big_sandy_b17c)
        n_lines = len(base.axes[0].lines)
        plt.close(base)
        for value in (None, {}):
            fig = plot_frequency_curve(big_sandy_b17c, extra_curves=value)
            assert len(fig.axes[0].lines) == n_lines
            plt.close(fig)


class TestBackwardCompatibleAlias:
    """The app pins an older tag and imports the pre-rename name."""

    def test_alias_is_the_same_function(self):
        from flowfreq import freq_plot

        assert freq_plot.plot_frequency_curve_streamlit is freq_plot.plot_frequency_curve

    def test_alias_still_importable_by_name(self):
        """How flowfreq-app imports it today; breaking this breaks the app."""
        from flowfreq.freq_plot import plot_frequency_curve_streamlit

        assert callable(plot_frequency_curve_streamlit)


@pytest.fixture
def peak_df():
    """Simple synthetic annual-peak record, unrelated to any LP3 fit."""
    years = np.arange(1980, 2020)
    rng = np.random.default_rng(0)
    flows = 1000.0 * 10.0 ** rng.normal(0, 0.25, size=len(years))
    return pd.DataFrame({"water_year": years, "peak_flow_cfs": flows})


class TestPlotPeakFlowsWithThresholds:
    """Basic behavior of the bar-chart plotter, previously untested."""

    def test_returns_figure(self, peak_df):
        fig = plot_peak_flows_with_thresholds(peak_df)
        assert isinstance(fig, plt.Figure)
        plt.close(fig)

    def test_one_bar_per_year(self, peak_df):
        fig = plot_peak_flows_with_thresholds(peak_df)
        ax = fig.axes[0]
        assert len(ax.patches) == len(peak_df)
        plt.close(fig)

    def test_mgbt_threshold_drawn(self, peak_df):
        fig = plot_peak_flows_with_thresholds(peak_df, mgbt_threshold=500.0)
        ax = fig.axes[0]
        assert any(abs(line.get_ydata()[0] - 500.0) < 1e-6 for line in ax.lines)
        plt.close(fig)

    def test_peaks_below_the_threshold_are_censored_hollow(self, peak_df):
        """A PILF/MGBT cut hollows out the bars below it -- the third feature
        moved in from the app's plot_peak_timeseries (TODO.md), so an applied
        override is visible on the record itself."""
        threshold = float(peak_df["peak_flow_cfs"].median())
        n_below = int((peak_df["peak_flow_cfs"] < threshold).sum())
        assert 0 < n_below < len(peak_df)  # fixture actually exercises both sides

        fig = plot_peak_flows_with_thresholds(peak_df, mgbt_threshold=threshold)
        ax = fig.axes[0]
        # Total bars drawn still equals one per year, split solid/hollow.
        assert len(ax.patches) == len(peak_df)
        hollow_patches = [p for p in ax.patches if p.get_facecolor()[3] == 0]
        assert len(hollow_patches) == n_below
        plt.close(fig)

    def test_no_threshold_leaves_every_bar_solid(self, peak_df):
        fig = plot_peak_flows_with_thresholds(peak_df)
        ax = fig.axes[0]
        assert all(p.get_facecolor()[3] != 0 for p in ax.patches)
        plt.close(fig)

    def test_threshold_source_appears_in_the_legend_label(self, peak_df):
        fig = plot_peak_flows_with_thresholds(
            peak_df, mgbt_threshold=500.0, mgbt_threshold_source="override"
        )
        ax = fig.axes[0]
        labels = [line.get_label() for line in ax.lines]
        assert any("override" in lbl for lbl in labels)
        plt.close(fig)

    def test_yscale_defaults_to_log(self, peak_df):
        fig = plot_peak_flows_with_thresholds(peak_df)
        assert fig.axes[0].get_yscale() == "log"
        plt.close(fig)

    def test_yscale_linear_is_honored(self, peak_df):
        fig = plot_peak_flows_with_thresholds(peak_df, yscale="linear")
        assert fig.axes[0].get_yscale() == "linear"
        plt.close(fig)


class TestReturnPeriodLinesAndMaxPeakAnnotation:
    """The two features ported in from the app's ``plot_peak_timeseries`` (TODO.md).

    ``plot_peak_flows_with_thresholds`` previously had neither return-period
    reference lines nor a max-peak recurrence annotation, so switching the app
    to the library function would have lost both. ``lp3_params`` is the new
    opt-in that supplies them.
    """

    # Roughly Big Sandy's weighted-skew fit; exact values don't matter here,
    # only that the same triple is used to compute expectations and to plot.
    LP3 = (3.7175, 0.2910, -0.1563)

    def test_no_lp3_params_is_a_no_op(self, peak_df):
        base = plot_peak_flows_with_thresholds(peak_df)
        n_lines, n_texts = len(base.axes[0].lines), len(base.axes[0].texts)
        plt.close(base)

        fig = plot_peak_flows_with_thresholds(peak_df, lp3_params=None)
        assert len(fig.axes[0].lines) == n_lines
        assert len(fig.axes[0].texts) == n_texts
        plt.close(fig)

    def test_one_reference_line_per_return_period(self, peak_df):
        fig = plot_peak_flows_with_thresholds(
            peak_df, lp3_params=self.LP3, return_periods=(2, 10, 100)
        )
        ax = fig.axes[0]
        assert len(ax.lines) == 3
        plt.close(fig)

    def test_reference_lines_match_the_lp3_quantiles(self, peak_df):
        return_periods = (2, 10, 100)
        fig = plot_peak_flows_with_thresholds(
            peak_df, lp3_params=self.LP3, return_periods=return_periods
        )
        ax = fig.axes[0]
        drawn = sorted(line.get_ydata()[0] for line in ax.lines)
        mean_log, std_log, skew = self.LP3
        expected = sorted(_lp3_quantiles(mean_log, std_log, skew, 1.0 / np.array(return_periods)))
        assert drawn == pytest.approx(expected, rel=1e-9)
        plt.close(fig)

    def test_reference_lines_get_a_single_legend_entry(self, peak_df):
        fig = plot_peak_flows_with_thresholds(
            peak_df, lp3_params=self.LP3, return_periods=(2, 10, 100)
        )
        ax = fig.axes[0]
        labels = [ln.get_label() for ln in ax.lines]
        assert labels.count("Return Period (LP3 fit)") == 1
        plt.close(fig)

    def test_return_period_lines_are_labelled_on_the_plot(self, peak_df):
        fig = plot_peak_flows_with_thresholds(
            peak_df, lp3_params=self.LP3, return_periods=(2, 10, 100)
        )
        texts = {t.get_text() for t in fig.axes[0].texts}
        assert {"2-yr", "10-yr", "100-yr"} <= texts
        plt.close(fig)

    def test_max_peak_annotation_reports_correct_recurrence_interval(self):
        """A peak sized to exactly the 100-yr LP3 quantile should read ~100-yr."""
        mean_log, std_log, skew = self.LP3
        years = np.arange(1980, 2000)
        flows = np.full(len(years), 500.0)
        hundred_yr_flow = float(_lp3_quantiles(mean_log, std_log, skew, np.array([0.01]))[0])
        flows[-1] = hundred_yr_flow
        df = pd.DataFrame({"water_year": years, "peak_flow_cfs": flows})

        fig = plot_peak_flows_with_thresholds(df, lp3_params=self.LP3, return_periods=(2, 10, 100))
        texts = [t.get_text() for t in fig.axes[0].texts]
        assert any("cfs" in t and "100-yr" in t for t in texts)
        plt.close(fig)

    def test_annotate_max_peak_false_suppresses_the_annotation(self, peak_df):
        fig = plot_peak_flows_with_thresholds(peak_df, lp3_params=self.LP3, annotate_max_peak=False)
        texts = [t.get_text() for t in fig.axes[0].texts]
        assert not any("cfs" in t for t in texts)
        plt.close(fig)

    def test_a_peak_far_beyond_the_largest_return_period_reports_a_bound(self):
        """The LP3 CDF saturates; the annotation must not divide by zero."""
        mean_log, std_log, skew = self.LP3
        years = np.arange(1980, 2000)
        flows = np.full(len(years), 500.0)
        flows[-1] = 10.0 ** (mean_log + 20 * std_log)  # absurdly far out on the tail
        df = pd.DataFrame({"water_year": years, "peak_flow_cfs": flows})

        fig = plot_peak_flows_with_thresholds(df, lp3_params=self.LP3, return_periods=(2, 10, 100))
        texts = [t.get_text() for t in fig.axes[0].texts]
        assert any("> 100-yr" in t for t in texts)
        plt.close(fig)


class TestTheFitIsWhatIsDrawn:
    """The fitted curve, its band and the peaks the fit used, as the fit has them.

    The band was a textbook approximation (``_lp3_ci``) rather than the fit's limits,
    up to 13 % off Big Sandy's EMA limits at 0.2 % AEP; the historic peaks were left
    out (the plot showed 44 points and a largest of 17,000 cfs, while the fit also
    used 25,000, 21,000 and 18,500); and after a Method of Moments fit with low
    outliers the curve ignored the conditional probability adjustment (+24 % at AEP
    0.8).
    """

    AEP_CI = np.array(
        [0.999, 0.995, 0.99, 0.95, 0.90, 0.80, 0.50, 0.20, 0.10, 0.04, 0.02, 0.01, 0.005, 0.002]
    )

    @staticmethod
    def _big_sandy():
        from tests.fixtures.big_sandy import (
            HISTORICAL_PEAKS,
            REGIONAL_SKEW,
            REGIONAL_SKEW_SD,
            SYSTEMATIC_PEAKS,
            THRESHOLDS,
        )

        b = Bulletin17C(
            np.array(list(SYSTEMATIC_PEAKS.values())),
            np.array(list(SYSTEMATIC_PEAKS)),
            regional_skew=REGIONAL_SKEW,
            regional_skew_mse=REGIONAL_SKEW_SD**2,
            historical_peaks=list(HISTORICAL_PEAKS.items()),
            perception_thresholds={(t["start"], t["end"]): t["lower"] for t in THRESHOLDS},
        )
        b.run_analysis()
        return b

    def test_the_band_is_the_fits_own_limits(self):
        b = self._big_sandy()
        fig = plot_frequency_curve(b)
        try:
            ax = fig.axes[0]
            dashed = [ln for ln in ax.lines if ln.get_linestyle() == "--"]
            want = b.compute_confidence_limits(self.AEP_CI)
            drawn = [np.asarray(ln.get_ydata(), dtype=float) for ln in dashed]
            assert any(np.allclose(y, want.lower_5pct, rtol=1e-9) for y in drawn)
            assert any(np.allclose(y, want.upper_5pct, rtol=1e-9) for y in drawn)
        finally:
            plt.close(fig)

    def test_the_historic_peaks_are_drawn_where_the_historic_period_puts_them(self):
        b = self._big_sandy()
        fig = plot_frequency_curve(b)
        try:
            ax = fig.axes[0]
            historic = [c for c in ax.collections if c.get_label() == "Historic Peaks"]
            assert len(historic) == 1
            offsets = np.asarray(historic[0].get_offsets())
            assert sorted(offsets[:, 1]) == [18500.0, 21000.0, 25000.0]
            systematic = [c for c in ax.collections if c.get_label() == "Observed Annual Peaks"]
            assert len(np.asarray(systematic[0].get_offsets())) == 44
            # The 1897 flood is the largest in 77 years, not in 44: it plots further
            # right than rank 1 of the systematic record would.
            assert max(offsets[:, 0]) > norm.ppf(1 - 1 / 45)
            assert any("3 historic" in t.get_text() for t in ax.texts)
        finally:
            plt.close(fig)

    def test_the_curve_after_a_method_of_moments_fit_is_its_quantiles(self):
        rng = np.random.default_rng(3)
        flows = 10 ** rng.normal(3.5, 0.2, 40)
        flows[[3, 9, 17, 22]] = [60, 45, 80, 30]
        b = Bulletin17C(flows, np.arange(1960, 2000))
        b.run_analysis(method="mom")
        assert b.results.n_low_outliers > 0
        fig = plot_frequency_curve(b)
        try:
            curve = [ln for ln in fig.axes[0].lines if ln.get_label() == "Fitted Frequency Curve"]
            aep = 1 - norm.cdf(np.asarray(curve[0].get_xdata()))
            want = b.compute_quantiles(aep)["flow_cfs"].to_numpy()
            got = np.asarray(curve[0].get_ydata(), dtype=float)
            ok = np.isfinite(want)
            assert ok.sum() > 50
            np.testing.assert_allclose(got[ok], want[ok], rtol=1e-6)
        finally:
            plt.close(fig)

    def test_another_skew_keeps_the_approximate_band(self):
        b = self._big_sandy()
        r = b.results
        fig = plot_frequency_curve(
            b, skew_curves={"Weighted Skew": r.skew_used, "Station Skew": r.skew_station}
        )
        try:
            assert len([ln for ln in fig.axes[0].lines if ln.get_linestyle() == "--"]) == 4
        finally:
            plt.close(fig)


class TestHirschStedingerPositions:
    """``plotposHS`` (``vendor/peakfqr/src/probfun.f``), ported."""

    def test_one_threshold_is_weibull(self):
        from flowfreq.freq_plot import hirsch_stedinger_positions

        x = np.log10([300.0, 100.0, 500.0, 200.0])
        pe = hirsch_stedinger_positions(x, x, np.full(4, -20.0))
        np.testing.assert_allclose(pe, [0.4, 0.8, 0.2, 0.6])

    def test_a_historic_period_by_hand(self):
        """Five systematic years (values 1-5, threshold Qmin) and a ten-year historic
        period with threshold 4.5: two floods above it (6 and 7) and eight years below.
        The three floods above 4.5 share P = 3/15 = 0.2 among them, as Hirsch and
        Stedinger give it; the four below share the rest."""
        from flowfreq.freq_plot import hirsch_stedinger_positions

        ql = np.array([1, 2, 3, 4, 5, 6, 7] + [-20.0] * 8)
        qu = np.array([1, 2, 3, 4, 5, 6, 7] + [4.5] * 8)
        tl = np.array([-20.0] * 5 + [4.5] * 10)
        pe = hirsch_stedinger_positions(ql, qu, tl)
        np.testing.assert_allclose(pe[:7], [0.84, 0.68, 0.52, 0.36, 0.15, 0.10, 0.05])
        np.testing.assert_allclose(sorted(pe[7:]), 1 - 0.8 * np.arange(8, 0, -1) / 9)


def test_a_fortran_fit_is_drawn_with_the_same_peaks_and_its_own_band():
    """The Fortran engine's own rows give the same plotted peaks as the native engine's,
    and its band is its own limits. emafitpr takes at most 100 AEPs a call, so the
    curve's grid stays under that (300 AEPs overran emafitb's arrays and ended the
    process)."""
    pytest.importorskip("flowfreq.peakfqr", exc_type=ImportError)
    native = TestTheFitIsWhatIsDrawn._big_sandy()
    fortran = TestTheFitIsWhatIsDrawn._big_sandy()
    fortran.run_analysis(engine="fortran")
    offsets = {}
    for name, b in (("native", native), ("fortran", fortran)):
        fig = plot_frequency_curve(b)
        try:
            ax = fig.axes[0]
            offsets[name] = {
                c.get_label(): np.sort(np.asarray(c.get_offsets()), axis=0)
                for c in ax.collections
                if c.get_label() in ("Observed Annual Peaks", "Historic Peaks")
            }
            if name == "fortran":
                want = b.compute_confidence_limits(TestTheFitIsWhatIsDrawn.AEP_CI)
                drawn = [
                    np.asarray(ln.get_ydata()) for ln in ax.lines if ln.get_linestyle() == "--"
                ]
                assert any(np.allclose(y, want.upper_5pct, rtol=1e-9) for y in drawn)
        finally:
            plt.close(fig)
    assert (
        offsets["native"].keys()
        == offsets["fortran"].keys()
        == {
            "Observed Annual Peaks",
            "Historic Peaks",
        }
    )
    for label, pts in offsets["native"].items():
        np.testing.assert_allclose(pts, offsets["fortran"][label], rtol=1e-9)


class TestPlotAnnualPeaks:
    """The bar chart analyze_gage draws (HydroReport's, before reporting left flowfreq)."""

    def test_bars_title_and_largest_peak(self, tmp_path):
        from flowfreq.freq_plot import plot_annual_peaks

        peaks = pd.DataFrame(
            {"water_year": [2001, 2002, 2003], "peak_flow_cfs": [100.0, 900.0, 300.0]}
        )
        path = tmp_path / "peaks.png"
        fig = plot_annual_peaks(peaks, "Big Sandy", "03606500", save_path=str(path))
        ax = fig.axes[0]
        assert [round(p.get_height()) for p in ax.patches] == [100, 900, 300]
        assert ax.get_title() == "Annual Peak Streamflow\nUSGS 03606500 - Big Sandy"
        assert "Max: 900 cfs (WY 2002)" in ax.texts[0].get_text()
        assert path.is_file()
        plt.close(fig)

    def test_no_finite_peak_is_refused(self):
        from flowfreq.freq_plot import plot_annual_peaks

        peaks = pd.DataFrame({"water_year": [2001], "peak_flow_cfs": [float("nan")]})
        with pytest.raises(ValueError, match="no finite annual peak flow"):
            plot_annual_peaks(peaks)
