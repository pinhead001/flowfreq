"""Tests for the comparison engine."""

from __future__ import annotations

import math

import numpy as np
import pytest

from flowfreq.validation.comparisons import (
    ComparisonResult,
    FrequencyComparator,
    _is_skew,
    _pct_diff,
)
from flowfreq.validation.reference import ReferenceResult


class TestPctDiff:
    """Tests for percent difference helper."""

    def test_identical_values(self) -> None:
        """Identical values give 0% difference."""
        assert _pct_diff(100.0, 100.0) == 0.0

    def test_both_zero(self) -> None:
        """Both zero gives 0% difference."""
        assert _pct_diff(0.0, 0.0) == 0.0

    def test_ref_zero(self) -> None:
        """Reference zero with nonzero native gives 100%."""
        assert _pct_diff(5.0, 0.0) == 100.0

    def test_ten_percent_diff(self) -> None:
        """10% difference."""
        assert abs(_pct_diff(110.0, 100.0) - 10.0) < 0.01

    def test_negative_values(self) -> None:
        """Handles negative values correctly."""
        assert abs(_pct_diff(-0.12, -0.10) - 20.0) < 0.01


class TestComparisonResult:
    """Tests for ComparisonResult dataclass."""

    def test_default_is_fail(self) -> None:
        """Default result is a failure."""
        cr = ComparisonResult()
        assert cr.passed is False

    def test_fields(self) -> None:
        """All fields are accessible."""
        cr = ComparisonResult(
            passed=True,
            tolerance_pct=1.0,
            max_diff_pct=0.5,
            summary="PASS",
        )
        assert cr.passed is True
        assert cr.max_diff_pct == 0.5


class TestFrequencyComparator:
    """Tests for FrequencyComparator."""

    def _make_reference(self) -> ReferenceResult:
        """Create a reference result for testing."""
        return ReferenceResult(
            parameters={
                "mean_log": 3.717272,
                "std_log": 0.289200,
                "skew_weighted": -0.118702,
            },
            quantiles={
                0.01: 23158.65,
                0.02: 19617.73,
                0.10: 12134.65,
                0.50: 5284.36,
            },
            confidence_intervals={
                0.01: (17388.03, 37986.08),
                0.02: (15154.99, 29124.18),
                0.10: (9766.00, 15218.32),
            },
        )

    def test_identical_results_pass(self) -> None:
        """Identical native and reference results pass comparison."""
        ref = self._make_reference()
        native = {
            "parameters": dict(ref.parameters),
            "quantiles": dict(ref.quantiles),
            "confidence_intervals": dict(ref.confidence_intervals),
        }

        comp = FrequencyComparator()
        result = comp.compare(native, ref)

        assert result.passed is True
        assert result.max_diff_pct == 0.0
        assert "PASS" in result.summary

    def test_within_tolerance_passes(self) -> None:
        """Results within tolerance pass."""
        ref = self._make_reference()
        native = {
            "parameters": {
                "mean_log": 3.717272 * 1.003,  # 0.3% off
                "std_log": 0.289200 * 1.004,  # 0.4% off
                "skew_weighted": -0.118702 * 1.004,
            },
            "quantiles": {
                0.01: 23158.65 * 1.005,  # 0.5% off
                0.02: 19617.73 * 1.008,  # 0.8% off
                0.10: 12134.65 * 1.003,
                0.50: 5284.36 * 1.002,
            },
            "confidence_intervals": {
                0.01: (17388.03 * 1.01, 37986.08 * 1.015),  # 1.5% off
                0.02: (15154.99 * 1.01, 29124.18 * 1.01),
                0.10: (9766.00 * 1.005, 15218.32 * 1.005),
            },
        }

        comp = FrequencyComparator(
            tolerance_pct=1.0, parameter_tolerance_pct=0.5, ci_tolerance_pct=2.0
        )
        result = comp.compare(native, ref)

        assert result.passed is True

    def test_parameter_exceeds_tolerance_fails(self) -> None:
        """Parameter exceeding tolerance causes failure."""
        ref = self._make_reference()
        native = {
            "parameters": {
                "mean_log": 3.717272 * 1.01,  # 1% off, exceeds 0.5% tolerance
                "std_log": 0.289200,
                "skew_weighted": -0.118702,
            },
            "quantiles": dict(ref.quantiles),
            "confidence_intervals": dict(ref.confidence_intervals),
        }

        comp = FrequencyComparator(parameter_tolerance_pct=0.5)
        result = comp.compare(native, ref)

        assert result.passed is False
        assert "FAIL" in result.summary

    def test_quantile_exceeds_tolerance_fails(self) -> None:
        """Quantile exceeding tolerance causes failure."""
        ref = self._make_reference()
        native = {
            "parameters": dict(ref.parameters),
            "quantiles": {
                0.01: 23158.65 * 1.02,  # 2% off, exceeds 1% tolerance
                0.02: 19617.73,
                0.10: 12134.65,
                0.50: 5284.36,
            },
            "confidence_intervals": dict(ref.confidence_intervals),
        }

        comp = FrequencyComparator(tolerance_pct=1.0)
        result = comp.compare(native, ref)

        assert result.passed is False
        assert result.quantile_diffs[0.01] > 1.0

    def test_ci_exceeds_tolerance_fails(self) -> None:
        """CI exceeding tolerance causes failure."""
        ref = self._make_reference()
        native = {
            "parameters": dict(ref.parameters),
            "quantiles": dict(ref.quantiles),
            "confidence_intervals": {
                0.01: (17388.03, 37986.08 * 1.05),  # 5% off, exceeds 2%
                0.02: (15154.99, 29124.18),
                0.10: (9766.00, 15218.32),
            },
        }

        comp = FrequencyComparator(ci_tolerance_pct=2.0)
        result = comp.compare(native, ref)

        assert result.passed is False
        assert result.ci_diffs[0.01] > 2.0

    def test_empty_native_fails_and_lists_what_it_lacks(self) -> None:
        """An empty native result compares nothing, and that is a failure.

        This test used to pin the opposite, "passes vacuously": a native result
        with no parameters, flows or limits at all reported PASS.
        """
        ref = self._make_reference()
        native: dict = {"parameters": {}, "quantiles": {}, "confidence_intervals": {}}

        comp = FrequencyComparator()
        result = comp.compare(native, ref)

        assert result.passed is False
        assert "FAIL" in result.summary
        # three parameters, four flows, three pairs of limits
        assert len(result.not_compared) == 3 + 4 + 3
        assert "flow at AEP 0.01: not in the native result" in result.not_compared

    def test_compare_parameters_only(self) -> None:
        """compare_parameters works independently."""
        ref = self._make_reference()
        native = {"parameters": {"mean_log": 3.72, "std_log": 0.29}}

        comp = FrequencyComparator()
        diffs = comp.compare_parameters(native, ref)

        assert "mean_log" in diffs
        assert "std_log" in diffs
        assert diffs["mean_log"] > 0

    def test_compare_quantiles_only(self) -> None:
        """compare_quantiles works independently."""
        ref = self._make_reference()
        native = {"quantiles": {0.01: 23200.0, 0.10: 12000.0}}

        comp = FrequencyComparator()
        diffs = comp.compare_quantiles(native, ref)

        assert 0.01 in diffs
        assert 0.10 in diffs

    def test_max_diff_tracked(self) -> None:
        """max_diff_pct reflects the largest difference."""
        ref = self._make_reference()
        native = {
            "parameters": {"mean_log": 3.717272},
            "quantiles": {0.01: 23158.65 * 1.03},  # 3% off
            "confidence_intervals": {},
        }

        comp = FrequencyComparator()
        result = comp.compare(native, ref)

        assert result.max_diff_pct > 2.5


class TestSkewComparedInSkewUnits:
    """Skew is compared absolutely, because it passes through zero.

    Big Sandy's reference at-site skew is 0.0066. Judged by percent
    difference, an absolute gap of 0.016 -- small, in skew units -- reads as
    249% and dominates max_diff_pct, hiding every other number in the report.
    A denominator floor blunted that; comparing in the quantity's own units
    fixes it.
    """

    @staticmethod
    def _reference(**overrides):
        params = {
            "mean_log": 3.7175,
            "std_log": 0.2910,
            "skew_weighted": -0.1563,
            "skew_at_site": 0.0066,
        }
        params.update(overrides)
        return ReferenceResult(parameters=params)

    @staticmethod
    def _native(**overrides):
        params = {
            "mean_log": 3.7175,
            "std_log": 0.2910,
            "skew_weighted": -0.1563,
            "skew_at_site": 0.0066,
        }
        params.update(overrides)
        return {"parameters": params, "quantiles": {}, "confidence_intervals": {}}

    def test_skews_are_absent_from_the_percent_diffs(self):
        result = FrequencyComparator().compare(self._native(), self._reference())
        assert set(result.parameter_diffs) == {"mean_log", "std_log"}

    def test_skews_are_reported_in_their_own_units(self):
        result = FrequencyComparator().compare(self._native(skew_at_site=0.0226), self._reference())
        assert result.skew_diffs["skew_at_site"] == pytest.approx(0.016, abs=1e-9)

    def test_a_near_zero_skew_no_longer_dominates_max_diff(self):
        """The whole point: 0.016 on a 0.0066 reference must not read as 249%."""
        result = FrequencyComparator().compare(self._native(skew_at_site=0.0226), self._reference())
        assert result.max_diff_pct < 1.0

    def test_skew_gap_can_fail_the_comparison_on_its_own(self):
        tight = FrequencyComparator(skew_tolerance_abs=0.01)
        assert not tight.compare(self._native(skew_weighted=-0.30), self._reference()).passed

    def test_skew_within_tolerance_passes(self):
        loose = FrequencyComparator(skew_tolerance_abs=0.20)
        assert loose.compare(self._native(skew_weighted=-0.30), self._reference()).passed

    def test_summary_names_the_worst_skew(self):
        summary = (
            FrequencyComparator()
            .compare(self._native(skew_at_site=0.0226), self._reference())
            .summary
        )
        assert "skews=2" in summary and "0.0160" in summary

    def test_a_skew_missing_from_the_native_side_fails(self):
        """It used to be skipped, so a native result without it could pass."""
        native = self._native()
        del native["parameters"]["skew_at_site"]
        result = FrequencyComparator().compare(native, self._reference())
        assert "skew_at_site" not in result.skew_diffs
        assert "skew_weighted" in result.skew_diffs
        assert result.passed is False
        assert result.not_compared == ["parameter skew_at_site: not in the native result"]

    @pytest.mark.parametrize(
        "name, expected",
        [
            ("skew_weighted", True),
            ("skew_at_site", True),
            ("mse_skew", True),
            ("mean_log", False),
            ("std_log", False),
            ("pseudo_record_length", False),
        ],
    )
    def test_which_parameters_count_as_skew(self, name, expected):
        assert _is_skew(name) is expected


class TestNothingGoesUncompared:
    """A reference value the comparison never reached fails it, and is listed.

    Each case here reported PASS before: a reference value with no native match
    was skipped with a debug log, AEPs were paired by exact float equality, and
    ``max(diff_lo, diff_hi)`` dropped a NaN upper limit (``max(0.0, nan)`` is 0.0).
    """

    REF = ReferenceResult(
        parameters={"mean_log": 3.5, "std_log": 0.25, "skew_at_site": 0.1},
        quantiles={0.01: 10000.0, 0.1: 5000.0},
        confidence_intervals={0.01: (8000.0, 15000.0), 0.1: (4500.0, 6000.0)},
    )

    @staticmethod
    def _good(**overrides):
        native = {
            "parameters": {"mean_log": 3.5, "std_log": 0.25, "skew_at_site": 0.1},
            "quantiles": {0.01: 10000.0, 0.1: 5000.0},
            "confidence_intervals": {0.01: (8000.0, 15000.0), 0.1: (4500.0, 6000.0)},
        }
        native.update(overrides)
        return native

    def test_the_complete_native_result_passes(self):
        result = FrequencyComparator().compare(self._good(), self.REF)
        assert result.passed is True
        assert result.not_compared == []

    def test_an_empty_reference_compares_nothing_and_fails(self):
        result = FrequencyComparator().compare(self._good(), ReferenceResult())
        assert result.passed is False
        assert "nothing" in result.summary

    def test_a_flow_missing_from_the_native_result_fails(self):
        result = FrequencyComparator().compare(self._good(quantiles={0.1: 5000.0}), self.REF)
        assert result.passed is False
        assert result.not_compared == ["flow at AEP 0.01: not in the native result"]

    def test_missing_confidence_limits_fail(self):
        result = FrequencyComparator().compare(self._good(confidence_intervals={}), self.REF)
        assert result.passed is False
        assert result.not_compared == [
            "limits at AEP 0.01: not in the native result",
            "limits at AEP 0.1: not in the native result",
        ]

    def test_a_nan_upper_limit_fails(self):
        nan = float("nan")
        native = self._good(confidence_intervals={0.01: (8000.0, nan), 0.1: (4500.0, nan)})
        result = FrequencyComparator().compare(native, self.REF)
        assert result.passed is False
        assert result.not_compared == [
            "upper limit at AEP 0.01: NaN",
            "upper limit at AEP 0.1: NaN",
        ]
        assert math.isnan(result.ci_diffs[0.01])

    def test_a_nan_lower_limit_fails(self):
        native = self._good(
            confidence_intervals={0.01: (float("nan"), 15000.0), 0.1: (4500.0, 6000.0)}
        )
        result = FrequencyComparator().compare(native, self.REF)
        assert result.passed is False
        assert result.not_compared == ["lower limit at AEP 0.01: NaN"]

    def test_a_nan_flow_fails(self):
        native = self._good(quantiles={0.01: float("nan"), 0.1: 5000.0})
        result = FrequencyComparator().compare(native, self.REF)
        assert result.passed is False
        assert result.not_compared == ["flow at AEP 0.01: NaN"]
        assert math.isfinite(result.max_diff_pct)

    def test_a_nan_parameter_fails(self):
        native = self._good(
            parameters={"mean_log": float("nan"), "std_log": 0.25, "skew_at_site": 0.1}
        )
        result = FrequencyComparator().compare(native, self.REF)
        assert result.passed is False
        assert result.not_compared == ["parameter mean_log: NaN"]

    def test_aeps_written_differently_are_paired(self):
        """0.67 in a Bulletin 17C fit is the 0.6667 of a reference table."""
        ref = ReferenceResult(quantiles={0.6667: 3966.78})
        native = {"parameters": {}, "quantiles": {0.67: 3966.78}, "confidence_intervals": {}}
        result = FrequencyComparator().compare(native, ref)
        assert result.passed is True
        assert result.quantile_diffs == {0.6667: 0.0}

    def test_aeps_are_not_paired_with_a_different_flood(self):
        ref = ReferenceResult(quantiles={0.005: 100.0})
        native = {"parameters": {}, "quantiles": {0.002: 100.0}, "confidence_intervals": {}}
        result = FrequencyComparator().compare(native, ref)
        assert result.passed is False

    def test_reference_diagnostics_without_a_native_counterpart_are_not_required(self):
        """emafitpr's at-site-only moments and skew MSEs have no native name."""
        ref = ReferenceResult(
            parameters={"mean_log": 3.5, "mean_log_at_site": 3.49, "mse_skew": 0.04},
            quantiles={0.01: 10000.0},
        )
        native = {"parameters": {"mean_log": 3.5}, "quantiles": {0.01: 10000.0}}
        result = FrequencyComparator().compare(native, ref)
        assert result.passed is True
        assert set(result.parameter_diffs) == {"mean_log"}
        assert result.skew_diffs == {}


class TestValidateComputesAtTheReferenceAeps:
    """``Bulletin17C.validate`` drives the fit, so it fits at the reference's AEPs."""

    @staticmethod
    def _fit():
        from flowfreq.bulletin17c import Bulletin17C

        rng = np.random.default_rng(4)
        b17c = Bulletin17C(10 ** rng.normal(3.5, 0.25, 40), np.arange(1950, 1990))
        b17c.run_analysis()
        return b17c

    def test_aeps_written_as_arithmetic_are_compared(self):
        """1 - 0.99 is 0.010000000000000009, and 1/1.5 is no tabulated AEP.

        Every flow here is 1 cfs, absurd; this reported PASS with nothing compared.
        """
        wrong = ReferenceResult(quantiles={1 - 0.99: 1.0, 1 - 0.98: 1.0, 1 / 1.5: 1.0})
        result = self._fit().validate(wrong)
        assert result.passed is False
        assert len(result.quantile_diffs) == 3

    def test_the_reference_flows_are_compared_at_their_own_aeps(self):
        b17c = self._fit()
        aeps = [0.6667, 0.0123]
        flows = b17c.compute_quantiles(aep=np.array(aeps))["flow_cfs"].tolist()
        limits = b17c.compute_confidence_limits(aep=np.array(aeps))
        ref = ReferenceResult(
            parameters=b17c.to_comparison_dict()["parameters"],
            quantiles=dict(zip(aeps, flows)),
            confidence_intervals={
                a: (lo, hi) for a, lo, hi in zip(aeps, limits.lower_5pct, limits.upper_5pct)
            },
        )
        result = b17c.validate(ref)
        assert result.passed is True
        assert result.quantile_diffs == {0.6667: 0.0, 0.0123: 0.0}
        assert result.ci_diffs == {0.6667: 0.0, 0.0123: 0.0}

    def test_station_skew_only_reports_the_skew_it_used(self):
        """emafitpr's skew_weighted (cmoms column 1) is the station skew then.

        Without it the station-only comparison would lack the reference's
        skew_weighted and fail.
        """
        b17c = self._fit()
        params = b17c.to_comparison_dict()["parameters"]
        assert params["skew_weighted"] == params["skew_at_site"]
