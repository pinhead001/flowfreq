"""Flood-frequency estimates at ungaged sites from published regression equations.

This module holds :class:`SiteEstimate`, the result of an estimate at an ungaged
location; :func:`assemble`, the pure assembly of that estimate from inputs a caller
has already fetched (the located NSS regression regions, the basin characteristics,
and a state's equation library); and :func:`estimate_at_site`, the entry point that
fetches those inputs -- the library from the packaged data, the delineation and the
region location from StreamStats -- and assembles them, weighting in a caller's
at-site fit when the basin lies in a single region.

Assembly rules
--------------
- Each located region is mapped to a library region with
  :func:`region_for_nss_code`. A region with no library match is reported in
  ``unmatched`` and the estimate proceeds on the rest; if none matches,
  :class:`~flowfreq.regression.library.EquationsUnavailable` names the codes.
- A matched region with ``percent_weight`` 0 (NSS rounds to a whole percent, so a sliver
  under 0.5% arrives as 0) contributes nothing and is dropped before anything is
  evaluated, so a basin effectively in one region keeps that region's interval.
- A matched region whose equations need a characteristic the basin does not carry is
  skipped and the missing codes are reported by its NSS code. The equations checked are
  those at the requested AEPs when the region publishes every one of them, else (no
  request, or a requested AEP it does not publish) every AEP it publishes.
- The default AEPs are those every region that remains publishes, largest first; none in
  common raises :class:`~flowfreq.regression.library.EquationsUnavailable`.
- NSS serves superseded and current equation sets for one area side by side, each at
  its full ``percent_weight``. When the remaining regions' weights sum to more than
  100 % (beyond NSS's whole-percent rounding) they are alternatives, not a partition:
  ``region=`` chooses one and the others are reported as ``alternatives``; without a
  choice a published rule decides if there is one (drainage-area classes, region gates), then
  the library's order of preference (Iowa's full sets before its drainage-area-only sets),
  and otherwise :class:`OverlappingRegionsError` lists the candidates. ``region=`` may instead be
  a sequence of codes, one per side of a region boundary, whose ``percent_weight`` sums
  to 100 % (within the same tolerance): they are used together as a partition and the
  rest are ``alternatives``.
- A basin partly outside the state gives each alternative set only its in-state share, so
  the sum need not pass 100. Sets the library marks as alternatives (preference tiers,
  companions, region gates that admit the basin against ones that refuse it) are an overlap whatever their sum, and the in-state share stands in for 100 %
  in every rule above (``_overlap_layers``).
- A set NSS does not locate (``StateLibrary.named_regions``) is used only when ``region=`` is
  its code, and then for the whole basin: what NSS located becomes ``alternatives``.
- Area fractions come from NSS's ``percent_weight`` (what NSS itself weights by),
  renormalised over the regions actually used.
- One region gives its own prediction interval; several give an area-weighted flow with
  no interval and ``interval_method="none: area-weighted across N regions"``.
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple, Union

import numpy as np
import pandas as pd

from flowfreq.aep import match_aep
from flowfreq.core import FrequencyResults
from flowfreq.gage_weighting import require_variance_log, weight_with_regression
from flowfreq.regression.equations import (
    OutOfRangeError,
    RegressionEquation,
    RegressionEstimate,
    evaluate,
    evaluate_weighted,
    input_codes,
)
from flowfreq.regression.jurisdictions import jurisdiction
from flowfreq.regression.library import (
    OPT_IN_SUBDIRS,
    EquationsUnavailable,
    StateLibrary,
    available_states,
    load_state,
    nss_snapshot_states,
)
from flowfreq.streamstats import (
    PERCENT_WEIGHT_TOL,
    RegressionRegionLocation,
    StreamStatsCache,
    delineate_and_get_characteristics,
    locate_regression_regions,
)

logger = logging.getLogger(__name__)

__all__ = [
    "Assembly",
    "DEFAULT_WEIGHTING_SPACE",
    "OverlappingRegionsError",
    "SiteEstimate",
    "assemble",
    "estimate_at_site",
    "region_for_nss_code",
    "weighting_space_for",
]

#: Columns of :attr:`SiteEstimate.quantiles`, in order.
QUANTILE_COLUMNS: Tuple[str, ...] = (
    "aep",
    "flow_cfs",
    "lower",
    "upper",
    "interval_level",
    "interval_method",
    "extrapolated",
    "regions",
)

#: How a basin spanning several regression regions is area-averaged where the state's
#: library does not say: in flow (the owner's decision of 2026-12-07). SIR 2013-5086 (p. 34)
#: says StreamStats itself weights the regions' flows by drainage area, citing Ries and others
#: (2008), and the reports that do not say otherwise are silent on such a basin.
DEFAULT_WEIGHTING_SPACE = "linear"


def weighting_space_for(lib: StateLibrary, requested: Optional[str] = None) -> str:
    """The space a multi-region estimate is averaged in.

    Parameters
    ----------
    lib : StateLibrary
        The jurisdiction's equations; its ``weighting_space`` is the report's rule.
    requested : {"log", "linear"}, optional
        The caller's choice, which overrides the library.

    Returns
    -------
    str
        ``requested``, else the library's ``weighting_space``, else
        :data:`DEFAULT_WEIGHTING_SPACE` (``"linear"``).

    Raises
    ------
    ValueError
        If ``requested`` is neither ``"log"`` nor ``"linear"``.
    """
    if requested not in (None, "log", "linear"):
        raise ValueError(f"weighting_space must be 'log' or 'linear', got {requested!r}")
    return requested or lib.weighting_space or DEFAULT_WEIGHTING_SPACE


#: ``(fraction, estimate)`` pairs for one AEP, one per region used.
RegionEstimates = List[Tuple[float, RegressionEstimate]]


#: An NSS regression-region code.
NSS_CODE = re.compile(r"GC\d+", re.IGNORECASE)


def region_for_nss_code(lib: StateLibrary, code: str) -> Optional[str]:
    """Map an NSS region code to a library ``region_code``.

    Equality with an equation's ``region_code`` wins; otherwise the first
    ``region_code`` (in the library's own order) whose ``region_name`` contains the NSS
    code as a whole token. Verified files write names such as
    ``"Flood region 1 (SIR 2014-5211; NSS GC1618)"``; the token rule keeps ``GC161``
    from matching that name, and ``GC1`` from matching ``GC1618``.

    Parameters
    ----------
    lib : StateLibrary
    code : str
        The NSS region code, as :class:`~flowfreq.streamstats.RegressionRegionLocation`
        carries it.

    Returns
    -------
    str or None
        The library region code, or ``None`` when nothing matches.
    """
    if any(e.region_code == code for e in lib.equations):
        return code
    token = re.compile(rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])")
    for e in lib.equations:
        # A word of a named set's name ("Urban") is not a way to name it; an NSS code is.
        if e.region_code in lib.named_regions and not NSS_CODE.fullmatch(code):
            continue
        if e.region_name and token.search(e.region_name):
            return e.region_code
    return None


#: Outlet coordinates some equations use but StreamStats does not return (WY region 1's
#: LONG_OUT; MN's LAT_OUT and LONG_OUT). They are taken from the snapped pour point.
OUTLET_CODES = ("LAT_OUT", "LONG_OUT")


def outlet_coordinates(
    lib: StateLibrary, lat: float, lon: float, characteristics: Mapping[str, float]
) -> Dict[str, float]:
    """``LAT_OUT``/``LONG_OUT`` for ``lib``'s equations, from the outlet's coordinates.

    Only codes some equation in ``lib`` uses and ``characteristics`` lacks are
    returned. Reports differ on the sign of a west longitude: where every published
    range of the code is positive (WY's ``LONG_OUT``, 105.21-111.34, degrees west),
    the magnitude is used; otherwise the signed coordinate (MN's -96.12 to -91.66).

    Parameters
    ----------
    lib : StateLibrary
    lat, lon : float
        The outlet (the snapped pour point), WGS84 decimal degrees.
    characteristics : mapping of str to float
        What StreamStats returned; a code already present is not replaced.

    Returns
    -------
    dict of str to float
    """
    bounds: Dict[str, List[float]] = {}
    for eq in lib.equations:
        for v in (*eq.variables, *eq.applicability):
            if v.code in OUTLET_CODES:
                limits = [x for x in (v.minimum, v.maximum) if x is not None]
                bounds.setdefault(v.code, []).extend(limits)
    out: Dict[str, float] = {}
    for code, limits in bounds.items():
        if code in characteristics:
            continue
        value = lat if code == "LAT_OUT" else lon
        if limits and all(x > 0 for x in limits):
            value = abs(value)
        out[code] = float(value)
    return out


def _needed_codes(lib: StateLibrary, region_code: str, aeps: Sequence[float]) -> List[str]:
    """Every characteristic code the region's equations at ``aeps`` require."""
    codes: List[str] = []
    for aep in aeps:
        eq = lib.equation(region_code, aep)
        for code in input_codes(eq):
            if code not in codes:
                codes.append(code)
    return codes


def _codes(regions: Sequence[RegressionRegionLocation]) -> str:
    return ", ".join(r.code for r in regions) or "none"


#: ``(NSS code, library region name, citation year)`` for one candidate region.
Candidate = Tuple[str, str, Optional[int]]


#: Channel widths measured in the field or from aerial photographs (Montana, SIR 2020-5142).
#: StreamStats cannot compute them and returns 0, which means not measured, so a region that
#: needs one is skipped as if the characteristic were missing.
MEASURED_WIDTH_CODES = frozenset({"WACTCH", "WBANKFULL", "CHANWD_RS"})


class PartialCoverageError(EquationsUnavailable):
    """The regression regions used cover less of the basin than the caller requires.

    Raised by :func:`estimate_at_site` only when ``min_coverage_percent`` is given. Without
    it a partly covered basin is estimated from the part covered, with a caution.

    Attributes
    ----------
    covered_percent, required_percent : float
    """

    def __init__(self, covered_percent: float, required_percent: float, regions: str) -> None:
        self.covered_percent = covered_percent
        self.required_percent = required_percent
        super().__init__(
            f"the regression regions used ({regions}) cover {covered_percent:.0f} percent of "
            f"the basin, below the {required_percent:g} percent required "
            "(min_coverage_percent). The rest is in another state or country, or in a region "
            "with no equations here. Lower or drop min_coverage_percent to estimate from the "
            "part covered."
        )


class OverlappingRegionsError(EquationsUnavailable):
    """The located NSS regions overlap: they are alternative equation sets, not a partition.

    NSS serves superseded and current equation sets for the same area side by side,
    each at its full ``percent_weight``; averaging them would blend two estimates of the
    same thing. A caller chooses one with ``region=`` (API) or ``--region`` (CLI).
    Overlapping drainage-area classes (Alaska's GC1656 and GC1657) are not refused: the
    basin's DRNAREA picks one (``_drainage_area_class``).

    Parameters
    ----------
    state : str
        The jurisdiction.
    candidates : list of (str, str, int or None)
        ``(NSS code, library region name, citation year)`` for every region that could
        be used, in the located order.
    region : str, optional
        A choice that matched none of the candidates, named in the message.
    reason : str, optional
        Replaces the message's opening when the problem is more specific than "no
        choice" or "an unknown choice": a choice that NSS located but that was skipped,
        or a choice that covers only part of the basin (the regions overlap on a region
        boundary). The candidates are still listed after it.

    Attributes
    ----------
    candidates : list of (str, str, int or None)
    """

    def __init__(
        self,
        state: str,
        candidates: Sequence[Candidate],
        region: Optional[str] = None,
        *,
        reason: Optional[str] = None,
    ) -> None:
        self.candidates: List[Candidate] = list(candidates)
        listing = "\n".join(
            f"  {code}: {name} ({year if year is not None else 'year unknown'})"
            for code, name, year in self.candidates
        )
        if reason is not None:
            super().__init__(f"{state}: {reason}:\n{listing}")
            return
        head = (
            f"{state}: region {region!r} is not one of the overlapping NSS regions"
            if region is not None
            else f"{state}: the located NSS regions overlap (alternative equation sets for "
            "the same area, not a partition)"
        )
        super().__init__(
            f"{head}; choose one with region= (API) or --region (CLI), by NSS code or "
            f"library region code:\n{listing}"
        )


def _region_name(lib: StateLibrary, lib_code: str) -> str:
    """The library's name for a region (its first named equation's), else the code."""
    for e in lib.equations:
        if e.region_code == lib_code and e.region_name:
            return e.region_name
    return lib_code


def _region_citation(lib: StateLibrary, lib_code: str) -> Tuple[str, Optional[int]]:
    """``(citation text, year)`` of a region's first equation, as ``to_markdown`` cites it."""
    for e in lib.equations:
        if e.region_code == lib_code:
            c = e.citation
            text = c.publication + (f" ({c.year})" if c.year else "") + f", table {c.table}"
            return text, c.year
    return "", None


def _region_choices(region: Union[str, Sequence[str], None]) -> List[str]:
    """The ``region`` argument as a list of codes (empty when no choice was made).

    Raises
    ------
    ValueError
        If a sequence is empty or repeats a code (case-insensitively).
    """
    if region is None:
        return []
    if isinstance(region, str):
        return [region]
    codes = list(region)
    if not codes:
        raise ValueError("region must not be an empty sequence (use None for no choice)")
    seen: Set[str] = set()
    for code in codes:
        if code.upper() in seen:
            raise ValueError(f"region repeats the code {code!r}")
        seen.add(code.upper())
    return codes


def _why_not_in_use(
    choice: str,
    regions: Sequence[RegressionRegionLocation],
    region_codes: Mapping[str, str],
    unmatched: Sequence[RegressionRegionLocation],
    zero_weight: Sequence[RegressionRegionLocation],
    missing: Mapping[str, List[str]],
) -> Optional[str]:
    """Why a located region that ``choice`` names (NSS or library code) is not in use.

    ``None`` when ``choice`` names no located region at all.
    """
    wanted = choice.upper()
    for loc in regions:
        if loc.code.upper() != wanted and region_codes.get(loc.code, "").upper() != wanted:
            continue
        if any(u is loc for u in unmatched):
            return f"NSS located {loc.code}, but there is no library region for it"
        if any(z is loc for z in zero_weight):
            return f"NSS located {loc.code} at 0 % of the basin, so it was dropped"
        if loc.code in missing:
            return (
                f"NSS located {loc.code}, but it was skipped because the basin lacks "
                + ", ".join(missing[loc.code])
            )
    return None


@dataclass
class Assembly:
    """What :func:`assemble` produces: the estimate and what was left out of it.

    Attributes
    ----------
    quantiles : pandas.DataFrame
        One row per AEP with :data:`QUANTILE_COLUMNS`. ``regions`` is the NSS codes
        used, comma-separated; ``lower``, ``upper`` and ``interval_level`` are NaN where
        there is no interval.
    estimates : dict
        AEP to the ``(fraction, RegressionEstimate)`` pairs used for that row, in the
        order of ``used``. A single region carries fraction 1.0.
    used : list of RegressionRegionLocation
        The located regions the estimate rests on, in their original order.
    region_codes : dict
        NSS code to library ``region_code`` for every matched region (used or skipped).
    unmatched : list of RegressionRegionLocation
        Located regions with no library match.
    zero_weight : list of RegressionRegionLocation
        Matched regions with ``percent_weight`` 0, dropped unevaluated.
    missing : dict
        NSS region code to the characteristic codes the basin lacks, for every matched
        region skipped for that reason.
    alternatives : list of RegressionRegionLocation
        Overlapping regions set aside when ``region`` chose another (empty when the
        regions partition the basin).
    region_choice_source : str, optional
        Set when ``region`` named a library region that NSS did not locate (NSS located no
        peak-flow region mapping to the library, or does not serve the set), or when a rule
        chose among the located regions; else ``None``.
    """

    quantiles: pd.DataFrame
    estimates: Dict[float, RegionEstimates]
    used: List[RegressionRegionLocation]
    region_codes: Dict[str, str]
    unmatched: List[RegressionRegionLocation]
    zero_weight: List[RegressionRegionLocation]
    missing: Dict[str, List[str]]
    alternatives: List[RegressionRegionLocation] = field(default_factory=list)
    region_choice_source: Optional[str] = None
    #: The sum of the used regions' ``percent_weight`` before they were rescaled to 100: how
    #: much of the basin the estimate's regions cover. Under 100 where part of the basin is
    #: in another state, another country, or a region the library does not have. Where a set
    #: of ``named_regions`` stands in for what NSS located, the least the located regions can
    #: cover: the most any one report's regions add up to, and 0 where NSS located none.
    covered_percent: float = 100.0
    #: The located regions a set of ``named_regions`` stands in for (empty on every other path).
    stands_in_for: List[RegressionRegionLocation] = field(default_factory=list)


def _drainage_area_class(
    lib: StateLibrary,
    used: Sequence[Tuple[RegressionRegionLocation, str]],
    characteristics: Mapping[str, float],
    full: float = 100.0,
) -> Optional[Tuple[Tuple[RegressionRegionLocation, str], str]]:
    """The one overlapping region whose drainage-area range holds the basin, if the
    overlap is a set of drainage-area classes.

    Some studies split a state by drainage area rather than by geography, and NSS
    serves each class over the whole state: Alaska's SIR 2016-5024 has GC1656 for
    basins under 1,000 mi2 and GC1657 for larger ones, both located everywhere. Those
    regions overlap, but the choice between them is not the caller's to make. The
    overlap is read as drainage-area classes only when every candidate covers the whole
    basin, every equation of each bounds DRNAREA, and the candidates' ranges do not
    overlap (they may share an endpoint). The basin's DRNAREA must then fall in exactly
    one range; a basin on a shared endpoint, or outside every range, is left to the
    caller.

    Returns
    -------
    ((RegressionRegionLocation, str), str) or None
        The chosen pair and the reason recorded as ``region_choice_source``; None when
        the overlap is not drainage-area classes or the area does not decide it.
    """
    area = characteristics.get("DRNAREA")
    if area is None or not np.isfinite(area):
        return None
    ranges: List[Tuple[float, float, Tuple[RegressionRegionLocation, str]]] = []
    for pair in used:
        loc, lib_code = pair
        if loc.percent_weight < full - PERCENT_WEIGHT_TOL:
            return None
        lows: List[float] = []
        highs: List[float] = []
        for aep in lib.aeps(lib_code):
            var = next(
                (v for v in lib.equation(lib_code, aep).variables if v.code == "DRNAREA"), None
            )
            if var is None or var.minimum is None or var.maximum is None:
                return None
            lows.append(float(var.minimum))
            highs.append(float(var.maximum))
        ranges.append((min(lows), max(highs), pair))
    ranges.sort(key=lambda r: r[0])
    if any(b[0] < a[1] for a, b in zip(ranges, ranges[1:])):
        return None
    inside = [r for r in ranges if r[0] <= area <= r[1]]
    if len(inside) != 1:
        return None
    lo, hi, pair = inside[0]
    return pair, (
        f"drainage area: the overlapping regions are drainage-area classes, and "
        f"DRNAREA {area:g} mi2 is within {pair[0].code}'s range ({lo:g} to {hi:g} mi2)"
    )


def _gated_region(
    lib: StateLibrary,
    used: Sequence[Tuple[RegressionRegionLocation, str]],
    characteristics: Mapping[str, float],
    full: float = 100.0,
) -> Optional[Tuple[Tuple[RegressionRegionLocation, str], str]]:
    """The one overlapping region whose region gate admits the basin, if every candidate
    has a gate (:class:`~flowfreq.regression.library.RegionGate`).

    Arizona's High Elevation region (GC1618) and the region below it (GC1622 around
    Tucson, for example) are both located wherever the High Elevation polygon is drawn;
    SIR 2014-5211 assigns a basin by its mean elevation, 7,500 ft or more for High
    Elevation. NSS gates on ``ELEV`` without publishing the threshold, so the library
    carries it. Resolved only when every candidate covers the whole basin and has a gate,
    each gate's characteristic is known, and exactly one admits the basin; otherwise the
    overlap is the caller's.

    Returns
    -------
    ((RegressionRegionLocation, str), str) or None
        The chosen pair and the reason recorded as ``region_choice_source``.
    """
    admitted = []
    for pair in used:
        loc, lib_code = pair
        gate = lib.region_gates.get(lib_code)
        if gate is None or loc.percent_weight < full - PERCENT_WEIGHT_TOL:
            return None
        value = characteristics.get(gate.variable)
        if value is None or not np.isfinite(value):
            return None
        if gate.admits(float(value)):
            admitted.append((pair, gate, float(value)))
    if len(admitted) != 1:
        return None
    pair, gate, value = admitted[0]
    return pair, (
        f"region gate: {gate.variable} {value:g}{' ' + gate.units if gate.units else ''} "
        f"admits only {pair[0].code} ({gate.describe()}"
        + (f"; {gate.source}" if gate.source else "")
        + ")"
    )


def _preferred_regions(
    lib: StateLibrary,
    used: Sequence[Tuple[RegressionRegionLocation, str]],
    full: float = 100.0,
) -> Optional[Tuple[List[Tuple[RegressionRegionLocation, str]], str]]:
    """The first tier of the library's order of preference that covers the basin.

    ``used`` holds only the regions the basin has the characteristics for, so a full set
    with a characteristic missing is already gone. A tier covering one side of a region
    boundary is passed over rather than mixed with another tier: the basin gets one kind of
    equation throughout.

    Returns
    -------
    (list of (RegressionRegionLocation, str), str) or None
        The pairs and the reason recorded as ``region_choice_source``; None when the library
        has no preference, a candidate is not in it, or no tier covers the basin.
    """
    preference = lib.region_preference
    if preference is None:
        return None
    if any(all(c not in tier for tier in preference.tiers) for _, c in used):
        return None
    for tier in preference.tiers:
        picked = [pair for pair in used if pair[1] in tier]
        tol = max(PERCENT_WEIGHT_TOL, 0.5 * len(picked))
        if picked and abs(sum(r.percent_weight for r, _ in picked) - full) <= tol:
            return picked, (
                f"region preference: {', '.join(r.code for r, _ in picked)}; {preference.basis}"
            )
    return None


def _overlap_layers(
    lib: StateLibrary,
    used: Sequence[Tuple[RegressionRegionLocation, str]],
    characteristics: Mapping[str, float],
) -> Optional[float]:
    """The basin's in-state share, when the library says the used sets overlap.

    NSS gives each located set its share of the basin *inside the state*, so two
    alternative sets for the same ground each carry that share. Their sum passes 100 only
    when more than half the basin is in the state; below that the sum cannot tell them
    from a partition, and they used to be area-weighted together. The library says which
    sets are alternatives: preference tiers (Iowa's, Vermont's), a set and its companion,
    and region gates where one gate admits the basin and another refuses it (Maryland's
    rural and urban sets, Arizona's High Elevation). Each puts the sets in layers, and sets
    in different layers overlap. Montana's measurement methods are not used: NW-BF and
    NWF-AC are different ground, and a mix of methods has its own refusal
    (``StateLibrary.method_groups``).

    Returns
    -------
    float or None
        The in-state share -- the largest layer's total weight, a set no rule places
        counted in every layer -- when the used sets fall in two or more layers; None when
        the library does not mark them as alternatives.
    """
    keys: Dict[str, Tuple[Any, ...]] = {}
    for _, code in used:
        key: List[Any] = []
        if lib.region_preference is not None:
            tiers = lib.region_preference.tiers
            key.append(("tier", next((i for i, t in enumerate(tiers) if code in t), None)))
        if lib.companion_regions:
            key.append(("companion", code in set(lib.companion_regions.values())))
        gate = lib.region_gates.get(code)
        if gate is not None:
            value = characteristics.get(gate.variable)
            if value is not None and np.isfinite(value):
                key.append(("gate", gate.admits(float(value))))
        # A rule that does not place the set (a tier that leaves it out) says nothing.
        keys[code] = tuple(k for k in key if k[-1] is not None)
    layers: Dict[Tuple[Any, ...], float] = {}
    shared = 0.0
    for loc, code in used:
        if keys[code]:
            layers[keys[code]] = layers.get(keys[code], 0.0) + loc.percent_weight
        else:
            # A set no rule places (Maryland's ungated Coastal Plain beside its gated
            # Piedmont pair) is a piece of every layer's map.
            shared += loc.percent_weight
    if len(layers) < 2:
        return None
    return min(100.0, max(layers.values()) + shared)


def _with_companions(
    lib: StateLibrary, regions: Sequence[RegressionRegionLocation]
) -> List[RegressionRegionLocation]:
    """The located regions, plus each one's companion set that NSS didn't locate itself.

    The companion takes its region's place and weight, so the overlap rules (limits, then
    preferences) choose between the two as they would had NSS located both.
    """
    out = list(regions)
    if not lib.companion_regions:
        return out
    have = {region_for_nss_code(lib, r.code) for r in regions}
    for r in regions:
        companion = lib.companion_regions.get(region_for_nss_code(lib, r.code) or "")
        if companion and companion not in have:
            out.append(replace(r, code=companion, name=_region_name(lib, companion)))
            have.add(companion)
    return out


def _selected_region(
    lib: StateLibrary,
    regions: Sequence[RegressionRegionLocation],
    characteristics: Mapping[str, float],
) -> Optional[Tuple[List[RegressionRegionLocation], List[RegressionRegionLocation], str]]:
    """The located regions once a :class:`~flowfreq.regression.library.RegionSelector` has spoken.

    The named region takes the whole basin; the library's other regions become alternatives, and a
    region the library does not hold (another statistic's) is left as it is.

    Returns
    -------
    (list of RegressionRegionLocation, list of RegressionRegionLocation, str) or None
        The regions to go on with, those set aside, and the reason for ``region_choice_source``.
        None when the library has no selector or the basin's value names no region.
    """
    selector = lib.region_selector
    wanted = None if selector is None else selector.region(characteristics)
    if selector is None or wanted is None:
        return None
    named = next((r for r in regions if region_for_nss_code(lib, r.code) == wanted), None)
    if named is None:
        named = RegressionRegionLocation(
            region_id=0,
            code=wanted,
            name=_region_name(lib, wanted),
            percent_weight=100.0,
            area_sq_mi=0.0,
        )
    others = [r for r in regions if r is not named and region_for_nss_code(lib, r.code) is not None]
    kept = [r for r in regions if r is not named and region_for_nss_code(lib, r.code) is None] + [
        replace(named, percent_weight=100.0)
    ]
    value = characteristics[selector.variable]
    return (
        kept,
        others,
        f"region selector: {selector.variable} {value:g} names region {wanted}"
        + (f"; {selector.source}" if selector.source else ""),
    )


def _skipped_note(missing: Mapping[str, List[str]]) -> str:
    """Why a preferred set was passed over, for ``region_choice_source``: ``""`` if none was."""
    if not missing:
        return ""
    return "; passed over for a missing characteristic: " + "; ".join(
        f"{code} needs {', '.join(codes)}" for code, codes in missing.items()
    )


def _within_limits(
    lib: StateLibrary,
    used: Sequence[Tuple[RegressionRegionLocation, str]],
    characteristics: Mapping[str, float],
) -> Tuple[
    List[Tuple[RegressionRegionLocation, str]], List[RegressionRegionLocation], Optional[str]
]:
    """Drop the regions a :class:`~flowfreq.regression.library.RegionLimit` excludes.

    Georgia's small rural sets stop at 1 mi2 and are still located at a 131 mi2 basin, so
    they are no alternative there. Nothing is dropped unless what is left covers the basin,
    so a limit can never turn an overlap into a partial estimate.

    Returns
    -------
    (list of (RegressionRegionLocation, str), list of RegressionRegionLocation, str or None)
        The regions left, those dropped, and the reason for ``region_choice_source``.
    """
    kept: List[Tuple[RegressionRegionLocation, str]] = []
    dropped: List[Tuple[RegressionRegionLocation, str]] = []
    for pair in used:
        limits = lib.region_limits.get(pair[1], [])
        (dropped if any(x.excludes(characteristics) for x in limits) else kept).append(pair)
    if not dropped or not kept:
        return list(used), [], None
    covered = sum(r.percent_weight for r, _ in kept)
    if covered < 100.0 - max(PERCENT_WEIGHT_TOL, 0.5 * len(kept)):
        return list(used), [], None
    rules = []
    for loc, lib_code in dropped:
        broken = [x for x in lib.region_limits[lib_code] if x.excludes(characteristics)]
        rules.append(f"{loc.code} needs {'; '.join(x.describe() for x in broken)}")
    return (
        kept,
        [r for r, _ in dropped],
        "region limit: " + ", ".join(rules),
    )


def _gate_gap(
    lib: StateLibrary,
    used: Sequence[Tuple[RegressionRegionLocation, str]],
    characteristics: Mapping[str, float],
) -> Optional[str]:
    """Why no region gate admits the basin, when every candidate has one and none does.

    Oregon's Region 2A and 2B gates (SIR 2005-5116, eq. 8) leave the 2,875-3,125 ft
    transition zone to the blend in :func:`flowfreq.regression.oregon.estimate_region2`,
    which choosing either region alone would skip. None when some candidate has no gate,
    a gate's characteristic is unknown, or some gate admits the basin.
    """
    rules = []
    value = None
    for loc, lib_code in used:
        gate = lib.region_gates.get(lib_code)
        if gate is None:
            return None
        got = characteristics.get(gate.variable)
        if got is None or not np.isfinite(got) or gate.admits(float(got)):
            return None
        value = (gate.variable, float(got), gate.units)
        rules.append(f"{loc.code}: {gate.describe()}")
    if value is None:
        return None
    sources = {lib.region_gates[c].source for _, c in used if lib.region_gates[c].source}
    variable, got, units = value
    return (
        f"no region gate admits the basin ({variable} {got:g}{' ' + units if units else ''}; "
        + "; ".join(rules)
        + ")"
        + (f". {' '.join(sorted(sources))}" if sources else "")
    )


def _library_region(lib: StateLibrary, code: str) -> Optional[str]:
    """Resolve a caller's code to a library ``region_code`` (case-insensitively), else None.

    Equal to a ``region_code`` in ``lib.regions``, or a whole-token match inside some
    equation's ``region_name`` (the token rule of :func:`region_for_nss_code`). A set of
    ``lib.named_regions`` is reached by its code (or an NSS code its name carries), not by a
    word of its name.

    Raises
    ------
    EquationsUnavailable
        The words are in more than one region's name ("Coastal Plain" in Maryland's Eastern
        and Western Coastal Plain, "2" in Tennessee's). The first match used to be taken.
    """
    wanted = code.upper()
    for lib_code in lib.regions:
        if lib_code.upper() == wanted:
            return lib_code
    token = re.compile(rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])", re.IGNORECASE)
    found: Dict[str, str] = {}
    for e in lib.equations:
        if e.region_code in lib.named_regions and not NSS_CODE.fullmatch(code):
            continue
        if e.region_name and token.search(e.region_name):
            found.setdefault(e.region_code, e.region_name)
    if len(found) > 1:
        raise EquationsUnavailable(
            f"{lib.state}: region {code!r} matches more than one region's name; choose one by "
            "its code: " + "; ".join(f"{c} ({name})" for c, name in found.items())
        )
    return next(iter(found), None)


def _named_region(lib: StateLibrary, choices: Sequence[str]) -> Optional[str]:
    """The set of ``lib.named_regions`` a single choice names (case-insensitively), else None.

    Only the ``region_code`` itself counts: a word of the set's name could as well mean one of
    the sets NSS located.
    """
    if len(choices) != 1:
        return None
    wanted = choices[0].upper()
    return next((code for code in lib.named_regions if code.upper() == wanted), None)


def _least_covered(
    lib: StateLibrary, located: Sequence[Tuple[RegressionRegionLocation, str]]
) -> float:
    """The least percent of the basin the located regions can cover between them.

    The regions of one report's table partition the state, so they add up; another report's are
    alternatives over the same ground and do not. Sets of one table with different limits on
    when they apply (``lib.region_limits``: Texas's small and large Colorado basins) are
    alternatives too, so only the largest of those counts; sets under the same limits (SIR
    2014-5030's small rural regions, each to 1 mi2) are parts of the state and add up. Where two
    reports, or differently limited sets, do partition a state the sum would be larger, so this
    is a lower bound.
    """
    sums: Dict[str, float] = {}
    for loc, lib_code in located:
        weight = max(loc.percent_weight, 0.0)
        cited = _region_citation(lib, lib_code)[0]
        limits = lib.region_limits.get(lib_code)
        if limits:
            # The limits without their sources: sets under the same ones partition the state.
            cited += f" (limited {sorted(repr(replace(lim, source='')) for lim in limits)})"
        sums[cited] = sums.get(cited, 0.0) + weight
    # NSS rounds each weight to a whole percent, so a whole basin may read 99 or 101.
    return min(100.0, max(sums.values(), default=0.0))


def _shares_used(
    lib: StateLibrary, lib_codes: Set[str], characteristics: Mapping[str, float]
) -> List[Tuple[str, float]]:
    """``(codes in words, sum)`` of each of ``lib.basin_shares`` an equation of these regions takes."""
    taken = {
        v.code
        for e in lib.equations
        if e.region_code in lib_codes
        for v in (*e.variables, *e.applicability)
    }
    return [
        (" and ".join(group), sum(characteristics.get(code, 0.0) for code in group))
        for group in lib.basin_shares
        if taken & set(group)
    ]


def _supplied(lib: StateLibrary, given: Optional[Mapping[str, Any]]) -> Dict[str, float]:
    """``supplied_characteristics`` as numbers, each a code some equation of ``lib`` uses."""
    values: Dict[str, float] = {}
    known = {v.code for e in lib.equations for v in (*e.variables, *e.applicability)}
    if lib.region_selector is not None:
        known.add(lib.region_selector.variable)
    for code, value in (given or {}).items():
        if code not in known:
            raise ValueError(
                f"supplied_characteristics: {code}: no {lib.state} equation uses it; they use "
                + ", ".join(sorted(known))
            )
        try:
            number = math.nan if isinstance(value, bool) else float(value)
        except (TypeError, ValueError):
            number = math.nan
        if not math.isfinite(number):
            raise ValueError(f"supplied_characteristics: {code} must be finite, got {value!r}")
        values[code] = number
    return values


#: Characteristic codes for impervious or developed land (LC19IMP, LC11DEV, IMPERV, URBAN):
#: a basin over a rural set's maximum on one of them is urban.
_URBAN_CODE = re.compile(r"IMP|DEV|URBAN", re.IGNORECASE)

#: Drainage-area codes, for the range a named set's refusal hint prints.
_DRAINAGE_CODES = ("DRNAREA", "CONTDA")


def _drainage_range(lib: StateLibrary, region: str) -> str:
    """A set's drainage-area range across its equations, as "0.164 to 93.4 mi2", or ""."""
    lows: List[float] = []
    highs: List[float] = []
    units = ""
    for eq in lib.equations:
        if eq.region_code != region:
            continue
        for v in eq.variables:
            if v.code in _DRAINAGE_CODES and v.minimum is not None and v.maximum is not None:
                lows.append(v.minimum)
                highs.append(v.maximum)
                units = v.units
    if not lows:
        return ""
    return f"{min(lows):g} to {max(highs):g} {units}".rstrip()


def _urban_hint(
    lib: StateLibrary, eq: RegressionEquation, characteristics: Mapping[str, float]
) -> str:
    """What to add to a rural set's refusal of an urban basin: the urban sets to name.

    Empty unless the set is not itself urban, the basin is over one of its maxima on
    impervious or developed land (:data:`_URBAN_CODE`), and the state's library has urban
    sets used only when named (``named_regions`` whose name says "urban").
    """
    if "urban" in eq.region_code.lower():
        return ""
    urban = [r for r in lib.named_regions if "urban" in r.lower()]
    if not urban:
        return ""
    over = []
    for v in (*eq.variables, *eq.applicability):
        value = characteristics.get(v.code)
        if (
            _URBAN_CODE.search(v.code)
            and v.maximum is not None
            and value is not None
            and float(value) > v.maximum
            and v.code not in over
        ):
            over.append(v.code)
    if not over:
        return ""
    named = []
    for r in urban:
        span = _drainage_range(lib, r)
        named.append(f"{r!r} ({span})" if span else repr(r))
    return (
        f". The basin is over {eq.region_code}'s limit on {', '.join(over)}, so it is urban; "
        f"{lib.state}'s urban sets are used only when chosen with region=: "
        + ", ".join(named)
        + "."
    )


def _evaluate(
    lib: StateLibrary,
    eq: RegressionEquation,
    characteristics: Mapping[str, float],
    *,
    allow_extrapolation: bool,
) -> RegressionEstimate:
    """:func:`evaluate`, whose refusal of an urban basin names the urban sets to choose."""
    try:
        return evaluate(eq, characteristics, allow_extrapolation=allow_extrapolation)
    except OutOfRangeError as err:
        hint = _urban_hint(lib, eq, characteristics)
        if not hint:
            raise
        raise OutOfRangeError(f"{err}{hint}") from err


def assemble(
    lib: StateLibrary,
    regions: Sequence[RegressionRegionLocation],
    characteristics: Mapping[str, float],
    *,
    aeps: Optional[Sequence[float]],
    allow_extrapolation: bool,
    weighting_space: str,
    region: Union[str, Sequence[str], None] = None,
) -> Assembly:
    """Assemble the regression estimate for a basin from pre-fetched inputs.

    Parameters
    ----------
    lib : StateLibrary
        The jurisdiction's equations.
    regions : sequence of RegressionRegionLocation
        The NSS regression regions the basin overlaps, with their ``percent_weight``.
    characteristics : mapping of str to float
        Basin characteristics keyed by StreamStats code.
    aeps : sequence of float, optional
        AEPs to estimate, kept in the caller's order. ``None`` means every AEP all the
        regions used publish, largest first. A region is skipped for a characteristic
        the basin lacks only if an equation it would be evaluated with needs it: the
        equations at these AEPs when the region publishes every one of them, else
        (``None``, or a requested AEP the region does not publish) every equation it
        publishes, so a region that lacks a characteristic is skipped before an
        unpublished requested AEP could be raised for it.
    allow_extrapolation : bool
        Evaluate outside an equation's calibrated range and flag the row, instead of
        raising :class:`~flowfreq.regression.equations.OutOfRangeError`.
    weighting_space : {"log", "linear"}
        How a multi-region basin's estimates are area-averaged
        (:func:`~flowfreq.regression.equations.evaluate_weighted`). Required here; the
        public entry points resolve it with :func:`weighting_space_for`.
    region : str, optional
        The region to use when the regions overlap, by NSS code or library
        ``region_code``. Overlap means the ``percent_weight`` of the regions remaining
        after the zero-weight and missing-characteristic steps sums to more than 100 %
        plus NSS's rounding tolerance (the 1.5 points ``streamstats`` allows, or half a
        point per region when that is more, since each weight is rounded to a whole
        percent); the chosen region is then used alone (fraction 1.0) and the others are
        returned in ``alternatives``; it must cover the whole basin (``percent_weight`` within the
        tolerance of 100). A partition is unaffected; ``region`` naming one of its
        regions is accepted as a no-op. A ``region`` naming no region in use is always
        refused. May also be a sequence of str: several codes that together cover the
        basin (one per side of a region boundary whose sides each have overlapping
        sets). Their ``percent_weight`` must sum to within the tolerance of 100; they
        are area-weighted (fractions renormalised) in their located order and every
        other region goes to ``alternatives``. An empty sequence, a repeated code
        (case-insensitively) or one region named twice under its NSS and library codes
        is a ``ValueError``; a one-element sequence is the same as that string. When NSS
        located no region (``regions`` empty) or none maps to the library, a single code
        that resolves against the library (a ``region_code``, or a whole token in an
        equation's ``region_name``, case-insensitively) is used alone as a region of
        ``percent_weight`` 100, recorded in ``region_codes``, with
        ``region_choice_source`` set; otherwise the refusal also says the code is not a
        library region (a sequence of two or more codes never resolves this way).
        A single code that is one of ``lib.named_regions`` (a set NSS does not serve, such
        as the 2026 urban sets) and that NSS did not locate is used alone for the whole
        basin even where NSS located other regions, which are then returned in
        ``alternatives``, with ``region_choice_source`` set.
        Without ``region``, a set a :class:`~flowfreq.regression.library.RegionLimit`
        excludes is dropped first and returned in ``alternatives``, then the overlap rules
        apply to what is left. ``region`` reaches a set a limit would drop.

    Returns
    -------
    Assembly

    Raises
    ------
    OverlappingRegionsError
        If the regions overlap and ``region`` is not given, matches none of them, or
        names one covering only part of the basin (overlap on a region boundary), or
        names a library region that more than one located NSS region reaches.
    EquationsUnavailable
        If ``region`` names no region in use on a basin without overlap (the message
        says why when NSS located it: no library region, zero weight, or a missing
        characteristic).

        If NSS located no region, or no located region matches the library; if every
        matched region has zero weight or lacks a basin characteristic; if the regions
        weighted are sets of two methods of one of ``lib.method_groups`` (Montana's
        channel-width sets: NW-BF with NWF-AC), the message naming the matching sets; if the regions
        used publish no AEP in common and none was requested; or if a requested AEP is
        not published for a region used.
    OutOfRangeError
        If an input is outside its range and ``allow_extrapolation`` is False. Where the
        input is over a rural set's limit on impervious or developed land and the state
        has urban sets used only when named (``lib.named_regions``), the message names
        them with their drainage-area ranges, to be chosen with ``region=``.
    ValueError
        An empty ``aeps``; or, from :func:`evaluate_weighted`, an unknown
        ``weighting_space`` or a printed ``Q=0`` weighted in log space.
    """
    if aeps is not None and len(aeps) == 0:
        raise ValueError("aeps must be non-empty (use None for the regions' common AEPs)")
    choices = _region_choices(region)
    choice = choices[0] if choices else None
    regions = _with_companions(lib, regions)
    selected_aside: List[RegressionRegionLocation] = []
    selected_source: Optional[str] = None
    if not choices:
        selected = _selected_region(lib, regions, characteristics)
        if selected is not None:
            regions, selected_aside, selected_source = selected
    matched: List[Tuple[RegressionRegionLocation, str]] = []
    unmatched: List[RegressionRegionLocation] = []
    for loc in regions:
        lib_code = region_for_nss_code(lib, loc.code)
        if lib_code is None:
            unmatched.append(loc)
        else:
            matched.append((loc, lib_code))
    region_choice_source: Optional[str] = None
    extra_refusal = ""
    pre_matched: Dict[str, str] = {}
    replaced: List[Tuple[RegressionRegionLocation, str]] = []
    covered: Optional[float] = None
    named = _named_region(lib, choices)
    if named is not None and matched and all(code != named for _, code in matched):
        replaced, matched = matched, []
        covered = _least_covered(lib, replaced)
        located = RegressionRegionLocation(
            region_id=0,
            code=named,
            name=_region_name(lib, named),
            percent_weight=100.0,
            area_sq_mi=0.0,
        )
        matched = [(located, named)]
        pre_matched = {named: named}
        region_choice_source = (
            "caller; NSS does not serve it, and it is used for the whole basin in place of "
            "what NSS located ("
            + ", ".join(f"{loc.code} at {loc.percent_weight:g} %" for loc, _ in replaced)
            + ")"
        )
    elif region is not None and (not regions or not matched):
        resolved = _library_region(lib, choice) if len(choices) == 1 and choice else None
        if resolved is not None and choice is not None:
            located = RegressionRegionLocation(
                region_id=0,
                code=choice.upper(),
                name=_region_name(lib, resolved),
                percent_weight=100.0,
                area_sq_mi=0.0,
            )
            matched = [(located, resolved)]
            pre_matched = {located.code: resolved}
            region_choice_source = "caller; NSS located no peak-flow region for this basin"
            if resolved in lib.named_regions:
                # NSS does serve the state's other regions, so nothing says the basin is in it.
                covered = 0.0
        else:
            shown = choice if len(choices) == 1 else region
            extra_refusal = f"; region {shown!r} is not a library region either"
    elif region is None and not matched and lib.fallback_region is not None:
        fb_code = lib.fallback_region["region"]
        located = RegressionRegionLocation(
            region_id=0,
            code=fb_code,
            name=_region_name(lib, fb_code),
            percent_weight=100.0,
            area_sq_mi=0.0,
        )
        matched = [(located, fb_code)]
        pre_matched = {fb_code: fb_code}
        region_choice_source = (
            f"fallback: NSS located no peak-flow region of the library for this basin, so {fb_code} "
            "is used"
            + (f"; {lib.fallback_region['basis']}" if lib.fallback_region["basis"] else "")
        )
    if not regions and not matched:
        raise EquationsUnavailable(
            f"{lib.state}: NSS located no regression region for this basin in "
            f"{lib.state}; check the state and that the point is on a stream NSS covers"
            + extra_refusal
        )
    if not matched:
        raise EquationsUnavailable(
            f"{lib.state}: none of the located NSS regions ({_codes(regions)}) matches a "
            f"library region ({', '.join(lib.regions) or 'none'})" + extra_refusal
        )
    if unmatched:
        logger.warning(
            "%s: no library region for located NSS region(s) %s; estimating on %s",
            lib.state,
            _codes(unmatched),
            ", ".join(r.code for r, _ in matched),
        )
    region_codes = {loc.code: lib_code for loc, lib_code in (*replaced, *matched)}
    region_codes.update(pre_matched)
    region_codes.update(
        {r.code: code for r in selected_aside if (code := region_for_nss_code(lib, r.code))}
    )

    zero_weight = [loc for loc, _ in matched if not loc.percent_weight > 0]
    weighted = [(loc, lib_code) for loc, lib_code in matched if loc.percent_weight > 0]
    if not weighted:
        raise EquationsUnavailable(
            f"{lib.state}: every matched NSS region ({_codes(zero_weight)}) has zero weight"
        )
    if zero_weight:
        logger.info("%s: dropping zero-weight NSS region(s) %s", lib.state, _codes(zero_weight))

    missing: Dict[str, List[str]] = {}
    used: List[Tuple[RegressionRegionLocation, str]] = []
    for loc, lib_code in weighted:
        # The equations at the requested AEPs when the region publishes every one of
        # them, so an equation the request never reaches cannot skip the region. Else
        # (no request, or a requested AEP it does not publish) every equation it
        # publishes: a region that lacks a characteristic is then skipped before an
        # unpublished requested AEP could be raised for it.
        published = list(lib.aeps(lib_code))
        check = published
        # The same match lib.equation uses (flowfreq.aep: 0.67 is a published 0.667).
        if aeps is not None and all(match_aep(published, float(a)) is not None for a in aeps):
            check = [float(a) for a in aeps]
        absent = [
            c
            for c in _needed_codes(lib, lib_code, check)
            if c not in characteristics
            or (c in MEASURED_WIDTH_CODES and not characteristics[c] > 0)
        ]
        if absent:
            missing[loc.code] = absent
            logger.warning(
                "%s: skipping region %s, basin characteristics missing %s",
                lib.state,
                loc.code,
                absent,
            )
        else:
            used.append((loc, lib_code))
    if not used:
        raise EquationsUnavailable(
            f"{lib.state}: every matched region needs a basin characteristic the site "
            "lacks: "
            + "; ".join(f"{code} needs {', '.join(codes)}" for code, codes in missing.items())
        )

    # A choice must name a region in use (an NSS code is unambiguous; a library code
    # is the fallback), overlap or not: otherwise the estimate would rest on regions
    # the caller did not choose, with the choice recorded as if it had been applied.
    chosen: Optional[Tuple[RegressionRegionLocation, str]] = None
    ambiguous = False
    why: Optional[str] = None
    if choice is not None:
        wanted = choice.upper()
        chosen = next((pair for pair in used if pair[0].code.upper() == wanted), None)
        if chosen is None:
            by_library = [pair for pair in used if pair[1].upper() == wanted]
            ambiguous = len(by_library) > 1
            chosen = by_library[0] if by_library else None
        if chosen is None:
            why = _why_not_in_use(choice, regions, region_codes, unmatched, zero_weight, missing)

    # Further codes of a sequence resolve the same way; the first one that does not (or
    # that is ambiguous) becomes the choice reported.
    extra: List[Tuple[RegressionRegionLocation, str]] = []
    if chosen is not None and not ambiguous:
        for code in choices[1:]:
            wanted = code.upper()
            found = next((pair for pair in used if pair[0].code.upper() == wanted), None)
            by_library = []
            if found is None:
                by_library = [pair for pair in used if pair[1].upper() == wanted]
                found = by_library[0] if by_library else None
            if found is None:
                choice, chosen, extra = code, None, []
                why = _why_not_in_use(code, regions, region_codes, unmatched, zero_weight, missing)
                break
            if len(by_library) > 1:
                choice, chosen, extra, ambiguous = code, found, [], True
                break
            if any(found[0] is r for r, _ in [chosen, *extra]):
                # An NSS code and the same region's library code pass the string check
                # in _region_choices; counted twice, a 50 % side would "cover" the basin.
                raise ValueError(
                    f"region {code!r} names the same region as an earlier code "
                    f"({found[0].code}): list each side of the basin once"
                )
            extra.append(found)

    limited: List[RegressionRegionLocation] = [r for r, _ in replaced if r.percent_weight > 0]
    limit_source: Optional[str] = None
    if not choices:
        used, limited, limit_source = _within_limits(lib, used, characteristics)
        limited = selected_aside + limited
        if selected_source is not None and selected_aside:
            limit_source = f"{selected_source}; {limit_source}" if limit_source else selected_source

    # NSS rounds each percent_weight to a whole percent, so an N-region partition sums
    # to 100 +/- 0.5 N; a real overlap sums to about 200, so scaling cannot mask one.
    overlap_tol = max(PERCENT_WEIGHT_TOL, 0.5 * len(used))
    overlap = sum(r.percent_weight for r, _ in used) > 100.0 + overlap_tol
    # The share of the basin a choice must cover: 100, unless the library marks the sets
    # as alternatives over less of the basin than that, the rest being outside the state.
    full = 100.0
    layered = _overlap_layers(lib, used, characteristics) if len(used) > 1 else None
    if layered is not None and layered < 100.0 - overlap_tol:
        overlap, full = True, layered
    if choice is not None and chosen is None and not overlap:
        raise EquationsUnavailable(
            f"{lib.state}: region {choice!r} is not in use: "
            + (why if why is not None else f"NSS located only {_codes(regions)}")
            + f"; the estimate would rest on {', '.join(r.code for r, _ in used)}"
        )

    alternatives: List[RegressionRegionLocation] = list(limited)
    if overlap:
        candidates = [
            (r.code, _region_name(lib, lib_code), _region_citation(lib, lib_code)[1])
            for r, lib_code in used
        ]
        if choice is None:
            by_rule = _drainage_area_class(lib, used, characteristics, full) or _gated_region(
                lib, used, characteristics, full
            )
            if by_rule is None:
                preferred = _preferred_regions(lib, used, full)
                if preferred is None:
                    gap = _gate_gap(lib, used, characteristics)
                    raise OverlappingRegionsError(lib.state, candidates, reason=gap)
                (chosen, *extra), region_choice_source = preferred
                region_choice_source += _skipped_note(missing)
            else:
                chosen, region_choice_source = by_rule
            logger.info("%s: %s", lib.state, region_choice_source)
        if chosen is None:
            if why is None:
                raise OverlappingRegionsError(lib.state, candidates, choice)
            raise OverlappingRegionsError(
                lib.state,
                candidates,
                choice,
                reason=f"region {choice!r} is not in use ({why}); the located NSS regions "
                "overlap, so choose one of these with region= (API) or --region (CLI)",
            )
        if ambiguous:
            raise OverlappingRegionsError(
                lib.state,
                candidates,
                choice,
                reason=f"region {choice!r} is ambiguous: library region {chosen[1]} is "
                f"reached by more than one located NSS region; choose by NSS code with "
                "region= (API) or --region (CLI)",
            )
        picked = [chosen] + extra
        if extra:
            picked_sum = sum(r.percent_weight for r, _ in picked)
            picked_tol = max(PERCENT_WEIGHT_TOL, 0.5 * len(picked))
            picked_codes = ", ".join(r.code for r, _ in picked)
            if picked_sum < full - picked_tol:
                raise OverlappingRegionsError(
                    lib.state,
                    candidates,
                    choice,
                    reason=f"region choice {picked_codes} covers only {picked_sum:g} % of the "
                    "basin: the located NSS regions overlap on a region boundary, so the "
                    "chosen equation sets do not cover the whole basin and choosing them "
                    "would drop the rest of it",
                )
            if picked_sum > full + picked_tol:
                raise OverlappingRegionsError(
                    lib.state,
                    candidates,
                    choice,
                    reason=f"the chosen regions ({picked_codes}) cover {picked_sum:g} % of "
                    "the basin, i.e. they overlap each other",
                )
        elif chosen[0].percent_weight < full - PERCENT_WEIGHT_TOL:
            # Overlapping sets on a region boundary: each side has its own
            # alternatives, and one set covers only its side of the basin.
            raise OverlappingRegionsError(
                lib.state,
                candidates,
                choice,
                reason=f"region {choice!r} ({chosen[0].code}) covers only "
                f"{chosen[0].percent_weight:g} % of the basin: the located NSS regions "
                "overlap on a region boundary, so no single equation set covers the "
                "whole basin and choosing one would drop the rest of it",
            )
        picked_ids = {id(r) for r, _ in picked}
        alternatives = list(limited) + [r for r, _ in used if id(r) not in picked_ids]
        logger.info(
            "%s: overlapping NSS regions; using %s, alternatives %s",
            lib.state,
            ", ".join(r.code for r, _ in picked),
            _codes(alternatives),
        )
        used = [pair for pair in used if id(pair[0]) in picked_ids]
    # A choice in use on a partition is a no-op: there is nothing to choose between.
    elif choice is None and missing and lib.region_preference is not None:
        # The preferred set lacks a characteristic and what is left is no longer an overlap.
        fallback = _preferred_regions(lib, used)
        if fallback is not None:
            region_choice_source = fallback[1] + _skipped_note(missing)
    if limit_source is not None:
        region_choice_source = (
            f"{limit_source}; {region_choice_source}" if region_choice_source else limit_source
        )

    for words, share in _shares_used(lib, {code for _, code in used}, characteristics):
        if share > 100.0 + PERCENT_WEIGHT_TOL:
            raise ValueError(
                f"{lib.state}: {words} are percents of one basin and sum to {share:g} percent"
            )

    if aeps is None:
        # Paired through flowfreq.aep, so one set's 0.667 meets another's 0.67; the first
        # region's value is listed, and lib.equation finds each region's own.
        aep_list = [
            a
            for a in lib.aeps(used[0][1])
            if all(match_aep(lib.aeps(lib_code), a) is not None for _, lib_code in used[1:])
        ]
        if not aep_list:
            raise EquationsUnavailable(
                f"{lib.state}: the regions used publish no AEP in common: "
                + "; ".join(
                    f"{loc.code} at {', '.join(f'{a:g}' for a in lib.aeps(lib_code))}"
                    for loc, lib_code in used
                )
            )
    else:
        aep_list = [float(a) for a in aeps]

    if len(used) > 1:
        for group in lib.method_groups:
            mixed = group.refusal([lib_code for _, lib_code in used])
            if mixed is not None:
                raise EquationsUnavailable(f"{lib.state}: {mixed}")

    total = sum(loc.percent_weight for loc, _ in used)
    fractions = [loc.percent_weight / total for loc, _ in used]
    region_label = ", ".join(loc.code for loc, _ in used)

    estimates: Dict[float, RegionEstimates] = {}
    rows: List[Dict[str, Any]] = []
    for aep in aep_list:
        per_region: RegionEstimates = [
            (
                fraction,
                _evaluate(
                    lib,
                    lib.equation(lib_code, aep),
                    characteristics,
                    allow_extrapolation=allow_extrapolation,
                ),
            )
            for fraction, (_, lib_code) in zip(fractions, used)
        ]
        estimates[aep] = per_region
        if len(per_region) == 1:
            est = per_region[0][1]
            lower, upper = est.interval if est.interval is not None else (np.nan, np.nan)
            rows.append(
                {
                    "aep": aep,
                    "flow_cfs": est.flow_cfs,
                    "lower": lower,
                    "upper": upper,
                    "interval_level": est.interval_level if est.interval_level else np.nan,
                    "interval_method": est.interval_method,
                    "extrapolated": est.extrapolated,
                    "regions": region_label,
                }
            )
        else:
            rows.append(
                {
                    "aep": aep,
                    "flow_cfs": evaluate_weighted(per_region, space=weighting_space),
                    "lower": np.nan,
                    "upper": np.nan,
                    "interval_level": np.nan,
                    "interval_method": f"none: area-weighted across {len(per_region)} regions",
                    "extrapolated": any(e.extrapolated for _, e in per_region),
                    "regions": region_label,
                }
            )
    return Assembly(
        quantiles=pd.DataFrame(rows, columns=list(QUANTILE_COLUMNS)),
        estimates=estimates,
        used=[loc for loc, _ in used],
        region_codes=region_codes,
        unmatched=unmatched,
        zero_weight=zero_weight,
        missing=missing,
        alternatives=alternatives,
        region_choice_source=region_choice_source,
        covered_percent=min(100.0, float(total)) if covered is None else covered,
        stands_in_for=[loc for loc, _ in replaced],
    )


@dataclass
class SiteEstimate:
    """A flood-frequency estimate at an ungaged site, with its provenance.

    Attributes
    ----------
    lat, lon : float
        The site, decimal degrees.
    state : str
        The jurisdiction whose equation library was used.
    method : str
        ``"regression"``, or ``"at-site weighted with regression"`` when a caller's
        at-site fit was weighted in.
    quantiles : pandas.DataFrame
        One row per AEP with :data:`QUANTILE_COLUMNS` (see :class:`Assembly`).
    regions : list of RegressionRegionLocation
        The located regions the estimate used (:attr:`Assembly.used`).
    unmatched_regions : list of RegressionRegionLocation
        Located regions with no library match, excluded and renormalised away.
    characteristics : dict
        Basin characteristics by StreamStats code.
    library_status : str
        The library's status (``verified``, ``provisional``, ...).
    advisory : str
        The library's advisory text, if any, and a caution for each known miss nearby
        (:class:`~flowfreq.regression.library.KnownMiss`, also in
        ``provenance["known_misses"]``).
    estimates : dict
        AEP to ``(fraction, RegressionEstimate)`` pairs, one per region used.
    region_codes : dict
        NSS code to library ``region_code`` (:attr:`Assembly.region_codes`); it is how
        :meth:`to_markdown` finds each located region's citation.
    weighted : pandas.DataFrame, optional
        Bulletin 17C Appendix 9 weighting of an at-site fit with the regression, when
        the caller supplied one and the basin lies in a single region.
    provenance : dict
        How the inputs were obtained: snap, delineation, library file status,
        out-of-range codes, timestamps. :meth:`to_markdown` reads two keys the caller
        fills from the :class:`Assembly`: ``"missing_characteristics"``
        (:attr:`Assembly.missing`) for the skipped-region caveat and
        ``"zero_weight_regions"`` (the NSS codes of :attr:`Assembly.zero_weight`) for
        the dropped-region caveat, and ``"alternative_regions"`` (dicts with ``code``,
        ``name``, ``region_code``, ``citation``, ``year``) for the alternative
        equation sets not used.
    basin_geojson : dict, optional
        The delineated watershed as a GeoJSON ``Feature`` (WGS84, ``[lon, lat]``,
        ``Polygon`` or ``MultiPolygon``): the validated
        :attr:`~flowfreq.streamstats.WatershedCharacteristics.polygon_geojson`, carried
        for callers that draw the basin. :meth:`to_markdown` does not include it.
        ``None`` for an estimate built without one.
    """

    lat: float
    lon: float
    state: str
    method: str
    quantiles: pd.DataFrame
    regions: List[RegressionRegionLocation]
    unmatched_regions: List[RegressionRegionLocation]
    characteristics: Dict[str, float]
    library_status: str
    advisory: str
    estimates: Dict[float, RegionEstimates]
    region_codes: Dict[str, str] = field(default_factory=dict)
    weighted: Optional[pd.DataFrame] = None
    provenance: Dict[str, Any] = field(default_factory=dict)
    basin_geojson: Optional[Dict[str, Any]] = None

    def _citations(self) -> Dict[str, str]:
        """Library region code to the publication its equations cite."""
        cited: Dict[str, str] = {}
        for per_region in self.estimates.values():
            for _, e in per_region:
                c = e.equation.citation
                cited.setdefault(
                    e.equation.region_code,
                    c.publication + (f" ({c.year})" if c.year else "") + f", table {c.table}",
                )
        return cited

    def _extrapolation(self) -> Optional[Tuple[str, str, str]]:
        """How many quantiles are extrapolated, the rest of that sentence, and the inputs."""
        if not len(self.quantiles):
            return None
        extrapolated = self.quantiles["aep"][self.quantiles["extrapolated"].astype(bool)]
        if not len(extrapolated):
            return None
        inputs: List[str] = []
        for per_region in (self.provenance.get("out_of_range") or {}).values():
            for items in per_region.values():
                inputs.extend(i for i in items if i not in inputs)
        return (
            f"{len(extrapolated)} of {len(self.quantiles)} quantiles are extrapolated",
            ", at AEP " + ", ".join(f"{a:g}" for a in extrapolated) + ": a basin characteristic "
            "lies outside the calibrated range of the equation, so the published "
            "standard error does not apply there.",
            "Inputs outside the calibrated range: " + "; ".join(inputs) + "." if inputs else "",
        )

    @property
    def extrapolation_caution(self) -> str:
        """Which quantiles rest on an input outside its range, in words; empty when none does."""
        found = self._extrapolation()
        return "" if found is None else f"{found[0]}{found[1]} {found[2]}".rstrip()

    def to_markdown(self) -> str:
        """A report-ready account of the estimate: regions, inputs, quantiles, caveats.

        Returns
        -------
        str
            Markdown.
        """
        lines = [
            f"# Regression estimate at {self.lat:.4f}, {self.lon:.4f} ({self.state})",
            "",
            f"- Method: {self.method}",
            f"- Equation library: {self.state}, status {self.library_status}",
        ]
        if self.advisory:
            lines.append(f"- Advisory: {self.advisory}")
        lines.extend(["", "## Regression regions", ""])
        if self.regions:
            lines.extend(
                [
                    "| NSS code | Name | Area fraction | Source |",
                    "|---|---|---:|---|",
                ]
            )
            citations = self._citations()
            # The fractions are what assemble() used: percent_weight renormalised over
            # the regions used. Each located region finds its library equation, and so
            # its citation, through region_codes rather than by position.
            total = sum(r.percent_weight for r in self.regions)
            for r in self.regions:
                fraction = r.percent_weight / total if total > 0 else float("nan")
                source = citations.get(self.region_codes.get(r.code, r.code), "")
                lines.append(f"| {r.code} | {r.name} | {fraction:.3f} | {source} |")
        else:
            lines.append("No regression region was used.")
        choice = self.provenance.get("region_choice_source")
        if choice:
            lines.extend(["", f"Region choice: {choice}."])
        alternatives = self.provenance.get("alternative_regions")
        if alternatives:
            lines.extend(["", "Not used (alternative NSS equation sets):", ""])
            lines.extend(
                f"- {a['code']} ({a['name']}): {a['citation'] or 'citation unknown'}"
                for a in alternatives
            )
        if self.unmatched_regions:
            lines.append("")
            lines.append(
                "Located but not in the library, so excluded and the fractions renormalised: "
                + ", ".join(
                    f"{r.code} ({r.name}, {r.percent_weight:g}%)" for r in self.unmatched_regions
                )
                + "."
            )

        lines.extend(["", "## Basin characteristics", ""])
        if self.characteristics:
            lines.extend(["| Code | Value |", "|---|---:|"])
            lines.extend(f"| {code} | {value:g} |" for code, value in self.characteristics.items())
            supplied = self.provenance.get("supplied_characteristics")
            if supplied:
                lines.extend(
                    ["", f"Supplied by the caller, not StreamStats: {', '.join(sorted(supplied))}."]
                )
        else:
            lines.append("None.")

        lines.extend(["", "## Quantiles", ""])
        if len(self.quantiles):
            lines.extend(
                [
                    "| AEP (%) | Flow (cfs) | Lower | Upper | Level | Interval | Extrapolated "
                    "| Regions |",
                    "|---:|---:|---:|---:|---:|---|---|---|",
                ]
            )
            for _, row in self.quantiles.iterrows():
                lines.append(
                    f"| {row['aep'] * 100:g} | {row['flow_cfs']:,.0f} | {_cfs(row['lower'])} | "
                    f"{_cfs(row['upper'])} | {_level(row['interval_level'])} | "
                    f"{row['interval_method']} | {'yes' if row['extrapolated'] else 'no'} | "
                    f"{row['regions']} |"
                )
        else:
            lines.append("None.")

        if self.weighted is not None:
            lines.extend(["", "## At-site weighted with regression", ""])
            lines.extend(_frame_table(self.weighted))

        lines.extend(["", "## Caveats", ""])
        extrapolation = self._extrapolation()
        if extrapolation is not None:
            count, rest, outside = extrapolation
            lines.append(f"- **{count}**{rest}")
            if outside:
                lines.append(f"- {outside}")
        else:
            lines.append("- Every input lies within the calibrated range of the equations used.")
        if len(self.regions) > 1:
            space = (self.provenance.get("options") or {}).get("weighting_space")
            how = {"linear": " in flow", "log": " in the logarithms of flow"}.get(str(space), "")
            lines.append(
                f"- The basin spans {len(self.regions)} regression regions; the flows are "
                f"area-weighted{how} and carry no prediction interval."
            )
        missing = self.provenance.get("missing_characteristics")
        if missing:
            lines.append(
                "- Regions skipped for missing basin characteristics: "
                + "; ".join(f"{code} needs {', '.join(codes)}" for code, codes in missing.items())
                + "."
            )
        zero_weight = self.provenance.get("zero_weight_regions")
        if zero_weight:
            lines.append(
                "- Regions NSS located at 0% of the basin (an overlap under half a percent), "
                "dropped: " + ", ".join(zero_weight) + "."
            )
        advisories = (self.provenance.get("delineation") or {}).get("advisories")
        if advisories:
            lines.append(
                "- StreamStats warned about this basin: "
                + "; ".join(advisories)
                + ". The regression equations may not represent it; check against local data."
            )
        return "\n".join(lines)


def _nss_served(data_dir: Union[str, Path, None]) -> Set[str]:
    """Jurisdictions NSS serves peak-flow regions for: a published or snapshot file.

    Computed at call time from the library directory, so it follows the packaged data
    (or a ``data_dir`` override) rather than a list that would go stale.
    """
    return set(available_states(data_dir)) | set(nss_snapshot_states(data_dir))


def _load_library(
    code: str,
    data_dir: Union[str, Path, None],
    *,
    allow_nss_snapshot: bool,
    allow_provisional: bool,
) -> StateLibrary:
    """``load_state`` whose no-file error says whether NSS serves the jurisdiction."""
    try:
        return load_state(
            code,
            data_dir,
            allow_nss_snapshot=allow_nss_snapshot,
            allow_provisional=allow_provisional,
        )
    except EquationsUnavailable as err:
        served = code in _nss_served(data_dir)
        message = (
            f"{code}: no regression library file. NSS {'serves' if served else 'serves no'} "
            "peak-flow regions for this jurisdiction"
        )
        # A served jurisdiction without a published file has only a snapshot, which
        # load_state returns on opt-in alone: say so.
        if code in nss_snapshot_states(data_dir):
            message += (
                "; its harvested NSS set is available with allow_nss_snapshot=True "
                "(not report-verified)"
            )
        raise EquationsUnavailable(message) from err


def estimate_at_site(
    lat: float,
    lon: float,
    *,
    state: str,
    aeps: Optional[Sequence[float]] = None,
    at_site: Optional[FrequencyResults] = None,
    allow_nss_snapshot: bool = False,
    allow_provisional: bool = False,
    allow_extrapolation: bool = False,
    weighting_space: Optional[str] = None,
    cache: Optional[StreamStatsCache] = None,
    timeout: float = 60.0,
    data_dir: Union[str, Path, None] = None,
    region: Union[str, Sequence[str], None] = None,
    allow_inaccurate: bool = False,
    min_coverage_percent: Optional[float] = None,
    supplied_characteristics: Optional[Mapping[str, float]] = None,
) -> SiteEstimate:
    """Estimate flood quantiles at an ungaged site from the state's regression equations.

    Loads the jurisdiction's equation library, delineates the basin and fetches its
    characteristics from StreamStats
    (:func:`~flowfreq.streamstats.delineate_and_get_characteristics`), locates the NSS
    regression regions the basin overlaps
    (:func:`~flowfreq.streamstats.locate_regression_regions`), and hands the three to
    :func:`assemble`. The library is loaded first, so a jurisdiction without one is
    refused before any network call.

    Parameters
    ----------
    lat, lon : float
        The pour point, decimal degrees WGS84. StreamStats snaps it to the stream
        network; the snap is recorded in ``provenance["snap"]``.
    state : str
        Two-letter jurisdiction code: the StreamStats region and the equation library.
        Never inferred from the coordinate.
    aeps : sequence of float, optional
        AEPs to estimate, in the caller's order; ``None`` means every AEP all the regions
        used publish, largest first.
    at_site : FrequencyResults, optional
        A Bulletin 17C fit at the site. When the basin lies in a single regression
        region, it is weighted with the regression by inverse variance
        (:func:`~flowfreq.gage_weighting.weight_with_regression`, Bulletin 17C
        Appendix 9) and the result carries the weighted frame; a basin spanning several
        regions has an area-weighted flow with no variance of prediction, so the fit is
        returned unweighted and ``provenance["weighting"]`` says so.
    allow_nss_snapshot, allow_provisional : bool
        Opt in to the jurisdiction's ``nss_snapshot`` or ``provisional`` equation set
        (:func:`~flowfreq.regression.library.load_state`). The set's advisory is
        returned in ``advisory``.
    allow_extrapolation : bool
        Evaluate outside an equation's calibrated range and flag the row, instead of
        raising :class:`~flowfreq.regression.equations.OutOfRangeError`. Also lets an
        extrapolated regression take part in the at-site weighting.
    weighting_space : {"linear", "log"}, optional
        How a multi-region basin's estimates are area-averaged: ``"linear"`` averages the
        flows, ``"log"`` their logarithms. Left out, the state's library rule applies, else
        ``"linear"`` (:data:`DEFAULT_WEIGHTING_SPACE`, :func:`weighting_space_for`). A
        printed ``Q=0`` cannot be averaged in log space and is refused there.
    cache : StreamStatsCache, optional
        Passed to the delineation.
    timeout : float
        Per-request timeout, seconds, for both StreamStats calls.
    data_dir : str or Path, optional
        Override the packaged library directory (a test and override hook, passed to
        :func:`~flowfreq.regression.library.load_state`; the NSS-coverage check in the
        no-file error reads the same directory).
    region : str, optional
        Where NSS returns overlapping regions (alternative equation sets for the same
        area, such as a superseded report and its replacement), the one to use, by NSS
        code or library ``region_code`` (:func:`assemble`). The others are listed in
        ``provenance["alternative_regions"]``. May also be a sequence of codes that
        together cover the basin (see :func:`assemble`). Where NSS locates no peak-flow
        region for the state (Wyoming, Nevada), a library region code chosen from the
        report's map is used alone. A set NSS does not serve (``named_regions`` in the
        state's library: ``"Statewide OmegaEM"`` in Texas, ``"Urban 2026"`` in AL, GA, MS,
        NC, SC and TN), or serves as another statistic (the ``"Urban 2014 ..."`` sets in GA,
        NC and SC), is used for the whole basin when its code is given here.

    allow_inaccurate : bool, default False
        Keep a basin StreamStats warns about with "... MAY BE INACCURATE", which it does
        where the basin runs past its data (into Canada, for one). By default such a basin
        is refused
        (:func:`~flowfreq.streamstats.delineate_and_get_characteristics`). With this set, the warning is returned in ``advisories`` and every
        characteristic it names is withheld: moved from ``characteristics`` to
        ``unavailable``, so it cannot reach an equation, and
        a region whose equations need one is skipped as for any missing characteristic. Characteristics the warning does
        not name are returned as StreamStats computed them; whether they cover the whole
        basin is not something StreamStats says. Any other warning is still refused.

    min_coverage_percent : float, optional
        Refuse (:class:`PartialCoverageError`) when the regression regions used cover less
        than this percent of the basin. By default nothing is refused on that ground: the
        covered part's weights are scaled to the whole, ``provenance["covered_percent"]``
        records the share and the advisory carries a caution. Whether a basin half outside
        the regions can be estimated from the half inside is a judgment about that basin,
        so no threshold is built in.

    supplied_characteristics : mapping of str to float, optional
        Basin characteristics StreamStats does not return, by the codes the equations use
        (the main-channel slope ``MCSLOPE`` in Texas, the ecoregion percentages of the 2026
        urban equations), measured as the report defines them. They join StreamStats' own
        and are recorded in ``provenance["supplied_characteristics"]``. A code StreamStats
        did return is refused rather than replaced; one it withheld may be given.

    Returns
    -------
    SiteEstimate
        ``method`` is ``"at-site weighted with regression"`` when the fit was weighted
        in, else ``"regression"``. ``basin_geojson`` is the delineated watershed
        polygon. ``provenance`` carries ``snap``, ``delineation``
        (polygon area, unavailable characteristics, the StreamStats provenance),
        ``library`` (status, file, retrieval date), ``regions_located`` (every region
        NSS returned, before matching), ``missing_characteristics``,
        ``zero_weight_regions``, ``alternative_regions`` (the overlapping regions
        set aside by ``region``, with citation and year), ``out_of_range`` (AEP to
        NSS code to the inputs outside their range), ``weighting``, ``options`` and
        ``estimated_at_utc``.

    Raises
    ------
    OverlappingRegionsError
        The located regions overlap and ``region`` does not choose one of them; the
        message and ``candidates`` list them.
    EquationsUnavailable
        If the jurisdiction has no library file; the message says whether NSS serves
        peak-flow regions for it at all (DC and four territories have none). Also the
        :func:`assemble` cases: no located region in the library, every region dropped,
        no AEP in common, or a requested AEP not published.
    OutOfRangeError
        An input outside its calibrated range without ``allow_extrapolation``.
    ValueError
        An unknown ``weighting_space``; an empty ``aeps``; a weighted ``Q=0`` in log space; an
        ``at_site`` whose ``confidence_limits`` lack ``variance_log``; or a
        ``supplied_characteristics`` code no equation uses, that StreamStats returned, or
        with a value that is not a finite number.
    UnsnappablePointError, DegenerateDelineationError, StreamStatsResponseError, \
    StreamStatsTransportError
        From StreamStats, unchanged.
    """
    if weighting_space not in (None, "log", "linear"):
        raise ValueError(f"weighting_space must be 'log' or 'linear', got {weighting_space!r}")
    if aeps is not None and len(aeps) == 0:
        raise ValueError("aeps must be non-empty (use None for the regions' common AEPs)")
    if at_site is not None:
        # weight_with_regression's own refusal, raised before the StreamStats calls.
        require_variance_log(at_site)
    code = jurisdiction(state).code
    lib = _load_library(
        code,
        data_dir,
        allow_nss_snapshot=allow_nss_snapshot,
        allow_provisional=allow_provisional,
    )
    weighting_space = weighting_space_for(lib, weighting_space)
    supplied = _supplied(lib, supplied_characteristics)
    ws = delineate_and_get_characteristics(
        code, lat, lon, cache=cache, timeout=timeout, allow_inaccurate=allow_inaccurate
    )
    if ws.polygon_geojson is None:
        # The delineation is asked for its polygon; a cache entry saved before polygons
        # were returned is the one way to arrive here without one.
        raise ValueError(
            f"{code}: StreamStats returned no watershed polygon at {lat}, {lon}; the NSS "
            "regions cannot be located without one"
        )
    located = locate_regression_regions(code, ws.polygon_geojson, timeout=timeout)
    characteristics = {k: c.value for k, c in ws.characteristics.items()}
    both = sorted(set(supplied) & set(characteristics))
    if both:
        raise ValueError(
            f"supplied_characteristics: StreamStats returned {', '.join(both)} for this basin "
            f"({', '.join(f'{characteristics[c]:g}' for c in both)}); leave it out, or use "
            "estimate_from_characteristics to estimate from your own value"
        )
    characteristics.update(supplied)
    derived = outlet_coordinates(lib, ws.snap.snapped_lat, ws.snap.snapped_lon, characteristics)
    characteristics.update(derived)

    assembly = assemble(
        lib,
        located,
        characteristics,
        aeps=aeps,
        allow_extrapolation=allow_extrapolation,
        weighting_space=weighting_space,
        region=region,
    )
    if min_coverage_percent is not None and assembly.covered_percent < min_coverage_percent:
        raise PartialCoverageError(
            assembly.covered_percent,
            float(min_coverage_percent),
            _codes(assembly.stands_in_for or assembly.used),
        )

    return _site_estimate(
        lib,
        code,
        lat,
        lon,
        assembly,
        characteristics,
        at_site=at_site,
        allow_extrapolation=allow_extrapolation,
        input_provenance={
            "snap": ws.snap.to_dict(),
            "delineation": {
                "polygon_area_sq_mi": ws.polygon_area_sq_mi,
                "unavailable": dict(ws.unavailable),
                "advisories": list(ws.advisories),
                "streamstats": ws.provenance.to_dict() if ws.provenance else None,
            },
            "regions_located": [r.to_dict() for r in located],
            "derived_characteristics": {
                k: {"value": v, "source": "snapped pour point"} for k, v in derived.items()
            },
            "supplied_characteristics": supplied,
        },
        options={
            "allow_nss_snapshot": allow_nss_snapshot,
            "allow_provisional": allow_provisional,
            "allow_extrapolation": allow_extrapolation,
            "allow_inaccurate": allow_inaccurate,
            "min_coverage_percent": min_coverage_percent,
            "weighting_space": weighting_space,
            "region": region,
        },
        basin_geojson=ws.polygon_geojson,
    )


def stand_in_caution(covered_percent: float, region: str) -> str:
    """The caution where a named set is used for a basin NSS's regions only partly cover."""
    if covered_percent <= 0.0:
        return (
            f"NSS located none of the state's regression regions for this basin, and {region!r} "
            "is used for the whole of it: check that the basin is in the state."
        )
    return (
        f"NSS located the state's regression regions over at least {covered_percent:.0f} percent "
        "of the basin (the most any one report's regions add up to) and perhaps not all of it, "
        f"and {region!r} is used for the whole, so any part in another state or country is "
        "treated as if it were like the part in this one."
    )


def _gate_refusals(
    lib: StateLibrary, assembly: Assembly, characteristics: Mapping[str, float]
) -> List[Tuple[str, Dict[str, Any]]]:
    """Each set used that its own region gate refuses, while a set the gate admits was skipped.

    Maryland's Piedmont sets (GC1480 rural, GC1481 urban) are told apart by impervious
    area. When StreamStats returns no LIME or FOREST_MD, GC1480 is skipped before the gates
    are read, and GC1481 alone is located; under 10 percent impervious it is used only with
    ``allow_extrapolation``, and is marked extrapolated. The report puts the basin in the
    other set, so the caution names it and the characteristics it needs.

    Returns
    -------
    list of (str, dict)
        The caution and its provenance record, one per set so refused.
    """
    out: List[Tuple[str, Dict[str, Any]]] = []
    for loc in assembly.used:
        lib_code = assembly.region_codes.get(loc.code, loc.code)
        gate = lib.region_gates.get(lib_code)
        if gate is None:
            continue
        value = characteristics.get(gate.variable)
        if value is None or not np.isfinite(value) or gate.admits(float(value)):
            continue
        admitted = [
            code
            for code in assembly.missing
            if (other := lib.region_gates.get(assembly.region_codes.get(code, code))) is not None
            and other.variable == gate.variable
            and other.admits(float(value))
        ]
        if not admitted:
            continue
        units = f" {gate.units}" if gate.units else ""
        needs = "; ".join(f"{code} needs {', '.join(assembly.missing[code])}" for code in admitted)
        caution = (
            f"{gate.variable} {float(value):g}{units} puts the basin in "
            f"{' or '.join(admitted)}, not {loc.code} ({lib_code}: {gate.describe()}), "
            f"but {' and '.join(admitted)} could not be used ({needs}), so {loc.code} "
            "stands in for it. Give those characteristics to use the set the report assigns."
            + (f" {gate.source}" if gate.source else "")
        )
        record = {
            "region": loc.code,
            "variable": gate.variable,
            "value": float(value),
            "admitted_by": admitted,
            "missing": {code: list(assembly.missing[code]) for code in admitted},
        }
        out.append((caution, record))
    return out


def _site_estimate(
    lib: StateLibrary,
    code: str,
    lat: float,
    lon: float,
    assembly: Assembly,
    characteristics: Dict[str, float],
    *,
    at_site: Optional[FrequencyResults],
    allow_extrapolation: bool,
    input_provenance: Mapping[str, Any],
    options: Mapping[str, Any],
    basin_geojson: Optional[Dict[str, Any]],
) -> SiteEstimate:
    """The :class:`SiteEstimate` for an assembled basin, however its inputs were obtained.

    Shared by :func:`estimate_at_site` (StreamStats) and :func:`estimate_from_characteristics`
    (the caller's). ``input_provenance`` holds what is particular to the inputs (snap,
    delineation, located regions, derived characteristics); the rest is common: at-site
    weighting, out-of-range inputs, library status, cautions and known misses.
    """
    method = "regression"
    weighted: Optional[pd.DataFrame] = None
    if at_site is None:
        weighting = "no at-site fit supplied"
    elif len(assembly.used) == 1:
        regression = [per_region[0][1] for per_region in assembly.estimates.values()]
        weighted = weight_with_regression(
            at_site, regression, allow_extrapolated=allow_extrapolation
        )
        method = "at-site weighted with regression"
        weighting = f"at-site fit weighted with regression region {assembly.used[0].code}"
    else:
        weighting = (
            f"at-site fit not weighted: the basin spans {len(assembly.used)} regression "
            f"regions ({_codes(assembly.used)}), whose area-weighted flow carries no "
            "variance of prediction"
        )

    out_of_range: Dict[float, Dict[str, List[str]]] = {}
    for aep, per_region in assembly.estimates.items():
        for used_region, (_, est) in zip(assembly.used, per_region):
            if est.out_of_range:
                out_of_range.setdefault(aep, {})[used_region.code] = list(est.out_of_range)

    subdir = OPT_IN_SUBDIRS.get(lib.status)
    provenance: Dict[str, Any] = {
        **{k: v for k, v in input_provenance.items() if k != "derived_characteristics"},
        "library": {
            "status": lib.status,
            "file": f"{subdir}/{code}.json" if subdir else f"{code}.json",
            "retrieved_utc": lib.retrieved_utc,
        },
        "missing_characteristics": assembly.missing,
        "derived_characteristics": input_provenance.get("derived_characteristics", {}),
        "zero_weight_regions": [r.code for r in assembly.zero_weight],
        "alternative_regions": [
            _alternative(lib, r, assembly.region_codes[r.code]) for r in assembly.alternatives
        ],
        "out_of_range": out_of_range,
        "weighting": weighting,
        "options": dict(options),
        "estimated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if assembly.region_choice_source is not None:
        provenance["region_choice_source"] = assembly.region_choice_source
    provenance["covered_percent"] = assembly.covered_percent
    coverage_caution = ""
    counted = assembly.stands_in_for or assembly.used
    if assembly.covered_percent < 100.0 - max(PERCENT_WEIGHT_TOL, 0.5 * len(counted)):
        coverage_caution = (
            f"The regression regions used ({_codes(assembly.used)}) cover only "
            f"{assembly.covered_percent:.0f} percent of the basin. Their weights were scaled up "
            "to the whole, so the rest of the basin (in another state or country, or in a "
            "region with no equations here) is treated as if it were like the part covered."
        )
    used_library = {assembly.region_codes.get(r.code, r.code) for r in assembly.used}
    if coverage_caution and used_library & set(lib.named_regions):
        provenance["stands_in_for"] = [r.code for r in assembly.stands_in_for]
        coverage_caution = stand_in_caution(assembly.covered_percent, _codes(assembly.used))
    provenance["partly_covered"] = bool(coverage_caution)
    nearby = [m for m in lib.known_misses if m.distance_km(lat, lon) <= m.radius_km]
    used_codes = {assembly.region_codes.get(r.code, r.code) for r in assembly.used}
    region_cautions = [text for code, text in lib.region_cautions.items() if code in used_codes]
    share_cautions = [
        f"{words} sum to {share:g}, which looks as if they were given as fractions: they are "
        "percents of the basin, 0 to 100."
        for words, share in _shares_used(lib, used_codes, characteristics)
        if 0.0 < share <= 1.0
    ]
    if nearby:
        provenance["known_misses"] = [asdict(m) for m in nearby]
    gate_refusals = _gate_refusals(lib, assembly, characteristics)
    if gate_refusals:
        provenance["gate_refused"] = [record for _, record in gate_refusals]
    weighting_cautions: List[str] = []
    if len(assembly.used) > 1:
        for wc in lib.weighting_cautions:
            reached = wc.affected(used_codes, assembly.estimates)
            if reached:
                weighting_cautions.append(wc.caution(reached))
                provenance.setdefault("weighting_cautions", []).append(
                    {"regions": list(wc.regions), "aeps": reached, "source": wc.source}
                )
    return SiteEstimate(
        lat=lat,
        lon=lon,
        state=code,
        method=method,
        quantiles=assembly.quantiles,
        regions=assembly.used,
        unmatched_regions=assembly.unmatched,
        characteristics=characteristics,
        library_status=lib.status,
        advisory=" ".join(
            filter(
                None,
                [
                    lib.advisory,
                    coverage_caution,
                    *(caution for caution, _ in gate_refusals),
                    *region_cautions,
                    *share_cautions,
                    *weighting_cautions,
                    *(m.caution() for m in nearby),
                ],
            )
        ),
        estimates=assembly.estimates,
        region_codes=assembly.region_codes,
        weighted=weighted,
        provenance=provenance,
        basin_geojson=basin_geojson,
    )


def estimate_from_characteristics(
    state: str,
    characteristics: Mapping[str, float],
    *,
    region: Union[str, Mapping[str, float]],
    lat: float,
    lon: float,
    aeps: Optional[Sequence[float]] = None,
    at_site: Optional[FrequencyResults] = None,
    allow_nss_snapshot: bool = False,
    allow_provisional: bool = False,
    allow_extrapolation: bool = False,
    weighting_space: Optional[str] = None,
    data_dir: Union[str, Path, None] = None,
) -> SiteEstimate:
    """Estimate flood quantiles from basin characteristics the caller supplies.

    For a site StreamStats can't serve: Florida, Michigan and Nebraska have no StreamStats
    stream grid and NSS locates no region there, so :func:`estimate_at_site` can't run.
    The caller names the region from the report's map and gives the characteristics, measured
    as the report defines them. The same equations, ranges, cautions and provenance apply.

    Parameters
    ----------
    state : str
        Two-letter jurisdiction code.
    characteristics : mapping of str to float
        Basin characteristics keyed by the codes the region's equations use (see
        ``load_state(state).equations``). An equation needing one not given is refused.
    region : str or mapping of str to float
        The region: a library ``region_code`` or an NSS code. For a basin spanning regions,
        a mapping of region to its percent of the basin, summing to 100. The regions are
        used as named: a library rule that would choose otherwise (Indiana's ``HIGHREG``
        selector, a region limit) does not replace them, and
        ``provenance["region_choice_source"]`` records the caller's choice.
    lat, lon : float
        The site, decimal degrees: recorded, used for outlet-coordinate characteristics an
        equation needs (``LAT_OUT``, ``LONG_OUT``) and for known-miss cautions.
    aeps, at_site, allow_nss_snapshot, allow_provisional, allow_extrapolation, \
    weighting_space, data_dir
        As for :func:`estimate_at_site`.

    Returns
    -------
    SiteEstimate
        ``basin_geojson`` is None. ``provenance["characteristics_source"]`` is ``"caller"``.

    Raises
    ------
    EquationsUnavailable
        If the jurisdiction has no library, or a region named is not one of its regions
        (the message lists them).
    ValueError
        If the percent weights don't sum to 100 (within 1), or are not positive, or two
        names reach the same region; or if a characteristic is NaN or infinite.
    OutOfRangeError
        An input outside its calibrated range without ``allow_extrapolation``.
    """
    if weighting_space not in (None, "log", "linear"):
        raise ValueError(f"weighting_space must be 'log' or 'linear', got {weighting_space!r}")
    if aeps is not None and len(aeps) == 0:
        raise ValueError("aeps must be non-empty (use None for the regions' common AEPs)")
    if at_site is not None:
        require_variance_log(at_site)
    code = jurisdiction(state).code
    lib = _load_library(
        code,
        data_dir,
        allow_nss_snapshot=allow_nss_snapshot,
        allow_provisional=allow_provisional,
    )
    weighting_space = weighting_space_for(lib, weighting_space)
    weights = {region: 100.0} if isinstance(region, str) else dict(region)
    if not weights or any(w <= 0 for w in weights.values()):
        raise ValueError(f"{code}: region weights must be positive percents, got {weights}")
    if abs(sum(weights.values()) - 100.0) > 1.0:
        raise ValueError(
            f"{code}: region weights must sum to 100 percent of the basin, got "
            f"{sum(weights.values()):g}"
        )
    located = []
    for i, (name, weight) in enumerate(weights.items()):
        # region_for_nss_code takes the first name a word appears in, which is right for an
        # NSS code (one region carries it) and wrong for a caller's words ("2" is in three
        # Tennessee names); _library_region refuses those.
        nss = region_for_nss_code(lib, name) if NSS_CODE.fullmatch(name.strip()) else None
        lib_code = nss or _library_region(lib, name)
        if lib_code is None:
            raise EquationsUnavailable(
                f"{code}: {name!r} is not one of its regions; choose from "
                + ", ".join(repr(r) for r in lib.regions)
            )
        located.append(
            RegressionRegionLocation(
                region_id=i,
                code=lib_code,
                name=_region_name(lib, lib_code),
                percent_weight=float(weight),
                area_sq_mi=0.0,
            )
        )
    named = [r.code for r in located]
    repeated = sorted({c for c in named if named.count(c) > 1})
    if repeated:
        raise ValueError(
            f"{code}: region {', '.join(repeated)} is named more than once (by its NSS and "
            "library codes?): give each region once"
        )
    values = {k: float(v) for k, v in characteristics.items()}
    # A NaN (a blank cell of a table row) passes every range check, so it is refused here as
    # _supplied refuses it; a characteristic not measured is left out, not given as NaN.
    bad = {k: v for k, v in values.items() if not math.isfinite(v)}
    if bad:
        raise ValueError(
            f"{code}: characteristic "
            + ", ".join(f"{k} must be a finite number, got {v!r}" for k, v in bad.items())
            + "; leave out a characteristic that was not measured"
        )
    derived = outlet_coordinates(lib, lat, lon, values)
    values.update(derived)
    # The caller's regions are passed as region=, so no library rule (Indiana's HIGHREG
    # selector, a region limit, a drainage-area class) can replace them.
    assembly = assemble(
        lib,
        located,
        values,
        aeps=aeps,
        allow_extrapolation=allow_extrapolation,
        weighting_space=weighting_space,
        region=named[0] if len(named) == 1 else named,
    )
    # Recorded where the caller's choice decided something a library rule would otherwise
    # have: a selector naming another region, or a set (a companion) left as an alternative.
    selector = lib.region_selector
    wanted = None if selector is None else selector.region(values)
    overruled = selector is not None and wanted is not None and wanted not in named
    if assembly.region_choice_source is None and (overruled or assembly.alternatives):
        source = "caller; named with the basin characteristics"
        if selector is not None and overruled:
            source += (
                f"; the library's region selector ({selector.variable} "
                f"{values[selector.variable]:g}) names region {wanted}, which was not used"
            )
            logger.warning("%s: %s", code, source)
        assembly = replace(assembly, region_choice_source=source)
    return _site_estimate(
        lib,
        code,
        lat,
        lon,
        assembly,
        values,
        at_site=at_site,
        allow_extrapolation=allow_extrapolation,
        input_provenance={
            "characteristics_source": "caller",
            "regions_located": [],
            "regions_given": {r.code: r.percent_weight for r in located},
            "derived_characteristics": {
                k: {"value": v, "source": "the site coordinates"} for k, v in derived.items()
            },
        },
        options={
            "allow_nss_snapshot": allow_nss_snapshot,
            "allow_provisional": allow_provisional,
            "allow_extrapolation": allow_extrapolation,
            "weighting_space": weighting_space,
            "region": region if isinstance(region, str) else dict(region),
        },
        basin_geojson=None,
    )


def _alternative(lib: StateLibrary, r: RegressionRegionLocation, lib_code: str) -> Dict[str, Any]:
    """A provenance entry for an overlapping region set aside."""
    citation, year = _region_citation(lib, lib_code)
    return {
        "code": r.code,
        "name": r.name,
        "region_code": lib_code,
        "citation": citation,
        "year": year,
    }


def _cfs(value: float) -> str:
    return "" if pd.isna(value) else f"{value:,.0f}"


def _level(value: float) -> str:
    return "" if pd.isna(value) else f"{value:.0%}"


def _frame_table(frame: pd.DataFrame) -> List[str]:
    """A DataFrame as Markdown table rows, without the optional tabulate dependency."""
    cols = [str(c) for c in frame.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, row in frame.iterrows():
        lines.append("| " + " | ".join(_cell(v) for v in row) + " |")
    return lines


def _cell(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and not pd.isna(value):
        return f"{value:,.6g}"
    return str(value)
