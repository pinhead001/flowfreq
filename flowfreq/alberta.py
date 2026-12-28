"""Alberta Transportation's runoff-supply bound on peak flow.

Alberta has no regional regression equations, and Alberta Transportation does not design
stream crossings to a return-period flood. One of its three checks (Hydrotechnical Design
Guidelines for Stream Crossings, 2006) is an upper bound on the peak flow the basin can
supply:

    ``q = d / (3.6 * Tp)``  (m3/s per km2),    ``Qp = q * DA``

with ``d`` the design runoff depth in mm, read from the department's runoff depth map, and
``Tp`` the time to peak in hours: 20 hours with the map's rainfall depths, or ``d`` = 35 mm
at 40 hours where snowmelt governs (the map's 15 mm region).

**This is an upper bound with no probability attached, not a T-year flood.** It assumes no
routing in the basin. The guidelines say it is not applicable above 3,000 km2 and will seldom
govern above 100 km2. The runoff depth is the caller's to read from the map; the map is not
stored here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from flowfreq.peak_sources import CFS_PER_CMS
from flowfreq.regression.equations import OutOfRangeError

__all__ = [
    "MAX_AREA_KM2",
    "RAINFALL_TP_HOURS",
    "SNOWMELT_DEPTH_MM",
    "SNOWMELT_TP_HOURS",
    "RunoffSupplyBound",
    "area_adjusted_depth",
    "runoff_supply_bound",
    "unit_discharge",
]

#: Time to peak paired with the map's rainfall runoff depths.
RAINFALL_TP_HOURS = 20.0
#: Design values where snowmelt governs (the map's 15 mm region).
SNOWMELT_DEPTH_MM = 35.0
SNOWMELT_TP_HOURS = 40.0
#: "Not applicable to larger basins (DA > 3000 km2)."
MAX_AREA_KM2 = 3000.0
#: "Will seldom govern for DA > 100 km2."
SELDOM_GOVERNS_KM2 = 100.0

_KIND = "upper bound on peak flow from runoff supply; not a T-year flood"


@dataclass(frozen=True)
class RunoffSupplyBound:
    """The runoff-supply bound for one basin.

    ``unit_discharge`` is the composite ``q`` in m3/s per km2; ``kind`` says what the flow
    is; ``notes`` carries the guideline's cautions that apply.
    """

    flow_cms: float
    unit_discharge: float
    drainage_area_km2: float
    kind: str
    notes: Tuple[str, ...]

    @property
    def flow_cfs(self) -> float:
        """The bound in cubic feet per second."""
        return self.flow_cms * CFS_PER_CMS


def _positive(value: float, what: str) -> float:
    number = float(value)
    if not (math.isfinite(number) and number > 0.0):
        raise ValueError(f"{what} must be positive; got {value!r}")
    return number


def unit_discharge(runoff_depth_mm: float, time_to_peak_hours: float = RAINFALL_TP_HOURS) -> float:
    """``q = d / (3.6 * Tp)`` in m3/s per km2.

    Raises
    ------
    ValueError
        The depth or the time to peak is not positive.
    """
    depth = _positive(runoff_depth_mm, "runoff depth")
    return depth / (3.6 * _positive(time_to_peak_hours, "time to peak"))


def area_adjusted_depth(depth_at_25_km2_mm: float, drainage_area_km2: float) -> float:
    """Rainfall runoff depth reduced for basin size: ``d25 * (1 - 0.0033 (A - 25) ** 0.517)``.

    The runoff depth map report's fit to its envelope of large-basin events. For rainfall
    depths only, not the snowmelt design values. At or below 25 km2 the depth is unchanged.

    Raises
    ------
    ValueError
        The depth or the area is not positive.
    """
    depth = _positive(depth_at_25_km2_mm, "runoff depth")
    area = _positive(drainage_area_km2, "drainage area")
    if area <= 25.0:
        return depth
    return depth * (1.0 - 0.0033 * (area - 25.0) ** 0.517)


def runoff_supply_bound(
    drainage_area_km2: float,
    runoff_depth_mm: Optional[float] = None,
    time_to_peak_hours: float = RAINFALL_TP_HOURS,
    *,
    parts: Optional[Sequence[Tuple[float, float, float]]] = None,
    allow_extrapolation: bool = False,
) -> RunoffSupplyBound:
    """Upper bound on peak flow from runoff supply, ``Qp = q * DA``.

    Parameters
    ----------
    drainage_area_km2 : float
        Gross drainage area in km2.
    runoff_depth_mm : float, optional
        Design runoff depth for a basin in one region of the map. For the snowmelt region
        pass ``SNOWMELT_DEPTH_MM`` with ``SNOWMELT_TP_HOURS``.
    time_to_peak_hours : float, default 20
        Time to peak paired with the depth.
    parts : sequence of (area_km2, runoff_depth_mm, time_to_peak_hours), optional
        For a basin over several regions of the map, in place of ``runoff_depth_mm``. The
        areas must sum to the drainage area. The composite ``q`` is their area-weighted
        mean; the guidelines call for a composite value without giving the rule.
    allow_extrapolation : bool, default False
        Compute above 3,000 km2, where the guidelines say the values are not applicable.

    Returns
    -------
    RunoffSupplyBound

    Raises
    ------
    flowfreq.regression.equations.OutOfRangeError
        The area is above 3,000 km2 and ``allow_extrapolation`` is False.
    ValueError
        Neither or both of ``runoff_depth_mm`` and ``parts``, parts that do not sum to the
        area, or a value that is not positive.
    """
    area = _positive(drainage_area_km2, "drainage area")
    if (runoff_depth_mm is None) == (parts is None):
        raise ValueError("give either runoff_depth_mm or parts, not both and not neither")
    notes: List[str] = []
    if parts is None:
        assert runoff_depth_mm is not None
        q = unit_discharge(runoff_depth_mm, time_to_peak_hours)
    else:
        if not parts:
            raise ValueError("parts is empty")
        total = sum(_positive(p[0], "part area") for p in parts)
        if not math.isclose(total, area, rel_tol=0.01):
            raise ValueError(
                f"the parts' areas sum to {total:g} km2, not the drainage area {area:g} km2"
            )
        q = sum(float(p[0]) * unit_discharge(p[1], p[2]) for p in parts) / total
        notes.append("composite unit discharge: area-weighted mean of the parts")
    if area > MAX_AREA_KM2:
        message = f"drainage area {area:g} km2 is above {MAX_AREA_KM2:g} km2, where the "
        message += "guidelines say these values are not applicable"
        if not allow_extrapolation:
            raise OutOfRangeError(message + "; pass allow_extrapolation=True to compute")
        notes.append(message)
    elif area > SELDOM_GOVERNS_KM2:
        notes.append(
            f"the guidelines say this bound will seldom govern above {SELDOM_GOVERNS_KM2:g} km2"
        )
    notes.append("assumes no significant routing in the basin")
    return RunoffSupplyBound(
        flow_cms=q * area,
        unit_discharge=q,
        drainage_area_km2=area,
        kind=_KIND,
        notes=tuple(notes),
    )
