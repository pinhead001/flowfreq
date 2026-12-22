"""Leave-one-out comparison of the methods that estimate floods at an ungaged site.

:func:`compare_methods` treats each gage of a network in turn as ungaged, estimates its
quantiles by each method and sets them beside the gage's own Bulletin 17C values;
:func:`summarize` gives bias, RMSE and interval coverage by region, method and AEP. The
methods are the library's own functions, called and not reimplemented:

- ``regression``: :func:`flowfreq.regression.equations.evaluate`;
- ``dar``: :func:`flowfreq.validation.wave_qa.dar_loocv`, nearest gage in the same HUC8;
- ``regression_weighted_transfer``: :func:`flowfreq.transpose.regression_weighted_transfer`
  from the nearest gage on the same stream;
- ``blend``: :func:`flowfreq.transfer_variance.leave_one_out`.

What it cannot show
-------------------
- **The regression is not left out.** The published equations were fitted to these gages,
  the held-out one included, so ``regression`` (and the regression's share of the last two
  methods) looks slightly better than at a new site.
- **The "observed" value is itself an estimate.** Its sampling variance is reported beside
  each error (``obs_variance``), not subtracted.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd
from scipy.stats import norm

from ..regression.equations import OutOfRangeError, RegressionEstimate, evaluate
from ..regression.library import EquationsUnavailable, StateLibrary
from ..regulation import SiteClass
from ..transfer_variance import leave_one_out
from ..transpose import RIES_2007_RANGE, RegressionExponents, regression_weighted_transfer
from .wave_qa import _haversine_km, area_exponent, dar_loocv, summarize_log_errors

#: The methods, in the order they are run.
METHODS = ("regression", "dar", "regression_weighted_transfer", "blend")

_COLUMNS = [
    "site_no",
    "region",
    "aep",
    "method",
    "donor",
    "log_obs",
    "obs_variance",
    "log_est",
    "variance",
    "reason",
]
_Key = Tuple[str, float]


def _records(frame: pd.DataFrame) -> List[Dict[str, Any]]:
    return [{str(k): v for k, v in row.items()} for row in frame.to_dict("records")]


def _regressions(
    network: pd.DataFrame, library: StateLibrary, aeps: Sequence[float]
) -> Tuple[Dict[_Key, RegressionEstimate], Dict[_Key, str]]:
    """The regional equation at every gage, and why there is none where there is not."""
    found: Dict[_Key, RegressionEstimate] = {}
    why: Dict[_Key, str] = {}
    for row in _records(network):
        values = {k: v for k, v in row.items() if isinstance(v, (int, float)) and np.isfinite(v)}
        for aep in aeps:
            key = (row["site_no"], aep)
            try:
                found[key] = evaluate(library.equation(row["region"], aep), values)
            except (EquationsUnavailable, OutOfRangeError, KeyError) as exc:
                why[key] = str(exc.args[0]) if exc.args else type(exc).__name__
    return found, why


def _neighbours(
    connections: Iterable[Tuple[str, str]], sites: Iterable[str]
) -> Dict[str, Set[str]]:
    out: Dict[str, Set[str]] = {s: set() for s in sites}
    for a, b in connections:
        for s in (a, b):
            if s not in out:
                raise KeyError(f"connection names {s}, which is not in the network")
        out[a].add(b)
        out[b].add(a)
    return out


def _status(site: Dict[str, Any]) -> SiteClass:
    return SiteClass(site.get("regulation_class", SiteClass.UNKNOWN))


def _weighted_transfer(
    target: Dict[str, Any],
    donors: Sequence[Dict[str, Any]],
    aep: float,
    regressions: Dict[_Key, RegressionEstimate],
    exponent: Optional[float],
) -> Dict[str, Any]:
    """Equations 11 and 12 of SIR 2016-5118 from the nearest usable gage on the stream."""
    own = regressions.get((target["site_no"], aep))
    if own is None or exponent is None:
        return {"reason": "no regression estimate at the site"}
    low, high = RIES_2007_RANGE
    q, v = f"log_q_{aep:g}", f"variance_{aep:g}"
    usable = [
        d
        for d in donors
        if low <= target["drainage_area_sqmi"] / d["drainage_area_sqmi"] <= high
        and np.isfinite(d[q])
        and np.isfinite(d[v])
    ]
    if not usable:
        return {"reason": f"no gage on the same stream within an area ratio of {low:g} to {high:g}"}
    here = (target["latitude"], target["longitude"])
    donor = min(usable, key=lambda d: _haversine_km(*here, d["latitude"], d["longitude"]))
    # The method moves the donor's weighted estimate (Bulletin 17C Appendix 9).
    at_donor = regressions.get((donor["site_no"], aep))
    log_donor = donor[q]
    if at_donor is not None and at_donor.prediction_variance:
        vr = at_donor.prediction_variance
        log_donor = (donor[q] * vr + at_donor.log_flow * donor[v]) / (vr + donor[v])
    moved = regression_weighted_transfer(
        10.0**log_donor,
        own.flow_cfs,
        donor["drainage_area_sqmi"],
        target["drainage_area_sqmi"],
        exponent,
        donor_regulation=_status(donor),
        target_regulation=_status(target),
    )
    return {
        "log_est": math.log10(float(np.ravel(moved.flow_cfs)[0])),
        "donor": donor["site_no"],
    }


def _blend(
    network: pd.DataFrame,
    connections: Sequence[Tuple[str, str]],
    aep: float,
    regressions: Dict[_Key, RegressionEstimate],
    exponents: Dict[str, Optional[float]],
) -> Dict[str, Dict[str, Any]]:
    """The variance blend, fitted within each region: its exponent is the region's."""
    out: Dict[str, Dict[str, Any]] = {}
    for region, part in network.groupby("region"):
        b = exponents[str(region)]
        sites = set(part["site_no"])
        inside = [(a, c) for a, c in connections if a in sites and c in sites]
        if b is None or not inside:
            continue
        gages = part[["site_no", "drainage_area_sqmi"]].copy()
        gages["log_q"] = part[f"log_q_{aep:g}"]
        gages["variance"] = part[f"variance_{aep:g}"]
        at = [regressions.get((s, aep)) for s in gages["site_no"]]
        gages["regression_log_q"] = [np.nan if e is None else e.log_flow for e in at]
        gages["regression_variance"] = [
            np.nan if e is None or e.prediction_variance is None else e.prediction_variance
            for e in at
        ]
        scored = leave_one_out(
            gages,
            inside,
            RegressionExponents(np.array([aep]), np.array([b]), citation=f"region {region}"),
            aep,
        )
        for row in _records(scored):
            if np.isfinite(row["blend"]):
                out[row["site_no"]] = {
                    "log_est": row["blend"],
                    "variance": row["blend_variance"],
                }
            else:
                out[row["site_no"]] = {"reason": row["note"] or "no regression estimate"}
    return out


def compare_methods(
    network: pd.DataFrame,
    library: StateLibrary,
    aeps: Sequence[float],
    *,
    methods: Sequence[str] = METHODS,
    connections: Sequence[Tuple[str, str]] = (),
) -> pd.DataFrame:
    """Estimate every gage of a network as if it were ungaged, by each method.

    Parameters
    ----------
    network : pd.DataFrame
        One row per gage: ``site_no``, ``state``, ``region`` (the library's region
        code), ``huc8``, ``latitude``, ``longitude``, ``drainage_area_sqmi``, one
        column per basin characteristic named by its code, and for every AEP
        ``log_q_<aep>`` (the at-site log10 quantile) and ``variance_<aep>`` (its
        sampling variance), with the AEP written ``{aep:g}``. An optional
        ``regulation_class`` (:class:`~flowfreq.regulation.SiteClass` values) is
        checked by the weighted transfer.
    library : StateLibrary
        The regional equations.
    aeps : sequence of float
    methods : sequence of str
        Of :data:`METHODS`.
    connections : sequence of (str, str)
        Pairs of gages on the same stream, each once. The last two methods use only
        these; a pair in two regions is not used by ``blend``.

    Returns
    -------
    pd.DataFrame
        One row per site, AEP and method: ``site_no``, ``region``, ``aep``,
        ``method``, ``donor``, ``log_obs``, ``obs_variance``, ``log_est``,
        ``variance`` (the estimate's, where the method gives one) and ``reason``
        (why there is no estimate; ``None`` when there is one).

    Raises
    ------
    ValueError
        An unknown method, or a site listed twice.
    KeyError
        A column is missing, or a connection names a gage not in the network.
    """
    unknown = set(methods) - set(METHODS)
    if unknown:
        raise ValueError(f"unknown method(s) {sorted(unknown)}; choose from {METHODS}")
    network = network.reset_index(drop=True).copy()
    network["site_no"] = network["site_no"].astype(str)
    network["region"] = network["region"].astype(str)
    if network["site_no"].duplicated().any():
        raise ValueError("a site is listed twice")
    needed = [f"{c}_{a:g}" for a in aeps for c in ("log_q", "variance")]
    missing = [c for c in needed if c not in network.columns]
    if missing:
        raise KeyError(f"network lacks {missing}")

    regressions, why = _regressions(network, library, aeps)
    exponents = {
        (r, a): area_exponent(library, r, a) for r in network["region"].unique() for a in aeps
    }
    sites = {row["site_no"]: row for row in _records(network)}
    near = _neighbours(connections, sites)
    results: Dict[Tuple[str, str, float], Dict[str, Any]] = {}

    if "regression" in methods:
        for key, estimate in regressions.items():
            results[("regression", *key)] = {
                "log_est": estimate.log_flow,
                "variance": estimate.prediction_variance,
            }
        for key, reason in why.items():
            results[("regression", *key)] = {"reason": reason}
    if "dar" in methods:
        b = {(s, a): exponents[(row["region"], a)] for s, row in sites.items() for a in aeps}
        moved = dar_loocv(network, {k: x for k, x in b.items() if x is not None}, aeps)
        for row in _records(moved):
            results[("dar", str(row["site_no"]), float(row["aep"]))] = {
                "log_est": row["log_est"],
                "donor": row["donor"],
            }
    for aep in aeps:
        if "regression_weighted_transfer" in methods:
            for s, row in sites.items():
                results[("regression_weighted_transfer", s, aep)] = _weighted_transfer(
                    row,
                    [sites[d] for d in sorted(near[s])],
                    aep,
                    regressions,
                    exponents[(row["region"], aep)],
                )
        if "blend" in methods:
            by_region = {r: exponents[(r, aep)] for r in network["region"].unique()}
            for s, result in _blend(network, connections, aep, regressions, by_region).items():
                results[("blend", s, aep)] = result

    absent = {
        "dar": "no gage in the same HUC8 with an at-site value within the area-ratio band",
        "blend": "no gage on the same stream in the same region",
    }
    rows: List[Dict[str, Any]] = []
    for s, site in sites.items():
        for aep in aeps:
            observed = float(site[f"log_q_{aep:g}"])
            for method in methods:
                got = results.get((method, s, aep)) or {"reason": absent.get(method)}
                if not np.isfinite(observed):
                    got = {"reason": "no at-site estimate to compare with"}
                rows.append(
                    {
                        "donor": None,
                        "log_est": np.nan,
                        "variance": np.nan,
                        "reason": None,
                        **got,
                        "site_no": s,
                        "region": site["region"],
                        "aep": aep,
                        "method": method,
                        "log_obs": observed,
                        "obs_variance": float(site[f"variance_{aep:g}"]),
                    }
                )
    frame = pd.DataFrame(rows, columns=_COLUMNS)
    frame["variance"] = frame["variance"].astype(float)
    return frame


def summarize(
    frame: pd.DataFrame,
    by: Sequence[str] = ("region", "method", "aep"),
    *,
    common_sites: bool = False,
    level: float = 0.90,
) -> pd.DataFrame:
    """Bias, RMSE and interval coverage of :func:`compare_methods`' table.

    Parameters
    ----------
    frame : pd.DataFrame
        From :func:`compare_methods`.
    by : sequence of str
        Grouping columns.
    common_sites : bool, default False
        Keep only the (site, AEP) pairs every method in ``frame`` estimated. Two
        methods are comparable only then: each otherwise has its own set of sites.
    level : float, default 0.90
        Two-sided level of the coverage check.

    Returns
    -------
    pd.DataFrame
        :func:`~flowfreq.validation.wave_qa.summarize_log_errors`' columns, plus
        ``mean_obs_variance``, ``coverage`` (the share of errors within the interval
        of ``variance + obs_variance``; NaN for a method without a variance) and
        ``sites`` (``"common"`` or ``"all"``).
    """
    scored = frame[frame["log_est"].notna()].copy()
    if common_sites:
        n_methods = frame["method"].nunique()
        count = scored.groupby(["site_no", "aep"])["method"].transform("nunique")
        scored = scored[count == n_methods]
    out = summarize_log_errors(scored, list(by))
    z = float(norm.ppf(0.5 + level / 2.0))
    half = z * np.sqrt(scored["variance"] + scored["obs_variance"])
    inside = ((scored["log_est"] - scored["log_obs"]).abs() <= half).astype(float)
    scored["coverage"] = inside.where(half.notna())
    extra = scored.groupby(list(by), dropna=False).agg(
        mean_obs_variance=("obs_variance", "mean"), coverage=("coverage", "mean")
    )
    out = out.merge(extra.reset_index(), on=list(by), how="left")
    out["sites"] = "common" if common_sites else "all"
    return out
