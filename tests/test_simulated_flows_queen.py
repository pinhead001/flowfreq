"""``simulated_change`` against a published table of flood ratios.

Queen, Mote, Rupp, Chegwidden and Nijssen (2021), "Ubiquitous increases in flood magnitude
in the Columbia River basin under climate change", Hydrol. Earth Syst. Sci. 25, 257-272,
doi:10.5194/hess-25-257-2021 (CC BY 4.0), Table 1: the ratio of the 10-year and 100-year
floods of 2050-2099 to those of 1950-1999, averaged over 40 runs of the Columbia River
Climate Change dataset (RCP8.5, MACA downscaling, ten GCMs, four hydrologic models), with
the smallest and largest ratio among the runs.

The fixtures hold the water-year maxima of those 40 runs at two of the table's sites, taken
from the dataset (doi:10.5281/zenodo.854763, CC BY 4.0). Water year 1950 starts in the
dataset's first month and is left out. Each maximum is given here as a one-day "daily"
series, which is all the fit uses.

The study fitted a generalized extreme value distribution; this fits Bulletin 17C. At the
10-year flood the two agree to the table's second decimal or one step from it. At the
100-year flood they differ more, and the tolerance says so. All 75 sites of the table are
in ``docs/superpowers/specs/2026-12-31-future-flow-from-climate-grids-design.md``.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from flowfreq import simulated_flows as sf

FIXTURES = Path(__file__).parent / "fixtures" / "crcc"

# site: {AEP: (average, smallest, largest)} as printed in Table 1.
PUBLISHED = {
    "TDA": {0.1: (1.03, 0.90, 1.20), 0.01: (1.05, 0.81, 1.52)},
    "ALBO": {0.1: (1.40, 1.11, 1.73), 0.01: (1.47, 0.89, 2.40)},
}
MEAN_TOLERANCE = {0.1: 0.02, 0.01: 0.10}


@pytest.fixture(scope="module", params=sorted(PUBLISHED))
def site_change(request):
    site = request.param
    maxima = pd.read_csv(FIXTURES / f"{site}_water_year_maxima.csv", index_col="water_year")
    days = pd.to_datetime([f"{year}-01-01" for year in maxima.index])
    runs = {run: pd.Series(maxima[run].to_numpy(), index=days, name="flow_cfs") for run in maxima}
    change = sf.simulated_change(
        runs,
        (1951, 1999),
        (2050, 2099),
        name=f"{site}, 2050-2099 over 1951-1999",
        scenario="RCP8.5",
        citation=sf.CRCC_CITATION,
        aeps=(0.1, 0.01),
        min_days=1,
    )
    return site, change.summary.set_index("aep")


@pytest.mark.slow
@pytest.mark.parametrize("aep", [0.1, 0.01])
def test_mean_ratio_matches_the_published_table(site_change, aep):
    site, summary = site_change
    published = PUBLISHED[site][aep][0]
    assert summary.loc[aep, "n_models"] == 40
    assert summary.loc[aep, "mean_ratio"] == pytest.approx(published, abs=MEAN_TOLERANCE[aep])


@pytest.mark.slow
def test_range_of_runs_at_the_ten_year_flood_matches(site_change):
    site, summary = site_change
    _, smallest, largest = PUBLISHED[site][0.1]
    assert summary.loc[0.1, "min_ratio"] == pytest.approx(smallest, abs=0.03)
    assert summary.loc[0.1, "max_ratio"] == pytest.approx(largest, abs=0.03)
