"""Compare a flood estimate with the largest recorded floods on similar-sized basins nearby.

The floods are Table 1 of Crippen and Bue (1977, *Maximum floodflows in the conterminous
United States*, USGS Water-Supply Paper 1887): 883 extreme floods through September 1974, in
basins under 10,000 square miles. The report suggests inspecting the table against the site of
interest (p. 4). :func:`check` does that and says when an estimate is above all of them.

It is a prompt to look again, never a correction. The floods have no probability, and the
distance and area limits are flowfreq's choice, not the report's.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Mapping, Optional

import numpy as np
import pandas as pd

from .aep import same_aep

DATA_PATH = Path(__file__).parent / "data" / "record_floods.csv"

SOURCE = "Crippen and Bue (1977), USGS Water-Supply Paper 1887, Table 1"

#: The commonest flood the check looks at. A record flood says nothing about a 10-year one.
MAX_AEP: float = 0.01

_EARTH_RADIUS_KM = 6371.0


@lru_cache(maxsize=1)
def _table() -> pd.DataFrame:
    text = {"site_no": str, "date": str, "footnote": str, "note": str}
    table = pd.read_csv(DATA_PATH, dtype=text)
    return table.fillna({name: "" for name in text})


def load_record_floods() -> pd.DataFrame:
    """The report's Table 1, one row per flood.

    Returns
    -------
    pandas.DataFrame
        ``id`` is the state and site number as printed ("TN 16"). ``site_no`` is empty for a
        miscellaneous site, which has no coordinates either. ``date`` is as precise as printed
        (``1897-03``). ``record_length`` is the printed letter: A, 50 years or more; B, 25-49;
        C, under 25; D, no continuous record. ``footnote`` 1: a greater flood is believed to
        have occurred, or the flood was not a natural event; 2: probably slightly regulated;
        3: some of the area probably does not contribute. ``note`` marks a misprint.
    """
    return _table().copy()


@dataclass(frozen=True)
class RecordFloodCheck:
    """What :func:`check` found.

    Attributes
    ----------
    compared : bool
        False when too few recorded floods are near enough and similar enough in area.
    record_flow_cfs : float or None
        The largest peak per square mile among ``sites``, times the site's area.
    largest : str or None
        The ``id`` of the flood that set it.
    ratios : dict
        Estimate / ``record_flow_cfs`` by AEP, for each AEP of 1 percent or rarer.
    cautions : list of str
        One when any ratio is above 1, or when nothing could be compared.
    sites : pandas.DataFrame
        The floods compared, nearest first, with ``distance_km``.
    """

    compared: bool
    record_flow_cfs: Optional[float]
    largest: Optional[str]
    ratios: Dict[float, float] = field(default_factory=dict)
    cautions: List[str] = field(default_factory=list)
    sites: pd.DataFrame = field(default_factory=pd.DataFrame)


def _distance_km(table: pd.DataFrame, latitude: float, longitude: float) -> pd.Series:
    lat, lon = np.radians(table["latitude"]), np.radians(table["longitude"])
    here_lat, here_lon = math.radians(latitude), math.radians(longitude)
    a = (
        np.sin((lat - here_lat) / 2) ** 2
        + np.cos(lat) * math.cos(here_lat) * np.sin((lon - here_lon) / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def _percent(aep: float) -> str:
    return f"{100 * aep:g} percent"


def check(
    estimates: Mapping[float, float],
    latitude: float,
    longitude: float,
    drainage_area_sqmi: float,
    *,
    radius_km: float = 400.0,
    area_factor: float = 3.0,
    min_sites: int = 3,
    table: Optional[pd.DataFrame] = None,
) -> RecordFloodCheck:
    """Compare flood estimates with the largest recorded floods nearby.

    Parameters
    ----------
    estimates : mapping of float to float
        Flow in ft3/s by AEP. Only AEPs of 1 percent or rarer are compared.
    latitude, longitude : float
        The site, in decimal degrees.
    drainage_area_sqmi : float
        The site's drainage area.
    radius_km : float
        How far away a recorded flood may be.
    area_factor : float
        A basin counts when its area is between the site's divided by this and times this.
    min_sites : int
        Fewer recorded floods than this and nothing is compared.
    table : pandas.DataFrame, optional
        Other floods, in :func:`load_record_floods`'s columns.

    Returns
    -------
    RecordFloodCheck

    Raises
    ------
    ValueError
        On an estimate, AEP, location, area or limit that cannot be one, or when no
        estimate is at 1 percent AEP or rarer.

    Notes
    -----
    Peak per square mile falls as basins grow, so a larger comparison basin understates the
    record for a smaller site, and a smaller one overstates it. ``area_factor`` bounds that.
    The site's own flood is included when it is in the table.
    """
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError(f"not a location: latitude {latitude}, longitude {longitude}")
    if not (math.isfinite(drainage_area_sqmi) and drainage_area_sqmi > 0):
        raise ValueError(f"drainage_area_sqmi must be positive, got {drainage_area_sqmi}")
    if not radius_km > 0 or not area_factor >= 1 or min_sites < 1:
        raise ValueError("radius_km must be positive, area_factor and min_sites at least 1")
    for aep, flow in estimates.items():
        if not 0 < aep < 1:
            raise ValueError(f"AEP must be between 0 and 1, got {aep}")
        if not (math.isfinite(flow) and flow > 0):
            raise ValueError(f"the estimate at AEP {aep} must be a positive flow, got {flow}")
    rare = {
        float(aep): float(flow)
        for aep, flow in sorted(estimates.items(), reverse=True)
        if aep <= MAX_AEP or same_aep(aep, MAX_AEP)
    }
    if not rare:
        raise ValueError("no estimate at 1 percent AEP or rarer to compare")

    floods = _table() if table is None else table
    floods = floods[floods["latitude"].notna() & floods["longitude"].notna()]
    floods = floods.assign(distance_km=_distance_km(floods, latitude, longitude))
    area = floods["drainage_area_sqmi"]
    near = floods[
        (floods["distance_km"] <= radius_km)
        & (area >= drainage_area_sqmi / area_factor)
        & (area <= drainage_area_sqmi * area_factor)
    ].sort_values("distance_km")
    # The Elk River's 1941 flood is printed under both Missouri and Oklahoma.
    near = near[(near["site_no"] == "") | ~near.duplicated("site_no")]
    if len(near) < min_sites:
        found = f"{len(near)} recorded flood{'' if len(near) == 1 else 's'}"
        return RecordFloodCheck(
            compared=False,
            record_flow_cfs=None,
            largest=None,
            cautions=[
                f"not compared with recorded floods: {found} within {radius_km:g} km on basins "
                f"within a factor of {area_factor:g} in area, and {min_sites} are needed "
                f"({SOURCE})"
            ],
            sites=near,
        )

    per_square_mile = near["peak_cfs"] / near["drainage_area_sqmi"]
    top = near.iloc[int(per_square_mile.to_numpy().argmax())]
    record = float(per_square_mile.max()) * drainage_area_sqmi
    ratios = {aep: flow / record for aep, flow in rare.items()}
    above = [aep for aep, ratio in ratios.items() if ratio > 1]
    cautions = []
    if above:
        which = ", ".join(_percent(aep) for aep in above)
        cautions.append(
            f"the estimate at {which} AEP is above the largest recorded flood nearby, "
            f"{record:,.0f} ft3/s scaled by area from {top['site_name']} ({top['date']}), of "
            f"{len(near)} compared. The record ends in 1974 and has no probabilities ({SOURCE})"
        )
    return RecordFloodCheck(True, record, str(top["id"]), ratios, cautions, near)


__all__ = ["MAX_AEP", "SOURCE", "RecordFloodCheck", "check", "load_record_floods"]
