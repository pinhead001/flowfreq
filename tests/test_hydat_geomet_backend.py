"""The ``hydat-geomet`` peak backend: Water Survey of Canada annual peaks from ECCC's GeoMet API.

Design: ``docs/superpowers/specs/2026-12-28-hydat-geomet-backend-design.md``.

The fixtures are the service's own answers for St. Mary River at International Boundary,
fetched 2026-12-28. It is one gage with two publishers, WSC 05AE027 and USGS 05020500, so the
USGS record is the acceptance for the Canadian one. Live check::

    PYTHONSAFEPATH=1 pytest tests/test_hydat_geomet_backend.py -m requires_network -v
"""

from __future__ import annotations

import copy
import json
import logging
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest
import requests

from flowfreq import waterdata
from flowfreq.peak_sources import (
    CFS_PER_CMS,
    GEOMET_ANNUAL_PEAKS_URL,
    GEOMET_ANNUAL_STATISTICS_URL,
    PEAK_COLUMNS,
    PEAK_OPTIONAL_COLUMNS,
    HydatGeometBackend,
    PeakDataBackend,
    WaterDataApiBackend,
    get_backend,
    validate_peak_frame,
)

FIXTURES = Path(__file__).parent / "fixtures" / "hydat_geomet"
STATION = "05AE027"

#: Years the daily maximum fills at 05AE027: a daily maximum is published, no instantaneous peak.
FILLED_YEARS = [1903, 1904, 1905, 1906, 1907, 1909, 1910, 1911, 1912, 1913, 1914]
FILLED_YEARS += [1917, 1926, 1932, 2014, 2019, 2020, 2023, 2024]


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def peaks_page() -> dict:
    return _load("05AE027_annual_peaks.json")


@pytest.fixture
def statistics_page() -> dict:
    return _load("05AE027_annual_statistics.json")


class _FakeGet:
    """Stand-in for ``requests.get`` that answers by collection and records every call."""

    def __init__(self, by_url: dict):
        self.by_url = by_url
        self.calls: list[tuple[str, dict | None, dict]] = []

    def __call__(self, url, params=None, timeout=None, **kwargs):
        assert timeout is not None, "requests must carry a timeout"
        self.calls.append((url, params, kwargs))
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = self.by_url[url]
        return resp


def _fetch(monkeypatch, peaks, statistics=None, station=STATION, **options):
    fake = _FakeGet({GEOMET_ANNUAL_PEAKS_URL: peaks, GEOMET_ANNUAL_STATISTICS_URL: statistics})
    monkeypatch.setattr("flowfreq.waterdata.requests.get", fake)
    return HydatGeometBackend(**options).fetch_peaks(station), fake


def _one_feature(page: dict, **properties) -> dict:
    """``page`` cut to its first feature, with ``properties`` changed."""
    out = copy.deepcopy(page)
    out["features"] = out["features"][:1]
    out["features"][0]["properties"].update(properties)
    out["numberMatched"] = out["numberReturned"] = 1
    return out


# --- registration ------------------------------------------------------------


def test_registered_by_name_and_not_the_default():
    backend = get_backend("hydat-geomet")
    assert isinstance(backend, HydatGeometBackend)
    assert isinstance(backend, PeakDataBackend)
    assert not isinstance(get_backend(), HydatGeometBackend)


def test_conversion_constant_is_the_cubic_foot():
    assert CFS_PER_CMS == pytest.approx(1 / 0.3048**3, rel=1e-12)


# --- St. Mary River at International Boundary -------------------------------


def test_st_mary_record(monkeypatch, peaks_page):
    df, _ = _fetch(monkeypatch, peaks_page)
    assert list(df.columns) == [*PEAK_COLUMNS, *PEAK_OPTIONAL_COLUMNS]
    assert PEAK_OPTIONAL_COLUMNS == ("year_basis", "source_symbol")
    assert len(df) == 101
    assert df["water_year"].is_monotonic_increasing
    assert (df["water_year"].iloc[0], df["water_year"].iloc[-1]) == (1908, 2018)

    first = df.iloc[0]
    assert first["peak_flow_cfs"] == pytest.approx(1130.0 * CFS_PER_CMS)
    assert first["peak_flow_cfs"] == pytest.approx(39905.6, abs=0.1)
    assert first["peak_date"] == pd.Timestamp("1908-06-05")
    assert first["qualification_code"] == "2"  # HYDAT: Estimated
    assert first["source_symbol"] == "Estimated"
    assert (df["qualification_code"].iloc[1:] == "").all()
    assert (df["source_symbol"].iloc[1:] == "").all()


def test_single_precision_tail_is_removed(monkeypatch, peaks_page):
    # The service sends 76.19999694824219 for HYDAT's 76.2.
    df, _ = _fetch(monkeypatch, peaks_page)
    flow = df.loc[df["water_year"] == 2016, "peak_flow_cfs"].item()
    assert flow == pytest.approx(76.2 * CFS_PER_CMS, rel=1e-12)


def test_time_of_day_is_dropped_and_the_local_date_kept(monkeypatch, peaks_page):
    df, _ = _fetch(monkeypatch, peaks_page)
    assert df.loc[df["water_year"] == 2018, "peak_date"].item() == pd.Timestamp("2018-05-18")


def test_year_is_hydats_calendar_year_not_a_water_year(monkeypatch, peaks_page):
    df, _ = _fetch(monkeypatch, peaks_page)
    by_year = df.set_index("water_year")
    # USGS files the November 1999 flood under water year 2000; HYDAT under 1999.
    assert by_year.loc[1999, "peak_date"] == pd.Timestamp("1999-11-16")
    assert by_year.loc[1999, "peak_flow_cfs"] == pytest.approx(89.5 * CFS_PER_CMS)
    assert by_year.loc[2000, "peak_date"] == pd.Timestamp("2000-06-17")
    assert by_year.loc[2000, "peak_flow_cfs"] == pytest.approx(62.3 * CFS_PER_CMS)
    assert df.attrs["year_basis"] == "calendar"
    assert (df["year_basis"] == "calendar").all()


def test_year_basis_and_symbol_survive_a_csv_round_trip(monkeypatch, peaks_page, tmp_path):
    # statewide caches peaks as CSV, which drops frame.attrs: the columns are what lasts.
    df, _ = _fetch(monkeypatch, peaks_page)
    path = tmp_path / "peaks.csv"
    df.to_csv(path, index=False)
    back = validate_peak_frame(pd.read_csv(path, dtype={"qualification_code": str}))
    assert list(back.columns) == [*PEAK_COLUMNS, *PEAK_OPTIONAL_COLUMNS]
    assert (back["year_basis"] == "calendar").all()
    assert back.loc[back["water_year"] == 1908, "source_symbol"].item() == "Estimated"


def test_validate_keeps_only_the_optional_columns_it_knows(monkeypatch, peaks_page):
    df, _ = _fetch(monkeypatch, peaks_page)
    df["stray"] = 1
    kept = validate_peak_frame(df[["stray", "source_symbol", *PEAK_COLUMNS]])
    assert list(kept.columns) == [*PEAK_COLUMNS, "source_symbol"]


def test_agrees_with_the_usgs_record_of_the_same_gage(monkeypatch, peaks_page):
    df, _ = _fetch(monkeypatch, peaks_page)
    usgs = {row["time"][:10]: row["value"] for row in _load("usgs_05020500_peaks.json")["rows"]}
    same_date = df[df["peak_date"].dt.strftime("%Y-%m-%d").isin(usgs)]
    assert len(same_date) == 93
    off = [
        int(row.water_year)
        for row in same_date.itertuples()
        if abs(row.peak_flow_cfs / usgs[row.peak_date.strftime("%Y-%m-%d")] - 1) > 0.005
    ]
    # The two publishers print different numbers for these two: 1918 is 147 m3/s (5191 cfs)
    # against 4970 cfs, and 1988 is 51.0 m3/s (1801 cfs) against 1850 cfs.
    assert off == [1918, 1988]


# --- the request -------------------------------------------------------------


def test_request_filters_to_maximum_discharge(monkeypatch, peaks_page):
    _, fake = _fetch(monkeypatch, peaks_page, station="05ae027")
    assert len(fake.calls) == 1
    url, params, _ = fake.calls[0]
    assert url == GEOMET_ANNUAL_PEAKS_URL
    assert params["STATION_NUMBER"] == "05AE027"
    assert params["DATA_TYPE_EN"] == "Discharge"
    assert params["PEAK_CODE_EN"] == "Maximum"


def test_the_usgs_api_key_is_never_sent_to_canada(monkeypatch, peaks_page):
    monkeypatch.setenv(waterdata.API_KEY_ENV, "not-for-canada")
    _, fake = _fetch(monkeypatch, peaks_page, _load("05AE027_annual_statistics.json"),
                     daily_max_fill=True)  # fmt: skip
    assert len(fake.calls) == 2
    assert all("headers" not in kwargs for _, _, kwargs in fake.calls)


def test_a_page_shorter_than_it_says_is_refused(monkeypatch, peaks_page):
    peaks_page["features"] = peaks_page["features"][:50]
    with pytest.raises(requests.RequestException):
        _fetch(monkeypatch, peaks_page)


# --- symbols -----------------------------------------------------------------


@pytest.mark.parametrize("symbol", ["Ice Conditions", "Partial Day"])
def test_symbol_with_no_nwis_code_keeps_the_peak_and_warns(monkeypatch, peaks_page, caplog, symbol):
    page = _one_feature(peaks_page, SYMBOL_EN=symbol)
    with caplog.at_level(logging.WARNING, logger="flowfreq.peak_sources"):
        df, _ = _fetch(monkeypatch, page)
    assert len(df) == 1
    assert df["qualification_code"].item() == ""
    assert df["source_symbol"].item() == symbol
    year = str(df["water_year"].item())
    assert any(symbol in rec.getMessage() and year in rec.getMessage() for rec in caplog.records)


def test_unknown_symbol_is_logged_and_left_out(monkeypatch, peaks_page, caplog):
    page = _one_feature(peaks_page, SYMBOL_EN="Something New")
    with caplog.at_level(logging.WARNING, logger="flowfreq.peak_sources"):
        df, _ = _fetch(monkeypatch, page)
    assert df["qualification_code"].item() == ""
    assert df["source_symbol"].item() == "Something New"
    assert any("Something New" in rec.getMessage() for rec in caplog.records)


# --- daily maxima where the instantaneous peak is missing --------------------


def test_daily_maxima_are_not_used_unless_asked(monkeypatch, peaks_page, statistics_page):
    df, fake = _fetch(monkeypatch, peaks_page, statistics_page)
    assert 1903 not in set(df["water_year"])
    assert [url for url, _, _ in fake.calls] == [GEOMET_ANNUAL_PEAKS_URL]


def test_daily_max_fill_adds_the_missing_years_as_code_1(monkeypatch, peaks_page, statistics_page):
    plain, _ = _fetch(monkeypatch, peaks_page)
    df, fake = _fetch(monkeypatch, peaks_page, statistics_page, daily_max_fill=True)
    assert fake.calls[1][0] == GEOMET_ANNUAL_STATISTICS_URL
    assert fake.calls[1][1]["DATA_TYPE_EN"] == "Discharge"

    added = df[~df["water_year"].isin(plain["water_year"])]
    assert list(added["water_year"]) == FILLED_YEARS
    assert len(df) == 120
    assert all(code.split(",")[0] == "1" for code in added["qualification_code"])
    # 2021 and 2022 have a statistics row whose maximum is null: nothing to add.
    assert not {2021, 2022} & set(df["water_year"])

    by_year = df.set_index("water_year")
    assert by_year.loc[1903, "peak_flow_cfs"] == pytest.approx(175.0 * CFS_PER_CMS)
    assert by_year.loc[1903, "peak_date"] == pd.Timestamp("1903-06-08")
    # A year that has an instantaneous peak keeps it: 1908's daily maximum is 793 m3/s.
    assert by_year.loc[1908, "peak_flow_cfs"] == pytest.approx(1130.0 * CFS_PER_CMS)
    assert by_year.loc[1908, "qualification_code"] == "2"
    # 1932's daily maximum is a partial day: coded 1, and HYDAT's symbol goes with it.
    assert by_year.loc[1932, "qualification_code"] == "1"
    assert by_year.loc[1932, "source_symbol"] == "Partial Day"
    assert (df["year_basis"] == "calendar").all()
    assert df["water_year"].is_monotonic_increasing


# --- refusals ----------------------------------------------------------------


@pytest.mark.parametrize("station", ["05020500", "USGS-05020500", "5AE027", "05AE0277", ""])
def test_not_a_wsc_station_number_raises_before_any_request(monkeypatch, peaks_page, station):
    fake = _FakeGet({GEOMET_ANNUAL_PEAKS_URL: peaks_page})
    monkeypatch.setattr("flowfreq.waterdata.requests.get", fake)
    with pytest.raises(ValueError, match="Water Survey of Canada"):
        HydatGeometBackend().fetch_peaks(station)
    assert fake.calls == []


def test_station_with_no_discharge_peaks_raises_naming_it(monkeypatch, peaks_page):
    peaks_page["features"] = []
    peaks_page["numberMatched"] = peaks_page["numberReturned"] = 0
    with pytest.raises(ValueError, match=r"05AE027.*hydrometric-annual-peaks"):
        _fetch(monkeypatch, peaks_page)


def test_year_that_disagrees_with_its_date_raises(monkeypatch, peaks_page):
    page = _one_feature(peaks_page, DATE="1950-06-05")
    with pytest.raises(ValueError, match="1908.*1950|1950.*1908"):
        _fetch(monkeypatch, page)


def test_a_stated_unit_is_not_converted_blind(monkeypatch, peaks_page):
    page = _one_feature(peaks_page, UNITS_EN="in metres (to millimetres)")
    with pytest.raises(ValueError, match="unit"):
        _fetch(monkeypatch, page)


# --- the station record ------------------------------------------------------


def test_fetch_station(monkeypatch):
    fake = MagicMock()
    fake.return_value.status_code = 200
    fake.return_value.json.return_value = _load("05AE027_station.json")
    monkeypatch.setattr("flowfreq.waterdata.requests.get", fake)
    info = HydatGeometBackend().fetch_station(STATION)
    assert info["station_number"] == "05AE027"
    assert info["station_name"] == "ST. MARY RIVER AT INTERNATIONAL BOUNDARY"
    assert info["province"] == "AB"
    assert info["drainage_area_gross_km2"] == 1209.0
    assert info["drainage_area_effective_km2"] == 1160.0
    assert info["drainage_area_gross_mi2"] == pytest.approx(466.8, abs=0.05)
    assert info["latitude"] == pytest.approx(49.012, abs=1e-3)
    assert info["longitude"] == pytest.approx(-113.300, abs=1e-3)
    assert "Open Government Licence" in info["attribution"]


def test_usgs_backend_frames_say_water_year(monkeypatch):
    pages = json.loads(
        (FIXTURES.parent / "waterdata_peaks_03606500.json").read_text(encoding="utf-8")
    )
    payloads = [pages["page1"], pages["page2"]]
    fake = MagicMock()
    fake.return_value.status_code = 200
    fake.return_value.json.side_effect = payloads
    monkeypatch.setattr("flowfreq.waterdata.requests.get", fake)
    frame = WaterDataApiBackend().fetch_peaks("03606500")
    assert frame.attrs["year_basis"] == "water"
    # A USGS frame is unchanged: no optional column means a water year and NWIS's own codes.
    assert list(frame.columns) == list(PEAK_COLUMNS)


# --- live --------------------------------------------------------------------


@pytest.mark.requires_network
def test_live_st_mary_still_matches_the_fixture():
    live = HydatGeometBackend().fetch_peaks(STATION)
    by_year = live.set_index("water_year")
    assert live.attrs["year_basis"] == "calendar"
    assert len(live) >= 101
    assert by_year.loc[1964, "peak_flow_cfs"] == pytest.approx(595.0 * CFS_PER_CMS)
    assert by_year.loc[1999, "peak_date"] == pd.Timestamp("1999-11-16")
    filled = HydatGeometBackend(daily_max_fill=True).fetch_peaks(STATION)
    assert set(FILLED_YEARS) - set(live["water_year"]) <= set(filled["water_year"])
