"""
Comparison engine for native vs reference frequency analysis results.

Compares FlowFreq native EMA output against a
:class:`~flowfreq.validation.reference.ReferenceResult` with configurable
tolerance thresholds per output category.

Every value the reference gives is compared or the comparison fails. A reference
value with no native counterpart, or whose difference is NaN, is listed in
:attr:`ComparisonResult.not_compared`, and a comparison that compared nothing
fails. AEPs are paired through :func:`flowfreq.aep.match_aep`, so a 0.67 in a
Bulletin 17C fit meets the 0.6667 of a reference table.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Tuple

from flowfreq.aep import match_aep
from flowfreq.validation.reference import ReferenceResult

logger = logging.getLogger(__name__)

#: The fitted parameters a native analysis reports
#: (:meth:`~flowfreq.bulletin17c.Bulletin17C.to_comparison_dict`). A reference may carry
#: more: ``emafitpr``'s at-site-only moments, its skew MSEs, the pseudo record length and
#: the weight factor (:func:`~flowfreq.validation.reference.cmoms_to_parameters`). Those
#: have no native counterpart, so they are compared only when the native result gives
#: them; one of these four missing from the native result fails the comparison.
NATIVE_PARAMETERS: Tuple[str, ...] = ("mean_log", "std_log", "skew_at_site", "skew_weighted")


@dataclass
class ComparisonResult:
    """Result of comparing native and reference frequency analyses.

    Parameters
    ----------
    passed : bool
        True if every reference value was compared and every difference is
        within tolerance.
    tolerance_pct : float
        Tolerance threshold used for the comparison.
    parameter_diffs : dict[str, float]
        Parameter name to percent difference mapping.
    quantile_diffs : dict[float, float]
        Reference AEP to percent difference mapping for quantiles.
    ci_diffs : dict[float, float]
        Reference AEP to percent difference mapping for CI bounds, the larger
        of the two; NaN when either bound's difference is NaN.
    skew_diffs : dict[str, float]
        Skew parameter name to **absolute** difference, in skew units.
        Skew is the one LP3 parameter that legitimately passes through zero --
        Big Sandy's at-site skew is 0.0066 -- so a percent difference on it
        measures the denominator, not the disagreement: a gap of 0.016 reads as
        249%. These are judged against ``skew_tolerance_abs`` instead, and are
        excluded from ``parameter_diffs`` and from ``max_diff_pct``.
    max_diff_pct : float
        Maximum percent difference across the finite comparisons. Skews are not
        in it, because they are not measured in percent.
    summary : str
        Human-readable one-line summary of comparison.
    not_compared : list[str]
        Reference values that were not compared, each with the reason: missing
        from the native result, or a NaN difference. Any entry fails the
        comparison.
    """

    passed: bool = False
    tolerance_pct: float = 1.0
    parameter_diffs: dict[str, float] = field(default_factory=dict)
    quantile_diffs: dict[float, float] = field(default_factory=dict)
    ci_diffs: dict[float, float] = field(default_factory=dict)
    skew_diffs: dict[str, float] = field(default_factory=dict)
    max_diff_pct: float = 0.0
    summary: str = ""
    not_compared: list[str] = field(default_factory=list)


def _is_skew(parameter: str) -> bool:
    """Whether a parameter name denotes a skew coefficient.

    Skews are compared in their own units rather than by percent; see
    :meth:`FrequencyComparator.compare_skews`.
    """
    return "skew" in parameter.lower()


def _pct_diff(native_val: float, ref_val: float, scale_floor: float = 0.0) -> float:
    """Compute percent difference between two values.

    Parameters
    ----------
    native_val : float
        Value from the native analysis.
    ref_val : float
        Reference value.
    scale_floor : float, optional
        Lower bound on the denominator. Percent difference is meaningless for a
        quantity that legitimately passes through zero: Big Sandy's at-site
        skew is 0.0066 under peakfq 8.1.0, so an absolute gap of 0.016 -- small,
        in skew units -- divides out to 249%, which then dominates
        ``max_diff_pct`` and hides everything else in the report. With a floor
        of 0.1 the same gap reads 16%. Left at 0.0 the behaviour is unchanged,
        which is what discharges want: they are in the thousands and never
        approach any sane floor.

    Returns
    -------
    float
        Absolute percent difference. Returns 0.0 if both values are zero, and
        NaN if either is NaN.
    """
    if math.isnan(native_val) or math.isnan(ref_val):
        return math.nan
    denominator = max(abs(ref_val), scale_floor)
    if denominator == 0.0:
        return 0.0 if native_val == 0.0 else 100.0
    return abs(native_val - ref_val) / denominator * 100.0


def _aep_text(aep: float) -> str:
    """An AEP as a reader would write it: 0.01, not 0.010000000000000009."""
    return f"{aep:.6g}"


def _native_at(native: Mapping[float, Any], aep: float) -> Optional[Any]:
    """The native value at the same flood as reference ``aep``, or None."""
    key = match_aep(native.keys(), aep)
    if key is None:
        return None
    # match_aep returns float(candidate); look the entry up by the same value.
    return next(value for candidate, value in native.items() if float(candidate) == key)


class FrequencyComparator:
    """Compare native FlowFreq analysis against a reference result.

    Parameters
    ----------
    tolerance_pct : float
        Default tolerance for quantile comparisons.
    parameter_tolerance_pct : float
        Tolerance for LP3 parameter comparisons.
    ci_tolerance_pct : float
        Tolerance for confidence interval comparisons.
    parameter_scale_floor : float
        Denominator floor for parameter percent differences; see
        :func:`_pct_diff`. Applies to non-skew parameters only, not to
        quantiles or confidence intervals.
    skew_tolerance_abs : float
        Tolerance for skew parameters, as an **absolute** difference in skew
        units. Skew is compared this way rather than by percent because it
        legitimately passes through zero; see :meth:`compare_skews`.
    """

    def __init__(
        self,
        tolerance_pct: float = 1.0,
        parameter_tolerance_pct: float = 0.5,
        ci_tolerance_pct: float = 2.0,
        parameter_scale_floor: float = 0.1,
        skew_tolerance_abs: float = 0.05,
    ) -> None:
        self.tolerance_pct = tolerance_pct
        self.parameter_tolerance_pct = parameter_tolerance_pct
        self.ci_tolerance_pct = ci_tolerance_pct
        self.parameter_scale_floor = parameter_scale_floor
        self.skew_tolerance_abs = skew_tolerance_abs

    def compare(
        self,
        native: dict[str, Any],
        reference: ReferenceResult,
    ) -> ComparisonResult:
        """Compare native analysis output against a reference result.

        Parameters
        ----------
        native : dict
            Output from FlowFreq native analysis. Expected keys:
            'parameters', 'quantiles', 'confidence_intervals'.
        reference : ReferenceResult
            Reference result to compare against.

        Returns
        -------
        ComparisonResult
            Detailed comparison with per-field differences. It fails when a
            difference is out of tolerance, when a reference value was not
            compared (listed in ``not_compared``), or when nothing was compared.
        """
        param_diffs = self.compare_parameters(native, reference)
        skew_diffs = self.compare_skews(native, reference)
        quant_diffs = self.compare_quantiles(native, reference)
        ci_diffs = self.compare_ci(native, reference)
        not_compared = self.uncompared(native, reference)

        # Skews are deliberately absent here: they are absolute differences in
        # skew units, so mixing them into a percent maximum would compare
        # unlike quantities and let a near-zero denominator dominate. NaNs are
        # in not_compared, which fails the comparison on its own.
        all_diffs: list[float] = []
        all_diffs.extend(param_diffs.values())
        all_diffs.extend(quant_diffs.values())
        all_diffs.extend(ci_diffs.values())
        max_diff = max((d for d in all_diffs if not math.isnan(d)), default=0.0)

        # A NaN fails every one of these, since NaN <= x is False.
        params_ok = all(d <= self.parameter_tolerance_pct for d in param_diffs.values())
        skews_ok = all(d <= self.skew_tolerance_abs for d in skew_diffs.values())
        quants_ok = all(d <= self.tolerance_pct for d in quant_diffs.values())
        cis_ok = all(d <= self.ci_tolerance_pct for d in ci_diffs.values())
        n_compared = len(param_diffs) + len(skew_diffs) + len(quant_diffs) + len(ci_diffs)
        passed = (
            params_ok and skews_ok and quants_ok and cis_ok and not not_compared and n_compared > 0
        )

        # Build summary
        n_params = len(param_diffs)
        n_quants = len(quant_diffs)
        n_cis = len(ci_diffs)
        status = "PASS" if passed else "FAIL"
        worst_skew = max((d for d in skew_diffs.values() if not math.isnan(d)), default=0.0)
        skew_note = f", skews={len(skew_diffs)} (worst {worst_skew:.4f})" if skew_diffs else ""
        missing_note = f", {len(not_compared)} not compared" if not_compared else ""
        if n_compared == 0:
            summary = f"{status}: nothing compared{missing_note}"
        else:
            summary = (
                f"{status}: max diff {max_diff:.3f}% "
                f"(params={n_params}, quantiles={n_quants}, CIs={n_cis}{skew_note}"
                f"{missing_note})"
            )
        for item in not_compared:
            logger.warning("not compared: %s", item)

        return ComparisonResult(
            passed=passed,
            tolerance_pct=self.tolerance_pct,
            parameter_diffs=param_diffs,
            quantile_diffs=quant_diffs,
            ci_diffs=ci_diffs,
            skew_diffs=skew_diffs,
            max_diff_pct=max_diff,
            summary=summary,
            not_compared=not_compared,
        )

    def uncompared(self, native: dict[str, Any], ref: ReferenceResult) -> List[str]:
        """The reference values the comparison did not reach, with the reason.

        Parameters
        ----------
        native : dict
            Native analysis output.
        ref : ReferenceResult
            Reference result.

        Returns
        -------
        list of str
            One line per value: missing from the native result, or NaN. A
            reference parameter outside :data:`NATIVE_PARAMETERS` that the
            native result does not give is not listed; it has no native
            counterpart.
        """
        missing = "not in the native result"
        items: List[str] = []
        native_params = native.get("parameters", {}) or {}
        for key, ref_val in ref.parameters.items():
            if key not in native_params:
                if key in NATIVE_PARAMETERS:
                    items.append(f"parameter {key}: {missing}")
                continue
            if math.isnan(float(native_params[key])) or math.isnan(float(ref_val)):
                items.append(f"parameter {key}: NaN")

        native_quantiles = native.get("quantiles", {}) or {}
        for aep, ref_val in ref.quantiles.items():
            value = _native_at(native_quantiles, aep)
            if value is None:
                items.append(f"flow at AEP {_aep_text(aep)}: {missing}")
            elif math.isnan(float(value)) or math.isnan(float(ref_val)):
                items.append(f"flow at AEP {_aep_text(aep)}: NaN")

        native_cis = native.get("confidence_intervals", {}) or {}
        for aep, (ref_lo, ref_hi) in ref.confidence_intervals.items():
            bounds = _native_at(native_cis, aep)
            if bounds is None:
                items.append(f"limits at AEP {_aep_text(aep)}: {missing}")
                continue
            nat_lo, nat_hi = bounds
            for name, nat, ref_bound in (("lower", nat_lo, ref_lo), ("upper", nat_hi, ref_hi)):
                if math.isnan(float(nat)) or math.isnan(float(ref_bound)):
                    items.append(f"{name} limit at AEP {_aep_text(aep)}: NaN")
        return items

    def compare_parameters(self, native: dict[str, Any], ref: ReferenceResult) -> dict[str, float]:
        """Compare LP3 parameters between native and reference.

        Parameters
        ----------
        native : dict
            Native analysis output with 'parameters' key.
        ref : ReferenceResult
            Reference result.

        Returns
        -------
        dict[str, float]
            Parameter name to percent difference, for the parameters both
            give; see :meth:`uncompared` for the rest.
        """
        diffs: dict[str, float] = {}
        native_params = native.get("parameters", {}) or {}

        for key, ref_val in ref.parameters.items():
            if _is_skew(key):
                continue  # compared in skew units by compare_skews
            if key in native_params:
                diffs[key] = _pct_diff(
                    float(native_params[key]),
                    float(ref_val),
                    scale_floor=self.parameter_scale_floor,
                )

        return diffs

    def compare_skews(self, native: dict[str, Any], ref: ReferenceResult) -> dict[str, float]:
        """Compare skew parameters by absolute difference, in skew units.

        Percent difference is the wrong metric for a quantity that passes
        through zero. Big Sandy's reference at-site skew is 0.0066, so an
        absolute gap of 0.016 -- small, in skew units -- divides out to 249%
        and swamps every other number in the report.

        Parameters
        ----------
        native : dict
            Native analysis output with a 'parameters' key.
        ref : ReferenceResult
            Reference result.

        Returns
        -------
        dict[str, float]
            Skew parameter name to absolute difference, for the skews both
            give; see :meth:`uncompared` for the rest.
        """
        diffs: dict[str, float] = {}
        native_params = native.get("parameters", {}) or {}

        for key, ref_val in ref.parameters.items():
            if not _is_skew(key):
                continue
            if key in native_params:
                diffs[key] = abs(float(native_params[key]) - float(ref_val))

        return diffs

    def compare_quantiles(self, native: dict[str, Any], ref: ReferenceResult) -> dict[float, float]:
        """Compare quantile estimates between native and reference.

        Parameters
        ----------
        native : dict
            Native analysis output with 'quantiles' key.
        ref : ReferenceResult
            Reference result.

        Returns
        -------
        dict[float, float]
            Reference AEP to percent difference, for the AEPs the native
            result gives (paired by :func:`~flowfreq.aep.match_aep`); see
            :meth:`uncompared` for the rest.
        """
        diffs: dict[float, float] = {}
        native_quantiles = native.get("quantiles", {}) or {}

        for aep, ref_val in ref.quantiles.items():
            value = _native_at(native_quantiles, aep)
            if value is not None:
                diffs[aep] = _pct_diff(float(value), float(ref_val))

        return diffs

    def compare_ci(self, native: dict[str, Any], ref: ReferenceResult) -> dict[float, float]:
        """Compare confidence intervals between native and reference.

        The percent difference is the maximum of lower and upper bound
        differences for each AEP, and NaN when either is NaN.

        Parameters
        ----------
        native : dict
            Native analysis output with 'confidence_intervals' key.
        ref : ReferenceResult
            Reference result.

        Returns
        -------
        dict[float, float]
            Reference AEP to percent difference on bounds, for the AEPs the
            native result gives; see :meth:`uncompared` for the rest.
        """
        diffs: dict[float, float] = {}
        native_cis: Dict[float, Tuple[float, float]] = native.get("confidence_intervals", {}) or {}

        for aep, (ref_lo, ref_hi) in ref.confidence_intervals.items():
            bounds = _native_at(native_cis, aep)
            if bounds is None:
                continue
            nat_lo, nat_hi = bounds
            diff_lo = _pct_diff(float(nat_lo), float(ref_lo))
            diff_hi = _pct_diff(float(nat_hi), float(ref_hi))
            # max() would drop a NaN: max(0.0, nan) is 0.0.
            diffs[aep] = math.nan if math.isnan(diff_lo + diff_hi) else max(diff_lo, diff_hi)

        return diffs
