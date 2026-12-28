"""USGS-WSC boundary pairs: every listed count is recomputed from the committed peaks.

``tests/fixtures/crosswalk/candidate_peaks.csv.gz`` holds both agencies' annual peaks for every
candidate ``tools/build_crosswalk.py`` checked on 2026-12-28, listed or not.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from flowfreq import crosswalk
from flowfreq.wsc import station_info

FIXTURES = Path(__file__).parent / "fixtures" / "crosswalk"
_PEAKS = pd.read_csv(
    FIXTURES / "candidate_peaks.csv.gz", dtype={"site": str, "code": str}, keep_default_na=False
)
REJECTED = pd.read_csv(
    FIXTURES / "rejected_candidates.csv", dtype={"usgs_site": str}, keep_default_na=False
)
_DAILY = pd.read_csv(
    FIXTURES / "candidate_daily.csv.gz", dtype={"usgs_site": str}, parse_dates=["date"]
)
LISTED = crosswalk.load_crosswalk()


def peaks(agency: str, site: str) -> pd.DataFrame:
    rows = _PEAKS[(_PEAKS["agency"] == agency) & (_PEAKS["site"] == site)]
    column = "qualification_code" if agency == "usgs" else "source_symbol"
    return pd.DataFrame(
        {
            "peak_date": pd.to_datetime(rows["peak_date"]).to_numpy(),
            "peak_flow_cfs": rows["peak_flow_cfs"].astype(float).to_numpy(),
            column: rows["code"].to_numpy(),
        }
    )


def pairs(table: pd.DataFrame) -> list:
    return list(zip(table["usgs_site"], table["wsc_station"]))


# --- the list -----------------------------------------------------------------


def test_eleven_pairs_are_listed() -> None:
    assert len(LISTED) == 11
    assert LISTED["usgs_site"].is_unique and LISTED["wsc_station"].is_unique
    assert ("05020500", "05AE027") in pairs(LISTED)
    assert LISTED["basis"].value_counts().to_dict() == {"peaks": 10, "daily": 1}


@pytest.mark.parametrize("usgs_site, wsc_station", pairs(LISTED))
def test_listed_counts_are_recomputed_and_meet_a_rule(usgs_site: str, wsc_station: str) -> None:
    row = LISTED.set_index("usgs_site").loc[usgs_site]
    counts = crosswalk.compare_peaks(peaks("usgs", usgs_site), peaks("wsc", wsc_station))
    assert counts == {k: int(row[k]) for k in ("n_usgs", "n_wsc", "n_same_date", "n_agree")}
    on_peaks = crosswalk.passes_listing_rule(counts["n_same_date"], counts["n_agree"])
    assert on_peaks == (row["basis"] == "peaks")
    if row["basis"] == "daily":
        days = _DAILY[_DAILY["usgs_site"] == usgs_site].set_index("date")
        recount = crosswalk.compare_daily(
            days[["usgs_cfs"]].rename(columns={"usgs_cfs": "flow_cfs"}),
            days[["wsc_cfs"]].rename(columns={"wsc_cfs": "flow_cfs"}),
        )
        assert recount == {
            "n_daily_shared": int(row["n_daily_shared"]),
            "n_daily_agree": int(row["n_daily_agree"]),
        }
        assert crosswalk.passes_daily_rule(**recount)


@pytest.mark.parametrize("usgs_site, wsc_station", pairs(LISTED))
def test_listed_names_are_the_agencies_own(usgs_site: str, wsc_station: str) -> None:
    row = LISTED.set_index("usgs_site").loc[usgs_site]
    assert row["wsc_name"] == station_info(wsc_station).name
    # The river is the first word of both names ("St." of St. Mary included).
    assert row["usgs_name"].split()[0].upper() == row["wsc_name"].split()[0]


def test_kootenai_is_listed_on_its_daily_flows() -> None:
    # One gage by both agencies' names, but WSC holds only 11 instantaneous peaks: 10 share
    # a date and 8 agree, short of the peak rule. 3,010 of 3,014 shared days agree.
    row = LISTED.set_index("usgs_site").loc["12322000"]
    assert (row["n_same_date"], row["n_agree"]) == (10, 8)
    assert not crosswalk.passes_listing_rule(10, 8)
    assert row["basis"] == "daily"
    assert (int(row["n_daily_shared"]), int(row["n_daily_agree"])) == (3014, 3010)
    assert crosswalk.wsc_for("12322000") == "08NH021"


def test_rejected_candidates_are_not_listed_and_say_why() -> None:
    assert not set(pairs(REJECTED)) & set(pairs(LISTED))
    by_site = REJECTED.set_index("usgs_site")
    # 06133500 is the North Fork Milk River, a different gage: no shared peak agrees.
    wrong = crosswalk.compare_peaks(peaks("usgs", "06133500"), peaks("wsc", "11AA025"))
    assert wrong["n_agree"] == 0
    assert by_site.loc["06133500", "note"] == "not the same site"


def test_the_daily_rule() -> None:
    assert crosswalk.passes_daily_rule(365, 329)
    assert not crosswalk.passes_daily_rule(364, 364)
    assert not crosswalk.passes_daily_rule(1000, 899)
    with pytest.raises(KeyError, match="flow_cfs"):
        crosswalk.compare_daily(pd.DataFrame({"q": [1.0]}), pd.DataFrame({"flow_cfs": [1.0]}))


def test_the_listing_rule() -> None:
    assert crosswalk.passes_listing_rule(10, 9)
    assert not crosswalk.passes_listing_rule(9, 9)
    assert not crosswalk.passes_listing_rule(20, 17)


# --- lookups ------------------------------------------------------------------


def test_partner_lookups() -> None:
    assert crosswalk.wsc_for("05020500") == "05AE027"
    assert crosswalk.wsc_for(5020500) == "05AE027"
    assert crosswalk.usgs_for(" 05ae027 ") == "05020500"
    assert crosswalk.wsc_for("06133500") is None
    assert crosswalk.usgs_for("08NB019") is None


# --- paired peaks -------------------------------------------------------------


@pytest.fixture(scope="module")
def st_mary() -> pd.DataFrame:
    return crosswalk.paired_peaks(
        "05AE027", usgs_peaks=peaks("usgs", "05020500"), wsc_peaks=peaks("wsc", "05AE027")
    )


def test_st_mary_side_by_side(st_mary: pd.DataFrame) -> None:
    assert list(st_mary.columns) == list(crosswalk.PAIRED_COLUMNS)
    assert st_mary.attrs["usgs_site"] == "05020500"
    assert st_mary.attrs["counts"]["n_same_date"] == 93
    tally = st_mary["agreement"].value_counts().to_dict()
    assert tally["same"] == 91
    # Every peak of both records is in exactly one row.
    assert st_mary["usgs_cfs"].notna().sum() == 121
    assert st_mary["wsc_cfs"].notna().sum() == 101
    assert set(tally) <= {"same", "differ", "different_event", "usgs_only", "wsc_only"}
    assert sum(tally.values()) == len(st_mary)


def test_the_two_named_disagreements(st_mary: pd.DataFrame) -> None:
    # 1918 and 1988: the same day, flows more than 0.5 percent apart.
    same_day = st_mary[
        (st_mary["agreement"] == "differ") & (st_mary["usgs_date"] == st_mary["wsc_date"])
    ]
    assert sorted(same_day["calendar_year"]) == [1918, 1988]


def test_either_number_gives_the_same_table(st_mary: pd.DataFrame) -> None:
    other = crosswalk.paired_peaks(
        "05020500", usgs_peaks=peaks("usgs", "05020500"), wsc_peaks=peaks("wsc", "05AE027")
    )
    pd.testing.assert_frame_equal(other, st_mary)


def test_years_are_not_relabelled() -> None:
    usgs = pd.DataFrame(
        {"peak_date": pd.to_datetime(["2001-06-10", "2002-06-01"]), "peak_flow_cfs": [900.0, 500.0]}
    )
    wsc_frame = pd.DataFrame(
        {
            "peak_date": pd.to_datetime(["2001-06-10", "2002-11-20"]),
            "peak_flow_cfs": [900.0, 700.0],
        }
    )
    table = crosswalk.paired_peaks("05AE027", usgs_peaks=usgs, wsc_peaks=wsc_frame)
    assert list(table["agreement"]) == ["same", "different_event"]
    second = table.iloc[1]
    # The USGS peak is water year 2002; the WSC peak of calendar 2002 fell in water year 2003.
    assert (second["water_year"], second["calendar_year"]) == (2002, 2002)
    assert second["wsc_date"] == pd.Timestamp("2002-11-20")
    assert second["usgs_date"] == pd.Timestamp("2002-06-01")


def test_near_dates_are_one_event_that_differs() -> None:
    usgs = pd.DataFrame({"peak_date": pd.to_datetime(["2001-06-10"]), "peak_flow_cfs": [900.0]})
    wsc_frame = pd.DataFrame(
        {"peak_date": pd.to_datetime(["2001-06-12"]), "peak_flow_cfs": [900.0]}
    )
    table = crosswalk.paired_peaks("05AE027", usgs_peaks=usgs, wsc_peaks=wsc_frame)
    assert list(table["agreement"]) == ["differ"]
    assert table["ratio"].iloc[0] == pytest.approx(1.0)


def test_unlisted_and_malformed() -> None:
    with pytest.raises(ValueError, match="not in the USGS-WSC crosswalk"):
        crosswalk.paired_peaks("06133500")
    with pytest.raises(KeyError, match="peak_date"):
        crosswalk.compare_peaks(pd.DataFrame({"peak_flow_cfs": [1.0]}), peaks("wsc", "05AE027"))
