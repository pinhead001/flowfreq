"""Tests for the benchmark report formatting."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from flowfreq.validation import benchmarks
from flowfreq.validation.benchmarks import format_benchmark_report, print_benchmark_report


def _result(passed: bool, max_diff_pct: float, summary: str) -> SimpleNamespace:
    return SimpleNamespace(
        passed=passed, max_diff_pct=max_diff_pct, summary=summary, not_compared=[]
    )


def test_format_matches_what_print_wrote():
    results = {"big_sandy": _result(passed=True, max_diff_pct=0.012, summary="ok")}
    text = format_benchmark_report(results)
    assert "FlowFreq Benchmark Report" in text
    assert "[PASS] big_sandy" in text and "Max diff: 0.012%" in text
    assert "Total: 1/1 passed" in text


def test_format_is_exactly_the_old_printout():
    """Line for line what print_benchmark_report printed before 0.32.0 (a name with no
    known deviations, so the text is the whole report)."""
    failed = _result(passed=False, max_diff_pct=1.5, summary="skew off")
    failed.not_compared = ["confidence limits"]
    text = format_benchmark_report({"example": failed})
    assert text == "\n".join(
        [
            "",
            "=" * 60,
            "  FlowFreq Benchmark Report",
            "=" * 60,
            "",
            "  [FAIL] example",
            "         Max diff: 1.500%",
            "         skew off",
            "         not compared -- confidence limits",
            "",
            "-" * 60,
            "  Total: 0/1 passed",
            "=" * 60,
            "",
        ]
    )


def test_format_with_no_benchmarks():
    assert "Total: 0/0 passed" in format_benchmark_report({})


def test_print_benchmark_report_is_deprecated(capsys):
    with pytest.warns(DeprecationWarning, match="format_benchmark_report"):
        print_benchmark_report({})
    assert "Total: 0/0 passed" in capsys.readouterr().out


def test_no_print_calls_in_benchmarks_module():
    tree = ast.parse(Path(benchmarks.__file__).read_text(encoding="utf-8"))
    assert not [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
    ]
