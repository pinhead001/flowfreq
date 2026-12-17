"""Alternative equation sets for a basin that is partly outside the state.

NSS gives each located set its share of the basin inside the state, so two sets for the same
ground each carry that share. Until 0.31.1 ``assemble`` treated sets as alternatives only
when their shares summed past 100, so a basin less than half in the state had its
alternatives area-weighted together (Arizona's 1 % flow 66 % high), ``region=`` ignored and
the coverage double-counted; between about half and all of it, even ``region=`` was refused.
The libraries used here are the packaged ones, with no StreamStats call.
"""

from __future__ import annotations

import logging
import math
from typing import Dict, List, Tuple

import pytest

from flowfreq.regression.library import load_state
from flowfreq.streamstats import RegressionRegionLocation
from flowfreq.ungaged import assemble


def _loc(code: str, percent: float) -> RegressionRegionLocation:
    return RegressionRegionLocation(
        region_id=0, code=code, name=code, percent_weight=percent, area_sq_mi=1.0
    )


def _middle(state: str, *regions: str) -> Dict[str, float]:
    """Characteristics at the geometric middle of the regions' published ranges."""
    out: Dict[str, float] = {}
    for eq in load_state(state).equations:
        if eq.region_code in regions:
            for v in (*eq.variables, *eq.applicability):
                lo, hi = v.minimum, v.maximum
                if lo is None or hi is None:
                    continue
                out[v.code] = math.sqrt(lo * hi) if lo > 0 else (lo + hi) / 2
    return out


def _q1(state: str, pairs: List[Tuple[str, float]], characteristics, **kw):
    logging.disable(logging.CRITICAL)
    try:
        a = assemble(
            load_state(state),
            [_loc(code, w) for code, w in pairs],
            characteristics,
            aeps=[0.01],
            allow_extrapolation=False,
            weighting_space="linear",
            **kw,
        )
    finally:
        logging.disable(logging.NOTSET)
    return float(a.quantiles.iloc[0]["flow_cfs"]), a


CASES = {
    # Vermont: a three-variable set and a drainage-area-only set, both statewide, in
    # preference tiers.
    "VT": (["GC2067", "GC2068"], lambda: _middle("VT", "1")),
    # Maryland Piedmont: rural and urban sets, gated at 10 % impervious.
    "MD": (
        ["GC1480", "GC1481"],
        lambda: {
            **_middle("MD", "Piedmont (Urban)", "Piedmont and Blue Ridge (Rural)"),
            "IMPERV": 25.0,
        },
    ),
    # Arizona: High Elevation over the Colorado Plateau, gated at 7,500 ft.
    "AZ": (["GC1618", "GC1619"], lambda: {**_middle("AZ", "1", "2"), "ELEV": 7600.0}),
}


@pytest.mark.parametrize("state", sorted(CASES))
@pytest.mark.parametrize("share", [60.0, 45.0, 20.0])
def test_alternatives_are_not_blended_when_part_of_the_basin_is_out_of_state(state, share):
    codes, characteristics = CASES[state]
    ch = characteristics()
    whole, whole_a = _q1(state, [(c, 100.0) for c in codes], ch)
    part, part_a = _q1(state, [(c, share) for c in codes], ch)
    assert part == pytest.approx(whole, rel=1e-12)
    assert [r.code for r in part_a.used] == [r.code for r in whole_a.used]
    assert part_a.covered_percent == pytest.approx(share)
    assert {r.code for r in part_a.alternatives} == {r.code for r in whole_a.alternatives}


def test_new_hampshire_companion_set():
    ch = _middle("NH", "1")
    whole, _ = _q1("NH", [("GC1460", 100.0)], ch)
    part, a = _q1("NH", [("GC1460", 45.0)], ch)
    assert part == pytest.approx(whole, rel=1e-12)
    assert a.covered_percent == pytest.approx(45.0)


@pytest.mark.parametrize("share", [60.0, 45.0])
def test_a_region_choice_is_honoured(share):
    ch = _middle("VT", "1", "2")
    for choice in ("GC2067", "GC2068"):
        whole, _ = _q1("VT", [("GC2067", 100.0), ("GC2068", 100.0)], ch, region=choice)
        part, a = _q1("VT", [("GC2067", share), ("GC2068", share)], ch, region=choice)
        assert [r.code for r in a.used] == [choice]
        assert part == pytest.approx(whole, rel=1e-12)


def test_a_partition_is_still_area_weighted():
    """Two sets in the same tier are pieces of one map, not alternatives."""
    lib = load_state("IA")
    tier = lib.region_preference.tiers[0]
    codes = list(tier[:2])  # Iowa's library codes are the NSS codes
    _, a = _q1("IA", [(codes[0], 30.0), (codes[1], 15.0)], _middle("IA", *codes))
    assert sorted(r.code for r in a.used) == sorted(codes)
    assert a.covered_percent == pytest.approx(45.0)


def test_a_boundary_crossing_partly_out_of_state_still_names_its_regions():
    """Maryland's gated Piedmont pair beside the ungated Coastal Plain, half the basin in
    Pennsylvania: the ungated set is part of each side, so the choice covers the 50 %."""
    from flowfreq.ungaged import OverlappingRegionsError

    regions = ("Piedmont (Urban)", "Piedmont and Blue Ridge (Rural)", "Western Coastal Plain")
    ch = {**_middle("MD", *regions), "IMPERV": 5.0}
    pairs = [("GC1480", 30.0), ("GC1481", 30.0), ("GC1479", 20.0)]
    with pytest.raises(OverlappingRegionsError):
        _q1("MD", pairs, ch)
    _, a = _q1("MD", pairs, ch, region=["GC1480", "GC1479"])
    assert sorted(r.code for r in a.used) == ["GC1479", "GC1480"]
    assert a.covered_percent == pytest.approx(50.0)
