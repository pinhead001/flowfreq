"""Native confidence limits keep ``emafit.f``'s monotone step, against a live ``emafitpr``.

``emafitpr`` ends with a step on the limits (``emafit.f:485-491``): working outward
from the middle of its AEP list, it holds each limit at a more frequent AEP at or below
its neighbour, and each at a rarer AEP at or above it. The native limits lacked it, so
on this record (seed 14 of the review's random records: 26 years, one zero, at-site
skew 1.336) the native upper limit rose again toward frequent floods -- 295.2, 286.0
and 282.1 cfs at AEP 0.995, 0.99 and 0.95, where ``emafitpr`` gives 282.1 throughout.
48 of 1,519 random records differed from peakfq for this reason alone, by up to 28 %.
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

from flowfreq.bulletin17c import Bulletin17C, FloodFrequencyAnalysis  # noqa: E402

pytestmark = [pytest.mark.requires_fortran]

FLOWS = np.array(
    [488.0, 710.0, 2300.0, 34300.0, 1030.0, 612.0, 423.0, 145.0, 6190.0, 542.0, 1080.0,
     1300.0, 1320.0, 1690.0, 286.0, 284.0, 667.0, 263.0, 512.0, 1840.0, 970.0, 1070.0,
     1490.0, 253.0, 0.0, 386.0]
)  # fmt: skip
YEARS = np.arange(1949, 1975)


@pytest.mark.parametrize("reverse", [False, True])
def test_native_limits_match_emafitpr_at_frequent_floods(reverse):
    aeps = FloodFrequencyAnalysis.STANDARD_AEP
    aeps = aeps[::-1] if reverse else aeps
    fortran = Bulletin17C(FLOWS, YEARS)
    fortran.run_analysis(engine="fortran")
    want = fortran.compute_confidence_limits(aeps).set_index("aep")
    native = Bulletin17C(FLOWS, YEARS)
    native.run_analysis()
    got = native.compute_confidence_limits(aeps).set_index("aep")
    for aep in (0.995, 0.99, 0.95, 0.9, 0.5, 0.1):
        assert got.lower_5pct[aep] == pytest.approx(want.lower_5pct[aep], rel=1e-4)
        assert got.upper_5pct[aep] == pytest.approx(want.upper_5pct[aep], rel=1e-4)
    for aep in (0.01, 0.002):
        assert got.upper_5pct[aep] == pytest.approx(want.upper_5pct[aep], rel=2e-3)
