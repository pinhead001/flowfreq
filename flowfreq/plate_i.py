"""Bulletin 17B Plate I generalized skew, where USGS practice still applies it.

No B-WLS/B-GLS regional skew study covers Montana, North Dakota, South Dakota or
Wyoming. The current USGS methods for streamgages there (Siefken and others, 2025,
SIR 2025-5019, pp. 9-10; for Montana also Sando and McCarthy, 2018, SIR 2018-5046)
weight the station skew with the Bulletin 17B Plate I generalized skew, standard error
0.55. In western Montana that includes the Columbia basin, which the Pacific Northwest
study (SIR 2016-5083 app. B) covers: USGS Montana has not adopted it, and neither does
this module. Bulletin 17C (p. 31) does not recommend Plate I; every result says so.

A value comes from, in order:

1. the generalized skew USGS tabulated for the gage (``plate_i_gages.csv``: the
   SIR 2025-5019 and SIR 2018-5046 data releases); then
2. Plate I at the site's location, read from the raster USGS PeakFQ ships
   (``plate_i_grid.json`` / ``plate_i_grid.csv.gz``), the cell containing the point,
   as PeakFQ's own ``raster::extract`` does.

Both are rebuilt by ``tools/build_plate_i_skew.py``. Only :data:`PLATE_I_STATES` use
this; elsewhere Plate I is never a fallback (see :mod:`flowfreq.regional_skew`).
"""

from __future__ import annotations

import csv
import gzip
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DATA = Path(__file__).parent / "data"
GAGES_TABLE = DATA / "plate_i_gages.csv"
GRID_META = DATA / "plate_i_grid.json"
GRID_VALUES = DATA / "plate_i_grid.csv.gz"

#: States whose regional skew is Bulletin 17B Plate I, per current USGS practice.
PLATE_I_STATES = frozenset({"MT", "ND", "SD", "WY"})

#: Standard error of the Plate I generalized skew (SIR 2025-5019 pp. 9-10; Bulletin 17B).
PLATE_I_SE = 0.55
PLATE_I_MSE = 0.3025  # PLATE_I_SE squared

SKEW_REGION = "Bulletin 17B Plate I"

#: ESRI:102039, USA Contiguous Albers Equal Area Conic (USGS version), on GRS 1980.
ALBERS: Dict[str, float] = {
    "a": 6378137.0,
    "inverse_flattening": 298.257222101,
    "lat_origin": 23.0,
    "lon_origin": -96.0,
    "standard_parallel_1": 29.5,
    "standard_parallel_2": 45.5,
}

ADVISORY = (
    "BULLETIN 17B PLATE I: no B-WLS/B-GLS regional skew study covers {state}, and USGS "
    "practice there (SIR 2025-5019 pp. 9-10{also}) weights with the Plate I generalized "
    "skew, SE 0.55. Bulletin 17C p. 31 does not recommend Plate I; it is used here "
    "because USGS still does."
)

PLATE_I_CITATION = (
    "Interagency Advisory Committee on Water Data, 1982, Guidelines for determining flood "
    "flow frequency: Bulletin 17B, Plate I, https://water.usgs.gov/osw/bulletin17b/"
    "dl_flow.pdf; as gridded in USGS PeakFQ (peakfq R package, inst/extdata/skew_tif/"
    "b17b_skew.tif, https://code.usgs.gov/water/peakfqr); SE 0.55 per Siefken and others, "
    "2025, SIR 2025-5019 pp. 9-10, https://doi.org/10.3133/sir20255019"
)


#: Full citations for ``plate_i_gages.csv``'s ``source`` column.
SOURCES: Dict[str, str] = {
    "SIR 2025-5019": (
        "Siefken, S.A., Williams-Sether, T., Barth, N.A., Chase, K.J., and Cedar Face, M.A., "
        "2025, Methods for peak-flow frequency analysis for streamgages in or near Montana, "
        "North Dakota, South Dakota, and Wyoming: U.S. Geological Survey Scientific "
        "Investigations Report 2025-5019, https://doi.org/10.3133/sir20255019; data release "
        "https://doi.org/10.5066/P1WHRK8H"
    ),
    "SIR 2018-5046": (
        "Sando, S.K., and McCarthy, P.M., 2018, Methods for peak-flow frequency analysis and "
        "reporting for streamgages in or near Montana based on data through water year 2015: "
        "U.S. Geological Survey Scientific Investigations Report 2018-5046, "
        "https://doi.org/10.3133/sir20185046; data release (McCarthy, Sando and Chase, 2018, "
        "ver. 1.1) https://doi.org/10.5066/F7C827GQ"
    ),
}


class PlateIUnavailable(LookupError):
    """No Plate I value for the site: outside the grid, or no location given."""


def _q(sin_phi: float, e: float) -> float:
    es = e * sin_phi
    return (1 - e * e) * (sin_phi / (1 - es * es) - (1 / (2 * e)) * math.log((1 - es) / (1 + es)))


def _m(phi: float, e: float) -> float:
    s = math.sin(phi)
    return math.cos(phi) / math.sqrt(1 - (e * s) ** 2)


def albers_xy(lat: float, lon: float) -> Tuple[float, float]:
    """Project NAD83/WGS84 degrees to :data:`ALBERS` metres (Snyder, 1987, eqs. 14-1 to 14-6).

    Parameters
    ----------
    lat, lon : float
        Decimal degrees. WGS84 and NAD83 differ by about a metre here, far below the
        4 km grid cell.

    Returns
    -------
    (float, float)
        Easting and northing, metres.
    """
    p = ALBERS
    f = 1 / p["inverse_flattening"]
    e = math.sqrt(2 * f - f * f)
    phi0, phi1, phi2 = (
        math.radians(p[k]) for k in ("lat_origin", "standard_parallel_1", "standard_parallel_2")
    )
    m1, m2 = _m(phi1, e), _m(phi2, e)
    q0, q1, q2 = (_q(math.sin(x), e) for x in (phi0, phi1, phi2))
    n = (m1 * m1 - m2 * m2) / (q2 - q1)
    c = m1 * m1 + n * q1
    rho0 = p["a"] * math.sqrt(c - n * q0) / n
    rho = p["a"] * math.sqrt(c - n * _q(math.sin(math.radians(lat)), e)) / n
    theta = n * math.radians(lon - p["lon_origin"])
    return rho * math.sin(theta), rho0 - rho * math.cos(theta)


@lru_cache(maxsize=1)
def _grid() -> Tuple[Dict[str, float], List[List[Optional[float]]]]:
    meta = json.loads(GRID_META.read_text(encoding="utf-8"))
    with gzip.open(GRID_VALUES, "rt", encoding="ascii") as f:
        cells = [[float(v) if v else None for v in line.rstrip("\n").split(",")] for line in f]
    if len(cells) != meta["rows"] or any(len(r) != meta["cols"] for r in cells):
        raise ValueError("plate_i_grid.csv.gz does not match plate_i_grid.json's shape")
    return meta, cells


@lru_cache(maxsize=1)
def _gages() -> Dict[str, Dict[str, str]]:
    with open(GAGES_TABLE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = {r["site_no"]: r for r in rows}
    if len(out) != len(rows):
        raise ValueError("plate_i_gages.csv repeats a site_no")
    unknown = {r["source"] for r in rows} - set(SOURCES)
    if unknown:
        raise ValueError(f"plate_i_gages.csv cites unknown source(s) {sorted(unknown)}")
    return out


def skew_at(lat: float, lon: float) -> float:
    """Plate I generalized skew at a point: the grid cell containing it.

    Parameters
    ----------
    lat, lon : float
        Decimal degrees.

    Returns
    -------
    float

    Raises
    ------
    PlateIUnavailable
        The point is outside the packaged window or in a no-data cell.
    """
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise PlateIUnavailable(f"non-finite location ({lat}, {lon})")
    meta, cells = _grid()
    x, y = albers_xy(lat, lon)
    col = math.floor((x - meta["x_west"]) / meta["cell_m"])
    row = math.floor((meta["y_north"] - y) / meta["cell_m"])
    if not (0 <= row < meta["rows"] and 0 <= col < meta["cols"]):
        raise PlateIUnavailable(f"({lat}, {lon}) is outside the packaged Plate I window")
    value = cells[row][col]
    if value is None:
        raise PlateIUnavailable(f"Plate I has no value at ({lat}, {lon})")
    return value


def tabulated(site_no: str) -> Optional[Dict[str, str]]:
    """The row of ``plate_i_gages.csv`` for a gage, or None.

    Parameters
    ----------
    site_no : str
        USGS site number (the first 8 digits are matched for longer numbers too).

    Returns
    -------
    dict or None
        ``site_no``, ``state``, ``generalized_skew``, ``source`` (a key of
        :data:`SOURCES`), ``table``.
    """
    site = str(site_no).strip()
    return _gages().get(site) or (_gages().get(site[:8]) if len(site) > 8 else None)


def lookup(
    state: str,
    *,
    site_no: Optional[str] = None,
    point: Optional[Tuple[float, float]] = None,
) -> Tuple[float, str, str]:
    """The Plate I generalized skew for a site, with its citation and table.

    Parameters
    ----------
    state : str
        Postal code; must be in :data:`PLATE_I_STATES`.
    site_no : str, optional
        A gage USGS tabulated takes its tabulated value.
    point : (float, float), optional
        ``(lat, lon)``, for every other site.

    Returns
    -------
    (float, str, str)
        Skew, citation and table (where the value was read).

    Raises
    ------
    PlateIUnavailable
        Not tabulated and no usable ``point``.
    """
    st = state.upper()
    if st not in PLATE_I_STATES:
        raise ValueError(f"{st} is not a Plate I state ({', '.join(sorted(PLATE_I_STATES))})")
    row = tabulated(site_no) if site_no else None
    if row is not None and row["state"] == st:
        return float(row["generalized_skew"]), SOURCES[row["source"]], row["table"]
    if point is None:
        raise PlateIUnavailable(
            f"The {st} regional skew is Bulletin 17B Plate I, which varies by location: "
            "give the site's coordinates (regional_skew_at, or regional_skew_for_site)."
        )
    lat, lon = point
    value = skew_at(float(lat), float(lon))
    return value, PLATE_I_CITATION, f"Plate I grid cell at ({float(lat):.5f}, {float(lon):.5f})"


def advisory(state: str) -> str:
    """The advisory every Plate I result carries."""
    st = state.upper()
    return ADVISORY.format(state=st, also="; SIR 2018-5046" if st == "MT" else "")
