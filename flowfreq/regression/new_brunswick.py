"""New Brunswick's regional regression equations (Aucoin and others, 2011).

Fisheries and Oceans Canada's flood frequency study of 56 stations gives, for the whole
province,

    ``QD_T = a * DA**b1``    or    ``QD_T = a * DA**b1 * MAP**b2``

with ``DA`` the drainage area in km2 and ``MAP`` the mean annual precipitation in mm, for the
2-, 10-, 20-, 50- and 100-year floods and the mean annual flood.

**These are daily mean floods, not instantaneous peaks.** The report fits its distributions to
annual maximum daily flows. It gives no single peak-to-daily factor: station mean ratios run
from 1.01 to 1.90, and it reports only upper values by basin size. Nothing here converts.

The report gives no standard errors for the equations, so no limits are reported. Its range
of application (Table 7) is enforced unless the caller allows extrapolation.

The area-only equations refit, to the printed digits, from the report's own station table and
GEV parameters; the two-predictor equations cannot be checked that way, because the stations'
precipitation is not tabulated.

The printed values are in ``data/regression/canada/NB.json``.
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

__all__ = ["RETURN_PERIODS", "estimate", "load_library", "mean_annual_flood"]

RETURN_PERIODS = (2, 10, 20, 50, 100)

_FLOW_KIND = "daily mean flood, not an instantaneous peak"


@lru_cache(maxsize=1)
def _library() -> Dict[str, Any]:
    path = Path(str(resources.files("flowfreq") / "data" / "regression" / "canada" / "NB.json"))
    return dict(json.loads(path.read_text(encoding="utf-8")))


def load_library() -> Dict[str, Any]:
    """The coefficients, range and source as printed (a copy of ``NB.json``)."""
    return dict(json.loads(json.dumps(_library())))


def _checked_inputs(
    drainage_area_km2: float, precipitation_mm: Optional[float], allow_extrapolation: bool
) -> List[str]:
    """Validate the inputs against the report's range; return notes for extrapolations."""
    values = {"DA": float(drainage_area_km2)}
    if precipitation_mm is not None:
        values["MAP"] = float(precipitation_mm)
    notes: List[str] = []
    ranges = _library()["ranges"]
    for name, value in values.items():
        if not (math.isfinite(value) and value > 0.0):
            raise ValueError(f"{name} must be positive; got {value!r}")
        low, high = ranges[name]["minimum"], ranges[name]["maximum"]
        if value < low or value > high:
            message = f"{name} = {value:g} is outside the range of application, {low:g} to {high:g}"
            if not allow_extrapolation:
                raise OutOfRangeError(message + "; pass allow_extrapolation=True to compute")
            notes.append(message + ": the estimate is an extrapolation")
    return notes


def _evaluate(equation: Dict[str, Any], area: float, precipitation: Optional[float]) -> float:
    flow = float(equation["a"]) * area ** float(equation["b1"])
    if precipitation is not None:
        flow *= precipitation ** float(equation["b2"])
    return flow


def _equations(quantity: str, precipitation_mm: Optional[float]) -> List[Dict[str, Any]]:
    predictors = "area" if precipitation_mm is None else "area_precipitation"
    return [
        e
        for e in _library()["equations"]
        if e["quantity"] == quantity and e["predictors"] == predictors
    ]


def mean_annual_flood(
    drainage_area_km2: float,
    precipitation_mm: Optional[float] = None,
    *,
    allow_extrapolation: bool = False,
) -> float:
    """The mean annual daily flood in m3/s, the report's index for its index-flood method.

    Raises
    ------
    flowfreq.regression.equations.OutOfRangeError
        An input is outside the report's range and ``allow_extrapolation`` is False.
    """
    _checked_inputs(drainage_area_km2, precipitation_mm, allow_extrapolation)
    (equation,) = _equations("mean_annual_flood", precipitation_mm)
    precipitation = None if precipitation_mm is None else float(precipitation_mm)
    return _evaluate(equation, float(drainage_area_km2), precipitation)


def estimate(
    drainage_area_km2: float,
    precipitation_mm: Optional[float] = None,
    *,
    return_periods: Optional[Sequence[int]] = None,
    allow_extrapolation: bool = False,
) -> pd.DataFrame:
    """Daily mean floods at an ungauged New Brunswick site by the 2011 regional equations.

    Parameters
    ----------
    drainage_area_km2 : float
        Drainage area in km2.
    precipitation_mm : float, optional
        Mean annual precipitation in mm. Given, the two-predictor equations are used; left
        out, the area-only ones.
    return_periods : sequence of int, optional
        Any of 2, 10, 20, 50, 100 years; all of them by default.
    allow_extrapolation : bool, default False
        Compute outside the report's range of application and say so in the notes.

    Returns
    -------
    pandas.DataFrame
        Columns ``return_period, aep, flow_cms, flow_cfs, r2_log, predictors``. ``attrs``
        holds ``flow_kind``, ``citation`` and ``notes``.

    Raises
    ------
    flowfreq.regression.equations.OutOfRangeError
        An input is outside the report's range and ``allow_extrapolation`` is False.
    ValueError
        An unknown return period, or an input that is not positive.
    """
    wanted = list(RETURN_PERIODS if return_periods is None else return_periods)
    for period in wanted:
        if period not in RETURN_PERIODS:
            raise ValueError(f"return period must be one of {RETURN_PERIODS}; got {period!r}")
    notes = _checked_inputs(drainage_area_km2, precipitation_mm, allow_extrapolation)
    equations = {e["return_period"]: e for e in _equations("flood", precipitation_mm)}
    area = float(drainage_area_km2)
    precipitation = None if precipitation_mm is None else float(precipitation_mm)
    rows = []
    for period in wanted:
        e = equations[period]
        flow = _evaluate(e, area, precipitation)
        rows.append(
            {
                "return_period": period,
                "aep": 1.0 / period,
                "flow_cms": flow,
                "flow_cfs": flow * CFS_PER_CMS,
                "r2_log": e["r2_log"],
                "predictors": e["predictors"],
            }
        )
    table = pd.DataFrame(rows)
    table.attrs.update(
        flow_kind=_FLOW_KIND,
        citation=_library()["source"]["citation"],
        notes=notes + ["the source gives no standard errors; no limits are reported"],
    )
    return table
