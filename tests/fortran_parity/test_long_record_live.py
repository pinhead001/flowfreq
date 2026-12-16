"""Records of more than 150 years, counting the historic period, against a live ``emafitpr``.

``mseg_all``'s ADJE branch (``emafit.f:1600-1620``) caps the record length at 150 both
in ``mseg()`` and in the uncensored reference record of its bias adjustment. The native
engine capped the first and not the second, so on a long record with a regional skew its
at-site skew MSE came out about n/150 too large and the regional skew got too much
weight: 80 gaged years with history back to 1800 put the 1 % flood 2.3 % low and the
0.2 % flood 4.5 % low. No golden file is that long, so these call the Fortran directly.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip(
    "flowfreq.peakfqr",
    reason="Fortran extension not built; run python build_fortran/build.py "
    "(see docs/FORTRAN_UPLOAD.md)",
    # See tests/fortran_parity/test_fortran_oracles.py's exc_type comment.
    exc_type=ImportError,
)

from flowfreq.workflow import compare_engines  # noqa: E402

pytestmark = [pytest.mark.requires_fortran]


def _record(start: int):
    """80 gaged years from 1940 and one historic flood, the historic period from ``start``."""
    rng = np.random.default_rng(5)
    n = 80
    shape = 4 / 0.8**2
    flows = np.round(10 ** (3.6 + 0.3 * (rng.gamma(shape, size=n) - shape) * 0.8 / 2))
    years = np.arange(1940, 1940 + n)
    threshold = float(np.sort(flows)[-2])
    return dict(
        peak_flows=np.append(flows, round(threshold * 1.4)),
        water_years=np.append(years, start + 5),
        peak_codes=[None] * n + ["7"],
        perception_thresholds={(start, 1939): threshold},
        regional_skew=-0.1,
        regional_skew_se=0.35,
    )


@pytest.mark.parametrize("start", [1870, 1800, 1700])
def test_long_historic_period_matches_emafitpr(start):
    kw = _record(start)
    report = compare_engines(kw.pop("peak_flows"), kw.pop("water_years"), **kw)
    native, reference = report.native, report.reference
    assert native.skew_used == pytest.approx(reference.parameters["skew_weighted"], abs=1e-5)
    flows = dict(zip(np.round(native.quantiles.aep, 4), native.quantiles.flow_cfs))
    for aep in (0.1, 0.01, 0.002):
        assert flows[aep] == pytest.approx(reference.quantiles[aep], rel=1e-5)
    assert max(report.comparison.ci_diffs.values()) < 0.05  # percent
