"""
flowfreq.bulletin17c - Bulletin 17C Flood Frequency Analysis

Implements both Method of Moments (MOM) and Expected Moments Algorithm (EMA).
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from functools import cached_property, lru_cache
from typing import (
    TYPE_CHECKING,
    Callable,
    ClassVar,
    Dict,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
    Union,
    cast,
)

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from scipy.integrate import quad as _quad
from scipy.special import gammaln, ndtri

from .core import (
    MAX_ABS_SKEW,
    AnalysisMethod,
    EMAParameters,
    FlowInterval,
    FrequencyResults,
    PerceptionBound,
    grubbs_beck_critical_value,
    kfactor,
    kfactor_array,
    kfactor_skew_derivative,
    log_pearson3_cdf,
    log_pearson3_pdf,
    normalize_interval_peaks,
    perception_bounds,
)

# MGBT's integrand (``_mgbt_pvalue._fggb``) is evaluated ~360 times per
# p-value and ~8000 times per analysis. The public ``stats.<dist>.ppf/pdf/cdf``
# wrappers spend most of each call on argument broadcasting and validation
# (``argsreduce``) around a one-element special-function call. These are the
# distributions' own ``_ppf``/``_pdf``/``_cdf`` hooks -- exactly what the
# wrappers dispatch to once the arguments are known valid, which the
# integrand already guarantees (0 < p < 1, shape parameters > 0) -- with loc
# 0 and scale 1. They are called on one-element arrays, as the wrappers call
# them, because numpy's array and scalar paths for exp() can differ in the
# last ulp; that way the p-value is bit-for-bit the same as before.
_beta_ppf = stats.beta._ppf
_norm_ppf = stats.norm._ppf
_norm_pdf = stats.norm._pdf
_norm_cdf = stats.norm._cdf


class _ExpectedSums(NamedTuple):
    """Non-central sums from one EMA pass, split the way the Fortran splits them.

    ``moms_p3`` (``vendor/peakfqr/src/emafit.f``, line 1344) applies the
    bias-correction factors c2 and c3 to the exactly-observed peaks only;
    censored intervals contribute their expected central moments uncorrected.
    Summing everything first and correcting once applies a small-sample
    correction to information that is not there.

    Attributes
    ----------
    n : int
        Total number of intervals.
    n_exact : int
        Intervals with an exactly known peak.
    exact : tuple of float
        Sums of x, x**2, x**3 over the exact peaks.
    censored : tuple of float
        Sums of E[X], E[X**2], E[X**3] over the censored intervals.
    """

    n: int
    n_exact: int
    exact: Tuple[float, float, float]
    censored: Tuple[float, float, float]

    @property
    def total(self) -> Tuple[float, float, float]:
        """Non-central sums over every interval."""
        e1, e2, e3 = self.exact
        c1, c2, c3 = self.censored
        return (e1 + c1, e2 + c2, e3 + c3)

    def central(self, mean: float) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """Second and third central sums, as ``(exact, censored)`` pairs.

        The censored half expands E[(X - m)**j] from the non-central moments,
        which is the ``choose(j,k)`` loop in ``moms_p3``.
        """
        e1, e2, e3 = self.exact
        c1, c2, c3 = self.censored
        n_c = self.n - self.n_exact
        se2 = e2 - 2 * mean * e1 + self.n_exact * mean**2
        se3 = e3 - 3 * mean * e2 + 3 * mean**2 * e1 - self.n_exact * mean**3
        sc2 = c2 - 2 * mean * c1 + n_c * mean**2
        sc3 = c3 - 3 * mean * c2 + 3 * mean**2 * c1 - n_c * mean**3
        return (se2, se3), (sc2, sc3)


if TYPE_CHECKING:  # pragma: no cover - annotations only
    # Annotations only, and deliberately so: a runtime import here would make
    # every `import flowfreq.bulletin17c` pull in the validation subsystem,
    # which flowfreq/__init__ leaves opt-in. validate() imports what it needs
    # lazily at call time.
    #
    # The cost is real and worth naming: typing.get_type_hints(Bulletin17C
    # .validate) raises NameError, and importing flowfreq.validation first does
    # NOT fix it -- get_type_hints resolves against the *defining module's*
    # globals, where a TYPE_CHECKING name never appears. Callers needing those
    # hints must pass localns themselves. The pandas annotations elsewhere in
    # this package resolve unaided because pandas is a hard dependency imported
    # at module level; that option was rejected here only because it would
    # invert the package's layering.
    from .fortran_engine import EmafitArrays
    from .validation.comparisons import ComparisonResult
    from .validation.reference import ReferenceResult


logger = logging.getLogger(__name__)

# emafit.f:763 -- the Halloween determinant ratio applies only above this
# at-site skew magnitude; below it the Fortran sets Wd = 1 outright.
_HWN_SKEW_FLOOR = 0.04

# peakfqr's sentinels for "no perception restriction" -- see
# ExpectedMomentsAlgorithm._perception_threshold_groups.
_PERCEPTION_QMIN = 1e-20
_PERCEPTION_QMAX = 1e20

#: ``emafit.f``'s ``gbtmin`` (``data gbtmin/-6.d0/``, in log10): the lower bound
#: ``gbtest`` gives every interval it censors below the low-outlier cutoff. Not 0:
#: with a strongly negative skew the P3 lower tail below 1e-6 cfs carries real
#: mass, and treating the interval as unbounded moved WY/MT 06329570's
#: quantiles 4.6% off peakfq.
_GBTMIN = 1e-6

#: ``emafit.f``'s ``skewmin`` (line 626): at or below this |skew| the Fortran
#: interpolates the confidence bounds between var_emab at -skewmin and +skewmin
#: (section 4.2) instead of evaluating them at the skew itself.
_CI_SKEWMIN = 0.06324555

#: ``p3est_ema`` (emafit.f:1278) starts averaging iterates past this many, to
#: break a 2- or 3-cycle.
_P3EST_CYCLE_ITER = 10000


def _b17b_skew_mse(n: int, skew: float) -> float:
    """Bulletin 17B empirical MSE of at-site skew.

    Direct translation of ``mseg`` (``emafit.f``, line 1739). peakfq's default
    at-site option is ADJE, which multiplies this by a censoring bias
    adjustment computed from ``var_mom``; that adjustment is not implemented
    here, so on a censored record this underestimates the MSE. See TODO.md P3.

    Measured against the ``mseg_all_sub`` oracle in
    ``tests/fortran_parity/test_fortran_oracles.py``: up to n = 150 and with
    nothing censored this is exact -- the bias adjustment is 1 there, so
    ``mseg_all`` reduces to this formula. Above n = 150 it is not the whole
    of ``mseg_all``: the Fortran evaluates ``mseg()`` at ``min(n, 150)`` and
    multiplies by a bias adjustment whose reference record is also
    ``min(n, 150)`` years, which partially undoes the cap. At n = 200 this
    alone is 31% high (0.0479 against 0.0365); ``_var_emab._mseg_all`` and
    ``ExpectedMomentsAlgorithm._adje_skew_mse`` apply the adjustment and match.

    Parameters
    ----------
    n : int
        Record length. Capped at 150, as ``mseg_all`` caps it -- see the note
        above on why the cap alone is not the whole of ``mseg_all``.
    skew : float
        At-site skew coefficient.

    Returns
    -------
    float
        Mean-square error of the at-site skew estimate.
    """
    return _mseg(min(n, 150), skew)


def _mseg(n: int, skew: float) -> float:
    """``emafit.f`` ``mseg`` (line 1739) exactly: Bulletin 17B's skew MSE, uncapped.

    ``mseg_all``'s 'B17B' branch calls this at the full record length; only
    the 'ADJE' branch caps n at 150 (:func:`_b17b_skew_mse`).
    """
    g = abs(skew)
    a = -0.33 + 0.08 * g if g <= 0.9 else -0.52 + 0.30 * g
    b = 0.94 - 0.26 * g if g <= 1.5 else 0.55
    return float(10.0 ** (a - b * np.log10(n / 10.0)))


def _require_whole_years(years: np.ndarray) -> None:
    """Refuse NaN, infinite or fractional water years.

    A NaN year once sent the record-extent arithmetic into an allocation that grew until
    the process was stopped.
    """
    numeric = np.asarray(years, dtype=float)
    ok = np.isfinite(numeric)
    ok[ok] = numeric[ok] == np.round(numeric[ok])
    if not np.all(ok):
        raise ValueError(f"water_years must be whole numbers, got {numeric[~ok][:5].tolist()}")


def _emafit_monotone_step(values: np.ndarray, aep: np.ndarray) -> np.ndarray:
    """``emafit.f:485-491``: keep confidence limits from reversing toward either tail.

    ``emafitpr`` ends with this step (its comment: "correction to adjust for small
    sample sizes"). On the AEPs sorted as it has them, falling (non-exceedance
    probability rising), and 1-based index ``i`` of ``nq``, it works outward from the
    middle: for ``i`` from ``(nq-1)/2`` down to 1 a limit becomes the smaller of itself
    and the next one, and for ``i`` from ``(nq+3)/2`` up to ``nq`` the larger of itself
    and the previous one. Repeated AEPs count once, as ``emafitpr`` gets them once
    (``ReferenceResult.from_emafit`` passes ``np.unique`` of the list).

    Parameters
    ----------
    values : numpy.ndarray
        One limit per AEP, in any order (log10 or cfs: the step only compares them).
    aep : numpy.ndarray
        The AEPs, in the same order as *values*.

    Returns
    -------
    numpy.ndarray
        The limits after the step, in the order given. A NaN is left where it is and
        does not spread to its neighbours.
    """
    values = np.asarray(values, dtype=float)
    aep = np.asarray(aep, dtype=float)
    _, first, inverse = np.unique(aep, return_index=True, return_inverse=True)
    x = values[first][::-1].copy()  # AEP falling, as emafitpr has them
    nq = len(x)

    def pick(func: Callable[[float, float], float], a: float, b: float) -> float:
        return func(a, b) if np.isfinite(a) and np.isfinite(b) else a

    for i in range((nq - 1) // 2, 0, -1):  # 1-based i, as the Fortran
        x[i - 1] = pick(min, x[i - 1], x[i])
    for i in range((nq + 3) // 2, nq + 1):
        x[i - 1] = pick(max, x[i - 1], x[i - 2])
    return np.asarray(x[::-1][inverse.reshape(-1)], dtype=float)


def _require_regional_skew_pair(
    regional_skew: Optional[float],
    regional_skew_mse: Optional[float],
    *,
    generalized_ok: bool,
) -> None:
    """Refuse a regional skew the fit would misread.

    Refused: half of the pair (a skew without an MSE was silently ignored, and an MSE
    without a skew narrowed the confidence limits); a NaN or infinite skew; a NaN MSE;
    and an MSE of zero, which ``emafitpr`` cannot take (it stops the process with
    ``ERROR STOP`` in ``CHOL33``). A negative MSE is ``emafitpr``'s generalized-skew
    encoding (the skew used as is, with MSE ``-value``), which only the Fortran engine
    has; it is refused unless *generalized_ok*. An MSE above 1e10 is its station-only
    encoding and is accepted.
    """
    if (regional_skew is None) != (regional_skew_mse is None):
        raise ValueError(
            "regional_skew and regional_skew_mse go together: got regional_skew="
            f"{regional_skew} and regional_skew_mse={regional_skew_mse}. Give both to "
            "weight a regional skew, or neither for the station skew alone."
        )
    if regional_skew is None or regional_skew_mse is None:
        return
    if not np.isfinite(float(regional_skew)):
        raise ValueError(f"regional_skew must be a finite number, got {regional_skew}")
    mse = float(regional_skew_mse)
    if np.isnan(mse):
        raise ValueError("regional_skew_mse is NaN")
    if mse == 0.0:
        raise ValueError(
            "regional_skew_mse must be positive, got 0: a regional skew with no error "
            "cannot be weighted, and peakfq's emafitpr stops the process on it"
        )
    if mse < 0.0 and not generalized_ok:
        raise ValueError(
            f"regional_skew_mse of {mse} is emafitpr's generalized-skew encoding (the skew "
            f"used unweighted, MSE {-mse}); only engine='fortran' has that path. Pass a "
            "positive MSE to weight the regional skew."
        )


def _require_one_nonnegative_peak_per_year(
    peak_flows: np.ndarray,
    water_years: Optional[np.ndarray] = None,
    historical_peaks: Optional[Sequence[Tuple[int, float]]] = None,
) -> None:
    """Refuse negative flows and a water year given more than one peak.

    The native engine used to fit a repeated year twice (the Fortran engine refuses
    it) and drop a negative flow without a word; peakfq's ``siteQT`` stops on both
    (``vendor/peakfqr/R/readInputs.R``: "Duplicated water year", "Negative
    discharge"). Messages name the years, or the positions when there are none.
    A NaN flow is a missing year and is not checked here.
    """
    flows = np.asarray(peak_flows, dtype=float)
    years: Optional[np.ndarray] = None
    if water_years is not None and len(water_years) == len(flows):
        years = np.asarray(water_years, dtype=float).astype(int)
    negative = flows < 0
    if np.any(negative):
        where = (
            f"water year(s) {years[negative].tolist()}"
            if years is not None
            else f"position(s) {np.flatnonzero(negative).tolist()}"
        )
        raise ValueError(
            f"negative peak flow(s) {flows[negative].tolist()} in {where}: a peak cannot "
            "be negative; correct or remove them"
        )
    hist = [(int(y), float(q)) for y, q in (historical_peaks or [])]
    bad_hist = sorted(y for y, q in hist if q < 0)
    if bad_hist:
        raise ValueError(f"negative historical peak flow(s) in water year(s) {bad_hist}")
    all_years = [y for y, _ in hist]
    if years is not None:
        all_years += years[~np.isnan(flows)].tolist()
        # A year repeated in water_years is a duplicate even where a flow is missing.
        repeated, counts = np.unique(years, return_counts=True)
        all_years += repeated[(counts > 1)].tolist()
    unique, counts = np.unique(np.array(all_years, dtype=int), return_counts=True)
    duplicates = unique[counts > 1].tolist()
    if duplicates:
        raise ValueError(
            f"duplicate water year(s) {duplicates}: each water year takes one peak, "
            "systematic or historical"
        )


#: How a fit's confidence limits were computed (``FrequencyResults.ci_method``, and the
#: ``ci_method`` entry of the limits frame's ``attrs``). The Method of Moments and
#: Bulletin 17B use the symmetric approximation by design.
CI_SYMMETRIC = "symmetric"
#: EMA: Cohn's asymmetric limits, as peakfq computes them.
CI_ASYMMETRIC = "asymmetric"
#: EMA: as peakfq, but a covariance solve stopped at its iteration limit and its last
#: iterate was used, as peakfq uses it. The limits match peakfq's; treat them with care.
CI_ASYMMETRIC_UNCONVERGED = "asymmetric (a covariance solve did not converge)"
#: EMA: the asymmetric computation failed and the symmetric approximation was used. Its
#: limits and variance differ from peakfq's.
CI_SYMMETRIC_FALLBACK = "symmetric fallback (the asymmetric computation failed)"

#: ``emafit.f``'s ``momsadj`` floor on the EMA skew (``sk141``): applied to every
#: iterate of the moment fixed point. Its comment gives the reason: with negative
#: skew and left-censored data the EMA can otherwise diverge.
EMA_MIN_SKEW: float = -1.41


def _draw_frequency_curve(
    results: FrequencyResults,
    peak_flows: np.ndarray,
    confidence_limits: Callable[[np.ndarray], pd.DataFrame],
    site_name: Optional[str] = None,
    site_no: Optional[str] = None,
    save_path: Optional[str] = None,
    figsize: Tuple[int, int] = (10, 7),
    show_confidence: bool = True,
    yscale: str = "log",
) -> plt.Figure:
    """Draw a fitted frequency curve: the peaks, the curve and the fit's own limits.

    Shared by :meth:`FloodFrequencyAnalysis.plot_frequency_curve` and, for a fit made
    with ``engine="fortran"``, :meth:`Bulletin17C.plot_frequency_curve`.
    *confidence_limits* maps an AEP array to the fit's limits frame.
    """
    fig, ax = plt.subplots(figsize=figsize)

    def prob_to_x(p):
        return ndtri(1 - p)

    # Plot observed data
    sorted_flows = np.sort(peak_flows)[::-1]
    n = len(sorted_flows)
    plotting_position = np.arange(1, n + 1) / (n + 1)

    x_data = [prob_to_x(p) for p in plotting_position]
    ax.scatter(
        x_data,
        sorted_flows,
        c="blue",
        s=40,
        zorder=5,
        label="Observed Annual Peaks",
        edgecolors="darkblue",
        linewidth=0.5,
    )

    # Plot fitted curve
    aep_curve = np.array(
        [
            0.999,
            0.995,
            0.99,
            0.95,
            0.90,
            0.80,
            0.50,
            0.20,
            0.10,
            0.04,
            0.02,
            0.01,
            0.005,
            0.002,
            0.001,
        ]
    )
    K_curve = kfactor_array(results.skew_used, aep_curve)
    Q_curve = 10 ** (results.mean_log + K_curve * results.std_log)
    x_curve = [prob_to_x(p) for p in aep_curve]

    method_label = "EMA" if results.method == AnalysisMethod.EMA else "MOM"
    ax.plot(
        x_curve,
        Q_curve,
        "b-",
        linewidth=2,
        label=f"LP3 Fitted Curve ({method_label})",
        zorder=4,
    )

    # Confidence limits
    if show_confidence:
        cl = confidence_limits(aep_curve)
        x_cl = [prob_to_x(p) for p in cl["aep"]]
        ax.fill_between(
            x_cl,
            cl["lower_5pct"],
            cl["upper_5pct"],
            alpha=0.2,
            color="blue",
            label="90% Confidence Interval",
        )
        ax.plot(x_cl, cl["lower_5pct"], "b--", linewidth=1, alpha=0.7)
        ax.plot(x_cl, cl["upper_5pct"], "b--", linewidth=1, alpha=0.7)

    # Low outliers
    n_flagged = results.n_mgbt_outliers or 0
    if results.low_outlier_threshold > 0 and n_flagged > 0:
        threshold = results.low_outlier_threshold
        low_outliers = peak_flows[peak_flows < threshold]
        for lo in low_outliers:
            idx = np.nonzero(sorted_flows == lo)[0]
            if len(idx) > 0:
                ax.scatter(
                    [x_data[i] for i in idx],
                    [lo] * len(idx),
                    c="red",
                    s=60,
                    marker="x",
                    zorder=6,
                )
        ax.axhline(
            threshold,
            color="red",
            linestyle=":",
            alpha=0.7,
            label=f"Low Outlier Threshold ({n_flagged})",
        )

    ax.set_yscale(yscale)
    ax.set_ylabel("Peak Discharge (cfs)", fontsize=11)
    ax.set_xlabel("Annual Exceedance Probability", fontsize=11)

    # X-axis ticks
    prob_ticks = [0.99, 0.95, 0.90, 0.80, 0.50, 0.20, 0.10, 0.04, 0.02, 0.01, 0.005, 0.002]
    x_ticks = [prob_to_x(p) for p in prob_ticks]
    ax.set_xticks(x_ticks)
    ax.set_xticklabels(
        [f"{p*100:.1f}%" if p >= 0.01 else f"{p*100:.2f}%" for p in prob_ticks],
        fontsize=9,
        rotation=45,
        ha="right",
    )

    # Secondary axis for return period. The limits are set first: the twin copies them,
    # and copied before they were set it put the 100-year label at 1.7 % AEP.
    ax.set_xlim(prob_to_x(0.999), prob_to_x(0.001))
    ax2 = ax.twiny()
    ax2.set_xlim(ax.get_xlim())
    rp_ticks = [1.01, 2, 5, 10, 25, 50, 100, 200, 500]
    rp_x = [prob_to_x(1 / rp) for rp in rp_ticks]
    ax2.set_xticks(rp_x)
    ax2.set_xticklabels([f"{rp:g}" for rp in rp_ticks], fontsize=9)
    ax2.set_xlabel("Return Period (years)", fontsize=11)

    # Title
    title = f"Flood Frequency Analysis (Bulletin 17C - {method_label})"
    if site_name and site_no:
        title = f"Flood Frequency Analysis (Bulletin 17C - {method_label})\nUSGS {site_no} - {site_name}"
    ax.set_title(title, fontsize=12, fontweight="bold", pad=35, parse_math=False)

    # Stats annotation
    r = results
    stats_text = f"n = {r.n_peaks}"
    if r.n_historical > 0:
        stats_text += f" ({r.n_systematic} sys + {r.n_historical} hist)"
    stats_text += f"\nMean(log Q) = {r.mean_log:.4f}"
    stats_text += f"\nStd(log Q) = {r.std_log:.4f}"
    stats_text += f"\nStation Skew = {r.skew_station:.3f}"
    if r.skew_weighted is not None:
        stats_text += f"\nWeighted Skew = {r.skew_weighted:.3f}"

    ax.annotate(
        stats_text,
        xy=(0.02, 0.98),
        xycoords="axes fraction",
        fontsize=9,
        ha="left",
        va="top",
        family="monospace",
        bbox=dict(boxstyle="round", facecolor="white", alpha=0.9),
    )

    for text in ax.legend(loc="lower right", fontsize=9).get_texts():
        text.set_parse_math(False)  # labels are drawn as written
    ax.grid(True, which="both", alpha=0.3)

    plt.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")

    return fig


class FloodFrequencyAnalysis(ABC):
    """Abstract base class for flood frequency analysis methods."""

    STANDARD_AEP: ClassVar[np.ndarray] = np.array(
        [0.995, 0.99, 0.95, 0.90, 0.80, 0.67, 0.50, 0.20, 0.10, 0.04, 0.02, 0.01, 0.005, 0.002]
    )

    def __init__(
        self,
        peak_flows: np.ndarray,
        regional_skew: Optional[float] = None,
        regional_skew_mse: Optional[float] = None,
    ):
        _require_regional_skew_pair(regional_skew, regional_skew_mse, generalized_ok=False)
        _require_one_nonnegative_peak_per_year(peak_flows)
        self._peak_flows = np.array(peak_flows)
        self._peak_flows = self._peak_flows[~np.isnan(self._peak_flows)]
        self._n_zeros = int(np.sum(self._peak_flows == 0))
        self._peak_flows = self._peak_flows[self._peak_flows > 0]

        self._regional_skew = regional_skew
        self._regional_skew_mse = regional_skew_mse
        self._results: Optional[FrequencyResults] = None

    @property
    def n(self) -> int:
        """Number of peaks in the record (cleaned of NaN and zeros)."""
        return len(self._peak_flows)

    @property
    def peak_flows(self) -> np.ndarray:
        """A copy of the peak flows used, in cfs."""
        return self._peak_flows.copy()

    @cached_property
    def log_flows(self) -> np.ndarray:
        """The peak flows as base-10 logarithms."""
        return np.log10(self._peak_flows)

    @property
    def results(self) -> Optional[FrequencyResults]:
        """The fitted results, or None before :meth:`run_analysis`."""
        return self._results

    @abstractmethod
    def run_analysis(self) -> FrequencyResults:
        """Fit the distribution to the record.

        Returns
        -------
        FrequencyResults
            The fit, also kept as :attr:`results`.
        """
        pass

    def _compute_weighted_skew(
        self, station_skew: float, n_effective: Optional[int] = None
    ) -> Optional[float]:
        """Compute weighted skew from station and regional values.

        See `_compute_skew_weighting` for the underlying formula and MSE.
        Retained for backward compatibility; prefer `_compute_skew_weighting`
        when the MSE of the resulting skew is also needed (e.g. for CI width).
        """
        skew_weighted, _ = self._compute_skew_weighting(station_skew, n_effective)
        return skew_weighted

    def _compute_skew_weighting(
        self, station_skew: float, n_effective: Optional[int] = None
    ) -> Tuple[Optional[float], float]:
        """Compute weighted skew and its mean-square error.

        Uses the Bulletin 17C Appendix 4 variance formula (eq. A4-2):
        V(G) = [6N(N-1) / ((N-2)(N+1)(N+3))] * [1 + (6/N)G^2 + (15/N^2)G^4 + ...]

        When a regional skew is supplied, the weighted skew's MSE is the
        harmonic combination of the station and regional MSEs:
        V(G_weighted) = mse_station * mse_regional / (mse_station + mse_regional)
        (the variance-minimizing combination of two independent estimators).
        When no regional skew is supplied, the MSE returned is simply the
        station skew's own sampling variance.

        Parameters
        ----------
        station_skew : float
            Station skew coefficient.
        n_effective : int, optional
            Effective sample size for variance calculation. If None, uses self.n.
            For EMA with historical data, this should be the count of point
            observations (systematic + historical peaks).

        Returns
        -------
        tuple[float or None, float]
            (weighted_skew, skew_mse). weighted_skew is None if no regional
            skew was supplied; skew_mse is always the MSE of whichever skew
            (station or weighted) is ultimately used.
        """
        n = n_effective if n_effective is not None else self.n
        # B17C exact variance of sample skew (Appendix 4, eq. A4-2)
        base_var = (6 * n * (n - 1)) / ((n - 2) * (n + 1) * (n + 3))
        mse_station = base_var * (1 + (6 / n) * station_skew**2 + (15 / (n**2)) * station_skew**4)

        if self._regional_skew is None or self._regional_skew_mse is None:
            return None, mse_station

        w_regional = mse_station / (mse_station + self._regional_skew_mse)
        w_station = self._regional_skew_mse / (mse_station + self._regional_skew_mse)

        skew_weighted = w_station * station_skew + w_regional * self._regional_skew
        mse_weighted = (mse_station * self._regional_skew_mse) / (
            mse_station + self._regional_skew_mse
        )
        return skew_weighted, mse_weighted

    def compute_quantiles(self, aep: Optional[np.ndarray] = None) -> pd.DataFrame:
        """Compute flood frequency quantiles."""
        if self._results is None:
            self.run_analysis()
        assert self._results is not None  # run_analysis sets it

        if aep is None:
            aep = self.STANDARD_AEP

        K = kfactor_array(self._results.skew_used, aep)
        log_Q = self._results.mean_log + K * self._results.std_log
        Q = 10**log_Q

        return pd.DataFrame(
            {"aep": aep, "return_period": 1 / aep, "flow_cfs": Q, "log_flow": log_Q, "K_factor": K}
        )

    def compute_confidence_limits(
        self, aep: Optional[np.ndarray] = None, confidence: float = 0.90
    ) -> pd.DataFrame:
        """Compute confidence limits for quantile estimates.

        ``variance_log`` is the variance of each log10 quantile estimate: here
        the Bulletin 17B/17C approximation the symmetric bounds are formed
        from, and for EMA peakfq's ``var_est``. Bulletin 17C Appendix 9 weights
        an at-site estimate with a regression by it
        (:func:`flowfreq.gage_weighting.weight_with_regression`).
        """
        if self._results is None:
            self.run_analysis()
        assert self._results is not None  # run_analysis sets it

        if aep is None:
            aep = self.STANDARD_AEP

        alpha = 1 - confidence
        z_alpha = ndtri(1 - alpha / 2)

        n = self._results.n_systematic or self.n
        K = kfactor_array(self._results.skew_used, aep)
        G = self._results.skew_used
        std_log = self._results.std_log

        # Classic Bulletin 17B/17C approximate variance of the LP3 quantile
        # estimate, in two parts:
        #  1. Sampling variance of mean/std, propagated through K (eq. B17B
        #     App. 9): Var/S^2 = (1/n) * [1 + K*G + (K^2/2)*(1 + 0.75*G^2)]
        #  2. Sampling variance of the skew itself (skew_used_mse), propagated
        #     through the sensitivity of K to G via (dK/dG)^2. This term is
        #     small for near-median AEPs but dominates at extreme return
        #     periods, where K is large and most sensitive to skew.
        moment_var_factor = (1 / n) * (1 + K * G + (K**2 / 2) * (1 + 0.75 * G**2))
        moment_var_factor = np.maximum(moment_var_factor, 0.0)
        var_log = std_log**2 * moment_var_factor

        skew_mse = self._results.skew_used_mse
        if skew_mse is not None and skew_mse > 0:
            dK_dG = np.array([kfactor_skew_derivative(G, float(p)) for p in aep])
            var_log = var_log + (dK_dG**2) * (std_log**2) * skew_mse

        se_log = np.sqrt(var_log)

        log_Q = self._results.mean_log + K * self._results.std_log
        log_lower = log_Q - z_alpha * se_log
        log_upper = log_Q + z_alpha * se_log

        limits = pd.DataFrame(
            {
                "aep": aep,
                "return_period": 1 / aep,
                "flow_cfs": 10**log_Q,
                "lower_5pct": 10**log_lower,
                "upper_5pct": 10**log_upper,
                "variance_log": var_log,
            }
        )
        limits.attrs["ci_method"] = CI_SYMMETRIC
        return limits

    def plot_frequency_curve(
        self,
        site_name: Optional[str] = None,
        site_no: Optional[str] = None,
        save_path: Optional[str] = None,
        figsize: Tuple[int, int] = (10, 7),
        show_confidence: bool = True,
        yscale: str = "log",
    ) -> plt.Figure:
        """Plot professional flood frequency curve."""
        if self._results is None:
            self.run_analysis()
        assert self._results is not None  # run_analysis sets it
        return _draw_frequency_curve(
            self._results,
            self._peak_flows,
            self.compute_confidence_limits,
            site_name,
            site_no,
            save_path,
            figsize,
            show_confidence,
            yscale,
        )


class MethodOfMoments(FloodFrequencyAnalysis):
    """Traditional Method of Moments flood frequency analysis.

    Notes
    -----
    Low outliers (PILFs, "potentially influential low floods") are censored
    with the Bulletin 17B conditional-probability adjustment (§4.2.9-4.2.10):
    peaks below the threshold are dropped from the moments, and the fitted
    curve is evaluated at an adjusted exceedance probability
    ``Pc = P * n / n_conditional`` so the omitted low peaks still count
    toward the record length. See ``compute_quantiles`` /
    ``compute_confidence_limits`` for the probability adjustment and
    ``_conditional_aep`` for what happens when ``Pc`` would exceed 1 (no
    conditional-distribution answer exists for AEPs at or below the
    threshold itself).

    The threshold is Grubbs-Beck by default, or ``user_low_outlier_threshold``
    when supplied -- that override now actually censors the fit, not just the
    number reported alongside it.
    """

    def __init__(
        self,
        peak_flows: np.ndarray,
        regional_skew: Optional[float] = None,
        regional_skew_mse: Optional[float] = None,
        user_low_outlier_threshold: Optional[float] = None,
    ):
        super().__init__(peak_flows, regional_skew, regional_skew_mse)
        self._user_low_outlier_threshold = user_low_outlier_threshold

    def run_analysis(self) -> FrequencyResults:
        """Run Method of Moments analysis."""
        log_flows = self.log_flows
        n = self.n

        # The Grubbs-Beck threshold is a property of the full sample: compute
        # it from all-peak moments before any censoring.
        mean_log_all = np.mean(log_flows)
        std_log_all = np.std(log_flows, ddof=1)
        k_n = grubbs_beck_critical_value(n)
        threshold_log = mean_log_all - k_n * std_log_all
        low_outlier_threshold = 10**threshold_log
        if self._user_low_outlier_threshold and self._user_low_outlier_threshold > 0:
            low_outlier_threshold = float(self._user_low_outlier_threshold)

        is_pilf = self._peak_flows < low_outlier_threshold
        n_low_outliers = int(np.sum(is_pilf))
        n_conditional = n - n_low_outliers

        if n_conditional < 3:
            raise ValueError(
                f"Only {n_conditional} peak(s) remain above the low-outlier threshold of "
                f"{low_outlier_threshold:.1f} cfs; Method of Moments needs at least 3 to fit "
                "a skew. Lower the threshold."
            )

        if self._user_low_outlier_threshold and self._user_low_outlier_threshold > 0:
            logger.info(
                "Method of Moments censors %d peak(s) below the requested low-outlier "
                "threshold of %.1f cfs; moments are computed from the remaining %d peak(s).",
                n_low_outliers,
                low_outlier_threshold,
                n_conditional,
            )

        if self._n_zeros:
            logger.warning(
                "Method of Moments leaves out %d zero-flow year(s) and fits the %d positive "
                "peak(s) alone; it has no adjustment for them (Bulletin 17B's conditional "
                "probability is flowfreq.bulletin17b.Bulletin17B). method='ema' keeps zero "
                "years, as peakfq does.",
                self._n_zeros,
                n,
            )

        conditional_log_flows = log_flows[~is_pilf]
        mean_log = np.mean(conditional_log_flows)
        std_log = np.std(conditional_log_flows, ddof=1)

        skew_station = (
            n_conditional
            * np.sum((conditional_log_flows - mean_log) ** 3)
            / ((n_conditional - 1) * (n_conditional - 2) * std_log**3)
        )
        skew_station = float(np.clip(skew_station, -MAX_ABS_SKEW, MAX_ABS_SKEW))

        skew_weighted, skew_used_mse = self._compute_skew_weighting(
            skew_station, n_effective=n_conditional
        )
        skew_used = skew_weighted if skew_weighted is not None else skew_station

        self._results = FrequencyResults(
            n_peaks=n,
            n_systematic=n_conditional,
            n_historical=0,
            n_censored=n_low_outliers,
            n_low_outliers=n_low_outliers,
            n_mgbt_outliers=n_low_outliers,
            mean_log=mean_log,
            std_log=std_log,
            skew_station=skew_station,
            skew_regional=self._regional_skew,
            skew_weighted=skew_weighted,
            skew_used=skew_used,
            skew_used_mse=skew_used_mse,
            low_outlier_threshold=low_outlier_threshold,
            mgb_critical_value=k_n,
            method=AnalysisMethod.MOM,
            n_zeros=self._n_zeros,
        )

        self._results.quantiles = self.compute_quantiles()
        self._results.confidence_limits = self.compute_confidence_limits()
        self._results.ci_method = self._results.confidence_limits.attrs.get("ci_method")

        return self._results

    def _conditional_aep(self, aep: np.ndarray) -> np.ndarray:
        """Bulletin 17B conditional-probability adjustment (§4.2.9-4.2.10).

        Low outliers are excluded from the fitted moments, so the target
        exceedance probability must be conditioned on exceeding the
        threshold: ``Pc = P * n / n_conditional``. An AEP whose ``Pc`` would
        reach or exceed 1 asks for a return period at or below the
        low-outlier threshold itself -- the conditional distribution has no
        answer there, so it comes back as NaN.
        """
        assert self._results is not None  # called from fitted-result methods only
        n = self._results.n_peaks
        n_conditional = self._results.n_systematic
        aep = np.asarray(aep, dtype=float)
        if n_conditional == n:
            return aep

        pc = aep * n / n_conditional
        n_undefined = int(np.sum(pc >= 1.0))
        if n_undefined:
            logger.warning(
                "%d of %d requested AEP value(s) fall at or below the censored low-outlier "
                "threshold's conditional probability (n=%d, n_conditional=%d); no conditional "
                "quantile exists for them, returning NaN.",
                n_undefined,
                pc.size,
                n,
                n_conditional,
            )
        return np.where(pc < 1.0, pc, np.nan)

    def compute_quantiles(self, aep: Optional[np.ndarray] = None) -> pd.DataFrame:
        """Compute flood frequency quantiles at the conditional probability.

        See `_conditional_aep`: when low outliers are censored, the K-factor
        is evaluated at ``Pc`` rather than the requested AEP directly.
        """
        if self._results is None:
            self.run_analysis()
        assert self._results is not None  # run_analysis sets it

        if aep is None:
            aep = self.STANDARD_AEP
        aep = np.asarray(aep, dtype=float)
        pc = self._conditional_aep(aep)

        K = kfactor_array(self._results.skew_used, pc)
        log_Q = self._results.mean_log + K * self._results.std_log
        Q = 10**log_Q

        return pd.DataFrame(
            {"aep": aep, "return_period": 1 / aep, "flow_cfs": Q, "log_flow": log_Q, "K_factor": K}
        )

    def compute_confidence_limits(
        self, aep: Optional[np.ndarray] = None, confidence: float = 0.90
    ) -> pd.DataFrame:
        """Compute confidence limits at the same conditional probability as `compute_quantiles`."""
        if self._results is None:
            self.run_analysis()
        assert self._results is not None  # run_analysis sets it

        if aep is None:
            aep = self.STANDARD_AEP
        aep = np.asarray(aep, dtype=float)
        pc = self._conditional_aep(aep)

        limits = super().compute_confidence_limits(pc, confidence)
        limits["aep"] = aep
        limits["return_period"] = 1 / aep
        return limits


class ExpectedMomentsAlgorithm(FloodFrequencyAnalysis):
    """
    Bulletin 17C Expected Moments Algorithm (EMA) implementation.

    Handles systematic record, historical floods, censored observations,
    and low outliers identified by Multiple Grubbs-Beck test.

    Parameters
    ----------
    peak_flows, water_years : array-like
        Exactly known systematic peaks and their water years.
    regional_skew, regional_skew_mse : float, optional
        Regional skew and its MSE (``emafitpr``'s ``r_G``/``r_G_mse``).
    ema_params : EMAParameters, optional
        Record configuration; derived from the data when omitted.
    historical_peaks : list of (int, float), optional
        Exactly known historic peaks, ``(water_year, flow_cfs)``. Give
        ``perception_thresholds`` for their period. Without one this engine derives a
        historic period whose threshold is the largest historic peak and logs a
        warning naming it; peakfq has no such rule, and ``engine="fortran"`` refuses.
    perception_thresholds : dict of (int, int) to float or (float, float), optional
        Perception-threshold periods, later entries winning for the years
        they share, as in ``siteQT``. A float is the lower bound, with no
        upper limit; a ``(lower, upper)`` pair also bounds the flows that
        would have been recorded from above (``inf`` for no limit).
    user_low_outlier_threshold : float, optional
        Fixed low-outlier threshold in cfs; ``None`` runs MGBT.
    interval_peaks : list of (int, float, float), optional
        Systematic years whose peak was observed but is known only to lie in
        an interval, ``(water_year, lower_cfs, upper_cfs)``: ``(y, 0, q)``
        for a peak below ``q`` (USGS code 4), ``(y, q, inf)`` for one above
        ``q`` (code 8), or any other bounds (a ``.psf`` ``Interval`` line).
        Shaped like ``historical_peaks`` -- one tuple per year -- with the
        single value replaced by its bounds.
    historical_interval_peaks : list of (int, float, float), optional
        Historic peaks known only as an interval, ``(water_year, lower_cfs,
        upper_cfs)`` as for ``interval_peaks``: a peak carrying code 7 and
        code 4 or 8. ``siteQT`` gives it the interval row with ``dtype = 1``
        (``vendor/peakfqr/R/readInputs.R``), so it is a historic row --
        outside MGBT's sample, as ``gbtest`` takes only ``dtype = 0`` rows --
        not a systematic one. Its perception bounds are its year's
        ``perception_thresholds`` entry, or unrestricted without one.

    Raises
    ------
    ValueError
        Mismatched ``peak_flows``/``water_years``, an invalid perception
        threshold or interval peak, or a water year given more than one peak
        (exact, historical, interval or historical interval).
    """

    def __init__(
        self,
        peak_flows: np.ndarray,
        water_years: Optional[np.ndarray] = None,
        regional_skew: Optional[float] = None,
        regional_skew_mse: Optional[float] = None,
        ema_params: Optional[EMAParameters] = None,
        historical_peaks: Optional[List[Tuple[int, float]]] = None,
        perception_thresholds: Optional[Mapping[Tuple[int, int], PerceptionBound]] = None,
        user_low_outlier_threshold: Optional[float] = None,
        interval_peaks: Optional[List[Tuple[int, float, float]]] = None,
        historical_interval_peaks: Optional[List[Tuple[int, float, float]]] = None,
    ):
        if water_years is not None:
            _require_whole_years(np.asarray(water_years))
        _require_one_nonnegative_peak_per_year(peak_flows, water_years, historical_peaks)
        super().__init__(peak_flows, regional_skew, regional_skew_mse)

        raw_flows = np.asarray(peak_flows, dtype=float)
        if water_years is not None:
            years = np.asarray(water_years)
            if len(years) != len(raw_flows):
                raise ValueError(
                    f"peak_flows ({len(raw_flows)}) and water_years ({len(years)}) "
                    "must be the same length"
                )
            _require_whole_years(years)
        else:
            end_year = datetime.now().year
            years = np.arange(end_year - len(raw_flows) + 1, end_year + 1)

        # The base class drops NaN and zero flows from _peak_flows; the years must
        # be dropped with them, or every peak after the first zero is paired with
        # the wrong year (zip() in _build_flow_intervals) and the last years fall
        # off the end. A zero is still an observed year, though -- not a gap -- so
        # the record's extent and its recorded years keep the zero-flow years.
        self._water_years = years[~np.isnan(raw_flows) & (raw_flows > 0)]
        self._recorded_years = years[~np.isnan(raw_flows)]
        # Zero-flow years get their own row in _build_flow_intervals, as siteQT
        # gives them one (at Qmin); they are not in _peak_flows, which is logged.
        self._zero_years = years[~np.isnan(raw_flows) & (raw_flows == 0)]

        self._historical_peaks = historical_peaks or []
        self._perception_thresholds = perception_thresholds or {}
        # Validated up front, so a malformed value fails at construction.
        self._threshold_pairs: Dict[Tuple[int, int], Tuple[float, float]] = {
            period: perception_bounds(value)
            for period, value in self._perception_thresholds.items()
        }
        self._interval_peaks = normalize_interval_peaks(interval_peaks)
        self._historical_interval_peaks = normalize_interval_peaks(historical_interval_peaks)
        interval_years = {year for year, _, _ in self._interval_peaks}
        historical_interval_years = {year for year, _, _ in self._historical_interval_peaks}
        exact_years = set(self._recorded_years.astype(int)) | {
            int(y) for y, _ in self._historical_peaks
        }
        clash = sorted(interval_years & exact_years)
        if clash:
            raise ValueError(
                f"water year(s) {clash} have both an exact and an interval peak; "
                "give each year one or the other"
            )
        clash = sorted(historical_interval_years & (exact_years | interval_years))
        if clash:
            raise ValueError(
                f"water year(s) {clash} have a historical interval peak and another peak; "
                "give each year one peak"
            )
        # Years with a systematic observation, exact or interval: the record's
        # extent, and the years a threshold period cannot censor as gaps.
        self._systematic_years = np.array(
            sorted(set(self._recorded_years.astype(int)) | interval_years), dtype=int
        )
        self._user_low_outlier_threshold = user_low_outlier_threshold
        # Whether EMAParameters' single historical period is itself a perception
        # period for the interval builder (see _threshold_by_year): true when the
        # caller supplied it, or when _auto_configure_ema_params derived it from the
        # historical peaks alone. Set by _auto_configure_ema_params otherwise.
        self._historical_period_is_perception = ema_params is not None
        # Whether that period was derived from historical peaks given with no
        # threshold, a rule peakfq does not have (see _warn_undeclared_thresholds).
        self._historical_period_derived = False
        self._ema_params = ema_params or self._auto_configure_ema_params()
        # Years given a perception threshold nobody declared; logged as a warning.
        self._undeclared_threshold_years = self._warn_undeclared_thresholds()
        self._intervals: List[FlowInterval] = []
        # emafit.f:707-711: 'B17B' when MGBT computed the threshold and found low
        # outliers, else 'ADJE'. Set by run_analysis; read by every at-site skew
        # MSE (weighting, pseudo record length, the var_emab confidence bounds).
        self._at_site_option: str = "ADJE"
        # gbtest's nlow for the last _build_flow_intervals call.
        self._n_rows_below_cutoff = 0

    def _auto_configure_ema_params(self) -> EMAParameters:
        """Auto-configure EMA parameters from data."""
        sys_start = int(self._systematic_years.min())
        sys_end = int(self._systematic_years.max())

        all_years = set(range(sys_start, sys_end + 1))
        recorded_years = set(self._systematic_years.astype(int))
        gaps = sorted(all_years - recorded_years)

        hist_start = None
        hist_end = None
        hist_threshold = None

        # An explicitly provided perception threshold for the historical period is
        # authoritative and takes precedence over the derivation below, which
        # conflates two different quantities: "the biggest flood we happen to have a
        # record of" (max of historical peak values) is not the same as "the smallest
        # flood that would have been noticed at all" (the actual perception
        # threshold). Confusing the two understates how informative the
        # pre-systematic record really is -- every unlisted year in the historical
        # period gets censored against the wrong (larger, weaker) bound -- and
        # materially biases every downstream moment. self._perception_thresholds was
        # accepted and stored by __init__, but nothing previously read it back out
        # here; it only reached get_perception_thresholds_table(), a display-only
        # method that never touched the fit itself.
        #
        # EMAParameters carries a single historical threshold, so for *reporting*
        # multiple historical perception periods are collapsed here (min() because
        # the lowest threshold is the one that binds). The fit does not use this
        # summary: _build_flow_intervals applies every perception period per year,
        # as siteQT does (see _threshold_by_year).
        for (start, end), (threshold, _upper) in self._threshold_pairs.items():
            if end < sys_start and threshold > 0:
                # This is a historical perception period
                if hist_start is None or start < hist_start:
                    hist_start = start
                if hist_end is None or end > hist_end:
                    hist_end = end
                # Use the perception threshold (not max flow)
                if hist_threshold is None or threshold < hist_threshold:
                    hist_threshold = threshold

        # If historical peaks exist but no explicit thresholds, derive from peaks
        if self._historical_peaks and hist_threshold is None:
            hist_years = [h[0] for h in self._historical_peaks]
            if hist_start is None:
                hist_start = min(hist_years)
            if hist_end is None:
                hist_end = max(max(hist_years), sys_start - 1)
            hist_threshold = max(h[1] for h in self._historical_peaks)
            declared = {y for s, e in self._threshold_pairs for y in range(s, e + 1)}
            undeclared = [
                y
                for y in range(int(hist_start), int(hist_end) + 1)
                if y not in recorded_years and y not in declared
            ]
            if undeclared:
                # No threshold was declared for these years, so this derived period
                # is the only perception information the builder has for them.
                self._historical_period_is_perception = True
                self._historical_period_derived = True
            else:
                # Every historic year carries a declared threshold, which overrides
                # the derived period year by year; report only what was declared.
                hist_start = hist_end = hist_threshold = None
        elif gaps and hist_threshold is None:
            first_gap = gaps[0]
            pre_gap_mask = self._water_years < first_gap
            if np.any(pre_gap_mask):
                pre_gap_flows = self._peak_flows[pre_gap_mask]
                hist_threshold = float(np.max(pre_gap_flows))
                hist_start = sys_start
                hist_end = first_gap - 1

        return EMAParameters(
            systematic_start=sys_start,
            systematic_end=sys_end,
            historical_start=hist_start,
            historical_end=hist_end,
            historical_threshold=hist_threshold,
        )

    def _warn_undeclared_thresholds(self) -> List[int]:
        """Log the perception thresholds this fit gives years nobody declared one for.

        Two cases, neither a peakfq rule (``siteQT`` stops on a year with no
        threshold, ``vendor/peakfqr/R/readInputs.R``), and both kept as they were:

        * historical peaks with no historic threshold: :meth:`_auto_configure_ema_params`
          derives a historic period whose threshold is the largest historic peak, and
          the years of it without a peak are censored below that;
        * a historical peak outside every period: :meth:`_build_flow_intervals` gives it
          the historic period's threshold or, without one, its own flow.

        ``engine="fortran"`` refuses both (``fortran_engine.require_historic_thresholds``).

        Returns
        -------
        list of int
            The years concerned, sorted; empty when every threshold was declared.
        """
        params = self._ema_params
        declared = {y for start, end in self._threshold_pairs for y in range(start, end + 1)}
        out: List[int] = []
        if (
            self._historical_period_derived
            and params.historical_start is not None
            and params.historical_end is not None
            and params.historical_threshold
        ):
            systematic = set(self._systematic_years.astype(int))
            years = [
                y
                for y in range(int(params.historical_start), int(params.historical_end) + 1)
                if y not in systematic and y not in declared
            ]
            if years:
                threshold = float(params.historical_threshold)
                peaks = {int(y): float(q) for y, q in self._historical_peaks}
                observed = set(peaks) | {int(y) for y, _, _ in self._historical_interval_peaks}
                logger.warning(
                    "Historical peaks given with no perception threshold: the native engine "
                    "takes WY %d-%d as a historic period with a threshold of %s cfs, the "
                    "largest historic peak, and censors its %d year(s) without a peak below "
                    "it; %d of the %d historic peaks lie below that threshold. peakfq has no "
                    "such rule (siteQT needs a threshold for every year), and "
                    "engine='fortran' refuses this record. Pass perception_thresholds for "
                    "the historic period.",
                    int(params.historical_start),
                    int(params.historical_end),
                    f"{threshold:,.0f}",
                    sum(1 for y in years if y not in observed),
                    sum(1 for q in peaks.values() if q < threshold),
                    len(peaks),
                )
                out += years
        by_year = self._threshold_by_year()
        uncovered = sorted({int(y) for y, _ in self._historical_peaks if int(y) not in by_year})
        if uncovered:
            logger.warning(
                "Historical peak(s) in WY %s fall in no perception-threshold period: the "
                "native engine gives each the historic period's threshold (%s) or, without "
                "one, its own flow. peakfq has no such rule, and engine='fortran' refuses "
                "this record. Pass perception_thresholds covering them.",
                uncovered,
                (
                    f"{float(params.historical_threshold):,.0f} cfs"
                    if params.historical_threshold
                    else "none"
                ),
            )
            out += uncovered
        return sorted(set(out))

    def _threshold_by_year(self) -> Dict[int, Tuple[float, float]]:
        """Perception thresholds ``(tl, tu)`` for every water year a period covers.

        ``siteQT`` (``vendor/peakfqr/R/readInputs.R``) assigns each year the
        ``(tl, tu)`` of every threshold period that covers it, in file order,
        so a later period overwrites an earlier one for the years they share.
        This is that map, in cfs, built in the same order:

        1. ``EMAParameters``' historical period, when it is perception
           information in its own right -- supplied by the caller, or derived
           by :meth:`_auto_configure_ema_params` from historical peaks given
           with no threshold. It applies to the years with no systematic
           observation only, as it always has, with no upper limit. When it
           was instead summarised *from* ``perception_thresholds`` it is
           skipped: those periods are applied individually below, and their
           min-threshold envelope would otherwise censor years none of them
           covers.
        2. ``perception_thresholds``, in insertion order, later entries
           winning -- including periods that overlap or lie inside the
           systematic record. A float entry is ``(value, Qmax)``.

        A year absent from the map has no declared threshold.

        Returns
        -------
        dict of int to (float, float)
        """
        by_year: Dict[int, Tuple[float, float]] = {}
        params = self._ema_params
        if (
            self._historical_period_is_perception
            and params.historical_start is not None
            and params.historical_end is not None
            and params.historical_threshold
        ):
            systematic = set(self._systematic_years.astype(int))
            for year in range(int(params.historical_start), int(params.historical_end) + 1):
                if year not in systematic:
                    by_year[year] = (float(params.historical_threshold), _PERCEPTION_QMAX)
        for (start, end), pair in self._threshold_pairs.items():
            for year in range(int(start), int(end) + 1):
                by_year[year] = pair
        return by_year

    def _gap_year_thresholds(self) -> Dict[int, Tuple[float, float]]:
        """Years with no observation that a nonzero perception threshold censors.

        ``siteQT`` gives such a year the interval ``(Qmin, tl)``: the flood
        that year was below the lower threshold, or it would have been
        recorded. A year whose threshold is zero carries no information and
        gets no row, as in ``siteQT``. An interval peak is an observation.

        Returns
        -------
        dict of int to (float, float)
            The year's ``(tl, tu)``.
        """
        observed = (
            set(self._systematic_years.astype(int))
            | {int(y) for y, _ in self._historical_peaks}
            | {int(y) for y, _, _ in self._historical_interval_peaks}
        )
        return {
            year: pair
            for year, pair in self._threshold_by_year().items()
            if year not in observed and pair[0] > 0
        }

    def _less_than_uppers(self) -> List[float]:
        """Upper bounds of the censored rows ``gbtest`` counts as MGBT observations.

        ``gbtest`` (``emafit.f`` lines 966-978) adds to MGBT's sample, at its
        upper bound, every censored row with ``dtype = 0`` whose upper bound
        is no larger than the smallest exact systematic peak -- zeros
        included, so never when there is a zero (a zero is ``Qmin``, below
        every censored row's upper bound). The censored ``dtype = 0`` rows
        here are perception-period gap years, ``(Qmin, tl)``, and interval
        peaks. An interval peak spanning ``[Qmin, Qmax]`` has no row.
        """
        if self._n_zeros > 0 or self.n == 0:
            return []
        smallest = float(np.min(self._peak_flows))
        uppers = [tl for tl, _ in self._gap_year_thresholds().values()]
        uppers += [
            upper
            for _, lower, upper in self._interval_peaks
            if not (lower <= _PERCEPTION_QMIN and upper >= _PERCEPTION_QMAX)
        ]
        return [u for u in uppers if u <= smallest]

    def _build_flow_intervals(
        self, low_threshold: float = 0.0, quiet: bool = False
    ) -> List[FlowInterval]:
        """Build one flow interval per water year, following ``siteQT``.

        Every perception-threshold period applies to the years it covers
        (:meth:`_threshold_by_year`), wherever it falls relative to the
        systematic record: an observed peak carries its year's ``(tl, tu)``
        as its ``perception_threshold``/``perception_upper``, and a year with
        no observation inside a nonzero-threshold period is censored below
        that threshold.

        An interval peak is its own ``[lower, upper]`` row (``siteQT``'s
        code 4/8 and ``Interval`` rows), except one spanning ``[Qmin, Qmax]``,
        which carries no information and which ``siteQT`` removes.

        ``low_threshold`` is then applied as ``emafit.f``'s ``gbtest`` does
        (lines 1062-1075): any interval whose upper bound lies below it --
        systematic, historical, interval or censored -- becomes ``(gbtmin,
        low_threshold)``, with ``gbtmin`` = 1e-6 cfs (:data:`_GBTMIN`).

        A zero-flow year is a row too. ``siteQT`` records it exactly at
        ``Qmin`` (1e-20, ``main.R``), which is below any MGBT cutoff (zeros
        enter MGBT as 1e-88), so ``gbtest`` censors it to ``(gbtmin,
        low_threshold)`` like any other low outlier. Only with no low-outlier
        threshold at all does it stay an exact ``Qmin`` observation, as it does
        in peakfq.
        """
        thresholds = self._threshold_by_year()
        unrestricted = (0.0, _PERCEPTION_QMAX)
        intervals = []
        # gbtest's nlow (emafit.f:1063-1068): every row whose upper bound lies
        # below the cutoff, whatever kind of row it is.
        n_below = 0

        for flow, year in zip(self._peak_flows, self._water_years):
            year = int(year)
            perception, upper_perception = thresholds.get(year, unrestricted)

            if flow < low_threshold:
                n_below += 1
                intervals.append(
                    FlowInterval.from_censored(
                        lower=_GBTMIN,
                        upper=low_threshold,
                        year=year,
                        perception_threshold=perception,
                        perception_upper=upper_perception,
                    )
                )
            else:
                intervals.append(
                    FlowInterval(
                        lower=flow,
                        upper=flow,
                        year=year,
                        perception_threshold=perception,
                        perception_upper=upper_perception,
                    )
                )

        for year in self._zero_years:
            year = int(year)
            perception, upper_perception = thresholds.get(year, unrestricted)
            if low_threshold > 0:
                n_below += 1
                intervals.append(
                    FlowInterval.from_censored(
                        lower=_GBTMIN,
                        upper=low_threshold,
                        year=year,
                        perception_threshold=perception,
                        perception_upper=upper_perception,
                    )
                )
            else:
                (logger.debug if quiet else logger.warning)(
                    "Zero flow in WY %d with no low-outlier threshold: kept as an exact "
                    "observation at Qmin (%g), as peakfq does",
                    year,
                    _PERCEPTION_QMIN,
                )
                intervals.append(
                    FlowInterval(
                        lower=_PERCEPTION_QMIN,
                        upper=_PERCEPTION_QMIN,
                        year=year,
                        perception_threshold=perception,
                        perception_upper=upper_perception,
                    )
                )

        for year, lower, upper in self._interval_peaks:
            if lower <= _PERCEPTION_QMIN and upper >= _PERCEPTION_QMAX:
                continue  # [Qmin, Qmax]: no information; siteQT drops the row
            perception, upper_perception = thresholds.get(year, unrestricted)
            if upper < low_threshold:
                n_below += 1
                lower, upper = _GBTMIN, low_threshold
            intervals.append(
                FlowInterval.from_censored(
                    lower=lower,
                    upper=upper,
                    year=year,
                    perception_threshold=perception,
                    perception_upper=upper_perception,
                )
            )

        for year, lower, upper in self._historical_interval_peaks:
            if lower <= _PERCEPTION_QMIN and upper >= _PERCEPTION_QMAX:
                continue  # [Qmin, Qmax]: no information; siteQT drops the row
            # A historic (dtype = 1) row: outside MGBT's sample, but gbtest still
            # recodes it below the cutoff and counts it in nlow.
            perception, upper_perception = thresholds.get(year, unrestricted)
            if upper < low_threshold:
                n_below += 1
                lower, upper = _GBTMIN, low_threshold
            intervals.append(
                FlowInterval(
                    lower=lower,
                    upper=upper,
                    year=year,
                    is_historical=True,
                    perception_threshold=perception,
                    perception_upper=upper_perception,
                )
            )

        for year, flow in self._historical_peaks:
            year = int(year)
            if year in thresholds:
                threshold, upper_perception = thresholds[year]
            else:
                # No period covers this year: the historical period's threshold,
                # or failing that the flood itself, is the best available bound.
                threshold = self._ema_params.historical_threshold or flow
                upper_perception = _PERCEPTION_QMAX
            if flow < low_threshold:
                n_below += 1
                intervals.append(
                    FlowInterval(
                        lower=_GBTMIN,
                        upper=low_threshold,
                        year=year,
                        is_historical=True,
                        perception_threshold=threshold,
                        perception_upper=upper_perception,
                    )
                )
            else:
                intervals.append(
                    FlowInterval.from_historical(
                        flow,
                        year,
                        perception_threshold=threshold,
                        perception_upper=upper_perception,
                    )
                )

        for year, (threshold, upper_perception) in self._gap_year_thresholds().items():
            # siteQT: (Qmin, threshold); gbtest then moves it to (gbtmin, cutoff)
            # when the threshold lies below the low-outlier cutoff.
            below_cutoff = threshold < low_threshold
            n_below += int(below_cutoff)
            intervals.append(
                FlowInterval.from_censored(
                    lower=_GBTMIN if below_cutoff else _PERCEPTION_QMIN,
                    upper=max(threshold, low_threshold),
                    year=year,
                    perception_threshold=threshold,
                    perception_upper=upper_perception,
                )
            )

        self._intervals = sorted(intervals, key=lambda x: x.year)
        self._n_rows_below_cutoff = n_below
        return self._intervals

    def _compute_ema_moments(self, mean_log: float, std_log: float, skew: float) -> "_ExpectedSums":
        """Compute expected moments given current parameter estimates.

        Censored intervals contribute ``E[X^k | tl < X < tu]`` from
        ``flowfreq._p3_moments.m_p3`` -- ``emafit.f``'s ``mP3``, the same
        truncated-moment machinery ``var_mom`` uses (blending an
        incomplete-gamma solution with a Wilson-Hilferty one, rather than
        this method's own former approximation of the same thing), verified
        against the Fortran oracle
        (``tests/fortran_parity/test_fortran_oracles.py::TestMP3Port``).
        Grouped by ``(lower, upper)`` across intervals that share the same
        censoring bounds -- the common case, since every PILF year MGBT
        censors to one threshold shares one group -- so the mpmath-backed
        solve inside ``m_p3`` runs once per distinct group per iteration,
        not once per censored interval.

        Returns
        -------
        _ExpectedSums
            Non-central sums, exactly-observed peaks kept apart from censored
            intervals; see that class for why the split matters.
        """
        from flowfreq._p3_moments import m_p3

        exact = np.zeros(3)
        censored = np.zeros(3)
        n_exact = 0
        groups: Dict[Tuple[float, float], int] = {}

        for interval in self._intervals:
            if not interval.is_censored:
                x = np.log10(interval.lower)
                n_exact += 1
                exact += (x, x**2, x**3)
            else:
                log_lower = (
                    np.log10(interval.lower) if interval.lower > 0 else np.log10(_PERCEPTION_QMIN)
                )
                log_upper = (
                    np.log10(interval.upper)
                    if np.isfinite(interval.upper) and interval.upper > 0
                    else np.log10(_PERCEPTION_QMAX)
                )
                key = (log_lower, log_upper)
                groups[key] = groups.get(key, 0) + 1

        if groups:
            m = np.array([mean_log, std_log**2, skew])
            for (tl, tu), count in groups.items():
                ex, ex2, ex3 = m_p3(tl, tu, m, 3)
                censored += count * np.array([ex, ex2, ex3])

        return _ExpectedSums(
            n=len(self._intervals),
            n_exact=n_exact,
            exact=(float(exact[0]), float(exact[1]), float(exact[2])),
            censored=(float(censored[0]), float(censored[1]), float(censored[2])),
        )

    def _ema_fixed_point(
        self,
        mean_log: float,
        std_log: float,
        skew: float,
        n_regional: float = 0.0,
    ) -> Tuple[float, float, float, bool, int]:
        """Iterate :meth:`_ema_iteration` to convergence, as ``p3est_ema`` does.

        ``p3est_ema`` (``emafit.f:1149``) starts every fit from ``(mean,
        variance, skew) = (0, 1, 0)``, whatever it is fitting, and stops only
        once ``dist_p3`` between successive iterates is at most 1e-10 *and*
        has stopped decreasing -- i.e. at the fixed point's own rounding
        floor. Past 10,000 iterations it averages each iterate with the five
        before it, to break a 2- or 3-cycle. All of that is reproduced here.
        The stopping rule is what matters: this loop used to stop once no
        moment moved by 1e-6, which left the at-site skew ~1e-6 short of the
        fixed point -- the residual that dominated native-vs-``emafitpr``
        differences on every parity record (1e-6 in skew, 1e-3 % in
        quantiles), now 1e-10 and 1e-6 %. ``EMAParameters.max_iterations``/
        ``tolerance`` bound the loop and the ``dist_p3`` test.

        Parameters
        ----------
        mean_log, std_log, skew : float
            Unused: kept for the call signature. ``p3est_ema`` always starts
            from ``(0, 1, 0)``.
        n_regional : float, optional
            Equivalent years of record for the regional skew; 0 fits at-site.

        Returns
        -------
        tuple
            ``(mean, std, skew, converged, iterations)``.
        """
        tolerance = self._ema_params.tolerance
        history: List[Tuple[float, float, float]] = [(0.0, 1.0, 0.0)]  # (mean, var, skew)
        d_prev = 0.0
        converged = False
        iteration = 0
        for iteration in range(1, self._ema_params.max_iterations + 1):
            mean_p, var_p, skew_p = history[-1]
            new_mean, new_std, new_skew = self._ema_iteration(
                mean_p, float(np.sqrt(var_p)), skew_p, n_regional=n_regional
            )
            current = (float(new_mean), float(new_std) ** 2, float(new_skew))
            if iteration + 1 > _P3EST_CYCLE_ITER and len(history) >= 5:
                # emafit.f:1278: eliminate cycles of length 2 or 3
                window = [current] + history[-5:]
                avg = [float(sum(m[j] for m in window) / 6.0) for j in range(3)]
                current = (avg[0], avg[1], avg[2])
            # dist_p3 (emafit.f:1453)
            d = (
                (mean_p - current[0]) ** 2 / current[1]
                + (var_p - current[1]) ** 2 / current[1] ** 2 / 10.0
                + (skew_p - current[2]) ** 2 / 100.0
            )
            history.append(current)
            del history[:-6]
            if d <= tolerance and d >= d_prev:
                converged = True
                break
            d_prev = d
        mean_log, var_log, skew = history[-1]
        return mean_log, float(np.sqrt(var_log)), skew, converged, iteration

    def _perception_threshold_groups(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(nobs, tl, tu): perception-threshold groups in log10 space, var_mom's convention.

        ``nobs[i]`` intervals share the perception-threshold pair
        ``(tl[i], tu[i])`` -- the same grouping ``var_mom``/``mse_ema``
        (``flowfreq._var_mom``/``flowfreq._mse_ema``) and the Fortran parity
        tests use (``tests/fortran_parity/test_fortran_oracles.py::_threshold_groups``).

        This is *not* the observed value interval (``interval.lower``/
        ``interval.upper``, what ``_compute_ema_moments`` uses) -- it is what
        range of flows *could have been perceived* during that interval's
        period, the interval's ``FlowInterval.perception_threshold`` and
        ``FlowInterval.perception_upper``. The reconstruction, verified
        against ``tests/fortran_parity/cases.py::build_emafit_inputs`` (the
        existing reference for this exact mapping): a nonzero
        ``perception_threshold`` means a restricted period -- every interval
        in a year a nonzero perception period covers, observed or censored,
        historical or inside the systematic record, carries that year's
        threshold, as ``siteQT`` gives it -- and gets
        ``(perception_threshold, perception_upper)``; zero means unrestricted
        below and gets ``(QMIN, perception_upper)``. ``perception_upper`` is
        ``QMAX`` unless an upper threshold was declared. Being a low outlier is a censored *value*, not a
        restricted *perception*, so MGBT-censored PILFs keep their year's
        threshold too.

        MGBT is the one exception to "zero means unrestricted": once MGBT
        (or a user override) determines a real low-outlier cutoff
        (``self._ema_params.low_outlier_threshold``), peakfq's own
        ``tlema``/``tuema`` raise the perception threshold of *every* row to
        that cutoff -- not just the flagged PILF years --
        ``tl(i) = max(tl_in(i), gbcrit)`` for all ``i`` in ``gbtest``
        (``emafit.f`` line 1072), confirmed against a direct ``emafitpr``
        call. flowfreq's ``FlowInterval.perception_threshold`` keeps the
        year's declared threshold (it models the low outlier as a censored
        *value*, which is correct for the moment fit itself), so that
        elevation has to be applied here explicitly rather than read off the
        interval. A historical or perception-period interval whose own
        threshold is already above the cutoff is unaffected, as in the
        Fortran.
        """
        low_outlier = self._ema_params.low_outlier_threshold or 0.0
        groups: Dict[Tuple[float, float], int] = {}
        for interval in self._intervals:
            low = max(interval.perception_threshold, low_outlier)
            # gbtest leaves tu alone (`tu(i) = tu_in(i)`); siteQT floors it at Qmin.
            log_tu = float(np.log10(max(interval.perception_upper, _PERCEPTION_QMIN)))
            if low > 0:
                pair = (np.log10(low), log_tu)
            else:
                pair = (np.log10(_PERCEPTION_QMIN), log_tu)
            groups[pair] = groups.get(pair, 0) + 1
        pairs = list(groups)
        nobs = np.array([groups[p] for p in pairs], dtype=float)
        tl = np.array([p[0] for p in pairs], dtype=float)
        tu = np.array([p[1] for p in pairs], dtype=float)
        return nobs, tl, tu

    @staticmethod
    @lru_cache(maxsize=512)
    def _adje_bias_adjustment(
        nobs: Tuple[float, ...],
        tl: Tuple[float, ...],
        tu: Tuple[float, ...],
        mean_log: float,
        var_log: float,
        at_site_skew: float,
        n: int,
    ) -> float:
        """ADJE's censoring inflation, ``mse_ema(censored)/mse_ema(uncensored)``.

        ``emafit.f:3888``'s default ``at_site_option``. TODO.md P3's
        "skew weighting" item: this is the one input standing between
        ``_b17b_skew_mse`` (``mseg()`` alone) and peakfq's actual
        ``as_G_mse``. ``@lru_cache`` for the same reason
        ``_mgbt_pvalue`` has one -- the same fixtures get refit repeatedly
        across a test suite (and, for a Streamlit session re-running a fit
        with different low-outlier thresholds, in real use too) -- and
        because a single call costs a few hundred milliseconds
        (``flowfreq._mse_ema``'s module docstring has the profiling story).
        """
        from flowfreq._mse_ema import mse_ema

        mc = np.array([mean_log, var_log, at_site_skew])
        mse_censored = mse_ema(np.array(nobs), np.array(tl), np.array(tu), mc, kmom=3)
        # emafit.f:1600-1609: the uncensored reference record is n_adj = min(n, 150) years,
        # the same length mseg() is evaluated at. Using n here made the ratio, and with it
        # the at-site skew MSE, too large by about n/150 on a longer record.
        mse_uncensored = mse_ema(
            np.array([float(min(n, 150))]),
            np.array([np.log10(_PERCEPTION_QMIN)]),
            np.array([np.log10(_PERCEPTION_QMAX)]),
            mc,
            kmom=3,
        )
        return mse_censored / mse_uncensored

    def _at_site_skew_mse(
        self, mean_log: float, std_log: float, at_site_skew: float, n: int
    ) -> float:
        """``as_G_mse``: ``mseg_all`` under the fit's ``at_site_option``.

        'B17B' (MGBT found low outliers, ``emafit.f:707``) is ``mseg(n, G)`` over
        the whole record, uncapped; 'ADJE' otherwise (:meth:`_adje_skew_mse`).
        """
        if self._at_site_option == "B17B":
            return _mseg(n, at_site_skew)
        return self._adje_skew_mse(mean_log, std_log, at_site_skew, n)

    def _adje_skew_mse(self, mean_log: float, std_log: float, at_site_skew: float, n: int) -> float:
        """``as_G_mse`` under ADJE: ``bias_adj * mseg(min(n,150), G)``.

        Falls back to ``_b17b_skew_mse`` alone (``bias_adj = 1``, as if
        nothing were censored) if the adjustment can't be computed --
        ``mn2mvarb``'s root-find is not guaranteed to converge on every
        input -- rather than let an ancillary correction fail the whole
        analysis. This is the same posture ``_regional_skew_equivalent_years``
        already takes on ``Wd`` (default to 1, log and move on) when
        ``detrat`` isn't reachable either.
        """
        base = _b17b_skew_mse(n, at_site_skew)
        nobs, tl, tu = self._perception_threshold_groups()
        try:
            bias_adj = self._adje_bias_adjustment(
                tuple(nobs),
                tuple(tl),
                tuple(tu),
                float(mean_log),
                float(std_log) ** 2,
                float(at_site_skew),
                int(n),
            )
        except Exception:
            logger.warning(
                "ADJE censoring bias adjustment failed; using mseg() alone (bias_adj=1)",
                exc_info=True,
            )
            return base
        return bias_adj * base

    @staticmethod
    @lru_cache(maxsize=512)
    def _detrat_wd(
        nobs: Tuple[float, ...],
        tl: Tuple[float, ...],
        tu: Tuple[float, ...],
        mean_log: float,
        var_log: float,
        at_site_skew: float,
        n: int,
    ) -> float:
        """``Wd``, the Halloween determinant ratio (``flowfreq._detrat.detrat``).

        Unlike ``mse_ema``, ``detrat`` takes the fit's real (unshifted)
        mean and the real (unshifted) perception thresholds directly --
        ``var_mom``'s internal recentring to mean 0 is a convenience for
        its own quadrature, not something ``detrat`` needs or reproduces.
        ``@lru_cache`` for the same reason ``_adje_bias_adjustment`` has
        one.
        """
        from flowfreq._detrat import detrat

        mc = np.array([mean_log, var_log, at_site_skew])
        return detrat(mc, n, np.array(nobs), np.array(tl), np.array(tu))

    def _regional_skew_equivalent_years(
        self, mean_log: float, std_log: float, at_site_skew: float, n: int
    ) -> float:
        """Equivalent years of record for the regional skew, ``nG``.

        Griffis and others (2004) equation 2, as ``p3est_ema`` computes it
        (``emafit.f``, line 1194)::

            nG = n * Wd * as_G_mse / r_G_mse

        ``Wd`` is the weighting factor chosen by ``wght_opt_n``. This
        implements HWN, peakfq's default, whose rule is at ``emafit.f`` line
        763: the Halloween determinant ratio applies only when the at-site
        skew is at least 0.04 in magnitude, and reduces to 1 below that.
        Above that floor, ``Wd`` comes from ``flowfreq._detrat.detrat``
        (TODO.md P3's other open item, now closed) -- falls back to
        ``Wd = 1`` (the INV weighting option rather than HWN) with a
        logged warning if that fails, the same posture ``_adje_skew_mse``
        takes on ``mse_ema``.

        ``as_G_mse`` is ADJE's censoring-adjusted skew MSE (``_adje_skew_mse``),
        not ``mseg()`` alone -- see TODO.md P3's "skew weighting" item.

        Parameters
        ----------
        mean_log, std_log : float
            At-site fit, needed for the censoring bias adjustment.
        at_site_skew : float
            Skew from the at-site fit.
        n : int
            Number of intervals.

        Returns
        -------
        float
            ``nG``, or 0.0 when no weighting applies -- no regional skew, a
            generalized skew (MSE 0), or station-only (MSE >= 1e10).
        """
        if self._regional_skew is None or self._regional_skew_mse is None:
            return 0.0
        r_g_mse = self._regional_skew_mse
        if r_g_mse <= 0.0 or r_g_mse >= 1e10:
            return 0.0
        wd = 1.0
        if abs(at_site_skew) >= _HWN_SKEW_FLOOR:
            nobs, tl, tu = self._perception_threshold_groups()
            try:
                wd = self._detrat_wd(
                    tuple(nobs),
                    tuple(tl),
                    tuple(tu),
                    float(mean_log),
                    float(std_log) ** 2,
                    float(at_site_skew),
                    int(n),
                )
            except Exception:
                logger.warning(
                    "detrat failed to compute the Halloween determinant ratio; using Wd = 1",
                    exc_info=True,
                )
                wd = 1.0
        as_g_mse = self._at_site_skew_mse(mean_log, std_log, at_site_skew, n)
        return n * wd * as_g_mse / r_g_mse

    def _pseudo_record_length(
        self, mean_log: float, std_log: float, at_site_skew: float, n_systematic: int, n: int
    ) -> Optional[float]:
        """peakfq's pseudo effective record length, ``as_G_PRL_o``.

        ``emafit.f:758``: ``eff_n * as_G_mse_Syst / as_G_mse``, where ``eff_n``
        is the systematic count (at least 10), ``as_G_mse_Syst`` is ``mseg_all``
        for ``eff_n`` uncensored years, and ``as_G_mse`` is the censoring-aware
        at-site skew MSE. A diagnostic only -- nothing downstream uses it -- so a
        failure logs and returns ``None`` rather than failing the fit.
        """
        from flowfreq._var_emab import _mseg_all

        eff_n = float(max(n_systematic, 10))
        try:
            mse_syst = _mseg_all(
                np.array([eff_n]),
                np.array([-99.0]),
                np.array([99.0]),
                np.array([0.0, float(std_log) ** 2, float(at_site_skew)]),
                self._at_site_option,
            )
            mse = self._at_site_skew_mse(mean_log, std_log, at_site_skew, n)
            return eff_n * mse_syst / mse
        except Exception:
            logger.warning("Could not compute the pseudo effective record length", exc_info=True)
            return None

    def _ema_iteration(
        self,
        mean_log: float,
        std_log: float,
        skew: float,
        n_regional: float = 0.0,
    ) -> Tuple[float, float, float]:
        """Perform one EMA iteration, following ``moms_p3``.

        Parameters
        ----------
        mean_log, std_log, skew : float
            Current parameter estimates.
        n_regional : float, optional
            Equivalent years of record for the regional skew (``nG`` in the
            Fortran). Zero gives the at-site fit.

        Returns
        -------
        tuple of float
            Updated ``(mean, std, skew)``.

        Notes
        -----
        Transcribed from ``moms_p3`` (``vendor/peakfqr/src/emafit.f``, line
        1344), whose closing lines are::

            moms(2) = ( c2*s_e(2) + s_c(2) )/n
            moms(3) = (c3*s_e(3) + s_c(3) + nG*rG*moms(2)**1.5) /
                      ((n + nG)*moms(2)**1.5)

        Two things follow that this method used to get wrong. The bias
        corrections c2 and c3 apply to the exact peaks only -- not just in
        which sums they touch (``s_e``, never ``s_c``), but in their own
        magnitude: ``n_bcf`` in the Fortran is the exact-peak count
        (``n_e``, ``emafit.f:1408`` -- the vendored default is ``bcf=1997``,
        Cohn et al.; the ``bcf=2004`` Griffis alternative that would use the
        *total* record length is compiled out, ``emafit.f:3898-3899``), not
        the interval count ``n`` the surrounding sums (and ``nG``'s
        denominator, ``(n + nG)``) use. And the regional skew enters *here*,
        inside the fixed point, as ``nG`` pseudo-observations at value
        ``rG`` -- it is not a weighted average taken after the fit converges.
        That distinction is the whole difference: because the skew feeds the
        P3 distribution used to compute the next round of expected moments,
        weighting inside the loop moves the mean and variance as well.
        """
        sums = self._compute_ema_moments(mean_log, std_log, skew)
        n = sums.n
        n_bcf = sums.n_exact

        total_1 = sums.total[0]
        new_mean = total_1 / n

        (se2, se3), (sc2, sc3) = sums.central(new_mean)
        c2 = n_bcf / (n_bcf - 1.0)
        var = (c2 * se2 + sc2) / n
        new_std = np.sqrt(max(var, 1e-10))

        if n_bcf > 2:
            c3 = n_bcf**2 / ((n_bcf - 1.0) * (n_bcf - 2.0))
            sigma3 = new_std**3
            rg = self._regional_skew if self._regional_skew is not None else 0.0
            new_skew = (c3 * se3 + sc3 + n_regional * rg * sigma3) / ((n + n_regional) * sigma3)
            # emafit.f's momsadj (line 1487), applied to every iterate (line 1273): the
            # skew never goes below -1.41, and there is no upper bound. Without the floor
            # a strongly negative record converged to skews near -3 and a curve whose
            # upper bound sat below its own largest peak.
            new_skew = max(float(new_skew), EMA_MIN_SKEW)
        else:
            new_skew = skew

        return new_mean, new_std, new_skew

    # Memoized because it is pure and expensive: a scipy.integrate.quad over the
    # beta-order-statistic integrand, ~85 ms a call, and MGBT is ~99% of the
    # wall time of a run_analysis() on a typical record.
    #
    # It buys nothing inside a single analysis. All 22 keys one run_analysis()
    # generates are distinct -- measured, not assumed -- so the hit rate there
    # is 0%. It pays only where the same fit repeats: 66 calls over 22 distinct
    # keys across three identical analyses, a 67% hit rate. That is the test
    # suite's access pattern, not a user's. Treat this as a suite-speed lever,
    # not a performance fix.
    #
    # Decorator order is load-bearing: staticmethod must be outermost. Before
    # Python 3.10 a staticmethod object is not callable, so lru_cache above
    # staticmethod would wrap something it cannot call and break collection on
    # the 3.9 matrix job.
    @staticmethod
    @lru_cache(maxsize=4096)
    def _mgbt_pvalue(n: int, r: int, w: float) -> float:
        """Exact MGBT p-value via GGBCRITP algorithm (peakfqr/probfun.f).

        Direct Python translation of the GGBCRITP/FGGB Fortran functions.
        Integrates over the distribution of the r-th normal order statistic
        using the non-central t-distribution to compute
        P(W(r) ≤ w | H0: data are iid standard normal).

        Reference: Cohn et al. (2013), probfun.f lines 1629–1750.

        Parameters
        ----------
        n : int
            Total sample size passed to MGBT (including zero-coded values).
        r : int
            1-based rank of the candidate outlier (r=1 = smallest).
        w : float
            Test statistic W(r) = (ZT(r) − mean(upper)) / sqrt(var(upper)).

        Returns
        -------
        float
            One-sided p-value in [0, 1].  Small values indicate a low outlier.
        """
        nc = n - r  # size of upper (conditioning) sample
        if nc < 2:
            return 1.0

        def _fggb(pzr: float) -> float:
            """Integrand: conditional p-value given the order-statistic draw."""
            if pzr <= 0.0 or pzr >= 1.0:
                return 0.0
            # r-th order statistic value via beta → normal transform
            pr = float(_beta_ppf(np.array([pzr]), np.array([r]), np.array([n + 1 - r]))[0])
            if pr <= 0.0 or pr >= 1.0:
                return 0.0
            zr = float(_norm_ppf(np.array([pr]))[0])
            if not np.isfinite(zr):
                return 0.0

            # Truncated-normal moments of the upper (nc) observations
            h = float(_norm_pdf(np.array([zr]))[0]) / max(1e-10, 1.0 - pr)
            ex1 = h
            ex2 = 1.0 + h * zr
            ex3 = 2.0 * ex1 + h * zr**2
            ex4 = 3.0 * ex2 + h * zr**3

            mu_m = ex1
            mu_s2 = ex2 - ex1**2
            if mu_s2 <= 0.0:
                return 0.0

            var_m = mu_s2 / nc
            var_s2 = (
                ex4 - 4 * ex3 * ex1 + 6 * ex2 * ex1**2 - 3 * ex1**4 - mu_s2**2
            ) / nc + 2.0 / ((nc - 1.0) * nc) * mu_s2**2
            if var_s2 <= 0.0:
                return 0.0

            # Gamma approximation to the distribution of S (upper std dev)
            alpha_g = mu_s2**2 / var_s2
            beta_g = mu_s2 / alpha_g
            cov_ms2 = (ex3 - 3 * ex2 * ex1 + 2 * ex1**3) / np.sqrt(nc * (nc - 1.0))
            mu_s = np.sqrt(beta_g) * np.exp(gammaln(alpha_g + 0.5) - gammaln(alpha_g))
            cov_ms = cov_ms2 / (2.0 * mu_s)
            var_s = mu_s2 - mu_s**2
            if var_s <= 0.0:
                return 0.0

            # Non-central t parameters (Fortran FGGB lines 1741-1748)
            lambda_ = cov_ms / var_s
            eta_p = w + lambda_
            mu_mp = mu_m - lambda_ * mu_s
            var_mp = var_m - cov_ms**2 / var_s
            if var_mp <= 0.0:
                return 0.0

            df = 2.0 * alpha_g
            ncp = (mu_mp - zr) / np.sqrt(var_mp)
            q = -np.sqrt(mu_s2 / var_mp) * eta_p

            # Match Fortran FP_TNC_CDF (probfun.f lines 1341-1350):
            # when NU > 20, use Abramowitz & Stegun p.949 normal approximation
            if df > 20.0:
                z_approx = (q * (1.0 - 1.0 / (4.0 * df)) - ncp) / np.sqrt(1.0 + q**2 / (2.0 * df))
                tnc_cdf = float(_norm_cdf(np.array([z_approx]))[0])
            else:
                tnc_cdf = float(stats.nct.cdf(q, df, ncp))
            return 1.0 - tnc_cdf

        try:
            result, _ = _quad(_fggb, 0.0, 1.0, limit=50, epsabs=1e-4, epsrel=1e-4)
            return float(np.clip(result, 0.0, 1.0))
        except Exception:
            return 1.0

    def _multiple_grubbs_beck(
        self, user_threshold: Optional[float] = None
    ) -> Tuple[float, int, List[float]]:
        """Perform Multiple Grubbs-Beck test for low outliers.

        Implements the three-sweep MGBT algorithm following Cohn et al. (2013)
        and the Fortran MGBTP routine in peakfqr/probfun.f.

        Test statistic for rank i (1-based, ascending):
            W(i) = (ZT(i) - mean(ZT[i+1..N])) / sqrt(var(ZT[i+1..N]))

        Three sweeps determine the number of low outliers:
          1. Outward sweep from median, α = 0.005 → J1
          2. Inward sweep from J1, α = 0.0   → J2 (= J1 in practice)
          3. Zeroin sweep from minimum, α = 0.1  → J3
        Result = MAX(J1, J2, J3).

        Parameters
        ----------
        user_threshold : float, optional
            User-supplied override.  When provided and > 0, skips the
            statistical test and uses this value directly.

        Returns
        -------
        tuple
            (threshold_cfs, n_low_outliers, pilf_flow_list)
        """
        # User override takes precedence
        if user_threshold is not None and user_threshold > 0:
            # Zeros are always below any positive threshold
            zero_pilf: List[float] = [0.0] * self._n_zeros
            nonzero_pilf = sorted([f for f in self._peak_flows if f < user_threshold])
            pilf = zero_pilf + nonzero_pilf
            # gbtest's sample also holds the qualifying less-than values.
            flagged = len(pilf) + sum(1 for u in self._less_than_uppers() if u < user_threshold)
            return float(user_threshold), flagged, pilf

        # Include zero-flow years as log10(1e-88) = -88, matching Fortran MGBTP
        # which uses MAX(1D-88,X) before LOG10 (probfun.f line 1547).  Zeros must
        # be present in the test so that their extreme low values push the MGBT
        # sweep into the non-zero range and produce the correct threshold.
        log_zeros = np.full(self._n_zeros, np.log10(1e-88))
        # gbtest (emafit.f lines 966-978) also counts a censored, non-historic
        # year as a systematic observation, at its upper bound, when that bound is
        # no larger than the smallest exact systematic peak -- zeros included, so
        # never when there is a zero: a perception-period gap year or an interval
        # peak whose upper bound lies at or below every observed peak.
        less_than = self._less_than_uppers()
        log_flows_for_mgbt = np.concatenate([self.log_flows, np.log10(less_than), log_zeros])
        n = len(log_flows_for_mgbt)

        # Need at least 5 observations for a meaningful test
        if n < 5:
            return 0.0, 0, []

        # Sort ascending (zt[0] = smallest, zt[n-1] = largest)
        zt = np.sort(log_flows_for_mgbt)

        # Median position (Fortran N/2, integer division)
        n2 = n // 2

        # ── Compute W(i) and p-values for i = N2 down to 1 (1-based) ──────
        # Initial accumulator: ZT(N2+2) to ZT(N) in Fortran 1-based
        # = zt[n2+1] to zt[n-1] in Python 0-based
        s1 = float(np.sum(zt[n2 + 1 :]))
        s2 = float(np.sum(zt[n2 + 1 :] ** 2))

        pvalues = np.ones(n2 + 1)  # 1-indexed; pvalues[0] unused

        for i_f in range(n2, 0, -1):  # Fortran I = N2 down to 1
            # Add ZT(I+1) = zt[i_f] (0-based) to the upper accumulator
            s1 += zt[i_f]
            s2 += zt[i_f] ** 2
            nc = n - i_f  # number of upper observations (I+1 to N)

            if nc < 2:
                pvalues[i_f] = 1.0
                continue

            xm = s1 / nc
            xv = (s2 - nc * xm**2) / (nc - 1)

            if xv <= 0.0:
                pvalues[i_f] = 1.0
                continue

            # ZT(I) = zt[i_f - 1] (0-based)
            w_i = (zt[i_f - 1] - xm) / np.sqrt(xv)
            # float() keeps the cache key a plain float rather than a
            # numpy scalar, so repeats of the same fit land on one entry.
            pvalues[i_f] = self._mgbt_pvalue(int(n), i_f, float(w_i))

        # ── Three sweeps ────────────────────────────────────────────────────
        alpha_out = 0.005  # outward sweep
        alpha_in = 0.0  # inward sweep  (always = J1 with Alphain=0)
        alpha_zero_in = 0.1  # zeroin sweep

        # Step 1: Outward sweep – largest i from N2 to 1 where p < alpha_out
        j1 = 0
        for i_f in range(n2, 0, -1):
            if pvalues[i_f] < alpha_out:
                j1 = i_f
                break

        # Step 2: Inward sweep – first i from j1+1 to N2 where p >= alpha_in
        j2 = j1
        for i_f in range(j1 + 1, n2 + 1):
            if pvalues[i_f] >= alpha_in:
                j2 = i_f - 1
                break

        # Step 3: Zeroin sweep – first i from 1 to N2 where p >= alpha_zero_in
        j3 = n2  # fallback: all below-median positions would be outliers
        for i_f in range(1, n2 + 1):
            if pvalues[i_f] >= alpha_zero_in:
                j3 = i_f - 1
                break

        n_low_outliers = max(j1, j2, j3)

        if n_low_outliers == 0:
            return 0.0, 0, []

        # Threshold = flow of the first NON-outlier (Fortran: qs(gbnlow+1))
        # zt is 0-based; the n_low_outliers smallest are outliers
        # Returned as the original flow, not 10**zt: the log round-trip is not
        # exact (10**log10(5.0) == 5.000000000000001), and the interval builder
        # censors `flow < threshold`, so a peak sitting exactly on the cutoff --
        # which gbtest keeps (emafit.f: `qu .lt. gbcrit`, same log value) --
        # would be censored too. Seen at WY/MT 06328900 (5.0 cfs) and 06326960.
        candidates = np.concatenate([self._peak_flows, np.asarray(less_than, dtype=float)])
        threshold = float(candidates[np.argmin(np.abs(np.log10(candidates) - zt[n_low_outliers]))])
        # Zeros are coded as log10(1e-88) = -88 in zt; restore them as 0.0
        pilf = [0.0 if zt[k] < -80.0 else 10.0 ** zt[k] for k in range(n_low_outliers)]

        return threshold, n_low_outliers, pilf

    def run_analysis(self) -> FrequencyResults:
        """Run EMA flood frequency analysis."""
        log_flows = self.log_flows
        n = self.n

        mean_log = np.mean(log_flows)
        std_log = np.std(log_flows, ddof=1)
        skew_station = n * np.sum((log_flows - mean_log) ** 3) / ((n - 1) * (n - 2) * std_log**3)
        skew_station = float(np.clip(skew_station, -MAX_ABS_SKEW, MAX_ABS_SKEW))

        low_threshold, n_mgbt_outliers, pilf_flows = self._multiple_grubbs_beck(
            user_threshold=self._user_low_outlier_threshold
        )
        self._ema_params.low_outlier_threshold = low_threshold
        # emafit.f:707: `if(gbthrsh0 .le. -6 .and. nlow .gt. 0) at_site_std = "B17B"`.
        # MGBT computed the threshold (no user override) and found low outliers:
        # peakfq's "temporary fix" drops the ADJE censoring adjustment, because
        # MGBT's data-driven censoring pushes the skew toward zero and a fixed-
        # censoring first-order MSE would overstate its uncertainty.
        mgbt_computed = not (
            self._user_low_outlier_threshold is not None and self._user_low_outlier_threshold > 0
        )
        # nlow here is gbtest's row count, but it is positive exactly when MGBT
        # flagged something: a positive cutoff always has a flagged value under it.
        self._at_site_option = "B17B" if mgbt_computed and n_mgbt_outliers > 0 else "ADJE"

        self._build_flow_intervals(low_threshold)

        # Two fits, as the Fortran runs two p3est_ema calls (emafit.f:754-800):
        # the at-site fit first, because its skew sets the MSE that decides how
        # much weight the regional skew gets, then the fit that carries it.
        mean_log, std_log, skew_station, converged, iteration = self._ema_fixed_point(
            mean_log, std_log, skew_station
        )
        at_site_iterations = iteration
        at_site_moments = (mean_log, std_log, skew_station)

        n_systematic = sum(1 for i in self._intervals if i.is_systematic and not i.is_censored)
        n_historical = sum(1 for i in self._intervals if i.is_historical)
        n_censored = sum(1 for i in self._intervals if i.is_censored)
        n_intervals = len(self._intervals)

        skew_weighted: Optional[float] = None
        n_regional = self._regional_skew_equivalent_years(
            mean_log, std_log, skew_station, n_intervals
        )
        if n_regional > 0.0:
            mean_log, std_log, skew_weighted, converged, iteration = self._ema_fixed_point(
                mean_log, std_log, skew_station, n_regional=n_regional
            )
        elif self._regional_skew is not None and self._regional_skew_mse is not None:
            # Generalized skew (MSE 0) or station-only: no weighting to do, but
            # _compute_skew_weighting still reports what B17C would combine.
            skew_weighted, _ = self._compute_skew_weighting(skew_station, n_effective=n_intervals)

        skew_used = skew_weighted if skew_weighted is not None else skew_station

        # For the skew's *variance* (used to widen confidence intervals), use
        # the count of actual observations (systematic + historical) instead.
        # Using n_intervals here would understate skew uncertainty, since
        # censored intervals contribute much less information about skew than
        # true observations do.
        n_observed = n_systematic + n_historical
        _, skew_used_mse = self._compute_skew_weighting(skew_station, n_effective=n_observed)

        self._results = FrequencyResults(
            n_peaks=len(self._intervals),
            n_systematic=n_systematic,
            n_historical=n_historical,
            n_censored=n_censored,
            n_low_outliers=self._n_rows_below_cutoff,
            n_mgbt_outliers=n_mgbt_outliers,
            mean_log=mean_log,
            std_log=std_log,
            skew_station=skew_station,
            skew_regional=self._regional_skew,
            skew_weighted=skew_weighted,
            skew_used=skew_used,
            skew_used_mse=skew_used_mse,
            low_outlier_threshold=low_threshold,
            mgb_critical_value=grubbs_beck_critical_value(n),
            method=AnalysisMethod.EMA,
            # _ema_fixed_point already returns a 1-based count; on a weighted
            # fit this is the second pass's, the one that produced the moments
            # reported here.
            ema_iterations=iteration,
            ema_converged=converged,
            n_zeros=self._n_zeros,
            pilf_flows=pilf_flows,
            pseudo_record_length=self._pseudo_record_length(
                *at_site_moments, n_systematic, n_intervals
            ),
        )

        self._results.quantiles = self.compute_quantiles()
        self._results.confidence_limits = self.compute_confidence_limits()
        self._results.ci_method = self._results.confidence_limits.attrs.get("ci_method")

        return self._results

    @staticmethod
    @lru_cache(maxsize=512)
    def _cohn_confidence_bounds(
        nobs: Tuple[float, ...],
        tl: Tuple[float, ...],
        tu: Tuple[float, ...],
        mean_log: float,
        var_log: float,
        skew: float,
        pq: Tuple[float, ...],
        eps: float,
        r_g_mse: float,
        at_site_option: str = "ADJE",
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, str]:
        """``(ci_low, ci_high, var_yp, ci_method)`` in log10 space from ``var_emab``.

        ``var_yp`` is ``cv_yp_syp[:, 0, 0]``, the variance of each log10
        quantile estimate (``emafit.f``'s ``var_est``). ``ci_method`` is
        :data:`CI_ASYMMETRIC`, or :data:`CI_ASYMMETRIC_UNCONVERGED` when one of
        its ``mn2mvarb`` solves stopped short of converging, as peakfq's can.

        ``@lru_cache`` for the same reason ``_adje_bias_adjustment``/
        ``_detrat_wd`` have one -- this is the most expensive piece in the
        whole ``var_mom`` port (nine ``regmoms`` calls, each a full
        ``var_mom``/``mn2mvarb`` solve) and repeated fits of the same
        fixture are common.
        """
        from flowfreq._mse_ema import solve_log
        from flowfreq._var_emab import var_emab

        mc = np.array([mean_log, var_log, skew])
        solves = solve_log()
        solves.clear()
        _, cv_yp_syp, cil, cih, _ = var_emab(
            np.array(nobs),
            np.array(tl),
            np.array(tu),
            mc,
            np.array(pq),
            eps,
            r_g_mse=r_g_mse,
            at_site_option=at_site_option,
        )
        method = CI_ASYMMETRIC_UNCONVERGED if "newton-unconverged" in solves else CI_ASYMMETRIC
        return cil, cih, np.asarray(cv_yp_syp[:, 0, 0], dtype=float), method

    def compute_confidence_limits(
        self, aep: Optional[np.ndarray] = None, confidence: float = 0.90
    ) -> pd.DataFrame:
        """Confidence limits, preferring Cohn's asymmetric CI shape over the base class's.

        ``FloodFrequencyAnalysis.compute_confidence_limits`` forms
        ``log_Q +/- z*se``, symmetric by construction (TODO.md P3's
        confidence-interval-shape defect). ``flowfreq._var_emab.var_emab``
        (``emafit.f``'s ``VAR_EMAB``/``regmoms``/``ci_ema_m3b``) reproduces
        peakfq 8.1.0's own asymmetric bounds instead, verified against the
        Fortran oracle to ~1e-5 relative on Big Sandy and Powder River (see
        ``tests/fortran_parity/test_fortran_oracles.py::TestVarEmabPort``).
        Falls back to the symmetric formula -- the same posture
        ``_adje_skew_mse``/``_regional_skew_equivalent_years`` already take
        on their own ADJE/``detrat`` calls -- if ``var_emab`` raises for any
        reason, rather than let an ancillary correction fail the whole
        analysis.

        Last comes ``emafitpr``'s monotone step (``emafit.f:485-491``,
        :func:`_emafit_monotone_step`), applied with the AEPs sorted as
        ``emafitpr`` has them, so the limits do not depend on the order *aep* is
        given in. The step depends on which AEPs are asked for, as peakfq's does:
        it works outward from the middle of the list.
        """
        base = super().compute_confidence_limits(aep, confidence)
        assert self._results is not None  # the base class ran the analysis
        if aep is None:
            aep = self.STANDARD_AEP

        from flowfreq._var_emab import NO_REGIONAL_INFO

        nobs, tl, tu = self._perception_threshold_groups()
        r_g_mse = (
            self._regional_skew_mse if self._regional_skew_mse is not None else NO_REGIONAL_INFO
        )
        pq = 1.0 - np.asarray(aep, dtype=float)
        skew = float(self._results.skew_used)
        # Bound for the closure, where mypy does not carry the assert's narrowing.
        mean_log, var_log = float(self._results.mean_log), float(self._results.std_log) ** 2

        def bounds(g: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, str]:
            return self._cohn_confidence_bounds(
                tuple(nobs),
                tuple(tl),
                tuple(tu),
                mean_log,
                var_log,
                g,
                tuple(pq),
                float(confidence),
                float(r_g_mse),
                self._at_site_option,
            )

        try:
            if abs(skew) > _CI_SKEWMIN:
                cil, cih, var, method = bounds(skew)
            else:
                # emafit.f section 4.2 (lines 822-850): for skews close to zero the
                # Fortran runs var_emab at -skewmin and +skewmin and interpolates
                # the bounds linearly in skew, preserving mean and variance, rather
                # than evaluating var_emab at the near-zero skew itself.
                cil_neg, cih_neg, _, method_neg = bounds(-_CI_SKEWMIN)
                cil_pos, cih_pos, var, method = bounds(_CI_SKEWMIN)
                if method_neg != CI_ASYMMETRIC:
                    method = method_neg
                # var_est is not interpolated: emafit.f overwrites cv_yp_syp with
                # the second (+skewmin) call and returns that (lines 836-856).
                wt = (skew + _CI_SKEWMIN) / (2.0 * _CI_SKEWMIN)
                cil = (1.0 - wt) * cil_neg + wt * cil_pos
                cih = (1.0 - wt) * cih_neg + wt * cih_pos
        except Exception:
            logger.warning(
                "Cohn asymmetric CI shape (var_emab) failed; using the symmetric approximation",
                exc_info=True,
            )
            base.attrs["ci_method"] = CI_SYMMETRIC_FALLBACK
            return base

        # emafit.f:485-491, emafitpr's last step on the limits.
        aep_arr = np.asarray(aep, dtype=float)
        base["lower_5pct"] = 10.0 ** _emafit_monotone_step(cil, aep_arr)
        base["upper_5pct"] = 10.0 ** _emafit_monotone_step(cih, aep_arr)
        base["variance_log"] = var
        base.attrs["ci_method"] = method
        return base

    def _site_rows(self) -> List[FlowInterval]:
        """``siteQT``'s rows for this record, before any low-outlier censoring.

        What peakfq hands ``plotPosHS`` for the plotting positions
        (``vendor/peakfqr/R/main.R``). Built as :meth:`_build_flow_intervals` builds
        them with no cutoff, without touching the fit's own rows or its counts.
        """
        saved = (self._intervals, self._n_rows_below_cutoff)
        try:
            return self._build_flow_intervals(0.0, quiet=True)
        finally:
            self._intervals, self._n_rows_below_cutoff = saved

    @property
    def intervals(self) -> List[FlowInterval]:
        """A copy of the flow intervals the EMA fit used."""
        return self._intervals.copy()

    def get_perception_thresholds_table(self) -> pd.DataFrame:
        """
        Generate a perception thresholds table similar to HEC-SSP.

        Returns a DataFrame with columns:
        - Start Year: Beginning of the perception period
        - End Year: End of the perception period
        - Low Threshold (cfs): Minimum detectable flow (0 = no lower limit)
        - High Threshold (cfs): Maximum detectable flow (inf = no upper limit)
        - Comments: Description of the record type

        Returns
        -------
        pd.DataFrame
            Perception thresholds table in HEC-SSP format
        """
        if not self._intervals:
            self._build_flow_intervals(self._ema_params.low_outlier_threshold or 0.0)

        # Build perception periods from intervals and parameters
        periods = []

        # Get systematic record period
        sys_start = self._ema_params.systematic_start
        sys_end = self._ema_params.systematic_end
        low_outlier_thresh = self._ema_params.low_outlier_threshold or 0.0

        # Historical period (if exists)
        if self._ema_params.historical_start and self._ema_params.historical_threshold:
            hist_start = self._ema_params.historical_start
            hist_end = self._ema_params.historical_end or (sys_start - 1)
            hist_threshold = self._ema_params.historical_threshold

            periods.append(
                {
                    "Start Year": hist_start,
                    "End Year": hist_end,
                    "Low Threshold (cfs)": hist_threshold,
                    "High Threshold (cfs)": np.inf,
                    "Comments": "Historical Record",
                }
            )

        # Systematic record - check for gaps and different thresholds
        # Group consecutive years with same perception thresholds
        systematic_intervals = [
            i for i in self._intervals if i.is_systematic and sys_start <= i.year <= sys_end
        ]

        if systematic_intervals:
            # Sort by year
            systematic_intervals.sort(key=lambda x: x.year)

            # For systematic record, perception is typically 0 to infinity
            # unless there are low outlier thresholds
            periods.append(
                {
                    "Start Year": sys_start,
                    "End Year": sys_end,
                    "Low Threshold (cfs)": 0.0,
                    "High Threshold (cfs)": np.inf,
                    "Comments": "Systematic Record",
                }
            )

        # Check for explicitly defined perception thresholds
        for (start, end), (threshold, upper) in self._threshold_pairs.items():
            periods.append(
                {
                    "Start Year": start,
                    "End Year": end,
                    "Low Threshold (cfs)": threshold,
                    "High Threshold (cfs)": np.inf if upper >= _PERCEPTION_QMAX else upper,
                    "Comments": "User-Defined Threshold",
                }
            )

        # Add low outlier censoring info if applicable
        if low_outlier_thresh > 0 and self._results and self._results.n_low_outliers > 0:
            # Find years with low outliers
            low_outlier_years = [
                i.year for i in self._intervals if i.is_censored and i.upper <= low_outlier_thresh
            ]
            if low_outlier_years:
                periods.append(
                    {
                        "Start Year": min(low_outlier_years),
                        "End Year": max(low_outlier_years),
                        "Low Threshold (cfs)": low_outlier_thresh,
                        "High Threshold (cfs)": np.inf,
                        "Comments": f"Low Outlier Censoring ({len(low_outlier_years)} years)",
                    }
                )

        # Sort periods by start year
        periods.sort(key=lambda x: cast(float, x["Start Year"]))

        # Create DataFrame
        df = pd.DataFrame(periods)

        # Format High Threshold for display
        if not df.empty:
            df["High Threshold (cfs)"] = df["High Threshold (cfs)"].apply(
                lambda x: "Infinity" if np.isinf(x) else f"{x:,.0f}"
            )
            df["Low Threshold (cfs)"] = df["Low Threshold (cfs)"].apply(
                lambda x: f"{x:,.0f}" if x > 0 else "0"
            )

        return df


class Bulletin17C:
    """
    Unified interface for Bulletin 17C flood frequency analysis.

    Allows selection between Method of Moments (MOM) and Expected
    Moments Algorithm (EMA) methods.

    The record arguments are :class:`ExpectedMomentsAlgorithm`'s, and both
    engines (``run_analysis(engine=...)``) receive all of them. In particular:

    * ``perception_thresholds`` maps ``(start_wy, end_wy)`` to a lower bound
      (a float, no upper limit) or a ``(lower, upper)`` pair, ``siteQT``'s
      ``(tl, tu)``.
    * ``interval_peaks`` lists systematic years whose peak is known only to
      lie in ``(lower_cfs, upper_cfs)`` -- ``(wy, 0, q)`` for "less than q",
      ``(wy, q, inf)`` for "greater than q". EMA only.
    * ``historical_interval_peaks`` is the same for historic peaks (a code 7
      peak that is also code 4 or 8): ``siteQT``'s interval row with
      ``dtype = 1``. Kept apart from ``interval_peaks`` as
      ``historical_peaks`` is kept apart from ``peak_flows``, so each
      argument's tuple shape stays one meaning. EMA only.

    Examples
    --------
    >>> b17c = Bulletin17C(peak_flows)
    >>> results = b17c.run_analysis(method='mom')

    >>> b17c = Bulletin17C(peak_flows, regional_skew=-0.05, regional_skew_mse=0.12)
    >>> results = b17c.run_analysis(method='ema')

    >>> b17c = Bulletin17C(
    ...     peak_flows,
    ...     water_years,
    ...     interval_peaks=[(2008, 0.0, 2.0), (2021, 407.0, float("inf"))],
    ...     perception_thresholds={(1974, 2022): 0.0, (2021, 2021): (23.5, 407.0)},
    ... )
    """

    def __init__(
        self,
        peak_flows: np.ndarray,
        water_years: Optional[np.ndarray] = None,
        regional_skew: Optional[float] = None,
        regional_skew_mse: Optional[float] = None,
        historical_peaks: Optional[List[Tuple[int, float]]] = None,
        perception_thresholds: Optional[Mapping[Tuple[int, int], PerceptionBound]] = None,
        ema_params: Optional[EMAParameters] = None,
        user_low_outlier_threshold: Optional[float] = None,
        interval_peaks: Optional[List[Tuple[int, float, float]]] = None,
        historical_interval_peaks: Optional[List[Tuple[int, float, float]]] = None,
    ):
        if water_years is not None:
            _require_whole_years(np.asarray(water_years))
        _require_one_nonnegative_peak_per_year(peak_flows, water_years, historical_peaks)
        # A negative MSE (emafitpr's generalized skew) is checked by run_analysis: the
        # Fortran engine takes it, and psf_convert passes it for SkewOpt Generalized.
        _require_regional_skew_pair(regional_skew, regional_skew_mse, generalized_ok=True)
        self._peak_flows = np.array(peak_flows)
        self._interval_peaks = interval_peaks
        self._historical_interval_peaks = historical_interval_peaks
        self._water_years = water_years
        self._regional_skew = regional_skew
        self._regional_skew_mse = regional_skew_mse
        self._historical_peaks = historical_peaks
        self._perception_thresholds = perception_thresholds
        self._ema_params = ema_params
        self._user_low_outlier_threshold = user_low_outlier_threshold

        self._analyzer: Optional[FloodFrequencyAnalysis] = None
        self._results: Optional[FrequencyResults] = None
        self._engine: str = "native"
        # Populated only when engine="fortran" -- the live ReferenceResult and
        # the arrays it was built from, kept so compute_quantiles/
        # compute_confidence_limits can re-invoke emafitpr at a different AEP
        # list afterward (see run_analysis's docstring for why that needs a
        # fresh Fortran call rather than a K-factor recomputation).
        self._fortran_reference: Optional["ReferenceResult"] = None
        self._fortran_arrays: Optional["EmafitArrays"] = None

    @property
    def results(self) -> Optional[FrequencyResults]:
        """The fitted results, or None before :meth:`run_analysis`."""
        return self._results

    @property
    def quantiles(self) -> Optional[pd.DataFrame]:
        """The fitted quantile table, or None before :meth:`run_analysis`."""
        return self._results.quantiles if self._results else None

    @property
    def confidence_limits(self) -> Optional[pd.DataFrame]:
        """The fitted confidence-limit table, or None before :meth:`run_analysis`."""
        return self._results.confidence_limits if self._results else None

    @property
    def n(self) -> int:
        """Number of peaks in the record as given."""
        return len(self._peak_flows)

    @property
    def mean_log(self) -> Optional[float]:
        """Mean of the log10 flows, or None before :meth:`run_analysis`."""
        return self._results.mean_log if self._results else None

    @property
    def std_log(self) -> Optional[float]:
        """Standard deviation of the log10 flows, or None before :meth:`run_analysis`."""
        return self._results.std_log if self._results else None

    @property
    def skew_station(self) -> Optional[float]:
        """The station's skew, before weighting (None before a fit)."""
        return self._results.skew_station if self._results else None

    @property
    def skew_weighted(self) -> Optional[float]:
        """The skew weighted with the regional skew, or None without one or before a fit."""
        return self._results.skew_weighted if self._results else None

    @property
    def skew_used(self) -> Optional[float]:
        """The skew the quantiles use: weighted when a regional skew was supplied, else the
        station's (None before a fit).
        """
        return self._results.skew_used if self._results else None

    @property
    def low_outlier_threshold(self) -> Optional[float]:
        """The low-outlier threshold in cfs, or None before a fit."""
        return self._results.low_outlier_threshold if self._results else None

    @property
    def n_low_outliers(self) -> Optional[int]:
        """Number of low-outlier rows as peakfq's ``gbnlow`` counts them (None before a fit)."""
        return self._results.n_low_outliers if self._results else None

    @property
    def n_mgbt_outliers(self) -> Optional[int]:
        """Number of peaks the multiple Grubbs-Beck test flagged (None before a fit)."""
        return self._results.n_mgbt_outliers if self._results else None

    def run_analysis(
        self, method: Union[str, AnalysisMethod] = "ema", engine: str = "native"
    ) -> FrequencyResults:
        """
        Run flood frequency analysis.

        Parameters
        ----------
        method : str or AnalysisMethod
            'mom' for Method of Moments, 'ema' for Expected Moments Algorithm.
            Ignored by ``engine="fortran"`` beyond validating it is EMA --
            peakfq 8.1.0's ``emafitpr`` has no Method-of-Moments path.
        engine : str
            ``"native"`` (default, always) runs flowfreq's own Python EMA/MOM.
            ``"fortran"`` runs the vendored USGS Fortran (``emafitpr``) through
            the f2py bridge instead -- see ``docs/FORTRAN_ENGINE_DESIGN.md``.
            Requires the extension to be built
            (``python build_fortran/build.py``); raises the same actionable
            ``ImportError`` :mod:`flowfreq.peakfqr` raises when it is absent.
            ``engine`` defaults to ``"native"`` and always will: the Fortran
            path is opt-in, never a silent substitution.

        Raises
        ------
        ValueError
            ``engine="fortran"`` with ``method="mom"``, or an ``engine`` value
            that is neither ``"native"`` nor ``"fortran"``.
        ImportError
            ``engine="fortran"`` and the f2py extension is not built.
        """
        if engine not in ("native", "fortran"):
            raise ValueError(f"engine must be 'native' or 'fortran', got {engine!r}")
        self._engine = engine

        if isinstance(method, str):
            method = AnalysisMethod[method.upper()]

        if engine == "fortran":
            if method != AnalysisMethod.EMA:
                raise ValueError(
                    "engine='fortran' only implements EMA -- peakfq 8.1.0's emafitpr has "
                    "no Method-of-Moments path"
                )
            from .fortran_engine import run_fortran_ema

            self._analyzer = None
            self._results, self._fortran_reference, self._fortran_arrays = run_fortran_ema(
                self._peak_flows,
                water_years=self._water_years,
                historical_peaks=self._historical_peaks,
                perception_thresholds=self._perception_thresholds,
                user_low_outlier_threshold=self._user_low_outlier_threshold,
                ema_params=self._ema_params,
                regional_skew=self._regional_skew,
                regional_skew_mse=self._regional_skew_mse,
                aeps=FloodFrequencyAnalysis.STANDARD_AEP,
                interval_peaks=self._interval_peaks,
                historical_interval_peaks=self._historical_interval_peaks,
            )
            return self._results

        _require_regional_skew_pair(
            self._regional_skew, self._regional_skew_mse, generalized_ok=False
        )
        self._fortran_reference = None
        self._fortran_arrays = None
        if method == AnalysisMethod.MOM:
            if self._interval_peaks or self._historical_interval_peaks:
                raise ValueError(
                    "method='mom' cannot use interval_peaks or historical_interval_peaks; "
                    "the method of moments has no censored observations -- use method='ema'"
                )
            self._analyzer = MethodOfMoments(
                self._peak_flows,
                regional_skew=self._regional_skew,
                regional_skew_mse=self._regional_skew_mse,
                user_low_outlier_threshold=self._user_low_outlier_threshold,
            )
        else:
            self._analyzer = ExpectedMomentsAlgorithm(
                self._peak_flows,
                water_years=self._water_years,
                regional_skew=self._regional_skew,
                regional_skew_mse=self._regional_skew_mse,
                ema_params=self._ema_params,
                historical_peaks=self._historical_peaks,
                perception_thresholds=self._perception_thresholds,
                user_low_outlier_threshold=self._user_low_outlier_threshold,
                interval_peaks=self._interval_peaks,
                historical_interval_peaks=self._historical_interval_peaks,
            )

        self._results = self._analyzer.run_analysis()
        return self._results

    def compute_quantiles(self, aep: Optional[np.ndarray] = None) -> pd.DataFrame:
        """Flood quantiles at the requested exceedance probabilities.

        Runs the analysis first when it has not been run. With ``engine="fortran"`` this
        re-invokes ``emafitpr`` at *aep*; otherwise it applies K factors to the fitted moments.

        Parameters
        ----------
        aep : ndarray, optional
            Annual exceedance probabilities (0 to 1). Defaults to the analyzer's
            ``STANDARD_AEP``.

        Returns
        -------
        pandas.DataFrame
            One row per AEP: ``aep``, ``return_period`` and ``flow_cfs`` (cfs), plus the
            engine's own columns such as ``log_flow`` (log10 cfs) and ``K_factor``.
        """
        if self._engine == "fortran":
            return self._fortran_quantiles(aep)[0]
        if self._analyzer is None:
            self.run_analysis()
        assert self._analyzer is not None  # run_analysis sets it
        return self._analyzer.compute_quantiles(aep)

    def compute_confidence_limits(
        self, aep: Optional[np.ndarray] = None, confidence: float = 0.90
    ) -> pd.DataFrame:
        """Confidence limits on the flood quantiles.

        Runs the analysis first when it has not been run. With ``engine="fortran"`` this
        re-invokes ``emafitpr`` at *aep* and *confidence*.

        Parameters
        ----------
        aep : ndarray, optional
            Annual exceedance probabilities (0 to 1). Defaults to the analyzer's
            ``STANDARD_AEP``.
        confidence : float, default 0.90
            Two-sided confidence level of the limits.

        Returns
        -------
        pandas.DataFrame
            One row per AEP, with columns ``aep``, ``return_period``,
            ``flow_cfs`` (the quantile), ``lower_5pct`` and ``upper_5pct``
            (the limits, in cfs) and ``variance_log`` (the variance of the
            log10 quantile estimate, peakfq's ``var_est``). The limit columns
            keep those names whatever ``confidence`` is.
        """
        if self._engine == "fortran":
            return self._fortran_quantiles(aep, confidence)[1]
        if self._analyzer is None:
            self.run_analysis()
        assert self._analyzer is not None  # run_analysis sets it
        return self._analyzer.compute_confidence_limits(aep, confidence)

    def _fortran_quantiles(
        self, aep: Optional[np.ndarray] = None, confidence: float = 0.90
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Re-invoke ``emafitpr`` at *aep*/*confidence*, returning fresh DataFrames.

        Fortran quantiles come from ``qP3sub``'s exact gamma quantile
        evaluated at the AEPs passed into ``emafitpr`` itself, not from
        applying a K-factor to already-fitted moments the way the native
        path's ``compute_quantiles`` can for any AEP after one fit. An AEP
        list different from the one ``run_analysis(engine="fortran")`` used
        therefore needs a fresh call, built from the same arrays (so the fit
        itself -- MGBT's censoring decision included -- does not change,
        only the probabilities it is evaluated at).
        """
        if self._fortran_arrays is None:
            self.run_analysis(method="ema", engine="fortran")

        from .fortran_engine import quantile_frames

        quantiles, limits = quantile_frames(self.fortran_reference(aep, confidence))
        if aep is None:
            return quantiles, limits
        # Rows in the order asked for, as the native engine returns them.
        order = [float(a) for a in np.asarray(aep, dtype=float)]
        return (
            quantiles.set_index("aep").loc[order].reset_index(),
            limits.set_index("aep").loc[order].reset_index(),
        )

    def fortran_reference(
        self,
        aep: Optional[np.ndarray] = None,
        confidence: float = 0.90,
        station_name: str = "",
    ) -> "ReferenceResult":
        """This record as USGS peakfq 8.1.0 fits it: one live ``emafitpr`` call.

        The call is built from the inputs this object was constructed with, whichever
        engine it runs its own analysis on, so the result can be held against a native
        fit with :meth:`validate`. :func:`flowfreq.workflow.compare_engines` does both
        from the raw record; this is for a fit that already exists.

        Parameters
        ----------
        aep : array-like, optional
            Annual exceedance probabilities to evaluate. Defaults to
            :attr:`FloodFrequencyAnalysis.STANDARD_AEP`.
        confidence : float, default 0.90
            Coverage of the confidence interval.
        station_name : str, optional
            Carried into the result.

        Returns
        -------
        ReferenceResult
            Parameters, quantiles, confidence limits and low-outlier screening as
            ``emafitpr`` returned them, in cfs.

        Raises
        ------
        ImportError
            The f2py extension is not built; run ``python build_fortran/build.py``
            (needs gfortran and meson).
        """
        if aep is None:
            aep = FloodFrequencyAnalysis.STANDARD_AEP

        from .fortran_engine import run_fortran_reference

        # Rebuilding the arrays from the original inputs (rather than reusing
        # self._fortran_arrays directly) is deliberate: it is the same
        # deterministic, pure-Python construction either way, and going
        # through the one function that also owns the regional-skew sentinel
        # mapping keeps that logic in one place rather than duplicated here.
        reference, _arrays = run_fortran_reference(
            self._peak_flows,
            water_years=self._water_years,
            historical_peaks=self._historical_peaks,
            perception_thresholds=self._perception_thresholds,
            user_low_outlier_threshold=self._user_low_outlier_threshold,
            ema_params=self._ema_params,
            regional_skew=self._regional_skew,
            regional_skew_mse=self._regional_skew_mse,
            aeps=aep,
            eps=confidence,
            station_name=station_name,
            interval_peaks=self._interval_peaks,
            historical_interval_peaks=self._historical_interval_peaks,
        )
        return reference

    def plot_frequency_curve(
        self,
        site_name: Optional[str] = None,
        site_no: Optional[str] = None,
        save_path: Optional[str] = None,
        figsize: Tuple[int, int] = (10, 7),
        show_confidence: bool = True,
    ) -> plt.Figure:
        """Plot the fitted frequency curve with its confidence limits.

        Draws the fit already made, from either engine: after
        ``run_analysis(engine="fortran")`` the curve and limits are the Fortran fit's
        (the limits from :meth:`compute_confidence_limits`, a fresh ``emafitpr``
        call), and :attr:`results` is left as it is. Only an object never fitted is
        fitted first, with the native engine.
        """
        if self._results is None:
            self.run_analysis()
        assert self._results is not None  # run_analysis sets it
        if self._engine == "fortran":
            flows = np.asarray(self._peak_flows, dtype=float)
            return _draw_frequency_curve(
                self._results,
                flows[np.isfinite(flows) & (flows > 0)],
                self.compute_confidence_limits,
                site_name,
                site_no,
                save_path,
                figsize,
                show_confidence,
            )
        assert self._analyzer is not None  # a native fit sets it
        return self._analyzer.plot_frequency_curve(
            site_name, site_no, save_path, figsize, show_confidence
        )

    def get_perception_thresholds_table(self) -> pd.DataFrame:
        """
        Generate a perception thresholds table similar to HEC-SSP.

        This table shows the flow ranges that could be detected/recorded
        during different time periods, following the HEC-SSP format.

        Returns a DataFrame with columns:
        - Start Year: Beginning of the perception period
        - End Year: End of the perception period
        - Low Threshold (cfs): Minimum detectable flow (0 = no lower limit)
        - High Threshold (cfs): Maximum detectable flow (Infinity = no upper limit)
        - Comments: Description of the record type (e.g., "Systematic Record",
          "Historical Record", "Low Outlier Censoring")

        Returns
        -------
        pd.DataFrame
            Perception thresholds table in HEC-SSP format

        Raises
        ------
        ValueError
            If analysis method is MOM (perception thresholds only apply to EMA), or the
            last fit used ``engine="fortran"``: the table describes the native
            engine's rows, and it is not refitted behind the caller's back.

        Examples
        --------
        >>> b17c = Bulletin17C(peak_flows, water_years=years)
        >>> b17c.run_analysis(method='ema')
        >>> table = b17c.get_perception_thresholds_table()
        >>> print(table)
           Start Year  End Year Low Threshold (cfs) High Threshold (cfs)          Comments
        0        1900      1930               5000             Infinity  Historical Record
        1        1931      2020                  0             Infinity  Systematic Record
        """
        if self._engine == "fortran":
            raise ValueError(
                "get_perception_thresholds_table describes the native engine's EMA rows, "
                "and this object was fitted with engine='fortran'. Fit it with "
                "run_analysis(engine='native') for the table; fortran_reference() gives "
                "the Fortran fit's own inputs."
            )
        if self._analyzer is None:
            self.run_analysis()
        assert self._analyzer is not None  # run_analysis sets it

        if not isinstance(self._analyzer, ExpectedMomentsAlgorithm):
            raise ValueError(
                "Perception thresholds table is only available for EMA analysis. "
                "Run analysis with method='ema' first."
            )

        return self._analyzer.get_perception_thresholds_table()

    def to_comparison_dict(self, aeps: Optional[Sequence[float]] = None) -> dict:
        """Convert native results to a dict compatible with FrequencyComparator.

        Parameters
        ----------
        aeps : sequence of float, optional
            AEPs to give flows and confidence limits at. By default, those of the
            fitted results. A comparison passes the reference's own AEPs, so that
            every reference flow has a native one at the same probability.

        Returns
        -------
        dict
            Keys: 'parameters', 'quantiles', 'confidence_intervals'. Under
            'parameters', ``skew_weighted`` is the skew the fit used: the station
            skew when no regional skew was given, as in ``emafitpr``'s
            ``cmoms(3,1)``.

        Raises
        ------
        ValueError
            If analysis has not been run yet.
        """
        if self._results is None:
            raise ValueError("Run analysis before converting to comparison dict")

        r = self._results

        parameters = {
            "mean_log": r.mean_log,
            "std_log": r.std_log,
            "skew_at_site": r.skew_station,
            "skew_weighted": r.skew_weighted if r.skew_weighted is not None else r.skew_station,
        }

        quantile_table: Optional[pd.DataFrame] = r.quantiles
        limit_table: Optional[pd.DataFrame] = r.confidence_limits
        if aeps is not None:
            # Descending, the order emafitpr's monotone limit step assumes.
            at = np.array(sorted({float(a) for a in aeps}, reverse=True), dtype=float)
            quantile_table = self.compute_quantiles(aep=at) if at.size else None
            limit_table = self.compute_confidence_limits(aep=at) if at.size else None

        # Extract quantiles from DataFrame
        quantiles: dict[float, float] = {}
        if quantile_table is not None and not quantile_table.empty:
            for _, row in quantile_table.iterrows():
                quantiles[float(row["aep"])] = float(row["flow_cfs"])

        # Extract confidence intervals from DataFrame
        confidence_intervals: dict[float, tuple[float, float]] = {}
        if limit_table is not None and not limit_table.empty:
            for _, row in limit_table.iterrows():
                confidence_intervals[float(row["aep"])] = (
                    float(row["lower_5pct"]),
                    float(row["upper_5pct"]),
                )

        return {
            "parameters": parameters,
            "quantiles": quantiles,
            "confidence_intervals": confidence_intervals,
        }

    def validate(
        self,
        reference: "ReferenceResult",
        tolerance_pct: float = 1.0,
        parameter_tolerance_pct: float = 0.5,
        ci_tolerance_pct: float = 2.0,
    ) -> "ComparisonResult":
        """Validate native results against a peakfq 8.1.0 reference.

        Parameters
        ----------
        reference : ReferenceResult
            Reference result, from a golden file or a live ``emafitpr`` call;
            see :mod:`flowfreq.validation.reference`.
        tolerance_pct : float
            Tolerance for quantile comparisons.
        parameter_tolerance_pct : float
            Tolerance for LP3 parameter comparisons.
        ci_tolerance_pct : float
            Tolerance for confidence interval comparisons.

        Returns
        -------
        ComparisonResult
            Detailed comparison result. Native flows and limits are computed at
            the reference's own AEPs, so each reference value has a native one
            to meet; a value that still goes uncompared fails the comparison.
        """
        from flowfreq.validation.comparisons import FrequencyComparator

        if self._results is None:
            self.run_analysis()
        assert self._results is not None  # run_analysis sets it

        native_dict = self.to_comparison_dict(
            aeps=[*reference.quantiles, *reference.confidence_intervals]
        )
        comparator = FrequencyComparator(
            tolerance_pct=tolerance_pct,
            parameter_tolerance_pct=parameter_tolerance_pct,
            ci_tolerance_pct=ci_tolerance_pct,
        )
        return comparator.compare(native_dict, reference)
