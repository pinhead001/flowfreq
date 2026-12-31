"""Grid statistics inside a basin (``wsc_basins.class_areas`` and ``elevation``).

The grids are written here: a known pattern of classes over a known rectangle, so the
answer is arithmetic. Skipped without rasterio (the ``basins`` extra), which CI does not
install.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

rasterio = pytest.importorskip("rasterio")

from rasterio.transform import from_origin  # noqa: E402

from flowfreq import wsc_basins  # noqa: E402
from tests.wsc_basin_shapes import rectangle  # noqa: E402


def write_grid(path: Path, cells: np.ndarray, *, crs: str = "EPSG:4617", nodata=0) -> Path:
    # 0.01-degree cells with the north-west corner at 50 N, 100 W.
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=cells.shape[0],
        width=cells.shape[1],
        count=1,
        dtype=cells.dtype,
        crs=crs,
        transform=from_origin(-100.0, 50.0, 0.01, 0.01),
        nodata=nodata,
    ) as grid:
        grid.write(cells, 1)
    return path


@pytest.fixture()
def halves(tmp_path: Path) -> Path:
    cells = np.full((100, 100), 18, dtype="uint8")  # water in the west half
    cells[:, 50:] = 6  # forest in the east half
    cells[:, 90:] = 0  # no data on the east edge
    return write_grid(tmp_path / "halves.tif", cells)


def test_shares_of_the_polygon_area(halves: Path) -> None:
    basin = rectangle(-99.7, 49.4, -99.3, 49.8)  # 20 columns of water, 20 of forest
    areas = wsc_basins.class_areas(basin, halves)
    assert list(areas) == [6, 18]
    assert sum(areas.values()) == pytest.approx(basin.area_km2)
    assert areas[18] == pytest.approx(basin.area_km2 / 2, rel=1e-9)


def test_no_data_cells_are_left_out(halves: Path) -> None:
    basin = rectangle(-99.3, 49.4, -99.0, 49.8)  # 20 columns of forest, 10 of no data
    areas = wsc_basins.class_areas(basin, halves)
    assert list(areas) == [6]
    assert areas[6] == pytest.approx(basin.area_km2)


def test_a_hole_is_not_counted(halves: Path) -> None:
    outer = rectangle(-99.7, 49.4, -99.3, 49.8)  # 20 columns of water, 20 of forest
    hole = rectangle(-99.65, 49.4, -99.55, 49.8).polygons[0][0]  # 10 columns of the water
    polygons = [[outer.polygons[0][0], hole]]
    holed = wsc_basins.Basin(
        "00XX000",
        "TEST",
        polygons,
        wsc_basins.polygon_area_km2(polygons),
        None,
        None,
        outer.centroid,
        "",
        "",
    )
    areas = wsc_basins.class_areas(holed, halves)
    assert areas[18] / areas[6] == pytest.approx(10 / 20, rel=1e-6)
    assert sum(areas.values()) == pytest.approx(0.75 * outer.area_km2, rel=1e-6)


def test_refusals(tmp_path: Path, halves: Path) -> None:
    with pytest.raises(ValueError, match="outside"):
        wsc_basins.class_areas(rectangle(-90.0, 40.0, -89.5, 40.5), halves)
    floats = write_grid(tmp_path / "f.tif", np.ones((100, 100), dtype="float32"), nodata=-1.0)
    with pytest.raises(ValueError, match="not classes"):
        wsc_basins.class_areas(rectangle(-99.7, 49.4, -99.3, 49.8), floats)


def test_land_cover_legend_names_water_and_wetland() -> None:
    assert wsc_basins.LAND_COVER_2020_CLASSES[18] == "water"
    assert wsc_basins.LAND_COVER_2020_CLASSES[14] == "wetland"


@pytest.fixture()
def slope(tmp_path: Path) -> Path:
    # Elevation rises 10 m per row southward from 0: row r is 10 r. No data in the last column.
    cells = np.repeat(np.arange(100, dtype="float32")[:, None] * 10.0, 100, axis=1)
    cells[:, 99] = -32767.0
    return write_grid(tmp_path / "slope.tif", cells, nodata=-32767.0)


def test_elevation_of_a_rectangle(slope: Path) -> None:
    basin = rectangle(-99.7, 49.4, -99.3, 49.8)  # rows 20 to 59: 200 m to 590 m
    result = wsc_basins.elevation(basin, slope)
    assert (result.minimum, result.maximum) == (200.0, 590.0)
    assert result.median == pytest.approx(395.0)
    assert result.mean == pytest.approx(395.0)
    assert result.n_cells == 40 * 40
    assert result.cell_size == pytest.approx(0.01)
    assert (result.station, result.source) == ("00XX000", str(slope))


def test_elevation_leaves_out_no_data(slope: Path) -> None:
    basin = rectangle(-99.2, 49.4, -99.0, 49.8)  # 20 columns, the last of them no data
    assert wsc_basins.elevation(basin, slope).n_cells == 40 * 19


def test_a_large_basin_is_read_coarser(slope: Path) -> None:
    basin = rectangle(-99.7, 49.4, -99.3, 49.8)
    coarse = wsc_basins.elevation(basin, slope, max_cells=400)
    assert coarse.n_cells == 20 * 20
    assert coarse.cell_size == pytest.approx(0.02)
    assert coarse.median == pytest.approx(395.0, abs=10.0)


def test_elevation_refusals(tmp_path: Path, slope: Path) -> None:
    with pytest.raises(ValueError, match="outside"):
        wsc_basins.elevation(rectangle(-90.0, 40.0, -89.5, 40.5), slope)
    empty = write_grid(
        tmp_path / "empty.tif", np.full((100, 100), -32767.0, dtype="float32"), nodata=-32767.0
    )
    with pytest.raises(ValueError, match="no cell"):
        wsc_basins.elevation(rectangle(-99.7, 49.4, -99.3, 49.8), empty)


def test_mean_annual_precipitation(tmp_path: Path, slope: Path) -> None:
    basin = rectangle(-99.7, 49.4, -99.3, 49.8)
    assert wsc_basins.mean_annual_precipitation(basin, slope) == pytest.approx(395.0)
    negative = write_grid(tmp_path / "negative.tif", np.full((100, 100), -5.0, dtype="float32"))
    with pytest.raises(ValueError, match="not a precipitation grid"):
        wsc_basins.mean_annual_precipitation(basin, negative)


def test_british_columbia_from_a_station_number(tmp_path: Path) -> None:
    from flowfreq.regression import british_columbia as bc

    directory = Path(__file__).parent / "fixtures" / "wsc_basins"
    basin = wsc_basins.basin("11AB025", directory)
    lons = [x for polygon in basin.polygons for ring in polygon for x in ring[:, 0]]
    lats = [y for polygon in basin.polygons for ring in polygon for y in ring[:, 1]]
    west, north = min(lons) - 0.1, max(lats) + 0.1
    size = max(max(lons) - west, north - min(lats)) + 0.1

    def constant(name: str, value: float) -> Path:
        path = tmp_path / name
        with rasterio.open(
            path,
            "w",
            driver="GTiff",
            width=200,
            height=200,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(west, north, size / 200, size / 200),
        ) as target:
            target.write(np.full((200, 200), value, dtype="float32"), 1)
        return path

    rain, terrain = constant("rain.tif", 500.0), constant("terrain.tif", 800.0)
    table = bc.estimate_at_station("11AB025", "14.1", rain, directory, elevation_raster=terrain)
    expected = bc.estimate("14.1", basin.area_km2, 500.0, 800.0)
    np.testing.assert_allclose(table.flow_cms, expected.flow_cms)
    assert table.attrs["station"] == "11AB025"
    assert table.attrs["precipitation_mm"] == pytest.approx(500.0)
    assert table.attrs["median_elevation_m"] == pytest.approx(800.0)
    assert table.attrs["area_km2"] == pytest.approx(basin.area_km2)
    with pytest.raises(ValueError, match="region"):
        bc.estimate_at_station("11AB025", "99", rain, directory, elevation_raster=terrain)

    lon, lat = basin.centroid[1], basin.centroid[0]
    layer = tmp_path / "zones.geojson"
    ring = [[lon - 5, lat - 5], [lon + 5, lat - 5], [lon + 5, lat + 5], [lon - 5, lat + 5]]
    feature = {
        "type": "Feature",
        "properties": {"ECOPROVINCE_ID": 14.100000381469727},
        "geometry": {"type": "Polygon", "coordinates": [ring + ring[:1]]},
    }
    layer.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}))
    read = bc.estimate_at_station(
        "11AB025", None, rain, directory, ecoprovinces=layer, elevation_raster=terrain
    )
    np.testing.assert_allclose(read.flow_cms, expected.flow_cms)
    assert read.attrs["region"] == "14.1"
    assert read.attrs["characteristic_sources"]["region"] == str(layer)
    assert table.attrs["characteristic_sources"]["region"] == "given by the caller"

    network = bc.estimate_at_stations(
        ["11AB025", "11ZZ999"], rain, directory, layer, elevation_raster=terrain
    )
    assert network["status"].tolist() == ["estimated", "refused"]
    assert network.at["11AB025", "region"] == "14.1"
    np.testing.assert_allclose(
        network.loc["11AB025", [0.1, 0.01, 0.005]].astype(float), expected.flow_cfs
    )
    assert network.at["11ZZ999", "reason"] and np.isnan(network.at["11ZZ999", 0.1])
    assert "1-day mean" in network.attrs["flow_kind"]
