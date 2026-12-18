"""
flowfreq.core - Core data structures and utility functions
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum, auto
from functools import cached_property, lru_cache
from typing import ClassVar, Dict, List, Optional, Tuple, Union, overload

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import gammaln

#: peakfq's ``Qmax`` (``vendor/peakfqr/R/main.R``): the flow standing for "no
#: upper bound" in an EMA interval or a perception threshold.
FLOW_QMAX = 1e20
#: peakfq's ``Qmin``: the flow standing for "no lower bound" (and for zero).
FLOW_QMIN = 1e-20


def normalize_site_no(site_no: object) -> str:
    """A USGS station number as USGS writes it: at least eight digits, leading zeros kept.

    A number that lost its leading zero on the way in -- an integer, a spreadsheet
    column, ``"1019000"`` -- gets it back, so it matches the tables keyed by the
    canonical number (the regulation screen, the gage catalog, NWIS). A ``USGS-``
    prefix (the Water Data API's form) is dropped. Anything that is not a station
    number is returned stripped and otherwise unchanged.
    """
    if isinstance(site_no, float) and site_no.is_integer():
        site_no = int(site_no)
    text = str(site_no).strip()
    if text.upper().startswith("USGS-"):
        text = text[5:]
    if text.isdigit() and len(text) < 8:
        return text.zfill(8)
    return text


#: A ``perception_thresholds`` value: the lower bound alone (upper ``Qmax``), or
#: a ``(lower, upper)`` pair.
PerceptionBound = Union[float, Tuple[float, float]]


def perception_bounds(value: PerceptionBound) -> Tuple[float, float]:
    """A ``perception_thresholds`` value as ``(tl, tu)`` in cfs.

    A bare number is the lower bound, with the upper at ``Qmax`` -- the
    meaning a float has always had in this API. A pair is ``(lower, upper)``;
    an infinite upper bound is ``Qmax``, peakfq's own "no upper limit".

    Raises
    ------
    ValueError
        A pair that is not two numbers, a NaN bound, or an upper bound below
        the lower.
    """
    if isinstance(value, (tuple, list, np.ndarray)):
        if len(value) != 2:
            raise ValueError(
                f"a perception threshold must be a lower bound or a (lower, upper) pair, "
                f"got {value!r}"
            )
        lower, upper = float(value[0]), float(value[1])
    else:
        lower, upper = float(value), FLOW_QMAX
    if np.isnan(lower) or np.isnan(upper):
        raise ValueError(f"perception threshold {value!r} has a NaN bound")
    if np.isinf(upper):
        upper = FLOW_QMAX
    if upper < lower:
        raise ValueError(f"perception threshold {value!r}: upper bound is below the lower")
    return lower, upper


def normalize_interval_peaks(
    interval_peaks: Optional[List[Tuple[int, float, float]]],
) -> List[Tuple[int, float, float]]:
    """Validate ``interval_peaks`` and map them onto ``siteQT``'s row bounds.

    ``siteQT`` (``vendor/peakfqr/R/readInputs.R``) floors every bound at
    ``Qmin`` and writes "no upper bound" as ``Qmax``; the same is done here,
    so ``(1990, 0, 2)`` is the row ``[1e-20, 2]`` and ``(1990, 407, inf)`` is
    ``[407, 1e20]``.

    Raises
    ------
    ValueError
        A negative or NaN bound, an upper bound not above the lower (an exact
        peak belongs in ``peak_flows``), or a water year given twice.
    """
    out: List[Tuple[int, float, float]] = []
    seen: set[int] = set()
    for entry in interval_peaks or []:
        if len(entry) != 3:
            raise ValueError(
                f"an interval peak is (water_year, lower_cfs, upper_cfs), got {entry!r}"
            )
        year, lower, upper = int(entry[0]), float(entry[1]), float(entry[2])
        if np.isnan(lower) or np.isnan(upper) or lower < 0:
            raise ValueError(f"interval peak for water year {year} has an invalid bound: {entry!r}")
        if not upper > lower:
            raise ValueError(
                f"interval peak for water year {year} needs upper > lower, got {entry!r}; "
                "an exactly known peak belongs in peak_flows"
            )
        if year in seen:
            raise ValueError(f"water year {year} is given more than one interval peak")
        seen.add(year)
        upper = FLOW_QMAX if np.isinf(upper) else upper
        out.append((year, max(lower, FLOW_QMIN), max(upper, FLOW_QMIN)))
    return out


class SkewMethod(Enum):
    """Skew coefficient computation method."""

    STATION = auto()
    WEIGHTED = auto()
    REGIONAL = auto()


class AnalysisMethod(Enum):
    """Flood frequency analysis method."""

    MOM = auto()  # Method of Moments (traditional)
    EMA = auto()  # Expected Moments Algorithm (B17C)


@dataclass
class PeakRecord:
    """
    Represents a single peak flow record (PeakFQ-style).

    Attributes
    ----------
    year : int
        Water year of the observation
    flow : float, optional
        Peak flow in cfs (None if censored/missing)
    perception_threshold : float, optional
        Minimum flow that would have been recorded
    is_historical : bool
        Whether this is a historical (non-systematic) observation
    source : str, optional
        Data source (e.g., "USGS", "Historical")
    """

    year: int
    flow: Optional[float] = None
    perception_threshold: Optional[float] = None
    is_historical: bool = False
    source: Optional[str] = None


@dataclass
class FlowInterval:
    """
    Represents a flow interval for EMA analysis.

    For systematic peaks: lower = upper = observed value
    For censored data: lower and upper define the interval
    For historical peaks: perception_threshold defines detectability

    ``perception_threshold`` and ``perception_upper`` are the year's
    perception-threshold pair ``(tl, tu)`` in ``siteQT``'s sense -- the range
    of flows that would have been recorded that year. ``perception_upper``
    defaults to peakfq's ``Qmax`` (:data:`FLOW_QMAX`, "no upper limit"), which
    is what every interval had before upper thresholds could be declared.
    """

    lower: float
    upper: float
    year: int
    is_historical: bool = False
    perception_threshold: float = 0.0
    perception_upper: float = FLOW_QMAX

    @property
    def is_censored(self) -> bool:
        """True when the interval has width: ``lower`` differs from ``upper``."""
        return self.lower != self.upper

    @property
    def is_systematic(self) -> bool:
        """True for a systematic-record interval (not a historical one)."""
        return not self.is_historical

    @classmethod
    def from_peak(cls, flow: float, year: int) -> FlowInterval:
        """An observed systematic peak *flow* (cfs) in water *year*."""
        return cls(lower=flow, upper=flow, year=year)

    @classmethod
    def from_censored(
        cls,
        lower: float,
        upper: float,
        year: int,
        perception_threshold: float = 0.0,
        perception_upper: float = FLOW_QMAX,
    ) -> FlowInterval:
        """A censored interval from *lower* to *upper* (cfs) in water *year*, with its
        perception-threshold pair.
        """
        return cls(
            lower=lower,
            upper=upper,
            year=year,
            perception_threshold=perception_threshold,
            perception_upper=perception_upper,
        )

    @classmethod
    def from_historical(
        cls,
        flow: float,
        year: int,
        perception_threshold: float,
        perception_upper: float = FLOW_QMAX,
    ) -> FlowInterval:
        """An observed historical peak *flow* (cfs) in water *year*, with its perception-threshold
        pair.
        """
        return cls(
            lower=flow,
            upper=flow,
            year=year,
            is_historical=True,
            perception_threshold=perception_threshold,
            perception_upper=perception_upper,
        )


@dataclass
class EMAParameters:
    """Parameters for EMA analysis.

    ``max_iterations`` and ``tolerance`` bound the EMA fixed point, which
    follows ``p3est_ema`` (``emafit.f:1149``): at most ``max_iterations``
    iterations (the Fortran's ``nsize - 1`` = 20000), stopping once
    ``dist_p3`` between successive iterates is at most ``tolerance`` (1e-10,
    ``emafit.f:1180``) and no longer decreasing.
    """

    systematic_start: int
    systematic_end: int
    historical_start: Optional[int] = None
    historical_end: Optional[int] = None
    historical_threshold: Optional[float] = None
    low_outlier_threshold: Optional[float] = None
    max_iterations: int = 20000
    tolerance: float = 1e-10

    @property
    def systematic_years(self) -> int:
        """Length of the systematic record, in years, end points included."""
        return self.systematic_end - self.systematic_start + 1

    @property
    def historical_years(self) -> int:
        """Length of the historical period, in years, end points included; 0 when it is not set."""
        if self.historical_start and self.historical_end:
            return self.historical_end - self.historical_start + 1
        return 0


@dataclass
class FrequencyResults:
    """Results from flood frequency analysis.

    ``n_low_outliers`` is the number of low-outlier rows as peakfq reports it
    (``emafitpr``'s ``gbnlow``, ``gbtest`` in ``emafit.f`` lines 1062-1076):
    every record row whose upper bound lies below the low-outlier cutoff and
    is recoded to ``(gbtmin, cutoff)`` -- exact peaks, zero-flow years,
    interval and historic rows, and years with no peak that a perception
    threshold below the cutoff censors. ``n_mgbt_outliers`` counts only the
    peaks the test flagged.
    """

    n_peaks: int
    n_systematic: int
    n_historical: int
    n_censored: int
    n_low_outliers: int
    mean_log: float
    std_log: float
    skew_station: float
    skew_regional: Optional[float]
    skew_weighted: Optional[float]
    skew_used: float
    low_outlier_threshold: float
    mgb_critical_value: float
    method: AnalysisMethod
    quantiles: pd.DataFrame = field(default_factory=pd.DataFrame)
    confidence_limits: pd.DataFrame = field(default_factory=pd.DataFrame)
    ema_iterations: Optional[int] = None
    ema_converged: Optional[bool] = None
    skew_used_mse: Optional[float] = None
    n_zeros: int = 0
    pilf_flows: List[float] = field(default_factory=list)
    #: peakfq's pseudo effective record length (``as_G_PRL_o``); EMA only.
    pseudo_record_length: Optional[float] = None
    #: Peaks the low-outlier test itself flagged: the members of MGBT's sample
    #: (exact systematic peaks, zeros, and ``gbtest``'s qualifying less-than
    #: values) below the threshold -- MGBT's ``klow``, or with a user threshold
    #: the sample values under it. ``n_low_outliers`` is peakfq's ``gbnlow``
    #: instead: every EMA *row* ``gbtest`` recodes below the cutoff, which also
    #: counts perception-threshold gap years and historic or interval rows
    #: under it. ``None`` when the producer does not report it.
    n_mgbt_outliers: Optional[int] = None
    #: How the confidence limits were computed: ``bulletin17c.CI_SYMMETRIC``,
    #: ``CI_ASYMMETRIC``, ``CI_ASYMMETRIC_UNCONVERGED`` or ``CI_SYMMETRIC_FALLBACK``.
    #: ``None`` when the producer does not report it.
    ci_method: Optional[str] = None


@dataclass
class LowFlowResults:
    """
    Results from low-flow frequency analysis.

    Mirrors :class:`FrequencyResults`' shape so the two analyses read alike.
    Fields with no high-flow analogue: `n_zero_years` and `p_zero`, from the
    conditional-probability adjustment for zero-flow years (see
    :mod:`flowfreq.lowflow`). There is no regional-skew map or MGBT-style
    outlier test for the low-flow tail, so those fields have no counterpart
    here.

    Attributes
    ----------
    n_years : int
        Number of years used in the fit (zero-flow years included).
    n_zero_years : int
        Number of those years whose annual minimum n-day mean flow is zero.
    p_zero : float
        ``n_zero_years / n_years``, the fraction of years with no flow.
    n_day : int
        Duration of the annual minimum flow (e.g. 7 for 7Q10/7Q2).
    year_type : str
        Year definition the annual minima were computed over: "climatic",
        "water", or "calendar".
    distribution : str
        Distribution fit to the positive-flow years: "lp3" or "lognormal".
    """

    n_years: int
    n_zero_years: int
    p_zero: float
    n_day: int
    year_type: str
    distribution: str
    mean_log: float
    std_log: float
    skew_station: float
    skew_used: float
    quantiles: pd.DataFrame = field(default_factory=pd.DataFrame)
    confidence_limits: pd.DataFrame = field(default_factory=pd.DataFrame)


# =============================================================================
# UTILITY FUNCTIONS WITH CACHING
# =============================================================================


#: Year definitions shared by flowfreq.lowflow and flowfreq.regime for
#: grouping a daily series into annual periods.
YEAR_TYPES = ("climatic", "water", "calendar")


def assign_year_label(dates: pd.DatetimeIndex, year_type: str) -> np.ndarray:
    """Assign each date the annual period it belongs to.

    Parameters
    ----------
    dates : pd.DatetimeIndex
    year_type : str
        One of:

        - "water": Oct 1 (Y-1) - Sep 30 Y, labeled Y (matches
          :meth:`flowfreq.usgs.USGSgage.download_peak_flow`'s inline
          water-year convention).
        - "climatic": Apr 1 Y - Mar 31 (Y+1), labeled Y. Follows Riggs
          (1972), USGS Techniques of Water-Resources Investigations Book 4
          Chapter B1, chosen for low-flow analysis to avoid splitting a
          single connected low-flow event across a year boundary.
        - "calendar": Jan 1 - Dec 31 Y, labeled Y.

        Both "water" and "climatic" label a year by the calendar year
        containing the majority of its months.

    Returns
    -------
    np.ndarray of int
    """
    if year_type == "calendar":
        return dates.year.to_numpy()
    if year_type == "water":
        return np.where(dates.month >= 10, dates.year + 1, dates.year)
    if year_type == "climatic":
        return np.where(dates.month >= 4, dates.year, dates.year - 1)
    raise ValueError(f"year_type must be one of {YEAR_TYPES}, got {year_type!r}")


#: Bound on the skew of the Method of Moments, low-flow fits and the EMA's
#: starting value: the domain of the Bulletin 17B/17C Appendix 3 frequency-factor
#: tables. The EMA itself is not clipped to it: it follows ``emafit.f``, which
#: floors the skew at -1.41 (``bulletin17c.EMA_MIN_SKEW``) and has no upper
#: bound, and real records exceed +3 (USGS 03134000, Jerome Fork at
#: Jeromeville OH, 3.605 in peakfq's own HU0405 test output). ``kfactor`` is
#: not clipped either.
MAX_ABS_SKEW: float = 3.0

#: Smallest AEP, and complement of the largest, that :func:`kfactor` computes.
#: ``emafit.f``'s ``FP_G1_ICDF`` (ported as ``_p3_moments._fp_g1_icdf``)
#: returns 9e99 above a non-exceedance probability of 0.999999999 and 0 below
#: 1e-9, so past 1e-9 in either tail the frequency factor is about 1e99 or is
#: pinned at the bound ``2/|skew|``. Down to 1e-8 it is exact to 3e-5 at every
#: skew in ``[-3, 3]``.
KFACTOR_MIN_AEP: float = 1e-8


@lru_cache(maxsize=1024)
def kfactor(skew: float, aep: float) -> float:
    """Frequency factor K of the Log-Pearson Type III distribution.

    ``K`` is the standardized Pearson III quantile at non-exceedance
    probability ``1 - aep``, so the log-space quantile is
    ``mean + K * std``. Computed exactly as ``emafit.f``'s ``qP3`` (line
    3266) computes peakfq's quantiles ``yp``: by inverting the incomplete
    gamma function, blended with the Wilson-Hilferty approximation only for
    ``|skew| < 0.001``, where the gamma shape ``4/skew**2`` is too large to
    evaluate and the two agree (``flowfreq._p3_moments.q_p3``, the port of
    ``qP3`` checked against the Fortran in
    ``tests/fortran_parity/test_fortran_oracles.py``).

    This used Wilson-Hilferty at every skew. That approximation drifts from
    the exact quantile as ``|skew|`` and the return period grow -- 1.35% at
    AEP 0.002 for a skew of 0.87 -- so native quantiles disagreed with
    peakfq's even where the fitted moments were identical.

    Parameters
    ----------
    skew : float
        Skew coefficient. Not clipped, as ``qP3`` does not clip it: this matches
        the Fortran to 1e-7 at skews out to +/-10.
    aep : float
        Annual exceedance probability, in
        ``[KFACTOR_MIN_AEP, 1 - KFACTOR_MIN_AEP]``. NaN gives NaN, which
        ``Bulletin17C`` relies on for an AEP under the low-outlier threshold.

    Returns
    -------
    float
        Frequency factor ``K``.

    Raises
    ------
    ValueError
        If ``aep`` is outside ``[KFACTOR_MIN_AEP, 1 - KFACTOR_MIN_AEP]``,
        where the inverse incomplete gamma is clamped and ``K`` is meaningless.
    """
    from ._p3_moments import q_p3

    aep = float(aep)
    if not (KFACTOR_MIN_AEP <= aep <= 1.0 - KFACTOR_MIN_AEP) and not math.isnan(aep):
        raise ValueError(
            f"AEP {aep!r} is outside [{KFACTOR_MIN_AEP!r}, 1 - {KFACTOR_MIN_AEP!r}], "
            "where the Pearson III frequency factor cannot be computed: the inverse "
            "incomplete gamma of emafit.f's qP3 is clamped past 1e-9 in either tail."
        )
    return float(q_p3(1.0 - aep, np.array([0.0, 1.0, float(skew)])))


def kfactor_skew_derivative(skew: float, aep: float, h: float = 1e-4) -> float:
    """Numerical derivative dK/dG of the LP3 K-factor with respect to skew.

    Used to propagate skew estimation uncertainty (MSE of the weighted skew)
    into the confidence interval variance for a quantile estimate, per the
    Bulletin 17B/17C approximate variance formula.
    """
    return (kfactor(skew + h, aep) - kfactor(skew - h, aep)) / (2 * h)


def kfactor_array(skew: float, aep: np.ndarray) -> np.ndarray:
    """Vectorized K factor calculation."""
    return np.array([kfactor(skew, float(p)) for p in aep])


@lru_cache(maxsize=64)
def grubbs_beck_critical_value(n: int, alpha: float = 0.10) -> float:
    """Compute Grubbs-Beck critical value for low outlier detection."""
    exact_values = {
        10: 2.036,
        15: 2.247,
        20: 2.385,
        25: 2.486,
        30: 2.563,
        40: 2.682,
        50: 2.768,
        60: 2.837,
        70: 2.893,
        80: 2.940,
        90: 2.981,
        100: 3.017,
    }

    keys = sorted(exact_values.keys())
    if n <= keys[0]:
        return exact_values[keys[0]]
    if n >= keys[-1]:
        return -0.9043 + 3.345 * np.sqrt(np.log10(n)) - 0.4046 * np.log10(n)

    for i in range(len(keys) - 1):
        if keys[i] <= n < keys[i + 1]:
            t = (n - keys[i]) / (keys[i + 1] - keys[i])
            return exact_values[keys[i]] * (1 - t) + exact_values[keys[i + 1]] * t

    return -0.9043 + 3.345 * np.sqrt(np.log10(n)) - 0.4046 * np.log10(n)


def log_pearson3_cdf(x: float, mean: float, std: float, skew: float) -> float:
    """Compute CDF of Log-Pearson Type III distribution."""
    if x <= 0:
        return 0.0

    log_x = np.log10(x)

    if abs(skew) < 0.001:
        z = (log_x - mean) / std
        return stats.norm.cdf(z)

    alpha = 4 / (skew**2)
    beta = std * abs(skew) / 2
    xi = mean - 2 * std / skew

    if skew > 0:
        y = (log_x - xi) / beta
        if y <= 0:
            return 0.0
        return stats.gamma.cdf(y, alpha)
    else:
        y = (xi - log_x) / beta
        if y <= 0:
            return 1.0
        return 1 - stats.gamma.cdf(y, alpha)


def log_pearson3_ppf(p: float, mean: float, std: float, skew: float) -> float:
    """Quantile of the log-Pearson Type III distribution.

    Parameters
    ----------
    p : float
        Non-exceedance probability, not AEP: ``p = 0.99`` is the 1% AEP flood.
    mean, std, skew : float
        Moments of log10(flow).

    Returns
    -------
    float
        The flow, ``10 ** (mean + K * std)`` with ``K = kfactor(skew, 1 - p)``.
    """
    K = kfactor(skew, 1 - p)
    log_q = mean + K * std
    return 10**log_q


def log_pearson3_pdf(log_q: float, mean: float, std: float, skew: float) -> float:
    """Compute the Log-Pearson Type III probability density.

    Parameters
    ----------
    log_q : float
        log10 of the flow at which to evaluate the density.
    mean : float
        Mean of log10 flow.
    std : float
        Standard deviation of log10 flow.
    skew : float
        Skew of log10 flow.

    Returns
    -------
    float
        Density with respect to log10 flow. 0.0 outside the distribution's
        support; for ``|skew| < 0.001`` the normal density.
    """
    if abs(skew) < 0.001:
        z = (log_q - mean) / std
        return np.exp(-(z**2) / 2) / (std * np.sqrt(2 * np.pi))
    alpha = 4 / skew**2
    beta = std * abs(skew) / 2
    xi = mean - 2 * std / skew
    y = (log_q - xi) / beta if skew > 0 else (xi - log_q) / beta
    if y <= 0:
        return 0.0
    # Log space: alpha reaches 1e6 just above the |skew| switch, where
    # y ** (alpha - 1) and exp(gammaln(alpha)) each overflow.
    return float(np.exp((alpha - 1) * np.log(y) - y - gammaln(alpha) - np.log(beta)))


# =============================================================================
# PEAKFQ-STYLE LP3 FUNCTIONS
# =============================================================================


@overload
def lp3_frequency_factor_peakfq(p: float, skew: float) -> float: ...


@overload
def lp3_frequency_factor_peakfq(p: np.ndarray, skew: float) -> np.ndarray: ...


def lp3_frequency_factor_peakfq(
    p: Union[float, np.ndarray], skew: float
) -> Union[float, np.ndarray]:
    """
    Calculate LP3 frequency factor using PeakFQ methodology.

    Uses the exact gamma-distribution transformation (the same inverse-CDF
    approach as the peakfqr/PeakFQ Fortran reference, per ``qP3sub``), as
    :func:`kfactor` does. Unlike :func:`kfactor` it does not blend in the
    Wilson-Hilferty approximation for ``|skew| < 0.001``; it falls back to the
    normal distribution only for ``|skew| < 1e-8``.

    Parameters
    ----------
    p : float or ndarray
        Non-exceedance probability (0 < p < 1); an array is evaluated elementwise.
    skew : float
        Skew coefficient

    Returns
    -------
    float or ndarray
        Frequency factor K, shaped like ``p``

    Notes
    -----
    For negative skew the gamma distribution is reflected: the Pearson III
    variate's lower tail (small ``log_Q``) corresponds to the gamma
    distribution's *upper* tail, so the quantile must be taken at ``1 - p``,
    not ``p``. This mirrors the reflection already used by
    :func:`log_pearson3_cdf` for the CDF direction. Getting this backwards
    makes K decrease as p increases, which silently inverts every quantile
    for any negative-skew fit -- the national B17C regional skew (-0.302) is
    negative, so this is not an edge case.
    """
    if abs(skew) < 1e-8:
        return stats.norm.ppf(p)
    alpha = 4 / (skew**2)
    beta = skew / 2
    q = p if skew > 0 else 1 - p
    return beta * (stats.gamma.ppf(q, a=alpha) - alpha)


def lp3_quantile_peakfq(mu: float, sigma: float, skew: float, T: float) -> float:
    """
    Calculate LP3 quantile for a given return period using PeakFQ methodology.

    Parameters
    ----------
    mu : float
        Mean of log10(flow)
    sigma : float
        Standard deviation of log10(flow)
    skew : float
        Skew coefficient
    T : float
        Return period in years

    Returns
    -------
    float
        Flow quantile in cfs
    """
    p = 1 - 1 / T
    K = lp3_frequency_factor_peakfq(p, skew)
    return 10 ** (mu + K * sigma)


def compute_ci_lp3(
    mu: float, sigma: float, skew: float, n: int, T: float, alpha: float = 0.05
) -> Tuple[float, float, float]:
    """
    Compute confidence intervals for LP3 quantile estimates.

    Parameters
    ----------
    mu : float
        Mean of log10(flow)
    sigma : float
        Standard deviation of log10(flow)
    skew : float
        Skew coefficient
    n : int
        Sample size
    T : float
        Return period in years
    alpha : float
        Significance level (default 0.05 for 95% CI)

    Returns
    -------
    tuple
        (estimate, lower_bound, upper_bound) in cfs
    """
    p = 1 - 1 / T
    K = lp3_frequency_factor_peakfq(p, skew)
    x = mu + K * sigma
    tcrit = stats.t.ppf(1 - alpha / 2, df=n - 1)
    var = (sigma**2 / n) * (1 + (K**2) / 2)
    se = np.sqrt(var)
    return 10**x, 10 ** (x - tcrit * se), 10 ** (x + tcrit * se)
