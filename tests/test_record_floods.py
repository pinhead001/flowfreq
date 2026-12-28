"""The recorded-floods check, and the two tables behind it."""

from __future__ import annotations

import re

import pandas as pd
import pytest

from flowfreq import record_floods as rf
from flowfreq.catalog import load_catalog
from flowfreq.peak_codes import parse_codes

TABLE = rf.load_record_floods()


def test_every_printed_flood_is_there():
    """The report says 883 sites; each state's list is numbered without gaps."""
    assert len(TABLE) == 883
    assert TABLE.id.is_unique
    for state, group in TABLE.groupby("state"):
        numbers = [int(i.split()[1]) for i in group.id]
        assert numbers == list(range(1, len(numbers) + 1)), state
    assert TABLE.state.nunique() == 48
    assert set(TABLE.region) == set(range(1, 18))


def test_peak_over_area_is_the_printed_unit_discharge():
    """The table's own check on every row. One row is misprinted, and says so."""
    unit = TABLE.peak_cfs / TABLE.drainage_area_sqmi
    # Printed to a whole number, or three figures above 1,000. Small areas are rounded too.
    room = 0.55 + 5 * (unit >= 1000) + 0.006 * unit * (TABLE.drainage_area_sqmi < 10)
    off = TABLE[(unit - TABLE.unit_cfs_sqmi).abs() > room]
    assert list(off.id) == ["VT 8"]
    assert "misprint" in off.note.iloc[0]


def test_dates_are_real_and_within_the_study():
    for text in TABLE.date:
        assert re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", text), text
        pd.Timestamp(text)
        assert "1796" <= text <= "1974-10", text


def test_values_read_from_the_page_images():
    rows = TABLE.set_index("id")
    assert rows.loc["TN 16", ["site_no", "peak_cfs", "date"]].tolist() == [
        "03606500",
        25000,
        "1897-03",
    ]
    assert rows.loc["CO 8", ["drainage_area_sqmi", "peak_cfs"]].tolist() == [1314, 466000]
    # Printed "7-1885": a month and a year, not the 18th of July 1885.
    assert rows.loc[["CO 3", "WV 12"], "date"].tolist() == ["1885-07", "1878-09"]
    # A footnote mark sits against the number: 2,820 with note 3, not 32,820.
    assert rows.loc["ND 12", ["drainage_area_sqmi", "footnote"]].tolist() == [2820, "3"]
    assert rows.loc["WY 16", "peak_cfs"] == 14000


def test_locations_are_the_catalogs():
    catalog = load_catalog().set_index("site_no")
    known = TABLE[TABLE.site_no.isin(catalog.index) & TABLE.latitude.notna()]
    assert len(known) > 650
    there = catalog.loc[known.site_no]
    assert (known.latitude.to_numpy() - there.latitude.to_numpy()).max() < 1e-4
    assert TABLE[TABLE.site_no == ""].latitude.isna().all()


def _table(**changes):
    rows = pd.DataFrame(
        {
            "id": ["A 1", "A 2", "A 3", "A 4"],
            "state": "A",
            "site_no": ["1", "2", "3", "4"],
            "site_name": ["ONE", "TWO", "THREE", "FAR"],
            "drainage_area_sqmi": [100.0, 200.0, 50.0, 100.0],
            "date": "1950",
            "peak_cfs": [10000.0, 30000.0, 5000.0, 900000.0],
            "latitude": [40.0, 40.5, 41.0, 48.0],
            "longitude": -100.0,
        }
    )
    return rows.assign(**changes)


def test_the_largest_peak_per_square_mile_is_scaled_to_the_site():
    result = rf.check({0.01: 14000, 0.002: 16000, 0.1: 99999}, 40.0, -100.0, 100, table=_table())
    assert result.compared
    assert result.record_flow_cfs == pytest.approx(15000)  # 30000 / 200 * 100
    assert result.largest == "A 2"
    assert result.ratios == {0.01: pytest.approx(14 / 15), 0.002: pytest.approx(16 / 15)}
    assert list(result.sites.id) == ["A 1", "A 2", "A 3"]  # nearest first, the far one left out
    assert len(result.cautions) == 1
    assert "0.2 percent" in result.cautions[0] and "TWO (1950)" in result.cautions[0]


def test_a_flood_listed_twice_counts_once():
    twice = _table(site_no=["1", "1", "3", "4"])
    assert not rf.check({0.01: 1}, 40.0, -100.0, 100, table=twice).compared


def test_too_few_sites_is_not_a_pass():
    result = rf.check({0.01: 1e9}, 40.0, -100.0, 5000, table=_table())
    assert not result.compared
    assert result.ratios == {} and result.record_flow_cfs is None
    assert "not compared" in result.cautions[0]
    assert len(rf.check({0.01: 1}, 40, -100, 100, min_sites=4, table=_table()).ratios) == 0


def test_a_place_with_no_gages_is_not_compared():
    assert not rf.check({0.01: 1000}, 30.0, -50.0, 100).compared


def test_a_real_site():
    """Big Sandy at Bruceton: its 1897 flood, the largest in WSP 1887, was passed in 2010."""
    result = rf.check({0.01: 27000, 0.002: 1e6}, 36.0407, -88.2284, 205)
    own = result.sites[result.sites.site_no == "03606500"].iloc[0]
    assert (own.peak_cfs, own.date) == (30000, "2010-05-02")
    assert result.ratios[0.01] < 1 < result.ratios[0.002]
    assert rf.load_gage_maxima_meta()["built"] in result.cautions[0]


FLOODS = rf.load_floods()


def test_the_floods_do_not_stop_in_1974():
    assert (FLOODS.date > "1975").sum() > 5000
    assert not FLOODS[FLOODS.site_no != ""].duplicated("site_no").any()
    assert (FLOODS.peak_cfs > 0).all()


def test_the_larger_source_is_used_at_a_gage_in_both():
    rows = FLOODS.set_index("site_no")
    # Bijou Creek's 1965 flood is not in the peak file.
    bijou = rows.loc["06759000"]
    assert (bijou.peak_cfs, bijou.source) == (466000, rf.TABLE_1)
    maxima = rf.load_gage_maxima().set_index("site_no")
    catalog = load_catalog().set_index("site_no").drainage_area_sqmi
    usable = catalog.index[catalog >= rf.MIN_AREA_SQMI]
    both = rows.index.intersection(maxima.index[maxima.peak_cfs > 0]).intersection(usable)
    assert len(both) > 15000
    assert (rows.peak_cfs[both] >= maxima.peak_cfs[both]).all()


def test_a_tiny_or_mistaken_drainage_area_is_not_used():
    """Wild Rice River at Hendrum is 0.06 square miles in the USGS record, with 10,600 ft3/s."""
    assert FLOODS[FLOODS.source == rf.PEAK_FILE].drainage_area_sqmi.min() >= rf.MIN_AREA_SQMI
    assert "05064000" not in set(FLOODS.site_no)


def test_a_flood_the_peak_file_has_revised_is_at_the_revised_size():
    """Conecuh River at Andalusia, 1929-03-15: printed 154,000, now 92,000."""
    row = FLOODS[FLOODS.site_no == "02372500"].iloc[0]
    assert (row.peak_cfs, row.source) == (92000, rf.PEAK_FILE)
    assert TABLE[TABLE.site_no == "02372500"].peak_cfs.iloc[0] == 154000


def test_no_maximum_rests_on_a_peak_that_does_not_count():
    maxima = rf.load_gage_maxima()
    assert not maxima.codes.map(lambda c: bool(parse_codes(c) & rf.EXCLUDED_CODES)).any()
    known = maxima[maxima.peak_cfs.notna()]
    assert (known.years >= 1).all()
    assert (known.years <= known.last_water_year - known.first_water_year + 1).all()
    assert len(known) == rf.load_gage_maxima_meta()["gages"] > 18000


@pytest.mark.parametrize(
    "estimates, where",
    [
        ({0.01: -5}, (40, -100, 100)),
        ({1.5: 5}, (40, -100, 100)),
        ({0.01: float("nan")}, (40, -100, 100)),
        ({0.01: 5}, (95, -100, 100)),
        ({0.01: 5}, (40, 100, 0)),
        ({0.1: 5}, (40, -100, 100)),
    ],
)
def test_bad_input_is_refused(estimates, where):
    with pytest.raises(ValueError):
        rf.check(estimates, *where)
