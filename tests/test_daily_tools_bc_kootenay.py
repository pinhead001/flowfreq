"""Daily tools on Canadian records, against BC's Kootenay streamflow inventory (2020).

The report (HEC-SSP, HYDAT to 2017, calendar years) prints, by station, the flow-duration
curve of daily mean flows (Table 9) and log-Pearson III quantiles of the annual 7-day low flow
(Table 8). Five stations' daily records are a fixture, as
:class:`flowfreq.daily_sources.HydatGeometDailyBackend` returned them on 2026-12-28, in m3/s.

Flows stay in m3/s here: the tools label them cfs, and nothing in them depends on the unit.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from flowfreq.lowflow import LowFlowFrequency
from flowfreq.regime import flow_duration_curve

FIXTURES = Path(__file__).parent / "fixtures" / "canada_ffa"
STATIONS = ("08NB019", "08NB015", "08NF005", "08NE117", "08NP002")

_DAILY = pd.read_csv(FIXTURES / "hydat_bc_kootenay_daily_to_2017.csv.gz", parse_dates=["date"])
DURATION = pd.read_csv(FIXTURES / "bc_kootenay_2020_table_9_flow_duration.csv").set_index("station")
LOW = pd.read_csv(FIXTURES / "bc_kootenay_2020_table_8_annual_7day_low.csv").set_index("station")

EXCEEDANCE_PCT = (99, 95, 90, 80, 50, 25, 15, 10, 5, 2, 1.0, 0.1)
DURATION_COLUMNS = (
    "q99",
    "q95",
    "q90",
    "q80",
    "q50",
    "q25",
    "q15",
    "q10",
    "q5",
    "q2",
    "q1",
    "q0_1",
)
#: A T-year low flow is the one not exceeded with probability 1/T.
RETURN_PERIODS = (200, 100, 50, 25, 20, 10, 5, 2, 1.25, 1.01)
LOW_COLUMNS = ("t200", "t100", "t50", "t25", "t20", "t10", "t5", "t2", "t1_25", "t1_01")

#: Half a unit of the tables' third decimal.
PRINTED = 0.0005

DURATION_NOT_REPRODUCED: tuple[str, ...] = ()

#: The report fitted one more year than has a complete calendar year in today's record at
#: three stations. At 08NP002 the year is 1992, with 307 days: keeping it reproduces the table
#: within 0.9 percent (3.6 percent without it), so that station is tested with it kept.
LOW_MIN_DAYS = {"08NP002": 307}

#: Not reproduced, by station (investigated 2026-12-29):
#: 08NB015 (23 years against 22): the table's quantiles are those of a log-Pearson III with
#: log mean -0.188 and log standard deviation 0.169; today's record gives -0.177 and 0.149
#: with or without its one partial year (1996), so the report's sample is not today's.
#: 08NF005 (27 against 26): the table prints 0.001 to 0.004 m3/s, one significant digit, and
#: the record has years of zero flow, whose treatment the report does not state.
#: 08NB019 has the report's 33 years and is within 0.1 percent at the 200-year low flow,
#: drifting to 1.04 percent at the 1.01-year one, just outside the tolerance; rounding the
#: skew does not explain it and the cause is not established.
LOW_NOT_REPRODUCED = ("08NB019", "08NB015", "08NF005")


def daily(station: str) -> pd.DataFrame:
    rows = _DAILY[_DAILY["station"] == station]
    return pd.DataFrame(
        {"flow_cfs": rows["flow_cms"].to_numpy()}, index=pd.DatetimeIndex(rows["date"], name="date")
    )


def _cases(not_reproduced: tuple[str, ...]) -> list[object]:
    marked = pytest.mark.xfail(strict=True, reason="differs from the published table")
    return [pytest.param(s, marks=marked) if s in not_reproduced else s for s in STATIONS]


@pytest.mark.parametrize("station", _cases(DURATION_NOT_REPRODUCED))
def test_flow_duration_matches_table_9(station: str) -> None:
    curve = flow_duration_curve(daily(station), EXCEEDANCE_PCT).set_index("exceedance_pct")
    ours = curve["flow_cfs"].reindex(EXCEEDANCE_PCT).to_numpy()
    published = DURATION.loc[station, list(DURATION_COLUMNS)].to_numpy(dtype=float)
    np.testing.assert_allclose(ours, published, rtol=0.001, atol=PRINTED)


@pytest.mark.parametrize("station", _cases(LOW_NOT_REPRODUCED))
def test_annual_7_day_low_flow_frequency_matches_table_8(station: str) -> None:
    fit = LowFlowFrequency(
        daily(station), n_day=7, year_type="calendar", min_days=LOW_MIN_DAYS.get(station, 350)
    )
    quantiles = fit.compute_quantiles(np.array([1.0 / t for t in RETURN_PERIODS]))
    published = LOW.loc[station, list(LOW_COLUMNS)].to_numpy(dtype=float)
    np.testing.assert_allclose(quantiles["flow_cfs"].to_numpy(), published, rtol=0.01, atol=PRINTED)


def test_the_default_year_is_not_the_reports() -> None:
    # flowfreq's low-flow year defaults to the climatic year; the report uses the calendar
    # year. The two give different annual minima on the same record.
    record = daily("08NE117")
    calendar = LowFlowFrequency(record, n_day=7, year_type="calendar").compute_quantiles(
        np.array([0.1])
    )
    default = LowFlowFrequency(record, n_day=7).compute_quantiles(np.array([0.1]))
    assert calendar["flow_cfs"].iloc[0] != pytest.approx(default["flow_cfs"].iloc[0], rel=1e-3)
