"""
flowfreq.regime - Flow regime metrics

Intra-annual flow-pattern metrics computed from a daily flow series:
Richards-Baker flashiness, TQmean, baseflow separation and index, and
monthly/seasonal summary statistics -- plus (see the diel-variation
functions further down this module) metrics computed from an instantaneous
series. Grouped together because both describe the *shape* of a flow
record rather than the frequency of its extremes, which is what
flowfreq.bulletin17c and flowfreq.lowflow cover.

Method notes
------------
**Year definition.** Metrics here default to the *water year* (Oct 1 - Sep
30), not the climatic year flowfreq.lowflow uses. The climatic year (Apr 1
- Mar 31) exists specifically to avoid splitting a single connected
low-flow event; flashiness, TQmean, and baseflow index describe a whole
year's hydrograph shape rather than the timing of one extreme, and water
year is both the USGS convention for these indices (e.g. Richards-Baker
flashiness is conventionally reported by water year) and what published
regional statistics use, so it is the more useful default for
comparability. Pass ``year_type="climatic"`` or ``"calendar"`` to use
those instead; see :func:`flowfreq.core.assign_year_label`.

**Completeness.** Every per-year metric in this module uses the same rule:
a year needs at least ``min_days`` valid daily values (negative values
count as missing, matching flowfreq.lowflow) to get a computed value; below
that, the metric is NaN and the row's ``complete`` flag is False rather
than the year disappearing or a value being silently computed from a
partial record. One metric is only approximately exact even in a
"complete" year: the flashiness index sums day-to-day differences, and a
handful of missing days each spoil the (at most two) differences adjacent
to them, which are dropped via ``nansum`` rather than fabricated. With
``min_days=350`` (the default, matching flowfreq.lowflow) this is at most
roughly a dozen dropped difference terms out of ~364, a small but nonzero
approximation worth knowing is there.

**Baseflow separation methods.** Seven are implemented, named explicitly
because a BFI value is not comparable across methods without knowing which
one produced it -- every function and results object reports the method
used alongside the number. This is not a minor labeling formality: the
seven methods are known in the literature to disagree systematically on
the same site (a step-function method like hysep_fixed and a smoothly
interpolated one like ih_smoothed_minima do not converge as the record
gets longer, they measure recognizably different things), so a BFI
computed here is only comparable to a BFI from another gage, another
tool, or a previously published figure when both sides used the same
method. Treating two BFI values as comparable without checking that is a
straightforward way to introduce an apples-to-oranges comparison that
looks perfectly reasonable on paper.

- ``"ih_smoothed_minima"`` (default): the UKIH/Institute of Hydrology
  smoothed-minima method (Institute of Hydrology, 1980). Non-overlapping 5-day
  blocks; a block's minimum is a baseflow ordinate ("turning point") if 0.9
  times it does not exceed either adjacent block's minimum; ordinates are
  connected by straight-line interpolation, capped at actual flow (baseflow
  cannot exceed total streamflow), but not across more than 15 missing days,
  which end one separation and start another. **It is not the BFI program**
  of Wahl and Wahl (1988, 1995; USGS and Bureau of Reclamation; source of version 4.15 read 2026-11-24). That program
  restarts the blocks each October 1 and lengthens the last one, joins the
  logarithms of the turning points' flows (straight in flow at a zero), adds turning
  points at the ends of a year, does not cap baseflow at streamflow, and beside a zero
  minimum tests only the other neighbor. On 23 USGS gages (2026-11-23), this method's
  mean annual index was above the program's, as published in USGS Open-File Report 03-146,
  by 0.016 on average and 0.061 at most (0.012 at the median gage).
  Needs no drainage area and is
  parameter-light, which is why it is the default here. Its non-overlapping
  blocks are anchored to the first date in the input, a known, published
  sensitivity of the method: shifting the same underlying series by 0-4
  days (changing which calendar days fall in which block, with no
  hydrologic meaning to the shift itself) moved a 2-year synthetic record's
  annual BFI between 0.9349 and 0.9391, and the mean index of USGS 04131500
  (27 years, logarithms) between 0.512 and 0.550. Know about it before comparing this
  figure against the same site analyzed from a slightly different download window.
- ``"ih_smoothed_minima_log"``: the turning points of ``"ih_smoothed_minima"``,
  joined by straight lines through the logarithms of their flows, as the USGS BFI
  program joins them. Where either turning point is zero the line is straight in
  flow. It is usually the nearer of the two to that program: on the same 23 gages its
  mean annual index differed from the published one by -0.001 on average and 0.033 at
  most, and was the nearer at 17. It is still not that program: its blocks run on from the
  first date.
- ``"ih_smoothed_minima_log_wy"``: ``"ih_smoothed_minima_log"`` with the blocks started
  again each October 1 and a year's last block lengthened by the days left over (one in
  a leap year), as that program does (its subroutine GETMINS builds the
  blocks of one year at a time and lumps the days left over into the last). Blocks at the ends of the record that are
  not whole are left out, so the result does not depend on the date the record starts.
  On the same 23 gages its mean annual index differed from the published one by 0.0005 on
  average, -0.001 at the median gage and 0.023 at most, and was within 0.005 at 17 (14
  with ``"ih_smoothed_minima_log"``). At 04131500 it is 0.541 against 0.544 published and
  0.511 without the restart. The program also adds turning points at the ends of a year,
  does not cap baseflow at streamflow, and treats zeros as said above; its source, ported,
  comes no nearer than 0.025 at the gage where it differs most, so part of the difference
  is in the published values or the records behind them.
- ``"hysep_fixed"``, ``"hysep_sliding"``, ``"hysep_local_minimum"``: the
  three USGS HYSEP methods (Sloto & Crouse, 1996, USGS WRIR 96-4040, after
  Pettyjohn & Henning, 1979), all built on the same interval. ``2N*`` is the
  odd number of days from 3 to 11 nearest ``2N``, with ``N =
  drainage_area_sqmi ** 0.2``; the report does not say how to break a tie
  (32 square miles gives exactly 4), and the smaller is taken here.
  Fixed-interval takes the minimum in each non-overlapping ``2N*``-day block
  as a flat baseflow value for that whole block (a step function -- the
  crudest of the three). Sliding-interval is a centered rolling minimum of
  ``2N*`` days (smoother, still a direct minimum, no interpolation).
  Local-minimum flags a day as a turning point when it equals the minimum of
  its own centered ``2N*``-day window, then interpolates between turning
  points exactly as the IH method does. All three need
  ``drainage_area_sqmi`` -- there is no way around this; it is intrinsic to
  how HYSEP defines its window width, so a site missing that attribute cannot
  use these methods, and the error says so rather than guessing a drainage
  area or silently falling back to another method. Checked against the
  report's French Creek example (59.1 square miles, 5 days): its April 1992
  values, and its 1969 local-minimum listing, where every monthly base flow
  agrees within 0.24 cfs and the year within 0.4 percent (27.10 against a
  published 27.00), a difference that has not been traced. See
  ``tests/fixtures/hysep/README.md``. Through flowfreq 0.28.0 the windows were
  ``2 * 2N*`` (fixed) and ``2 * 2N* + 1`` days wide and not limited to 11, so
  HYSEP baseflow came out too low.
- ``"lyne_hollick"``: the Lyne & Hollick (1979) recursive digital filter,
  3 passes (forward, backward, forward) per Nathan & McMahon (1990),
  alpha=0.925. A single missing day would otherwise poison every
  subsequent value through the filter's own recursion (each day depends on
  the previous filtered value), so this implementation runs the filter
  separately on each gap-free run of the input and leaves gaps as NaN
  rather than bridging or resetting across them silently.

**Period-of-record summary.** :meth:`FlowRegime.summary` aggregates the
annual series two different ways, because they are not the same kind of
quantity: baseflow index and flashiness index are each a ratio of two
summable quantities (baseflow volume over total volume; total day-to-day
change over total volume), so their period-of-record value is computed by
pooling the numerator and denominator across every complete year and
taking one ratio -- volume-weighted, so a high-flow year is not given the
same influence as a low-flow year with far less water in it, which a naive
mean of per-year ratios would do. TQmean has no such pooled form, because
its threshold (that year's own mean daily flow) is itself year-relative; its
period-of-record value is the arithmetic mean of the per-year TQmean
values, which is what the term conventionally means.
"""

from __future__ import annotations

import calendar
import logging
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .core import YEAR_TYPES, assign_year_label

# Re-exported, not used here: diel_variation and diel_variation_summary moved
# to flowfreq.subdaily and are kept importable from this module. See the
# "Diel variation" section below. No __all__ is declared -- this module has
# never had one, and adding a two-name one would demote every other public
# function in the file.
from .subdaily import diel_variation, diel_variation_summary

logger = logging.getLogger(__name__)

#: Baseflow separation methods accepted by separate_baseflow, baseflow_index,
#: and FlowRegime.
BASEFLOW_METHODS = (
    "ih_smoothed_minima",
    "ih_smoothed_minima_log",
    "ih_smoothed_minima_log_wy",
    "hysep_fixed",
    "hysep_sliding",
    "hysep_local_minimum",
    "lyne_hollick",
)

#: Methods in BASEFLOW_METHODS that require drainage_area_sqmi.
_HYSEP_METHODS = ("hysep_fixed", "hysep_sliding", "hysep_local_minimum")

#: Standard meteorological seasons: month -> (season name, year offset).
#: The year offset handles December, which belongs to the following
#: meteorological winter (e.g. Dec 2019 is part of "winter 2020").
_SEASON_BY_MONTH: Dict[int, Tuple[str, int]] = {
    12: ("winter", 1),
    1: ("winter", 0),
    2: ("winter", 0),
    3: ("spring", 0),
    4: ("spring", 0),
    5: ("spring", 0),
    6: ("summer", 0),
    7: ("summer", 0),
    8: ("summer", 0),
    9: ("fall", 0),
    10: ("fall", 0),
    11: ("fall", 0),
}

#: Calendar months making up each standard meteorological season.
_SEASON_MONTHS: Dict[str, Tuple[int, int, int]] = {
    "winter": (12, 1, 2),
    "spring": (3, 4, 5),
    "summer": (6, 7, 8),
    "fall": (9, 10, 11),
}


def _days_in_season(year: int, season: str) -> int:
    """True calendar day count for a (year, season) pair, e.g. "winter 2020"
    (Dec 2019 + Jan 2020 + Feb 2020) = 31 + 31 + 29 = 91.

    Computed independent of any particular dataset's date range -- unlike
    counting rows in a reindexed frame, which only reflects the overlap
    between the data actually provided and the season, and silently
    undercounts a season's true length whenever the input doesn't happen to
    span that season's full calendar extent (always true for the first and
    last season touched by any real, finite dataset).
    """
    total = 0
    for month in _SEASON_MONTHS[season]:
        # December belongs to the following winter's year label.
        cal_year = year - 1 if month == 12 else year
        total += calendar.monthrange(cal_year, month)[1]
    return total


# =============================================================================
# Shared helpers
# =============================================================================


def _daily_with_year(daily_data: pd.DataFrame, year_type: str) -> pd.DataFrame:
    """Reindex onto a complete daily calendar and attach a year label.

    Negative values are set to NaN (a data artifact, not a legitimate low --
    matching flowfreq.lowflow.annual_minimum_flow's convention), and a real
    gap becomes an explicit NaN row rather than a missing one, since
    :meth:`flowfreq.usgs.USGSgage.download_daily_flow` drops rows with no
    value.
    """
    if year_type not in YEAR_TYPES:
        raise ValueError(f"year_type must be one of {YEAR_TYPES}, got {year_type!r}")

    full_idx = pd.date_range(daily_data.index.min(), daily_data.index.max(), freq="D")
    flows = daily_data["flow_cfs"].reindex(full_idx)
    flows = flows.where(flows >= 0)
    years = assign_year_label(full_idx, year_type)
    return pd.DataFrame({"year": years, "flow_cfs": flows.to_numpy()}, index=full_idx)


def _year_completeness(
    year_labels: pd.Series, is_valid: pd.Series, min_days: int
) -> Tuple[pd.Series, pd.Series]:
    """Per-year valid-day counts and the min_days completeness flag, as a
    (n_days, complete) pair sharing one groupby pass.

    Takes an explicit `is_valid` boolean mask rather than assuming
    ``flow_cfs.notna()`` -- callers whose metric depends on more than one
    column's validity (see baseflow_index, where a day only counts if
    *both* total flow and separated baseflow are available) pass their own
    mask instead of this silently checking the wrong column.
    """
    n_days = is_valid.groupby(year_labels).apply(lambda s: int(s.sum()))
    return n_days, n_days >= min_days


# =============================================================================
# Richards-Baker Flashiness Index
# =============================================================================


def richards_baker_flashiness(
    daily_data: pd.DataFrame, year_type: str = "water", min_days: int = 350
) -> pd.DataFrame:
    """Richards-Baker Flashiness Index (Baker et al., 2004) per year.

    RBI = sum(abs(q[i] - q[i-1])) / sum(q), using the n-1 within-year
    day-to-day differences over n days (the day-to-day change across a year
    boundary is not included -- each year is scored independently).

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily mean flow indexed by date, with a ``flow_cfs`` column.
    year_type : str
        Year definition; default "water". See the module docstring.
    min_days : int
        Per-year completeness threshold. Default 350.

    Returns
    -------
    pd.DataFrame
        Columns: ``year``, ``flashiness_index`` (NaN if incomplete),
        ``n_days``, ``complete``.
    """
    df = _daily_with_year(daily_data, year_type)

    def _rbi(group: pd.DataFrame) -> float:
        vals = group["flow_cfs"].to_numpy()
        total = np.nansum(vals)
        if total <= 0 or np.all(np.isnan(vals)):
            return np.nan
        diffs = np.abs(np.diff(vals))
        return float(np.nansum(diffs) / total)

    n_days, complete = _year_completeness(df["year"], df["flow_cfs"].notna(), min_days)
    rbi = df.groupby("year").apply(_rbi, include_groups=False)  # type: ignore[call-overload]
    rbi = rbi.where(complete, np.nan)

    result = pd.DataFrame(
        {"flashiness_index": rbi, "n_days": n_days, "complete": complete}
    ).reset_index(names="year")
    return result.sort_values("year").reset_index(drop=True)


# =============================================================================
# TQmean
# =============================================================================


def tqmean(daily_data: pd.DataFrame, year_type: str = "water", min_days: int = 350) -> pd.DataFrame:
    """TQmean: fraction of the year that flow exceeds that year's own mean.

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily mean flow indexed by date, with a ``flow_cfs`` column.
    year_type : str
        Year definition; default "water".
    min_days : int
        Per-year completeness threshold. Default 350.

    Returns
    -------
    pd.DataFrame
        Columns: ``year``, ``tqmean`` (NaN if incomplete), ``n_days``,
        ``complete``.
    """
    df = _daily_with_year(daily_data, year_type)

    def _tqmean(group: pd.DataFrame) -> float:
        vals = group["flow_cfs"].to_numpy()
        valid = vals[~np.isnan(vals)]
        if len(valid) == 0:
            return np.nan
        return float(np.mean(valid > valid.mean()))

    n_days, complete = _year_completeness(df["year"], df["flow_cfs"].notna(), min_days)
    tq = df.groupby("year").apply(_tqmean, include_groups=False)  # type: ignore[call-overload]
    tq = tq.where(complete, np.nan)

    result = pd.DataFrame({"tqmean": tq, "n_days": n_days, "complete": complete}).reset_index(
        names="year"
    )
    return result.sort_values("year").reset_index(drop=True)


# =============================================================================
# Baseflow separation
# =============================================================================


#: The longest run of missing days baseflow is interpolated across: what a year of
#: 365 days can lack and still have the default ``min_days`` of 350.
_MAX_BRIDGED_GAP_DAYS = 15


def _interpolate_baseflow(
    flows: np.ndarray, positions: np.ndarray, values: np.ndarray, log: bool = False
) -> np.ndarray:
    """Straight-line interpolation between baseflow turning points, capped at
    actual flow (baseflow cannot exceed total streamflow). With ``log`` the line is
    through the logarithms of the flows, except between two turning points either of
    which is zero. NaN outside the
    span bounded by the first and last turning point, and wherever `flows`
    itself is NaN. A run of more than ``_MAX_BRIDGED_GAP_DAYS`` missing days ends
    one span and starts another. Shared by the IH and HYSEP-local-minimum methods, which
    differ only in how a turning point is identified.
    """
    n = len(flows)
    baseflow = np.full(n, np.nan)
    if len(positions) < 2:
        return baseflow

    runs = _gap_free_runs(flows)
    starts = [
        after[0]
        for before, after in zip(runs, runs[1:])
        if after[0] - before[1] > _MAX_BRIDGED_GAP_DAYS
    ]
    cuts = np.searchsorted(positions, starts)
    for where, what in zip(np.split(positions, cuts), np.split(values, cuts)):
        if len(where) < 2:
            continue
        lo, hi = int(where[0]), int(where[-1])
        days = np.arange(lo, hi + 1)
        interpolated = np.interp(days, where, what)
        if log:
            left = np.minimum(np.searchsorted(where, days, side="right") - 1, len(where) - 2)
            positive = (what[left] > 0) & (what[left + 1] > 0)
            logs = np.log(np.where(what > 0, what, 1.0))
            interpolated = np.where(positive, np.exp(np.interp(days, where, logs)), interpolated)
        segment = flows[lo : hi + 1]
        valid = ~np.isnan(segment)
        baseflow[lo : hi + 1] = np.where(valid, np.minimum(interpolated, segment), np.nan)
    return baseflow


def _water_year_blocks(index: pd.DatetimeIndex, block_days: int) -> List[Tuple[int, int]]:
    """Blocks of ``block_days`` from each October 1, as (start, end) positions in ``index``.

    ``index`` is a complete daily calendar. The last block of a year takes the days left
    over. A block that is not wholly inside ``index`` is left out, and the blocks of a year
    are the same whichever day ``index`` starts on. Days are counted by date: the clock time
    and time zone of the stamps do not move a block.
    """
    blocks = []
    n = len(index)
    day0 = pd.Timestamp(index[0].date())
    for year in range(index[0].year - 1, index[-1].year + 1):
        start = (pd.Timestamp(year, 10, 1) - day0).days
        end = (pd.Timestamp(year + 1, 10, 1) - day0).days
        n_blocks = (end - start) // block_days
        for b in range(n_blocks):
            first = start + b * block_days
            last = end if b == n_blocks - 1 else first + block_days
            if first >= 0 and last <= n:
                blocks.append((first, last))
    return blocks


def _ih_smoothed_minima(
    flows: np.ndarray,
    block_days: int = 5,
    factor: float = 0.9,
    log: bool = False,
    blocks: Optional[Sequence[Tuple[int, int]]] = None,
) -> np.ndarray:
    """UKIH/Institute of Hydrology smoothed-minima baseflow separation.

    Parameters
    ----------
    flows : np.ndarray
    block_days : int
        Non-overlapping block length, default 5 (the standard UKIH value).
    factor : float
        Turning-point ratio, default 0.9 (the standard UKIH value): a
        block's minimum is a turning point if ``factor * block_min <=
        min(previous block's min, next block's min)``.
    log : bool
        Join the turning points through the logarithms of their flows.
    blocks : sequence of (start, end), optional
        The blocks, in order and without gaps between them. Default: ``block_days`` days
        each from the first day of `flows`.
    """
    if blocks is None:
        blocks = [(b, b + block_days) for b in range(0, len(flows) - block_days + 1, block_days)]
    n_blocks = len(blocks)
    block_mins = np.full(n_blocks, np.nan)
    block_pos = np.full(n_blocks, -1, dtype=int)

    for b, (start, end) in enumerate(blocks):
        seg = flows[start:end]
        if np.isnan(seg).any():
            continue
        i = int(np.argmin(seg))
        block_mins[b] = seg[i]
        block_pos[b] = start + i

    turning_pos, turning_val = [], []
    for i in range(1, n_blocks - 1):
        if np.isnan(block_mins[i - 1]) or np.isnan(block_mins[i]) or np.isnan(block_mins[i + 1]):
            continue
        if factor * block_mins[i] <= min(block_mins[i - 1], block_mins[i + 1]):
            turning_pos.append(block_pos[i])
            turning_val.append(block_mins[i])

    return _interpolate_baseflow(flows, np.array(turning_pos), np.array(turning_val), log=log)


#: The interval widths HYSEP may use, in days (Sloto & Crouse, 1996).
_HYSEP_INTERVALS = (3, 5, 7, 9, 11)


def _hysep_interval_days(drainage_area_sqmi: float) -> int:
    """HYSEP's interval 2N*, in days: the whole width of the window.

    The odd integer from 3 to 11 nearest 2N, with N = A**0.2 and A in square
    miles (Sloto & Crouse, 1996, USGS WRIR 96-4040). A tie goes to the smaller.
    """
    if drainage_area_sqmi <= 0:
        raise ValueError(f"drainage_area_sqmi must be positive, got {drainage_area_sqmi}")
    two_n = round(2.0 * drainage_area_sqmi**0.2, 9)  # 3125**0.2 is not quite 5
    return min(_HYSEP_INTERVALS, key=lambda days: abs(days - two_n))


def _hysep_fixed(flows: np.ndarray, interval_days: int) -> np.ndarray:
    """HYSEP fixed-interval method: minimum of each non-overlapping 2N*-day
    block, held constant across the block (a step function)."""
    n = len(flows)
    baseflow = np.full(n, np.nan)
    for start in range(0, n, interval_days):
        end = min(start + interval_days, n)
        seg = flows[start:end]
        if np.isnan(seg).any():
            continue
        baseflow[start:end] = seg.min()
    return baseflow


def _centered_minimum(flows: np.ndarray, interval_days: int) -> pd.Series:
    """Minimum of the centered 2N*-day window, NaN where the window is incomplete."""
    return (
        pd.Series(flows).rolling(window=interval_days, center=True, min_periods=interval_days).min()
    )


def _hysep_sliding(flows: np.ndarray, interval_days: int) -> np.ndarray:
    """HYSEP sliding-interval method: centered rolling minimum, window 2N* days."""
    return _centered_minimum(flows, interval_days).to_numpy()


def _hysep_local_minimum(flows: np.ndarray, interval_days: int) -> np.ndarray:
    """HYSEP local-minimum method: a day is a turning point if it equals the
    minimum of its own centered 2N*-day window; turning points are then
    interpolated exactly as the IH method does."""
    roll_min = _centered_minimum(flows, interval_days)
    is_turning = (pd.Series(flows) == roll_min) & roll_min.notna()
    positions = np.nonzero(is_turning.to_numpy())[0]
    return _interpolate_baseflow(flows, positions, flows[positions])


def _gap_free_runs(values: np.ndarray) -> list:
    """Maximal contiguous non-NaN index ranges, as half-open (start, end) pairs."""
    is_valid = ~np.isnan(values)
    runs = []
    start = None
    for i, valid in enumerate(is_valid):
        if valid and start is None:
            start = i
        elif not valid and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(values)))
    return runs


def _lyne_hollick_pass(x: np.ndarray, alpha: float, forward: bool) -> np.ndarray:
    """One forward or backward pass of the Lyne-Hollick recursive filter."""
    y = x if forward else x[::-1]
    n = len(y)
    quickflow = np.zeros(n)
    baseflow = np.empty(n)
    baseflow[0] = y[0]
    for i in range(1, n):
        quickflow[i] = alpha * quickflow[i - 1] + ((1 + alpha) / 2) * (y[i] - y[i - 1])
        b = y[i] - quickflow[i]
        b = min(b, y[i])
        b = max(b, 0.0)
        baseflow[i] = b
    return baseflow if forward else baseflow[::-1]


#: The fewest days in a gap-free run that the Lyne-Hollick filter is run on. Ladson and others'
#: BFI.R leaves out runs of 30 days or fewer (its ``n.reflect``): the filter has not settled
#: from its start in so few, and a 1-day run would be all baseflow.
LYNE_HOLLICK_MIN_RUN_DAYS = 31


def _lyne_hollick(flows: np.ndarray, alpha: float = 0.925, passes: int = 3) -> np.ndarray:
    """Lyne-Hollick recursive digital filter, run separately on each gap-free
    run of the input.

    A missing day would otherwise poison every value after it: each day's
    filtered value depends on the previous day's, so one NaN propagates
    through the entire remainder of the recursion (and, with backward
    passes, potentially the portion before it too). Splitting on gap-free
    runs contains that to exactly the missing day(s) themselves.

    A run of fewer than :data:`LYNE_HOLLICK_MIN_RUN_DAYS` days is left without baseflow, as
    BFI.R leaves it out. The filter starts with the first day of a run all baseflow (zero
    quickflow), as BFI.R does, and keeps baseflow between zero and the flow on every pass,
    where BFI.R clips it at zero only after the last. Ladson and others (2013) also reflect
    30 days at each end of a run; this does not (the owner's decision, 2026-11-25). On the three records of ``tests/fixtures/bfi`` (25 to 30 years) the
    index differs from theirs by 0.0002 at most, all of it within 200 days of an end; on 67 days
    of the Bass River, their own sample, it is 0.10 against 0.20 (alpha 0.98).
    """
    result = np.full(len(flows), np.nan)
    for start, end in _gap_free_runs(flows):
        if end - start < LYNE_HOLLICK_MIN_RUN_DAYS:
            continue
        segment = flows[start:end].astype(float)
        b = segment.copy()
        forward = True
        for _ in range(passes):
            b = _lyne_hollick_pass(b, alpha, forward)
            forward = not forward
        result[start:end] = b
    return result


def separate_baseflow(
    daily_data: pd.DataFrame,
    method: str = "ih_smoothed_minima",
    drainage_area_sqmi: Optional[float] = None,
    block_days: int = 5,
    factor: float = 0.9,
    alpha: float = 0.925,
    passes: int = 3,
) -> pd.Series:
    """Separate a daily flow series into baseflow and quickflow.

    See the module docstring for what each method in :data:`BASEFLOW_METHODS`
    does and why ``"ih_smoothed_minima"`` is the default.

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily mean flow indexed by date, with a ``flow_cfs`` column.
    method : str
        One of :data:`BASEFLOW_METHODS`.
    drainage_area_sqmi : float, optional
        Required for the three ``"hysep_*"`` methods; unused otherwise.
    block_days, factor : optional
        Only used by the three ``"ih_smoothed_minima"`` methods; see
        :func:`_ih_smoothed_minima`.
    alpha, passes : optional
        Only used by ``"lyne_hollick"``; see :func:`_lyne_hollick`.

    Returns
    -------
    pd.Series
        Baseflow in cfs, indexed on the complete daily calendar spanning
        `daily_data` (gaps filled as NaN -- see
        :func:`flowfreq.lowflow.annual_minimum_flow`'s Notes on why a real
        gap must not be silently bridged). NaN outside the span any given
        method can support (e.g. before the first identified turning
        point).

    Raises
    ------
    ValueError
        `method` is not recognized, or a ``"hysep_*"`` method was requested
        without `drainage_area_sqmi`.
    """
    if method not in BASEFLOW_METHODS:
        raise ValueError(f"method must be one of {BASEFLOW_METHODS}, got {method!r}")
    if method in _HYSEP_METHODS and drainage_area_sqmi is None:
        raise ValueError(
            f"method={method!r} requires drainage_area_sqmi -- HYSEP's window width is "
            f"defined in terms of it (the odd integer nearest 2 * A**0.2), so there is no "
            f"drainage-area-free way to run it. Pass it explicitly, or use "
            f"method='ih_smoothed_minima' (the default) or 'lyne_hollick', neither of "
            f"which needs it."
        )

    if method.endswith("_wy") and not 1 <= block_days <= 182:
        raise ValueError(
            f"block_days must be from 1 to 182 for {method!r}, which needs at least two blocks "
            f"in each water year; got {block_days}"
        )

    full_idx = pd.date_range(daily_data.index.min(), daily_data.index.max(), freq="D")
    flows = daily_data["flow_cfs"].reindex(full_idx).where(lambda s: s >= 0).to_numpy(dtype=float)

    if method.startswith("ih_smoothed_minima"):
        blocks = _water_year_blocks(full_idx, block_days) if method.endswith("_wy") else None
        baseflow = _ih_smoothed_minima(
            flows,
            block_days=block_days,
            factor=factor,
            log=method != "ih_smoothed_minima",
            blocks=blocks,
        )
    elif method == "lyne_hollick":
        baseflow = _lyne_hollick(flows, alpha=alpha, passes=passes)
    else:
        assert drainage_area_sqmi is not None  # checked above for the HYSEP methods
        interval_days = _hysep_interval_days(drainage_area_sqmi)
        if method == "hysep_fixed":
            baseflow = _hysep_fixed(flows, interval_days)
        elif method == "hysep_sliding":
            baseflow = _hysep_sliding(flows, interval_days)
        else:
            baseflow = _hysep_local_minimum(flows, interval_days)

    return pd.Series(baseflow, index=full_idx, name="baseflow_cfs")


def baseflow_index(
    daily_data: pd.DataFrame,
    year_type: str = "water",
    min_days: int = 350,
    method: str = "ih_smoothed_minima",
    drainage_area_sqmi: Optional[float] = None,
    **method_kwargs,
) -> pd.DataFrame:
    """Baseflow index (BFI) per year: sum(baseflow) / sum(total flow).

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily mean flow indexed by date, with a ``flow_cfs`` column.
    year_type : str
        Year definition; default "water".
    min_days : int
        Per-year completeness threshold. Default 350.
    method : str
        Baseflow separation method; see :func:`separate_baseflow` and the
        module docstring. Default "ih_smoothed_minima".
    drainage_area_sqmi : float, optional
        Required for the ``"hysep_*"`` methods.
    **method_kwargs
        Passed through to :func:`separate_baseflow` (``block_days``,
        ``factor``, ``alpha``, ``passes``).

    Returns
    -------
    pd.DataFrame
        Columns: ``year``, ``baseflow_index`` (NaN if incomplete or if the
        method found no valid baseflow ordinate in that year), ``n_days``,
        ``complete``, ``method``.

    Notes
    -----
    ``n_days`` counts only days where *both* total flow and separated
    baseflow are available -- the days that actually feed the ratio, not
    every day with a valid daily flow value. Every separation method
    leaves some days undefined (a warm-up run before the first identified
    turning point for the three "ih_smoothed_minima", "hysep_sliding", and
    "hysep_local_minimum"; the run of days spoiled by any gap in the
    input, for all seven methods). Summing total flow over the whole year
    while summing baseflow over only the days it happens to cover would
    silently bias the ratio toward whatever is NOT represented in the
    unmatched days -- worst when a storm or a gap during high water falls
    in the unmatched stretch, since its volume then inflates the
    denominator with no matching contribution to the numerator.
    ``complete`` gates on this same matched day-set, not on `daily_data`'s
    own completeness, so a year missing no input data can still show
    ``complete=False`` if the separation method's own edge effects leave
    too much of it unmatched.
    """
    baseflow = separate_baseflow(
        daily_data, method=method, drainage_area_sqmi=drainage_area_sqmi, **method_kwargs
    )
    df = _daily_with_year(daily_data.reindex(baseflow.index), year_type)
    df["baseflow_cfs"] = baseflow.to_numpy()
    matched = df["flow_cfs"].notna() & df["baseflow_cfs"].notna()

    def _bfi(group: pd.DataFrame) -> float:
        rows = group[group["_matched"]]
        total = rows["flow_cfs"].sum()
        if len(rows) == 0 or total <= 0:
            return np.nan
        return float(rows["baseflow_cfs"].sum() / total)

    n_days, complete = _year_completeness(df["year"], matched, min_days)
    bfi = df.assign(_matched=matched).groupby("year").apply(_bfi, include_groups=False)  # type: ignore[call-overload]
    bfi = bfi.where(complete, np.nan)

    result = pd.DataFrame(
        {"baseflow_index": bfi, "n_days": n_days, "complete": complete}
    ).reset_index(names="year")
    result["method"] = method
    return result.sort_values("year").reset_index(drop=True)


# =============================================================================
# Monthly and seasonal summary statistics
# =============================================================================


def monthly_flow_summary(
    daily_data: pd.DataFrame, year_type: str = "water", min_completeness_frac: float = 0.9
) -> pd.DataFrame:
    """Per-year, per-calendar-month flow summary statistics.

    Distinct from :meth:`flowfreq.hydrograph.Hydrograph.get_summary_stats`,
    which pools every year together into one climatological day-of-water-year
    shape; this returns one row per (year, month) so month-to-month and
    year-to-year variation both stay visible for trend analysis.

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily mean flow indexed by date, with a ``flow_cfs`` column.
    year_type : str
        Year definition used for the ``year`` column; default "water".
        Calendar month is unaffected by this choice.
    min_completeness_frac : float
        Fraction of a month's calendar days that must have a valid value
        for that (year, month) row to be marked ``complete``. Default 0.9
        (at most ~3 missing days in a 31-day month). A day count rather
        than a fraction is not used here, unlike the annual ``min_days``
        gate elsewhere in this module, because months are not all the same
        length.

    Returns
    -------
    pd.DataFrame
        Columns: ``year``, ``month`` (1-12), ``mean_flow_cfs``,
        ``min_flow_cfs``, ``max_flow_cfs``, ``median_flow_cfs``, ``n_days``,
        ``days_in_month``, ``complete``.
    """
    full_idx: pd.DatetimeIndex = pd.date_range(
        daily_data.index.min(), daily_data.index.max(), freq="D"
    )
    flows = daily_data["flow_cfs"].reindex(full_idx).where(lambda s: s >= 0)
    years = assign_year_label(full_idx, year_type)
    df = pd.DataFrame(
        {
            "year": years,
            "month": full_idx.month,
            "calendar_year": full_idx.year,
            "flow_cfs": flows.to_numpy(),
        },
        index=full_idx,
    )

    grouped = df.groupby(["year", "month"])["flow_cfs"]
    summary = grouped.agg(mean_flow_cfs="mean", min_flow_cfs="min", max_flow_cfs="max")
    summary["median_flow_cfs"] = grouped.median()
    summary["n_days"] = grouped.apply(lambda s: int(s.notna().sum()))
    # A (year_label, month) group's calendar year is NOT always year_label:
    # under year_type="climatic", a January-March row is labeled by the
    # PREVIOUS calendar year (climatic year Y spans Apr Y - Mar Y+1), so
    # using year_label directly here would ask calendar.monthrange for the
    # wrong year and silently get February's leap-year day count wrong.
    # Every date within one (year_label, month) group shares the same true
    # calendar year, so read it from the data instead of the label.
    calendar_year_by_group = df.groupby(["year", "month"])["calendar_year"].first()
    summary["days_in_month"] = [
        calendar.monthrange(int(cy), int(month))[1]
        for (_, month), cy in zip(summary.index, calendar_year_by_group)
    ]
    summary["complete"] = summary["n_days"] >= (summary["days_in_month"] * min_completeness_frac)

    return summary.reset_index().sort_values(["year", "month"]).reset_index(drop=True)


def seasonal_flow_summary(
    daily_data: pd.DataFrame, min_completeness_frac: float = 0.9
) -> pd.DataFrame:
    """Per standard meteorological season flow summary statistics.

    Uses the fixed meteorological definition (winter=DJF, spring=MAM,
    summer=JJA, fall=SON), labeled by the season's own conventional year
    (e.g. December belongs to the following winter: Dec 2019 is part of
    "winter 2020"). This is intentionally independent of any ``year_type``
    argument -- unlike the annual and monthly functions in this module,
    which accept water/climatic/calendar year because those describe a full
    year's worth of data, meteorological seasons are a fixed, universally
    recognized definition, and a "water-year-aligned" reinterpretation of
    what "winter" means would need its own explanation and risks being
    misread as the standard definition. A given season's year label can
    therefore differ from the water-year label attached to the same days
    elsewhere in this module (October, for instance, is "fall" of its own
    calendar year here, but falls inside the water year numbered one
    higher) -- this is expected, not an inconsistency to reconcile.

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily mean flow indexed by date, with a ``flow_cfs`` column.
    min_completeness_frac : float
        Fraction of a season's calendar days that must have a valid value
        for that (year, season) row to be marked ``complete``. Default 0.9.

    Returns
    -------
    pd.DataFrame
        Columns: ``year``, ``season`` ("winter"/"spring"/"summer"/"fall"),
        ``mean_flow_cfs``, ``min_flow_cfs``, ``max_flow_cfs``,
        ``median_flow_cfs``, ``n_days``, ``days_in_season``, ``complete``.
    """
    full_idx: pd.DatetimeIndex = pd.date_range(
        daily_data.index.min(), daily_data.index.max(), freq="D"
    )
    flows = daily_data["flow_cfs"].reindex(full_idx).where(lambda s: s >= 0)

    season_names = np.empty(len(full_idx), dtype=object)
    season_years = np.empty(len(full_idx), dtype=int)
    for month, (name, offset) in _SEASON_BY_MONTH.items():
        mask = full_idx.month == month
        season_names[mask] = name
        season_years[mask] = full_idx.year[mask] + offset

    df = pd.DataFrame(
        {"year": season_years, "season": season_names, "flow_cfs": flows.to_numpy()},
        index=full_idx,
    )

    grouped = df.groupby(["year", "season"])["flow_cfs"]
    summary = grouped.agg(mean_flow_cfs="mean", min_flow_cfs="min", max_flow_cfs="max")
    summary["median_flow_cfs"] = grouped.median()
    summary["n_days"] = grouped.apply(lambda s: int(s.notna().sum()))
    # True calendar length of the season, e.g. winter 2020 (Dec2019+Jan2020+
    # Feb2020) = 91 days -- NOT df.groupby(...).size(), which only reflects
    # the overlap between the season and whatever date range this dataset
    # happens to span, and silently undercounts for the first/last season
    # touched by any real, finite record (exactly the practically common
    # case). Same class of bug as monthly_flow_summary's days_in_month.
    summary["days_in_season"] = [_days_in_season(year, season) for year, season in summary.index]
    summary["complete"] = summary["n_days"] >= (summary["days_in_season"] * min_completeness_frac)

    season_order = {"winter": 0, "spring": 1, "summer": 2, "fall": 3}
    result = summary.reset_index()
    result["_order"] = result["season"].map(season_order)
    return result.sort_values(["year", "_order"]).drop(columns="_order").reset_index(drop=True)


# =============================================================================
# Facade
# =============================================================================


class FlowRegime:
    """
    Flow regime metrics computed from a daily flow series: Richards-Baker
    flashiness, TQmean, baseflow index, and monthly/seasonal summary
    statistics -- each as a per-year (or per-year-month/season) table, plus
    a period-of-record summary. See the module docstring for method
    definitions and the year-type/completeness conventions shared across
    all of them.

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily mean flow indexed by date, with a ``flow_cfs`` column.
    year_type : str
        Year definition for the annual and monthly tables; default "water".
        Does not affect :attr:`seasonal`, which always uses standard
        meteorological seasons -- see :func:`seasonal_flow_summary`.
    min_days : int
        Per-year completeness threshold for the annual table. Default 350.
    min_completeness_frac : float
        Per-month/season completeness threshold for the monthly and
        seasonal tables. Default 0.9.
    baseflow_method : str
        One of :data:`BASEFLOW_METHODS`. Default "ih_smoothed_minima".
    drainage_area_sqmi : float, optional
        Required if `baseflow_method` is one of the ``"hysep_*"`` methods.
    baseflow_block_days, baseflow_factor : optional
        Passed through to :func:`separate_baseflow` for the three
        "ih_smoothed_minima" methods.
    baseflow_alpha, baseflow_passes : optional
        Passed through to :func:`separate_baseflow` for the "lyne_hollick"
        method.

    Examples
    --------
    >>> regime = FlowRegime(daily_df, year_type="water")
    >>> regime.annual  # doctest: +SKIP
    >>> regime.summary()  # doctest: +SKIP
    """

    def __init__(
        self,
        daily_data: pd.DataFrame,
        year_type: str = "water",
        min_days: int = 350,
        min_completeness_frac: float = 0.9,
        baseflow_method: str = "ih_smoothed_minima",
        drainage_area_sqmi: Optional[float] = None,
        baseflow_block_days: int = 5,
        baseflow_factor: float = 0.9,
        baseflow_alpha: float = 0.925,
        baseflow_passes: int = 3,
    ):
        self._year_type = year_type
        self._min_days = min_days
        self._baseflow_method = baseflow_method
        # Reindexed daily flow with year labels -- the same shape every
        # per-year function in this module builds internally, kept here so
        # summary() can pool across years without re-deriving it or, worse,
        # re-deriving it slightly differently.
        self._daily = _daily_with_year(daily_data, year_type)

        rbi = richards_baker_flashiness(daily_data, year_type=year_type, min_days=min_days)
        tq = tqmean(daily_data, year_type=year_type, min_days=min_days)
        bfi = baseflow_index(
            daily_data,
            year_type=year_type,
            min_days=min_days,
            method=baseflow_method,
            drainage_area_sqmi=drainage_area_sqmi,
            block_days=baseflow_block_days,
            factor=baseflow_factor,
            alpha=baseflow_alpha,
            passes=baseflow_passes,
        )

        annual = rbi[["year", "flashiness_index", "n_days", "complete"]].merge(
            tq[["year", "tqmean"]], on="year"
        )
        # baseflow_index's own completeness is gated on a *different* day-set
        # than flashiness_index/tqmean (see baseflow_index's Notes): a year
        # can have complete=True here (its daily flow record is fine) while
        # baseflow_complete=False (the separation method's own edge effects
        # -- a turning-point warm-up, or a gap -- left too little of that
        # year matched between flow and baseflow). Kept as a separate column
        # rather than forced into one flag, so a NaN baseflow_index is never
        # unexplained next to a complete=True that isn't actually about it.
        annual = annual.merge(
            bfi[["year", "baseflow_index", "complete"]].rename(
                columns={"complete": "baseflow_complete"}
            ),
            on="year",
        )
        self._annual = annual[
            [
                "year",
                "flashiness_index",
                "tqmean",
                "baseflow_index",
                "n_days",
                "complete",
                "baseflow_complete",
            ]
        ]

        self._monthly = monthly_flow_summary(
            daily_data, year_type=year_type, min_completeness_frac=min_completeness_frac
        )
        self._seasonal = seasonal_flow_summary(
            daily_data, min_completeness_frac=min_completeness_frac
        )
        self._baseflow_series = separate_baseflow(
            daily_data,
            method=baseflow_method,
            drainage_area_sqmi=drainage_area_sqmi,
            block_days=baseflow_block_days,
            factor=baseflow_factor,
            alpha=baseflow_alpha,
            passes=baseflow_passes,
        )

    @property
    def annual(self) -> pd.DataFrame:
        """Per-year table: flashiness_index, tqmean, baseflow_index, n_days,
        complete (flashiness_index/tqmean's own completeness), and
        baseflow_complete (baseflow_index's own, independent completeness --
        see baseflow_index's Notes for why these two can differ)."""
        return self._annual.copy()

    @property
    def monthly(self) -> pd.DataFrame:
        """Per (year, month) summary statistics table."""
        return self._monthly.copy()

    @property
    def seasonal(self) -> pd.DataFrame:
        """Per (year, season) summary statistics table (standard meteorological seasons)."""
        return self._seasonal.copy()

    @property
    def baseflow_series(self) -> pd.Series:
        """The continuous daily baseflow series from the separation method used."""
        return self._baseflow_series.copy()

    def summary(self) -> pd.Series:
        """Period-of-record summary across complete years.

        See the module docstring for why baseflow_index and flashiness_index
        are pooled (volume-weighted) while tqmean is averaged. baseflow_index
        is pooled over the years passing its own baseflow_complete flag, not
        `complete` -- the two can differ (see baseflow_index's Notes), and
        gating BFI's pool on the wrong one would let an unmatched-day-set
        year back into the pooled sum, the exact defect this now guards
        against at the per-year level.

        Returns
        -------
        pd.Series
            Index: ``n_years`` (flashiness_index/tqmean), ``flashiness_index``,
            ``tqmean``, ``baseflow_index``, ``baseflow_n_years`` (the
            possibly-different count baseflow_index was pooled over).
        """
        complete = self._annual[self._annual["complete"]]
        baseflow_complete = self._annual[self._annual["baseflow_complete"]]
        n_years = len(complete)
        baseflow_n_years = len(baseflow_complete)
        if n_years == 0 and baseflow_n_years == 0:
            return pd.Series(
                {
                    "n_years": 0,
                    "flashiness_index": np.nan,
                    "tqmean": np.nan,
                    "baseflow_index": np.nan,
                    "baseflow_n_years": 0,
                }
            )

        rbi_pooled = self._pooled_flashiness(set(complete["year"])) if n_years else np.nan
        bfi_pooled = (
            self._pooled_baseflow_index(set(baseflow_complete["year"]))
            if baseflow_n_years
            else np.nan
        )
        tqmean_mean = (
            float(self._annual.loc[self._annual["complete"], "tqmean"].mean())
            if n_years
            else np.nan
        )

        return pd.Series(
            {
                "n_years": n_years,
                "flashiness_index": rbi_pooled,
                "tqmean": tqmean_mean,
                "baseflow_index": bfi_pooled,
                "baseflow_n_years": baseflow_n_years,
            }
        )

    def _pooled_flashiness(self, complete_years: set) -> float:
        """Volume-weighted flashiness across complete years: pool every
        complete year's own diff-sum and flow-sum, then take one ratio."""
        total_diff = 0.0
        total_flow = 0.0
        for year, group in self._daily.groupby("year"):
            if year not in complete_years:
                continue
            vals = group["flow_cfs"].to_numpy()
            total_diff += np.nansum(np.abs(np.diff(vals)))
            total_flow += np.nansum(vals)
        return float(total_diff / total_flow) if total_flow > 0 else np.nan

    def _pooled_baseflow_index(self, complete_years: set) -> float:
        """Volume-weighted BFI across complete years: pool baseflow and
        total-flow volume over the matched (both valid) day-set, then take
        one ratio.

        Restricting to matched days here, not just filtering which YEARS
        are included, matters: even within an included year, summing total
        flow over every day while summing baseflow over only the days the
        separation method happened to cover would reintroduce the exact
        day-set mismatch baseflow_index's own fix addresses, just inside
        the pooling loop instead of the per-year calculation.
        """
        baseflow = self._baseflow_series.reindex(self._daily.index).to_numpy()
        df = self._daily.assign(baseflow_cfs=baseflow)
        matched = df["flow_cfs"].notna() & df["baseflow_cfs"].notna()
        total_base = 0.0
        total_flow = 0.0
        for year, group in df[matched].groupby("year"):
            if year not in complete_years:
                continue
            total_base += group["baseflow_cfs"].sum()
            total_flow += group["flow_cfs"].sum()
        return float(total_base / total_flow) if total_flow > 0 else np.nan


# =============================================================================
# Diel variation -- moved to flowfreq.subdaily
# =============================================================================
# diel_variation and diel_variation_summary now live in flowfreq.subdaily,
# alongside the other instantaneous-series metrics (extreme timing, ramping
# rates) that share their local-day and completeness conventions. They are
# re-exported here, and from flowfreq's top level, so every existing import
# path keeps working: this is a move, not a deprecation.
#
# The move was to get them type-checked. pyproject.toml's mypy override list
# exempts flowfreq.regime as pre-existing debt and says nothing new is added
# to it, so a new module is the only place new public functions get checked --
# see docs/SUBDAILY_METRICS_DESIGN.md S2.


#: Percent-of-time-exceeded points a flow-duration table reports by default.
#: These are the nine ``Hydrograph.plot_flow_duration_curve`` has always
#: returned; kept as the default so the standalone function and the plot's
#: table agree without anyone passing anything.
DEFAULT_EXCEEDANCE_PCT: Tuple[float, ...] = (1, 5, 10, 20, 50, 80, 90, 95, 99)


def flow_duration_curve(
    daily_data: pd.DataFrame,
    exceedance_pct: Optional[Sequence[float]] = None,
) -> pd.DataFrame:
    """Flow-duration statistics: the discharge exceeded a given percent of the time.

    Whole-record, not per-year -- unlike the rest of this module, a duration
    curve describes the period of record as a single population.

    This is the computation ``Hydrograph.plot_flow_duration_curve`` has always
    done as a side effect of drawing the figure. It exists separately because
    the numbers are useful without the plot, and because transposing a
    duration curve to an ungaged site (``flowfreq.transpose``) needs them at
    arbitrary percentiles rather than the nine the plot happens to tabulate.

    Parameters
    ----------
    daily_data : pd.DataFrame
        Daily flows with a ``flow_cfs`` column. NaNs are dropped.
    exceedance_pct : sequence of float, optional
        Percent of time exceeded, each strictly between 0 and 100. Defaults
        to :data:`DEFAULT_EXCEEDANCE_PCT`. Note the direction: 1 is the wet
        end (exceeded only 1% of the time, so a high flow) and 99 the dry end.

    Returns
    -------
    pd.DataFrame
        Columns ``exceedance_pct``, ``exceedance_prob`` (the same thing as a
        fraction) and ``flow_cfs``, sorted wet end first.

    Raises
    ------
    KeyError
        If ``daily_data`` has no ``flow_cfs`` column.
    ValueError
        If no non-null flows remain, or a percentile is outside (0, 100).

    Examples
    --------
    >>> flow_duration_curve(daily)                      # doctest: +SKIP
    >>> flow_duration_curve(daily, [5, 50, 95])         # doctest: +SKIP
    """
    if "flow_cfs" not in daily_data.columns:
        raise KeyError("daily_data has no 'flow_cfs' column")

    flows = daily_data["flow_cfs"].dropna().to_numpy(dtype=float)
    negative = int(np.sum(flows < 0))
    if negative:
        # A negative daily value is a missing-value code or a reversal, as in lowflow.
        logger.warning("flow_duration_curve: %d negative flow(s) treated as missing", negative)
        flows = flows[flows >= 0]
    if flows.size == 0:
        raise ValueError("no non-null flows in daily_data; nothing to build a curve from")

    pct = np.asarray(
        DEFAULT_EXCEEDANCE_PCT if exceedance_pct is None else exceedance_pct, dtype=float
    ).ravel()
    if pct.size == 0:
        raise ValueError("exceedance_pct is empty")
    if np.any((pct <= 0.0) | (pct >= 100.0)):
        raise ValueError("every exceedance_pct must lie strictly between 0 and 100")

    # Percent *exceeded* is the complement of the percentile: the flow
    # exceeded 1% of the time is the 99th percentile of the record. The
    # plotting position is Weibull's, i/(n+1), as USGS SIR 2026-5021 prints
    # (all nine of its columns at three gages, tests/fixtures/lowflow) and as
    # duration_transfer and the duration plot use.
    values = np.percentile(flows, 100.0 - pct, method="weibull")

    order = np.argsort(pct)
    return pd.DataFrame(
        {
            "exceedance_pct": pct[order],
            "exceedance_prob": pct[order] / 100.0,
            "flow_cfs": np.asarray(values, dtype=float)[order],
        }
    ).reset_index(drop=True)
