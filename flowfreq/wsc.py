"""Water Survey of Canada (WSC) gages.

:class:`WSCGage` is the Canadian counterpart of :class:`flowfreq.usgs.USGSgage` for the parts
that have a Canadian source: station attributes, annual peaks and daily mean flows, all from
HYDAT. :func:`open_gage` returns one or the other by the shape of the station number.

Station attributes and the regulation flag come from a station list shipped with the package
(``data/hydat_stations.csv.gz``, HYDAT's ``STATIONS`` and ``STN_REGULATION`` tables, built by
``tools/build_hydat_stations.py``). Peaks and daily flows are read from Environment and
Climate Change Canada's GeoMet API.

What a Canadian gage does not have here: regional skew, regression equations, StreamStats,
instantaneous values, and the GAGES-II regulation screen. HYDAT's own regulation flag stands
in for the last (:func:`require_unregulated`).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Dict, Optional, Union

import numpy as np
import pandas as pd

from flowfreq.daily_sources import HydatGeometDailyBackend
from flowfreq.peak_sources import (
    _SQMI_PER_KM2,
    _WSC_STATION,
    HYDAT_ATTRIBUTION,
    HydatGeometBackend,
    _wsc_station,
)
from flowfreq.regulation import RegulatedRecordError

logger = logging.getLogger(__name__)

__all__ = [
    "STATIONS_FILE",
    "WSCGage",
    "WSCStation",
    "instantaneous_peak_ratios",
    "is_wsc_station",
    "load_stations",
    "open_gage",
    "require_unregulated",
    "station_info",
    "stations_meta",
    "water_year_daily_maxima",
]

STATIONS_FILE = "hydat_stations.csv.gz"
_META_FILE = "hydat_stations.meta.json"

#: Fewest daily values a water year needs for its maximum to be reported.
MIN_DAYS = 350


def is_wsc_station(site_no: object) -> bool:
    """Whether ``site_no`` has the form of a WSC station number (``05AE027``)."""
    if not isinstance(site_no, str):
        return False
    return _WSC_STATION.fullmatch(site_no.strip().upper()) is not None


def _data_path(name: str) -> Path:
    return Path(str(resources.files("flowfreq") / "data" / name))


@lru_cache(maxsize=1)
def _stations() -> pd.DataFrame:
    frame = pd.read_csv(_data_path(STATIONS_FILE), dtype={"station": str})
    for column in ("rhbn", "real_time", "regulated", "regulated_from", "regulated_to"):
        frame[column] = frame[column].astype("Int64")
    return frame.set_index("station")


def load_stations() -> pd.DataFrame:
    """HYDAT's station list, indexed by ``station``.

    Columns: ``name, province, status`` (``A`` active, ``D`` discontinued), ``latitude,
    longitude, drainage_area_gross_km2, drainage_area_effective_km2, rhbn`` (1 in the
    Reference Hydrometric Basin Network), ``real_time, regulated`` (1, 0 or missing),
    ``regulated_from, regulated_to``. A copy; :func:`stations_meta` gives the HYDAT date.
    """
    return _stations().copy()


def stations_meta() -> Dict[str, Any]:
    """Where the station list came from: HYDAT version and date, and counts."""
    return dict(json.loads(_data_path(_META_FILE).read_text(encoding="utf-8")))


@dataclass(frozen=True)
class WSCStation:
    """One HYDAT station.

    ``regulated`` is HYDAT's flag: ``True``, ``False``, or ``None`` where HYDAT has none.
    ``regulated_from`` and ``regulated_to`` are the years HYDAT gives for it, often missing.
    ``reference_network`` marks the Reference Hydrometric Basin Network, chosen for natural flow.
    """

    station: str
    name: str
    province: str
    active: bool
    latitude: Optional[float]
    longitude: Optional[float]
    drainage_area_gross_km2: Optional[float]
    drainage_area_effective_km2: Optional[float]
    regulated: Optional[bool]
    regulated_from: Optional[int]
    regulated_to: Optional[int]
    reference_network: bool
    real_time: bool

    @property
    def drainage_area_sqmi(self) -> Optional[float]:
        """Gross drainage area in square miles."""
        if self.drainage_area_gross_km2 is None:
            return None
        return self.drainage_area_gross_km2 * _SQMI_PER_KM2


def _number(value: Any) -> Optional[float]:
    return None if pd.isna(value) else float(value)


def _whole(value: Any) -> Optional[int]:
    return None if pd.isna(value) else int(value)


def station_info(site_no: str) -> WSCStation:
    """A station's attributes from the shipped HYDAT station list. No request is made.

    Raises
    ------
    ValueError
        ``site_no`` is not a WSC station number, or HYDAT's list does not have it.
    """
    station = _wsc_station(site_no)
    stations = _stations()
    if station not in stations.index:
        raise ValueError(
            f"Station {station} is not in HYDAT's station list of "
            f"{stations_meta()['hydat_date']}"
        )
    row = stations.loc[station]
    flag = _whole(row["regulated"])
    return WSCStation(
        station=station,
        name=str(row["name"]),
        province=str(row["province"]),
        active=str(row["status"]) == "A",
        latitude=_number(row["latitude"]),
        longitude=_number(row["longitude"]),
        drainage_area_gross_km2=_number(row["drainage_area_gross_km2"]),
        drainage_area_effective_km2=_number(row["drainage_area_effective_km2"]),
        regulated=None if flag is None else bool(flag),
        regulated_from=_whole(row["regulated_from"]),
        regulated_to=_whole(row["regulated_to"]),
        reference_network=_whole(row["rhbn"]) == 1,
        real_time=_whole(row["real_time"]) == 1,
    )


def require_unregulated(site_no: str, allow_regulated: bool = False) -> WSCStation:
    """Refuse a station HYDAT flags as regulated, as the USGS screen refuses a regulated gage.

    HYDAT's flag is one value per station, with the first regulated year where known. It
    says nothing of how much the peaks are affected, and it has no urbanization part.

    Parameters
    ----------
    site_no : str
        WSC station number.
    allow_regulated : bool, default False
        Return the station although it is flagged regulated.

    Returns
    -------
    WSCStation
        A station with no flag at all proceeds, with a warning.

    Raises
    ------
    flowfreq.regulation.RegulatedRecordError
        The station is flagged regulated and ``allow_regulated`` is False.
    ValueError
        ``site_no`` is not a WSC station number or is not in HYDAT's list.
    """
    info = station_info(site_no)
    if info.regulated is None:
        logger.warning(
            "Station %s has no regulation flag in HYDAT; proceeding without a regulation check",
            info.station,
        )
    elif info.regulated and not allow_regulated:
        since = "" if info.regulated_from is None else f" since {info.regulated_from}"
        raise RegulatedRecordError(
            f"Station {info.station} ({info.name}) is flagged regulated in HYDAT{since}. "
            "A frequency fit of a regulated record describes the regulated river, not the "
            "natural one; pass allow_regulated=True to fit it anyway."
        )
    return info


def water_year_daily_maxima(daily: pd.DataFrame, min_days: int = MIN_DAYS) -> pd.DataFrame:
    """Annual maxima of daily mean flow by October-September water year, as a peak frame.

    HYDAT keeps its annual maxima by calendar year, and instantaneous peaks cannot be moved
    to water years: the largest peak of an October-September year may not be either calendar
    year's maximum. Daily means can, and this does it. A daily mean understates the
    instantaneous peak, by more on a small basin, so every row carries NWIS code ``1``
    (discharge is a maximum daily average).

    Parameters
    ----------
    daily : pandas.DataFrame
        Daily mean flows indexed by date with a ``flow_cfs`` column, and optionally
        ``source_symbol`` (:class:`flowfreq.daily_sources.HydatGeometDailyBackend`'s frame).
    min_days : int, default 350
        Fewest daily values a water year needs. A year with fewer is left out, because its
        largest flow may be among the missing days.

    Returns
    -------
    pandas.DataFrame
        Columns ``water_year, peak_date, peak_flow_cfs, qualification_code, year_basis``
        (``"water"``) and ``source_symbol`` (the symbol on the day of the maximum).

    Raises
    ------
    KeyError
        ``daily`` has no ``flow_cfs`` column.
    ValueError
        No water year has ``min_days`` values.
    """
    if "flow_cfs" not in daily.columns:
        raise KeyError("daily has no 'flow_cfs' column")
    flows = daily["flow_cfs"].dropna()
    index = pd.DatetimeIndex(flows.index)
    water_year = pd.Series(index.year + (index.month >= 10), index=flows.index)
    counts = flows.groupby(water_year).count()
    complete = counts.index[counts >= min_days]
    if len(complete) == 0:
        raise ValueError(f"no complete water year: none has {min_days} daily values")
    keep = water_year.isin(complete)
    when = flows[keep].groupby(water_year[keep]).idxmax()
    symbols = daily["source_symbol"] if "source_symbol" in daily.columns else None
    return pd.DataFrame(
        {
            "water_year": [int(y) for y in when.index],
            "peak_date": pd.to_datetime(when.to_numpy()),
            "peak_flow_cfs": [float(flows.loc[d]) for d in when],
            "qualification_code": "1",
            "year_basis": "water",
            "source_symbol": ["" if symbols is None else str(symbols.loc[d]) for d in when],
        }
    )


def instantaneous_peak_ratios(
    peaks: pd.DataFrame, daily: pd.DataFrame, *, factor: float
) -> pd.DataFrame:
    """Each instantaneous annual peak against the daily mean flow of its day.

    A screen for peaks worth a second look before a frequency fit. An instantaneous peak
    is above its day's mean by a ratio that is fairly steady at one station, so a peak
    several times the station's usual ratio is either an unusual flood (rain on snow, an
    ice or debris surge) or a recording error; the record does not say which. At a few
    British Columbia reference stations such peaks carry the station skew: 08NE006 has
    one at 4.3 times its day's mean where the station's median ratio is 1.26, and its
    skew is 2.52 on instantaneous peaks against 0.86 on the same years' daily maxima.

    Nothing is dropped or corrected: the frame flags, and the caller decides.

    Parameters
    ----------
    peaks : pandas.DataFrame
        Instantaneous peaks with ``water_year``, ``peak_date`` and ``peak_flow_cfs``.
    daily : pandas.DataFrame
        Daily mean flows indexed by date with a ``flow_cfs`` column.
    factor : float
        A peak is flagged where its ratio is more than this many times the station's
        median ratio. No default: it is a judgment about the station. Greater than 1.

    Returns
    -------
    pandas.DataFrame
        One row per peak: ``water_year``, ``peak_date``, ``peak_flow_cfs``,
        ``daily_mean_cfs`` (the largest daily mean on the peak's day or a neighboring
        day, since the two series may count days differently), ``ratio``,
        ``ratio_to_median``, ``flag`` and ``note``. ``flag`` is ``"high ratio"``,
        ``"below daily mean"`` (the peak is under a daily mean of its own day, which
        cannot be) or empty. ``note`` is ``"not compared"`` where the peak has no date
        or no daily flow near it; such a peak has not passed.

    Raises
    ------
    KeyError
        A column is missing.
    ValueError
        ``factor`` is not greater than 1.
    """
    for column in ("water_year", "peak_date", "peak_flow_cfs"):
        if column not in peaks.columns:
            raise KeyError(f"peaks has no {column!r} column")
    if "flow_cfs" not in daily.columns:
        raise KeyError("daily has no 'flow_cfs' column")
    if not float(factor) > 1.0:
        raise ValueError(f"factor must be greater than 1; got {factor!r}")
    flows = daily["flow_cfs"].dropna()
    flows.index = pd.DatetimeIndex(flows.index).normalize()
    flows = flows[flows > 0.0]
    dates = pd.to_datetime(peaks["peak_date"], errors="coerce").dt.normalize()
    day = pd.Timedelta(days=1)
    near = pd.concat(
        [flows.reindex(dates + shift * day).reset_index(drop=True) for shift in (-1, 0, 1)], axis=1
    )
    own_day = flows.reindex(dates).to_numpy(dtype=float)
    out = pd.DataFrame(
        {
            "water_year": peaks["water_year"].to_numpy(),
            "peak_date": dates.to_numpy(),
            "peak_flow_cfs": peaks["peak_flow_cfs"].to_numpy(dtype=float),
            "daily_mean_cfs": near.max(axis=1).to_numpy(dtype=float),
        }
    )
    out["ratio"] = out["peak_flow_cfs"] / out["daily_mean_cfs"]
    median = float(out["ratio"].median()) if out["ratio"].notna().any() else float("nan")
    out["ratio_to_median"] = out["ratio"] / median
    compared = out["ratio"].notna().to_numpy()
    # Below every daily mean of the days around it; the 0.1 percent allows for rounding.
    below = compared & (out["peak_flow_cfs"].to_numpy() < 0.999 * np.nan_to_num(own_day, nan=0.0))
    high = compared & (out["ratio_to_median"].to_numpy() > float(factor))
    out["flag"] = np.where(below, "below daily mean", np.where(high, "high ratio", ""))
    out["note"] = np.where(compared, "", "not compared")
    return out


class WSCGage:
    """A Water Survey of Canada station: attributes, annual peaks and daily mean flows.

    The counterpart of :class:`flowfreq.usgs.USGSgage` for what HYDAT publishes. Attributes
    come from the shipped station list, so creating a gage makes no request.

    Parameters
    ----------
    site_no : str
        WSC station number, such as ``"05AE027"``.

    Raises
    ------
    ValueError
        ``site_no`` is not a WSC station number or is not in HYDAT's station list.

    Notes
    -----
    Peaks are HYDAT's calendar-year maxima (``year_basis`` says so);
    :func:`water_year_daily_maxima` gives October-September maxima of the daily flows.
    Contains information licensed under the Open Government Licence - Canada.
    """

    agency = "WSC"
    attribution = HYDAT_ATTRIBUTION

    def __init__(self, site_no: str) -> None:
        self.info = station_info(site_no)
        self._peak_data: Optional[pd.DataFrame] = None
        self._daily_data: Optional[pd.DataFrame] = None

    @property
    def site_no(self) -> str:
        """The WSC station number."""
        return self.info.station

    @property
    def site_name(self) -> str:
        """The station name as HYDAT writes it."""
        return self.info.name

    @property
    def drainage_area(self) -> Optional[float]:
        """Gross drainage area in square miles, as ``USGSgage.drainage_area`` is."""
        return self.info.drainage_area_sqmi

    @property
    def latitude(self) -> Optional[float]:
        """Latitude in decimal degrees."""
        return self.info.latitude

    @property
    def longitude(self) -> Optional[float]:
        """Longitude in decimal degrees."""
        return self.info.longitude

    @property
    def province(self) -> str:
        """Province, territory or (for a boundary station) US state code."""
        return self.info.province

    @property
    def regulated(self) -> Optional[bool]:
        """HYDAT's regulation flag, or ``None`` where it has none."""
        return self.info.regulated

    @property
    def peak_data(self) -> Optional[pd.DataFrame]:
        """The last downloaded peaks, or ``None``."""
        return self._peak_data

    @property
    def daily_data(self) -> Optional[pd.DataFrame]:
        """The last downloaded daily flows, or ``None``."""
        return self._daily_data

    def download_peak_flow(self, daily_max_fill: bool = False, timeout: float = 60) -> pd.DataFrame:
        """Annual maximum instantaneous discharges (calendar years), in cfs.

        See :class:`flowfreq.peak_sources.HydatGeometBackend` for the frame and for
        ``daily_max_fill``.
        """
        backend = HydatGeometBackend(timeout=timeout, daily_max_fill=daily_max_fill)
        self._peak_data = backend.fetch_peaks(self.site_no).reset_index(drop=True)
        return self._peak_data

    def download_daily_flow(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        *,
        timeout: float = 60,
        keep_symbols: bool = True,
    ) -> pd.DataFrame:
        """Daily mean flows in cfs, indexed by date.

        See :class:`flowfreq.daily_sources.HydatGeometDailyBackend` for the frame.
        """
        backend = HydatGeometDailyBackend(timeout=timeout, keep_symbols=keep_symbols)
        self._daily_data = backend.fetch_daily(self.site_no, start_date, end_date)
        return self._daily_data


def open_gage(site_no: object) -> Union[WSCGage, Any]:
    """A gage object for a station number: :class:`WSCGage` for a WSC number, else ``USGSgage``.

    The two share ``site_no``, ``site_name``, ``drainage_area``, ``latitude``, ``longitude``,
    ``download_peak_flow``, ``download_daily_flow``, ``peak_data`` and ``daily_data``. The
    rest of ``USGSgage`` has no Canadian source.
    """
    if is_wsc_station(site_no):
        return WSCGage(str(site_no))
    # Deferred: usgs imports peak_sources, which this module imports too.
    from flowfreq.usgs import USGSgage

    return USGSgage(site_no)  # type: ignore[arg-type]
