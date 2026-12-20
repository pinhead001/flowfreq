"""
flowfreq.freq_plot - Frequency curve plotting.

Returns matplotlib ``Figure`` objects. Nothing here imports Streamlit; the
module and its main function were named for the app that first consumed them,
which now lives in its own repository.
"""

from __future__ import annotations

import logging
import math
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm

from .core import kfactor_array, log_pearson3_cdf

if TYPE_CHECKING:
    from .bulletin17c import Bulletin17C

logger = logging.getLogger(__name__)

_FONT_SIZE = 12
_ANNOT_FONT_SIZE = 9
_BOX_PADDING = 0.03

# Per-skew-option display style: color, linestyle
_SKEW_STYLE: Dict[str, Tuple[str, str]] = {
    "Station Skew": ("steelblue", "-"),
    "Weighted Skew": ("k", "-"),
    "Regional Skew": ("darkorange", "-"),
}
# Fallback palette when label not in _SKEW_STYLE
_FALLBACK_COLORS = ["steelblue", "k", "darkorange", "forestgreen"]
# Style for overlay curves fitted from a different moment set: dashed purple,
# deliberately unlike anything in _SKEW_STYLE so the two cannot be confused.
_EXTRA_CURVE_COLOR = "mediumorchid"


def _lp3_quantiles(
    mean_log: float,
    std_log: float,
    skew: float,
    aep: np.ndarray,
) -> np.ndarray:
    """Return LP3 flow estimates (cfs) for the given AEP array."""
    K = kfactor_array(skew, aep)
    return 10.0 ** (mean_log + K * std_log)


def _lp3_ci(
    mean_log: float,
    std_log: float,
    skew: float,
    n: int,
    aep: np.ndarray,
    z_alpha: float = 1.6449,  # 90% two-sided (norm.ppf(0.95))
) -> Tuple[np.ndarray, np.ndarray]:
    """Return (lower, upper) 90% confidence bounds for LP3 quantiles."""
    K = kfactor_array(skew, aep)
    log_Q = mean_log + K * std_log
    var_factor = 1 / n + K**2 * (1 + 0.75 * skew**2) / (2 * (n - 1))
    se_log = std_log * np.sqrt(var_factor)
    return 10.0 ** (log_Q - z_alpha * se_log), 10.0 ** (log_Q + z_alpha * se_log)


def hirsch_stedinger_positions(
    ql: np.ndarray,
    qu: np.ndarray,
    tl: np.ndarray,
    alpha: float = 0.0,
) -> np.ndarray:
    """Hirsch-Stedinger plotting positions for a record with perception thresholds.

    A port of peakfq's ``plotposHS`` (``vendor/peakfqr/src/probfun.f``: ``ARRANGE2``,
    ``PPLOT2`` and ``PLPOS``; Hirsch and Stedinger, 1987), which peakfq applies to
    ``siteQT``'s rows (``vendor/peakfqr/R/main.R``, ``plotPosHS``). Each row is an
    observation at the midpoint of ``[ql, qu]`` with lower perception threshold
    ``tl``. Thresholds are grouped; the exceedance probability of each threshold is
    estimated from the counts of observations above and below it, and observations
    are spread inside each band with ``(i - alpha) / (n + 1 - 2 alpha)``. With one
    threshold for every row this is ``i / (n + 1)`` for ``alpha = 0`` (Weibull).

    Parameters
    ----------
    ql, qu, tl : numpy.ndarray
        One row per year in log10, as ``emafitpr`` takes them. A ``qu`` of ``Qmax``
        or more (a greater-than peak) should be replaced by ``ql`` first, as
        ``plotPosHS`` does.
    alpha : float, default 0.0
        Plotting-position parameter; 0 is Weibull, peakfq's default.

    Returns
    -------
    numpy.ndarray
        Exceedance probability of each row, in the order given. A row below its own
        threshold (a censored year) gets the position ``PLPOS`` gives it among the
        censored rows of its threshold.
    """
    ql = np.asarray(ql, dtype=float)
    qu = np.asarray(qu, dtype=float)
    xd = np.asarray(tl, dtype=float)
    x = (ql + qu) / 2.0
    n = len(x)
    if n == 0:
        return np.array([], dtype=float)

    # ARRANGE2: thresholds ascending; detects are rows at or above their threshold.
    ip = np.argsort(xd, kind="stable")
    thresh: List[float] = [float(xd[ip[0]])]
    nbt: List[int] = [0]
    detects: List[float] = []
    for i in ip:
        if xd[i] != thresh[-1]:
            thresh.append(float(xd[i]))
            nbt.append(0)
        if x[i] >= thresh[-1]:
            detects.append(float(x[i]))
        else:
            nbt[-1] += 1
    nt = len(thresh)
    y = np.sort(np.array(detects, dtype=float))
    upper = thresh[1:] + [math.inf]
    nd = [0] * nt
    j = 0
    for value in y:
        while value >= upper[j]:
            j += 1
        nd[j] += 1
    nb = [nbt[0]]
    for i in range(1, nt):
        nb.append(nb[i - 1] + nbt[i] + nd[i - 1])

    # PPLOT2: exceedance probability of each threshold, then positions inside bands.
    pe = [0.0] * (nt + 1)  # pe[i] for threshold i (0-based); pe[nt] = 0
    for i in range(nt - 1, -1, -1):
        # ND(I)/FLOAT(...): the Fortran divides in single precision.
        pd_ = float(np.float32(nd[i]) / np.float32(max(1, nd[i]) + nb[i]))
        pe[i] = pe[i + 1] + (1.0 - pe[i + 1]) * pd_
    pp: List[float] = []
    ppc: List[float] = []
    for i in range(nt):
        for k in range(1, nd[i] + 1):
            ppt = (k - alpha) / (nd[i] + 1.0 - 2.0 * alpha)
            pp.append((1.0 - pe[i]) + (pe[i] - pe[i + 1]) * ppt)
        n_below = nb[0] if i == 0 else nb[i] - nb[i - 1] - nd[i - 1]
        for k in range(1, n_below + 1):
            ppc.append((1.0 - pe[i]) * (k - alpha) / (n_below + 1.0 - 2.0 * alpha))

    # PLPOS: detects take pp in rising order of value, censored rows ppc in rising
    # order of threshold.
    non_exceedance = np.empty(n, dtype=float)
    detected = x >= xd
    for rank, i in enumerate(i for i in np.argsort(x, kind="stable") if detected[i]):
        non_exceedance[i] = pp[rank]
    for rank, i in enumerate(i for i in np.argsort(xd, kind="stable") if not detected[i]):
        non_exceedance[i] = ppc[rank]
    return 1.0 - non_exceedance


def _observed_points(b17c: "Bulletin17C") -> pd.DataFrame:
    """The plotted peaks: ``flow``, exceedance probability ``aep`` and ``historic``.

    Positions are :func:`hirsch_stedinger_positions` of the rows the fit used, before
    low-outlier censoring, as peakfq plots them: ``siteQT``'s rows for an EMA fit
    (native, or the Fortran engine's own arrays), so historic peaks and censored
    years count. Only exact peaks above zero are returned; censored and interval rows
    and zero flows take part in the positions but are not drawn. A Method of Moments
    fit has no such rows, and its peaks get Weibull positions, ``i / (n + 1)``.
    """
    from .bulletin17c import _PERCEPTION_QMAX, _PERCEPTION_QMIN, ExpectedMomentsAlgorithm

    rows: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = None
    arrays = getattr(b17c, "_fortran_arrays", None)
    analyzer = (
        b17c if isinstance(b17c, ExpectedMomentsAlgorithm) else getattr(b17c, "_analyzer", None)
    )
    if getattr(b17c, "_engine", "native") == "fortran" and arrays is not None:
        rows = (arrays.ql, arrays.qu, arrays.tl, arrays.dtype.astype(bool), 10.0**arrays.ql)
    elif isinstance(analyzer, ExpectedMomentsAlgorithm):
        intervals = analyzer._site_rows()  # noqa: SLF001
        ql = np.log10([max(i.lower, _PERCEPTION_QMIN) for i in intervals])
        qu = np.log10([min(max(i.upper, _PERCEPTION_QMIN), _PERCEPTION_QMAX) for i in intervals])
        tl = np.log10([max(i.perception_threshold, _PERCEPTION_QMIN) for i in intervals])
        historic_rows = np.array([i.is_historical for i in intervals], dtype=bool)
        rows = (ql, qu, tl, historic_rows, np.array([i.lower for i in intervals], dtype=float))
    if rows is None:
        flows = np.asarray(b17c._peak_flows, dtype=float)  # noqa: SLF001
        flows = np.sort(flows[np.isfinite(flows) & (flows > 0)])[::-1]
        weibull = np.arange(1, len(flows) + 1) / (len(flows) + 1)
        return pd.DataFrame(
            {"flow": flows, "aep": weibull, "historic": np.zeros(len(flows), dtype=bool)}
        )

    ql, qu, tl, historic, flow = rows
    log_qmax = math.log10(_PERCEPTION_QMAX)
    # plotPosHS: a greater-than peak (upper bound Qmax) plots at its lower bound.
    qu_adj = np.where(qu >= log_qmax, ql, qu)
    aep = hirsch_stedinger_positions(ql, qu_adj, tl)
    exact = (ql == qu) & (ql > math.log10(_PERCEPTION_QMIN))
    order = np.argsort(-ql[exact], kind="stable")
    return pd.DataFrame(
        {
            "flow": flow[exact][order],
            "aep": aep[exact][order],
            "historic": historic[exact][order],
        }
    )


def plot_frequency_curve(
    b17c: "Bulletin17C",
    site_name: Optional[str] = None,
    site_no: Optional[str] = None,
    figsize: Tuple[int, int] = (10, 6),
    skew_curves: Optional[Dict[str, float]] = None,
    yscale: str = "log",
    max_flow_label: Optional[Dict] = None,
    extra_curves: Optional[Dict[str, Tuple[float, float, float, int]]] = None,
) -> plt.Figure:
    """Plot a Bulletin 17C frequency curve suitable for Streamlit display.

    Parameters
    ----------
    b17c : Bulletin17C
        A fitted Bulletin17C instance.
    site_name : str, optional
        Station name for the title.
    site_no : str, optional
        USGS station number for the title.
    figsize : tuple
        Figure size in inches.
    skew_curves : dict[str, float], optional
        Mapping of ``{label: skew_value}`` for each LP3 curve to draw.
        When None or a single entry, one black curve (like the summary
        hydrograph median line) is drawn.  With multiple entries each curve
        gets a distinct color with its own 90% CI band.
        Example: ``{"Station Skew": -0.15, "Weighted Skew": -0.22}``.
    extra_curves : dict[str, tuple[float, float, float, int]], optional
        Additional LP3 parameter sets to overlay, each as
        ``{label: (mean_log, std_log, skew, n)}``. Unlike ``skew_curves``,
        which varies only the skew of the fit already on the axes, these carry
        their own moments -- which is what a second *fit* needs. Use it to show
        the effect of a refit: a PILF-threshold override, or a
        perception-threshold-aware EMA beside the base analysis. Drawn in
        dashed purple with its own 90% band.

    Returns
    -------
    matplotlib.figure.Figure
        The frequency curve figure.
    """
    if b17c.results is None:
        b17c.run_analysis()

    r = b17c.results
    assert r is not None  # run_analysis() populates results
    mean_log = r.mean_log
    std_log = r.std_log
    n_sys = r.n_systematic or r.n_peaks

    # Default: single curve using the skew already selected by EMA/MOM
    if not skew_curves:
        skew_curves = {"Fitted Frequency Curve": r.skew_used}

    multi = len(skew_curves) > 1

    def aep_to_x(p: float) -> float:
        return norm.ppf(1 - p)

    fig, ax = plt.subplots(figsize=figsize)

    # --- Observed peaks (Hirsch-Stedinger plotting positions, as peakfq) ---
    # PILFs (below the low-outlier threshold) and historic peaks get their own markers.
    # n_low_outliers (peakfq's gbnlow) also counts censored gap-year rows, which are
    # not plotted peaks; the peaks the test flagged are n_mgbt_outliers.
    n_flagged = r.n_mgbt_outliers if r.n_mgbt_outliers is not None else r.n_low_outliers
    pilf_threshold = r.low_outlier_threshold if n_flagged > 0 else None

    points = _observed_points(b17c)
    systematic = points[~points["historic"]]
    historic = points[points["historic"]]
    n_obs = len(systematic)
    sorted_flows = np.sort(points["flow"].to_numpy())[::-1]

    is_pilf = np.array(
        [pilf_threshold is not None and f < pilf_threshold for f in systematic["flow"]],
        dtype=bool,
    )
    normal = systematic[~is_pilf]
    pilfs = systematic[is_pilf]
    if len(normal):
        ax.scatter(
            [aep_to_x(p) for p in normal["aep"]],
            normal["flow"],
            c="steelblue",
            s=20,
            alpha=0.5,
            zorder=5,
            label="Observed Annual Peaks",
            edgecolors="navy",
            linewidth=0.5,
        )
    # PILF peaks -> red x markers
    if len(pilfs):
        ax.scatter(
            [aep_to_x(p) for p in pilfs["aep"]],
            pilfs["flow"],
            c="red",
            s=40,
            alpha=0.8,
            zorder=6,
            label="PILF (below MGBT threshold)",
            marker="x",
            linewidths=1.2,
        )
    # Historic peaks -> orange triangles, at positions that count the historic period
    if len(historic):
        ax.scatter(
            [aep_to_x(p) for p in historic["aep"]],
            historic["flow"],
            c="darkorange",
            s=36,
            alpha=0.85,
            zorder=6,
            label="Historic Peaks",
            marker="^",
            edgecolors="saddlebrown",
            linewidth=0.6,
        )

    # --- Max flow label annotation ---
    if max_flow_label:
        max_flow = max_flow_label.get("flow")
        max_year = max_flow_label.get("year")
        max_ri = max_flow_label.get("ri")
        if max_flow is not None and max_year is not None:
            # Convert to Python native types
            max_flow = float(max_flow)
            max_year = int(max_year)
            # At the plotted point with that flow, or rank 1 of the systematic record
            # when the flow is not one of the plotted peaks.
            match = points[np.isclose(points["flow"], max_flow, rtol=1e-6)]
            max_aep = float(match["aep"].min()) if len(match) else 1 / (n_obs + 1)
            max_x = aep_to_x(max_aep)
            # Build label text
            if max_ri is not None:
                max_ri = float(max_ri)
                ri_str = f"{max_ri:,.0f}" if max_ri >= 10 else f"{max_ri:.1f}"
                label_text = f"{max_flow:,.0f} cfs ({max_year})\n≈ {ri_str}-yr"
            else:
                label_text = f"{max_flow:,.0f} cfs ({max_year})"
            ax.annotate(
                label_text,
                xy=(max_x, max_flow),
                xytext=(-15, 0),
                textcoords="offset points",
                fontsize=_ANNOT_FONT_SIZE,
                ha="right",
                va="center",
                bbox=dict(
                    boxstyle="round,pad=0.2", facecolor="white", edgecolor="lightgray", alpha=0.9
                ),
                arrowprops=dict(arrowstyle="-", color="gray", alpha=0.7),
            )

    # --- LP3 curves (one per skew option) ---
    # Evenly spaced on the probability axis, and no more than the 100 AEPs one
    # emafitpr call takes (emafit.f's nn), for a fit made with engine="fortran".
    aep_fine = norm.sf(np.linspace(norm.isf(0.999), norm.isf(0.001), 99))
    aep_ci = np.array(
        [0.999, 0.995, 0.99, 0.95, 0.90, 0.80, 0.50, 0.20, 0.10, 0.04, 0.02, 0.01, 0.005, 0.002]
    )
    x_curve = [aep_to_x(p) for p in aep_fine]
    x_cl = [aep_to_x(p) for p in aep_ci]

    fallback_idx = 0
    for label, skew_val in skew_curves.items():
        # Map bare skew-option key → "Fitted Frequency Curve (Skew Type)" label
        if label in _SKEW_STYLE:
            color, ls = _SKEW_STYLE[label]
            curve_label = f"Fitted Frequency Curve ({label})"
        elif multi:
            color = _FALLBACK_COLORS[fallback_idx % len(_FALLBACK_COLORS)]
            ls = "-"
            fallback_idx += 1
            curve_label = label
        else:
            color, ls = "k", "-"
            curve_label = label  # keep whatever was passed for single-curve

        # Single curve always black
        if not multi:
            color, ls = "k", "-"

        if math.isclose(skew_val, r.skew_used, rel_tol=0.0, abs_tol=1e-12):
            # The fitted curve: the fit's own quantiles (a Method of Moments fit's
            # conditional probability adjustment included) and its own limits (EMA's
            # asymmetric ones, or the Fortran engine's).
            Q_curve = b17c.compute_quantiles(aep_fine)["flow_cfs"].to_numpy()
            limits = b17c.compute_confidence_limits(aep_ci)
            lower = limits["lower_5pct"].to_numpy()
            upper = limits["upper_5pct"].to_numpy()
        else:
            # Another skew on the fit's mean and standard deviation: no fit has it, so
            # its band is the textbook approximation.
            Q_curve = _lp3_quantiles(mean_log, std_log, skew_val, aep_fine)
            lower, upper = _lp3_ci(mean_log, std_log, skew_val, n_sys, aep_ci)
        ax.plot(
            x_curve, Q_curve, color=color, linestyle=ls, linewidth=1, label=curve_label, zorder=4
        )

        ax.fill_between(x_cl, lower, upper, alpha=0.12, color=color)
        ax.plot(x_cl, lower, color=color, linestyle="--", linewidth=0.7, alpha=0.55)
        ax.plot(x_cl, upper, color=color, linestyle="--", linewidth=0.7, alpha=0.55)

    # --- Overlay curves from an independent fit (own mean/std, not just skew) ---
    for label, (ec_mean, ec_std, ec_skew, ec_n) in (extra_curves or {}).items():
        ax.plot(
            x_curve,
            _lp3_quantiles(ec_mean, ec_std, ec_skew, aep_fine),
            color=_EXTRA_CURVE_COLOR,
            linestyle="--",
            linewidth=1.5,
            label=label,
            zorder=4,
        )
        lower_ec, upper_ec = _lp3_ci(ec_mean, ec_std, ec_skew, ec_n, aep_ci)
        ax.fill_between(x_cl, lower_ec, upper_ec, alpha=0.10, color=_EXTRA_CURVE_COLOR)
        ax.plot(x_cl, lower_ec, color=_EXTRA_CURVE_COLOR, linestyle=":", linewidth=0.7, alpha=0.55)
        ax.plot(x_cl, upper_ec, color=_EXTRA_CURVE_COLOR, linestyle=":", linewidth=0.7, alpha=0.55)

    # --- Low outlier threshold ---
    if r.low_outlier_threshold > 0 and n_flagged > 0:
        ax.axhline(
            r.low_outlier_threshold,
            color="red",
            linestyle="--",
            alpha=0.7,
            label=f"MGBT Threshold ({n_flagged} PILF)",
        )

    # --- Axes ---
    ax.set_yscale(yscale)
    ax.set_ylabel("Discharge (cfs)", fontsize=_FONT_SIZE)
    ax.set_xlabel("Annual Exceedance Probability", fontsize=_FONT_SIZE)

    # Y-axis ticks: powers of 10, comma-formatted (matches hydrograph plots)
    min_flow = sorted_flows[-1] if n_obs else 1.0
    max_flow = sorted_flows[0] if n_obs else 1e6
    if yscale == "log" and min_flow > 0:
        min_exp = math.floor(math.log10(min_flow))
        max_exp = math.ceil(math.log10(max_flow))
        yticks = [10**i for i in range(min_exp, max_exp + 1)]
        ax.set_yticks(yticks)
        ax.set_yticklabels([f"{int(t):,}" for t in yticks])

    # X-axis probability ticks
    prob_ticks = [0.999, 0.99, 0.95, 0.90, 0.80, 0.50, 0.20, 0.10, 0.04, 0.02, 0.01, 0.005, 0.002]
    x_ticks = [aep_to_x(p) for p in prob_ticks]
    ax.set_xticks(x_ticks)
    tick_labels = []
    for p in prob_ticks:
        pct = p * 100
        tick_labels.append(f"{pct:g}%" if pct >= 1 else f"{pct:.1f}%")
    ax.set_xticklabels(tick_labels, fontsize=_ANNOT_FONT_SIZE, rotation=45, ha="right")
    ax.set_xlim(aep_to_x(0.999), aep_to_x(0.002))

    # --- Secondary axis: return periods ---
    ax2 = ax.twiny()
    ax2.set_xlim(ax.get_xlim())
    rp_ticks = [1.5, 2, 5, 10, 25, 50, 100, 200, 500]
    rp_x = [aep_to_x(1 / rp) for rp in rp_ticks]
    ax2.set_xticks(rp_x)
    ax2.set_xticklabels(
        [str(int(rp)) if rp == int(rp) else str(rp) for rp in rp_ticks],
        fontsize=_ANNOT_FONT_SIZE,
    )
    ax2.set_xlabel("Return Period (years)", fontsize=_FONT_SIZE)

    # --- Title ---
    if site_name and site_no:
        title = f"Flood Frequency Curve\nUSGS {site_no} - {site_name}"
    elif site_no:
        title = f"Flood Frequency Curve - USGS {site_no}"
    else:
        title = "Flood Frequency Curve (Bulletin 17C)"
    ax.set_title(title, fontsize=_FONT_SIZE, fontweight="bold", pad=35, parse_math=False)

    # --- LP3 parameters annotation (top-left, matches hydrograph style) ---
    skew_lines = "\n".join(
        f"\u03b3 {lbl.replace(' Skew', '').lower():<8} = {val:.3f}"
        for lbl, val in skew_curves.items()
    )
    n_line = f"n = {n_obs}" + (f" + {len(historic)} historic" if len(historic) else "")
    stats_text = (
        f"{n_line}\n"
        f"\u03bc(log Q) = {mean_log:.4f}\n"
        f"\u03c3(log Q) = {std_log:.4f}\n"
        f"{skew_lines}"
    )
    if n_flagged > 0:
        stats_text += f"\n{n_flagged} peak(s) below PILF threshold"
    if r.n_zeros > 0:
        stats_text += f"\n{r.n_zeros} zero flow(s) not displayed"
    ax.annotate(
        stats_text,
        xy=(_BOX_PADDING, 1 - _BOX_PADDING),
        xycoords="axes fraction",
        fontsize=_ANNOT_FONT_SIZE,
        ha="left",
        va="top",
        family="monospace",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="lightgray", alpha=1.0),
    )

    for text in ax.legend(loc="lower left", fontsize=_ANNOT_FONT_SIZE).get_texts():
        text.set_parse_math(False)  # curve labels are drawn as written
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()

    return fig


_THRESHOLD_COLORS = ["darkorange", "forestgreen", "purple", "crimson", "teal"]


def plot_peak_flows_with_thresholds(
    peak_df: pd.DataFrame,
    site_name: Optional[str] = None,
    site_no: Optional[str] = None,
    thresholds: Optional[List[dict]] = None,
    figsize: Tuple[int, int] = (12, 5),
    ffa_year_range: Optional[Tuple[int, int]] = None,
    mgbt_threshold: Optional[float] = None,
    mgbt_threshold_source: Optional[str] = None,
    lp3_params: Optional[Tuple[float, float, float]] = None,
    return_periods: Tuple[float, ...] = (2, 5, 10, 25, 50, 100),
    annotate_max_peak: bool = True,
    yscale: str = "log",
) -> plt.Figure:
    """Plot annual peak flows as a bar chart with optional perception threshold lines.

    Parameters
    ----------
    peak_df : pd.DataFrame
        DataFrame with columns ``water_year`` and ``peak_flow_cfs``.
    site_name : str, optional
        Station name for the title.
    site_no : str, optional
        USGS station number for the title.
    thresholds : list of dict, optional
        Each dict has keys ``start_year`` (int), ``end_year`` (int),
        ``lower_cfs`` (float, default 0), ``upper_cfs`` (float, default inf).
        Lower bound drawn as dashed line; upper bound drawn as dashed line or
        labelled at top of axis when upper_cfs is inf.
    figsize : tuple
        Figure size in inches.
    ffa_year_range : tuple of (int, int), optional
        ``(start_year, end_year)`` of the peak-flow record used in the FFA.
        Years outside this range are drawn as hollow outline bars so the user
        can see which peaks were excluded from the analysis.
    mgbt_threshold : float, optional
        Low outlier (PILF) cut in cfs, from MGBT or a user override. When
        provided, drawn as a solid red horizontal line across the full
        record, and peaks below it are drawn as hollow outline bars -- the
        third feature the app's ``plot_peak_timeseries`` carried that this
        function previously did not (TODO.md), so an applied override is
        visible on the record and not only in the parameter table.
    mgbt_threshold_source : str, optional
        Where ``mgbt_threshold`` came from, for the line's legend label
        (e.g. ``"override"``). Defaults to labelling it ``"MGBT"``.
    lp3_params : tuple of (mean_log, std_log, skew), optional
        The fitted LP3 moments, e.g. ``(r.mean_log, r.std_log, r.skew_used)``
        from a :class:`~flowfreq.core.FrequencyResults`. When given, draws a
        reference line at the flow for each entry in ``return_periods`` and,
        when ``annotate_max_peak`` is True, labels the largest peak in
        ``peak_df`` with its approximate recurrence interval under this fit.
        These are the two features the app's ``plot_peak_timeseries`` carried
        that this function previously did not (TODO.md).
    return_periods : tuple of float, optional
        Return periods (years) to draw reference lines for, used only when
        ``lp3_params`` is given. Default ``(2, 5, 10, 25, 50, 100)``.
    annotate_max_peak : bool, optional
        When True (default) and ``lp3_params`` is given, annotate the largest
        peak in the record with its estimated recurrence interval, read off
        the LP3 CDF at that flow.
    yscale : str, optional
        ``"log"`` (default) or ``"linear"``.

    Returns
    -------
    matplotlib.figure.Figure
    """
    fig, ax = plt.subplots(figsize=figsize)

    years = peak_df["water_year"].to_numpy().astype(int)
    flows = peak_df["peak_flow_cfs"].to_numpy().astype(float)

    # Determine which years are inside the FFA analysis range
    ffa_start: Optional[int]
    ffa_end: Optional[int]
    if ffa_year_range is not None:
        ffa_start, ffa_end = ffa_year_range
        in_range = (years >= ffa_start) & (years <= ffa_end)
        has_excluded = bool((~in_range).any())
    else:
        in_range = np.ones(len(years), dtype=bool)
        ffa_start = ffa_end = None
        has_excluded = False

    # Peaks below the PILF/MGBT cut are censored out of the fit -- drawing
    # them hollow, like an excluded year, is what makes the cut visible on
    # the record rather than only in the parameter table.
    if mgbt_threshold is not None and mgbt_threshold > 0:
        censored = flows < mgbt_threshold
        has_censored = bool(censored.any())
    else:
        censored = np.zeros(len(flows), dtype=bool)
        has_censored = False

    hollow = ~in_range | censored

    # Bar chart -- years outside the FFA range and/or PILF-censored peaks
    # drawn as hollow outline bars.
    if has_excluded or has_censored:
        ax.bar(
            years[~hollow],
            flows[~hollow],
            color="steelblue",
            alpha=0.75,
            width=0.8,
            label="Annual Peak Flow (in analysis)" if has_excluded else "Annual Peak Flow",
        )
        if has_excluded and has_censored:
            hollow_label = "Excluded from FFA / low outlier"
        elif has_censored:
            hollow_label = f"Low outlier, censored ({int(censored.sum())})"
        else:
            hollow_label = "Excluded from FFA"
        ax.bar(
            years[hollow],
            flows[hollow],
            facecolor="none",
            edgecolor="steelblue",
            linewidth=0.8,
            alpha=0.7,
            width=0.8,
            label=hollow_label,
        )
    else:
        ax.bar(years, flows, color="steelblue", alpha=0.75, width=0.8, label="Annual Peak Flow")

    # MGBT threshold line (solid red, full record width)
    if mgbt_threshold is not None and mgbt_threshold > 0:
        ax.axhline(
            mgbt_threshold,
            color="red",
            linestyle="-",
            linewidth=1.2,
            alpha=0.8,
            label=f"PILF threshold: {mgbt_threshold:,.0f} cfs ({mgbt_threshold_source or 'MGBT'})",
            zorder=5,
        )

    # Perception threshold lines (lower and/or upper per period)
    if thresholds:
        ax_ylim_top = ax.get_ylim()[1] if ax.get_yscale() == "linear" else None

        for i, thr in enumerate(thresholds):
            start = int(thr.get("start_year", years.min()))
            end = int(thr.get("end_year", years.max()))
            lo = float(thr.get("lower_cfs", thr.get("threshold_cfs", 0)))
            hi_raw = thr.get("upper_cfs", thr.get("threshold_cfs", None))
            hi = float("inf") if hi_raw in (None, float("inf"), "inf", "") else float(hi_raw)

            color = _THRESHOLD_COLORS[i % len(_THRESHOLD_COLORS)]
            ax.axvspan(start - 0.5, end + 0.5, alpha=0.07, color=color)

            # Lower threshold line
            if lo > 0:
                lo_label = f"T\u2081\u208b: {lo:,.0f} cfs ({start}\u2013{end})"
                ax.hlines(
                    lo,
                    start - 0.5,
                    end + 0.5,
                    colors=color,
                    linestyles="--",
                    linewidth=1.5,
                    label=lo_label,
                    zorder=5,
                )

            # Upper threshold line
            if not np.isinf(hi) and hi > 0:
                hi_label = f"T\u2081\u207a: {hi:,.0f} cfs ({start}\u2013{end})"
                ax.hlines(
                    hi,
                    start - 0.5,
                    end + 0.5,
                    colors=color,
                    linestyles=":",
                    linewidth=1.5,
                    label=hi_label,
                    zorder=5,
                )
            elif np.isinf(hi):
                # Mark "T_upper = ∞" as text at top of the span
                ax.annotate(
                    f"T\u1d64\u209a\u209a\u2091\u1d63 = \u221e",
                    xy=(start + (end - start) / 2, 1.0),
                    xycoords=("data", "axes fraction"),
                    fontsize=7,
                    ha="center",
                    va="bottom",
                    color=color,
                )

    # --- Return-period reference lines + max-peak recurrence annotation ---
    if lp3_params is not None:
        mean_log, std_log, skew = lp3_params
        rp_arr = np.array(sorted(set(float(rp) for rp in return_periods)))
        rp_flows = _lp3_quantiles(mean_log, std_log, skew, 1.0 / rp_arr)

        for i, (rp, flow) in enumerate(zip(rp_arr, rp_flows)):
            # Only the first line gets a label, so the whole family collapses
            # to one legend entry instead of one per return period.
            ax.axhline(
                flow,
                color="dimgray",
                linestyle=":",
                linewidth=1.0,
                alpha=0.6,
                zorder=2,
                label="Return Period (LP3 fit)" if i == 0 else None,
            )
            rp_label = f"{rp:g}-yr"
            ax.annotate(
                rp_label,
                xy=(1.0, flow),
                xycoords=("axes fraction", "data"),
                xytext=(4, 0),
                textcoords="offset points",
                fontsize=7,
                color="dimgray",
                ha="left",
                va="center",
                annotation_clip=False,
            )

        if annotate_max_peak and len(flows) > 0:
            max_idx = int(np.argmax(flows))
            max_flow = float(flows[max_idx])
            max_year = int(years[max_idx])
            if max_flow > 0:
                aep_at_max = 1.0 - log_pearson3_cdf(max_flow, mean_log, std_log, skew)
                # An AEP near (or, at the CDF's saturation, exactly) zero makes
                # 1/aep either a meaningless multi-billion-year figure or an
                # outright division by zero. Report a bound past the largest
                # tabulated return period instead, in both cases.
                ri = 1.0 / aep_at_max if aep_at_max > 0 else float("inf")
                if ri > 10 * rp_arr[-1]:
                    ri_line = f"> {rp_arr[-1]:g}-yr"
                else:
                    ri_str = f"{ri:,.0f}" if ri >= 10 else f"{ri:.1f}"
                    ri_line = f"≈ {ri_str}-yr"
                ax.annotate(
                    f"{max_flow:,.0f} cfs ({max_year})\n{ri_line}",
                    xy=(max_year, max_flow),
                    xytext=(0, 12),
                    textcoords="offset points",
                    fontsize=_ANNOT_FONT_SIZE,
                    ha="center",
                    va="bottom",
                    bbox=dict(
                        boxstyle="round,pad=0.2",
                        facecolor="white",
                        edgecolor="lightgray",
                        alpha=0.9,
                    ),
                    arrowprops=dict(arrowstyle="-", color="gray", alpha=0.7),
                    zorder=6,
                )

    ax.set_yscale(yscale)
    ax.set_xlabel("Water Year", fontsize=_FONT_SIZE)
    ax.set_ylabel("Peak Flow (cfs)", fontsize=_FONT_SIZE)

    # Y-axis: powers of 10, comma-formatted (matches hydrograph style). Only
    # meaningful on a log axis -- linear gets matplotlib's own default ticks.
    valid_flows = flows[flows > 0]
    if yscale == "log" and len(valid_flows) > 0:
        min_exp = math.floor(math.log10(valid_flows.min()))
        max_exp = math.ceil(math.log10(valid_flows.max()))
        yticks = [10**i for i in range(min_exp, max_exp + 1)]
        ax.set_yticks(yticks)
        ax.set_yticklabels([f"{int(t):,}" for t in yticks])

    # Title
    if site_name and site_no:
        title = f"Annual Peak Flows\nUSGS {site_no} - {site_name}"
    elif site_no:
        title = f"Annual Peak Flows - USGS {site_no}"
    else:
        title = "Annual Peak Flows"
    ax.set_title(title, fontsize=_FONT_SIZE, fontweight="bold", parse_math=False)

    # Record summary annotation (top-left, matches hydrograph style)
    n_years = len(years)
    if has_excluded:
        n_in = int(in_range.sum())
        stats_text = f"n = {n_years} total peaks\n" f"{n_in} in analysis ({ffa_start}–{ffa_end})"
    else:
        year_range = f"{years.min()}–{years.max()}" if n_years > 0 else ""
        stats_text = f"n = {n_years} years\n{year_range}"
    ax.annotate(
        stats_text,
        xy=(_BOX_PADDING, 1 - _BOX_PADDING),
        xycoords="axes fraction",
        fontsize=_ANNOT_FONT_SIZE,
        ha="left",
        va="top",
        family="monospace",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="lightgray", alpha=1.0),
    )

    has_valid_thresholds = thresholds and any(
        float(t.get("lower_cfs", t.get("threshold_cfs", 0)) or 0) > 0
        or (
            t.get("upper_cfs") not in (None, "", "inf")
            and not np.isinf(float(t.get("upper_cfs", float("inf"))))
        )
        for t in thresholds
    )
    if has_valid_thresholds or mgbt_threshold or has_excluded or lp3_params is not None:
        for text in ax.legend(loc="upper right", fontsize=_ANNOT_FONT_SIZE).get_texts():
            text.set_parse_math(False)

    ax.grid(True, which="both", alpha=0.3, axis="y")
    fig.tight_layout()

    return fig


#: Former name of :func:`plot_frequency_curve`, kept so the split-out app and
#: any other existing caller keep working across the rename. The "streamlit"
#: suffix was always a misnomer -- this module imports matplotlib and returns a
#: Figure -- and it became actively misleading once the app moved out. Prefer
#: the new name; this alias can go once no pinned consumer uses it.
plot_frequency_curve_streamlit = plot_frequency_curve


def plot_annual_peaks(
    peaks: pd.DataFrame,
    site_name: Optional[str] = None,
    site_no: Optional[str] = None,
    save_path: Optional[str] = None,
) -> plt.Figure:
    """Bar chart of annual peak flows, with the mean and the largest peak noted.

    Parameters
    ----------
    peaks : pd.DataFrame
        Annual peaks with columns ``water_year`` and ``peak_flow_cfs``, as
        :attr:`flowfreq.USGSgage.peak_data` holds them.
    site_name, site_no : str, optional
        Named in the title when both are given (``None`` or empty leaves them out).
    save_path : str, optional
        Write the figure here (300 dpi).

    Returns
    -------
    matplotlib.figure.Figure

    Raises
    ------
    ValueError
        When ``peaks`` has no finite peak flow.
    """
    flows = peaks["peak_flow_cfs"].to_numpy(dtype=float)
    if not np.isfinite(flows).any():
        raise ValueError("no finite annual peak flow to plot")
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.bar(peaks["water_year"], flows, color="steelblue", edgecolor="darkblue", linewidth=0.5)
    ax.set_xlabel("Water Year", fontsize=11)
    ax.set_ylabel("Peak Discharge (cfs)", fontsize=11)
    title = "Annual Peak Streamflow"
    if site_name and site_no:
        title = f"Annual Peak Streamflow\nUSGS {site_no} - {site_name}"
    ax.set_title(title, fontsize=12, fontweight="bold", parse_math=False)
    ax.grid(True, axis="y", alpha=0.3)
    largest = int(np.nanargmax(flows))
    max_year = int(peaks["water_year"].to_numpy()[largest])
    ax.annotate(
        f"Mean: {np.nanmean(flows):,.0f} cfs\nMax: {flows[largest]:,.0f} cfs (WY {max_year})",
        xy=(0.02, 0.98),
        xycoords="axes fraction",
        fontsize=9,
        ha="left",
        va="top",
        bbox=dict(boxstyle="round", facecolor="white", alpha=0.8),
    )
    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
    return fig
