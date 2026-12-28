"""Boundary gages published by both the USGS and the Water Survey of Canada (WSC).

Some gages on the international boundary are in both agencies' records under different
numbers, units and year conventions: St. Mary River at International Boundary is USGS 05020500
and WSC 05AE027. :func:`wsc_for` and :func:`usgs_for` give a gage's partner from a checked list
(``data/usgs_wsc_crosswalk.csv``), and :func:`paired_peaks` puts the two peak records side by
side, event by event.

A pair is in the list only when both agencies' station records name the same site, and at least
10 of their annual peaks share a date with at least 90 percent of those within 0.5 percent
(:func:`compare_peaks`, :func:`passes_listing_rule`). A pair that both agencies name but whose
peaks fall short is listed on its daily mean flows instead, where at least a year of shared
days agree at the same rate (:func:`compare_daily`, :func:`passes_daily_rule`); its ``basis``
says so. The counts are in the file, and ``tools/build_crosswalk.py`` writes them.

Nothing here merges the two records. USGS peaks are water-year maxima and WSC peaks are
calendar-year maxima, so the two lists are not the same events even where the gage is one
gage; every row carries both years and nothing is relabelled.
"""

from __future__ import annotations

from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional

import numpy as np
import pandas as pd

from flowfreq.core import normalize_site_no
from flowfreq.wsc import is_wsc_station

__all__ = [
    "AGREEMENT_RTOL",
    "CROSSWALK_FILE",
    "MIN_AGREEING_FRACTION",
    "MIN_SAME_DATE",
    "NEAR_DAYS",
    "MIN_SHARED_DAYS",
    "compare_daily",
    "compare_peaks",
    "load_crosswalk",
    "paired_peaks",
    "passes_daily_rule",
    "passes_listing_rule",
    "usgs_for",
    "wsc_for",
]

CROSSWALK_FILE = "usgs_wsc_crosswalk.csv"
#: Two peaks agree when they differ by no more than this fraction of the WSC value.
AGREEMENT_RTOL = 0.005
#: The listing rule: this many peaks on a shared date, this fraction of them agreeing.
MIN_SAME_DATE = 10
MIN_AGREEING_FRACTION = 0.9
#: The daily rule, for a pair whose peaks are too few to settle it: this many shared days of
#: daily mean flow, with MIN_AGREEING_FRACTION of them agreeing.
MIN_SHARED_DAYS = 365
#: Peaks dated this many days apart or fewer are taken as one event reported differently.
NEAR_DAYS = 3

PAIRED_COLUMNS = (
    "calendar_year",
    "water_year",
    "usgs_date",
    "usgs_cfs",
    "usgs_code",
    "wsc_date",
    "wsc_cfs",
    "wsc_symbol",
    "ratio",
    "agreement",
)


@lru_cache(maxsize=1)
def _crosswalk() -> pd.DataFrame:
    path = Path(str(resources.files("flowfreq") / "data" / CROSSWALK_FILE))
    return pd.read_csv(path, dtype={"usgs_site": str, "wsc_station": str}, keep_default_na=False)


def load_crosswalk() -> pd.DataFrame:
    """The checked pairs.

    Columns: ``usgs_site, wsc_station, usgs_name, wsc_name, basin, checked`` (the date the
    counts were made), ``n_usgs, n_wsc, n_same_date, n_agree`` (peaks), ``basis`` (``peaks``,
    or ``daily`` for a pair listed on its daily flows because its shared peaks are too few
    or too rounded to meet the peak rule), ``n_daily_shared, n_daily_agree`` (filled for a
    ``daily`` pair) and ``note``.
    """
    return _crosswalk().copy()


def wsc_for(usgs_site: object) -> Optional[str]:
    """The WSC station number of a USGS gage, or ``None`` if it is not in the list."""
    table = _crosswalk()
    match = table.loc[table["usgs_site"] == normalize_site_no(usgs_site), "wsc_station"]
    return None if match.empty else str(match.iloc[0])


def usgs_for(wsc_station: str) -> Optional[str]:
    """The USGS site number of a WSC station, or ``None`` if it is not in the list."""
    table = _crosswalk()
    match = table.loc[table["wsc_station"] == str(wsc_station).strip().upper(), "usgs_site"]
    return None if match.empty else str(match.iloc[0])


def _dated(peaks: pd.DataFrame, what: str) -> pd.DataFrame:
    for column in ("peak_date", "peak_flow_cfs"):
        if column not in peaks.columns:
            raise KeyError(f"{what} peaks have no {column!r} column")
    frame = peaks.dropna(subset=["peak_date", "peak_flow_cfs"]).copy()
    frame["_date"] = pd.to_datetime(frame["peak_date"]).dt.tz_localize(None).dt.normalize()
    return frame.sort_values("_date").reset_index(drop=True)


def _agree(usgs_cfs: float, wsc_cfs: float) -> bool:
    return bool(abs(usgs_cfs - wsc_cfs) <= AGREEMENT_RTOL * abs(wsc_cfs))


def compare_peaks(usgs_peaks: pd.DataFrame, wsc_peaks: pd.DataFrame) -> Dict[str, int]:
    """Count the peaks two records share: the numbers behind the listing rule.

    Parameters
    ----------
    usgs_peaks, wsc_peaks : pandas.DataFrame
        Peak frames with ``peak_date`` and ``peak_flow_cfs``.

    Returns
    -------
    dict
        ``n_usgs`` and ``n_wsc`` (dated peaks), ``n_same_date`` (peaks on a date both
        records have) and ``n_agree`` (those within 0.5 percent).

    Raises
    ------
    KeyError
        A frame lacks ``peak_date`` or ``peak_flow_cfs``.
    """
    a, b = _dated(usgs_peaks, "USGS"), _dated(wsc_peaks, "WSC")
    both = a.merge(b, on="_date", suffixes=("_usgs", "_wsc"))
    agree = sum(_agree(u, w) for u, w in zip(both["peak_flow_cfs_usgs"], both["peak_flow_cfs_wsc"]))
    return {
        "n_usgs": int(len(a)),
        "n_wsc": int(len(b)),
        "n_same_date": int(len(both)),
        "n_agree": int(agree),
    }


def passes_listing_rule(n_same_date: int, n_agree: int) -> bool:
    """Whether a pair's counts meet the listing rule (10 shared dates, 90 percent agreeing).

    The rule is a check on a pair both agencies already name as one site; it does not make a
    pair on its own.
    """
    return n_same_date >= MIN_SAME_DATE and n_agree >= MIN_AGREEING_FRACTION * n_same_date


def compare_daily(usgs_daily: pd.DataFrame, wsc_daily: pd.DataFrame) -> Dict[str, int]:
    """Count the days two daily records share and how many agree within 0.5 percent.

    Parameters
    ----------
    usgs_daily, wsc_daily : pandas.DataFrame
        Daily mean flows indexed by date, each with a ``flow_cfs`` column.

    Returns
    -------
    dict
        ``n_daily_shared`` and ``n_daily_agree``.

    Raises
    ------
    KeyError
        A frame lacks ``flow_cfs``.
    """
    series = []
    for frame, what in ((usgs_daily, "USGS"), (wsc_daily, "WSC")):
        if "flow_cfs" not in frame.columns:
            raise KeyError(f"{what} daily flows have no 'flow_cfs' column")
        index = pd.DatetimeIndex(frame.index)
        if index.tz is not None:
            index = index.tz_localize(None)
        series.append(pd.Series(frame["flow_cfs"].to_numpy(dtype=float), index=index.normalize()))
    both = pd.concat(series, axis=1, join="inner", keys=["usgs", "wsc"]).dropna()
    agree = (both["usgs"] - both["wsc"]).abs() <= AGREEMENT_RTOL * both["wsc"].abs()
    return {"n_daily_shared": int(len(both)), "n_daily_agree": int(agree.sum())}


def passes_daily_rule(n_daily_shared: int, n_daily_agree: int) -> bool:
    """Whether a pair's daily counts meet the daily rule (a year of shared days, 90 percent)."""
    return (
        n_daily_shared >= MIN_SHARED_DAYS
        and n_daily_agree >= MIN_AGREEING_FRACTION * n_daily_shared
    )


class _Peak(NamedTuple):
    date: pd.Timestamp
    cfs: float
    code: str


def _events(frame: pd.DataFrame, code_column: str) -> List[_Peak]:
    codes = frame[code_column] if code_column in frame.columns else None
    return [
        _Peak(
            pd.Timestamp(date),
            float(cfs),
            "" if codes is None or pd.isna(codes.iloc[i]) else str(codes.iloc[i]),
        )
        for i, (date, cfs) in enumerate(zip(frame["_date"], frame["peak_flow_cfs"]))
    ]


def _row(usgs: Optional[_Peak], wsc: Optional[_Peak], agreement: str) -> Dict[str, Any]:
    water = usgs.date if usgs is not None else wsc.date if wsc is not None else None
    calendar = wsc.date if wsc is not None else usgs.date if usgs is not None else None
    assert water is not None and calendar is not None
    return {
        "calendar_year": int(calendar.year),
        "water_year": int(water.year + (water.month >= 10)),
        "usgs_date": pd.NaT if usgs is None else usgs.date,
        "usgs_cfs": np.nan if usgs is None else usgs.cfs,
        "usgs_code": "" if usgs is None else usgs.code,
        "wsc_date": pd.NaT if wsc is None else wsc.date,
        "wsc_cfs": np.nan if wsc is None else wsc.cfs,
        "wsc_symbol": "" if wsc is None else wsc.code,
        "ratio": np.nan if usgs is None or wsc is None else usgs.cfs / wsc.cfs,
        "agreement": agreement,
    }


def paired_peaks(
    site: str,
    *,
    usgs_peaks: Optional[pd.DataFrame] = None,
    wsc_peaks: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Both agencies' annual peaks at a boundary gage, side by side, one row per event.

    Parameters
    ----------
    site : str
        Either number of a listed pair: the USGS site or the WSC station.
    usgs_peaks, wsc_peaks : pandas.DataFrame, optional
        The two peak frames, if already in hand. One that is not given is downloaded
        (``USGSgage.download_peak_flow`` and ``WSCGage.download_peak_flow``).

    Returns
    -------
    pandas.DataFrame
        Sorted by date. Columns: ``calendar_year`` and ``water_year`` (October-September) of
        the event; ``usgs_date, usgs_cfs, usgs_code``; ``wsc_date, wsc_cfs, wsc_symbol``;
        ``ratio`` (USGS over WSC); and ``agreement``:

        - ``same``: the same date and within 0.5 percent.
        - ``differ``: one event (dates 3 days apart or fewer) with a different date or flow.
        - ``different_event``: the two records' peaks of one calendar year are more than
          3 days apart. Usually the two year definitions picking different floods.
        - ``usgs_only``, ``wsc_only``: no counterpart. A USGS peak with no date is left out.

        ``attrs`` has ``usgs_site``, ``wsc_station`` and ``counts``
        (:func:`compare_peaks`).

    Raises
    ------
    ValueError
        ``site`` is not in the crosswalk.

    Notes
    -----
    Nothing is merged or relabelled. A WSC peak is a calendar-year maximum and a USGS peak a
    water-year maximum: a ``wsc_only`` October flood may be absent from the USGS list only
    because a larger flood fell in the same water year.
    """
    text = str(site).strip().upper()
    if is_wsc_station(text):
        wsc_station, usgs_site = text, usgs_for(text)
    else:
        usgs_site = normalize_site_no(site)
        wsc_station = wsc_for(usgs_site)  # type: ignore[assignment]
    if usgs_site is None or wsc_station is None:
        raise ValueError(f"{site!r} is not in the USGS-WSC crosswalk")

    if usgs_peaks is None:
        from flowfreq.usgs import USGSgage

        usgs_peaks = USGSgage(usgs_site).download_peak_flow(site_metadata=False)
    if wsc_peaks is None:
        from flowfreq.wsc import WSCGage

        wsc_peaks = WSCGage(wsc_station).download_peak_flow()

    left = dict(enumerate(_events(_dated(usgs_peaks, "USGS"), "qualification_code")))
    right = dict(enumerate(_events(_dated(wsc_peaks, "WSC"), "source_symbol")))
    rows = []

    # One event: the nearest WSC peak within NEAR_DAYS of each USGS peak.
    for i in list(left):
        gaps = {j: abs((w.date - left[i].date).days) for j, w in right.items()}
        if not gaps:
            break
        best = min(gaps, key=lambda j: gaps[j])
        if gaps[best] > NEAR_DAYS:
            continue
        u, w = left.pop(i), right.pop(best)
        same = u.date == w.date and _agree(u.cfs, w.cfs)
        rows.append(_row(u, w, "same" if same else "differ"))

    # Different events of one calendar year.
    by_year = {w.date.year: j for j, w in right.items()}
    for i in list(left):
        j = by_year.get(left[i].date.year)
        if j is not None and j in right:
            rows.append(_row(left.pop(i), right.pop(j), "different_event"))

    rows += [_row(u, None, "usgs_only") for u in left.values()]
    rows += [_row(None, w, "wsc_only") for w in right.values()]

    table = pd.DataFrame(rows, columns=list(PAIRED_COLUMNS))
    order = table["usgs_date"].fillna(table["wsc_date"])
    table = table.iloc[np.argsort(order.to_numpy(), kind="stable")].reset_index(drop=True)
    table.attrs.update(
        usgs_site=usgs_site, wsc_station=wsc_station, counts=compare_peaks(usgs_peaks, wsc_peaks)
    )
    return table
