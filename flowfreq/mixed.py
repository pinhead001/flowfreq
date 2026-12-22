"""Flood frequency where annual floods come from more than one population.

Snowmelt and rain, or frontal and tropical storms, can each have their own flood
distribution. Fitted together they give one curve that suits neither. Where each
population's largest flood is known in every year, each is fitted alone, and a flow's
annual exceedance probability is that of the union, taking the populations as independent::

    P(q) = 1 - product over i of (1 - p_i(q))

:func:`flowfreq.stationarity.mixed_population_screen` finds a record to look at;
:func:`seasonal_maxima` builds the per-population series from daily flows; the caller fits
each; :func:`combine` puts the curves together.

This is Crippen's (1978) equation, ``P3 = P1 + P2 - P1 P2`` for two populations, and
reproduces that report's Merced River example.

What this does not do
---------------------
- **It gives no confidence limits.** Bulletin 17C has no method for a combined curve.
- **It does not decide the populations.** A season is a stand-in for a flood's cause, and
  which months belong to which cause is the analyst's judgment.
- **The annual peak file is not enough.** It holds one peak a year, so the smaller
  population is missing in most years, and fitting each on the years it won is wrong.
- **A daily mean is lower than the instantaneous peak,** by more on a small or flashy
  stream. Curves fitted to :func:`seasonal_maxima` are of daily means until the caller
  adjusts them.

Reference
---------
Crippen, J.R., 1978, Composite log-type III frequency-magnitude curve of annual floods:
U.S. Geological Survey Open-File Report 78-352.
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Mapping, Sequence

import numpy as np
import pandas as pd
from scipy.optimize import brentq

#: Annual exceedance probability of a flow, cfs.
Curve = Callable[[float], float]

_DAILY_MEAN_CAUTION = (
    "maxima of daily mean flows, which are lower than the instantaneous peaks; "
    "a frequency curve fitted to them is one of daily means"
)
#: Widest flow range searched, log10 cfs.
_LOG_RANGE = (-3.0, 9.0)


def seasonal_maxima(
    daily: pd.Series, seasons: Mapping[str, Sequence[int]], *, max_missing_days: int = 0
) -> pd.DataFrame:
    """The largest daily flow of each season in each water year.

    Parameters
    ----------
    daily : pandas.Series
        Daily mean flow, cfs, on a ``DatetimeIndex``.
    seasons : mapping of str to sequence of int
        Calendar months of each season. Together they must hold all twelve months,
        each once: a month in no season would leave its floods out of the union.
    max_missing_days : int, default 0
        Most missing days a season may have in a year and still give a value.

    Returns
    -------
    pandas.DataFrame
        One column per season, indexed by water year (October to September), NaN where
        the season is incomplete. A season that crosses October 1 is split: each part
        counts in its own water year, so that a water year's maxima are its own.
        ``attrs["caution"]`` says what a daily maximum is not.

    Raises
    ------
    ValueError
        The months are not each in exactly one season, a day is listed twice, or
        ``max_missing_days`` is negative.
    TypeError
        ``daily`` has no ``DatetimeIndex``.
    """
    if not isinstance(daily.index, pd.DatetimeIndex):
        raise TypeError("daily must have a DatetimeIndex")
    months = sorted(int(m) for season in seasons.values() for m in season)
    if months != list(range(1, 13)):
        raise ValueError(f"the seasons must hold each month 1-12 once, got {months}")
    if max_missing_days < 0:
        raise ValueError("max_missing_days must be >= 0")
    if daily.index.normalize().has_duplicates:
        raise ValueError("a day is listed twice")
    if daily.empty:
        return pd.DataFrame(columns=list(seasons), dtype=float)
    values = daily.astype(float).set_axis(daily.index.normalize())
    first = values.index.min()
    last = values.index.max()
    start = pd.Timestamp(year=first.year - (first.month < 10), month=10, day=1)
    end = pd.Timestamp(year=last.year + (last.month >= 10), month=9, day=30)
    full = values.reindex(pd.date_range(start, end, freq="D"))
    index = pd.DatetimeIndex(full.index)
    water_year = index.year + (index.month >= 10).astype(int)
    out: Dict[str, pd.Series] = {}
    for name, wanted in seasons.items():
        inside = np.isin(index.month, list(wanted))
        by_year = full[inside].groupby(water_year[inside])
        out[name] = by_year.max().where(by_year.apply(lambda s: s.isna().sum()) <= max_missing_days)
    frame = pd.DataFrame(out)
    frame.index.name = "water_year"
    frame.attrs["caution"] = _DAILY_MEAN_CAUTION
    return frame


def _union(curves: Mapping[str, Curve], flow: float) -> float:
    miss = 1.0
    for name, curve in curves.items():
        p = float(curve(flow))
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"{name}: exceedance probability {p!r} at {flow:g} cfs")
        miss *= 1.0 - p
    return 1.0 - miss


def combine(curves: Mapping[str, Curve], aeps: Sequence[float]) -> pd.DataFrame:
    """The frequency curve of the largest flood of any population.

    Parameters
    ----------
    curves : mapping of str to callable
        Per population, the annual exceedance probability of a flow in cfs, from a fit
        to that population's own annual maxima. It must not rise with flow.
    aeps : sequence of float
        Annual exceedance probabilities wanted.

    Returns
    -------
    pandas.DataFrame
        Indexed by AEP: ``flow`` in cfs, and one ``p_<population>`` column, that
        population's own exceedance probability at the flow. There are no confidence
        limits; ``attrs["caution"]`` says so.

    Raises
    ------
    ValueError
        No curve, an AEP outside (0, 1), a probability outside [0, 1], or an AEP the
        combined curve does not reach between 0.001 and 1e9 cfs.
    """
    if not curves:
        raise ValueError("no curves to combine")
    low, high = _LOG_RANGE
    top, bottom = _union(curves, 10.0**low), _union(curves, 10.0**high)
    rows: List[Dict[str, float]] = []
    for aep in aeps:
        if not 0.0 < aep < 1.0:
            raise ValueError(f"aep must be in (0, 1), got {aep}")
        if not bottom < aep < top:
            raise ValueError(
                f"the combined curve runs from {top:g} to {bottom:g}, so it has no flow at {aep:g}"
            )
        # Solved in log probability, which is close to linear in log flow in the tail.
        log_flow = brentq(
            lambda x: math.log(max(_union(curves, 10.0**x), 1e-300) / aep), low, high, xtol=1e-13
        )
        flow = 10.0**log_flow
        rows.append({"flow": flow, **{f"p_{k}": float(c(flow)) for k, c in curves.items()}})
    out = pd.DataFrame(rows, index=pd.Index([float(a) for a in aeps], name="aep"))
    out.attrs["caution"] = (
        "combined by the probability union, taking the populations as independent; "
        "no confidence limits: Bulletin 17C gives no method for a combined curve"
    )
    return out


__all__ = ["Curve", "combine", "seasonal_maxima"]
