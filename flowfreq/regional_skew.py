"""Regional (generalized) skew lookup for Bulletin 17C.

Bulletin 17C weights the at-site skew with a regional skew and its MSE. Until
now flowfreq took that pair as two bare floats from the caller. This module
gives them a versioned table, with a citation for every value, and a lookup
that raises rather than guessing.

Two rules the table enforces:

- A row is usable only when ``status == "verified"``, meaning it has been
  transcribed from its cited report and second-checked. ``pending`` rows exist
  so that the gaps are visible, and they are never returned as values.
- ``provisional`` rows are flowfreq-developed studies (USGS procedures, not a
  USGS publication). They are returned only to a caller who passes
  ``allow_provisional=True``, and always with an advisory saying so.
- There is no silent fallback to the Bulletin 17B Plate I map. The one
  exception is the states where current USGS practice is Plate I itself
  (:data:`flowfreq.plate_i.PLATE_I_STATES`; SIR 2025-5019 pp. 9-10): there the
  location lookups return the Plate I value USGS tabulated for the gage, or
  Plate I at the site, SE 0.55, with an advisory naming it (:mod:`flowfreq.plate_i`).

The location lookups decide by hydrologic-unit membership
(``regional_skew_hucs.csv``). For a unit with no membership encoded they fall
back to the state's row -- only when that is the state's one row, so no pending
region sits beside it -- and say so in the result's advisory.

Roadmap: ``docs/MASTER_ROADMAP.md`` §1.3, issue #34.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Union

import pandas as pd
import requests

from flowfreq import plate_i

logger = logging.getLogger(__name__)

DEFAULT_TABLE = Path(__file__).parent / "data" / "regional_skew.csv"
COLUMNS = (
    "state",
    "skew_region",
    "skew",
    "skew_mse",
    "effective_record_years",
    "citation",
    "table",
    "status",
    "notes",
)
STATUSES = frozenset({"pending", "verified", "provisional"})

#: Prefix of the advisory every provisional result carries.
PROVISIONAL_PREFIX = "PROVISIONAL (not USGS)"


class RegionalSkewUnavailable(LookupError):
    """No verified regional skew for the requested state or region."""


@dataclass(frozen=True)
class RegionalSkew:
    """A regional skew with its uncertainty and source."""

    state: str
    skew_region: str
    skew: float
    skew_mse: float
    citation: str
    table: str = ""
    effective_record_years: Optional[float] = None
    #: Set when the value comes from a study whose region covers the point but
    #: which the state itself has not adopted (e.g. the Pacific Northwest study
    #: in western Montana), or for any provisional value. Empty otherwise.
    advisory: str = ""
    #: True when the value is a flowfreq-developed (non-USGS) study.
    provisional: bool = False

    def __post_init__(self) -> None:
        if not self.citation.strip():
            raise ValueError("RegionalSkew requires a citation")
        if not math.isfinite(self.skew):
            raise ValueError(f"Non-finite skew {self.skew}")
        if not (self.skew_mse > 0 and math.isfinite(self.skew_mse)):
            raise ValueError(f"skew_mse must be positive and finite, got {self.skew_mse}")


def load_table(path: Union[str, Path, None] = None) -> pd.DataFrame:
    """Load and validate the regional skew table.

    Parameters
    ----------
    path : str or Path, optional
        Defaults to the packaged ``flowfreq/data/regional_skew.csv``.

    Returns
    -------
    pandas.DataFrame

    Raises
    ------
    ValueError
        On missing columns, an unknown status, a duplicate (state, region)
        pair, or a verified or provisional row missing a value or citation.
    """
    df = pd.read_csv(path or DEFAULT_TABLE, dtype={"state": str, "skew_region": str, "table": str})
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"regional skew table missing columns: {missing}")
    bad = set(df["status"]) - STATUSES
    if bad:
        raise ValueError(f"unknown status value(s): {sorted(bad)}")
    dup = df.duplicated(subset=["state", "skew_region"])
    if dup.any():
        raise ValueError(
            f"duplicate (state, skew_region): {df.loc[dup, ['state', 'skew_region']].values.tolist()}"
        )
    for status in ("verified", "provisional"):
        rows = df[df["status"] == status]
        for col in ("skew", "skew_mse", "citation"):
            if rows[col].isna().any():
                raise ValueError(f"{status} row(s) missing {col}")
    return df


def _usable(allow_provisional: bool) -> Set[str]:
    return {"verified", "provisional"} if allow_provisional else {"verified"}


def _provisional_advisory(region: str) -> str:
    return (
        f"{PROVISIONAL_PREFIX}: the {region} skew is a flowfreq-developed study following "
        "USGS procedures, not a published USGS study. Read its notes in regional_skew.csv; "
        "Bulletin 17C p. 31 directs users to consult the USGS."
    )


def available(
    state: str, path: Union[str, Path, None] = None, *, allow_provisional: bool = False
) -> List[str]:
    """List the verified skew regions for a state.

    Parameters
    ----------
    state : str
        Two-letter postal code.
    path : str or Path, optional
        Table override.
    allow_provisional : bool
        Also list provisional (non-USGS) regions.

    Returns
    -------
    list of str
    """
    df = load_table(path)
    rows = df[(df["state"] == state.upper()) & df["status"].isin(_usable(allow_provisional))]
    return sorted(rows["skew_region"].tolist())


def regional_skew_for(
    state: str,
    skew_region: Optional[str] = None,
    *,
    path: Union[str, Path, None] = None,
    allow_provisional: bool = False,
) -> RegionalSkew:
    """Return the verified regional skew for a state and skew region.

    Parameters
    ----------
    state : str
        Two-letter postal code.
    skew_region : str, optional
        Required whenever the state has more than one skew-region row, of
        *any* status. A pending row marks an area the verified value does not
        cover (e.g. Idaho's Snake River Plain), so returning the verified row
        for an unnamed region could apply it where its study says it is invalid.
    path : str or Path, optional
        Table override.
    allow_provisional : bool
        Also return a provisional (flowfreq-developed, non-USGS) row. The
        result then has ``provisional=True`` and an advisory.

    Returns
    -------
    RegionalSkew

    Raises
    ------
    RegionalSkewUnavailable
        If there is no usable row, or the region is ambiguous.
    """
    df = load_table(path)
    st = state.upper()
    rows = df[df["state"] == st]
    if skew_region is None and not allow_provisional:
        # Without opt-in a provisional row is invisible, so it cannot make an
        # unnamed lookup ambiguous (Oregon's closed-basin extension must not
        # change regional_skew_for("OR")). A state with only provisional rows
        # keeps them, so the error can say how to opt in.
        visible = rows[rows["status"] != "provisional"]
        if not visible.empty:
            rows = visible
    if skew_region is None and len(rows) > 1:
        listing = ", ".join(f"{r.skew_region!r} ({r.status})" for r in rows.itertuples())
        raise RegionalSkewUnavailable(
            f"{st} has {len(rows)} skew regions: {listing}. Name one with skew_region -- "
            "a verified value does not apply inside a region still pending."
        )
    if skew_region is not None:
        rows = rows[rows["skew_region"] == skew_region]
    verified = rows[rows["status"].isin(_usable(allow_provisional))]
    if verified.empty:
        if (rows["status"] == "provisional").any():
            why = "provisional, not USGS; pass allow_provisional=True to use it"
        elif (rows["status"] == "pending").any():
            # The notes' first sentence says why: no study exists, the report is
            # unpublished, or the value is not representable.
            note = str(rows.loc[rows["status"] == "pending", "notes"].iloc[0])
            why = "pending: " + note.split(". ", 1)[0].rstrip(".") + "; see regional_skew.csv"
        else:
            why = "no entry"
        raise RegionalSkewUnavailable(
            f"No verified regional skew for {st}"
            + (f" region {skew_region!r}" if skew_region else "")
            + f" ({why}). Supply regional_skew/regional_skew_mse explicitly."
        )
    if len(verified) > 1:
        raise RegionalSkewUnavailable(
            f"{st} has {len(verified)} skew regions {sorted(verified['skew_region'])}; name one"
        )
    r = verified.iloc[0]
    erl = r["effective_record_years"]
    provisional = r["status"] == "provisional"
    advisory = _provisional_advisory(str(r["skew_region"])) if provisional else ""
    if advisory:
        logger.warning("%s: %s", st, advisory)
    return RegionalSkew(
        state=st,
        skew_region=str(r["skew_region"]),
        skew=float(r["skew"]),
        skew_mse=float(r["skew_mse"]),
        citation=str(r["citation"]),
        table="" if pd.isna(r["table"]) else str(r["table"]),
        effective_record_years=None if pd.isna(erl) else float(erl),
        advisory=advisory,
        provisional=bool(provisional),
    )


# ----------------------------------------------------------------------------
# Location lookup: hydrologic-unit membership
# ----------------------------------------------------------------------------

#: Drainage-area ranges (mi2) outside which a skew region does not apply and station
#: skew is used instead: SIR 2016-5024 Table 6 (Alaska).
DRAINAGE_AREA_RANGES: Dict[str, Tuple[float, float]] = {
    "Regional Skew Area 1": (1.2, 25560.0),
    "Regional Skew Area 2": (1.7, 123.0),
}

#: Which hydrologic units each skew study covers, excludes, or leaves open.
#: Regenerate with ``tools/build_regional_skew_hucs.py``; never edit by hand.
HUC_TABLE = Path(__file__).parent / "data" / "regional_skew_hucs.csv"

#: States each HUC8 touches, nationwide (Watershed Boundary Dataset). Regenerate with
#: ``tools/build_huc8_states.py``.
HUC8_STATES_TABLE = Path(__file__).parent / "data" / "regional_skew_huc8_states.csv"

HUC_COLUMNS = ("huc", "skew_region", "rule", "valid_states", "source", "notes")
HUC_RULES = frozenset({"member", "excluded", "boundary", "unresolved"})

#: StreamStats layer holding Idaho's SIR 2016-5083 peak-flow region polygons.
#: The Snake River Plain ("region 0") is the part of Idaho outside all of
#: them, so a point query answering no ``Peak_Flow_Region_*_2016_5083``
#: feature is on the Plain. Used only to decide ``boundary`` HUs.
IDAHO_REGIONS_QUERY_URL = (
    "https://gis.streamstats.usgs.gov/arcgis/rest/services/nss/regions/MapServer/11/query"
)

#: USGS Watershed Boundary Dataset map service, 12-digit HU layer. Answers a
#: point query with the HU12 containing it. Live-verified 2026-09-27: the
#: point of 12340500 (Clark Fork above Missoula) returns 170102040104, the
#: HU12 the Water Data API gives as that site's ``hydrologic_unit_code``.
WBD_HU12_QUERY_URL = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/6/query"

#: Gateway statuses the WBD and StreamStats map services return while overloaded
#: (a 504 from WBD failed the 2026-10-19 scheduled live run, #140). Retried.
RETRY_STATUSES = frozenset({502, 503, 504})

#: Attempts per map-service query, and the first backoff in seconds (doubling).
MAX_ATTEMPTS = 3
BACKOFF_S = 2.0


def _map_service_get(url: str, params: Dict[str, str], timeout: int) -> requests.Response:
    """GET an ArcGIS map-service query, retrying gateway errors and timeouts.

    Any other error status is returned for the caller's ``raise_for_status``:
    a 4xx will fail the same way again.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(url, params=params, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError) as exc:
            if attempt == MAX_ATTEMPTS:
                raise
            reason = str(exc)
        else:
            if response.status_code not in RETRY_STATUSES or attempt == MAX_ATTEMPTS:
                return response
            reason = f"HTTP {response.status_code}"
        delay = BACKOFF_S * 2 ** (attempt - 1)
        logger.warning(
            "%s: %s; retry %d/%d in %.0f s", url, reason, attempt, MAX_ATTEMPTS - 1, delay
        )
        time.sleep(delay)
    raise AssertionError("unreachable")  # pragma: no cover


#: FIPS state code to postal code, for Water Data API monitoring locations.
STATE_FIPS: Dict[str, str] = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT",
    "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL",
    "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD",
    "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE",
    "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND",
    "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD",
    "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV",
    "55": "WI", "56": "WY", "60": "AS", "66": "GU", "69": "MP", "72": "PR", "78": "VI",
}  # fmt: skip


def _is_huc(huc: str) -> bool:
    return huc.isdigit() and len(huc) in (2, 4, 6, 8, 10, 12)


def load_huc_table(path: Union[str, Path, None] = None) -> pd.DataFrame:
    """Load and validate the hydrologic-unit definitions of the skew studies.

    Parameters
    ----------
    path : str or Path, optional
        Defaults to the packaged ``flowfreq/data/regional_skew_hucs.csv``.

    Returns
    -------
    pandas.DataFrame

    Raises
    ------
    ValueError
        On missing columns, an unknown rule, a malformed HUC, a HUC repeated with
        overlapping or empty valid states, a member row without valid states, or a
        row without a source.
    """
    df = pd.read_csv(path or HUC_TABLE, dtype=str, keep_default_na=False)
    missing = [c for c in HUC_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"regional skew HUC table missing columns: {missing}")
    bad = set(df["rule"]) - HUC_RULES
    if bad:
        raise ValueError(f"unknown rule value(s): {sorted(bad)}")
    malformed = [h for h in df["huc"] if not _is_huc(h)]
    if malformed:
        raise ValueError(f"malformed HUC(s): {malformed[:5]}")
    # One HUC may carry a row per study (overlapping studies, #204), so long as each
    # state sees at most one: the rows' valid_states must be non-empty and disjoint.
    clashes = []
    for h, group in df[df["huc"].duplicated(keep=False)].groupby("huc"):
        sets = [_state_set(v) for v in group["valid_states"]]
        if any(not x for x in sets) or sum(map(len, sets)) != len(set().union(*sets)):
            clashes.append(str(h))
    if clashes:
        raise ValueError(
            f"duplicate HUC(s) whose rows share a state or name none: {sorted(clashes)}"
        )
    if (df.loc[df["rule"] == "member", "valid_states"].str.strip() == "").any():
        raise ValueError("member rows need valid_states")
    if (df["source"].str.strip() == "").any():
        raise ValueError("every HUC row needs a source")
    return df


def _state_set(valid_states: object) -> Set[str]:
    return {x.strip() for x in str(valid_states).split(";") if x.strip()}


def _for_state(rows: pd.DataFrame, state: str) -> pd.DataFrame:
    """Rows that apply in ``state``: those naming it, and those naming no state."""
    keep = [not _state_set(v) or state in _state_set(v) for v in rows["valid_states"]]
    return rows[keep]


def _state_bounded(
    state: str, hucs: pd.DataFrame, path: Union[str, Path, None], allow_provisional: bool
) -> bool:
    """Whether ``state`` has one usable row whose study has no membership rows.

    Such a study (Maine's statewide one) is bounded by the state line, so the
    state-level fallback applies even inside a unit another study's rows cover.
    """
    table = load_table(path)
    rows = table[table["state"] == state]
    if not allow_provisional:
        rows = rows[rows["status"] != "provisional"]
    return (
        len(rows) == 1
        and rows["status"].iloc[0] in _usable(allow_provisional)
        and str(rows["skew_region"].iloc[0]) not in set(hucs["skew_region"])
    )


def _foreign_state(huc: str, state: Optional[str], touched: Set[str]) -> str:
    """The refusal for a ``state`` the HUC does not touch."""
    return (
        f"HUC {huc} lies in {', '.join(sorted(touched))}, not in {state} (Watershed "
        "Boundary Dataset); check the state and the HUC. A study the HUC's own states "
        "use is not decided by another state's."
    )


def _states_of(huc: str, path: Union[str, Path, None]) -> Set[str]:
    """States the HUC touches, from the packaged HUC8 table; empty if unknown."""
    df = pd.read_csv(path or HUC8_STATES_TABLE, dtype=str, keep_default_na=False)
    if len(huc) < 8:
        rows = df[df["huc8"].str.startswith(huc)]
    else:
        rows = df[df["huc8"] == huc[:8]]
    return {s for states in rows["states"] for s in states.split(",") if s}


def regional_skew_at_huc(
    huc: str,
    state: Optional[str] = None,
    *,
    path: Union[str, Path, None] = None,
    huc_path: Union[str, Path, None] = None,
    states_path: Union[str, Path, None] = None,
    point: Optional[Tuple[float, float]] = None,
    site_no: Optional[str] = None,
    timeout: int = 60,
    allow_provisional: bool = False,
    allow_state_fallback: bool = True,
    drainage_area_sqmi: Optional[float] = None,
) -> RegionalSkew:
    """Return the verified regional skew for a hydrologic unit.

    In a state whose USGS practice is Bulletin 17B Plate I
    (:data:`flowfreq.plate_i.PLATE_I_STATES`: MT, ND, SD, WY) the result is the Plate I
    generalized skew instead, SE 0.55: the value USGS tabulated for ``site_no``, else
    Plate I at ``point``. That includes western Montana's Columbia basin and Wyoming's
    Snake headwaters, which the Pacific Northwest study covers or borders but USGS has
    not applied there. With
    ``allow_provisional=True`` a provisional flowfreq study covering the unit still
    wins there, as before.

    Skew studies define their regions by drainage, so membership is decided
    by hydrologic unit: the most specific (longest) prefix of ``huc`` listed
    in ``regional_skew_hucs.csv`` decides. A unit whose membership row
    excludes it or leaves it unresolved raises: the state-level fallback below
    applies only where no membership row exists.

    Studies overlap (HU 05 is the Great Lakes and Ohio study in Ohio and
    SIR 2025-5110's Skew Region 2 in West Virginia), so a unit may carry one
    row per study, and only the rows whose ``valid_states`` name the site's
    state (``state``, or the one state the HUC8 lies in) are considered. Where
    none does and the state's own single usable row belongs to a study with no
    membership rows (Maine's statewide study inside New England's HU 01), the
    unit is treated as one without membership.

    A unit with no membership row at all (the HUC table encodes only some
    studies) falls back to the site's state: if the state has exactly one row
    in ``regional_skew.csv`` and it is usable, that row is returned with a
    ``STATE-LEVEL FALLBACK`` advisory. A state with several rows raises and
    lists them -- a pending row marks an area the verified value does not
    cover -- and a pending-only state raises with its notes. Units with
    membership never reach the fallback.

    Parameters
    ----------
    huc : str
        Hydrologic unit code, 2 to 12 digits. A 12-digit HU is the reliable
        input: a coarser unit that is only partly inside a study (or partly
        inside one of its exclusions) raises rather than guess.
    state : str, optional
        Two-letter postal code of the site. Needed only where the HU crosses
        into a state the study does not cover (e.g. Snake headwaters units
        shared by Idaho and Wyoming), and by the state-level fallback for a
        HUC8 the HUC8-states table does not list or lists in two states;
        otherwise inferred from the HUC8. A state the HUC8-states table says
        the HUC does not touch is refused, unless the study the HUC's own
        states use covers it too (a Washington unit given ``"OR"``, both in the
        Pacific Northwest study).
    path : str or Path, optional
        Override for the regional skew value table.
    huc_path, states_path : str or Path, optional
        Overrides for the HUC membership and HUC8-states tables.
    point : (float, float), optional
        The site's ``(lat, lon)``. Consulted for a ``boundary`` HU -- one
        the Snake River Plain exclusion covers in part -- which is then decided
        by a live query of the SIR 2016-5083 region polygons
        (:data:`IDAHO_REGIONS_QUERY_URL`); without it such an HU raises. And in a
        Plate I state, where it locates the Plate I value.
    site_no : str, optional
        The gage, in a Plate I state: one USGS tabulated takes that value.
    timeout : int
        Request timeout for that query, seconds.
    allow_provisional : bool
        Also accept a provisional (flowfreq-developed, non-USGS) study. The
        result then has ``provisional=True`` and an advisory.
    allow_state_fallback : bool
        Fall back to the state's single row when no membership is encoded for
        the unit (see above). ``False`` raises there instead.
    drainage_area_sqmi : float, optional
        The site's drainage area. A region with an applicable range
        (:data:`DRAINAGE_AREA_RANGES`, Alaska's skew areas) raises outside it;
        without it the result carries the range as an advisory.

    Returns
    -------
    RegionalSkew
        With ``advisory`` set when the value is a state-level fallback, when
        it is provisional, when the study covers the site but the state has
        no verified row adopting it, or when it is Bulletin 17B Plate I.

    Raises
    ------
    ValueError
        ``huc`` is not 2-12 digits of even length.
    RegionalSkewUnavailable
        No verified study covers the HU and the state-level fallback does not
        apply (it is off, the state is ambiguous, or the state has other than
        one usable row); it is excluded by its study (the Snake River Plain),
        unresolved by the report, only partly covered at the resolution
        given, or in a state the study does not cover; or ``state`` is one the HUC
        does not touch (see ``state``); or, in a Plate I state, the gage is not
        tabulated and ``point`` is missing or off the Plate I grid.
    """
    huc = str(huc).strip()
    if not _is_huc(huc):
        raise ValueError(f"huc must be 2-12 digits of even length, got {huc!r}")

    def membership(provisional: bool) -> RegionalSkew:
        return _by_membership(
            huc,
            state,
            path=path,
            huc_path=huc_path,
            states_path=states_path,
            point=point,
            timeout=timeout,
            allow_provisional=provisional,
            allow_state_fallback=allow_state_fallback,
            drainage_area_sqmi=drainage_area_sqmi,
        )

    plate_state = _plate_i_state(huc, state, states_path)
    if plate_state is None:
        return membership(allow_provisional)
    if allow_provisional:
        try:
            found: Optional[RegionalSkew] = membership(True)
        except RegionalSkewUnavailable:
            found = None
        if found is not None and found.provisional:
            return found
    return plate_i_skew(plate_state, site_no=site_no, point=point)


def _plate_i_state(
    huc: str, state: Optional[str], states_path: Union[str, Path, None]
) -> Optional[str]:
    """The site's state if it is a Plate I state: given, or the HUC's only state."""
    touched = _states_of(huc, states_path)
    if state:
        st = state.upper()
        # A state the HUC does not touch is left to the membership lookup, which refuses it.
        foreign = bool(touched) and st not in touched
        return st if st in plate_i.PLATE_I_STATES and not foreign else None
    if len(touched) == 1:
        only = next(iter(touched))
        return only if only in plate_i.PLATE_I_STATES else None
    return None


def plate_i_skew(
    state: str,
    *,
    site_no: Optional[str] = None,
    point: Optional[Tuple[float, float]] = None,
) -> RegionalSkew:
    """The Bulletin 17B Plate I regional skew in a Plate I state.

    Parameters
    ----------
    state : str
        Postal code, one of :data:`flowfreq.plate_i.PLATE_I_STATES`.
    site_no : str, optional
        A gage USGS tabulated (SIR 2025-5019, SIR 2018-5046) takes that value.
    point : (float, float), optional
        ``(lat, lon)``: Plate I there, for any other site.

    Returns
    -------
    RegionalSkew
        MSE 0.3025 (SE 0.55), with the Plate I advisory.

    Raises
    ------
    RegionalSkewUnavailable
        Not tabulated, and ``point`` is missing or off the grid.
    ValueError
        ``state`` is not a Plate I state.
    """
    st = state.upper()
    try:
        skew, citation, table = plate_i.lookup(st, site_no=site_no, point=point)
    except plate_i.PlateIUnavailable as exc:
        raise RegionalSkewUnavailable(str(exc)) from exc
    advisory = plate_i.advisory(st)
    logger.warning("%s: %s", site_no or point, advisory)
    return RegionalSkew(
        state=st,
        skew_region=plate_i.SKEW_REGION,
        skew=skew,
        skew_mse=plate_i.PLATE_I_MSE,
        citation=citation,
        table=table,
        advisory=advisory,
    )


def _by_membership(
    huc: str,
    state: Optional[str] = None,
    *,
    path: Union[str, Path, None] = None,
    huc_path: Union[str, Path, None] = None,
    states_path: Union[str, Path, None] = None,
    point: Optional[Tuple[float, float]] = None,
    timeout: int = 60,
    allow_provisional: bool = False,
    allow_state_fallback: bool = True,
    drainage_area_sqmi: Optional[float] = None,
) -> RegionalSkew:
    """:func:`regional_skew_at_huc` by study membership alone, without Plate I."""
    st = state.upper() if state else None
    # A state the HUC is known not to touch (WBD's own list) is a wrong state or a wrong
    # HUC. It may still name a study the HUC's own states share (a WA unit given "OR",
    # both in the Pacific Northwest study); anything else would be that state's skew.
    touched_by_huc = _states_of(huc, states_path)
    foreign_state = bool(st and touched_by_huc and st not in touched_by_huc)
    hucs = load_huc_table(huc_path)
    matches, finer = _membership_rows(huc, hucs)
    if not (matches.empty and finer.empty):
        # Overlapping studies: keep the rows for the site's state (given, or the one
        # state the HUC8 lies in). None applying there keeps the refusal below, unless
        # the state's own study is bounded by the state line.
        site = st
        if site is None:
            touched_first = _states_of(huc, states_path)
            if len(touched_first) == 1:
                site = next(iter(touched_first))
            elif touched_first:
                rows = pd.concat([matches, finer])
                if all(_for_state(rows, t).empty for t in touched_first):
                    # A multi-state unit none of whose states a matched row covers is,
                    # for each of them, a unit without membership: the fallback asks
                    # for state=.
                    matches, finer = matches.iloc[0:0], finer.iloc[0:0]
                else:
                    # Keep the rows that apply in at least one touched state, so the
                    # refusal below names a study that is actually in play.
                    def _in_play(df: pd.DataFrame) -> pd.DataFrame:
                        keep = [
                            not _state_set(v) or bool(_state_set(v) & touched_first)
                            for v in df["valid_states"]
                        ]
                        return df[keep]

                    matches, finer = _in_play(matches), _in_play(finer)
        if site is not None:
            own_matches, own_finer = _for_state(matches, site), _for_state(finer, site)
            if not (own_matches.empty and own_finer.empty):
                matches, finer = own_matches, own_finer
            elif _state_bounded(site, hucs, path, allow_provisional):
                # As for a unit with no membership: the fallback, or the no-study refusal.
                matches, finer = matches.iloc[0:0], finer.iloc[0:0]
                st = site
    if matches.empty and finer.empty:
        no_study = _no_study(huc)
        if foreign_state:
            raise RegionalSkewUnavailable(_foreign_state(huc, st, touched_by_huc))
        if not allow_state_fallback:
            raise RegionalSkewUnavailable(no_study)
        return _state_fallback(huc, st, no_study, path, states_path, allow_provisional)
    # Positional, not .loc[idxmax()]: idxmax returns a Hashable that newer
    # pandas-stubs (CI) reject as a .loc key; the row chosen is identical.
    best = (
        matches.iloc[int(matches["huc"].str.len().to_numpy().argmax())]
        if not matches.empty
        else None
    )
    outcomes = {(str(r.skew_region), str(r.rule)) for r in finer.itertuples()}
    if best is not None:
        outcomes.discard((str(best["skew_region"]), str(best["rule"])))
    if outcomes or best is None:
        listing = ", ".join(sorted(f"{r} ({rule})" for r, rule in outcomes))
        raise RegionalSkewUnavailable(
            f"HUC {huc} is only partly covered: units inside it are {listing}. "
            "Give the site's 12-digit HUC."
        )

    region, rule = str(best["skew_region"]), str(best["rule"])
    table = load_table(path)
    if rule == "boundary":
        if point is None:
            raise RegionalSkewUnavailable(
                f"HUC {huc} straddles the edge of the {region} ({best['notes']}); its code "
                "alone cannot decide. Use regional_skew_at(lat, lon) with the site location."
            )
        if _on_snake_river_plain(*point, timeout=timeout):
            rule = "excluded"
        else:
            outer = matches[matches["rule"] != "boundary"]
            if outer.empty:
                raise RegionalSkewUnavailable(_no_study(huc))
            best = outer.iloc[int(outer["huc"].str.len().to_numpy().argmax())]
            region, rule = str(best["skew_region"]), str(best["rule"])
    if rule == "excluded":
        # A dedicated exclusion region (the Snake River Plain) explains itself in its own
        # non-usable row; an exclusion from a usable study (Cape Cod from New England)
        # is explained by the membership row and its source.
        rows = table[table["skew_region"] == region]
        rows = rows[~rows["status"].isin(_usable(True))]
        if not rows.empty:
            why = str(rows["notes"].iloc[0])
            where = f"in the {region}"
        else:
            why = f"{best['notes']} ({best['source']})"
            where = f"excluded from the {region} study"
        raise RegionalSkewUnavailable(
            f"HUC {huc} is {where}, where no regional skew applies: {why}"
        )
    if rule == "unresolved":
        raise RegionalSkewUnavailable(
            f"HUC {huc} (unit {best['huc']}) is at the edge of the {region} study and "
            f"unresolved: {best['notes']}"
        )

    valid = set(str(best["valid_states"]).split(";"))
    touched = _states_of(huc, states_path)
    if st is None:
        if touched and not touched & valid:
            raise RegionalSkewUnavailable(
                f"HUC {huc} lies in {', '.join(sorted(touched))}, outside the {region} study "
                f"(which covers {', '.join(sorted(valid))})."
            )
        if not touched or not touched <= valid:
            raise RegionalSkewUnavailable(
                f"HUC {huc} touches {', '.join(sorted(touched)) or 'unknown states'}; the "
                f"{region} study covers only {', '.join(sorted(valid))}. Pass state=."
            )
        if len(touched) == 1:
            st = next(iter(touched))
    elif st not in valid:
        raise RegionalSkewUnavailable(
            f"{st} is outside the {region} study (which covers {', '.join(sorted(valid))})."
        )
    elif foreign_state and not touched_by_huc & valid:
        raise RegionalSkewUnavailable(_foreign_state(huc, st, touched_by_huc))

    in_region = table[table["skew_region"] == region]
    verified = in_region[in_region["status"].isin(_usable(allow_provisional))]
    if verified.empty:
        if (in_region["status"] == "provisional").any():
            raise RegionalSkewUnavailable(
                f"The {region} skew is provisional (a flowfreq study, not USGS); pass "
                "allow_provisional=True to use it."
            )
        raise RegionalSkewUnavailable(f"No verified row for skew region {region!r}")
    values = verified[["skew", "skew_mse", "effective_record_years"]].drop_duplicates()
    if len(values) != 1:
        raise ValueError(f"verified rows for {region!r} disagree: {values.values.tolist()}")
    own = verified[verified["state"] == st] if st else verified.iloc[0:0]
    advisory = ""
    if own.empty:
        r = verified.sort_values("state").iloc[0]
        unadopted = sorted({st} if st else touched - set(verified["state"]))
        if unadopted:
            advisory = (
                f"{', '.join(unadopted)} has no verified row adopting the {region} study; the "
                f"value is the study's own. Read the {', '.join(unadopted)} notes in "
                "regional_skew.csv before using it."
            )
            logger.warning("HUC %s: %s", huc, advisory)
    else:
        r = own.iloc[0]
    provisional = r["status"] == "provisional"
    if provisional:
        note = _provisional_advisory(region)
        logger.warning("HUC %s: %s", huc, note)
        advisory = f"{note} {advisory}".strip()
    if drainage_area_sqmi is not None and not math.isfinite(drainage_area_sqmi):
        drainage_area_sqmi = None  # unknown: the range becomes an advisory
    if region in DRAINAGE_AREA_RANGES:
        lo, hi = DRAINAGE_AREA_RANGES[region]
        if drainage_area_sqmi is not None and not lo <= drainage_area_sqmi <= hi:
            raise RegionalSkewUnavailable(
                f"Drainage area {drainage_area_sqmi:g} mi2 is outside the {region}'s "
                f"applicable range, {lo:g}-{hi:g} mi2: use station skew ({r['table']})."
            )
        if drainage_area_sqmi is None:
            note = (
                f"The {region} applies only for drainage areas of {lo:g}-{hi:g} mi2; "
                "outside that range use station skew."
            )
            logger.warning("HUC %s: %s", huc, note)
            advisory = f"{advisory} {note}".strip()
    erl = r["effective_record_years"]
    return RegionalSkew(
        state=st or ",".join(sorted(touched)),
        skew_region=region,
        skew=float(r["skew"]),
        skew_mse=float(r["skew_mse"]),
        citation=str(r["citation"]),
        table="" if pd.isna(r["table"]) else str(r["table"]),
        effective_record_years=None if pd.isna(erl) else float(erl),
        advisory=advisory,
        provisional=bool(provisional),
    )


def _no_study(huc: str) -> str:
    """The refusal for a unit no membership row covers."""
    return (
        f"No verified regional skew study covers HUC {huc}. Supply "
        "regional_skew/regional_skew_mse explicitly (Bulletin 17C p. 31: consult the USGS)."
    )


def _membership_rows(huc: str, hucs: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Membership rows at or above ``huc`` (prefixes of it) and those inside it.

    A listed unit *inside* the query with a different outcome makes a coarse
    query ambiguous (e.g. a HUC8 part of which is Snake River Plain).
    """
    matches = hucs[[huc.startswith(h) for h in hucs["huc"]]]
    finer = hucs[hucs["huc"].str.startswith(huc) & (hucs["huc"].str.len() > len(huc))]
    return matches, finer


def _has_membership(huc: str, huc_path: Union[str, Path, None] = None) -> bool:
    """True if a membership row covers ``huc``, or lies inside it."""
    matches, finer = _membership_rows(huc, load_huc_table(huc_path))
    return not (matches.empty and finer.empty)


def _state_fallback(
    huc: str,
    st: Optional[str],
    no_study: str,
    path: Union[str, Path, None],
    states_path: Union[str, Path, None],
    allow_provisional: bool,
) -> RegionalSkew:
    """The state's one usable row, for a unit no membership row covers.

    Raises ``RegionalSkewUnavailable`` (``no_study`` first) when the state is
    ambiguous, or has other than one row visible at this opt-in, or that row
    is not usable.
    """
    if st is None:
        touched = _states_of(huc, states_path)
        if len(touched) != 1:
            where = f"touches {', '.join(sorted(touched))}" if touched else "is in no known state"
            raise RegionalSkewUnavailable(
                f"{no_study} HUC {huc} {where}; pass state= for the state-level fallback."
            )
        st = next(iter(touched))
    table = load_table(path)
    rows = table[table["state"] == st]
    if not allow_provisional:
        # As in regional_skew_for: without opt-in a provisional row is invisible.
        rows = rows[rows["status"] != "provisional"]
    if len(rows) > 1:
        listing = ", ".join(
            f"{r.skew_region!r} ({r.status})" for r in rows.sort_values("skew_region").itertuples()
        )
        raise RegionalSkewUnavailable(
            f"{no_study} No state-level fallback: {st} has {len(rows)} skew regions: {listing}. "
            f"Choose one with regional_skew_for({st!r}, skew_region)."
        )
    if rows.empty or rows["status"].iloc[0] not in _usable(allow_provisional):
        if ((table["state"] == st) & (table["status"] == "provisional")).any():
            why = "its row is provisional, not USGS; pass allow_provisional=True to use it"
        elif not rows.empty:
            note = str(rows["notes"].iloc[0])
            why = "pending: " + note.split(". ", 1)[0].rstrip(".") + "; see regional_skew.csv"
        else:
            why = "no entry"
        raise RegionalSkewUnavailable(f"{no_study} No state-level fallback for {st} ({why}).")
    region = str(rows["skew_region"].iloc[0])
    base = regional_skew_for(st, region, path=path, allow_provisional=allow_provisional)
    advisory = (
        f"STATE-LEVEL FALLBACK: no HUC membership is encoded for {st}; the {region!r} value "
        f"applies statewide and may not cover every basin in HUC {huc}. See the row's notes."
    )
    logger.warning("HUC %s: %s", huc, advisory)
    return replace(base, advisory=f"{base.advisory} {advisory}".strip())


def regional_skew_for_site(
    site_no: str,
    *,
    timeout: int = 60,
    allow_provisional: bool = False,
    allow_state_fallback: bool = True,
    drainage_area_sqmi: Optional[float] = None,
) -> RegionalSkew:
    """Regional skew for a USGS monitoring location, from its own HUC.

    Uses the Water Data API monitoring-locations record
    (:func:`flowfreq.waterdata.fetch_monitoring_location`): its 12-digit
    ``hydrologic_unit_code``, its ``state_code`` and its ``drainage_area``. In a
    Plate I state (MT, ND, SD, WY) a gage USGS tabulated takes that generalized skew; any
    other takes Plate I at the record's coordinates, fetched with
    :func:`flowfreq.waterdata.fetch_monitoring_location_feature`.

    Parameters
    ----------
    site_no : str
        USGS site number.
    timeout : int
        Request timeout, seconds.
    allow_provisional, allow_state_fallback : bool
        Passed to :func:`regional_skew_at_huc`.
    drainage_area_sqmi : float, optional
        Overrides the record's ``drainage_area`` for a region with an applicable
        drainage-area range (:data:`DRAINAGE_AREA_RANGES`).

    Returns
    -------
    RegionalSkew

    Raises
    ------
    RegionalSkewUnavailable
        The site has no HUC on record, or :func:`regional_skew_at_huc` raises.
    requests.RequestException
        The monitoring-location request failed.
    """
    from flowfreq.waterdata import fetch_monitoring_location, fetch_monitoring_location_feature

    props = fetch_monitoring_location(str(site_no), timeout=timeout)
    huc = str(props.get("hydrologic_unit_code") or "").strip()
    if not huc:
        raise RegionalSkewUnavailable(f"Site {site_no} has no hydrologic_unit_code on record")
    state = STATE_FIPS.get(str(props.get("state_code") or "").zfill(2))
    if drainage_area_sqmi is None and props.get("drainage_area") not in (None, ""):
        try:
            drainage_area_sqmi = float(props["drainage_area"])
        except (TypeError, ValueError):
            logger.debug("site %s: unusable drainage_area %r", site_no, props["drainage_area"])
    point: Optional[Tuple[float, float]] = None
    if state in plate_i.PLATE_I_STATES and plate_i.tabulated(str(site_no)) is None:
        # Plate I varies by location; the coordinates are in the feature's geometry.
        geometry = fetch_monitoring_location_feature(str(site_no), timeout).get("geometry") or {}
        coords = geometry.get("coordinates") or []
        if len(coords) >= 2:
            point = (float(coords[1]), float(coords[0]))
    return regional_skew_at_huc(
        huc,
        state,
        point=point,
        site_no=str(site_no),
        allow_provisional=allow_provisional,
        allow_state_fallback=allow_state_fallback,
        drainage_area_sqmi=drainage_area_sqmi,
    )


def huc12_at(lat: float, lon: float, *, timeout: int = 60) -> Tuple[str, List[str]]:
    """The 12-digit hydrologic unit containing a point, and the states it touches.

    Queries the USGS Watershed Boundary Dataset map service
    (:data:`WBD_HU12_QUERY_URL`).

    Parameters
    ----------
    lat, lon : float
        WGS84 decimal degrees.
    timeout : int
        Request timeout, seconds.

    Returns
    -------
    (str, list of str)
        HU12 code and its WBD ``states`` (postal codes; ``CN`` is Canada).

    Raises
    ------
    ValueError
        Coordinates out of range.
    RegionalSkewUnavailable
        No HU12 contains the point.
    requests.RequestException
        The request failed or the service returned an error.
    """
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError(f"({lat}, {lon}) is not a WGS84 latitude/longitude")
    params = {
        "geometry": f"{lon},{lat}",
        "geometryType": "esriGeometryPoint",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "huc12,states",
        "returnGeometry": "false",
        "f": "json",
    }
    try:
        response = _map_service_get(WBD_HU12_QUERY_URL, params, timeout)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise requests.RequestException(f"WBD HU12 query failed at ({lat}, {lon}): {exc}") from exc
    if not isinstance(payload, dict) or "error" in payload:
        raise requests.RequestException(f"WBD HU12 query error at ({lat}, {lon}): {payload}")
    feats = payload.get("features") or []
    if not feats:
        raise RegionalSkewUnavailable(f"No hydrologic unit contains ({lat}, {lon})")
    attrs = feats[0].get("attributes") or {}
    states = [s for s in str(attrs.get("states") or "").split(",") if s]
    return str(attrs.get("huc12")), states


def regional_skew_at(
    lat: float,
    lon: float,
    state: Optional[str] = None,
    *,
    timeout: int = 60,
    allow_provisional: bool = False,
    allow_state_fallback: bool = True,
    drainage_area_sqmi: Optional[float] = None,
) -> RegionalSkew:
    """Regional skew for a point, via the Watershed Boundary Dataset HU12 there.

    The point's HU12 decides membership (:func:`regional_skew_at_huc`); an
    HU12 only partly on the Snake River Plain is decided by the point itself.

    Parameters
    ----------
    lat, lon : float
        WGS84 decimal degrees of the site (the gage or basin outlet).
    state : str, optional
        Postal code of the site. Taken from the HU12 when its WBD ``states``
        name one state. Needed for an HU12 on a state line the study stops
        at, and for a border HU12 (WBD names several states) that no
        membership row covers: the state-level fallback then needs to know
        which state's row applies.
    timeout : int
        Request timeout, seconds.
    allow_provisional, allow_state_fallback : bool
        Passed to :func:`regional_skew_at_huc`. With the fallback on, an HU12
        no membership row covers takes its state's single usable row, with a
        ``STATE-LEVEL FALLBACK`` advisory.
    drainage_area_sqmi : float, optional
        Passed to :func:`regional_skew_at_huc` (Alaska's skew areas apply only
        within a drainage-area range).

    Returns
    -------
    RegionalSkew

    Raises
    ------
    RegionalSkewUnavailable
        As :func:`regional_skew_at_huc` raises; and the HU12 is on a state
        border, no membership row covers it and ``state`` was not given (the
        message names the states WBD reports); or the HU12 crosses into a
        state the study does not cover.
    requests.RequestException
        The WBD request failed.
    """
    if state and state.upper() in plate_i.PLATE_I_STATES and not allow_provisional:
        # Plate I is read at the point itself: no hydrologic unit is needed.
        return plate_i_skew(state, point=(lat, lon))
    huc, states = huc12_at(lat, lon, timeout=timeout)
    if state is None and len(states) == 1:
        state = states[0]
    if state is None and len(states) > 1 and allow_state_fallback and not _has_membership(huc):
        # WBD just reported more than one state; the HUC8-states table (nationwide
        # since #205) says the same and cannot choose between them, so the caller must.
        raise RegionalSkewUnavailable(
            f"{_no_study(huc)} HUC {huc} touches {', '.join(sorted(states))}; "
            "pass state= to choose the state-level fallback."
        )
    return regional_skew_at_huc(
        huc,
        state,
        point=(lat, lon),
        timeout=timeout,
        allow_provisional=allow_provisional,
        allow_state_fallback=allow_state_fallback,
        drainage_area_sqmi=drainage_area_sqmi,
    )


def _on_snake_river_plain(lat: float, lon: float, *, timeout: int = 60) -> bool:
    """True if the point is in none of Idaho's SIR 2016-5083 peak-flow regions."""
    params = {
        "geometry": f"{lon},{lat}",
        "geometryType": "esriGeometryPoint",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "where": "NAME LIKE 'Peak_Flow_Region%2016_5083'",
        "outFields": "NAME",
        "returnGeometry": "false",
        "f": "json",
    }
    try:
        response = _map_service_get(IDAHO_REGIONS_QUERY_URL, params, timeout)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise requests.RequestException(
            f"StreamStats Idaho region query failed at ({lat}, {lon}): {exc}"
        ) from exc
    if not isinstance(payload, dict) or "error" in payload or "features" not in payload:
        raise requests.RequestException(
            f"StreamStats Idaho region query error at ({lat}, {lon}): {payload}"
        )
    return not payload["features"]
