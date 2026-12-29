"""Drainage basins of Water Survey of Canada stations, from ECCC's basin polygons.

Environment and Climate Change Canada publishes one gross drainage polygon per hydrometric
station (the National Hydrometric Network Basin Polygons), in eleven archives, one per major
drainage area, the first two digits of a station number. The archives are large (4 MB to
340 MB), so none is shipped: :func:`basin` reads one the caller has downloaded, or, with
``fetch=True``, downloads it once into ``directory``.

A polygon's area is compared with HYDAT's gross drainage area. ECCC says the two may differ
until HYDAT's areas are reviewed, so a difference over the tolerance is refused by default
rather than passed on: the caller decides which area to believe.

The polygon, its area and its centroid need nothing beyond the archive.
:func:`class_areas` adds the area of each class of a categorical grid (a land cover map)
inside the basin, and :func:`elevation` the basin's median and mean elevation. Both need
``rasterio`` (the ``basins`` extra) and read only the basin's window of a local or remote
file. Precipitation is not computed here.

Median elevation from Natural Resources Canada's MRDEM-30 reproduces the five stations
British Columbia's flood bulletin tabulates within 1.1 percent.

A class area from a national grid is that grid's, not a provincial report's: Natural
Resources Canada's 2020 land cover does not reproduce the lake and wetland areas Ontario's
regression was fitted to (``docs/CANADA_BASIN_CHARACTERISTICS.md``), so nothing here feeds
a provincial equation.
"""

from __future__ import annotations

import io
import json
import logging
import math
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple, Union

import numpy as np

from .wsc import is_wsc_station, load_stations

logger = logging.getLogger(__name__)

#: Where ECCC serves the archives; ``MDA_ADP_<nn>.zip`` under it.
BASIN_POLYGONS_URL = (
    "https://collaboration.cmc.ec.gc.ca/cmc/hydrometrics/www/"
    "HydrometricNetworkBasinPolygons/geojson"
)
#: Largest difference from HYDAT's gross area accepted without the caller's say, percent.
AREA_TOLERANCE_PERCENT = 5.0
_DOWNLOAD_TIMEOUT = 600.0
# GRS 80, the ellipsoid of NAD83(CSRS).
_A_KM = 6378.137
_E2 = 0.00669438002290

#: Natural Resources Canada's 2020 Land Cover of Canada, 30 m, one cloud-optimized file.
LAND_COVER_2020_URL = (
    "https://datacube-prod-data-public.s3.ca-central-1.amazonaws.com/"
    "store/land/landcover/landcover-2020-classification.tif"
)
#: That grid's classes (the North American Land Change Monitoring System legend).
LAND_COVER_2020_CLASSES = {
    1: "temperate or sub-polar needleleaf forest",
    2: "sub-polar taiga needleleaf forest",
    5: "temperate or sub-polar broadleaf deciduous forest",
    6: "mixed forest",
    8: "temperate or sub-polar shrubland",
    10: "temperate or sub-polar grassland",
    11: "sub-polar or polar shrubland-lichen-moss",
    12: "sub-polar or polar grassland-lichen-moss",
    13: "sub-polar or polar barren-lichen-moss",
    14: "wetland",
    15: "cropland",
    16: "barren land",
    17: "urban and built-up",
    18: "water",
    19: "snow and ice",
}
#: Natural Resources Canada's MRDEM-30 terrain model, 30 m, one cloud-optimized file.
ELEVATION_URL = "https://canelevation-dem.s3.ca-central-1.amazonaws.com/mrdem-30/mrdem-30-dtm.tif"
#: AdaptWest's ClimateNA normals (1 km, North America). The archive holds ``MAP_FILE``, the
#: grid :func:`mean_annual_precipitation` reads; it is downloaded and extracted by the caller.
CLIMATENA_NORMALS_URL = (
    "https://s3-us-west-2.amazonaws.com/www.cacpd.org/CMIP6v73/normals/"
    "Normal_1961_1990_bioclim.zip"
)
MAP_FILE = "Normal_1961_1990_MAP.tif"
#: Agriculture and Agri-Food Canada's terrestrial ecoprovinces (National Ecological
#: Framework v2.2, 8 MB GeoJSON, lon/lat), the polygons of Statistics Canada's 2017
#: Ecological Land Classification. Property ``ECOPROVINCE_ID`` is the code, as 13.2.
ECOPROVINCES_URL = (
    "https://agriculture.canada.ca/atlas/data_donnees/nationalEcologicalFramework/"
    "data_donnees/geoJSON/ep/nef_ca_ter_ecoprovince_v2_2.geojson"
)
#: Most cells :func:`elevation` reads; a larger basin is read from a coarser grid.
MAX_ELEVATION_CELLS = 25_000_000
# NAD83(CSRS), the datum of ECCC's polygons.
_BASIN_CRS = "EPSG:4617"

__all__ = [
    "AREA_TOLERANCE_PERCENT",
    "BASIN_POLYGONS_URL",
    "Basin",
    "BasinAreaMismatch",
    "BasinElevation",
    "CLIMATENA_NORMALS_URL",
    "ECOPROVINCES_URL",
    "ELEVATION_URL",
    "LAND_COVER_2020_CLASSES",
    "LAND_COVER_2020_URL",
    "archive_name",
    "basin",
    "class_areas",
    "elevation",
    "zone_shares",
    "mean_annual_precipitation",
    "polygon_area_km2",
    "read_basins",
]

Ring = np.ndarray
Polygon = List[Ring]


class BasinAreaMismatch(ValueError):
    """The polygon's area and HYDAT's gross drainage area differ by more than the tolerance."""


@dataclass(frozen=True)
class Basin:
    """One station's gross drainage polygon.

    ``polygons`` is a list of polygons, each a list of rings (the outline first, then any
    holes: closed basins inside it that do not contribute), each ring an array of
    ``(longitude, latitude)`` rows in degrees. ``area_km2`` is computed here from the
    rings; ``published_area_km2`` is the figure in ECCC's file; ``hydat_gross_km2`` is
    HYDAT's, ``None`` where HYDAT has none.
    """

    station: str
    name: str
    polygons: List[Polygon]
    area_km2: float
    published_area_km2: Optional[float]
    hydat_gross_km2: Optional[float]
    centroid: Tuple[float, float]  # latitude, longitude
    remark: str
    version: str

    @property
    def area_difference_percent(self) -> Optional[float]:
        """Polygon area less HYDAT's gross area, percent of HYDAT's; None without one."""
        if self.hydat_gross_km2 is None or not self.hydat_gross_km2 > 0:
            return None
        return 100.0 * (self.area_km2 - self.hydat_gross_km2) / self.hydat_gross_km2


def _authalic_q(sin_lat: Any) -> Any:
    e = math.sqrt(_E2)
    return (1 - _E2) * (
        sin_lat / (1 - _E2 * sin_lat**2) - np.log((1 - e * sin_lat) / (1 + e * sin_lat)) / (2 * e)
    )


def _equal_area_xy(ring: Ring) -> Tuple[np.ndarray, np.ndarray]:
    """Cylindrical equal-area coordinates on the ellipsoid, km."""
    return (
        _A_KM * np.radians(ring[:, 0]),
        _A_KM * _authalic_q(np.sin(np.radians(ring[:, 1]))) / 2.0,
    )


def _latitude_of(y: float) -> float:
    """Latitude, degrees, of an equal-area northing: the inverse of :func:`_equal_area_xy`."""
    q = 2.0 * y / _A_KM
    low, high = -1.0, 1.0
    for _ in range(60):  # q rises with sin(latitude); bisection to machine precision
        middle = (low + high) / 2.0
        if float(_authalic_q(middle)) < q:
            low = middle
        else:
            high = middle
    return math.degrees(math.asin((low + high) / 2.0))


def _ring_area_and_moment(ring: Ring) -> Tuple[float, float, float]:
    """Signed area (km2) and its first moments about the ring's first point (km3)."""
    x, y = _equal_area_xy(ring)
    x0, y0 = float(x[0]), float(y[0])
    x, y = x - x0, y - y0
    cross = x[:-1] * y[1:] - x[1:] * y[:-1]
    area = float(cross.sum()) / 2.0
    return (
        area,
        float((cross * (x[:-1] + x[1:])).sum()) / 6.0 + area * x0,
        float((cross * (y[:-1] + y[1:])).sum()) / 6.0 + area * y0,
    )


def _closed(ring: Any) -> Ring:
    points = np.asarray(ring, dtype=float)[:, :2]
    if points.ndim != 2 or len(points) < 3:
        raise ValueError("a polygon ring needs at least three points")
    if not np.array_equal(points[0], points[-1]):
        points = np.vstack([points, points[:1]])
    return points


def polygon_area_km2(polygons: Sequence[Sequence[Any]]) -> float:
    """Area on the ellipsoid of polygons given in longitude and latitude.

    Parameters
    ----------
    polygons : sequence of polygons
        Each polygon a sequence of rings, the outline first and holes after; each ring a
        sequence of ``(longitude, latitude)`` in degrees. Holes are subtracted.

    Returns
    -------
    float
        Square kilometres. Edges are taken as straight in an equal-area projection, which
        is exact enough for the short edges of a raster-derived outline.

    Raises
    ------
    ValueError
        A ring has fewer than three points.
    """
    total = 0.0
    for polygon in polygons:
        for i, ring in enumerate(polygon):
            area = abs(_ring_area_and_moment(_closed(ring))[0])
            total += area if i == 0 else -area
    return total


def _centroid(polygons: List[Polygon]) -> Tuple[float, float]:
    """Latitude and longitude of the area's centroid, taken in the equal-area projection."""
    area = x_moment = y_moment = 0.0
    for polygon in polygons:
        for i, ring in enumerate(polygon):
            a, mx, my = _ring_area_and_moment(ring)
            sign = (1.0 if a >= 0 else -1.0) * (1.0 if i == 0 else -1.0)
            area += sign * a
            x_moment += sign * mx
            y_moment += sign * my
    return (_latitude_of(y_moment / area), math.degrees(x_moment / area / _A_KM))


def archive_name(station: str) -> str:
    """The archive that holds a station's polygon, ``MDA_ADP_<nn>.zip``.

    Raises
    ------
    ValueError
        Not a Water Survey of Canada station number.
    """
    code = str(station).strip().upper()
    if not is_wsc_station(code):
        raise ValueError(f"{station!r} is not a Water Survey of Canada station number")
    return f"MDA_ADP_{code[:2]}.zip"


def _feature_lines(path: Path) -> Iterator[str]:
    """The basin file's lines, from a ``.geojson`` or from the archive that holds one."""
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if "DrainageBasin" in n]
            if len(names) != 1:
                raise ValueError(f"{path.name}: expected one DrainageBasin file, found {names}")
            with archive.open(names[0]) as raw:
                yield from io.TextIOWrapper(raw, encoding="utf-8")
    else:
        with open(path, encoding="utf-8") as text:
            yield from text


def _basin_from_feature(feature: Dict[str, Any], gross: Optional[float]) -> Basin:
    properties, geometry = feature["properties"], feature["geometry"]
    kind = geometry["type"]
    if kind == "Polygon":
        raw = [geometry["coordinates"]]
    elif kind == "MultiPolygon":
        raw = geometry["coordinates"]
    else:
        raise ValueError(f"{properties.get('StationNum')}: geometry is {kind}, not a polygon")
    polygons = [[_closed(ring) for ring in polygon] for polygon in raw]
    published = properties.get("Area_km2")
    return Basin(
        station=str(properties["StationNum"]),
        name=str(properties.get("NameNom") or ""),
        polygons=polygons,
        area_km2=polygon_area_km2(polygons),
        published_area_km2=None if published is None else float(published),
        hydat_gross_km2=gross,
        centroid=_centroid(polygons),
        remark=str(properties.get("Remark") or ""),
        version=str(properties.get("Version") or ""),
    )


def _hydat_gross(station: str) -> Optional[float]:
    listed = load_stations()
    if station not in listed.index:
        return None
    value = float(
        listed["drainage_area_gross_km2"].to_numpy(dtype=float)[listed.index.get_loc(station)]
    )
    return value if math.isfinite(value) else None


def read_basins(
    path: Union[str, Path], stations: Optional[Iterable[str]] = None
) -> Dict[str, Basin]:
    """Read basins from one of ECCC's files.

    The files hold one station per line, so a line is parsed only when it is wanted: an
    archive of several gigabytes is read without holding it in memory.

    Parameters
    ----------
    path : path
        A ``..._DrainageBasin_BassinDeDrainage.geojson`` file, or the ``MDA_ADP_<nn>.zip``
        that holds one.
    stations : iterable of str, optional
        Station numbers to read; default every station in the file.

    Returns
    -------
    dict of str to Basin
        By station number; a station not in the file is absent.

    Raises
    ------
    FileNotFoundError
        No such file.
    ValueError
        The archive does not hold exactly one basin file, or a geometry is not a polygon.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    wanted = None if stations is None else {str(s).strip().upper() for s in stations}
    found: Dict[str, Basin] = {}
    for line in _feature_lines(path):
        text = line.strip().rstrip(",")
        if not text.startswith("{") or '"Feature"' not in text[:40]:
            continue
        if wanted is not None and not any(f'"{s}"' in text[:120] for s in wanted):
            continue
        feature = json.loads(text)
        station = str(feature["properties"]["StationNum"])
        if wanted is None or station in wanted:
            found[station] = _basin_from_feature(feature, _hydat_gross(station))
            if wanted is not None and len(found) == len(wanted):
                break
    return found


def _download(name: str, target: Path) -> None:
    from .waterdata import request  # the shared retry policy; never the USGS key

    logger.info("Downloading %s (ECCC basin polygons)", name)
    response = request(f"{BASIN_POLYGONS_URL}/{name}", None, _DOWNLOAD_TIMEOUT, send_api_key=False)
    partial = target.with_suffix(".part")
    partial.write_bytes(response.content)
    partial.replace(target)


def basin(
    station: str,
    directory: Union[str, Path],
    *,
    fetch: bool = False,
    tolerance_percent: float = AREA_TOLERANCE_PERCENT,
    allow_area_mismatch: bool = False,
) -> Basin:
    """A station's drainage basin from ECCC's polygons.

    Parameters
    ----------
    station : str
        Water Survey of Canada station number.
    directory : path
        Where the archives are kept: ``MDA_ADP_<nn>.zip`` as ECCC names them.
    fetch : bool, default False
        Download the station's archive into ``directory`` when it is not there (4 MB to
        340 MB, once per major drainage area). Without it a missing archive is an error.
    tolerance_percent : float, default 5
        Largest difference between the polygon's area and HYDAT's gross drainage area.
    allow_area_mismatch : bool, default False
        Return the basin whatever the difference; ``area_difference_percent`` reports it.

    Returns
    -------
    Basin

    Raises
    ------
    ValueError
        Not a Water Survey of Canada number.
    FileNotFoundError
        The archive is not in ``directory`` and ``fetch`` is false.
    LookupError
        ECCC's file has no polygon for the station (about 440 stations have none: canals,
        deltas, stations that predate a dam).
    BasinAreaMismatch
        The areas differ by more than ``tolerance_percent`` and it was not allowed.
    requests.RequestException
        The download failed.
    """
    code = str(station).strip().upper()
    path = Path(directory) / archive_name(code)
    if not path.exists():
        if not fetch:
            raise FileNotFoundError(
                f"{path} not found; download it from {BASIN_POLYGONS_URL}/{path.name} "
                "or pass fetch=True"
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        _download(path.name, path)
    found = read_basins(path, [code])
    if code not in found:
        raise LookupError(f"ECCC's basin polygons ({path.name}) have none for {code}")
    result = found[code]
    difference = result.area_difference_percent
    if difference is not None and abs(difference) > tolerance_percent and not allow_area_mismatch:
        raise BasinAreaMismatch(
            f"{code}: polygon {result.area_km2:.1f} km2, HYDAT gross "
            f"{result.hydat_gross_km2:.1f} km2 ({difference:+.1f} percent); pass "
            "allow_area_mismatch=True to take the polygon anyway"
        )
    return result


def class_areas(
    basin: Basin, raster: Union[str, Path] = LAND_COVER_2020_URL, *, band: int = 1
) -> Dict[int, float]:
    """Area of each class of a categorical grid inside a basin.

    Counts the grid's cells whose centers fall in the polygon, by class, and gives each
    class its share of the polygon's own area (:attr:`Basin.area_km2`). Shares, not cell
    counts times cell size: a national grid's projection need not keep area (Canada's
    Lambert conformal grid overstates it by 5 percent in southern Ontario).

    Only the basin's window of the file is read, so a remote cloud-optimized file costs a
    few requests. Needs ``rasterio`` (``pip install flowfreq[basins]``).

    Parameters
    ----------
    basin : Basin
        From :func:`basin` or :func:`read_basins`.
    raster : str or path, default :data:`LAND_COVER_2020_URL`
        A categorical GeoTIFF, local or ``https://``. The default is Natural Resources
        Canada's 2020 land cover; :data:`LAND_COVER_2020_CLASSES` names its classes.
    band : int, default 1

    Returns
    -------
    dict of int to float
        Square kilometres by class value, classes in ascending order; they sum to the
        polygon's area. The grid's no-data cells are left out before the shares are taken.

    Raises
    ------
    ImportError
        ``rasterio`` is not installed.
    ValueError
        The grid is not of an integer type, or no cell of it falls in the basin.
    """
    try:
        import rasterio
        from rasterio.mask import mask
        from rasterio.warp import transform_geom
    except ImportError as exc:
        raise ImportError("class_areas needs rasterio: pip install 'flowfreq[basins]'") from exc

    geometry = {
        "type": "MultiPolygon",
        "coordinates": [[ring.tolist() for ring in polygon] for polygon in basin.polygons],
    }
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="3"):
        with rasterio.open(str(raster)) as source:
            if not np.issubdtype(np.dtype(source.dtypes[band - 1]), np.integer):
                raise ValueError(f"{raster}: band {band} is {source.dtypes[band - 1]}, not classes")
            shape = transform_geom(_BASIN_CRS, source.crs, geometry)
            try:
                cells, _ = mask(source, [shape], crop=True, filled=False, indexes=band)
            except ValueError as exc:  # rasterio: the shape does not overlap the grid
                raise ValueError(f"{basin.station}: the basin is outside {raster}") from exc
    inside = np.ma.compressed(cells)
    if inside.size == 0:
        raise ValueError(f"{basin.station}: no cell of {raster} falls in the basin")
    values, counts = np.unique(inside, return_counts=True)
    per_cell = basin.area_km2 / float(counts.sum())
    return {int(v): float(c) * per_cell for v, c in zip(values, counts)}


@dataclass(frozen=True)
class BasinElevation:
    """Elevation of the cells inside a basin, in the grid's units (metres for MRDEM).

    ``cell_size`` is the spacing of the cells read, in the grid's units: the grid's own, or
    a multiple of it where a large basin was read coarser. ``source`` names the grid.
    """

    station: str
    median: float
    mean: float
    minimum: float
    maximum: float
    n_cells: int
    cell_size: float
    source: str


def elevation(
    basin: Basin,
    raster: Union[str, Path] = ELEVATION_URL,
    *,
    band: int = 1,
    max_cells: int = MAX_ELEVATION_CELLS,
) -> BasinElevation:
    """Median and mean elevation of a basin from an elevation grid.

    Reads the cells whose centers fall in the polygon. A basin with more cells than
    ``max_cells`` is read every second, third, ... cell in each direction, enough to stay
    under the limit; the statistics of a basin that large do not depend on it.

    The statistics are over cells, unweighted. On a conformal grid a cell's true area
    varies with latitude, by under 1 percent across a basin 100 km from north to south.

    Needs ``rasterio`` (``pip install flowfreq[basins]``).

    Parameters
    ----------
    basin : Basin
        From :func:`basin` or :func:`read_basins`.
    raster : str or path, default :data:`ELEVATION_URL`
        An elevation GeoTIFF, local or ``https://``. The default is Natural Resources
        Canada's MRDEM-30 terrain model (metres, CGVD2013).
    band : int, default 1
    max_cells : int, default :data:`MAX_ELEVATION_CELLS`

    Returns
    -------
    BasinElevation

    Raises
    ------
    ImportError
        ``rasterio`` is not installed.
    ValueError
        The basin is outside the grid, or every cell in it is no-data.
    """
    try:
        import rasterio
        from rasterio.errors import WindowError
        from rasterio.features import geometry_mask
        from rasterio.warp import transform_geom
        from rasterio.windows import Window, from_bounds
    except ImportError as exc:
        raise ImportError("elevation needs rasterio: pip install 'flowfreq[basins]'") from exc

    geometry = {
        "type": "MultiPolygon",
        "coordinates": [[ring.tolist() for ring in polygon] for polygon in basin.polygons],
    }
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="3"):
        with rasterio.open(str(raster)) as source:
            shape = transform_geom(_BASIN_CRS, source.crs, geometry)
            xs = [x for polygon in shape["coordinates"] for ring in polygon for x, _ in ring]
            ys = [y for polygon in shape["coordinates"] for ring in polygon for _, y in ring]
            window = from_bounds(min(xs), min(ys), max(xs), max(ys), source.transform)
            window = window.round_offsets().round_lengths()
            try:
                window = window.intersection(Window(0, 0, source.width, source.height))
            except WindowError as exc:
                raise ValueError(f"{basin.station}: the basin is outside {raster}") from exc
            if window.width < 1 or window.height < 1:
                raise ValueError(f"{basin.station}: the basin is outside {raster}")
            step = max(1, math.ceil(math.sqrt(window.width * window.height / max_cells)))
            rows = max(1, int(window.height // step))
            columns = max(1, int(window.width // step))
            cells = source.read(band, window=window, out_shape=(rows, columns), masked=True)
            base = source.window_transform(window)
            sx, sy = window.width / columns, window.height / rows
            # The window's transform with cells sx by sy times larger; written out because
            # the operator for composing transforms differs between versions of affine.
            transform = rasterio.Affine(
                base.a * sx, base.b * sy, base.c, base.d * sx, base.e * sy, base.f
            )
            cell_size = abs(source.res[0]) * window.width / columns
    outside = geometry_mask([shape], out_shape=(rows, columns), transform=transform)
    values = np.ma.compressed(np.ma.masked_array(cells, mask=np.ma.getmaskarray(cells) | outside))
    values = values[np.isfinite(values)]
    if values.size == 0:
        raise ValueError(f"{basin.station}: no cell of {raster} with a value falls in the basin")
    return BasinElevation(
        station=basin.station,
        median=float(np.median(values)),
        mean=float(values.mean()),
        minimum=float(values.min()),
        maximum=float(values.max()),
        n_cells=int(values.size),
        cell_size=float(cell_size),
        source=str(raster),
    )


def mean_annual_precipitation(basin: Basin, raster: Union[str, Path], *, band: int = 1) -> float:
    """Mean annual precipitation over a basin, in the grid's units (mm for ClimateNA).

    The mean of the cells whose centers fall in the polygon. British Columbia's flood
    bulletin used ClimateNA's 1961-1990 normal this way: the basin means of AdaptWest's
    1 km grid reproduce its five printed values within 1.3 percent (the 1981-2010 normal
    is 2 to 7 percent lower).

    Needs ``rasterio`` (``pip install flowfreq[basins]``).

    Parameters
    ----------
    basin : Basin
    raster : str or path
        A precipitation GeoTIFF: ``MAP_FILE`` from the archive at
        :data:`CLIMATENA_NORMALS_URL`. There is no default; the archive is 1.1 GB and is
        not read from the server.
    band : int, default 1

    Returns
    -------
    float

    Raises
    ------
    ImportError
        ``rasterio`` is not installed.
    ValueError
        The basin is outside the grid, has no cell with a value, or has a negative one.
    """
    cells = elevation(basin, raster, band=band)
    if cells.minimum < 0.0:
        raise ValueError(
            f"{basin.station}: {raster} has negative values in the basin; "
            "it is not a precipitation grid"
        )
    return cells.mean


def _inside(rings: Sequence[np.ndarray], points: np.ndarray) -> np.ndarray:
    """Which points fall in a polygon given as rings (even-odd, so holes are outside)."""
    from matplotlib.path import Path as _Outline

    inside = np.zeros(len(points), dtype=bool)
    for ring in rings:
        inside ^= _Outline(np.asarray(ring, dtype=float)[:, :2]).contains_points(points)
    return inside


def zone_shares(
    basin: Basin,
    zones: Union[str, Path],
    field: str,
    *,
    n_points: int = 40_000,
) -> Dict[str, float]:
    """The share of a basin's area in each zone of a polygon layer.

    The basin is sampled on a regular grid of points, equally spaced in an equal-area
    sense (longitude, and the sine of latitude), and each point is given the zone whose
    polygon holds it. With the default about 40,000 points fall in the basin's bounding
    box, so a share is good to about one percent of the basin.

    Parameters
    ----------
    basin : Basin
    zones : str or path
        A GeoJSON file of polygons in longitude and latitude, as the ecoprovinces at
        :data:`ECOPROVINCES_URL`.
    field : str
        The property that names a feature's zone, as ``"ECOPROVINCE_ID"``.
    n_points : int, default 40000
        Sample points in the basin's bounding box.

    Returns
    -------
    dict
        Zone to share of the basin, largest first. A number is written as its shortest
        form (``"13.2"``). The shares sum to less than 1 where part of the basin is in no
        zone (the sea, or another country).

    Raises
    ------
    ValueError
        No feature carries ``field``, or no sample point falls in the basin.
    """
    with open(zones, encoding="utf-8") as handle:
        features = json.load(handle)["features"]
    if not any(field in (feature.get("properties") or {}) for feature in features):
        raise ValueError(f"{zones}: no feature has a {field!r} property")

    rings = [ring for polygon in basin.polygons for ring in polygon]
    lon = np.concatenate([np.asarray(ring)[:, 0] for ring in rings])
    lat = np.concatenate([np.asarray(ring)[:, 1] for ring in rings])
    side = max(2, int(math.sqrt(n_points)))
    xs = np.linspace(lon.min(), lon.max(), side + 1)[:-1] + (lon.max() - lon.min()) / (2 * side)
    sines = np.sin(np.radians([lat.min(), lat.max()]))
    ys = np.linspace(sines[0], sines[1], side + 1)[:-1] + (sines[1] - sines[0]) / (2 * side)
    grid_x, grid_y = np.meshgrid(xs, np.degrees(np.arcsin(ys)))
    points = np.column_stack([grid_x.ravel(), grid_y.ravel()])
    in_basin = np.zeros(len(points), dtype=bool)
    for polygon in basin.polygons:
        in_basin |= _inside(polygon, points)
    points = points[in_basin]
    if len(points) == 0:
        raise ValueError(f"{basin.station}: no sample point falls in the basin")

    counts: Dict[str, int] = {}
    box = (points[:, 0].min(), points[:, 1].min(), points[:, 0].max(), points[:, 1].max())
    for feature in features:
        value = (feature.get("properties") or {}).get(field)
        geometry = feature.get("geometry") or {}
        if value is None or geometry.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        parts = geometry["coordinates"]
        if geometry["type"] == "Polygon":
            parts = [parts]
        found = 0
        for part in parts:
            outer = np.asarray(part[0], dtype=float)
            if (
                outer[:, 0].max() < box[0]
                or outer[:, 0].min() > box[2]
                or outer[:, 1].max() < box[1]
                or outer[:, 1].min() > box[3]
            ):
                continue
            found += int(_inside(part, points).sum())
        if found:
            name = f"{round(value, 6):g}" if isinstance(value, float) else str(value)
            counts[name] = counts.get(name, 0) + found
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return {name: count / len(points) for name, count in ordered}
