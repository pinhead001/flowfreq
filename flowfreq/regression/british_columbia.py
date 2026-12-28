"""British Columbia's regional regression equations (Extreme Flood Project, 2020).

The province's Bulletin 2020-1-RFFA fits, for eight ecozones and ecoprovinces,

    ``Q = 10**A * Area**B * MAP**C * MedianZ**D``

with ``Area`` the basin area in km2, ``MAP`` the mean annual precipitation in mm and
``MedianZ`` the median basin elevation in m, for the 10-, 100- and 200-year floods.

**These are N-day mean peak flows (1, 3, 5 or 10 days), not instantaneous peaks.** The 1-day
value is the annual maximum daily mean flow; the bulletin leaves the step to an instantaneous
peak to the user (its section 3). The frame says so in its ``flow_kind`` attribute.

The bulletin gives no confidence limits for these equations and recommends they be explored;
none are reported here. Each row carries the equation's mean absolute error in log10 units,
which the bulletin reads as a typical error of about ``10**MAE - 1`` of the estimate.

The region is the caller's to give (Statistics Canada's 2017 Ecological Land Classification;
the bulletin's Figure 2-15). Ecozones 4, 9 and 11 (the northeast) have no equations. The
bulletin warns the equations are likely to be inappropriate for a basin with significant
lakes, glaciers, urban area or regulation, and says to use several regional methods together.

The printed values are in ``data/regression/canada/BC.json``.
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

__all__ = [
    "DURATIONS",
    "REGIONS",
    "RETURN_PERIODS",
    "estimate",
    "load_library",
    "scaling_exponent",
]

REGIONS = ("12", "13.1", "13.2", "13.3", "14.1", "14.2", "14.3", "14.4")
RETURN_PERIODS = (10, 100, 200)
#: Days over which the peak flow is averaged.
DURATIONS = (1, 3, 5, 10)

_CAUTION = (
    "likely to be inappropriate for a basin with significant lakes, glaciers, urban area or "
    "regulation; the source gives no confidence limits and says to compare several methods"
)


@lru_cache(maxsize=1)
def _library() -> Dict[str, Any]:
    path = Path(str(resources.files("flowfreq") / "data" / "regression" / "canada" / "BC.json"))
    return dict(json.loads(path.read_text(encoding="utf-8")))


def load_library() -> Dict[str, Any]:
    """The coefficients and source as printed (a copy of ``BC.json``)."""
    return dict(json.loads(json.dumps(_library())))


def _region_code(region: object) -> str:
    code = str(region).strip()
    if code in ("12.0", "12.1", "12.2", "12.3"):
        code = "12"  # the bulletin groups Ecozone 12's ecoprovinces
    library = _library()
    if code in library["regions_without_equations"]:
        name = library["regions_without_equations"][code]
        raise ValueError(f"the bulletin fits no regression equations for Ecozone {code} ({name})")
    if code not in REGIONS:
        raise ValueError(f"region must be one of {REGIONS}; got {region!r}")
    return code


def scaling_exponent(region: object) -> float:
    """The bulletin's suggested drainage-area scaling exponent for a region (Table 2-21).

    For ``Q_ungauged = Q_gauged * (Area_ungauged / Area_gauged) ** b``. Given for all eleven
    ecozones and ecoprovinces, including 4, 9 and 11.

    Raises
    ------
    ValueError
        The region is not one the bulletin lists.
    """
    exponents = _library()["scaling_exponents"]
    code = str(region).strip()
    if code not in exponents:
        raise ValueError(f"region must be one of {tuple(exponents)}; got {region!r}")
    return float(exponents[code])


def estimate(
    region: object,
    area_km2: float,
    precipitation_mm: float,
    median_elevation_m: float,
    *,
    duration_days: int = 1,
    return_periods: Optional[Sequence[int]] = None,
) -> pd.DataFrame:
    """N-day peak flows at an ungauged British Columbia site by the 2020 regional equations.

    Parameters
    ----------
    region : str
        Ecozone or ecoprovince: ``"12"``, ``"13.1"`` to ``"13.3"``, ``"14.1"`` to ``"14.4"``.
    area_km2 : float
        Basin area in km2.
    precipitation_mm : float
        Mean annual precipitation over the basin in mm (the bulletin used ClimateNA).
    median_elevation_m : float
        Median basin elevation in m.
    duration_days : int, default 1
        1, 3, 5 or 10: the days over which the peak flow is averaged. None is instantaneous.
    return_periods : sequence of int, optional
        Any of 10, 100, 200 years; all three by default.

    Returns
    -------
    pandas.DataFrame
        Columns ``return_period, aep, duration_days, flow_cms, flow_cfs, mae_log10,
        n_stations``. ``attrs`` holds ``region``, ``region_name``, ``flow_kind``,
        ``citation`` and ``notes``.

    Raises
    ------
    ValueError
        An unknown region, duration or return period, or an input that is not positive.
    """
    code = _region_code(region)
    values = {
        "basin area": area_km2,
        "precipitation": precipitation_mm,
        "median elevation": median_elevation_m,
    }
    for name, value in values.items():
        if not (math.isfinite(float(value)) and float(value) > 0.0):
            raise ValueError(f"{name} must be positive; got {value!r}")
    if duration_days not in DURATIONS:
        raise ValueError(f"duration must be one of {DURATIONS} days; got {duration_days!r}")
    wanted = list(RETURN_PERIODS if return_periods is None else return_periods)
    for period in wanted:
        if period not in RETURN_PERIODS:
            raise ValueError(f"return period must be one of {RETURN_PERIODS}; got {period!r}")

    library = _library()
    equations = {
        e["return_period"]: e
        for e in library["equations"]
        if e["region"] == code and e["duration_days"] == duration_days
    }
    area, precipitation = float(area_km2), float(precipitation_mm)
    elevation = float(median_elevation_m)
    rows = []
    for period in wanted:
        e = equations[period]
        flow = 10.0 ** e["A"] * area ** e["B"] * precipitation ** e["C"] * elevation ** e["D"]
        rows.append(
            {
                "return_period": period,
                "aep": 1.0 / period,
                "duration_days": duration_days,
                "flow_cms": flow,
                "flow_cfs": flow * CFS_PER_CMS,
                "mae_log10": e["mae_log10"],
                "n_stations": e["n_stations"],
            }
        )
    notes: List[str] = [_CAUTION]
    table = pd.DataFrame(rows)
    table.attrs.update(
        region=code,
        region_name=library["regions"][code],
        flow_kind=f"{duration_days}-day mean peak flow, not an instantaneous peak",
        citation=library["source"]["citation"],
        notes=notes,
    )
    return table
