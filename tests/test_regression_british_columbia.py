"""British Columbia's 2020 regional equations against the bulletin's own worked example.

Bulletin 2020-1-RFFA, section 3: WSC Kitimat (Ecoprovince 13.2; 1,990 km2, 2,360 mm, 840 m)
gives 1-day peak flows of 1,200, 1,840 and 2,050 m3/s for 10, 100 and 200 years.
"""

from __future__ import annotations

import pytest

from flowfreq.peak_sources import CFS_PER_CMS
from flowfreq.regression import british_columbia as bc


def test_worked_example_kitimat() -> None:
    table = bc.estimate("13.2", 1990, 2360, 840)
    assert list(table["return_period"]) == [10, 100, 200]
    # Printed to three significant figures.
    assert [round(q, -1) for q in table["flow_cms"]] == [1200, 1840, 2050]
    assert table["flow_cfs"].iloc[0] == pytest.approx(table["flow_cms"].iloc[0] * CFS_PER_CMS)
    assert list(table.columns) == [
        "return_period",
        "aep",
        "duration_days",
        "flow_cms",
        "flow_cfs",
        "mae_log10",
        "n_stations",
    ]


def test_printed_coefficients_of_the_example() -> None:
    rows = {
        e["return_period"]: e
        for e in bc.load_library()["equations"]
        if e["region"] == "13.2" and e["duration_days"] == 1
    }
    assert [rows[t]["A"] for t in (10, 100, 200)] == [-3.6811, -3.1744, -3.0250]
    assert [rows[t]["D"] for t in (10, 100, 200)] == [-0.0854, -0.0126, 0.0108]


def test_it_says_the_flow_is_not_instantaneous_and_gives_no_limits() -> None:
    table = bc.estimate("13.2", 1990, 2360, 840)
    assert table.attrs["flow_kind"] == "1-day mean peak flow, not an instantaneous peak"
    assert not [c for c in table.columns if "lower" in c or "upper" in c]
    assert "no confidence limits" in table.attrs["notes"][0]
    # The bulletin's reading of MAE: 0.106 in region 13.1 is about 28 percent.
    row = bc.estimate("13.1", 500, 2000, 800, return_periods=[10]).iloc[0]
    assert row["mae_log10"] == 0.106
    assert 10 ** row["mae_log10"] - 1 == pytest.approx(0.28, abs=0.005)


def test_longer_durations_give_lower_mean_flows() -> None:
    flows = [
        bc.estimate("13.2", 1990, 2360, 840, duration_days=d)["flow_cms"].iloc[1]
        for d in bc.DURATIONS
    ]
    assert flows == sorted(flows, reverse=True)
    assert (
        bc.estimate("14.4", 800, 900, 1500, duration_days=10)
        .attrs["flow_kind"]
        .startswith("10-day")
    )


def test_the_library_is_complete() -> None:
    library = bc.load_library()
    keys = {(e["region"], e["duration_days"], e["return_period"]) for e in library["equations"]}
    assert len(library["equations"]) == len(keys) == 96
    assert {k[0] for k in keys} == set(bc.REGIONS) == set(library["regions"])


def test_scaling_exponent() -> None:
    assert bc.scaling_exponent("13.2") == 0.85  # used in the Kitimat example
    assert bc.scaling_exponent("4") == 0.80
    with pytest.raises(ValueError, match="region"):
        bc.scaling_exponent("15")


def test_bad_input() -> None:
    with pytest.raises(ValueError, match="no regression equations for Ecozone 9"):
        bc.estimate("9", 500, 500, 700)
    with pytest.raises(ValueError, match="region must be"):
        bc.estimate("13", 500, 2000, 700)
    with pytest.raises(ValueError, match="duration"):
        bc.estimate("13.2", 500, 2000, 700, duration_days=2)
    with pytest.raises(ValueError, match="return period"):
        bc.estimate("13.2", 500, 2000, 700, return_periods=[2])
    with pytest.raises(ValueError, match="basin area"):
        bc.estimate("13.2", 0, 2000, 700)
    assert bc.estimate("12.3", 500, 600, 1200).attrs["region"] == "12"
