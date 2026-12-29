"""A basin's share in each zone of a polygon layer, and British Columbia's region from it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pytest

from flowfreq import wsc_basins
from flowfreq.regression import british_columbia as bc


def rectangle(west: float, south: float, east: float, north: float) -> wsc_basins.Basin:
    ring = np.array([(west, south), (east, south), (east, north), (west, north), (west, south)])
    polygons = [[ring]]
    return wsc_basins.Basin(
        station="00XX000",
        name="TEST",
        polygons=polygons,
        area_km2=wsc_basins.polygon_area_km2(polygons),
        published_area_km2=None,
        hydat_gross_km2=None,
        centroid=((south + north) / 2, (west + east) / 2),
        remark="",
        version="",
    )


def box(west: float, south: float, east: float, north: float) -> List[List[List[float]]]:
    return [[[west, south], [east, south], [east, north], [west, north], [west, south]]]


def zones(path: Path, *features: Dict[str, Any]) -> Path:
    path.write_text(json.dumps({"type": "FeatureCollection", "features": list(features)}))
    return path


def zone(code: Any, *boxes: List[List[List[float]]]) -> Dict[str, Any]:
    geometry: Dict[str, Any]
    if len(boxes) == 1:
        geometry = {"type": "Polygon", "coordinates": boxes[0]}
    else:
        geometry = {"type": "MultiPolygon", "coordinates": list(boxes)}
    return {"type": "Feature", "properties": {"ECOPROVINCE_ID": code}, "geometry": geometry}


BASIN = rectangle(-120.0, 50.0, -119.0, 50.5)


def test_shares_of_a_basin_split_by_longitude(tmp_path: Path) -> None:
    # 13.2 west of -119.7 (30 percent), 14.1 east of it; the float is as the file stores it.
    layer = zones(
        tmp_path / "z.geojson",
        zone(13.199999809265137, box(-125.0, 45.0, -119.7, 55.0)),
        zone(14.100000381469727, box(-119.7, 45.0, -110.0, 55.0)),
    )
    shares = wsc_basins.zone_shares(BASIN, layer, "ECOPROVINCE_ID")
    assert list(shares) == ["14.1", "13.2"]
    assert shares["13.2"] == pytest.approx(0.30, abs=0.01)
    assert shares["14.1"] == pytest.approx(0.70, abs=0.01)
    assert bc.region_of_basin(BASIN, layer) == "14.1"


def test_shares_are_by_area_not_by_degrees_of_latitude(tmp_path: Path) -> None:
    tall = rectangle(-120.0, 40.0, -119.0, 60.0)
    layer = zones(
        tmp_path / "z.geojson",
        zone("south", box(-125.0, 40.0, -110.0, 50.0)),
        zone("north", box(-125.0, 50.0, -110.0, 60.0)),
    )
    shares = wsc_basins.zone_shares(tall, layer, "ECOPROVINCE_ID")
    expected = (np.sin(np.radians(50)) - np.sin(np.radians(40))) / (
        np.sin(np.radians(60)) - np.sin(np.radians(40))
    )
    assert shares["south"] == pytest.approx(expected, abs=0.01)


def test_part_of_the_basin_in_no_zone_and_a_hole(tmp_path: Path) -> None:
    holed = box(-125.0, 45.0, -119.5, 55.0) + box(-119.9, 50.1, -119.7, 50.4)
    layer = zones(tmp_path / "z.geojson", zone(14.3, holed))
    shares = wsc_basins.zone_shares(BASIN, layer, "ECOPROVINCE_ID")
    assert shares == {"14.3": pytest.approx(0.5 - 0.2 * 0.6, abs=0.01)}


def test_ecozone_12_is_one_region(tmp_path: Path) -> None:
    layer = zones(
        tmp_path / "z.geojson",
        zone(12.1, box(-125.0, 45.0, -119.7, 55.0)),
        zone(12.2, box(-119.7, 45.0, -119.4, 55.0)),
        zone(14.1, box(-119.4, 45.0, -110.0, 55.0)),
    )
    # 14.1 is the largest single ecoprovince (40 percent); ecozone 12 together is 60.
    assert bc.region_of_basin(BASIN, layer) == "12"


def test_refusals(tmp_path: Path) -> None:
    northeast = zones(tmp_path / "ne.geojson", zone(9.1, box(-125.0, 45.0, -110.0, 55.0)))
    with pytest.raises(LookupError, match="9.1, which has no equations"):
        bc.region_of_basin(BASIN, northeast)
    sliver = zones(tmp_path / "s.geojson", zone(13.2, box(-125.0, 45.0, -119.8, 55.0)))
    with pytest.raises(LookupError, match="in no ecoprovince"):
        bc.region_of_basin(BASIN, sliver)
    with pytest.raises(ValueError, match="no feature has"):
        wsc_basins.zone_shares(BASIN, northeast, "NAME")
    with pytest.raises(ValueError, match="give a region"):
        bc.estimate_at_station("08FF001", None, "rain.tif", tmp_path)
