"""Bulletin 17B against a published Canadian table: BC's Kootenay streamflow inventory.

"Inventory of Streamflow in the Kootenay Region" (BC, June 2020), Table 4, gives
log-Pearson III quantiles of annual instantaneous peaks at 71 Water Survey of Canada stations,
"based on Bulletin 17B", computed in HEC-SSP from HYDAT to 2017 (report pp. 10-11). Where a year
has a daily maximum but no instantaneous peak, the report estimates the peak with "a ratio of
instantaneous to daily peak flow based on data for other years". The mean of the yearly ratios
reproduces the table; the ratio of sums and the median do not do as well.

The record is rebuilt here from the HYDAT fixtures (fetched 2026-12-28) and run through
:class:`flowfreq.bulletin17b.Bulletin17B` with the station skew. Flows stay in m3/s: the class
labels them cfs, and nothing in it depends on the unit.

A station is compared when the rebuilt record has as many years as the table says. The others
are listed in ``NOT_REBUILT`` with their counts, since HYDAT has been revised since the report.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from flowfreq.bulletin17b import Bulletin17B, Bulletin17BError

FIXTURES = Path(__file__).parent / "fixtures" / "canada_ffa"
RETURN_PERIODS = (200, 100, 50, 25, 20, 10, 5, 2, 1.25, 1.01)
COLUMNS = ("q200", "q100", "q50", "q25", "q20", "q10", "q5", "q2", "q1_25", "q1_01")
LAST_YEAR = 2017
#: Relative tolerance, plus half a unit of the table's second decimal.
RTOL = 0.002
ATOL = 0.005

#: The class asks for 10 peaks; the report fitted this station's 8.
REFUSED = {"08NG085": "K_N for N = 10 to 149 only"}

#: Stations outside the tolerance, largest relative difference first (looked at again on
#: 2026-12-29; none could be made to match). Each published row is an exact log-Pearson III,
#: so its log mean and standard deviation can be read back from it and set against the record:
#: 08NJ168: the row's log mean is 1.597 against the record's 1.140, a factor of 2.9, and its
#: 2-year flow (38.8 m3/s) is above every peak HYDAT now holds (largest 24.8). Not this record.
#: 08NJ026 (3 of 24 years estimated) and 08NH005 (16 of 60): the row's log mean lies between
#: the records built with the mean ratio and with unscaled daily maxima; no way of estimating
#: the missing peaks tried (mean ratio, ratio of sums, median ratio, none) reproduces it.
#: 08NH132, 08NH084 and 08NG078 are within 0.5 percent, just outside the tolerance.
OUTSIDE_TOLERANCE = ("08NJ168", "08NJ026", "08NH005", "08NH132", "08NH084", "08NG078")

#: Published years, then years rebuilt from today's HYDAT. The three with none are Water Survey
#: of Canada stations in Montana, Idaho or Washington, which the BC fixture does not hold.
EXPECTED_NOT_REBUILT = {
    "08NP001": (81, 0),
    "08NH006": (88, 0),
    "08NH032": (89, 0),
    "08NA002": (112, 113),
    "08NF002": (42, 43),
    "08NH120": (52, 53),
    "08NE039": (69, 70),
    "08NN023": (42, 44),
    "08NH138": (17, 20),
    "08NE001": (44, 46),
    "08NE006": (52, 55),
    "08NJ013": (93, 94),
}

PUBLISHED = pd.read_csv(FIXTURES / "bc_kootenay_2020_table_4_lp3_quantiles.csv").set_index(
    "station"
)


def _series(name: str, column: str) -> pd.DataFrame:
    frame = pd.read_csv(FIXTURES / name)
    return frame[frame["year"] <= LAST_YEAR].pivot(index="year", columns="station", values=column)


INSTANTANEOUS = _series("hydat_bc_instantaneous_peaks.csv.gz", "peak_cms")
DAILY = _series("hydat_bc_daily_maxima.csv.gz", "max_daily_cms")


def rebuilt_record(station: str) -> pd.Series:
    """Instantaneous peaks, with the other years estimated from the daily maximum."""
    peaks = INSTANTANEOUS[station].dropna() if station in INSTANTANEOUS else pd.Series(dtype=float)
    daily = DAILY[station].dropna() if station in DAILY else pd.Series(dtype=float)
    both = peaks.index.intersection(daily.index)
    missing = daily.index.difference(peaks.index)
    if len(missing) == 0 or len(both) == 0:
        return peaks
    ratio = float((peaks[both] / daily[both]).mean())
    return pd.concat([peaks, daily[missing] * ratio]).sort_index()


def _rebuilt(station: str) -> bool:
    return len(rebuilt_record(station)) == int(PUBLISHED.loc[station, "years"])


COMPARED = [s for s in PUBLISHED.index if _rebuilt(s)]
NOT_REBUILT = [s for s in PUBLISHED.index if not _rebuilt(s)]


def _fit(station: str) -> np.ndarray:
    record = rebuilt_record(station)
    aeps = [1.0 / t for t in RETURN_PERIODS]
    result = Bulletin17B(record.tolist(), record.index.tolist(), aeps=aeps).run_analysis()
    return result.quantiles.set_index("aep")["flow_cfs"].reindex(aeps).to_numpy()


def test_most_of_the_table_is_rebuilt() -> None:
    assert len(PUBLISHED) == 71
    counts = {s: (int(PUBLISHED.loc[s, "years"]), len(rebuilt_record(s))) for s in NOT_REBUILT}
    assert counts == EXPECTED_NOT_REBUILT
    assert len(COMPARED) == 71 - len(EXPECTED_NOT_REBUILT)


def _cases() -> list[object]:
    marked = pytest.mark.xfail(strict=True, reason="differs from the published table")
    return [pytest.param(s, marks=marked) if s in OUTSIDE_TOLERANCE else s for s in COMPARED]


@pytest.mark.parametrize("station", _cases())
def test_quantiles_match_the_published_table(station: str) -> None:
    if station in REFUSED:
        with pytest.raises(Bulletin17BError, match=REFUSED[station]):
            _fit(station)
        return
    published = PUBLISHED.loc[station, list(COLUMNS)].to_numpy(dtype=float)
    np.testing.assert_allclose(_fit(station), published, rtol=RTOL, atol=ATOL)
