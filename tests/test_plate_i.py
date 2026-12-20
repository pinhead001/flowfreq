"""Bulletin 17B Plate I generalized skew for the states USGS still applies it in.

Values here were read independently when the data were built
(``tools/build_plate_i_skew.py``): Plate I cells with rasterio from PeakFQ's
``b17b_skew.tif`` (3,000 random points across MT/ND/SD/WY matched the packaged grid
exactly), projections with pyproj, and tabulated skews from the two data releases.
"""

from __future__ import annotations

import csv
import json
import math
from typing import Any, Dict, List

import pytest

import flowfreq.regional_skew as rs_mod
from flowfreq import plate_i
from flowfreq.regional_skew import RegionalSkewUnavailable, plate_i_skew, regional_skew_for_site


def test_the_plate_i_states():
    # SIR 2025-5019 pp. 9-10: no B-WLS/B-GLS study covers any of the four.
    assert plate_i.PLATE_I_STATES == frozenset({"MT", "ND", "SD", "WY"})
    assert plate_i.PLATE_I_MSE == 0.3025 and math.isclose(plate_i.PLATE_I_SE**2, 0.3025)


@pytest.mark.parametrize(
    "lat, lon, x, y",
    [
        # pyproj, EPSG:4269 -> ESRI:102039
        (46.87676389, -113.9321194, -1364590.12, 2783178.58),
        (41.0, -104.05, -670920.82, 2027423.85),
        (49.0, -96.6, -44451.84, 2888362.42),
    ],
)
def test_albers_matches_pyproj(lat, lon, x, y):
    mx, my = plate_i.albers_xy(lat, lon)
    assert math.hypot(mx - x, my - y) < 0.01


def test_grid_files_agree():
    meta = json.loads(plate_i.GRID_META.read_text(encoding="utf-8"))
    assert meta["albers"] == plate_i.ALBERS and meta["cell_m"] == 4000.0
    _, cells = plate_i._grid()
    values = [v for row in cells for v in row if v is not None]
    # About a quarter of the window is Canada, where Plate I has no data.
    assert len(cells) == meta["rows"] and len(values) > 0.7 * meta["rows"] * meta["cols"]
    assert -1.0 < min(values) and max(values) < 1.0


@pytest.mark.parametrize(
    "where, lat, lon, skew",
    [
        ("Missoula, MT", 46.87, -113.99, -0.202),
        ("Kalispell, MT", 48.2, -114.31, 0.223),
        ("Billings, MT", 45.78, -108.5, 0.156),
        ("Glasgow, MT", 48.2, -106.6, -0.394),
        ("Bismarck, ND", 46.81, -100.78, -0.399),
        ("Rapid City, SD", 44.08, -103.23, 0.228),
        ("Casper, WY", 42.87, -106.31, -0.062),
    ],
)
def test_skew_at_reads_the_peakfq_cell(where, lat, lon, skew):
    assert plate_i.skew_at(lat, lon) == skew


@pytest.mark.parametrize("lat, lon", [(28.0, -82.0), (52.0, -110.0), (float("nan"), -110.0)])
def test_skew_at_outside_the_window_raises(lat, lon):
    with pytest.raises(plate_i.PlateIUnavailable):
        plate_i.skew_at(lat, lon)


def _rows() -> List[Dict[str, str]]:
    with open(plate_i.GAGES_TABLE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_gage_table():
    rows = _rows()
    assert {r["state"] for r in rows} == {"MT", "ND", "SD", "WY"}
    assert {r["source"] for r in rows} == set(plate_i.SOURCES)
    assert all(len(r["site_no"]) == 8 and -1 < float(r["generalized_skew"]) < 1 for r in rows)
    assert sum(r["state"] == "MT" for r in rows) == 77


def test_tabulated_values():
    # Clark Fork above Missoula: SIR 2018-5046 Table 1-4.
    assert plate_i.tabulated("12340500")["generalized_skew"] == "-0.189"
    # In both releases, identical; the newer one is cited.
    row = plate_i.tabulated("06208500")
    assert (row["generalized_skew"], row["source"]) == ("0.152", "SIR 2025-5019")
    # Longer site numbers match on their first 8 digits; unknown gages are None.
    assert plate_i.tabulated("1234050000")["site_no"] == "12340500"
    assert plate_i.tabulated("99999999") is None


def test_lookup_prefers_the_tabulated_value():
    skew, citation, table = plate_i.lookup("MT", site_no="12340500", point=(46.877, -113.932))
    assert skew == -0.189 and "sir20185046" in citation and "Table 1-4" in table
    skew, citation, table = plate_i.lookup("MT", point=(46.87, -113.99))
    assert skew == -0.202 and "b17b_skew.tif" in citation and table.startswith("Plate I grid")


def test_lookup_needs_a_location_for_an_untabulated_site():
    with pytest.raises(plate_i.PlateIUnavailable, match="varies by location"):
        plate_i.lookup("MT", site_no="99999999")


@pytest.mark.parametrize(
    "site, state, skew",
    [
        ("05100000", "ND", -0.348),  # SIR 2025-5019
        ("06450500", "SD", 0.358),  # SIR 2025-5019
        ("13027500", "WY", -0.300),  # SIR 2025-5019, Salt River in the Snake basin
        ("06186500", "WY", -0.053),  # SIR 2018-5046
    ],
)
def test_dakotas_and_wyoming_tabulated(site, state, skew):
    rs = plate_i_skew(state, site_no=site)
    assert (rs.state, rs.skew, rs.skew_mse) == (state, skew, 0.3025)
    assert rs.advisory.startswith("BULLETIN 17B PLATE I") and "SIR 2018-5046" not in rs.advisory


def test_lookup_ignores_another_states_tabulated_gage():
    nd = next(r for r in _rows() if r["state"] == "ND")
    with pytest.raises(plate_i.PlateIUnavailable):
        plate_i.lookup("MT", site_no=nd["site_no"])


def test_lookup_refuses_other_states():
    with pytest.raises(ValueError, match="not a Plate I state"):
        plate_i.lookup("ID", point=(44.0, -114.0))


def test_plate_i_skew_result():
    rs = plate_i_skew("mt", point=(46.87, -113.99))
    assert (rs.state, rs.skew_region, rs.skew, rs.skew_mse) == (
        "MT",
        "Bulletin 17B Plate I",
        -0.202,
        0.3025,
    )
    assert rs.advisory.startswith("BULLETIN 17B PLATE I") and "17C p. 31" in rs.advisory
    assert "SIR 2018-5046" in rs.advisory and not rs.provisional
    with pytest.raises(RegionalSkewUnavailable, match="varies by location"):
        plate_i_skew("MT")


def _site_record(monkeypatch, props: Dict[str, Any], geometry: Dict[str, Any]) -> List[str]:
    import flowfreq.waterdata as wd

    features: List[str] = []
    monkeypatch.setattr(wd, "fetch_monitoring_location", lambda site, timeout=60: dict(props))

    def feature(site: str, timeout: int = 60) -> Dict[str, Any]:
        features.append(site)
        return {"properties": dict(props), "geometry": geometry}

    monkeypatch.setattr(wd, "fetch_monitoring_location_feature", feature)
    monkeypatch.setattr(rs_mod.requests, "get", _no_network)
    return features


def _no_network(*a: Any, **k: Any) -> None:
    raise AssertionError("no map-service query is expected")


def test_for_site_tabulated_gage_needs_no_coordinates(monkeypatch):
    features = _site_record(
        monkeypatch, {"hydrologic_unit_code": "170102040104", "state_code": "30"}, {}
    )
    rs = regional_skew_for_site("12340500")
    assert rs.skew == -0.189 and features == []


def test_for_site_untabulated_gage_uses_its_coordinates(monkeypatch):
    features = _site_record(
        monkeypatch,
        {"hydrologic_unit_code": "170102040104", "state_code": "30"},
        {"type": "Point", "coordinates": [-113.99, 46.87]},
    )
    rs = regional_skew_for_site("12340999")
    assert rs.skew == -0.202 and rs.table.startswith("Plate I grid") and features == ["12340999"]


def test_for_site_untabulated_gage_without_coordinates_raises(monkeypatch):
    _site_record(monkeypatch, {"hydrologic_unit_code": "170102040104", "state_code": "30"}, {})
    with pytest.raises(RegionalSkewUnavailable, match="varies by location"):
        regional_skew_for_site("12340999")
