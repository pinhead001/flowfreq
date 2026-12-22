"""Design flows as a stepped inflow series for a hydraulic model.

A steady-state-by-ramp run holds each design flow until the model reaches equilibrium and
ramps to the next. :func:`flows_from_estimate` takes the flows from an estimate,
:func:`stepped_hydrograph` builds the series, and :func:`write_hydrograph` writes it as
CSV with a JSON file saying what each plateau is.

This is a series of peak flows, not a flood: it has no event shape, volume or timing.
Flows are cubic feet per second and are never rounded.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from .aep import match_aep

#: Where each kind of estimate keeps its flow and its limits, first match used.
_FLOW_COLUMNS = {
    "estimate": ("weighted_flow_cfs", "flow_cfs"),
    "lower": ("weighted_lower_cfs", "lower", "lower_5pct"),
    "upper": ("weighted_upper_cfs", "upper", "upper_5pct"),
}


@dataclass(frozen=True)
class Plateau:
    """One held flow. ``last_index`` is the row to read equilibrium results at."""

    label: str
    flow_cfs: float
    first_index: int
    last_index: int


class SteppedHydrograph(NamedTuple):
    """``frame`` has columns ``hours`` and ``flow_cfs``; ``plateaus`` are its holds."""

    frame: pd.DataFrame
    plateaus: List[Plateau]


def _steps(hours: float, dt_hours: float, what: str) -> int:
    steps = hours / dt_hours
    if not math.isfinite(steps) or not math.isclose(steps, round(steps), abs_tol=1e-9):
        raise ValueError(f"{what} of {hours:g} h is not a whole number of {dt_hours:g} h timesteps")
    return round(steps)


def stepped_hydrograph(
    flows: Mapping[str, float],
    *,
    hold_hours: Union[float, Sequence[float]],
    ramp_hours: float = 0.0,
    dt_hours: float = 1.0,
    order: str = "ascending",
) -> SteppedHydrograph:
    """Hold each flow, with a linear ramp to the next.

    The first hold starts at hour 0 and the last ends on the last row, so the series
    spans the holds plus one ramp fewer than there are flows. With no ramp the next flow
    begins one timestep after the last hold ends.

    Parameters
    ----------
    flows : mapping of str to float
        Label to flow, cfs.
    hold_hours : float or sequence of float
        One hold for all, or one per flow, in the order the flows are run.
    ramp_hours : float, default 0.0
    dt_hours : float, default 1.0
    order : {"ascending", "given"}, default "ascending"
        Run the flows from smallest to largest, or as ``flows`` lists them.

    Returns
    -------
    SteppedHydrograph

    Raises
    ------
    ValueError
        No flows; a flow that is negative or not finite; a hold or timestep that is not
        positive; a negative ramp; a hold or ramp that is not a whole number of
        timesteps; as many holds as neither one nor the flows; or an unknown order.
    """
    if order not in ("ascending", "given"):
        raise ValueError(f"order must be 'ascending' or 'given', got {order!r}")
    steps = [(str(label), float(flow)) for label, flow in flows.items()]
    if not steps:
        raise ValueError("no flows")
    for label, flow in steps:
        if not (math.isfinite(flow) and flow >= 0):
            raise ValueError(f"{label}: flow must be finite and >= 0, got {flow}")
    if order == "ascending":
        steps.sort(key=lambda s: s[1])
    if not (math.isfinite(dt_hours) and dt_hours > 0):
        raise ValueError(f"dt_hours must be positive, got {dt_hours}")
    if ramp_hours < 0:
        raise ValueError(f"ramp_hours must be >= 0, got {ramp_hours}")
    holds = [float(h) for h in np.atleast_1d(np.asarray(hold_hours, dtype=float))]
    if len(holds) == 1:
        holds *= len(steps)
    if len(holds) != len(steps):
        raise ValueError(f"{len(holds)} holds for {len(steps)} flows")
    if any(not h > 0 for h in holds):
        raise ValueError(f"holds must be positive, got {holds}")

    ramp = _steps(ramp_hours, dt_hours, "a ramp")
    series: List[float] = []
    plateaus: List[Plateau] = []
    for k, ((label, flow), hold) in enumerate(zip(steps, holds)):
        length = _steps(hold, dt_hours, f"{label}: a hold")
        if k == 0:
            first, last = 0, length
        else:
            before = plateaus[-1]
            series += np.linspace(before.flow_cfs, flow, ramp + 1)[1:-1].tolist()
            last = before.last_index + ramp + length
            first = before.last_index + max(ramp, 1)
        series += [flow] * (last - first + 1)
        plateaus.append(Plateau(label, flow, first, last))
    frame = pd.DataFrame({"hours": np.arange(len(series)) * float(dt_hours), "flow_cfs": series})
    return SteppedHydrograph(frame, plateaus)


def write_hydrograph(
    hydrograph: SteppedHydrograph,
    path: Union[str, Path],
    provenance: Optional[Mapping[str, Any]] = None,
    *,
    overwrite: bool = False,
) -> Tuple[Path, Path]:
    """Write the series as CSV and what it is as JSON beside it.

    Parameters
    ----------
    hydrograph : SteppedHydrograph
    path : path
        The CSV, header ``hours,flow_cfs``; the JSON has the same name with ``.json``.
    provenance : mapping, optional
        Where the flows came from (site, method, AEPs, citation), written as given.
    overwrite : bool, default False

    Returns
    -------
    tuple of Path
        The CSV and the JSON.

    Raises
    ------
    FileExistsError
        Either file exists and ``overwrite`` is False.
    ValueError
        ``path`` ends in ``.json``.
    """
    from . import __version__

    csv = Path(path)
    if csv.suffix.lower() == ".json":
        raise ValueError("path is the CSV's; the JSON is written beside it")
    sidecar = csv.with_suffix(".json")
    if not overwrite:
        for target in (csv, sidecar):
            if target.exists():
                raise FileExistsError(f"{target} exists; pass overwrite=True to replace it")
    record = {
        "flowfreq_version": __version__,
        "units": {"hours": "h", "flow_cfs": "ft3/s"},
        "index": "0-based data row of the CSV; read equilibrium results at last_index",
        "plateaus": [asdict(p) for p in hydrograph.plateaus],
        "provenance": dict(provenance or {}),
    }
    text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    hydrograph.frame.to_csv(csv, index=False, lineterminator="\n")
    sidecar.write_text(text, encoding="utf-8")
    return csv, sidecar


def flows_from_estimate(
    estimate: Any, aeps: Sequence[float], *, limit: str = "estimate"
) -> Dict[str, float]:
    """Flows at the wanted AEPs, labelled ``"1% AEP"``, from any flowfreq flood estimate.

    Parameters
    ----------
    estimate : FrequencyResults, TransposedResults, SiteEstimate or pandas.DataFrame
        A Bulletin 17C fit, a transposed or an ungaged-site estimate, or a table with an
        ``aep`` column such as :func:`~flowfreq.gage_weighting.weight_with_regression`
        returns, whose weighted flow is the one used. A site estimate that was weighted
        with a gage's fit gives its regression: pass ``estimate.weighted`` for the
        weighted flows.
    aeps : sequence of float
    limit : {"estimate", "lower", "upper"}, default "estimate"
        The estimate itself or one of its interval's limits.

    Returns
    -------
    dict of str to float

    Raises
    ------
    ValueError
        An unknown ``limit``, a table without that column, or an AEP the estimate lacks
        or has no number for.
    """
    if limit not in _FLOW_COLUMNS:
        raise ValueError(f"limit must be one of {sorted(_FLOW_COLUMNS)}, got {limit!r}")
    table = estimate if isinstance(estimate, pd.DataFrame) else estimate.quantiles
    columns = [c for c in _FLOW_COLUMNS[limit] if c in table.columns]
    if not columns and limit != "estimate" and hasattr(estimate, "confidence_limits"):
        table = estimate.confidence_limits
        columns = [c for c in _FLOW_COLUMNS[limit] if c in table.columns]
    if not columns or "aep" not in table.columns:
        raise ValueError(f"the estimate has no {limit} flows by AEP")
    by_aep = dict(zip(table["aep"].astype(float), table[columns[0]].astype(float)))
    flows: Dict[str, float] = {}
    for aep in aeps:
        found = match_aep(by_aep, aep)
        if found is None or not math.isfinite(by_aep[found]):
            have = ", ".join(f"{a:g}" for a, q in by_aep.items() if math.isfinite(q))
            raise ValueError(f"the estimate has no {limit} at AEP {aep:g}; it has {have}")
        flows[f"{100 * aep:g}% AEP"] = by_aep[found]
    return flows


__all__ = [
    "Plateau",
    "SteppedHydrograph",
    "flows_from_estimate",
    "stepped_hydrograph",
    "write_hydrograph",
]
