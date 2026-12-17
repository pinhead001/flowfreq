"""Tests for benchmark framework."""

from __future__ import annotations

import pathlib

import pytest

import flowfreq.validation
from flowfreq.validation.benchmarks import (
    BENCHMARKS,
    DATA_DIR,
    Benchmark,
    load_case,
    register_benchmarks,
    run_all_benchmarks,
)
from tests.fixtures.big_sandy import SYSTEMATIC_PEAKS


class TestBenchmark:
    """Tests for Benchmark class."""

    def test_register_benchmarks(self) -> None:
        """register_benchmarks populates the registry."""
        register_benchmarks()
        assert "big_sandy" in BENCHMARKS

    def test_big_sandy_benchmark_fields(self) -> None:
        """Big Sandy benchmark has expected fields."""
        register_benchmarks()
        bm = BENCHMARKS["big_sandy"]
        assert bm.name == "big_sandy"
        assert len(bm.peaks) > 40
        assert len(bm.historical) > 0
        assert len(bm.expected_quantiles) > 0

    def test_simple_benchmark_run_native(self) -> None:
        """run_native succeeds on a simple (systematic-only) benchmark."""
        bm = Benchmark(
            name="simple_test",
            peaks=dict(SYSTEMATIC_PEAKS),
            regional_skew=-0.5,
            regional_skew_sd=0.55,
        )
        result = bm.run_native()
        assert "parameters" in result
        assert "quantiles" in result
        assert "mean_log" in result["parameters"]

    def test_simple_benchmark_validate(self) -> None:
        """validate_against_expected returns a ComparisonResult for simple case."""
        # Use a small subset of expected quantiles with generous tolerance
        bm = Benchmark(
            name="simple_test",
            peaks=dict(SYSTEMATIC_PEAKS),
            expected_parameters={"mean_log": 3.717272, "std_log": 0.289200},
            expected_quantiles={0.01: 23158.65},
            regional_skew=-0.5,
            regional_skew_sd=0.55,
            tolerance_pct=50.0,  # Generous since systematic-only vs full analysis
        )
        result = bm.validate_against_expected()
        assert result.summary is not None
        assert result.max_diff_pct >= 0

    def test_run_all_benchmarks(self) -> None:
        """run_all_benchmarks processes all registered benchmarks."""
        results = run_all_benchmarks()
        assert "big_sandy" in results
        assert results["big_sandy"].summary is not None

    def test_big_sandy_passes_against_peakfq_810(self) -> None:
        """The benchmark is only worth shipping if it can pass.

        It could not before: it validated against the 2012 PeakfqSA manual,
        which peakfq 8.1.0 does not reproduce, so a correct implementation was
        guaranteed a FAIL. It now compares against the 8.1.0 reference.
        """
        assert run_all_benchmarks()["big_sandy"].passed

    def test_big_sandy_compares_every_reference_flow(self) -> None:
        """The reference has 14 flows; 13 were compared and 0.6667 was skipped.

        The fit tabulates the 1.5-year flood at 0.67, and an exact float match
        never found it. The benchmark now fits at the reference's own AEPs.
        """
        result = run_all_benchmarks()["big_sandy"]
        assert len(result.quantile_diffs) == 14
        assert 0.6667 in result.quantile_diffs
        assert len(result.ci_diffs) == 3
        assert result.not_compared == []

    def test_every_registered_benchmark_can_be_fitted(self) -> None:
        """Two entries used to be registered with no peaks at all.

        fortran_respec and skew_weighting are routine-level checks of moms_p3,
        p3est_ema and detrat, not frequency analyses, so every run of
        `flowfreq benchmark` ended in "zero-size array to reduction operation
        minimum". They are covered by tests/test_r_fixtures.py instead.
        """
        register_benchmarks()
        assert BENCHMARKS
        for name, bm in BENCHMARKS.items():
            assert bm.peaks, f"benchmark {name} has no peaks to fit"

    def test_run_native_rejects_a_benchmark_with_no_peaks(self) -> None:
        with pytest.raises(ValueError, match="no systematic peaks"):
            Benchmark(name="empty").run_native()

    def test_both_skews_are_compared(self) -> None:
        """The skew defect the benchmark excused is fixed (TODO.md P3), so both are compared.

        `flowfreq validate` still printed "known deviation, not compared --
        skew_weighted: ... -0.1009 vs -0.1563. Open: TODO.md P3." The native
        weighted skew is -0.156304 against the reference's -0.156306.
        """
        register_benchmarks()
        bm = BENCHMARKS["big_sandy"]
        assert bm.known_deviations == {}
        result = bm.validate_against_expected()
        assert set(result.skew_diffs) == {"skew_weighted", "skew_at_site"}
        assert result.skew_diffs["skew_weighted"] < 1e-5
        assert result.skew_diffs["skew_at_site"] < 1e-3
        assert set(result.parameter_diffs) == {"mean_log", "std_log"}

    def test_tolerances_are_near_the_measured_differences(self) -> None:
        """5 % flows and 15 % limits hid regressions; the worst differences are 0.0002 % and 0.008 %."""
        register_benchmarks()
        bm = BENCHMARKS["big_sandy"]
        assert bm.tolerance_pct <= 0.1
        assert bm.ci_tolerance_pct <= 0.5
        assert bm.parameter_tolerance_pct <= 0.1
        assert bm.skew_tolerance_abs <= 0.01

    def test_a_skew_off_by_more_than_its_tolerance_fails(self) -> None:
        register_benchmarks()
        bm = BENCHMARKS["big_sandy"]
        off = Benchmark(
            **{
                **{f: getattr(bm, f) for f in bm.__dataclass_fields__},
                "expected_parameters": {**bm.expected_parameters, "skew_at_site": 0.05},
            }
        )
        result = off.validate_against_expected()
        assert result.passed is False
        assert result.skew_diffs["skew_at_site"] > bm.skew_tolerance_abs

    def test_the_report_names_no_stale_deviation(self, capsys) -> None:
        from flowfreq.validation.benchmarks import print_benchmark_report

        print_benchmark_report(run_all_benchmarks())
        out = capsys.readouterr().out
        assert "known deviation" not in out
        assert "Total: 1/1 passed" in out


class TestPackagedCases:
    """Benchmark data ships with the package; tests/ does not."""

    def test_load_case_reads_packaged_data(self) -> None:
        case = load_case("big_sandy_03606500")
        assert case["name"] == "big_sandy"
        assert len(case["systematic_peaks"]) == 44

    def test_unknown_case_names_what_is_available(self) -> None:
        with pytest.raises(FileNotFoundError, match="big_sandy_03606500"):
            load_case("no_such_site")

    def test_case_data_is_not_reachable_only_from_the_repo_root(self) -> None:
        """The defect this replaced: benchmarks.py imported from tests/.

        tests/ is not in [tool.setuptools.packages.find], so `flowfreq
        benchmark` raised ModuleNotFoundError for every installed user. The
        data directory has to resolve relative to the package itself.
        """
        assert DATA_DIR.is_dir()
        assert DATA_DIR.is_relative_to(pathlib.Path(flowfreq.validation.__file__).parent)
