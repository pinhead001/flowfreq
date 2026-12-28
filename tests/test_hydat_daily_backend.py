"""The ``hydat-geomet`` daily backend: Water Survey of Canada daily mean flows.

Design: ``docs/superpowers/specs/2026-12-28-hydat-daily-backend-design.md``.

The fixtures are St. Mary River at International Boundary for 1990-2020 as both of its
publishers serve it (fetched 2026-12-28): WSC 05AE027 from ECCC's GeoMet API and USGS 05020500
from the Water Data API. The USGS record is the acceptance for the Canadian one. Live check::

    PYTHONSAFEPATH=1 pytest tests/test_hydat_daily_backend.py -m requires_network -v
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest
import requests

from flowfreq import waterdata
from flowfreq.daily_sources import (
    DAILY_COLUMNS,
    GEOMET_DAILY_MEAN_URL,
    HYDAT_DAILY_SYMBOLS,
    DailyDataBackend,
    HydatGeometDailyBackend,
    get_daily_backend,
)
from flowfreq.peak_sources import CFS_PER_CMS, HYDAT_ATTRIBUTION

FIXTURES = Path(__file__).parent / "fixtures" / "hydat_geomet"
STATION = "05AE027"
NEXT = GEOMET_DAILY_MEAN_URL + "?offset=10000"

WSC = pd.read_csv(FIXTURES / "05AE027_daily_1990_2020.csv.gz", float_precision="round_trip")
USGS = pd.read_csv(
    FIXTURES / "usgs_05020500_daily_1990_2020.csv.gz", index_col="date", parse_dates=True
)


def _features(rows: pd.DataFrame) -> list[dict]:
    return [
        {
            "type": "Feature",
            "geometry": None,
            "properties": {
                "STATION_NUMBER": STATION,
                "DATE": r.DATE,
                "DISCHARGE": None if pd.isna(r.DISCHARGE) else float(r.DISCHARGE),
                "DISCHARGE_SYMBOL_EN": (
                    None if pd.isna(r.DISCHARGE_SYMBOL_EN) else r.DISCHARGE_SYMBOL_EN
                ),
            },
        }
        for r in rows.itertuples()
    ]


def _pages(rows: pd.DataFrame = WSC, size: int = 10_000) -> dict:
    """The service's answer in pages of ``size``, the first at the collection URL."""
    features = _features(rows)
    first, rest = features[:size], features[size:]
    page = {"type": "FeatureCollection", "features": first, "numberReturned": len(first)}
    page["numberMatched"] = len(features)
    page["links"] = [{"rel": "next", "href": NEXT}] if rest else []
    pages = {GEOMET_DAILY_MEAN_URL: page}
    if rest:
        pages[NEXT] = {
            "type": "FeatureCollection",
            "features": rest,
            "numberReturned": len(rest),
            "numberMatched": len(features),
            "links": [],
        }
    return pages


class _FakeGet:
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


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> _FakeGet:
    get = _FakeGet(_pages())
    monkeypatch.setattr(waterdata.requests, "get", get)
    return get


def _serve(monkeypatch: pytest.MonkeyPatch, rows: pd.DataFrame, size: int = 10_000) -> _FakeGet:
    get = _FakeGet(_pages(rows, size))
    monkeypatch.setattr(waterdata.requests, "get", get)
    return get


# --- registration and frame --------------------------------------------------


def test_backend_is_registered() -> None:
    backend = get_daily_backend("hydat-geomet")
    assert isinstance(backend, HydatGeometDailyBackend)
    assert isinstance(backend, DailyDataBackend)
    assert backend.name == "hydat-geomet"
    with pytest.raises(KeyError, match="hydat-geomet"):
        get_daily_backend("nope")


def test_frame_is_the_usgs_daily_frame_plus_the_symbol(fake: _FakeGet) -> None:
    daily = HydatGeometDailyBackend().fetch_daily(STATION)
    assert daily.index.name == "date"
    assert isinstance(daily.index, pd.DatetimeIndex) and daily.index.tz is None
    assert list(daily.columns) == list(DAILY_COLUMNS) == ["flow_cfs", "source_symbol"]
    assert daily["flow_cfs"].dtype == float
    assert daily.index.is_monotonic_increasing and daily.index.is_unique
    assert daily.attrs["attribution"] == HYDAT_ATTRIBUTION
    assert daily.attrs["units_source"] == "m3/s"


def test_days_without_a_value_are_absent_not_nan(fake: _FakeGet) -> None:
    daily = HydatGeometDailyBackend().fetch_daily(STATION)
    assert int(WSC["DISCHARGE"].isna().sum()) == 3
    assert len(daily) == 11_320
    assert daily["flow_cfs"].notna().all()


def test_flows_are_converted_from_single_precision_m3s(fake: _FakeGet) -> None:
    daily = HydatGeometDailyBackend().fetch_daily(STATION)
    # Served as 6.369999885559082; HYDAT holds 6.37.
    assert daily.loc["1990-01-01", "flow_cfs"] == 6.37 * CFS_PER_CMS


def test_symbols_are_kept_as_published(fake: _FakeGet) -> None:
    daily = HydatGeometDailyBackend().fetch_daily(STATION)
    counts = daily["source_symbol"].value_counts().to_dict()
    assert counts == {"": 8009, "Ice Conditions": 2892, "Estimated": 399, "Partial Day": 20}
    assert set(counts) - {""} <= HYDAT_DAILY_SYMBOLS


def test_keep_symbols_false_gives_the_usgs_frame_exactly(fake: _FakeGet) -> None:
    daily = HydatGeometDailyBackend(keep_symbols=False).fetch_daily(STATION)
    assert list(daily.columns) == ["flow_cfs"]
    assert list(daily.columns) == list(USGS.columns)


# --- acceptance: the same gage, published by USGS ----------------------------


def test_agrees_with_the_usgs_record_of_the_same_gage(fake: _FakeGet) -> None:
    daily = HydatGeometDailyBackend().fetch_daily(STATION)
    both = daily.join(USGS, how="inner", rsuffix="_usgs")
    apart = (both["flow_cfs"] / both["flow_cfs_usgs"] - 1.0).abs()
    assert len(both) == 11_320
    assert int((apart <= 0.005).sum()) == 11_217
    assert int((apart <= 0.02).sum()) == 11_302


def test_annual_maximum_equals_hydats_annual_statistics(fake: _FakeGet) -> None:
    daily = HydatGeometDailyBackend().fetch_daily(STATION)
    statistics = json.loads((FIXTURES / "05AE027_annual_statistics.json").read_text("utf-8"))
    published = {
        int(f["properties"]["IDENTIFIER"].split(".")[1]): f["properties"]["MAX_VALUE"]
        for f in statistics["features"]
        if f["properties"]["DATA_TYPE_EN"] == "Discharge"
    }
    largest = daily["flow_cfs"].groupby(daily.index.year).max()
    compared = [y for y in largest.index if published.get(y) is not None]
    assert compared == [y for y in range(1990, 2021) if y not in MAXIMUM_NOT_PUBLISHED]
    for year in compared:
        expected = float(f"{published[year]:.7g}") * CFS_PER_CMS
        assert largest[year] == pytest.approx(expected, rel=1e-12), year


#: Years of 1990-2020 for which HYDAT's annual statistics give no maximum. 1995 has all 365
#: daily values (largest 337 m3/s, the June 1995 flood) and still no annual maximum.
MAXIMUM_NOT_PUBLISHED: tuple[int, ...] = (1995,)


# --- the request -------------------------------------------------------------


def test_request_sorts_and_names_the_station(fake: _FakeGet) -> None:
    HydatGeometDailyBackend().fetch_daily(STATION)
    url, params, _ = fake.calls[0]
    assert url == GEOMET_DAILY_MEAN_URL
    assert params["STATION_NUMBER"] == STATION
    assert params["sortby"] == "DATE"
    assert params["skipGeometry"] == "true"
    assert params["limit"] == 10_000
    assert "datetime" not in params
    assert [c[0] for c in fake.calls] == [GEOMET_DAILY_MEAN_URL, NEXT]


def test_dates_bound_the_request(fake: _FakeGet) -> None:
    HydatGeometDailyBackend().fetch_daily(STATION, "2000-01-01", "2000-12-31")
    assert fake.calls[0][1]["datetime"] == "2000-01-01/2000-12-31"
    HydatGeometDailyBackend().fetch_daily(STATION, start_date="2000-01-01")
    assert fake.calls[-2][1]["datetime"] == "2000-01-01/.."
    HydatGeometDailyBackend().fetch_daily(STATION, end_date="2000-12-31")
    assert fake.calls[-2][1]["datetime"] == "../2000-12-31"


def test_usgs_api_key_is_never_sent(fake: _FakeGet, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USGS_API_KEY", "not-for-canada")
    HydatGeometDailyBackend().fetch_daily(STATION)
    for _, _, kwargs in fake.calls:
        assert "X-Api-Key" not in (kwargs.get("headers") or {})


def test_station_number_is_normalised(fake: _FakeGet) -> None:
    HydatGeometDailyBackend().fetch_daily(" 05ae027 ")
    assert fake.calls[0][1]["STATION_NUMBER"] == STATION


# --- refusals ----------------------------------------------------------------


@pytest.mark.parametrize("site", ["05020500", "5AE027", "", "05AE0277"])
def test_usgs_numbers_are_refused_before_any_request(fake: _FakeGet, site: str) -> None:
    with pytest.raises(ValueError, match="Water Survey of Canada station number"):
        HydatGeometDailyBackend().fetch_daily(site)
    assert fake.calls == []


def test_bad_dates_are_refused_before_any_request(fake: _FakeGet) -> None:
    with pytest.raises(ValueError, match="after"):
        HydatGeometDailyBackend().fetch_daily(STATION, "2001-01-01", "2000-01-01")
    with pytest.raises(ValueError, match="not a date"):
        HydatGeometDailyBackend().fetch_daily(STATION, "someday")
    assert fake.calls == []


def test_no_data_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, WSC.iloc[0:0])
    with pytest.raises(ValueError, match="no daily"):
        HydatGeometDailyBackend().fetch_daily(STATION)
    _serve(monkeypatch, WSC[WSC["DISCHARGE"].isna()])
    with pytest.raises(ValueError, match="no daily"):
        HydatGeometDailyBackend().fetch_daily(STATION)


def test_a_repeated_date_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    # What overlapping pages look like: a day twice.
    _serve(monkeypatch, pd.concat([WSC.iloc[:50], WSC.iloc[40:60]]))
    with pytest.raises(requests.RequestException, match="1990-02-10.*twice"):
        HydatGeometDailyBackend().fetch_daily(STATION)


def test_an_unknown_symbol_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = WSC.iloc[:30].copy()
    rows.loc[rows.index[4], "DISCHARGE_SYMBOL_EN"] = "Revised"
    _serve(monkeypatch, rows)
    with pytest.raises(ValueError, match="'Revised'.*1990-01-05"):
        HydatGeometDailyBackend().fetch_daily(STATION)


def test_a_row_of_another_station_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    get = _serve(monkeypatch, WSC.iloc[:30])
    get.by_url[GEOMET_DAILY_MEAN_URL]["features"][3]["properties"]["STATION_NUMBER"] = "05AE026"
    with pytest.raises(requests.RequestException, match="05AE026"):
        HydatGeometDailyBackend().fetch_daily(STATION)


def test_a_negative_flow_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = WSC.iloc[:30].copy()
    rows.loc[rows.index[2], "DISCHARGE"] = -1.0
    _serve(monkeypatch, rows)
    with pytest.raises(ValueError, match="negative"):
        HydatGeometDailyBackend().fetch_daily(STATION)


def test_a_short_page_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    get = _serve(monkeypatch, WSC.iloc[:30])
    get.by_url[GEOMET_DAILY_MEAN_URL]["numberMatched"] = 45
    with pytest.raises(requests.RequestException, match="30 of 45"):
        HydatGeometDailyBackend().fetch_daily(STATION)


# --- the daily tools take the frame ------------------------------------------


def test_a_daily_tool_runs_on_the_frame(fake: _FakeGet) -> None:
    from flowfreq.regime import flow_duration_curve

    daily = HydatGeometDailyBackend().fetch_daily(STATION)
    curve = flow_duration_curve(daily)
    assert len(curve) > 0
    assert np.isfinite(np.asarray(curve.select_dtypes("number"), dtype=float)).all()


# --- live --------------------------------------------------------------------


@pytest.mark.requires_network
def test_live_st_mary_still_matches_the_fixture() -> None:
    live = HydatGeometDailyBackend().fetch_daily(STATION, "1990-01-01", "2020-12-31")
    assert len(live) == 11_320
    assert live.loc["1990-01-01", "flow_cfs"] == 6.37 * CFS_PER_CMS
    whole = HydatGeometDailyBackend().fetch_daily(STATION)
    assert len(whole) > 40_000 and whole.index.is_unique
    assert whole.index.min().year <= 1914
