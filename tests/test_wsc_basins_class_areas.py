"""Class areas of a categorical grid inside a basin (``wsc_basins.class_areas``).

The grids are written here: a known pattern of classes over a known rectangle, so the
answer is arithmetic. Skipped without rasterio (the ``basins`` extra), which CI does not
install.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

rasterio = pytest.importorskip("rasterio")

from rasterio.transform import from_origin  # noqa: E402

from flowfreq import wsc_basins  # noqa: E402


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
