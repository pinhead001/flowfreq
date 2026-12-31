"""Basins made by hand, for the tests of :mod:`flowfreq.wsc_basins`."""

from __future__ import annotations

import numpy as np

from flowfreq import wsc_basins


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
