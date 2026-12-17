"""Tests for the validation report writers."""

from __future__ import annotations

import json

from flowfreq.validation.comparisons import FrequencyComparator
from flowfreq.validation.reference import ReferenceResult
from flowfreq.validation.reports import generate_json_report, generate_text_report

REF = ReferenceResult(
    parameters={"mean_log": 3.5, "std_log": 0.25, "skew_at_site": 0.1},
    quantiles={0.01: 10000.0, 0.1: 5000.0},
    confidence_intervals={0.01: (8000.0, 15000.0), 0.1: (4500.0, 6000.0)},
)


def _native(**overrides):
    native = {
        "parameters": {"mean_log": 3.5, "std_log": 0.25, "skew_at_site": 0.1},
        "quantiles": {0.01: 10000.0, 0.1: 5000.0},
        "confidence_intervals": {0.01: (8000.0, 15000.0), 0.1: (4500.0, 6000.0)},
    }
    native.update(overrides)
    return native


def _results():
    comparator = FrequencyComparator()
    return {
        "skew off by 0.5": comparator.compare(
            _native(parameters={"mean_log": 3.5, "std_log": 0.25, "skew_at_site": 0.6}), REF
        ),
        "limit off by 50%": comparator.compare(
            _native(confidence_intervals={0.01: (8000.0, 22500.0), 0.1: (4500.0, 6000.0)}), REF
        ),
        "flow missing": comparator.compare(_native(quantiles={0.1: 5000.0}), REF),
    }


class TestTextReport:
    """Every group is printed, so the one that failed is visible.

    The text report used to list parameters and flows only: a skew 0.5 off
    printed ``[FAIL]``, ``Max diff: 0.000%`` and nothing but zero differences.
    """

    def test_the_failing_skew_is_printed(self) -> None:
        text = generate_text_report(_results())
        block = text.split("[FAIL] skew off by 0.5")[1].split("[FAIL]")[0]
        assert "Skews (absolute):" in block
        assert "skew_at_site: 0.5000" in block

    def test_the_failing_limit_is_printed(self) -> None:
        text = generate_text_report(_results())
        block = text.split("[FAIL] limit off by 50%")[1].split("[FAIL]")[0]
        assert "Confidence limits:" in block
        assert "AEP 0.01: 50.0000%" in block

    def test_what_was_not_compared_is_printed(self) -> None:
        text = generate_text_report(_results())
        assert "Not compared:" in text
        assert "flow at AEP 0.01: not in the native result" in text


class TestJsonReport:
    def test_all_four_groups_and_the_uncompared_values(self) -> None:
        report = json.loads(generate_json_report(_results()))
        entry = report["skew off by 0.5"]
        assert entry["skew_diffs"] == {"skew_at_site": 0.5}
        assert set(entry) >= {"parameter_diffs", "quantile_diffs", "ci_diffs", "skew_diffs"}
        assert report["flow missing"]["not_compared"] == [
            "flow at AEP 0.01: not in the native result"
        ]

    def test_a_nan_difference_is_still_valid_json(self) -> None:
        """json.dumps writes NaN, which strict parsers reject; it is written as null."""
        nan = float("nan")
        result = FrequencyComparator().compare(
            _native(confidence_intervals={0.01: (8000.0, nan), 0.1: (4500.0, 6000.0)}), REF
        )
        text = generate_json_report({"nan": result})

        def reject(constant: str) -> None:
            raise AssertionError(f"{constant} is not JSON")

        report = json.loads(text, parse_constant=reject)
        assert report["nan"]["ci_diffs"]["0.01"] is None
