"""Alberta Transportation's runoff-supply bound, against the guidelines' printed examples.

Hydrotechnical Design Guidelines for Stream Crossings (2006), p. 6: four unit discharges; and
the runoff depth map report (2006), p. 5: the large-basin depth adjustment.
"""

from __future__ import annotations

import pytest

from flowfreq import alberta
from flowfreq.peak_sources import CFS_PER_CMS
from flowfreq.regression.equations import OutOfRangeError

# (d mm, Tp hours, q m3/s per km2 as printed)
PRINTED = [(35, 40, 0.25), (40, 20, 0.55), (60, 20, 0.83), (80, 20, 1.1)]


@pytest.mark.parametrize("depth, hours, printed", PRINTED)
def test_unit_discharge_examples(depth: float, hours: float, printed: float) -> None:
    # Printed to two figures: 0.243 as 0.25, 1.11 as 1.1.
    assert alberta.unit_discharge(depth, hours) == pytest.approx(printed, rel=0.03)
    assert alberta.unit_discharge(depth, hours) == pytest.approx(depth / (3.6 * hours))


def test_the_snowmelt_design_values_are_the_first_example() -> None:
    assert (alberta.SNOWMELT_DEPTH_MM, alberta.SNOWMELT_TP_HOURS) == (35.0, 40.0)
    assert alberta.unit_discharge(40) == alberta.unit_discharge(40, alberta.RAINFALL_TP_HOURS)


def test_bound_for_one_region() -> None:
    bound = alberta.runoff_supply_bound(43.0, 40.0)
    assert bound.unit_discharge == pytest.approx(0.5556, abs=1e-4)
    assert bound.flow_cms == pytest.approx(0.5556 * 43.0, rel=1e-3)
    assert bound.flow_cfs == pytest.approx(bound.flow_cms * CFS_PER_CMS)
    assert bound.kind == "upper bound on peak flow from runoff supply; not a T-year flood"
    assert bound.notes == ("assumes no significant routing in the basin",)


def test_bound_for_a_basin_over_two_regions() -> None:
    bound = alberta.runoff_supply_bound(100.0, parts=[(60.0, 80.0, 20.0), (40.0, 35.0, 40.0)])
    expected = (60.0 * 80.0 / 72.0 + 40.0 * 35.0 / 144.0) / 100.0
    assert bound.unit_discharge == pytest.approx(expected)
    assert "area-weighted" in bound.notes[0]
    with pytest.raises(ValueError, match="sum to 90"):
        alberta.runoff_supply_bound(100.0, parts=[(50.0, 80.0, 20.0), (40.0, 35.0, 40.0)])


def test_the_guidelines_limits() -> None:
    assert "seldom govern" in alberta.runoff_supply_bound(500.0, 40.0).notes[0]
    with pytest.raises(OutOfRangeError, match="3000 km2"):
        alberta.runoff_supply_bound(5000.0, 40.0)
    bound = alberta.runoff_supply_bound(5000.0, 40.0, allow_extrapolation=True)
    assert "not applicable" in bound.notes[0]


def test_area_adjusted_depth() -> None:
    assert alberta.area_adjusted_depth(80.0, 25.0) == 80.0
    assert alberta.area_adjusted_depth(80.0, 10.0) == 80.0
    # d25 * (1 - 0.0033 * (A - 25) ** 0.517) at 10,025 km2: 10000 ** 0.517 = 116.95.
    assert alberta.area_adjusted_depth(100.0, 10025.0) == pytest.approx(61.4, abs=0.05)
    assert alberta.area_adjusted_depth(80.0, 1000.0) < 80.0


def test_bad_input() -> None:
    with pytest.raises(ValueError, match="either"):
        alberta.runoff_supply_bound(50.0)
    with pytest.raises(ValueError, match="either"):
        alberta.runoff_supply_bound(50.0, 40.0, parts=[(50.0, 40.0, 20.0)])
    with pytest.raises(ValueError, match="runoff depth"):
        alberta.unit_discharge(0.0)
    with pytest.raises(ValueError, match="drainage area"):
        alberta.runoff_supply_bound(-5.0, 40.0)
    with pytest.raises(ValueError, match="empty"):
        alberta.runoff_supply_bound(50.0, parts=[])
