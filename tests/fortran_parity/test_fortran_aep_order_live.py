"""``engine="fortran"`` limits do not depend on the order the AEPs are asked in.

``emafitpr`` assumes its probabilities ascend (rare AEPs last): its monotone step on the
limits (``emafit.f:485-491``) works outward from the middle index on that assumption.
Asked for ``[0.01, 0.1, 0.5]``, Big Sandy's 1 % flood of 18,860 cfs came back with
limits of 8,944-13,440 cfs, both below the flood itself.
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

from flowfreq.bulletin17c import Bulletin17C  # noqa: E402
from flowfreq.validation.benchmarks import load_case  # noqa: E402

pytestmark = [pytest.mark.requires_fortran]


def _big_sandy() -> Bulletin17C:
    case = load_case("big_sandy_03606500")
    peaks = {int(k): v for k, v in case["systematic_peaks"].items()}
    return Bulletin17C(np.array(list(peaks.values())), np.array(list(peaks)))


@pytest.mark.parametrize("order", [[0.01, 0.1, 0.5], [0.1, 0.01, 0.5], [0.5, 0.1, 0.01]])
def test_limits_do_not_depend_on_aep_order(order):
    want = _big_sandy()
    want.run_analysis(engine="fortran")
    expected = want.compute_confidence_limits(np.array([0.5, 0.1, 0.01])).set_index("aep")

    b17c = _big_sandy()
    b17c.run_analysis(engine="fortran")
    got = b17c.compute_confidence_limits(np.array(order))
    assert list(got["aep"]) == order  # rows in the order asked for
    got = got.set_index("aep")
    for aep in order:
        assert got.lower_5pct[aep] == pytest.approx(expected.lower_5pct[aep], rel=1e-12)
        assert got.upper_5pct[aep] == pytest.approx(expected.upper_5pct[aep], rel=1e-12)
        assert got.lower_5pct[aep] < got.flow_cfs[aep] < got.upper_5pct[aep]
