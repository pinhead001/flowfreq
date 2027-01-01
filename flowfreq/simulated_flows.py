"""Future-condition flood quantiles from simulated daily flows.

The roadmap's rainfall-runoff pathway (``docs/MASTER_ROADMAP.md`` section 6.3.1): flowfreq
runs no hydrologic model, but it can read what one produced. Each run of a hydroclimate
study is a daily flow series at a site, simulated from one climate model under one
scenario, from a historical period into the future. For each run this fits Bulletin 17C
to the annual maxima of a baseline period and of a future period, and takes the ratio of
the two fitted quantiles. The ratio compares a run with itself, so a run's bias in the
size of floods largely cancels. The ensemble of ratios is then summarised by
:func:`flowfreq.future_flow.ensemble_ratio_summary`.

What the ratios are not: a forecast, or a regulatory value. They carry the study's
models, scenario and periods, and their spread across runs is part of the answer. Thirty
years fit a 1 percent AEP flood poorly, in the baseline and in the future alike.

:func:`read_crcc` reads one site file of the Columbia River Climate Change dataset
(Chegwidden, Nijssen, Rupp and Mote, 2017, doi:10.5281/zenodo.854763; University of
Washington and Oregon State University): 172 runs at 396 sites, 1950-2099. The archive
is 37 GB and is not shipped or fetched.

The flows are daily means. A ratio of daily maxima is applied to an instantaneous-peak
quantile on the assumption that the two change alike, which the caller should state.
"""

from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from flowfreq.future_flow import ChangeFactorSet, ensemble_ratio_summary
from flowfreq.workflow import run_ffa

logger = logging.getLogger(__name__)

__all__ = [
    "CRCC_CITATION",
    "SimulatedChange",
    "annual_maxima",
    "quantile_ratios",
    "read_crcc",
    "read_crcc_archive",
    "simulated_change",
]

CRCC_CITATION = (
    "Chegwidden, O.S., Nijssen, B., Rupp, D.E., and Mote, P.W., 2017, Hydrologic Response of "
    "the Columbia River System to Climate Change [Data set]: Zenodo, doi:10.5281/zenodo.854763"
)

Period = Tuple[int, int]


def read_crcc(source: Union[str, Path, io.TextIOBase]) -> pd.Series:
    """Read one site file of the Columbia River Climate Change dataset.

    Parameters
    ----------
    source : str, path or text file
        A ``...-streamflow-1.0.csv`` or ``...-biascorrected_streamflow-1.0.csv`` file.

    Returns
    -------
    pandas.Series
        Daily flow in cfs indexed by date, missing values as NaN. ``attrs`` holds the
        file's own attributes (``models_climate_name``, ``models_rcp_name``,
        ``models_downscaling_name``, ``models_hydrologic_name``,
        ``models_hydrologic_parameter_set_name``, ``location_name``,
        ``location_description`` and the rest), ``latitude`` and ``longitude`` as
        numbers, and ``run``, a short name for the model chain.

    Raises
    ------
    ValueError
        The file is not in the dataset's layout, or its flows are not in cfs.
    """
    if isinstance(source, (str, Path)):
        with open(source, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    else:
        lines = source.read().splitlines()
    attrs: Dict[str, Any] = {}
    start = None
    for number, line in enumerate(lines):
        if not line.startswith("#"):
            start = number
            break
        key, found, value = line[1:].partition(" : ")
        if found:
            attrs[key.strip()] = value.strip()
    if start is None or not lines[start].lower().startswith("date,"):
        raise ValueError("not a Columbia River Climate Change site file: no 'date,' header")
    if attrs.get("units", "").lower() != "cfs":
        raise ValueError(f"flows are in {attrs.get('units')!r}, not cfs")
    frame = pd.read_csv(io.StringIO("\n".join(lines[start:])), index_col=0, parse_dates=True)
    flows = frame.iloc[:, 0].astype(float)
    missing = float(attrs.get("missing_value", "-9999"))
    flows = flows.where(~np.isclose(flows, missing))
    flows.name = "flow_cfs"
    for name in ("latitude", "longitude"):
        text = attrs.get(f"location_{name}", "")
        attrs[name] = float(text.split()[0]) if text else float("nan")
    chain = ("climate_name", "rcp_name", "downscaling_name", "hydrologic_name")
    parts = [attrs.get(f"models_{part}", "") for part in chain]
    parts.append(attrs.get("models_hydrologic_parameter_set_name", ""))
    attrs["run"] = "_".join(part for part in parts if part)
    flows.attrs.update(attrs)
    return flows


def read_crcc_archive(
    archive: Union[str, Path], sites: Sequence[str], *, bias_corrected: bool = False
) -> Dict[str, pd.Series]:
    """Read named sites from one run's zip file of the dataset.

    Parameters
    ----------
    archive : str or path
        One ``<model>_<scenario>-streamflow-1.0.zip`` from inside the dataset's archive.
    sites : sequence of str
        Site codes, as ``"DONAL"``.
    bias_corrected : bool, default False
        Read the bias-corrected flows, which the dataset has at fewer sites.

    Returns
    -------
    dict of str to pandas.Series
        By site code, as :func:`read_crcc`.

    Raises
    ------
    KeyError
        A site is not in the archive.
    """
    folder = "/biascorrected_streamflow/" if bias_corrected else "/streamflow/"
    ending = "-biascorrected_streamflow-1.0.csv" if bias_corrected else "-streamflow-1.0.csv"
    out: Dict[str, pd.Series] = {}
    with zipfile.ZipFile(archive) as bundle:
        names = [name for name in bundle.namelist() if folder in name and name.endswith(ending)]
        for site in sites:
            wanted = f"-{site}{ending}"
            match = [name for name in names if name.endswith(wanted)]
            if not match:
                raise KeyError(f"site {site!r} is not in {Path(archive).name}")
            out[site] = read_crcc(io.StringIO(bundle.read(match[0]).decode("utf-8")))
    return out


def annual_maxima(daily: pd.Series, period: Period, *, min_days: int = 350) -> pd.Series:
    """Water-year maxima of a daily series within a period.

    Parameters
    ----------
    daily : pandas.Series
        Daily flow indexed by date.
    period : (int, int)
        First and last water year, inclusive. Water year N runs from October of N-1.
    min_days : int, default 350
        Fewest daily values a water year needs.

    Returns
    -------
    pandas.Series
        The maximum of each complete water year, indexed by water year.

    Raises
    ------
    ValueError
        The period is not in order.
    """
    first, last = int(period[0]), int(period[1])
    if last < first:
        raise ValueError(f"period {period!r} is not in order")
    flows = daily.dropna()
    index = pd.DatetimeIndex(flows.index)
    years = pd.Series(index.year + (index.month >= 10), index=flows.index)
    grouped = flows.groupby(years)
    maxima = grouped.max()[grouped.count() >= min_days]
    return maxima[(maxima.index >= first) & (maxima.index <= last)]


def _fitted(maxima: pd.Series, aeps: Sequence[float], what: str) -> np.ndarray:
    result = run_ffa(
        maxima.to_numpy(dtype=float),
        maxima.index.to_numpy(dtype=int),
        station_skew_only=True,
        stationarity=False,
    )
    if result["error"]:
        raise ValueError(f"{what}: {result['error']}")
    fit = result["b17c"].compute_quantiles(aep=np.asarray(aeps, dtype=float))
    return np.asarray(fit["flow_cfs"], dtype=float)


def quantile_ratios(
    runs: Mapping[str, pd.Series],
    baseline: Period,
    future: Period,
    *,
    aeps: Sequence[float] = (0.5, 0.1, 0.02, 0.01),
    min_years: int = 20,
    min_days: int = 350,
) -> pd.DataFrame:
    """Each run's future flood quantile over its own baseline quantile.

    Bulletin 17C with the station skew is fitted to the water-year maxima of each period
    of each run. A run whose fit is refused is left out and logged.

    Parameters
    ----------
    runs : mapping of str to pandas.Series
        Daily simulated flow by run name, all at one site.
    baseline, future : (int, int)
        First and last water year of each period, inclusive.
    aeps : sequence of float
        Annual exceedance probabilities.
    min_years : int, default 20
        Fewest complete water years a period needs.
    min_days : int, default 350
        As :func:`annual_maxima`.

    Returns
    -------
    pandas.DataFrame
        One row per run and AEP: ``run``, ``aep``, ``baseline_flow``, ``future_flow``,
        ``ratio``, ``n_baseline`` and ``n_future`` (years fitted).

    Raises
    ------
    ValueError
        No run given; the periods overlap; or a run has fewer than ``min_years``
        complete years in a period (a short run is a mistake in the periods, not a fit
        to skip).
    """
    if not runs:
        raise ValueError("no runs given")
    if int(future[0]) <= int(baseline[1]):
        raise ValueError(f"the future period {future!r} overlaps the baseline {baseline!r}")
    rows = []
    for name, daily in runs.items():
        samples = {}
        for label, period in (("baseline", baseline), ("future", future)):
            sample = annual_maxima(daily, period, min_days=min_days)
            if len(sample) < min_years:
                raise ValueError(
                    f"run {name!r} has {len(sample)} complete water years in the {label} "
                    f"period {period!r}, fewer than {min_years}"
                )
            samples[label] = sample
        try:
            base = _fitted(samples["baseline"], aeps, f"run {name!r}, baseline")
            later = _fitted(samples["future"], aeps, f"run {name!r}, future")
        except ValueError as exc:
            logger.warning("left out: %s", exc)
            continue
        for aep, low, high in zip(aeps, base, later):
            rows.append(
                {
                    "run": str(name),
                    "aep": float(aep),
                    "baseline_flow": float(low),
                    "future_flow": float(high),
                    "ratio": float(high / low),
                    "n_baseline": len(samples["baseline"]),
                    "n_future": len(samples["future"]),
                }
            )
    columns = ["run", "aep", "baseline_flow", "future_flow", "ratio", "n_baseline", "n_future"]
    return pd.DataFrame(rows, columns=columns)


class SimulatedChange:
    """The change in flood quantiles across an ensemble of simulated runs.

    Attributes
    ----------
    ratios : pandas.DataFrame
        :func:`quantile_ratios`: every run, not only the summary.
    summary : pandas.DataFrame
        One row per AEP: ``aep``, ``n_models``, ``mean_ratio``, ``sd_ratio``,
        ``lower_cl``, ``upper_cl`` (of the mean), ``min_ratio``, ``max_ratio`` and,
        with ``historical``, ``historical`` and ``projected``.
    factor_set : ChangeFactorSet
        The mean ratios as a site-level set for
        :func:`flowfreq.future_flow.apply_change_factors`.
    """

    def __init__(self, ratios: pd.DataFrame, summary: pd.DataFrame, factor_set: ChangeFactorSet):
        self.ratios = ratios
        self.summary = summary
        self.factor_set = factor_set


def simulated_change(
    runs: Mapping[str, pd.Series],
    baseline: Period,
    future: Period,
    *,
    name: str,
    scenario: str,
    citation: str,
    aeps: Sequence[float] = (0.5, 0.1, 0.02, 0.01),
    historical: Optional[Mapping[float, float]] = None,
    confidence: float = 0.90,
    min_years: int = 20,
    min_days: int = 350,
) -> SimulatedChange:
    """Change factors for a site from an ensemble of simulated daily flows.

    Parameters
    ----------
    runs : mapping of str to pandas.Series
        Daily simulated flow by run name, all at one site and one scenario.
    baseline, future : (int, int)
        First and last water year of each period, inclusive.
    name, scenario, citation : str
        Provenance carried into the factor set. No default: the caller says which
        study and scenario the runs are.
    aeps : sequence of float
    historical : mapping of float to float, optional
        AEP to the at-site (observed) quantile to project.
    confidence : float, default 0.90
        Level of the confidence limits of the ensemble mean.
    min_years, min_days : int
        As :func:`quantile_ratios`.

    Returns
    -------
    SimulatedChange

    Raises
    ------
    ValueError
        As :func:`quantile_ratios`; or fewer than two runs could be fitted.

    Notes
    -----
    The confidence limits are of the ensemble mean (``mean -/+ z sd / sqrt(n)``, as
    NCHRP 15-61 computes them) and are much narrower than the spread of the runs, which
    ``min_ratio`` and ``max_ratio`` show. Each AEP keeps its own ratio: the Guide's
    substitution of the 10 percent AEP ratio for rarer floods (Eq. 6.3) is for
    precipitation grids and is not applied to flows here.
    """
    ratios = quantile_ratios(
        runs, baseline, future, aeps=aeps, min_years=min_years, min_days=min_days
    )
    by_aep: Dict[float, list] = {}
    for aep, ratio in zip(ratios["aep"], ratios["ratio"]):
        by_aep.setdefault(float(aep), []).append(float(ratio))
    if not by_aep or min(len(values) for values in by_aep.values()) < 2:
        raise ValueError("fewer than two runs could be fitted")
    summary = ensemble_ratio_summary(
        by_aep, historical=historical, confidence=confidence, index_aep=min(by_aep)
    )
    spread = ratios.groupby("aep")["ratio"].agg(["min", "max"])
    summary["min_ratio"] = [float(spread.loc[aep, "min"]) for aep in summary["aep"]]
    summary["max_ratio"] = [float(spread.loc[aep, "max"]) for aep in summary["aep"]]
    summary = summary.drop(columns=["substituted", "applied_ratio"])
    factor_set = ChangeFactorSet(
        name=name,
        aeps=tuple(float(a) for a in summary["aep"]),
        factors=tuple(float(r) for r in summary["mean_ratio"]),
        scenario=scenario,
        horizon=f"{int(future[0])}-{int(future[1])} over {int(baseline[0])}-{int(baseline[1])}",
        citation=citation,
        level="site",
    )
    return SimulatedChange(ratios, summary, factor_set)
