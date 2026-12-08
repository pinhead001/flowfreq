"""Bulletin17B against the output of USGS program PEAKFQ, as printed in its manuals.

``tests/fixtures/b17b/peakfq5/`` holds the sample output of PeakFq 5.0 Beta 8 from the 2006
manual (Techniques and Methods 4-B4, Appendix D.3): Big Sandy River at Bruceton, TN, a
systematic record with no outliers. That manual has no historic, low-outlier or zero-flow
case, so ``tests/fixtures/b17b/peakfq23/`` adds the five examples printed in the 1998 draft
manual for PEAKFQ 2.3: Fishkill Creek, Floyd River (a high outlier and an 82-year historic
period), Back Creek (a low outlier), Orestimba Creek (zero years and a low outlier) and
Sugar Creek (a historic peak and a low outlier). The fixture READMEs give the pages.

A printed number agrees when flowfreq's value rounds to it: the frequency tables print four
significant figures, the moments four decimals and the skews three. Where the two programs
do not agree to that precision the test is a strict xfail that says why, or that the cause
was not found. What was found:

* PeakFQ's generalized skew from its Plate I map has more digits than the printed -0.189.
* PEAKFQ's confidence limits, and PeakFQ 5's expected-probability flows, come within 1.1
  half-units of the printed digit when the normal deviate is the rational approximation of
  Abramowitz and Stegun 26.2.23 (error up to 4.5e-4) and the Student t quantile is its
  expansion 26.7.5 in that deviate; with exact deviates they miss by up to 2.2 and 6.5.
  Both manuals give the formulas but not how the deviates are computed; this is inferred
  from the residuals, whose signs follow 26.2.23's error curve.
* PEAKFQ 2.3's conditional probability adjustment (Appendix 5) gives a different curve
  from eqs. 5-1 to 5-5, and its expected-probability column differs too. Neither cause was
  found; the xfails list what was ruled out.
* Four PEAKFQ 2.3 values miss the rounding boundary by a few hundredths of a half-unit: two
  high-outlier thresholds (about 1.5e-6 relative, the size of one single-precision ulp of a
  log10 flow near 4.6) and two systematic-record flows (``NEAR_MISSES``). They are pinned,
  not hidden: a new miss, or one of these going away, fails.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple, Optional

import numpy as np
import pytest
from scipy.optimize import brentq
from scipy.special import ndtr, ndtri

from flowfreq.bulletin17b import (
    Bulletin17B,
    Bulletin17BResults,
    confidence_deviates,
    expected_probability,
)
from flowfreq.core import kfactor

FIXTURES = Path(__file__).parent / "fixtures" / "b17b"

#: The generalized skew's mean square error: PeakFQ squares the printed standard error 0.550.
SKEW_MSE = 0.55**2

#: Big Sandy's generalized skew as printed, and a value with the digits PeakFQ did not print.
#: The Bulletin 17B column pins the weighted skew to -0.18820..-0.18802, which with the
#: station skew and both MSEs takes a generalized skew of -0.19008..-0.18945. Rounding to
#: the printed -0.189 leaves -0.18950..-0.18945.
BIG_SANDY_SKEW = -0.189
BIG_SANDY_SKEW_UNPRINTED = -0.18948

AS_REASON = (
    "PEAKFQ's normal deviate is approximate. With the Abramowitz and Stegun 26.2.23 deviate "
    "(and 26.7.5 for Student's t) every printed value is reproduced within 1.1 half-units "
    "of its last digit; see the tests named with_approximate_deviates."
)
CONDITIONAL_REASON = (
    "PEAKFQ 2.3's conditional probability adjustment (Appendix 5) gives a different "
    "synthetic curve from eqs. 5-1 to 5-5: Back Creek B17B skew 0.565 printed against 0.577, "
    "Orestimba systematic skew -0.942 against -0.955. Not explained by solving eq. 13 exactly "
    "instead of eq. 5-3, by interpolating K in the Appendix 3 table, by weighting the skew "
    "before the adjustment, or by the record length of the skew MSE. Cause not found."
)
EP23_REASON = (
    "PEAKFQ 2.3's expected-probability column differs by up to 22 half-units of the printed "
    "digit (Fishkill, 0.04 AEP), with exact or Abramowitz-Stegun deviates, at N or H. "
    "PeakFQ 5's column is reproduced (Big Sandy). Cause not found."
)
SINGLE_PRECISION_REASON = (
    "flowfreq's threshold is about 1.5e-6 (relative) from the printed one, past the rounding "
    "boundary by under 0.1 cfs; that is the size of one single-precision ulp of a log10 flow "
    "near 4.6. Not investigated further"
)

#: PEAKFQ 2.3 systematic-record flows that miss the printed digit, by at most 1.06 half-units.
NEAR_MISSES = {"fishkill": ["0.8000"], "back_creek": ["0.0050"]}

#: How close the Abramowitz-Stegun deviates bring flowfreq to PEAKFQ, in half-units.
AS_UNITS = 1.1


class Record(NamedTuple):
    """The input of one PEAKFQ run, read from its printed input listing."""

    water_years: list[int]
    peaks_cfs: list[float]
    historic_peaks: list[tuple[int, float]]


class Station(NamedTuple):
    """A printed run and the options it was made with."""

    path: str
    generalized_skew: float
    historic_period: Optional[tuple[int, int]]


STATIONS = {
    "big_sandy": Station("peakfq5/big_sandy_03606500", BIG_SANDY_SKEW, None),
    "fishkill": Station("peakfq23/fishkill_01373500", 0.6, None),
    "floyd": Station("peakfq23/floyd_06600500", -0.3, (1892, 1973)),
    "back_creek": Station("peakfq23/back_creek_01614000", 0.5, None),
    "orestimba": Station("peakfq23/orestimba_11274500", -0.3, None),
    "sugar": Station("peakfq23/sugar_03339500", -0.4, (1876, 1977)),
}
PEAKFQ23 = [name for name in STATIONS if name != "big_sandy"]
CONDITIONAL = {"back_creek", "orestimba", "sugar"}


@lru_cache(maxsize=None)
def load(name: str) -> dict[str, Any]:
    """The fixture of station ``name`` as printed."""
    with open(FIXTURES / f"{STATIONS[name].path}.json", encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data


def record(name: str) -> Record:
    """Peaks as PEAKFQ used them.

    A minus-flagged discharge was bypassed. A minus-flagged water year is a historic peak.
    """
    years: list[int] = []
    flows: list[float] = []
    historic: list[tuple[int, float]] = []
    for row in load(name)["input_listing"]:
        year, flow = int(row["water_year"]), float(row["discharge"])
        if flow < 0:
            continue
        if year < 0:
            historic.append((-year, flow))
        else:
            years.append(year)
            flows.append(flow)
    return Record(years, flows, historic)


def aeps(name: str) -> list[float]:
    return [float(row["aep"]) for row in load(name)["frequency_table"]]


@lru_cache(maxsize=None)
def bull17b(name: str, generalized_skew: Optional[float] = None) -> Bulletin17BResults:
    """The Bulletin 17B estimate, with the station's generalized skew unless one is given."""
    st = STATIONS[name]
    r = record(name)
    return Bulletin17B(
        r.peaks_cfs,
        r.water_years,
        generalized_skew=st.generalized_skew if generalized_skew is None else generalized_skew,
        generalized_skew_mse=SKEW_MSE,
        historic_peaks=r.historic_peaks or None,
        historic_period=st.historic_period,
        aeps=aeps(name),
    ).run_analysis()


@lru_cache(maxsize=None)
def systematic(name: str) -> Bulletin17BResults:
    """PEAKFQ's systematic-record curve.

    The station skew alone, no historic information, and no low-outlier test: zero years
    still get the conditional probability adjustment.
    """
    r = record(name)
    return Bulletin17B(
        r.peaks_cfs, r.water_years, low_outlier_threshold=1e-6, aeps=aeps(name)
    ).run_analysis()


def half_unit(text: str) -> float:
    """Half a unit in the last digit of a printed table value.

    Flows are printed to four significant figures in a field with a decimal ("10660.0" is
    1066 tens); smaller numbers keep their printed decimals.
    """
    value = abs(float(text))
    decimals = len(text.split(".")[1]) if "." in text else 0
    significant = 0.5 * 10.0 ** (math.floor(math.log10(value)) - 3) if value else 0.0
    return max(significant, 0.5 * 10.0**-decimals)


def misses(values: Any, column: str, name: str, units: float = 1.0) -> list[tuple[str, float]]:
    """Rows where a value is more than ``units`` half-units from the printed one.

    Returns (AEP, distance in half-units). Rows printed "--" are skipped.
    """
    out = []
    for value, row in zip(values, load(name)["frequency_table"]):
        text = row[column]
        if text.strip() == "--":
            continue
        distance = abs(float(value) - float(text)) / half_unit(text)
        if distance > units * (1.0 + 1e-9):
            out.append((row["aep"], round(distance, 2)))
    return out


def rounds_to(value: float, text: str) -> bool:
    """``value`` rounded to the decimals of ``text`` equals it."""
    decimals = len(text.split(".")[1]) if "." in text else 0
    return abs(value - float(text)) <= 0.5 * 10.0**-decimals * (1.0 + 1e-9)


def message_value(name: str, code: str, index: int = -1) -> str:
    """A number from the PEAKFQ message ``code``, as printed."""
    for text in load(name)["messages"]:
        if code in text:
            return text.split()[index]
    raise KeyError(code)


def low_criterion(name: str) -> str:
    """Printed low-outlier criterion: 'no low outliers below' or 'low outliers dropped'."""
    for code in ("WCF195I", "WCF198I"):
        try:
            return message_value(name, code)
        except KeyError:
            pass
    raise KeyError("no low-outlier message")


def high_criterion(name: str) -> str:
    """Printed high-outlier threshold of eq. 7; the second number when a user value replaced it."""
    try:
        return message_value(name, "WCF161I")
    except KeyError:
        return message_value(name, "WCF163I")


# --- Abramowitz and Stegun approximations, for the tests that explain the differences --------


def as_normal_deviate(p: float) -> float:
    """Normal deviate exceeded with probability ``p``, Abramowitz and Stegun 26.2.23."""
    q = min(p, 1.0 - p)
    t = math.sqrt(-2.0 * math.log(q))
    x = t - (2.515517 + 0.802853 * t + 0.010328 * t * t) / (
        1.0 + 1.432788 * t + 0.189269 * t * t + 0.001308 * t**3
    )
    return x if p <= 0.5 else -x


def as_t_quantile(p: float, df: int) -> float:
    """Student t exceeded with probability ``p``: 26.7.5 in the 26.2.23 deviate."""
    x = as_normal_deviate(p)
    g1 = (x**3 + x) / 4
    g2 = (5 * x**5 + 16 * x**3 + 3 * x) / 96
    g3 = (3 * x**7 + 19 * x**5 + 17 * x**3 - 15 * x) / 384
    g4 = (79 * x**9 + 776 * x**7 + 1482 * x**5 - 1920 * x**3 - 945 * x) / 92160
    return float(x + g1 / df + g2 / df**2 + g3 / df**3 + g4 / df**4)


def limits(res: Bulletin17BResults, z: float) -> tuple[np.ndarray, np.ndarray]:
    """Lower and upper limits in cfs from flowfreq's eqs. 9-4 to 9-6 with deviate ``z``."""
    k = np.asarray(res.quantiles["K_factor"], dtype=float)
    k_up, k_lo = confidence_deviates(k, res.n_years, z)
    return 10.0 ** (res.mean_log + k_lo * res.std_log), 10.0 ** (res.mean_log + k_up * res.std_log)


def expected_probability_flows(res: Bulletin17BResults, approximate: bool) -> list[float]:
    """Flows whose expected probability (eq. 11-1) is each AEP of the table.

    With ``approximate`` the nominal AEP comes from PEAKFQ's eq. 18 with the
    Abramowitz-Stegun t quantile; otherwise flowfreq's ``expected_probability`` is inverted.
    """
    n = res.n_years
    out = []
    for p in res.quantiles["aep"]:
        if approximate:
            nominal = float(ndtr(-as_t_quantile(p, n - 1) * math.sqrt((n + 1) / n)))
        else:
            nominal = brentq(
                lambda x: float(expected_probability(np.array([x]), n)[0]) - p,
                1e-9,
                1 - 1e-9,
                xtol=1e-15,
            )
        out.append(10.0 ** (res.mean_log + res.std_log * kfactor(res.skew_used, nominal)))
    return out


# --- PeakFQ 5: Big Sandy River at Bruceton, TN (TM 4-B4 Appendix D.3) ---------------------


def test_big_sandy_input_and_outliers():
    data = load("big_sandy")
    res = bull17b("big_sandy")
    assert data["summary"]["Systematic peaks in analysis"] == str(res.n_systematic) == "44"
    assert data["summary"]["Historic peaks in analysis"] == "0"
    assert res.low_outliers == [] and res.high_outliers == []
    assert rounds_to(res.low_outlier_threshold, low_criterion("big_sandy"))  # 921.3
    assert rounds_to(res.high_outlier_threshold, high_criterion("big_sandy"))  # 26151.7


def test_big_sandy_parameters():
    printed = load("big_sandy")["parameters"]
    res = bull17b("big_sandy")
    for row in ("systematic_record", "bull17b_estimate"):
        assert rounds_to(res.mean_log, printed[row]["mean"])
        assert rounds_to(res.std_log, printed[row]["standard_deviation"])
    assert rounds_to(res.skew_station, printed["systematic_record"]["skew"])  # -0.187
    assert rounds_to(res.skew_generalized or 0.0, load("big_sandy")["summary"]["Generalized skew"])
    assert rounds_to(res.skew_weighted or 0.0, printed["bull17b_estimate"]["skew"])  # -0.188


def test_big_sandy_systematic_record_column():
    got = systematic("big_sandy").quantiles["flow_cfs"]
    assert misses(got, "systematic_record", "big_sandy") == []


_UNPRINTED = (
    "PeakFQ's map skew has digits the printed -0.189 does not; with -0.18948, which also "
    "prints as -0.189, every row agrees (test_big_sandy_bull17b_column_unprinted_skew_digits)"
)


@pytest.mark.parametrize(
    "aep",
    [
        (
            pytest.param(a, marks=pytest.mark.xfail(strict=True, reason=_UNPRINTED))
            if a in (0.995, 0.01)
            else a
        )
        for a in aeps("big_sandy")
    ],
)
def test_big_sandy_bull17b_column_printed_skew(aep):
    res = bull17b("big_sandy")
    row = aeps("big_sandy").index(aep)
    got = res.quantiles["flow_cfs"].iloc[row]
    text = load("big_sandy")["frequency_table"][row]["bull17b_estimate"]
    assert abs(got - float(text)) <= half_unit(text)


def test_big_sandy_bull17b_column_unprinted_skew_digits():
    res = bull17b("big_sandy", BIG_SANDY_SKEW_UNPRINTED)
    assert round(BIG_SANDY_SKEW_UNPRINTED, 3) == BIG_SANDY_SKEW
    assert rounds_to(res.skew_weighted or 0.0, "-0.188")
    assert misses(res.quantiles["flow_cfs"], "bull17b_estimate", "big_sandy") == []


@pytest.mark.parametrize("name", ["big_sandy", "fishkill", "floyd"])
@pytest.mark.xfail(strict=True, reason=AS_REASON)
def test_confidence_limits(name):
    res = bull17b(name, BIG_SANDY_SKEW_UNPRINTED if name == "big_sandy" else None)
    assert misses(res.quantiles["lower"], "lower_95", name) == []
    assert misses(res.quantiles["upper"], "upper_95", name) == []


@pytest.mark.parametrize("name", ["big_sandy", "fishkill", "floyd"])
def test_confidence_limits_with_approximate_deviates(name):
    """flowfreq's eqs. 9-4 to 9-6, given 26.2.23's deviate, reproduce PEAKFQ's limits.

    Within 1.1 half-units of every printed limit; with the exact deviate (flowfreq's own
    limits, checked to be what ``limits`` gives) they miss by up to 4.4.
    """
    res = bull17b(name, BIG_SANDY_SKEW_UNPRINTED if name == "big_sandy" else None)
    exact_lower, exact_upper = limits(res, float(ndtri(0.95)))
    assert np.allclose(exact_lower, res.quantiles["lower"], rtol=1e-12)
    assert np.allclose(exact_upper, res.quantiles["upper"], rtol=1e-12)
    lower, upper = limits(res, as_normal_deviate(0.05))
    assert misses(lower, "lower_95", name, AS_UNITS) == []
    assert misses(upper, "upper_95", name, AS_UNITS) == []


@pytest.mark.xfail(strict=True, reason=AS_REASON)
def test_big_sandy_expected_probability():
    res = bull17b("big_sandy", BIG_SANDY_SKEW_UNPRINTED)
    got = expected_probability_flows(res, approximate=False)
    assert misses(got, "expected_probability_estimate", "big_sandy") == []


def test_big_sandy_expected_probability_with_approximate_deviates():
    """PeakFQ 5's eq. 18 with the 26.7.5 t quantile, then flowfreq's curve.

    Within 1.1 half-units of every printed value; the exact t quantile misses by up to 6.5.
    """
    res = bull17b("big_sandy", BIG_SANDY_SKEW_UNPRINTED)
    got = expected_probability_flows(res, approximate=True)
    assert misses(got, "expected_probability_estimate", "big_sandy", AS_UNITS) == []
    exact = expected_probability_flows(res, approximate=False)
    assert misses(exact, "expected_probability_estimate", "big_sandy", 6.6) == []


# --- Plotting positions -------------------------------------------------------------------


@pytest.mark.parametrize("name", list(STATIONS))
def test_bull17b_plotting_positions(name):
    """Weibull positions, historically weighted at Floyd and Sugar (eqs. 6-6 to 6-8)."""
    got = bull17b(name).plotting_positions.set_index("year")["exceedance"]
    rows = [r for r in load(name)["plotting_positions"] if r["bull17b_estimate"].strip() != "--"]
    assert len(rows) >= 24
    for row in rows:
        year = abs(int(row["water_year"]))
        assert rounds_to(float(got.loc[year]), row["bull17b_estimate"]), row


# --- PEAKFQ 2.3 (1998 draft manual, Figures 4 to 8) -----------------------------------------


@pytest.mark.parametrize("name", PEAKFQ23)
def test_peakfq23_low_outliers(name):
    res = bull17b(name)
    assert rounds_to(res.low_outlier_threshold, low_criterion(name))
    dropped = [m for m in load(name)["messages"] if "WCF198I" in m]
    expected = int(dropped[0].split()[-2]) if dropped else 0
    assert len(res.low_outliers) == expected


@pytest.mark.parametrize(
    "name",
    [
        (
            pytest.param(n, marks=pytest.mark.xfail(strict=True, reason=SINGLE_PRECISION_REASON))
            if n in ("orestimba", "sugar")
            else n
        )
        for n in PEAKFQ23
    ],
)
def test_peakfq23_high_outlier_threshold(name):
    assert rounds_to(bull17b(name).high_outlier_threshold, high_criterion(name))


def test_peakfq23_historic_adjustments():
    floyd, sugar = bull17b("floyd"), bull17b("sugar")
    assert floyd.historic is not None and sugar.historic is not None
    assert str(floyd.historic.h) == load("floyd")["summary"]["Years of historic record"]
    assert str(sugar.historic.h) == load("sugar")["summary"]["Years of historic record"]
    # WCF165I prints the high outliers and the historic peaks above the threshold.
    assert floyd.high_outliers == [(1953, 71500.0)] and floyd.historic.z == 1
    assert sugar.high_outliers == [] and sugar.historic.z == 1


@pytest.mark.parametrize("name", PEAKFQ23)
def test_peakfq23_flood_base(name):
    """The B17B row's flood base and its exceedance probability, P~ of eq. 5-1."""
    printed = load(name)["parameters"]
    res = bull17b(name)
    row = printed["bull17b_estimate"]
    if res.conditional is None:
        assert row["flood_base_discharge"] == "0.0"
        assert row["flood_base_exceedance_probability"] == "1.0000"
    else:
        assert rounds_to(res.low_outlier_threshold, row["flood_base_discharge"])
        assert rounds_to(res.conditional.p_tilde, row["flood_base_exceedance_probability"])
    sys_row = printed["systematic_record"]
    p_sys = systematic(name).conditional
    assert rounds_to(
        1.0 if p_sys is None else p_sys.p_tilde, sys_row["flood_base_exceedance_probability"]
    )


def _xfail_if(names: set[str], reason: str) -> list[Any]:
    return [
        pytest.param(n, marks=pytest.mark.xfail(strict=True, reason=reason)) if n in names else n
        for n in PEAKFQ23
    ]


@pytest.mark.parametrize("name", _xfail_if({"orestimba"}, CONDITIONAL_REASON))
def test_peakfq23_systematic_record(name):
    printed = load(name)["parameters"]["systematic_record"]
    res = systematic(name)
    assert rounds_to(res.mean_log, printed["mean"])
    assert rounds_to(res.std_log, printed["standard_deviation"])
    assert rounds_to(res.skew_used, printed["skew"])
    near = misses(res.quantiles["flow_cfs"], "systematic_record", name)
    assert [aep for aep, _ in near] == NEAR_MISSES.get(name, [])
    assert misses(res.quantiles["flow_cfs"], "systematic_record", name, 1.06) == []


@pytest.mark.parametrize("name", _xfail_if(CONDITIONAL, CONDITIONAL_REASON))
def test_peakfq23_bull17b_estimate(name):
    printed = load(name)["parameters"]["bull17b_estimate"]
    res = bull17b(name)
    assert rounds_to(res.mean_log, printed["mean"])
    assert rounds_to(res.std_log, printed["standard_deviation"])
    assert rounds_to(res.skew_used, printed["skew"])
    assert misses(res.quantiles["flow_cfs"], "bull17b_estimate", name) == []


@pytest.mark.parametrize("name", ["fishkill", "floyd"])
@pytest.mark.xfail(strict=True, reason=EP23_REASON)
def test_peakfq23_expected_probability(name):
    res = bull17b(name)
    for approximate in (False, True):
        got = expected_probability_flows(res, approximate)
        assert misses(got, "expected_probability_estimate", name) == []
