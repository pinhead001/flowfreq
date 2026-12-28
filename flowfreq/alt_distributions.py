"""Other distributions fitted to annual peaks, for comparison with Bulletin 17C.

Canadian guidance accepts a Bulletin 17C fit, but local practice compares several
distributions, and a reviewer there will ask how the Bulletin 17C curve sits beside them.
This module fits the three-parameter lognormal (LN3) the way Environment Canada's
Consolidated Frequency Analysis (CFA) does, and the generalized extreme value distribution
(GEV), and puts their quantiles next to a Bulletin 17C result. Nothing in flowfreq computes it unless asked, and it replaces nothing.

These fits use the measured annual peaks only: no censored years, historical periods,
low-outlier test or regional information. A record that needs those is a Bulletin 17C record.

Units follow the input.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import gamma as gamma_function
from scipy.special import log_ndtr, ndtri
from scipy.stats import genextreme
from scipy.stats import skew as sample_skew

from flowfreq.aep import match_aep, same_aep
from flowfreq.core import FrequencyResults

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_AEPS",
    "MIN_PEAKS",
    "AltDistributionError",
    "GEVFit",
    "LN3Fit",
    "compare_distributions",
    "fit_gev",
    "fit_ln3",
]

#: AEPs reported when the caller names none.
DEFAULT_AEPS: tuple[float, ...] = (0.5, 0.2, 0.1, 0.04, 0.02, 0.01, 0.005, 0.002)

#: Fewest peaks fitted, as the federal procedures ask of a single-station analysis.
MIN_PEAKS = 10

_METHODS = ("mle", "moments")
_GEV_METHODS = ("mle", "lmoments")
#: The likelihood search looks at bounds this far from the nearest peak, as multiples of the
#: range of the peaks, on a log scale. A record with next to no skew has its maximum ever
#: farther out, where the fit is a normal distribution in all but name; past 100 ranges that is
#: refused as no solution. The farthest of Ontario's published fits is 9 ranges out.
_SEARCH_SPAN = (1e-8, 1e2)
_SEARCH_POINTS = 4000


class AltDistributionError(ValueError):
    """Invalid input, or a record the distribution cannot be fitted to."""


@dataclass(frozen=True)
class LN3Fit:
    """A three-parameter lognormal fit.

    With ``bound == "lower"``, ``ln(x - location)`` is normal with mean ``log_mean`` and
    standard deviation ``log_sd``. With ``bound == "upper"`` it is ``ln(location - x)``:
    the distribution has negative skew and no flood exceeds ``location``.

    Attributes
    ----------
    location : float
        The bound (CFA's A).
    log_mean, log_sd : float
        Mean and n - 1 standard deviation of the logs (CFA's M and S).
    bound : str
        ``"lower"`` or ``"upper"``.
    method : str
        ``"mle"`` or ``"moments"``.
    n : int
        Number of peaks.
    anderson_darling : float
        Anderson-Darling statistic of the fit. Its critical values for fitted parameters are
        not the tabulated ones; it ranks fits of one record, it is not a test here.
    quantiles : pandas.DataFrame
        Columns ``aep, return_period, flow``.
    """

    location: float
    log_mean: float
    log_sd: float
    bound: str
    method: str
    n: int
    anderson_darling: float
    quantiles: pd.DataFrame = field(compare=False, repr=False)

    def quantile(self, aep: float) -> float:
        """Flow with annual exceedance probability ``aep``."""
        z = float(ndtri(1.0 - _checked_aep(aep)))
        if self.bound == "lower":
            return self.location + math.exp(self.log_mean + self.log_sd * z)
        return self.location - math.exp(self.log_mean - self.log_sd * z)


def _checked_aep(aep: object) -> float:
    try:
        value = float(aep)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise AltDistributionError(f"an AEP must be a number; got {aep!r}") from None
    if not 0.0 < value < 1.0:
        raise AltDistributionError(f"an AEP must be between 0 and 1; got {value:g}")
    return value


def _checked_peaks(peak_flows: Sequence[float]) -> np.ndarray:
    try:
        x = np.asarray(peak_flows, dtype=float).ravel()
    except (TypeError, ValueError):
        raise AltDistributionError("peak flows must be numbers") from None
    if not np.all(np.isfinite(x)):
        raise AltDistributionError("peak flows must be finite: remove missing years first")
    if np.any(x < 0.0):
        raise AltDistributionError("peak flows must not be negative")
    if np.any(x <= 0.0):  # negatives are refused above, so this is a zero
        raise AltDistributionError(
            "a zero flow cannot enter this fit; zero-flow years need Bulletin 17C"
        )
    if x.size < MIN_PEAKS:
        raise AltDistributionError(f"at least {MIN_PEAKS} peaks are needed; got {x.size}")
    if not np.ptp(x) > 0.0:
        raise AltDistributionError("the peaks are identical: there is nothing to fit")
    return x


def _mle_bound(x: np.ndarray, upper: bool) -> float:
    """CFA's A by maximum likelihood, or ``AltDistributionError`` with no interior maximum.

    The likelihood grows without limit as the bound nears the nearest peak, so the largest
    value is never the answer. The answer is the interior maximum of the profile likelihood,
    searched on the log of the distance from the bound to the nearest peak.
    """
    n = x.size
    edge = float(x.max() if upper else x.min())
    spread = float(np.ptp(x))

    def negative_log_likelihood(t: float) -> float:
        gap = math.exp(t)
        y = np.log(edge + gap - x) if upper else np.log(x - (edge - gap))
        return float(n * math.log(y.std()) + y.sum())

    grid = np.linspace(
        math.log(spread * _SEARCH_SPAN[0]), math.log(spread * _SEARCH_SPAN[1]), _SEARCH_POINTS
    )
    values = np.array([negative_log_likelihood(t) for t in grid])
    interior = [
        i
        for i in range(1, grid.size - 1)
        if values[i] < values[i - 1] and values[i] <= values[i + 1]
    ]
    if not interior:
        raise AltDistributionError(
            "the three-parameter lognormal likelihood has no interior maximum for this record "
            f"with {'an upper' if upper else 'a lower'} bound (sample skew "
            f"{float(sample_skew(x, bias=False)):.3f}) within {_SEARCH_SPAN[1]:g} ranges of the "
            "peaks; method='moments' may still fit it"
        )
    best = min(interior, key=lambda i: values[i])
    found = minimize_scalar(
        negative_log_likelihood,
        bounds=(grid[best - 1], grid[best + 1]),
        method="bounded",
        options={"xatol": 1e-12},
    )
    gap = math.exp(float(found.x))
    return edge + gap if upper else edge - gap


def _moments_bound(x: np.ndarray, upper: bool) -> float:
    """The bound that gives the lognormal the sample mean, standard deviation and skew."""
    g = abs(float(sample_skew(x, bias=False)))
    w = (-g + math.sqrt(g * g + 4.0)) / 2.0
    # The coefficient of variation of (x - bound), from the skew of a lognormal.
    cv = (1.0 - w ** (2.0 / 3.0)) / w ** (1.0 / 3.0)
    distance = float(x.std(ddof=1)) / cv
    return float(x.mean()) + distance if upper else float(x.mean()) - distance


def _anderson_darling(y: np.ndarray, mean: float, sd: float) -> float:
    z = np.sort((y - mean) / sd)
    n = z.size
    i = np.arange(1, n + 1)
    total = np.sum((2 * i - 1) * (log_ndtr(z) + log_ndtr(-z[::-1])))
    return float(-n - total / n)


def fit_ln3(
    peak_flows: Sequence[float],
    aeps: Optional[Sequence[float]] = None,
    *,
    method: str = "mle",
) -> LN3Fit:
    """Fit a three-parameter lognormal distribution to annual peaks.

    ``method="mle"`` follows Environment Canada's CFA: the bound and the log mean by maximum
    likelihood, the log standard deviation with n - 1. With positive sample skew the bound is
    below the smallest peak. With negative skew CFA fits ``ln(A - x)``, a bound above the
    largest peak, and so does this; that is logged, because it caps every quantile.

    Parameters
    ----------
    peak_flows : sequence of float
        Measured annual peaks, at least 10, all above zero. Units are the caller's.
    aeps : sequence of float, optional
        Annual exceedance probabilities to report; ``DEFAULT_AEPS`` by default.
    method : str, default "mle"
        ``"mle"``, or ``"moments"`` (mean, standard deviation and skew), the fallback
        Ontario's guide names when maximum likelihood has no solution.

    Returns
    -------
    LN3Fit

    Raises
    ------
    AltDistributionError
        On invalid input, or when the method has no solution for the record. A fit is never
        returned at the edge of the search.
    """
    if method not in _METHODS:
        raise AltDistributionError(f"method must be one of {_METHODS}; got {method!r}")
    x = _checked_peaks(peak_flows)
    aep_list = [_checked_aep(a) for a in (DEFAULT_AEPS if aeps is None else aeps)]
    if not aep_list:
        raise AltDistributionError("at least one AEP is needed")

    skew = float(sample_skew(x, bias=False))
    upper = skew < 0.0
    if method == "mle":
        location = _mle_bound(x, upper)
    else:
        if not (skew < 0.0 or skew > 0.0):
            raise AltDistributionError("the sample skew is zero: the moments give no bound")
        location = _moments_bound(x, upper)
        if (upper and location <= x.max()) or (not upper and location >= x.min()):
            raise AltDistributionError(
                f"the moments put the bound at {location:g}, inside the peaks; no fit"
            )
    y = np.log(location - x) if upper else np.log(x - location)
    log_sd = float(y.std(ddof=1))
    if method == "moments":
        # From the moments themselves, so that the fit has the sample mean and variance.
        distance = abs(float(x.mean()) - location)
        log_sd = math.sqrt(math.log(1.0 + float(x.var(ddof=1)) / distance**2))
        log_mean = math.log(distance) - 0.5 * log_sd**2
    else:
        log_mean = float(y.mean())
    if upper:
        logger.warning(
            "three-parameter lognormal fitted with an upper bound of %g (sample skew %.3f): "
            "no quantile exceeds it",
            location,
            skew,
        )
    partial = LN3Fit(
        location=float(location),
        log_mean=log_mean,
        log_sd=log_sd,
        bound="upper" if upper else "lower",
        method=method,
        n=int(x.size),
        anderson_darling=_anderson_darling(y, log_mean, log_sd),
        quantiles=pd.DataFrame(),
    )
    table = pd.DataFrame(
        {
            "aep": aep_list,
            "return_period": [1.0 / a for a in aep_list],
            "flow": [partial.quantile(a) for a in aep_list],
        }
    )
    object.__setattr__(partial, "quantiles", table)
    return partial


@dataclass(frozen=True)
class GEVFit:
    """A generalized extreme value fit.

    ``F(x) = exp(-(1 + shape (x - location) / scale) ** (-1 / shape))``, the form Caissie and
    others (2021) and Coles (2001) write. A positive ``shape`` is a heavy upper tail with no
    upper bound; a negative one has an upper bound; zero is the Gumbel distribution. Hosking
    and scipy write the shape with the opposite sign.

    Attributes
    ----------
    location, scale, shape : float
    method : str
        ``"mle"`` or ``"lmoments"``.
    n : int
    anderson_darling : float
        Ranks fits of one record; it is not a test here.
    quantiles : pandas.DataFrame
        Columns ``aep, return_period, flow``.
    """

    location: float
    scale: float
    shape: float
    method: str
    n: int
    anderson_darling: float
    quantiles: pd.DataFrame = field(compare=False, repr=False)

    def quantile(self, aep: float) -> float:
        """Flow with annual exceedance probability ``aep``."""
        reduced = -math.log(1.0 - _checked_aep(aep))
        if abs(self.shape) < 1e-12:
            return self.location - self.scale * math.log(reduced)
        return self.location + self.scale / self.shape * (reduced**-self.shape - 1.0)


def _gev_lmoments(x: np.ndarray) -> tuple[float, float, float]:
    """Location, scale and shape from the first three L-moments (Hosking and Wallis, 1997)."""
    ordered = np.sort(x)
    n = ordered.size
    i = np.arange(1, n + 1)
    b0 = float(ordered.mean())
    b1 = float(np.sum((i - 1) / (n - 1) * ordered) / n)
    b2 = float(np.sum((i - 1) * (i - 2) / ((n - 1) * (n - 2)) * ordered) / n)
    l1, l2, l3 = b0, 2.0 * b1 - b0, 6.0 * b2 - 6.0 * b1 + b0
    if l2 <= 0.0:
        raise AltDistributionError("the second L-moment is not positive: nothing to fit")
    c = 2.0 / (3.0 + l3 / l2) - math.log(2.0) / math.log(3.0)
    # Hosking's shape k, which is the negative of the shape reported here.
    k = 7.8590 * c + 2.9554 * c * c
    if abs(k) < 1e-9:
        scale = l2 / math.log(2.0)
        return l1 - 0.5772156649015329 * scale, scale, 0.0
    scale = l2 * k / ((1.0 - 2.0**-k) * float(gamma_function(1.0 + k)))
    location = l1 - scale * (1.0 - float(gamma_function(1.0 + k))) / k
    return location, scale, -k


def fit_gev(
    peak_flows: Sequence[float],
    aeps: Optional[Sequence[float]] = None,
    *,
    method: str = "mle",
) -> GEVFit:
    """Fit a generalized extreme value distribution to annual maxima.

    ``method="mle"`` reproduces the GEV quantiles Caissie, Goguen and El-Jabi (2021) publish
    for nine New Brunswick stations. ``"lmoments"`` is the method Ontario's draft guide and
    recent Yukon studies use; on the same nine records it differs from the published values by
    up to 13 percent at the 100-year flood.

    Parameters
    ----------
    peak_flows : sequence of float
        Annual maxima, at least 10, all above zero. Units are the caller's.
    aeps : sequence of float, optional
        Annual exceedance probabilities to report; ``DEFAULT_AEPS`` by default.
    method : str, default "mle"
        ``"mle"`` or ``"lmoments"``.

    Returns
    -------
    GEVFit

    Raises
    ------
    AltDistributionError
        On invalid input, or when maximum likelihood does not converge.
    """
    if method not in _GEV_METHODS:
        raise AltDistributionError(f"method must be one of {_GEV_METHODS}; got {method!r}")
    x = _checked_peaks(peak_flows)
    aep_list = [_checked_aep(a) for a in (DEFAULT_AEPS if aeps is None else aeps)]
    if not aep_list:
        raise AltDistributionError("at least one AEP is needed")

    location, scale, shape = _gev_lmoments(x)
    if method == "mle":
        # scipy's shape is the negative of ours. The L-moment fit is the starting point.
        try:
            c, location, scale = (
                float(v) for v in genextreme.fit(x, -shape, loc=location, scale=scale)
            )
        except (RuntimeError, ValueError) as exc:
            raise AltDistributionError(f"GEV maximum likelihood failed: {exc}") from None
        shape = -c
        if not (math.isfinite(location) and math.isfinite(shape) and scale > 0.0):
            raise AltDistributionError("GEV maximum likelihood did not converge")
    probabilities = np.clip(
        genextreme.cdf(np.sort(x), -shape, loc=location, scale=scale), 1e-12, 1 - 1e-12
    )
    n = x.size
    i = np.arange(1, n + 1)
    statistic = float(
        -n - np.sum((2 * i - 1) * (np.log(probabilities) + np.log1p(-probabilities[::-1]))) / n
    )
    partial = GEVFit(
        location=location,
        scale=scale,
        shape=shape,
        method=method,
        n=int(n),
        anderson_darling=statistic,
        quantiles=pd.DataFrame(),
    )
    table = pd.DataFrame(
        {
            "aep": aep_list,
            "return_period": [1.0 / a for a in aep_list],
            "flow": [partial.quantile(a) for a in aep_list],
        }
    )
    object.__setattr__(partial, "quantiles", table)
    return partial


def compare_distributions(
    bulletin17c: FrequencyResults,
    peak_flows: Sequence[float],
    aeps: Optional[Sequence[float]] = None,
    *,
    method: str = "mle",
) -> pd.DataFrame:
    """Three-parameter lognormal and GEV quantiles beside a Bulletin 17C result.

    The Bulletin 17C fit is the caller's, with whatever skew, thresholds and low-outlier
    treatment it used. The lognormal is fitted to the measured peaks above zero and knows none
    of that; where the Bulletin 17C fit used low outliers, censored or historical years or
    zeros, the difference is logged and listed in ``attrs["notes"]``.

    Parameters
    ----------
    bulletin17c : FrequencyResults
        A Bulletin 17C result, in the same units as ``peak_flows``.
    peak_flows : sequence of float
        The measured annual peaks of the same record.
    aeps : sequence of float, optional
        AEPs to compare; those of the Bulletin 17C result by default. Each has to be one the
        result tabulates (0.667 pairs with its 0.67).
    method : str, default "mle"
        Passed to :func:`fit_ln3`. The GEV is fitted by maximum likelihood.

    Returns
    -------
    pandas.DataFrame
        Columns ``aep, bulletin17c, ln3, ln3_over_bulletin17c, gev, gev_over_bulletin17c``.
        ``attrs["ln3"]`` and ``attrs["gev"]`` are the fits, or ``None`` where a distribution
        had no solution: its column is then blank and ``attrs["notes"]`` says why.
        ``attrs["notes"]`` also lists the differences in the data used.

    Raises
    ------
    AltDistributionError
        When an AEP is not in the Bulletin 17C result, or the peaks are not usable at all.
    """
    tabulated = bulletin17c.quantiles
    available = [float(a) for a in tabulated["aep"]]
    wanted = available if aeps is None else [_checked_aep(a) for a in aeps]
    flows: List[float] = []
    for aep in wanted:
        match = match_aep(available, aep)
        if match is None:
            raise AltDistributionError(
                f"the Bulletin 17C result has no quantile at AEP {aep:g}; it has "
                f"{', '.join(f'{a:g}' for a in available)}"
            )
        row = next(i for i, a in enumerate(available) if same_aep(a, match) and a == match)
        flows.append(float(tabulated["flow_cfs"].iloc[row]))

    x = np.asarray(peak_flows, dtype=float).ravel()
    notes: List[str] = []
    n_zero = int(x.size - np.count_nonzero(x))
    if n_zero:
        notes.append(f"{n_zero} zero-flow years are left out of the lognormal fit")
        x = x[np.nonzero(x)]
    for count, what in (
        (bulletin17c.n_low_outliers, "low outlier(s) that the lognormal fit keeps as measured"),
        (bulletin17c.n_historical, "historical peak(s) that the lognormal fit does not see"),
        (
            bulletin17c.n_censored,
            "censored year(s), low outliers included, that the lognormal fit does not treat "
            "as censored",
        ),
    ):
        if count:
            notes.append(f"the Bulletin 17C fit has {count} {what}")
    table = pd.DataFrame({"aep": wanted, "bulletin17c": flows})
    fits: dict[str, object] = {"ln3": None, "gev": None}
    for name in ("ln3", "gev"):
        try:
            fit: LN3Fit | GEVFit = (
                fit_ln3(x.tolist(), wanted, method=method)
                if name == "ln3"
                else fit_gev(x.tolist(), wanted)
            )
        except AltDistributionError as exc:
            notes.append(f"{name} was not fitted: {exc}")
            table[name] = np.nan
        else:
            fits[name] = fit
            table[name] = fit.quantiles["flow"].to_numpy()
        table[f"{name}_over_bulletin17c"] = table[name] / table["bulletin17c"]
    for note in notes:
        logger.warning("comparison of distributions: %s", note)
    table.attrs.update(fits)
    table.attrs["notes"] = notes
    return table
