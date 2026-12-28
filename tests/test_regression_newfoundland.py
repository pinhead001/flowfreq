"""Newfoundland and Labrador's regional regression equations (2014 update).

Acceptance is the Users' Guide's own worked examples (section 4.4), in m3/s.
"""

from __future__ import annotations

import math

import pytest

from flowfreq.peak_sources import CFS_PER_CMS
from flowfreq.regression import newfoundland as nl
from flowfreq.regression.equations import OutOfRangeError


def row(table, return_period):
    return table.set_index("return_period").loc[return_period]


# --- Example 1: Southwest Brook near Lewisporte (guide pp. 21-24) -------------


def test_example_1_two_parameter_estimate() -> None:
    table = nl.estimate("NE", 49.9, laf=222, return_periods=[20])
    q20 = row(table, 20)
    assert q20["flow_cms"] == pytest.approx(23.2, abs=0.05)
    assert q20["parameters"] == "two"
    assert q20["see_log10"] == 0.126
    assert q20["aep"] == pytest.approx(0.05)
    assert q20["flow_cfs"] == pytest.approx(q20["flow_cms"] * CFS_PER_CMS)


def test_example_1_confidence_limits() -> None:
    # The guide rounds log10(Q) and the offset to three decimals first: 41.1 and 13.2.
    q20 = row(nl.estimate("NE", 49.9, laf=222, return_periods=[20]), 20)
    assert q20["upper_95_cms"] == pytest.approx(41.1, abs=0.1)
    assert q20["lower_95_cms"] == pytest.approx(13.2, abs=0.1)
    assert math.log10(q20["upper_95_cms"] / q20["flow_cms"]) == pytest.approx(1.96 * 0.126)


def test_example_1_estimate_at_the_gauge_and_the_adjustment() -> None:
    at_gauge = row(nl.estimate("NE", 59.8, laf=128, return_periods=[20]), 20)["flow_cms"]
    assert at_gauge == pytest.approx(31.6, abs=0.05)
    # Station 02YO012's own Q20 is 26.9 m3/s (guide Table 2-2).
    assert nl.adjust_station_estimate(26.9, 23.2, 31.6) == pytest.approx(19.7, abs=0.05)


# --- Example 2: Rose Blanche Brook (guide pp. 26-29) --------------------------


def test_example_2_both_equations() -> None:
    two = row(nl.estimate("SW", 83.9, lsf=1.32, return_periods=[100]), 100)
    assert two["flow_cms"] == pytest.approx(653.9, abs=0.05)
    one = row(nl.estimate("SW", 83.9, return_periods=[100]), 100)
    assert one["flow_cms"] == pytest.approx(163.5, abs=0.05)
    assert one["parameters"] == "one"


def test_example_2_limits_use_the_equations_own_see_not_the_guides_arithmetic() -> None:
    # The guide prints 288.7 and 92.6 m3/s for the one-parameter estimate. It reaches them
    # with an offset of 0.247, which is 1.96 x 0.126, Example 1's SEE. The SEE it names in
    # the same step is 0.210 (offset 0.412), and that is the two-parameter equation's; the
    # one-parameter Q100 equation's SEE is 0.382 (Table 3-8). The guide's own step 7 says to
    # use the SEE of the equation, so that is what is computed, and the printed limits are
    # not reproduced.
    one = row(nl.estimate("SW", 83.9, return_periods=[100]), 100)
    assert one["see_log10"] == 0.382
    assert one["upper_95_cms"] == pytest.approx(163.5 * 10 ** (1.96 * 0.382), rel=1e-3)
    assert 10 ** (math.log10(163.5) + 0.247) == pytest.approx(288.7, abs=0.2)
    assert one["upper_95_cms"] > 288.7


# --- the rules ----------------------------------------------------------------


def test_all_return_periods_by_default_and_flows_increase() -> None:
    table = nl.estimate("NW", 300.0, laf=100.0)
    assert list(table["return_period"]) == [2, 5, 10, 20, 50, 100, 200]
    assert table["flow_cms"].is_monotonic_increasing
    assert list(table.columns) == [
        "return_period",
        "aep",
        "flow_cms",
        "lower_95_cms",
        "upper_95_cms",
        "flow_cfs",
        "see_log10",
        "parameters",
    ]
    assert table.attrs["region"] == "NW"
    assert "Users' Guide" in table.attrs["citation"]


def test_a_zero_laf_becomes_50_with_a_note() -> None:
    zero = nl.estimate("NE", 300.0, laf=0.0)
    fifty = nl.estimate("NE", 300.0, laf=50.0)
    assert list(zero["flow_cms"]) == list(fifty["flow_cms"])
    assert any("50" in note for note in zero.attrs["notes"])


def test_labrador_uses_the_one_parameter_equation_unless_asked() -> None:
    # "For estimation of frequency flows in Labrador, it is recommended to use the equations
    # with Drainage Area as the independent physiographic parameter" (guide section 4.1).
    auto = nl.estimate("LAB", 2000.0, laf=50.0)
    assert set(auto["parameters"]) == {"one"}
    assert row(auto, 100)["flow_cms"] == pytest.approx(0.909 * 2000.0**0.840)
    asked = nl.estimate("LAB", 2000.0, laf=50.0, parameters="two")
    assert set(asked["parameters"]) == {"two"}


def test_region_names_are_forgiving() -> None:
    a = nl.estimate("ne", 300.0)
    b = nl.estimate("North-East", 300.0)
    assert list(a["flow_cms"]) == list(b["flow_cms"])
    assert nl.estimate("Labrador", 2000.0).attrs["region"] == "LAB"


def test_outside_the_calibrated_range_is_refused() -> None:
    with pytest.raises(OutOfRangeError, match="DA.*4447"):
        nl.estimate("NE", 5000.0)
    with pytest.raises(OutOfRangeError, match="LSF"):
        nl.estimate("SW", 83.9, lsf=1.0)
    table = nl.estimate("NE", 5000.0, allow_extrapolation=True)
    assert any("outside" in note for note in table.attrs["notes"])


def test_between_the_extreme_and_the_second_extreme_is_a_note() -> None:
    # Example 1: DA 49.9 km2 is between NE's minimum (39) and second lowest (62).
    table = nl.estimate("NE", 49.9, laf=222)
    assert any("DA" in note and "second lowest" in note for note in table.attrs["notes"])
    assert not any("LAF" in note for note in table.attrs["notes"])


def test_the_wrong_second_variable_is_an_error() -> None:
    with pytest.raises(ValueError, match="LSF"):
        nl.estimate("SW", 100.0, laf=100.0)
    with pytest.raises(ValueError, match="LAF"):
        nl.estimate("NE", 100.0, lsf=1.5)
    with pytest.raises(ValueError, match="two-parameter.*needs"):
        nl.estimate("NE", 100.0, parameters="two")


def test_bad_input() -> None:
    with pytest.raises(ValueError, match="region"):
        nl.estimate("XX", 100.0)
    with pytest.raises(ValueError, match="return period"):
        nl.estimate("NE", 100.0, return_periods=[25])
    with pytest.raises(ValueError, match="drainage area"):
        nl.estimate("NE", -1.0)
    with pytest.raises(ValueError, match="parameters"):
        nl.estimate("NE", 100.0, parameters="three")
    with pytest.raises(ValueError, match="positive"):
        nl.adjust_station_estimate(10.0, 5.0, 0.0)


def test_the_library_is_complete() -> None:
    library = nl.load_library()
    assert set(library["regions"]) == {"NW", "NE", "SW", "SE", "LAB"}
    for code, region in library["regions"].items():
        assert len(region["equations"]) == 14
        second = {e["second_variable"] for e in region["equations"] if e["parameters"] == "two"}
        assert second == ({"LSF"} if code == "SW" else {"LAF"})
