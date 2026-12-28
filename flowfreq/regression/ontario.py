"""Ontario's Unified Ontario Flood Method (UOFM, 2016).

The Ontario Ministry of Transportation's regional regression method for flood flows at
ungauged sites, adopted in March 2016 (Errata Sheet DMM1997-3) in place of its Modified Index
Flood and Northern Ontario Hydrology methods. Developed by Sehgal (2016, University of
Toronto) from 43 stations in the Boreal Shield ecozone and 75 in the Mixed Wood Plains:

    ``Q_T = 10**x * A**a * LI**b * P**c``

with ``A`` the drainage area in km2, ``LI = 1 + WA / A`` the lake attenuation index (``WA``
the area of lakes and wetlands in km2), and ``P`` the mean annual precipitation in mm, for
return periods of 2, 10, 25, 50 and 100 years.

The range reported with each estimate is the method's own: the estimate times and divided by
``10 ** SE``, one standard error of the regression in log10 units (thesis Table 10). It is
not a 95 percent limit and not a prediction interval.

The region is the caller's to give, from the ecozone map (thesis Figure 1; MTO Design Charts).
The Hudson Plains ecozone has no equations. The method is for natural, rural streams; it is not
for regulated ones.

The printed values are in ``data/regression/canada/ON.json``; this library is separate from
the US state libraries, as :mod:`flowfreq.regression.newfoundland` is.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from flowfreq.peak_sources import CFS_PER_CMS
from flowfreq.regression.equations import OutOfRangeError

__all__ = ["REGIONS", "RETURN_PERIODS", "estimate", "lake_attenuation_index", "load_library"]

#: Boreal Shield and Mixed Wood Plains.
REGIONS = ("BS", "MWP")
RETURN_PERIODS = (2, 10, 25, 50, 100)

_ALIASES = {"BOREALSHIELD": "BS", "MIXEDWOODPLAINS": "MWP", "MIXEDWOODPLAIN": "MWP"}


@lru_cache(maxsize=1)
def _library() -> Dict[str, Any]:
    path = Path(str(resources.files("flowfreq") / "data" / "regression" / "canada" / "ON.json"))
    return dict(json.loads(path.read_text(encoding="utf-8")))


def load_library() -> Dict[str, Any]:
    """The coefficients, ranges and source as printed (a copy of ``ON.json``)."""
    return dict(json.loads(json.dumps(_library())))


def _region_code(region: str) -> str:
    text = "".join(ch for ch in str(region).upper() if ch.isalpha())
    code = _ALIASES.get(text, text)
    if code not in REGIONS:
        raise ValueError(
            f"region must be one of {REGIONS} (Boreal Shield, Mixed Wood Plains); got {region!r}"
        )
    return code


def lake_attenuation_index(drainage_area_km2: float, water_area_km2: float) -> float:
    """``LI = 1 + WA / A`` (thesis Equation 32): 1 with no lakes or wetlands, 2 if all water.

    Raises
    ------
    ValueError
        The drainage area is not positive, or the water area is negative or exceeds it.
    """
    area, water = float(drainage_area_km2), float(water_area_km2)
    if not (math.isfinite(area) and area > 0.0):
        raise ValueError(f"drainage area must be positive; got {drainage_area_km2!r}")
    if not (math.isfinite(water) and 0.0 <= water <= area):
        raise ValueError(
            f"the area of lakes and wetlands must be between 0 and the drainage area; "
            f"got {water_area_km2!r}"
        )
    return 1.0 + water / area


def estimate(
    region: str,
    drainage_area_km2: float,
    water_area_km2: float,
    precipitation_mm: float,
    *,
    return_periods: Optional[Sequence[int]] = None,
    allow_extrapolation: bool = False,
) -> pd.DataFrame:
    """Flood flows at an ungauged site by the Unified Ontario Flood Method.

    Parameters
    ----------
    region : str
        ``"BS"`` (Boreal Shield) or ``"MWP"`` (Mixed Wood Plains), or the name.
    drainage_area_km2 : float
        Drainage area in km2.
    water_area_km2 : float
        Area of lakes and wetlands in the basin, km2.
    precipitation_mm : float
        Mean annual precipitation in mm, from the method's isohyetal map.
    return_periods : sequence of int, optional
        Any of 2, 10, 25, 50, 100 years; all of them by default.
    allow_extrapolation : bool, default False
        Compute outside the ranges of the calibration stations (thesis Table 9) and say so
        in the notes.

    Returns
    -------
    pandas.DataFrame
        Columns ``return_period, aep, flow_cms, lower_cms, upper_cms, flow_cfs, se_log10``.
        ``lower_cms`` and ``upper_cms`` are the method's range, one standard error either
        side in log10 units. ``attrs`` holds ``region``, ``region_name``,
        ``lake_attenuation_index``, ``citation`` and ``notes``.

    Raises
    ------
    flowfreq.regression.equations.OutOfRangeError
        An input is outside the calibration range and ``allow_extrapolation`` is False.
    ValueError
        An unknown region or return period, or an input that is not physical.
    """
    code = _region_code(region)
    index = lake_attenuation_index(drainage_area_km2, water_area_km2)
    area, water = float(drainage_area_km2), float(water_area_km2)
    precipitation = float(precipitation_mm)
    if not (math.isfinite(precipitation) and precipitation > 0.0):
        raise ValueError(f"precipitation must be positive; got {precipitation_mm!r}")
    wanted = list(RETURN_PERIODS if return_periods is None else return_periods)
    for period in wanted:
        if period not in RETURN_PERIODS:
            raise ValueError(f"return period must be one of {RETURN_PERIODS}; got {period!r}")

    library = _library()
    spec = library["regions"][code]
    notes: List[str] = []
    for name, value in (("A", area), ("WA", water), ("P", precipitation)):
        low, high = spec["ranges"][name]["minimum"], spec["ranges"][name]["maximum"]
        if value < low or value > high:
            message = (
                f"{name} = {value:g} is outside the range of the calibration stations, "
                f"{low:g} to {high:g}"
            )
            if not allow_extrapolation:
                raise OutOfRangeError(message + "; pass allow_extrapolation=True to compute")
            notes.append(message + ": the estimate is an extrapolation")

    equations = {e["return_period"]: e for e in spec["equations"]}
    rows = []
    for period in wanted:
        e = equations[period]
        flow = 10.0 ** e["x"] * area ** e["a"] * index ** e["b"] * precipitation ** e["c"]
        spread = 10.0 ** e["se_log10"]
        rows.append(
            {
                "return_period": period,
                "aep": 1.0 / period,
                "flow_cms": flow,
                "lower_cms": flow / spread,
                "upper_cms": flow * spread,
                "flow_cfs": flow * CFS_PER_CMS,
                "se_log10": e["se_log10"],
            }
        )
    table = pd.DataFrame(rows)
    table.attrs.update(
        region=code,
        region_name=spec["name"],
        lake_attenuation_index=index,
        citation=library["source"]["citation"],
        notes=notes,
    )
    return table
