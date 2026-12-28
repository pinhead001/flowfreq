"""Daily mean flows from sources other than the USGS.

``USGSgage.download_daily_flow`` returns daily mean flows indexed by ``date`` with one
column, ``flow_cfs``, and every daily tool in flowfreq takes that frame. A backend here
returns the same frame for another agency's gage, so the tools run on it unchanged.

``hydat-geomet`` reads Water Survey of Canada stations from Environment and Climate Change
Canada's GeoMet API, the route :class:`flowfreq.peak_sources.HydatGeometBackend` takes for
annual peaks.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Protocol, Type, runtime_checkable

import pandas as pd
import requests

from flowfreq.peak_sources import (
    _GEOMET_PAGE_LIMIT,
    _GEOMET_SERVICE,
    HYDAT_ATTRIBUTION,
    _cms_to_cfs,
    _wsc_station,
)

logger = logging.getLogger(__name__)

__all__ = [
    "DAILY_COLUMNS",
    "GEOMET_DAILY_MEAN_URL",
    "HYDAT_DAILY_SYMBOLS",
    "DailyDataBackend",
    "HydatGeometDailyBackend",
    "get_daily_backend",
]

GEOMET_DAILY_MEAN_URL = "https://api.weather.gc.ca/collections/hydrometric-daily-mean/items"

#: Columns of a daily frame that keeps the source's symbol. ``flow_cfs`` alone is the frame
#: ``USGSgage.download_daily_flow`` returns.
DAILY_COLUMNS = ("flow_cfs", "source_symbol")

#: The symbols HYDAT puts on a daily discharge. Any other is refused, not guessed at.
HYDAT_DAILY_SYMBOLS = frozenset({"Ice Conditions", "Estimated", "Partial Day", "Dry"})

_REQUEST_TIMEOUT_S = 60.0


@runtime_checkable
class DailyDataBackend(Protocol):
    """A source of daily mean flows."""

    name: str

    def fetch_daily(
        self, site_no: str, start_date: Optional[str] = None, end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """Daily mean flows indexed by ``date``, with a ``flow_cfs`` column."""
        ...  # pylint: disable=unnecessary-ellipsis


def _iso_date(value: Optional[str], name: str) -> Optional[str]:
    if value is None:
        return None
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name}={value!r} is not a date") from None
    if pd.isna(stamp):
        raise ValueError(f"{name}={value!r} is not a date")
    return str(stamp.date())


class HydatGeometDailyBackend:
    """Water Survey of Canada daily mean flows, from ECCC's MSC GeoMet OGC API.

    The service publishes HYDAT, the national archive, and needs no key. Checked 2026-12-28
    on St. Mary River at International Boundary (05AE027), which USGS publishes as 05020500:
    of 11,320 days on both records for 1990-2020, 11,217 agree within 0.5 percent.

    The frame is the one ``USGSgage.download_daily_flow`` returns, with two differences:

    - **Flows are converted** from m3/s to cfs (:data:`flowfreq.peak_sources.CFS_PER_CMS`).
    - **HYDAT's symbol is kept** in ``source_symbol`` (``Ice Conditions``, ``Estimated``,
      ``Partial Day``, ``Dry``, or empty). No day is dropped, filled or changed for its
      symbol: an ice-affected day keeps the published value. At 05AE027 a quarter of the days
      are ``Ice Conditions``, so winter low flows there are estimates.

    A day with no published value is absent, not NaN, as on the USGS backends.

    Canadian reports summarise by calendar year. flowfreq's daily tools default to the
    October-September water year; pass their year type to follow a Canadian report.

    Parameters
    ----------
    timeout : float, default 60
        Per-request timeout, seconds.
    keep_symbols : bool, default True
        Keep the ``source_symbol`` column. ``False`` returns ``flow_cfs`` alone.

    Notes
    -----
    Contains information licensed under the Open Government Licence - Canada
    (:data:`flowfreq.peak_sources.HYDAT_ATTRIBUTION`).
    """

    name = "hydat-geomet"

    def __init__(self, timeout: float = _REQUEST_TIMEOUT_S, keep_symbols: bool = True) -> None:
        self.timeout = timeout
        self.keep_symbols = keep_symbols

    def fetch_daily(
        self, site_no: str, start_date: Optional[str] = None, end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """Download a station's daily mean discharges.

        Parameters
        ----------
        site_no : str
            Water Survey of Canada station number, such as ``"05AE027"``.
        start_date, end_date : str, optional
            ISO dates bounding the request. Both default to the full period of record.

        Returns
        -------
        pandas.DataFrame
            Indexed by ``date`` (naive calendar day), columns ``flow_cfs`` and, unless
            ``keep_symbols`` is off, ``source_symbol``. ``attrs`` carries ``attribution`` and
            ``units_source`` (``"m3/s"``).

        Raises
        ------
        ValueError
            ``site_no`` is not a WSC station number; a date does not parse or the start is
            after the end; the station has no daily discharge in the period; a discharge is
            negative; or a symbol is not one of :data:`HYDAT_DAILY_SYMBOLS`.
        requests.RequestException
            The request failed, a page was short, a date came twice or a row belongs to
            another station.
        """
        station = _wsc_station(site_no)
        start = _iso_date(start_date, "start_date")
        end = _iso_date(end_date, "end_date")
        if start is not None and end is not None and start > end:
            raise ValueError(f"start_date {start} is after end_date {end}")

        # Deferred: waterdata imports usgs, which imports peak_sources. The USGS API key is
        # not sent: this is another agency's host.
        from flowfreq.waterdata import _get_all_features

        params: Dict[str, Any] = {
            "f": "json",
            "skipGeometry": "true",
            "limit": _GEOMET_PAGE_LIMIT,
            "STATION_NUMBER": station,
            # Without a sort this service's pages overlap: rows come twice and others not at
            # all. A full record is several pages.
            "sortby": "DATE",
            "properties": "STATION_NUMBER,DATE,DISCHARGE,DISCHARGE_SYMBOL_EN",
        }
        if start is not None or end is not None:
            params["datetime"] = f"{start or '..'}/{end or '..'}"
        what = f"daily mean flows for station {station}"
        features = _get_all_features(
            GEOMET_DAILY_MEAN_URL,
            params,
            self.timeout,
            what,
            send_api_key=False,
            service=_GEOMET_SERVICE,
        )

        dates: List[str] = []
        flows: List[float] = []
        symbols: List[str] = []
        seen = set()
        for feature in features:
            props = feature.get("properties") or {}
            served = str(props.get("STATION_NUMBER", "")).strip().upper()
            if served != station:
                raise requests.RequestException(
                    f"{_GEOMET_SERVICE} ({what}): a row belongs to station {served or '(none)'}"
                )
            date = str(props.get("DATE"))
            if date in seen:
                raise requests.RequestException(
                    f"{_GEOMET_SERVICE} ({what}): {date} arrived twice, so the pages overlapped "
                    "and other days are missing"
                )
            seen.add(date)
            value = props.get("DISCHARGE")
            if value is None:
                continue
            symbol = props.get("DISCHARGE_SYMBOL_EN")
            text = "" if symbol is None else str(symbol).strip()
            if text and text not in HYDAT_DAILY_SYMBOLS:
                raise ValueError(
                    f"Station {station}: unrecognised HYDAT symbol {text!r} on {date}; known "
                    f"symbols are {sorted(HYDAT_DAILY_SYMBOLS)}"
                )
            flow = _cms_to_cfs(value)
            if flow < 0.0:
                raise ValueError(f"Station {station}: negative discharge {value!r} on {date}")
            dates.append(date)
            flows.append(flow)
            symbols.append(text)

        if not flows:
            period = (
                "" if start is None and end is None else f" for {start or '..'} to {end or '..'}"
            )
            raise ValueError(f"Station {station} has no daily discharge in HYDAT{period}")

        frame = pd.DataFrame(
            {"flow_cfs": flows, "source_symbol": symbols},
            index=pd.DatetimeIndex(pd.to_datetime(dates), name="date"),
        ).sort_index()
        if not self.keep_symbols:
            frame = frame[["flow_cfs"]]
        frame.attrs["attribution"] = HYDAT_ATTRIBUTION
        frame.attrs["units_source"] = "m3/s"
        return frame


_BACKENDS: Dict[str, Type[DailyDataBackend]] = {
    HydatGeometDailyBackend.name: HydatGeometDailyBackend
}


def get_daily_backend(name: str) -> DailyDataBackend:
    """A daily backend by name.

    USGS daily flows are not here: :meth:`flowfreq.usgs.USGSgage.download_daily_flow` reads
    them, with its own ``backend`` argument.

    Raises
    ------
    KeyError
        ``name`` is not a registered backend.
    """
    try:
        return _BACKENDS[name]()
    except KeyError:
        raise KeyError(f"Unknown daily backend {name!r}; choose from {sorted(_BACKENDS)}") from None
