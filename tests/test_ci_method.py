"""How the confidence limits were computed, and peakfq's solver as the fallback (review item 4).

scipy's root-find in ``mn2mvarb`` stops on the positive-semi-definite boundary on some
records (2.6 % of random ones). Until 0.31.1 that raised, and the EMA's limits silently
fell back to the symmetric approximation: on the record below the 1 % limits were off
peakfq's by up to 35x. peakfq's own step-halved Newton (``emafit.f`` MN2MVARB) is now
the fallback, and ``FrequencyResults.ci_method`` says which way the limits were made.
"""

from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pytest

from flowfreq.bulletin17c import (
    CI_ASYMMETRIC,
    CI_ASYMMETRIC_UNCONVERGED,
    CI_SYMMETRIC,
    CI_SYMMETRIC_FALLBACK,
    Bulletin17C,
    ExpectedMomentsAlgorithm,
)

#: 63 annual peaks (1915-1977) with a regional skew of -0.301 (SE 0.589).
FLOWS = [
    245.0, 301.0, 274.0, 734.0, 245.0, 861.0, 67.4, 1610.0, 114.0, 294.0, 92.4,
    302.0, 969.0, 585.0, 346.0, 322.0, 1410.0, 759.0, 104.0, 248.0, 971.0, 204.0,
    95.8, 246.0, 216.0, 1470.0, 1240.0, 1730.0, 124.0, 881.0, 552.0, 220.0, 1150.0,
    77.2, 406.0, 529.0, 1080.0, 155.0, 94.9, 318.0, 487.0, 136.0, 1130.0, 755.0,
    323.0, 601.0, 810.0, 532.0, 590.0, 230.0, 1090.0, 336.0, 125.0, 940.0, 514.0,
    51.3, 684.0, 856.0, 809.0, 1560.0, 209.0, 116.0, 336.0,
]  # fmt: skip

#: emafitpr's 90-percent limits on that record, from a live call (engine="fortran").
PEAKFQ = {
    0.5: (127.7922527975203, 474.44496770368886),
    0.1: (1037.0984156988693, 2087.3492556399815),
    0.01: (1514.0122620054046, 9279.402296365137),
}


def _kwargs():
    return dict(
        peak_flows=np.array(FLOWS),
        water_years=np.arange(1915, 1978),
        regional_skew=-0.301,
        regional_skew_mse=0.589**2,
    )


def _clear_caches():
    for name in ("_cohn_confidence_bounds", "_adje_bias_adjustment", "_detrat_wd"):
        getattr(ExpectedMomentsAlgorithm, name).cache_clear()


def test_limits_match_peakfq_where_scipy_gives_up():
    _clear_caches()
    result = Bulletin17C(**_kwargs()).run_analysis()
    limits = result.confidence_limits.set_index(np.round(result.confidence_limits.aep, 4))
    for aep, (low, high) in PEAKFQ.items():
        assert limits.lower_5pct[aep] == pytest.approx(low, rel=2e-3)
        assert limits.upper_5pct[aep] == pytest.approx(high, rel=2e-3)
    # peakfq's own Newton stops at its iteration limit on one solve here, as the native
    # port does; both use the last iterate, and the method says so.
    assert result.ci_method == CI_ASYMMETRIC_UNCONVERGED


def test_an_ordinary_fit_reports_asymmetric_limits():
    rng = np.random.default_rng(3)
    flows = np.round(10 ** rng.normal(3.0, 0.3, 50))
    result = Bulletin17C(flows, np.arange(1950, 2000)).run_analysis()
    assert result.ci_method == CI_ASYMMETRIC
    mom = Bulletin17C(flows, np.arange(1950, 2000)).run_analysis(method="mom")
    assert mom.ci_method == CI_SYMMETRIC


def test_a_failed_asymmetric_computation_is_reported():
    _clear_caches()
    with patch("flowfreq._var_emab.var_emab", side_effect=RuntimeError("boom")):
        result = Bulletin17C(**_kwargs()).run_analysis()
    _clear_caches()
    assert result.ci_method == CI_SYMMETRIC_FALLBACK


def test_the_gaged_report_cautions_when_limits_are_not_peakfqs():
    from flowfreq.reporting.gaged import _ci_method_note

    assert _ci_method_note(CI_ASYMMETRIC) is None
    assert "symmetric approximation" in (_ci_method_note(CI_SYMMETRIC_FALLBACK) or "")
    assert "iteration limit" in (_ci_method_note(CI_ASYMMETRIC_UNCONVERGED) or "")


def test_run_ffa_passes_the_method_on():
    from flowfreq.workflow import run_ffa

    _clear_caches()
    out = run_ffa(np.array(FLOWS), np.arange(1915, 1978), regional_skew=-0.301,
                  regional_skew_se=0.589)  # fmt: skip
    assert out["parameters"]["ci_method"] == CI_ASYMMETRIC_UNCONVERGED
