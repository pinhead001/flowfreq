"""The EMA skew's limits against a live ``emafitpr``: a floor at -1.41, no ceiling.

``emafit.f``'s ``momsadj`` (line 1487) floors every iterate of the EMA fixed point at
-1.41 and sets no upper bound. The native engine clipped to +/-3 instead, so a strongly
negative record converged near -2.5 and put the 1 % flood 37-42 % low (with a regional
skew, 11-16 % high), while a record past +3 was held at 3.
"""

from __future__ import annotations

from pathlib import Path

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
from flowfreq.workflow import compare_engines  # noqa: E402

pytestmark = [pytest.mark.requires_fortran]

EXTRA = Path(__file__).resolve().parents[2] / "vendor" / "peakfqr" / "inst" / "testdata"
EXTRA = EXTRA / "extra_tests"


def _negative_record(seed: int):
    rng = np.random.default_rng(100 + seed)
    flows = np.round(10 ** (3.5 - 0.35 * (rng.gamma(1.2, 1.0, 60) - 1.2)))
    return flows, np.arange(1961, 2021), float(np.sort(flows)[2]) + 1


def _flows(result):
    return dict(zip(np.round(result.quantiles.aep, 4), result.quantiles.flow_cfs))


@pytest.mark.parametrize("seed", [0, 1, 2, 5])
@pytest.mark.parametrize(
    "skew", [dict(station_skew_only=True), dict(regional_skew=-0.3, regional_skew_se=0.35)]
)
def test_negative_skew_floor_matches_emafitpr(seed, skew):
    flows, years, threshold = _negative_record(seed)
    report = compare_engines(flows, years, user_low_outlier_threshold=threshold, **skew)
    assert report.native.skew_station == pytest.approx(
        report.reference.parameters["skew_at_site"], abs=1e-6
    )
    native = _flows(report.native)
    for aep in (0.5, 0.1, 0.01, 0.002):
        assert native[aep] == pytest.approx(report.reference.quantiles[aep], rel=1e-5)


@pytest.mark.skipif(not (EXTRA / "HU0405.psf").exists(), reason="vendored test data absent")
def test_skew_above_three_matches_emafitpr():
    """USGS 03134000, Jerome Fork at Jeromeville OH: at-site skew 3.605 in peakfq 7.5.1's
    own output (HU0405_7_5_1.EXP). Held at 3, its 0.2 % flood was 11.7 % low."""
    from flowfreq.psf import read_psf
    from flowfreq.psf_convert import convert_station, read_psf_peaks

    psf = read_psf(EXTRA / "HU0405.psf")
    station = convert_station(psf.stations["03134000"], read_psf_peaks(psf, EXTRA / "HU0405.psf"))
    native = Bulletin17C(**station.bulletin17c_kwargs()).run_analysis()
    fortran = Bulletin17C(**station.bulletin17c_kwargs()).run_analysis(engine="fortran")
    assert native.skew_station == pytest.approx(3.605, abs=5e-4)
    assert native.skew_station == pytest.approx(fortran.skew_station, abs=1e-6)
    got, want = _flows(native), _flows(fortran)
    for aep in (0.5, 0.1, 0.01, 0.002):
        assert got[aep] == pytest.approx(want[aep], rel=1e-5)
