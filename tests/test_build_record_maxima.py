"""tools/build_record_maxima.py: which peak is a gage's record."""

from __future__ import annotations

import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "tools" / "build_record_maxima.py"
spec = importlib.util.spec_from_file_location("brm", PATH)
brm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brm)


def _peak(year, flow, *qualifier, time=None):
    return {
        "water_year": year,
        "value": flow,
        "qualifier": list(qualifier) or None,
        "time": time or f"{year}-05-02",
    }


def test_peaks_that_are_not_natural_floods_do_not_count():
    peaks = [
        _peak(1990, "900"),
        _peak(1991, "5000", "DAMFAILURE"),
        _peak(1992, "4000", "REGULATED", "ESTIMATED"),
        _peak(1993, "3000", "URBAN"),
        _peak(1994, "2000", "LESSTHAN"),
        _peak(1995, "1000", "ESTIMATED", "UNKNOWNREGULATION"),
        _peak(1996, "0"),
        _peak(1997, None),
    ]
    row = brm.site_maximum(peaks)
    assert (row["peak_cfs"], row["date"], row["codes"]) == (1000, "1995-05-02", "2,5")
    assert (row["years"], row["first_water_year"], row["last_water_year"]) == (2, 1990, 1995)
    assert brm.site_maximum(peaks[1:5]) is None


def test_a_date_is_no_more_precise_than_it_is_known():
    assert brm.printed_date("1897-03-01", ["HISTORIC", "DAYUNKNOWN"]) == "1897-03"
    assert brm.printed_date("1815-01-01", ["MONTHUNKNOWN"]) == "1815"
    assert brm.printed_date("1996-02-08T09:30:00+00:00", None) == "1996-02-08"


def test_a_printed_flood_is_revised_only_by_the_same_flood():
    peaks = [_peak(1929, "92000", time="1929-03-15"), _peak(1961, "40000")]
    assert brm.revised(154000, "1929-03-15", peaks) == 92000
    assert brm.revised(154000, "1929-03", peaks) == 92000
    assert brm.revised(154000, "1929", peaks) is None  # any peak of that year would match
    assert brm.revised(154000, "1930-03-15", peaks) is None
    assert brm.revised(92100, "1929-03-14", peaks) is None  # the same size: only a date differs


def test_build_keeps_a_gage_whose_only_entry_is_a_revision():
    peaks = [_peak(1929, "92000", "REGULATED", time="1929-03-15")]
    row = brm.build({"02372500": peaks, "99999999": [_peak(2000, "0")]})
    assert list(row.site_no) == ["02372500"]
    assert row.peak_cfs.isna().all() and row.revised_1887_cfs.iloc[0] == 92000
