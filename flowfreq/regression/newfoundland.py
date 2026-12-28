"""Newfoundland and Labrador's regional regression equations (2014 update).

The province's Regional Flood Frequency Analysis, 2014 Update (AMEC for the Water Resources
Management Division) gives, for four regions of the island and for Labrador, equations of the
form ``Q_T = c * DA**a * X**b`` for return periods of 2 to 200 years. ``DA`` is drainage area
in km2. ``X`` is the Lake Attenuation Factor (LAF) everywhere but the South-West region, where
it is the Lakes and Swamps Factor (LSF). Each region also has a one-parameter equation in
``DA`` alone, for when the factor cannot be estimated.

Everything here follows the Users' Guide: the equations (Tables 3-2 to 3-13), the calibrated
ranges (Table 4-1), a LAF of zero replaced by 50, the 95 percent limits as plus or minus 1.96
standard errors of estimate in log10 units (section 4.3.1, step 7), and the adjustment of a
nearby station's own estimate (section 4.3.2). Flows are m3/s as published, with cfs beside.

The region is the caller's to give: the guide draws the regions on a map, and this module has
no polygons. Estimating LAF and LSF is the guide's Appendix A and is not done here.

The printed values are in ``data/regression/canada/NL.json``. This library is separate from
the US state libraries (:mod:`flowfreq.regression.library`): different units, a standard error
of estimate where those carry a standard error of prediction, and no StreamStats codes.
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

__all__ = [
    "REGIONS",
    "RETURN_PERIODS",
    "adjust_station_estimate",
    "estimate",
    "load_library",
]

#: Region codes: four on the island, and Labrador as one region.
REGIONS = ("NW", "NE", "SW", "SE", "LAB")
RETURN_PERIODS = (2, 5, 10, 20, 50, 100, 200)

_ALIASES = {
    "NORTHWEST": "NW",
    "NORTHEAST": "NE",
    "SOUTHWEST": "SW",
    "SOUTHEAST": "SE",
    "LABRADOR": "LAB",
}
_PARAMETERS = ("auto", "one", "two")
_Z_95 = 1.96


@lru_cache(maxsize=1)
def _library() -> Dict[str, Any]:
    path = Path(str(resources.files("flowfreq") / "data" / "regression" / "canada" / "NL.json"))
    return dict(json.loads(path.read_text(encoding="utf-8")))


def load_library() -> Dict[str, Any]:
    """The equations, ranges and source as printed (a copy of ``NL.json``)."""
    return dict(json.loads(json.dumps(_library())))


def _region_code(region: str) -> str:
    text = "".join(ch for ch in str(region).upper() if ch.isalpha())
    code = _ALIASES.get(text, text)
    if code not in REGIONS:
        raise ValueError(f"region must be one of {REGIONS} (or its name); got {region!r}")
    return code


def _range_notes(
    name: str, value: float, limits: Dict[str, float], allow_extrapolation: bool
) -> List[str]:
    low, high = limits["minimum"], limits["maximum"]
    if value < low or value > high:
        message = f"{name} = {value:g} is outside the calibrated range {low:g} to {high:g}"
        if not allow_extrapolation:
            raise OutOfRangeError(message + "; pass allow_extrapolation=True to compute anyway")
        return [message + ": the estimate is an extrapolation"]
    if value < limits["second_lowest"]:
        return [
            f"{name} = {value:g} is between the minimum ({low:g}) and the second lowest "
            f"({limits['second_lowest']:g}) of the calibration stations"
        ]
    if value > limits["second_highest"]:
        return [
            f"{name} = {value:g} is between the second highest "
            f"({limits['second_highest']:g}) and the maximum ({high:g}) of the calibration stations"
        ]
    return []


def estimate(
    region: str,
    drainage_area_km2: float,
    *,
    laf: Optional[float] = None,
    lsf: Optional[float] = None,
    return_periods: Optional[Sequence[int]] = None,
    parameters: str = "auto",
    allow_extrapolation: bool = False,
) -> pd.DataFrame:
    """Flood flows at an ungauged site from the 2014 regional regression equations.

    Parameters
    ----------
    region : str
        ``"NW"``, ``"NE"``, ``"SW"``, ``"SE"`` or ``"LAB"`` (Labrador), or the name
        (``"North-East"``). Read it from the guide's region map.
    drainage_area_km2 : float
        Drainage area in km2.
    laf : float, optional
        Lake Attenuation Factor, for every region but the South-West. Zero is replaced by 50,
        as the guide directs.
    lsf : float, optional
        Lakes and Swamps Factor, for the South-West region.
    return_periods : sequence of int, optional
        Any of 2, 5, 10, 20, 50, 100, 200 years; all of them by default.
    parameters : {"auto", "one", "two"}, default "auto"
        ``"two"`` uses the factor, ``"one"`` drainage area alone. ``"auto"`` is two where the
        region's factor is given and one otherwise, except in Labrador, where the guide
        recommends the one-parameter equations and ``"auto"`` follows it.
    allow_extrapolation : bool, default False
        Compute outside the calibrated range (guide Table 4-1) and say so in the notes.

    Returns
    -------
    pandas.DataFrame
        Columns ``return_period, aep, flow_cms, lower_95_cms, upper_95_cms, flow_cfs,
        see_log10, parameters``. The limits are the guide's: the estimate times and divided by
        ``10 ** (1.96 * see_log10)``. They come from a standard error of estimate, so they are
        narrower than a prediction interval would be. ``attrs`` holds ``region``,
        ``region_name``, ``citation`` and ``notes``.

    Raises
    ------
    flowfreq.regression.equations.OutOfRangeError
        A value is outside the calibrated range and ``allow_extrapolation`` is False.
    ValueError
        An unknown region, return period or ``parameters``; a factor the region does not use;
        ``parameters="two"`` without the factor; a drainage area or factor that is not positive.

    Notes
    -----
    In the South-West region the guide's second example treats the one-parameter equation as
    an "upper envelope curve" and finds the two-parameter estimate unrealistic at a small LSF.
    The two can differ by a factor of four there; compare both.
    """
    code = _region_code(region)
    if parameters not in _PARAMETERS:
        raise ValueError(f"parameters must be one of {_PARAMETERS}; got {parameters!r}")
    area = float(drainage_area_km2)
    if not (math.isfinite(area) and area > 0.0):
        raise ValueError(f"drainage area must be positive; got {drainage_area_km2!r}")
    wanted = list(RETURN_PERIODS if return_periods is None else return_periods)
    for period in wanted:
        if period not in RETURN_PERIODS:
            raise ValueError(f"return period must be one of {RETURN_PERIODS}; got {period!r}")

    library = _library()
    spec = library["regions"][code]
    factor_name = "LSF" if code == "SW" else "LAF"
    given, other, other_name = (lsf, laf, "LAF") if code == "SW" else (laf, lsf, "LSF")
    if other is not None:
        raise ValueError(f"region {code} uses {factor_name}, not {other_name}")

    notes: List[str] = []
    factor: Optional[float] = None
    if given is not None:
        factor = float(given)
        if factor_name == "LAF" and math.isclose(factor, 0.0, abs_tol=1e-12):
            factor = float(library["laf_zero_default"])
            notes.append(f"LAF of zero replaced by {factor:g}, as the guide directs")
        if not (math.isfinite(factor) and factor > 0.0):
            raise ValueError(f"{factor_name} must be positive; got {given!r}")

    if parameters == "two" and factor is None:
        raise ValueError(f"the two-parameter equation of region {code} needs {factor_name}")
    if parameters == "auto":
        use_two = factor is not None and code != "LAB"
        if factor is not None and code == "LAB":
            notes.append(
                "Labrador: the one-parameter equations are used, as the guide recommends; "
                'pass parameters="two" for the LAF equations'
            )
    else:
        use_two = parameters == "two"
    kind = "two" if use_two else "one"

    notes += _range_notes("DA", area, spec["ranges"]["DA"], allow_extrapolation)
    if use_two and factor is not None:
        notes += _range_notes(factor_name, factor, spec["ranges"][factor_name], allow_extrapolation)

    equations = {e["return_period"]: e for e in spec["equations"] if e["parameters"] == kind}
    rows = []
    for period in wanted:
        e = equations[period]
        flow = e["c"] * area ** e["da_exponent"]
        if use_two and factor is not None:
            flow *= factor ** e["second_exponent"]
        spread = 10.0 ** (_Z_95 * e["see_log10"])
        rows.append(
            {
                "return_period": period,
                "aep": 1.0 / period,
                "flow_cms": flow,
                "lower_95_cms": flow / spread,
                "upper_95_cms": flow * spread,
                "flow_cfs": flow * CFS_PER_CMS,
                "see_log10": e["see_log10"],
                "parameters": kind,
            }
        )
    table = pd.DataFrame(rows)
    table.attrs.update(
        region=code,
        region_name=spec["name"],
        citation=library["source"]["citation"],
        notes=notes,
    )
    return table


def adjust_station_estimate(
    station_flow: float, regression_at_site: float, regression_at_station: float
) -> float:
    """A nearby station's own flood estimate moved to the site (guide section 4.3.2).

    ``Q_site = Q_station * regression_at_site / regression_at_station``, all for one return
    period and in one unit. The guide allows it where the station has enough years (its
    Table 4-2) and the two drainage areas differ by no more than 10 to 25 percent; neither
    condition is checked here.

    Raises
    ------
    ValueError
        Any of the three flows is not positive.
    """
    flows = (float(station_flow), float(regression_at_site), float(regression_at_station))
    if not all(math.isfinite(v) and v > 0.0 for v in flows):
        raise ValueError("all three flows must be positive")
    return flows[0] * flows[1] / flows[2]
