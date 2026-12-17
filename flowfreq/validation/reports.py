"""
Report generation for validation results.

Produces text and JSON reports from comparison and benchmark results.
"""

from __future__ import annotations

import json
import logging
import math
from typing import Any, Dict, Mapping, Optional

from flowfreq.validation.comparisons import ComparisonResult

logger = logging.getLogger(__name__)


def _json_number(value: float) -> Optional[float]:
    """A difference for JSON: NaN, which strict parsers reject, is written as null."""
    return None if math.isnan(value) else value


def _json_diffs(diffs: Mapping[Any, float]) -> Dict[str, Optional[float]]:
    return {str(k): _json_number(v) for k, v in diffs.items()}


def generate_text_report(results: dict[str, ComparisonResult]) -> str:
    """Generate a plain-text validation report.

    Parameters
    ----------
    results : dict[str, ComparisonResult]
        Benchmark name to comparison result mapping.

    Returns
    -------
    str
        Formatted text report.
    """
    lines: list[str] = []
    lines.append("FlowFreq Validation Report")
    lines.append("=" * 40)

    n_pass = sum(1 for r in results.values() if r.passed)
    n_total = len(results)
    lines.append(f"Overall: {n_pass}/{n_total} passed")
    lines.append("")

    for name, result in results.items():
        status = "PASS" if result.passed else "FAIL"
        lines.append(f"[{status}] {name}")
        lines.append(f"  Max diff: {result.max_diff_pct:.3f}%")
        lines.append(f"  Tolerance: {result.tolerance_pct}%")
        lines.append(f"  {result.summary}")

        # Every group, so the one that failed is visible: a skew 0.5 off used
        # to print only the parameters and flows, all of them at 0%.
        if result.parameter_diffs:
            lines.append("  Parameters:")
            for param, diff in result.parameter_diffs.items():
                lines.append(f"    {param}: {diff:.4f}%")

        if result.skew_diffs:
            lines.append("  Skews (absolute):")
            for param, diff in result.skew_diffs.items():
                lines.append(f"    {param}: {diff:.4f}")

        if result.quantile_diffs:
            lines.append("  Quantiles:")
            for aep, diff in sorted(result.quantile_diffs.items()):
                lines.append(f"    AEP {aep:g}: {diff:.4f}%")

        if result.ci_diffs:
            lines.append("  Confidence limits:")
            for aep, diff in sorted(result.ci_diffs.items()):
                lines.append(f"    AEP {aep:g}: {diff:.4f}%")

        if result.not_compared:
            lines.append("  Not compared:")
            for item in result.not_compared:
                lines.append(f"    {item}")

        lines.append("")

    return "\n".join(lines)


def generate_json_report(results: dict[str, ComparisonResult]) -> str:
    """Generate a JSON validation report.

    Parameters
    ----------
    results : dict[str, ComparisonResult]
        Benchmark name to comparison result mapping.

    Returns
    -------
    str
        JSON string.
    """
    report: dict[str, Any] = {}

    for name, result in results.items():
        report[name] = {
            "passed": result.passed,
            "max_diff_pct": _json_number(result.max_diff_pct),
            "tolerance_pct": result.tolerance_pct,
            "summary": result.summary,
            "parameter_diffs": _json_diffs(result.parameter_diffs),
            "skew_diffs": _json_diffs(result.skew_diffs),
            "quantile_diffs": _json_diffs(result.quantile_diffs),
            "ci_diffs": _json_diffs(result.ci_diffs),
            "not_compared": list(result.not_compared),
        }

    return json.dumps(report, indent=2)
