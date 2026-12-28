"""Water Survey of Canada gages: station list, regulation flag, the gage object and routing.

The station list is HYDAT's ``STATIONS`` and ``STN_REGULATION`` tables of 2026-10-19
(``tools/build_hydat_stations.py``). Requests are answered from the St. Mary River fixtures.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from flowfreq import waterdata, wsc
from flowfreq.daily_sources import GEOMET_DAILY_MEAN_URL
from flowfreq.ice import ice_days_from_hydat_symbols, ice_days_from_qualifiers
from flowfreq.peak_sources import (
    CFS_PER_CMS,
    GEOMET_ANNUAL_PEAKS_URL,
    GEOMET_ANNUAL_STATISTICS_URL,
    validate_peak_frame,
)
from flowfreq.regulation import RegulatedRecordError
from flowfreq.usgs import USGSgage

FIXTURES = Path(__file__).parent / "fixtures" / "hydat_geomet"
STATION = "05AE027"
_DAILY = pd.read_csv(FIXTURES / "05AE027_daily_1990_2020.csv.gz", float_precision="round_trip")
USGS_DAILY = pd.read_csv(
    FIXTURES / "usgs_05020500_daily_1990_2020.csv.gz", index_col="date", parse_dates=True
)


def _daily_page() -> dict:
    features = [
        {
            "type": "Feature",
            "properties": {
                "STATION_NUMBER": STATION,
                "DATE": r.DATE,
                "DISCHARGE": None if pd.isna(r.DISCHARGE) else float(r.DISCHARGE),
                "DISCHARGE_SYMBOL_EN": (
                    None if pd.isna(r.DISCHARGE_SYMBOL_EN) else r.DISCHARGE_SYMBOL_EN
                ),
            },
        }
        for r in _DAILY.itertuples()
    ]
    return {"features": features, "numberReturned": len(features), "links": []}


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> list:
    pages = {
        GEOMET_DAILY_MEAN_URL: _daily_page(),
        GEOMET_ANNUAL_PEAKS_URL: json.loads((FIXTURES / "05AE027_annual_peaks.json").read_text()),
        GEOMET_ANNUAL_STATISTICS_URL: json.loads(
            (FIXTURES / "05AE027_annual_statistics.json").read_text()
        ),
    }
    calls: list = []

    def get(url, params=None, timeout=None, **kwargs):
        calls.append(url)
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = pages[url]
        return resp

    monkeypatch.setattr(waterdata.requests, "get", get)
    return calls


# --- station numbers ---------------------------------------------------------


@pytest.mark.parametrize("site, expected", [("05AE027", True), (" 08nb019 ", True)])
def test_wsc_numbers_are_recognised(site: str, expected: bool) -> None:
    assert wsc.is_wsc_station(site) is expected


@pytest.mark.parametrize("site", ["05020500", "12345678", "", "05AE0277", None, 5020500])
def test_other_numbers_are_not(site: object) -> None:
    assert wsc.is_wsc_station(site) is False


# --- the station list --------------------------------------------------------


def test_station_list_is_hydats() -> None:
    stations = wsc.load_stations()
    meta = wsc.stations_meta()
    assert meta["hydat_date"] == "2026-10-19"
    assert len(stations) == meta["stations"] == 8057
    assert stations.index.name == "station" and stations.index.is_unique
    assert int((stations["regulated"] == 1).sum()) == meta["regulated"] == 3126


def test_reference_network_stations_are_never_regulated() -> None:
    # HYDAT's Reference Hydrometric Basin Network is chosen for natural flow, so the two
    # flags must not meet. They do not, at any of the 314 stations.
    stations = wsc.load_stations()
    reference = stations[stations["rhbn"] == 1]
    assert len(reference) == 314
    assert int((reference["regulated"] == 1).sum()) == 0


def test_station_info() -> None:
    info = wsc.station_info(STATION)
    assert info.station == STATION
    assert info.name == "ST. MARY RIVER AT INTERNATIONAL BOUNDARY"
    assert info.province == "AB"
    assert info.drainage_area_gross_km2 == pytest.approx(1209.0)
    assert info.drainage_area_effective_km2 == pytest.approx(1160.0)
    assert info.drainage_area_sqmi == pytest.approx(1209.0 / 1.609344**2)
    assert info.regulated is True and info.regulated_from is None
    assert info.reference_network is False
    columbia = wsc.station_info("08NE058")
    assert columbia.regulated is True and columbia.regulated_from == 1931
    assert wsc.station_info("08NB019").regulated is False


def test_unknown_station_is_an_error() -> None:
    with pytest.raises(ValueError, match="99ZZ999.*not in HYDAT"):
        wsc.station_info("99ZZ999")
    with pytest.raises(ValueError, match="Water Survey of Canada station number"):
        wsc.station_info("05020500")


# --- regulation --------------------------------------------------------------


def test_a_regulated_station_is_refused_unless_allowed() -> None:
    with pytest.raises(RegulatedRecordError, match="05AE027.*regulated"):
        wsc.require_unregulated(STATION)
    assert wsc.require_unregulated(STATION, allow_regulated=True).regulated is True
    assert wsc.require_unregulated("08NB019").regulated is False


def test_the_refusal_names_the_year_regulation_began() -> None:
    with pytest.raises(RegulatedRecordError, match="since 1931"):
        wsc.require_unregulated("08NE058")


def test_a_station_with_no_flag_proceeds_with_a_warning(caplog: pytest.LogCaptureFixture) -> None:
    stations = wsc.load_stations()
    unflagged = stations.index[stations["regulated"].isna()][0]
    with caplog.at_level("WARNING", logger="flowfreq.wsc"):
        info = wsc.require_unregulated(unflagged)
    assert info.regulated is None
    assert "no regulation flag" in caplog.text


# --- the gage ----------------------------------------------------------------


def test_gage_has_its_attributes_without_a_request(served: list) -> None:
    gage = wsc.WSCGage(" 05ae027 ")
    assert gage.site_no == STATION
    assert gage.agency == "WSC"
    assert gage.site_name == "ST. MARY RIVER AT INTERNATIONAL BOUNDARY"
    assert gage.drainage_area == pytest.approx(1209.0 / 1.609344**2)
    assert gage.latitude == pytest.approx(49.0, abs=0.1)
    assert gage.longitude == pytest.approx(-113.3, abs=0.1)
    assert gage.province == "AB"
    assert gage.regulated is True
    assert gage.peak_data is None and gage.daily_data is None
    assert served == []


def test_gage_downloads_peaks_and_daily_flows(served: list) -> None:
    gage = wsc.WSCGage(STATION)
    peaks = gage.download_peak_flow()
    assert len(peaks) == 101 and gage.peak_data is peaks
    assert set(peaks["year_basis"]) == {"calendar"}
    filled = gage.download_peak_flow(daily_max_fill=True)
    assert len(filled) == 120
    daily = gage.download_daily_flow()
    assert len(daily) == 11_320 and gage.daily_data is daily
    assert list(daily.columns) == ["flow_cfs", "source_symbol"]


def test_open_gage_routes_by_number(served: list) -> None:
    assert isinstance(wsc.open_gage(STATION), wsc.WSCGage)
    assert isinstance(wsc.open_gage("05020500"), USGSgage)
    assert isinstance(wsc.open_gage("5020500"), USGSgage)


def test_usgsgage_points_a_wsc_number_to_the_right_class() -> None:
    with pytest.raises(ValueError, match="WSCGage"):
        USGSgage(STATION)


# --- water-year maxima from daily flows --------------------------------------


def test_water_year_daily_maxima(served: list) -> None:
    daily = wsc.WSCGage(STATION).download_daily_flow()
    peaks = wsc.water_year_daily_maxima(daily)
    validate_peak_frame(peaks)
    # October 1990 to September 2020: 30 complete water years. 1990 starts in January.
    assert list(peaks["water_year"]) == list(range(1991, 2021))
    assert set(peaks["year_basis"]) == {"water"}
    assert set(peaks["qualification_code"]) == {"1"}
    row = peaks.set_index("water_year").loc[1995]
    assert row["peak_flow_cfs"] == pytest.approx(337.0 * CFS_PER_CMS)
    assert pd.Timestamp(row["peak_date"]).strftime("%Y-%m") == "1995-06"


def test_water_year_maxima_agree_with_the_usgs_record_of_the_same_gage(served: list) -> None:
    ours = wsc.water_year_daily_maxima(wsc.WSCGage(STATION).download_daily_flow())
    usgs = wsc.water_year_daily_maxima(USGS_DAILY)
    both = ours.set_index("water_year").join(usgs.set_index("water_year"), rsuffix="_usgs")
    apart = (both["peak_flow_cfs"] / both["peak_flow_cfs_usgs"] - 1.0).abs()
    assert len(both) == 30
    assert int((apart <= 0.005).sum()) == WATER_YEARS_AGREEING
    assert int((both["peak_date"] == both["peak_date_usgs"]).sum()) >= WATER_YEARS_AGREEING


WATER_YEARS_AGREEING = 30


def test_incomplete_water_years_are_left_out() -> None:
    days = pd.date_range("2000-10-01", "2002-09-30")
    daily = pd.DataFrame({"flow_cfs": 10.0}, index=days)
    daily = daily.drop(daily.index[400:440])  # 40 days out of water year 2002
    assert list(wsc.water_year_daily_maxima(daily)["water_year"]) == [2001]
    assert list(wsc.water_year_daily_maxima(daily, min_days=300)["water_year"]) == [2001, 2002]
    with pytest.raises(ValueError, match="no complete water year"):
        wsc.water_year_daily_maxima(daily.iloc[:100])
    with pytest.raises(KeyError, match="flow_cfs"):
        wsc.water_year_daily_maxima(pd.DataFrame({"q": [1.0]}, index=days[:1]))


def test_a_symbol_on_the_peak_day_is_carried() -> None:
    days = pd.date_range("2000-10-01", "2001-09-30")
    daily = pd.DataFrame({"flow_cfs": 10.0, "source_symbol": ""}, index=days)
    daily.loc["2001-01-15", ["flow_cfs", "source_symbol"]] = [50.0, "Ice Conditions"]
    peak = wsc.water_year_daily_maxima(daily).iloc[0]
    assert peak["source_symbol"] == "Ice Conditions"
    assert peak["qualification_code"] == "1"


# --- ice ---------------------------------------------------------------------


def test_hydat_symbols_give_the_same_frame_as_usgs_qualifiers(served: list) -> None:
    daily = wsc.WSCGage(STATION).download_daily_flow()
    flags = ice_days_from_hydat_symbols(daily)
    assert list(flags.columns) == ["date", "ice", "estimated"]
    assert len(flags) == len(daily)
    assert int(flags["ice"].sum()) == 2892
    assert int(flags["estimated"].sum()) == 399
    assert not (flags["ice"] & flags["estimated"]).any()
    usgs_style = pd.DataFrame(
        {"qualification_code": ["A:e:ICE", "A", "A:e"]},
        index=pd.date_range("2020-01-01", periods=3),
    )
    hydat_style = pd.DataFrame(
        {"source_symbol": ["Ice Conditions", "", "Estimated"]}, index=usgs_style.index
    )
    theirs = ice_days_from_qualifiers(usgs_style)
    ours = ice_days_from_hydat_symbols(hydat_style)
    assert list(ours["ice"]) == list(theirs["ice"]) == [True, False, False]
    # USGS marks an ice estimate as both; HYDAT gives a day one symbol.
    assert list(ours["estimated"]) == [False, False, True]


def test_ice_needs_the_symbol_column() -> None:
    with pytest.raises(KeyError, match="source_symbol"):
        ice_days_from_hydat_symbols(pd.DataFrame({"flow_cfs": [1.0]}))


# --- analyze_gage ------------------------------------------------------------


def test_analyze_gage_takes_a_wsc_number(served: list, tmp_path: Path) -> None:
    import flowfreq

    with pytest.raises(RegulatedRecordError, match="05AE027"):
        flowfreq.analyze_gage(STATION, output_dir=str(tmp_path))
    assert served == []  # refused before any request

    out = flowfreq.analyze_gage(STATION, output_dir=str(tmp_path), allow_regulated=True)
    assert isinstance(out["gage"], wsc.WSCGage)
    assert out["site_classification"].regulated is True
    assert out["results"].n_peaks == 101
    assert set(out["figures"]) == {
        "daily_timeseries",
        "summary_hydrograph",
        "annual_peaks",
        "frequency_curve",
    }
    for path in out["figures"].values():
        assert Path(path).exists()
