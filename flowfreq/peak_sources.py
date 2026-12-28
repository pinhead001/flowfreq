"""Pluggable sources of annual peak-flow data.

USGS is retiring the legacy NWIS web services (``nwis.waterdata.usgs.gov``,
``waterservices.usgs.gov``) in favour of the Water Data OGC APIs
(``api.waterdata.usgs.gov``). This module puts one interface in front of both,
so callers pick a backend by name and every backend returns the same frame.

Both backends work. The Water Data API backend was written against the live
``peaks`` collection (verified 2026-09-25), per this repository's rule
(``TODO.md``, ``docs/STREAMSTATS_NSS_ADDENDUM.md``) that no client is written
against an endpoint until it has been exercised live. It is the default: the
parity test against ``nwis-legacy`` (``tests/test_peak_backend_parity.py``)
passed live on 2026-09-26 -- same water years, flows and discharge codes, dates
within one day (the API's date is UTC; legacy's is local).
:meth:`flowfreq.usgs.USGSgage.download_peak_flow` reads through this module
too, with the same default.

Roadmap: ``docs/MASTER_ROADMAP.md`` §1.1, issue #29.
"""

from __future__ import annotations

import logging
import re
from typing import (
    Any,
    Dict,
    Iterable,
    List,
    Optional,
    Protocol,
    Tuple,
    Type,
    runtime_checkable,
)

import pandas as pd

from .core import normalize_site_no

logger = logging.getLogger(__name__)

#: Columns every backend returns, in this order.
PEAK_COLUMNS = ("water_year", "peak_date", "peak_flow_cfs", "qualification_code")

#: Columns a backend may add, kept after :data:`PEAK_COLUMNS` in this order. They are columns
#: and not ``frame.attrs`` because a frame is cached as CSV, which drops ``attrs``.
#:
#: ``year_basis``: ``"calendar"`` when ``water_year`` holds a calendar year (HYDAT). A frame
#: without the column holds October-September water years.
#:
#: ``source_symbol``: the publisher's own flag on the peak where it is not an NWIS code
#: (HYDAT's ``Estimated``, ``Ice Conditions``, ``Partial Day``), ``""`` where there is none.
PEAK_OPTIONAL_COLUMNS = ("year_basis", "source_symbol")


@runtime_checkable
class PeakDataBackend(Protocol):
    """A source of annual peak-flow records for one site."""

    name: str

    def fetch_peaks(self, site_no: str) -> pd.DataFrame:
        """Return the site's annual peaks with columns :data:`PEAK_COLUMNS`."""
        ...  # pragma: no cover


def validate_peak_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Check a backend's output against the shared contract.

    Parameters
    ----------
    df : pandas.DataFrame
        Backend output.

    Returns
    -------
    pandas.DataFrame
        ``df`` restricted to :data:`PEAK_COLUMNS`, in order, followed by whichever of
        :data:`PEAK_OPTIONAL_COLUMNS` it has.

    Raises
    ------
    ValueError
        On missing columns, duplicate water years, or negative flows.
    """
    missing = [c for c in PEAK_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Peak frame missing columns: {missing}")
    if df["water_year"].duplicated().any():
        dups = sorted(df.loc[df["water_year"].duplicated(), "water_year"].unique())
        raise ValueError(f"Duplicate water years in peak frame: {dups}")
    if (df["peak_flow_cfs"] < 0).any():
        raise ValueError("Negative peak discharge in peak frame")
    optional = [c for c in PEAK_OPTIONAL_COLUMNS if c in df.columns]
    return df.loc[:, [*PEAK_COLUMNS, *optional]]


class LegacyNwisBackend:
    """The legacy NWIS RDB peak service (``nwis.waterdata.usgs.gov/nwis/peak``).

    Reads through :func:`flowfreq.usgs._download_peak_flow_rdb`, the parser
    ``USGSgage.download_peak_flow(backend="nwis-legacy")`` also uses. It must
    not call ``download_peak_flow`` itself: that method routes through this
    module, so the two would recurse.
    """

    name = "nwis-legacy"

    def fetch_peaks(self, site_no: str) -> pd.DataFrame:
        """Download peaks from the legacy NWIS peak service.

        Parameters
        ----------
        site_no : str
            USGS site number.

        Returns
        -------
        pandas.DataFrame
        """
        # Deferred: flowfreq.usgs imports DEFAULT_BACKEND from this module.
        from flowfreq.usgs import _download_peak_flow_rdb

        frame, _, _ = _download_peak_flow_rdb(normalize_site_no(site_no))
        frame = validate_peak_frame(frame)
        frame.attrs["year_basis"] = "water"
        return frame


#: Water Data OGC API ``peaks`` collection items endpoint.
WATERDATA_PEAKS_URL = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/peaks/items"

#: Discharge. The ``peaks`` collection also holds gage-height (00065) rows for
#: the same water years, which would duplicate every year if not filtered out.
DISCHARGE_PARAMETER_CODE = "00060"

#: Water Data API ``qualifier`` tokens and the NWIS peak codes they stand for
#: (checked against the vendored WATSTORE files).
QUALIFIER_TOKEN_CODES: Dict[str, str] = {
    "MAXDAILYMEAN": "1",
    "ESTIMATED": "2",
    "DAMFAILURE": "3",
    "LESSTHAN": "4",
    "UNKNOWNREGULATION": "5",
    "REGULATED": "6",
    "HISTORIC": "7",
    "GREATERTHAN": "8",
    "EVENT": "9",
    "URBAN": "C",
    "OTHERAGENCY": "F",
    "OPPORTUNISTIC": "O",
    "REVISED": "R",
}

#: Tokens describing the precision of ``time``, not the discharge. The date
#: itself already carries the placeholder (day 01 / January), as peakfq does.
#: ``YEARUNKNOWN`` is NWIS code A, which peakfq ignores.
DATE_PRECISION_TOKENS = frozenset({"DAYUNKNOWN", "MONTHUNKNOWN", "YEARUNKNOWN"})

#: Gage-height flags that can appear on discharge rows; not discharge codes.
GAGE_HEIGHT_TOKENS = frozenset({"GHNOTASSCPKQ", "BACKWATER", "NOTMAXGH", "EQUIP", "ICE", "BLWMIN"})

#: Record-status flags with no NWIS peak code. Legacy NWIS carries no code for any of
#: them on the same peaks (checked 2026-10-18): ``UNAVAIL`` (08340500 WY2015),
#: ``RATINGDEV`` (08302500 WY2017) and ``DISCONTINUED`` (09257000 WY2022) have an empty
#: ``peak_cd``; ``TEST`` sits beside 1,5 (13105000 WY2004), Bd (10323200 WY1979) and 5
#: (09416000 WY2020), each its neighbouring tokens' code; ``ZEROFLOW`` (1030909087
#: WY2020) is a 0.00 peak with Bm, month unknown, and the value already says zero.
STATUS_TOKENS = frozenset({"UNAVAIL", "RATINGDEV", "DISCONTINUED", "TEST", "ZEROFLOW"})

_REQUEST_TIMEOUT_S = 60.0
_PAGE_LIMIT = 50_000


def qualifiers_to_codes(
    tokens: Optional[Iterable[str]],
    site_no: str = "",
    water_year: Optional[int] = None,
) -> str:
    """Translate Water Data API ``qualifier`` tokens into an NWIS code string.

    The tokens must never reach :mod:`flowfreq.peak_codes` untranslated. As a
    list, no token matches a single-character code and censoring is silently
    lost. As a string such as ``"DAYUNKNOWN,HISTORIC"``, it is split into
    characters that include ``O`` and ``C``, and the historic peak is removed.

    Parameters
    ----------
    tokens : iterable of str or None
        The feature's ``qualifier`` property.
    site_no : str, optional
        Used only in log messages.
    water_year : int, optional
        Used only in log messages.

    Returns
    -------
    str
        Comma-separated NWIS codes in token order (``"1"``, ``"2,7"``), the
        format of the legacy RDB ``peak_cd`` column and of
        :func:`flowfreq.peak_codes.parse_codes`; ``""`` when there are none.
        Date-precision tokens are dropped, and gage-height and record-status
        tokens are dropped with a debug log. An unrecognised token is logged at warning level and
        left out: it has no code, and passing it through would have it read as
        single-character codes.
    """
    if tokens is None:
        return ""
    if isinstance(tokens, str):
        tokens = [tokens]
    codes: List[str] = []
    for raw in tokens:
        token = str(raw).strip().upper()
        if not token or token in DATE_PRECISION_TOKENS:
            continue
        if token in GAGE_HEIGHT_TOKENS or token in STATUS_TOKENS:
            kind = "gage-height" if token in GAGE_HEIGHT_TOKENS else "record-status"
            logger.debug(
                "Site %s WY %s: %s qualifier %s ignored on a discharge peak",
                site_no,
                water_year,
                kind,
                token,
            )
            continue
        code = QUALIFIER_TOKEN_CODES.get(token)
        if code is None:
            logger.warning(
                "Site %s WY %s: unrecognised Water Data API peak qualifier %r has no "
                "NWIS code and is not carried into qualification_code",
                site_no,
                water_year,
                token,
            )
            continue
        if code not in codes:
            codes.append(code)
    return ",".join(codes)


class WaterDataApiBackend:
    """USGS Water Data OGC API ``peaks`` collection (issue #29).

    Live-verified 2026-09-25, and the default backend since the parity test
    against ``nwis-legacy`` passed live on 2026-09-26.

    Parameters
    ----------
    timeout : float, default 60
        Per-request timeout, seconds.
    """

    name = "waterdata-ogc"

    def __init__(self, timeout: float = _REQUEST_TIMEOUT_S) -> None:
        self.timeout = timeout

    def fetch_peaks(self, site_no: str) -> pd.DataFrame:
        """Download annual discharge peaks from the Water Data OGC API.

        Parameters
        ----------
        site_no : str
            USGS site number, with or without the ``USGS-`` prefix. The API
            requires the prefix (without it, it returns no features), so it
            is added here.

        Returns
        -------
        pandas.DataFrame
            Columns :data:`PEAK_COLUMNS`, sorted by water year (the API's
            order is arbitrary). ``water_year`` is the API's own field, never
            derived from the date. ``peak_date`` is the API's ``time``: the
            UTC date when the time of day is known, and a day-01 / January
            placeholder when the day or month is unknown, matching the legacy
            parser. ``qualification_code`` is an NWIS code string; see
            :func:`qualifiers_to_codes`.

        Raises
        ------
        requests.RequestException
            On an HTTP or network failure, naming the site and URL, and on a page
            that is not a feature collection (an HTTP 200 error body), is shorter
            than its ``numberReturned``, or repeats a next link: a record cut short
            is never returned as if it were whole.
        ValueError
            If the site has no discharge peaks, or a peak row is malformed.
        """
        site = str(site_no).strip()
        if site.upper().startswith("USGS-"):
            site = site[5:]
        params: Dict[str, Any] = {
            "f": "json",
            "monitoring_location_id": f"USGS-{site}",
            "parameter_code": DISCHARGE_PARAMETER_CODE,
            "skipGeometry": "true",
            "limit": _PAGE_LIMIT,
        }
        # The shared pager refuses an error body, a short page and a repeated next link,
        # as the daily and instantaneous downloads do. Deferred: waterdata imports usgs.
        from flowfreq.waterdata import _get_all_features

        features = _get_all_features(
            WATERDATA_PEAKS_URL,
            params,
            self.timeout,
            f"peaks for site {site}, {WATERDATA_PEAKS_URL}",
        )

        rows = []
        for feat in features:
            props = feat.get("properties") or {}
            pcode = props.get("parameter_code")
            if pcode is not None and pcode != DISCHARGE_PARAMETER_CODE:
                logger.warning(
                    "Site %s: skipping non-discharge peak row (parameter_code %s)", site, pcode
                )
                continue
            unit = props.get("unit_of_measure")
            if unit is not None and unit != "ft^3/s":
                raise ValueError(
                    f"Site {site}: unexpected peak discharge unit {unit!r} "
                    f"from {WATERDATA_PEAKS_URL}"
                )
            wy = props.get("water_year")
            rows.append(
                {
                    "water_year": wy,
                    "peak_date": props.get("time"),
                    "peak_flow_cfs": props.get("value"),
                    "qualification_code": qualifiers_to_codes(props.get("qualifier"), site, wy),
                }
            )

        if not rows:
            raise ValueError(
                f"No discharge peaks found for site {site} at {WATERDATA_PEAKS_URL} "
                f"(monitoring_location_id=USGS-{site}, "
                f"parameter_code={DISCHARGE_PARAMETER_CODE})"
            )

        df = pd.DataFrame(rows, columns=list(PEAK_COLUMNS))
        df["water_year"] = pd.to_numeric(df["water_year"], errors="coerce")
        df["peak_flow_cfs"] = pd.to_numeric(df["peak_flow_cfs"], errors="coerce")
        df["peak_date"] = pd.to_datetime(df["peak_date"], format="%Y-%m-%d", errors="coerce")
        incomplete = df["water_year"].isna() | df["peak_flow_cfs"].isna()
        if incomplete.any():
            # peakfq does the same: siteQT drops a row with no peak_va ("Remove GH only
            # peaks", vendor/peakfqr/R/readInputs.R) before it fills in every year of the
            # analysis range, so the year is missing data like any year with no row --
            # censored below a perception threshold that covers it (Qmin to tl), otherwise
            # a gap. Said at warning level with the years, since such rows are usually
            # gage-height-only peaks the analyst may want to look at.
            years = sorted({int(y) for y in df.loc[incomplete, "water_year"].dropna()})
            logger.warning(
                "Site %s: dropped %d peak row(s) with no water year or no value%s. "
                "As in peakfq, a year dropped from inside the record is treated as a gap: "
                "missing data, censored only where a perception threshold covers it.",
                site,
                int(incomplete.sum()),
                f" (water years {', '.join(map(str, years))})" if years else "",
            )
            df = df.loc[~incomplete].copy()
        df["water_year"] = df["water_year"].astype(int)
        df = _one_peak_per_water_year(df, site)
        df = validate_peak_frame(df)
        df.attrs["year_basis"] = "water"
        return df


def _one_peak_per_water_year(df: pd.DataFrame, site: str) -> pd.DataFrame:
    """Reduce Water Data API peak rows to one annual peak per water year.

    The API can return more than one row for a water year, in two ways (seen
    2026-10-06; legacy NWIS lists one row per year in both cases):

    - the same peak once per time series, when a site has two discharge peak
      series covering the same years (13296000: 31 years doubled);
    - a secondary peak alongside the annual one (09447000 WY 2016: 236 cfs and
      70.4 cfs; 13113000 WY 2018: 575 cfs and 547 cfs).

    Exact copies are dropped. Of the rows left in a year, the largest is the
    annual peak and is kept with its own date and codes, which is the row
    legacy NWIS publishes for every case above.

    Parameters
    ----------
    df : pandas.DataFrame
        Columns :data:`PEAK_COLUMNS`, with complete water years and values.
    site : str
        Used in log messages only.

    Returns
    -------
    pandas.DataFrame
        One row per water year, sorted by water year.
    """
    n = len(df)
    df = df.drop_duplicates(subset=list(PEAK_COLUMNS))
    if len(df) < n:
        logger.info("Site %s: dropped %d duplicated peak row(s)", site, n - len(df))
    multi = df["water_year"].duplicated(keep=False)
    if multi.any():
        extra = df[multi].sort_values("peak_flow_cfs", ascending=False, kind="stable")
        dropped = extra[extra["water_year"].duplicated(keep="first")]
        listed = dropped.sort_values("water_year", kind="stable")
        years = [int(y) for y in listed["water_year"].tolist()]
        flows = [float(q) for q in listed["peak_flow_cfs"].tolist()]
        logger.warning(
            "Site %s: more than one peak in water year(s) %s; kept the largest in each "
            "as the annual peak, dropped %s",
            site,
            sorted(set(years)),
            ", ".join(f"WY {y} {q:g} cfs" for y, q in zip(years, flows)),
        )
        df = df.drop(index=dropped.index)
    return df.sort_values("water_year", kind="stable").reset_index(drop=True)


# --- Water Survey of Canada, through ECCC's MSC GeoMet OGC API -----------------

_GEOMET_COLLECTIONS = "https://api.weather.gc.ca/collections"

#: HYDAT ``ANNUAL_INSTANT_PEAKS``: annual maximum and minimum instantaneous flow and level.
GEOMET_ANNUAL_PEAKS_URL = f"{_GEOMET_COLLECTIONS}/hydrometric-annual-peaks/items"

#: HYDAT ``ANNUAL_STATISTICS``: annual maximum and minimum daily mean.
GEOMET_ANNUAL_STATISTICS_URL = f"{_GEOMET_COLLECTIONS}/hydrometric-annual-statistics/items"

#: Station name, province and drainage areas.
GEOMET_STATIONS_URL = f"{_GEOMET_COLLECTIONS}/hydrometric-stations/items"

#: Cubic feet per second in one cubic metre per second: 1 / 0.3048^3.
CFS_PER_CMS = 1.0 / 0.3048**3

_SQMI_PER_KM2 = 1.0 / 1.609344**2

#: A Water Survey of Canada station number: two digits, two letters, three digits (``05AE027``).
_WSC_STATION = re.compile(r"\d{2}[A-Z]{2}\d{3}")

#: HYDAT data symbols that have an NWIS peak-discharge code.
HYDAT_SYMBOL_CODES: Dict[str, str] = {"Estimated": "2"}

#: HYDAT data symbols with no NWIS discharge code. The peak is kept as it stands and the year
#: is named in a warning: an ice-affected or partial-day peak is still the published peak.
HYDAT_UNCODED_SYMBOLS = frozenset({"Ice Conditions", "Partial Day"})

#: What a result made from this backend must carry (Open Government Licence - Canada).
HYDAT_ATTRIBUTION = (
    "Contains information licensed under the Open Government Licence - Canada. "
    "Source: Environment and Climate Change Canada, Water Survey of Canada, HYDAT."
)

_GEOMET_SERVICE = "ECCC GeoMet API"
_GEOMET_PAGE_LIMIT = 10_000


def _wsc_station(station: object) -> str:
    """``station`` as a WSC station number, or ``ValueError`` before anything is requested."""
    text = str(station).strip().upper()
    if not _WSC_STATION.fullmatch(text):
        raise ValueError(
            f"{station!r} is not a Water Survey of Canada station number (two digits, two "
            "letters, three digits, as in 05AE027). USGS site numbers go to the "
            "'waterdata-ogc' backend."
        )
    return text


def _cms_to_cfs(value: Any) -> float:
    """A HYDAT discharge in m3/s as cfs.

    HYDAT stores single precision and the API widens it (76.2 arrives as 76.19999694824219), so
    the value is first put back to the seven significant digits single precision carries.
    """
    return float(f"{float(value):.7g}") * CFS_PER_CMS


def _hydat_symbol(symbol: Any, station: str, year: int, uncoded: List[str]) -> Tuple[str, str]:
    """A HYDAT symbol as ``(NWIS code, symbol text)``; either is ``""`` when there is none.

    The year of a symbol with no NWIS code is collected in ``uncoded``.
    """
    text = "" if symbol is None else str(symbol).strip()
    if not text:
        return "", ""
    code = HYDAT_SYMBOL_CODES.get(text)
    if code is not None:
        return code, text
    if text in HYDAT_UNCODED_SYMBOLS:
        uncoded.append(f"{year} ({text})")
    else:
        logger.warning(
            "Station %s, %d: unrecognised HYDAT symbol %r has no NWIS code and is not "
            "carried into qualification_code",
            station,
            year,
            text,
        )
    return "", text


class HydatGeometBackend:
    """Water Survey of Canada annual peaks, from ECCC's MSC GeoMet OGC API.

    The service publishes HYDAT, the national archive, and needs no key. Live-verified
    2026-12-28 on St. Mary River at International Boundary (05AE027), whose record USGS also
    publishes as 05020500: of 93 peaks the two date alike, 91 agree within 0.5 percent.

    Three things differ from the USGS backends, and the frame says so where it can:

    - **The year is a calendar year.** HYDAT keeps one maximum per calendar year, so the
      ``water_year`` column holds a calendar year and the ``year_basis`` column says
      ``"calendar"``. A November flood is in the year it happened, not the next water year.
    - **Flows are converted** from m3/s to cfs (:data:`CFS_PER_CMS`).
    - **Symbols are not NWIS codes.** ``Estimated`` becomes code ``2``. ``Ice Conditions``
      and ``Partial Day`` have no NWIS discharge code: the peak is kept uncoded, the years
      are named in a warning, and the ``source_symbol`` column carries HYDAT's symbol.

    Parameters
    ----------
    timeout : float, default 60
        Per-request timeout, seconds.
    daily_max_fill : bool, default False
        Where a year has an annual maximum daily mean but no instantaneous peak, use the daily
        maximum, with NWIS code ``1`` (discharge is a maximum daily average). A daily mean
        understates the peak, and by more on a small basin.

    Notes
    -----
    Contains information licensed under the Open Government Licence - Canada
    (:data:`HYDAT_ATTRIBUTION`).
    """

    name = "hydat-geomet"

    def __init__(self, timeout: float = _REQUEST_TIMEOUT_S, daily_max_fill: bool = False) -> None:
        self.timeout = timeout
        self.daily_max_fill = daily_max_fill

    def _features(self, url: str, params: Dict[str, Any], what: str) -> List[Dict[str, Any]]:
        # Deferred: waterdata imports usgs, which imports this module. The USGS API key is
        # not sent: this is another agency's host.
        from flowfreq.waterdata import _get_all_features

        query = {"f": "json", "skipGeometry": "true", "limit": _GEOMET_PAGE_LIMIT, **params}
        return _get_all_features(
            url, query, self.timeout, what, send_api_key=False, service=_GEOMET_SERVICE
        )

    def fetch_peaks(self, site_no: str) -> pd.DataFrame:
        """Download a station's annual maximum instantaneous discharges.

        Parameters
        ----------
        site_no : str
            Water Survey of Canada station number, such as ``"05AE027"``.

        Returns
        -------
        pandas.DataFrame
            Columns :data:`PEAK_COLUMNS` then :data:`PEAK_OPTIONAL_COLUMNS`, sorted by year.
            ``water_year`` is HYDAT's calendar year and ``year_basis`` is ``"calendar"`` on
            every row; ``peak_date`` is the local date (NaT when HYDAT has none),
            ``peak_flow_cfs`` the converted peak, ``qualification_code`` an NWIS code string
            and ``source_symbol`` HYDAT's own symbol, so that ice-affected peaks can be told
            from open-water ones. ``attrs["year_basis"]`` and ``attrs["attribution"]``
            (:data:`HYDAT_ATTRIBUTION`) are set too, for as long as ``attrs`` last.

        Raises
        ------
        ValueError
            If ``site_no`` is not a WSC station number (nothing is requested), the station
            has no discharge peaks, a row's year disagrees with its date, or a row states
            a unit.
        requests.RequestException
            On an HTTP or network failure, or a page that is not whole.
        """
        station = _wsc_station(site_no)
        features = self._features(
            GEOMET_ANNUAL_PEAKS_URL,
            {"STATION_NUMBER": station, "DATA_TYPE_EN": "Discharge", "PEAK_CODE_EN": "Maximum"},
            f"annual peaks for station {station}, {GEOMET_ANNUAL_PEAKS_URL}",
        )
        uncoded: List[str] = []
        rows: List[Dict[str, Any]] = []
        for feat in features:
            props = feat.get("properties") or {}
            if props.get("PEAK") is None:
                continue
            unit = props.get("UNITS_EN")
            if unit:
                # Discharge rows carry no unit (m3/s is HYDAT's only one); level rows do.
                raise ValueError(
                    f"Station {station}: annual peak states the unit {unit!r}; expected a "
                    f"discharge in m3/s with no unit, from {GEOMET_ANNUAL_PEAKS_URL}"
                )
            # "<station name>.<year>.discharge-debit.maximum-maximale"; the name can hold dots.
            parts = str(props.get("IDENTIFIER") or "").rsplit(".", 3)
            if len(parts) != 4 or not parts[1].isdigit():
                raise ValueError(
                    f"Station {station}: cannot read the year from annual-peak identifier "
                    f"{props.get('IDENTIFIER')!r}"
                )
            year = int(parts[1])
            code, symbol = _hydat_symbol(props.get("SYMBOL_EN"), station, year, uncoded)
            date = str(props.get("DATE") or "")[:10]
            if date and int(date[:4]) != year:
                raise ValueError(
                    f"Station {station}: annual peak for {year} is dated {date}; HYDAT's "
                    "year is the calendar year of occurrence"
                )
            rows.append(
                {
                    "water_year": year,
                    "peak_date": date or None,
                    "peak_flow_cfs": _cms_to_cfs(props["PEAK"]),
                    "qualification_code": code,
                    "source_symbol": symbol,
                }
            )
        if not rows:
            raise ValueError(
                f"No discharge peaks found for station {station} at {GEOMET_ANNUAL_PEAKS_URL} "
                "(DATA_TYPE_EN=Discharge, PEAK_CODE_EN=Maximum)"
            )
        if self.daily_max_fill:
            rows.extend(self._daily_maxima(station, {row["water_year"] for row in rows}, uncoded))
        if uncoded:
            logger.warning(
                "Station %s: %d peak(s) carry a HYDAT symbol with no NWIS discharge code and "
                "are kept as published, uncoded: %s",
                station,
                len(uncoded),
                ", ".join(sorted(uncoded)),
            )
        df = pd.DataFrame(rows, columns=[*PEAK_COLUMNS, "source_symbol"])
        df["peak_date"] = pd.to_datetime(df["peak_date"], format="%Y-%m-%d", errors="coerce")
        df["year_basis"] = "calendar"
        df = df.sort_values("water_year").reset_index(drop=True)
        df = validate_peak_frame(df)
        df.attrs["year_basis"] = "calendar"
        df.attrs["attribution"] = HYDAT_ATTRIBUTION
        return df

    def _daily_maxima(self, station: str, have: set, uncoded: List[str]) -> List[Dict[str, Any]]:
        """Annual maximum daily means for the years not in ``have``, as code-``1`` peaks."""
        features = self._features(
            GEOMET_ANNUAL_STATISTICS_URL,
            {"STATION_NUMBER": station, "DATA_TYPE_EN": "Discharge"},
            f"annual statistics for station {station}, {GEOMET_ANNUAL_STATISTICS_URL}",
        )
        rows: List[Dict[str, Any]] = []
        for feat in features:
            props = feat.get("properties") or {}
            # "<station>.<year>.discharge-debit"
            parts = str(props.get("IDENTIFIER") or "").split(".")
            if len(parts) != 3 or not parts[1].isdigit():
                raise ValueError(
                    f"Station {station}: cannot read the year from annual-statistics "
                    f"identifier {props.get('IDENTIFIER')!r}"
                )
            year = int(parts[1])
            if year in have or props.get("MAX_VALUE") is None:
                continue
            extra, symbol = _hydat_symbol(props.get("MAX_SYMBOL_EN"), station, year, uncoded)
            rows.append(
                {
                    "water_year": year,
                    "peak_date": str(props.get("MAX_DATE") or "")[:10] or None,
                    "peak_flow_cfs": _cms_to_cfs(props["MAX_VALUE"]),
                    "qualification_code": ",".join(c for c in ("1", extra) if c),
                    "source_symbol": symbol,
                }
            )
        if rows:
            logger.warning(
                "Station %s: %d year(s) have no instantaneous peak and take the annual maximum "
                "daily mean, coded 1; a daily mean understates the peak",
                station,
                len(rows),
            )
        return rows

    def fetch_station(self, site_no: str) -> Dict[str, Any]:
        """The station's name, province, location and drainage areas.

        Parameters
        ----------
        site_no : str
            Water Survey of Canada station number.

        Returns
        -------
        dict
            ``station_number``, ``station_name``, ``province``, ``status``, ``latitude``,
            ``longitude``, ``drainage_area_gross_km2`` / ``_mi2``,
            ``drainage_area_effective_km2`` / ``_mi2`` (None where HYDAT has none; the
            effective area leaves out what does not contribute in a median year) and
            ``attribution``.

        Raises
        ------
        ValueError
            If ``site_no`` is not a WSC station number, or HYDAT has no such station.
        requests.RequestException
            On an HTTP or network failure.
        """
        station = _wsc_station(site_no)
        from flowfreq.waterdata import _get_all_features

        features = _get_all_features(
            GEOMET_STATIONS_URL,
            {"f": "json", "STATION_NUMBER": station, "limit": 10},
            self.timeout,
            f"station {station}, {GEOMET_STATIONS_URL}",
            send_api_key=False,
            service=_GEOMET_SERVICE,
        )
        if not features:
            raise ValueError(f"No station {station} at {GEOMET_STATIONS_URL}")
        props = features[0].get("properties") or {}
        coords = (features[0].get("geometry") or {}).get("coordinates") or [None, None]

        def _area(key: str) -> Optional[float]:
            value = props.get(key)
            return None if value is None else float(value)

        gross, effective = _area("DRAINAGE_AREA_GROSS"), _area("DRAINAGE_AREA_EFFECT")
        return {
            "station_number": station,
            "station_name": props.get("STATION_NAME"),
            "province": props.get("PROV_TERR_STATE_LOC"),
            "status": props.get("STATUS_EN"),
            "latitude": coords[1],
            "longitude": coords[0],
            "drainage_area_gross_km2": gross,
            "drainage_area_gross_mi2": None if gross is None else gross * _SQMI_PER_KM2,
            "drainage_area_effective_km2": effective,
            "drainage_area_effective_mi2": (
                None if effective is None else effective * _SQMI_PER_KM2
            ),
            "attribution": HYDAT_ATTRIBUTION,
        }


_BACKENDS: Dict[str, Type[PeakDataBackend]] = {
    LegacyNwisBackend.name: LegacyNwisBackend,
    WaterDataApiBackend.name: WaterDataApiBackend,
    HydatGeometBackend.name: HydatGeometBackend,
}

#: Backend used when none is named. Switched from ``nwis-legacy`` once #29's
#: parity test passed live; USGS is retiring the legacy service.
DEFAULT_BACKEND = WaterDataApiBackend.name


def get_backend(name: str = DEFAULT_BACKEND) -> PeakDataBackend:
    """Return a backend instance by name.

    Parameters
    ----------
    name : str
        One of ``"nwis-legacy"``, ``"waterdata-ogc"`` or ``"hydat-geomet"`` (Water Survey of
        Canada stations; :class:`HydatGeometBackend`).

    Returns
    -------
    PeakDataBackend

    Raises
    ------
    KeyError
        For an unknown backend name.
    """
    try:
        return _BACKENDS[name]()
    except KeyError:
        raise KeyError(f"Unknown peak backend {name!r}; choose from {sorted(_BACKENDS)}") from None
