"""Bulletin 17C at every gage of a state, beside the state report's published values.

:func:`run_state` fits each catalog gage with its regional skew and returns one row per
gage: a fit, or the reason there is none. :func:`compare_with_published` pairs the result
with a report's at-site appendix. Peaks come from the caller, from a directory of saved
files, or, with ``fetch=True``, from the Water Data API one gage at a time, each saved as
it arrives so a stopped run resumes where it was. StreamStats is never called.

A report's appendix holds an analyst's choices (perception thresholds, dropped peaks, the
last year of data) that this cannot know. Give them through ``overrides`` and
``through_year``; an unexplained difference is a question to look into, not an error.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

import numpy as np
import pandas as pd

from .aep import match_aep
from .catalog import load_catalog, select
from .core import normalize_site_no
from .peak_sources import PeakDataBackend, get_backend
from .regional_skew import RegionalSkewUnavailable, regional_skew_at_huc
from .regulation import RegulatedRecordError
from .workflow import run_ffa

logger = logging.getLogger(__name__)

FITTED = "fitted"
REFUSED = "refused"
#: ``overrides`` keys taken here; any other is an argument of :func:`~flowfreq.workflow.run_ffa`.
_OWN_KEYS = ("why", "through_year", "drop_years")


@dataclass(frozen=True)
class GageRun:
    """One gage of a statewide run.

    ``result`` is :func:`~flowfreq.workflow.run_ffa`'s dictionary, ``None`` when
    ``status`` is ``"refused"``; ``reason`` then says why. ``override`` is the caller's
    stated reason for treating this gage differently.
    """

    site_no: str
    site_name: str
    status: str
    reason: str = ""
    n_peaks: int = 0
    first_year: Optional[int] = None
    last_year: Optional[int] = None
    override: str = ""
    result: Optional[Dict[str, Any]] = None


@dataclass(frozen=True)
class StateRun:
    """A statewide run: every selected gage, fitted or refused."""

    state: str
    rows: List[GageRun]

    def table(self, aeps: Sequence[float] = (0.5, 0.2, 0.1, 0.04, 0.02, 0.01, 0.002)) -> Any:
        """One row per gage, indexed by ``site_no``, with a flow column per AEP (cfs).

        Parameters
        ----------
        aeps : sequence of float

        Returns
        -------
        pandas.DataFrame
            ``site_name``, ``status``, ``reason``, ``override``, ``n_peaks``,
            ``first_year``, ``last_year``, ``skew_station``, ``skew_used`` and the
            AEP columns, NaN for a refused gage.
        """
        records = []
        for row in self.rows:
            record: Dict[Any, Any] = {
                "site_no": row.site_no,
                "site_name": row.site_name,
                "status": row.status,
                "reason": row.reason,
                "override": row.override,
                "n_peaks": row.n_peaks,
                "first_year": row.first_year,
                "last_year": row.last_year,
                "skew_station": np.nan,
                "skew_used": np.nan,
            }
            flows = [np.nan] * len(aeps)
            if row.result is not None:
                record["skew_station"] = row.result["parameters"]["skew_station"]
                record["skew_used"] = row.result["parameters"]["skew_used"]
                fit = row.result["b17c"].compute_quantiles(aep=np.asarray(aeps, dtype=float))
                flows = [float(q) for q in fit["flow_cfs"]]
            record.update(zip((float(a) for a in aeps), flows))
            records.append(record)
        columns = None if records else ["site_no", "status", "reason", *map(float, aeps)]
        return pd.DataFrame(records, columns=columns).set_index("site_no")


def _cached(cache: Path, site_no: str) -> Path:
    return cache / f"{site_no}.csv"


def _peaks(
    site_no: str,
    peaks: Optional[Mapping[str, pd.DataFrame]],
    cache: Optional[Path],
    backend: Optional[PeakDataBackend],
) -> Optional[pd.DataFrame]:
    """The gage's peaks from the caller, the cache or the service; None when none has them."""
    if peaks is not None and site_no in peaks:
        return peaks[site_no]
    if cache is not None and _cached(cache, site_no).exists():
        return pd.read_csv(
            _cached(cache, site_no), dtype={"qualification_code": str}, keep_default_na=True
        )
    if backend is None:
        return None
    frame = backend.fetch_peaks(site_no)
    if cache is not None:
        partial = _cached(cache, site_no).with_suffix(".part")
        frame.to_csv(partial, index=False)
        partial.replace(_cached(cache, site_no))
    return frame


def _trimmed(
    frame: pd.DataFrame, through_year: Optional[int], override: Mapping[str, Any]
) -> pd.DataFrame:
    """The peaks with a flow, through the cutoff year, less the override's dropped years."""
    last = override.get("through_year", through_year)
    frame = frame[frame["peak_flow_cfs"].notna()]
    if last is not None:
        frame = frame[frame["water_year"] <= int(last)]
    frame = frame[~frame["water_year"].isin(list(override.get("drop_years", ())))]
    return frame.sort_values("water_year")


def _checked_overrides(
    overrides: Optional[Mapping[str, Mapping[str, Any]]], known: Sequence[str], normalize: Any
) -> Dict[str, Mapping[str, Any]]:
    """Overrides keyed by normalized station number; each must name a gage and say why."""
    chosen = {normalize(k): v for k, v in (overrides or {}).items()}
    unknown = set(chosen) - set(known)
    if unknown:
        raise ValueError(f"overrides name gages not in the run: {sorted(unknown)}")
    unexplained = sorted(k for k, v in chosen.items() if not str(v.get("why", "")).strip())
    if unexplained:
        raise ValueError(f"overrides need a 'why': {unexplained}")
    return chosen


def _fit(
    gage: Mapping[str, Any],
    frame: pd.DataFrame,
    min_years: int,
    through_year: Optional[int],
    override: Mapping[str, Any],
) -> GageRun:
    site_no, name = str(gage["site_no"]), str(gage["site_name"])
    why = str(override.get("why", ""))
    frame = _trimmed(frame, through_year, override)
    n = len(frame)
    if n < min_years:
        return GageRun(
            site_no, name, REFUSED, f"{n} peaks, fewer than {min_years}", n, override=why
        )
    years = frame["water_year"].to_numpy(dtype=int)
    span = (n, int(years[0]), int(years[-1]), why)
    kwargs: Dict[str, Any] = {k: v for k, v in override.items() if k not in _OWN_KEYS}
    try:
        if not {"regional_skew", "station_skew_only", "use_default_skew"} & set(kwargs):
            area = float(gage["drainage_area_sqmi"])
            regional = regional_skew_at_huc(
                str(gage["huc8"]),
                str(gage["state"]),
                point=(float(gage["latitude"]), float(gage["longitude"])),
                site_no=site_no,
                drainage_area_sqmi=area if math.isfinite(area) else None,
            )
            kwargs["regional_skew"] = regional.skew
            kwargs["regional_skew_se"] = math.sqrt(regional.skew_mse)
        if "qualification_code" in frame:
            codes = frame["qualification_code"]
            kwargs.setdefault("peak_codes", codes.where(codes.notna(), "").tolist())
        kwargs.setdefault("stationarity", False)
        result = run_ffa(
            frame["peak_flow_cfs"].to_numpy(dtype=float), years, site_no=site_no, **kwargs
        )
    except (RegulatedRecordError, RegionalSkewUnavailable) as exc:
        return GageRun(site_no, name, REFUSED, str(exc), *span)
    if result["error"]:
        return GageRun(site_no, name, REFUSED, str(result["error"]), *span)
    return GageRun(site_no, name, FITTED, "", *span, result=result)


def run_state(
    state: str,
    *,
    catalog: Optional[pd.DataFrame] = None,
    peaks: Optional[Mapping[str, pd.DataFrame]] = None,
    min_years: int = 10,
    through_year: Optional[int] = None,
    overrides: Optional[Mapping[str, Mapping[str, Any]]] = None,
    cache_dir: Union[str, Path, None] = None,
    fetch: bool = False,
    backend: Optional[PeakDataBackend] = None,
) -> StateRun:
    """Fit Bulletin 17C at every catalog gage of a state.

    Parameters
    ----------
    state : str
        Two-letter postal code.
    catalog : pandas.DataFrame, optional
        The gages to run, as :func:`flowfreq.catalog.load_catalog` returns them;
        default the bundled catalog. Pass a subset to run part of a state.
    peaks : mapping of str to pandas.DataFrame, optional
        Peaks by station number, with the columns of
        :data:`flowfreq.peak_sources.PEAK_COLUMNS` (codes and dates optional).
    min_years : int, default 10
        Fewest peaks to fit.
    through_year : int, optional
        Last water year used, for comparison with a report's cutoff.
    overrides : mapping of str to mapping, optional
        Per station number: ``why`` (required, one line), and any of
        ``through_year``, ``drop_years`` and :func:`~flowfreq.workflow.run_ffa`'s
        keywords (``perception_thresholds``, ``allow_regulated``, a regional skew).
    cache_dir : path, optional
        Directory of saved peaks, one ``<station>.csv`` each; read before any
        request, and written to when fetching.
    fetch : bool, default False
        Ask the peak service for a gage found in neither ``peaks`` nor
        ``cache_dir``. Without it such a gage is refused.
    backend : PeakDataBackend, optional
        The service; default the Water Data API.

    Returns
    -------
    StateRun
        One row per selected gage, in catalog order.

    Raises
    ------
    ValueError
        An override has no ``why``, or names a gage not in the run.
    requests.RequestException
        The peak service refused (403, 429) or could not be reached. The run stops:
        what was fetched is in ``cache_dir``, and the same call resumes from there.
    """
    gages = select(load_catalog() if catalog is None else catalog, state=state)
    chosen = _checked_overrides(overrides, list(gages["site_no"]), normalize_site_no)
    cache = Path(cache_dir) if cache_dir is not None else None
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    source = (backend or get_backend()) if fetch else None
    given = None if peaks is None else {normalize_site_no(k): v for k, v in peaks.items()}

    rows = []
    for record in gages.to_dict("records"):
        gage = {str(k): v for k, v in record.items()}
        site_no, name = str(gage["site_no"]), str(gage["site_name"])
        try:
            frame = _peaks(site_no, given, cache, source)
        except ValueError as exc:  # the service answered, without a usable record
            rows.append(GageRun(site_no, name, REFUSED, f"no usable peaks: {exc}"))
            continue
        if frame is None:
            rows.append(GageRun(site_no, name, REFUSED, "no peaks supplied"))
            continue
        rows.append(_fit(gage, frame, min_years, through_year, chosen.get(site_no, {})))
        logger.info("%s %s: %s", state, site_no, rows[-1].status)
    return StateRun(state.upper(), rows)


#: ``overrides`` keys :func:`run_province` takes itself.
_PROVINCE_KEYS = _OWN_KEYS + ("allow_regulated",)


def _fit_station(
    station: str,
    name: str,
    frame: pd.DataFrame,
    min_years: int,
    through_year: Optional[int],
    override: Mapping[str, Any],
) -> GageRun:
    why = str(override.get("why", ""))
    frame = _trimmed(frame, through_year, override)
    n = len(frame)
    if n < min_years:
        return GageRun(
            station, name, REFUSED, f"{n} peaks, fewer than {min_years}", n, override=why
        )
    years = frame["water_year"].to_numpy(dtype=int)
    span = (n, int(years[0]), int(years[-1]), why)
    kwargs: Dict[str, Any] = {k: v for k, v in override.items() if k not in _PROVINCE_KEYS}
    if not {"regional_skew", "station_skew_only", "use_default_skew"} & set(kwargs):
        kwargs["station_skew_only"] = True  # no Canadian regional skew is published
    kwargs.setdefault("stationarity", False)
    # No site_no: run_ffa's regulation screen is for USGS numbers; HYDAT's flag was applied.
    result = run_ffa(frame["peak_flow_cfs"].to_numpy(dtype=float), years, **kwargs)
    if result["error"]:
        return GageRun(station, name, REFUSED, str(result["error"]), *span)
    return GageRun(station, name, FITTED, "", *span, result=result)


def run_province(
    province: str,
    *,
    stations: Optional[pd.DataFrame] = None,
    peaks: Optional[Mapping[str, pd.DataFrame]] = None,
    min_years: int = 10,
    through_year: Optional[int] = None,
    overrides: Optional[Mapping[str, Mapping[str, Any]]] = None,
    cache_dir: Union[str, Path, None] = None,
    fetch: bool = False,
    backend: Optional[PeakDataBackend] = None,
    allow_regulated: bool = False,
    reference_network_only: bool = False,
) -> StateRun:
    """Fit Bulletin 17C at every HYDAT station of a province or territory.

    The Canadian counterpart of :func:`run_state`, with three differences. The stations
    come from HYDAT's list (:func:`flowfreq.wsc.load_stations`). A station HYDAT flags
    regulated is a refused row, unless allowed. And each fit uses the station skew alone,
    because no Canadian agency publishes a regional skew; pass one through ``overrides``.

    HYDAT's annual peaks are by calendar year: the ``water_year`` of each peak is its
    calendar year, and ``through_year`` cuts on it.

    Parameters
    ----------
    province : str
        Two-letter code as HYDAT writes it (``BC``, ``AB``, ..., ``YT``, ``NT``, ``NU``).
    stations : pandas.DataFrame, optional
        The stations to run, as :func:`flowfreq.wsc.load_stations` returns them; default
        the shipped list. Pass a subset to run part of a province.
    peaks : mapping of str to pandas.DataFrame, optional
        Peaks by station number, with ``water_year`` and ``peak_flow_cfs`` columns.
    min_years : int, default 10
        Fewest peaks to fit.
    through_year : int, optional
        Last year used, for comparison with a report's cutoff.
    overrides : mapping of str to mapping, optional
        Per station number: ``why`` (required, one line), and any of ``through_year``,
        ``drop_years``, ``allow_regulated`` and :func:`~flowfreq.workflow.run_ffa`'s
        keywords (a regional skew, perception thresholds).
    cache_dir : path, optional
        Directory of saved peaks, one ``<station>.csv`` each; read before any request, and
        written to when fetching.
    fetch : bool, default False
        Ask the peak service for a station found in neither ``peaks`` nor ``cache_dir``.
        Without it such a station is refused.
    backend : PeakDataBackend, optional
        The service; default ``hydat-geomet``.
    allow_regulated : bool, default False
        Fit stations HYDAT flags regulated, for every station of the run.
    reference_network_only : bool, default False
        Run only Reference Hydrometric Basin Network stations.

    Returns
    -------
    StateRun
        One row per selected station, in station-number order; ``state`` is the province.

    Raises
    ------
    ValueError
        No station of that province, an override with no ``why``, or one naming a station
        not in the run.
    requests.RequestException
        The peak service refused or could not be reached. The run stops: what was fetched
        is in ``cache_dir``, and the same call resumes from there.
    """
    from .wsc import load_stations  # wsc imports peak_sources; keep statewide's import light

    code = str(province).strip().upper()
    listed = load_stations() if stations is None else stations
    chosen_stations = listed[listed["province"] == code].sort_index()
    if reference_network_only:
        chosen_stations = chosen_stations[chosen_stations["rhbn"] == 1]
    if chosen_stations.empty:
        raise ValueError(f"no HYDAT station in province {code!r}")
    chosen = _checked_overrides(overrides, list(chosen_stations.index), lambda k: str(k).upper())
    cache = Path(cache_dir) if cache_dir is not None else None
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    source = (backend or get_backend("hydat-geomet")) if fetch else None
    given = None if peaks is None else {str(k).upper(): v for k, v in peaks.items()}

    rows = []
    for station, record in chosen_stations.iterrows():
        station, name = str(station), str(record["name"])
        override = chosen.get(station, {})
        regulated = record["regulated"]
        if regulated == 1 and not (allow_regulated or override.get("allow_regulated")):
            since = record["regulated_from"]
            when = f" since {int(since)}" if pd.notna(since) else ""
            rows.append(GageRun(station, name, REFUSED, f"HYDAT flags the record regulated{when}"))
            continue
        try:
            frame = _peaks(station, given, cache, source)
        except ValueError as exc:  # the service answered, without a usable record
            rows.append(GageRun(station, name, REFUSED, f"no usable peaks: {exc}"))
            continue
        if frame is None:
            rows.append(GageRun(station, name, REFUSED, "no peaks supplied"))
            continue
        rows.append(_fit_station(station, name, frame, min_years, through_year, override))
        logger.info("%s %s: %s", code, station, rows[-1].status)
    return StateRun(code, rows)


def _aep_columns(frame: pd.DataFrame) -> Dict[float, Any]:
    out: Dict[float, Any] = {}
    for column in frame.columns:
        try:
            out[float(column)] = column
        except (TypeError, ValueError):
            continue
    return out


def compare_with_published(table: pd.DataFrame, published: pd.DataFrame) -> pd.DataFrame:
    """Set a statewide table beside a report's at-site appendix.

    Parameters
    ----------
    table : pandas.DataFrame
        :meth:`StateRun.table`.
    published : pandas.DataFrame
        Indexed by station number, one column per AEP (cfs).

    Returns
    -------
    pandas.DataFrame
        One row per station in either table and published AEP: ``site_no``, ``aep``
        (as published), ``flow``, ``published``, ``pct_diff`` and ``note``, which is
        empty where the two are compared and otherwise says why they are not.

    Raises
    ------
    ValueError
        The two tables share no AEP.
    """
    own_cells: Any = table.at
    published_cells: Any = published.at
    ours, theirs = _aep_columns(table), _aep_columns(published)
    pairs = {a: match_aep(ours, a) for a in theirs}
    if not any(v is not None for v in pairs.values()):
        raise ValueError("the two tables share no AEP")
    rows = []
    for site_no in sorted(set(table.index) | set(published.index)):
        for aep, own in pairs.items():
            flow = target = np.nan
            note = ""
            if site_no in published.index:
                target = float(published_cells[site_no, theirs[aep]])
            if site_no not in table.index:
                note = "not in this run"
            elif own_cells[site_no, "status"] != FITTED:
                note = f"refused: {own_cells[site_no, 'reason']}"
            elif own is None:
                note = "this AEP was not computed"
            else:
                flow = float(own_cells[site_no, ours[own]])
            if not note and not math.isfinite(target):
                note = "not published"
            pct = 100.0 * (flow / target - 1.0) if not note and target > 0 else np.nan
            rows.append(
                {
                    "site_no": site_no,
                    "aep": aep,
                    "flow": flow,
                    "published": target,
                    "pct_diff": pct,
                    "note": note,
                }
            )
    return pd.DataFrame(rows)


def beside_regression(table: pd.DataFrame, regression: pd.DataFrame) -> pd.DataFrame:
    """Set a regional regression estimate beside each at-site fit of a run.

    Parameters
    ----------
    table : pandas.DataFrame
        :meth:`StateRun.table`.
    regression : pandas.DataFrame
        Indexed by station number, one column per AEP (cfs), and optionally ``status``
        and ``reason``:
        :func:`flowfreq.regression.british_columbia.estimate_at_stations`'s frame.

    Returns
    -------
    pandas.DataFrame
        One row per station of the run and AEP the two share: ``site_no``, ``aep`` (as
        the regression writes it), ``flow`` (the fit), ``regression``, ``ratio``
        (regression over fit) and ``note``, empty where the two are compared and
        otherwise saying why not. ``attrs`` carries the regression's ``flow_kind``:
        where that is a daily mean, the ratio means something only against a run of
        daily maxima.

    Raises
    ------
    ValueError
        The two tables share no AEP.
    """
    own_cells: Any = table.at
    their_cells: Any = regression.at
    ours, theirs = _aep_columns(table), _aep_columns(regression)
    pairs: Dict[float, float] = {}
    for aep in theirs:
        matched = match_aep(ours, aep)
        if matched is not None:
            pairs[aep] = matched
    if not pairs:
        raise ValueError("the two tables share no AEP")
    rows = []
    for site_no in table.index:
        for aep, own in pairs.items():
            flow = estimate = np.nan
            note = ""
            if own_cells[site_no, "status"] != FITTED:
                note = f"fit refused: {own_cells[site_no, 'reason']}"
            else:
                flow = float(own_cells[site_no, ours[own]])
            if site_no not in regression.index:
                note = note or "no regression estimate"
            else:
                estimate = float(their_cells[site_no, theirs[aep]])
                if not math.isfinite(estimate):
                    reason = their_cells[site_no, "reason"] if "reason" in regression else ""
                    note = note or f"regression refused: {reason}".rstrip(": ")
            ratio = estimate / flow if not note and flow > 0 else np.nan
            rows.append(
                {
                    "site_no": site_no,
                    "aep": aep,
                    "flow": flow,
                    "regression": estimate,
                    "ratio": ratio,
                    "note": note,
                }
            )
    out = pd.DataFrame(rows)
    out.attrs["flow_kind"] = regression.attrs.get("flow_kind", "")
    return out


__all__ = [
    "GageRun",
    "beside_regression",
    "StateRun",
    "compare_with_published",
    "run_province",
    "run_state",
]
