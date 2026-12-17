"""The native port of MN2MVARB's step-halved Newton against the Fortran's own.

``flowfreq._mse_ema._mn2mvarb_newton`` is the fallback for scipy's root-find, which
stops on the positive-semi-definite boundary on some records. It is compared here on
every solve a fit of such a record asks for, converged or not: where the Fortran stops
at its iteration limit, the port stops at the same iterate.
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

import flowfreq._mse_ema as M  # noqa: E402
import flowfreq._var_emab as V  # noqa: E402
from flowfreq.bulletin17c import Bulletin17C, ExpectedMomentsAlgorithm  # noqa: E402
from flowfreq.peakfqr import _emafort  # noqa: E402
from tests.test_ci_method import FLOWS  # noqa: E402

pytestmark = [pytest.mark.requires_fortran]


def test_newton_port_matches_the_fortran_on_every_solve(monkeypatch):
    seen = []
    original = M.mn2mvarb

    def spy(mn, s_mn):
        seen.append((np.array(mn, float), np.array(s_mn, float)))
        return original(mn, s_mn)

    monkeypatch.setattr(M, "mn2mvarb", spy)
    monkeypatch.setattr(V, "mn2mvarb", spy)
    for name in ("_cohn_confidence_bounds", "_adje_bias_adjustment", "_detrat_wd"):
        getattr(ExpectedMomentsAlgorithm, name).cache_clear()
    V._quadrature_grids.cache_clear()
    Bulletin17C(
        np.array(FLOWS), np.arange(1915, 1978), regional_skew=-0.301, regional_skew_mse=0.589**2
    ).run_analysis()
    assert len(seen) >= 9
    unconverged = 0
    for mn, s_mn in seen:
        _, s_mc, converged = M._mn2mvarb_newton(mn, s_mn)
        _, s_mc_f = _emafort.mn2mvarb(mn, s_mn)
        unconverged += not converged
        np.testing.assert_allclose(s_mc, s_mc_f, rtol=1e-5, atol=1e-14)
    assert unconverged >= 1  # the record exercises the Fortran's unconverged exit too
