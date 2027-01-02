"""``simulated_flows``: change in flood quantiles from simulated daily flows.

The site file written here has the header of a real file of the Columbia River Climate
Change dataset (doi:10.5281/zenodo.854763) and made-up flows, so the answers are
arithmetic.
"""

from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from flowfreq import simulated_flows as sf
from flowfreq.future_flow import apply_change_factors

HEADER = """# Global attributes:
# dataset_title : Hydrologic Response of the Columbia River Basin to Climate Change
# dataset_doi : 10.5281/zenodo.854763
# experiment_climate : CMIP5
# models_climate_name : CNRM-CM5
# models_rcp_name : RCP85
# models_downscaling_name : BCSD
# models_hydrologic_name : VIC
# models_hydrologic_parameter_set_name : P1
# time_step : daily
# location_name : DONAL
# location_latitude : 51.4833333333 N
# location_longitude : -117.179166667 E
# location_description : COLUMBIA RIVER AT DONALD
#
# Variable attributes:
# short_name : streamflow
# units : {units}
# missing_value : -9999
#
date,streamflow
"""


def site_file(rows, units="cfs") -> str:
    return HEADER.format(units=units) + "\n".join(f"{d},{q}" for d, q in rows) + "\n"


def daily(first_year: int, last_year: int, *, scale_after=None, factor=1.0, seed=0) -> pd.Series:
    """Daily flows with one flood each June; floods after ``scale_after`` are scaled."""
    days = pd.date_range(f"{first_year - 1}-10-01", f"{last_year}-09-30", freq="D")
    flows = pd.Series(100.0, index=days)
    rng = np.random.default_rng(seed)
    for year in range(first_year, last_year + 1):
        peak = 1000.0 * float(np.exp(rng.normal(0.0, 0.3)))
        if scale_after is not None and year > scale_after:
            peak *= factor
        flows[pd.Timestamp(year=year, month=6, day=15)] = peak
    return flows


def shifted(base: pd.Series, years: int, factor: float) -> pd.Series:
    """``base`` followed by a copy of itself ``years`` later with every flow scaled."""
    later = base * factor
    later.index = later.index + pd.DateOffset(years=years)
    return pd.concat([base, later[~later.index.isin(base.index)]]).sort_index()


def test_read_crcc_parses_flows_and_attributes():
    text = site_file([("1950-01-01", 1151.202), ("1950-01-02", -9999), ("1950-01-03", 2620.255)])
    flows = sf.read_crcc(io.StringIO(text))
    assert flows.index[0] == pd.Timestamp("1950-01-01") and flows.name == "flow_cfs"
    assert flows.iloc[0] == pytest.approx(1151.202) and np.isnan(flows.iloc[1])
    assert flows.attrs["run"] == "CNRM-CM5_RCP85_BCSD_VIC_P1"
    assert flows.attrs["location_description"] == "COLUMBIA RIVER AT DONALD"
    assert flows.attrs["latitude"] == pytest.approx(51.4833333333)
    assert flows.attrs["longitude"] == pytest.approx(-117.179166667)


def test_read_crcc_reads_a_path_and_refuses_other_files(tmp_path):
    path = tmp_path / "site.csv"
    path.write_text(site_file([("1950-01-01", 5.0)]))
    assert sf.read_crcc(path).iloc[0] == pytest.approx(5.0)
    with pytest.raises(ValueError, match="not cfs"):
        sf.read_crcc(io.StringIO(site_file([("1950-01-01", 5.0)], units="m3/s")))
    with pytest.raises(ValueError, match="no 'date,' header"):
        sf.read_crcc(io.StringIO("a,b\n1,2\n"))


def test_read_crcc_archive_picks_sites_and_kinds(tmp_path):
    archive = tmp_path / "CNRM-CM5_RCP85-streamflow-1.0.zip"
    stem = "CNRM-CM5_RCP85-streamflow-1.0"
    run = "CNRM-CM5_RCP85_BCSD_VIC_P1"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr(
            f"{stem}/streamflow/{run}-DONAL-streamflow-1.0.csv", site_file([("1950-01-01", 1.0)])
        )
        bundle.writestr(
            f"{stem}/streamflow/{run}-XDONAL-streamflow-1.0.csv", site_file([("1950-01-01", 9.0)])
        )
        bundle.writestr(
            f"{stem}/biascorrected_streamflow/{run}-DONAL-biascorrected_streamflow-1.0.csv",
            site_file([("1950-01-01", 2.0)]),
        )
    assert sf.read_crcc_archive(archive, ["DONAL"])["DONAL"].iloc[0] == pytest.approx(1.0)
    corrected = sf.read_crcc_archive(archive, ["DONAL"], bias_corrected=True)
    assert corrected["DONAL"].iloc[0] == pytest.approx(2.0)
    with pytest.raises(KeyError, match="NOPE"):
        sf.read_crcc_archive(archive, ["NOPE"])


def test_annual_maxima_are_by_water_year_and_skip_short_years():
    flows = daily(2001, 2003)
    flows[pd.Timestamp("2001-11-01")] = 5000.0  # water year 2002
    flows = flows.drop(flows["2002-10-01":"2003-03-31"].index)  # water year 2003 is short
    maxima = sf.annual_maxima(flows, (2001, 2003))
    assert list(maxima.index) == [2001, 2002]
    assert maxima[2002] == pytest.approx(5000.0)
    with pytest.raises(ValueError, match="not in order"):
        sf.annual_maxima(flows, (2003, 2001))


def test_a_run_scaled_in_the_future_gives_that_ratio_at_every_aep():
    runs = {"a": shifted(daily(1961, 1990, seed=1), 80, 1.25)}
    out = sf.quantile_ratios(runs, (1961, 1990), (2041, 2070), aeps=(0.5, 0.1, 0.01))
    assert out["ratio"].to_numpy() == pytest.approx(1.25, rel=1e-6)
    assert (out["n_baseline"] == 30).all() and (out["n_future"] == 30).all()
    assert out["future_flow"].iloc[0] == pytest.approx(1.25 * out["baseline_flow"].iloc[0])


def test_periods_are_checked():
    runs = {"a": shifted(daily(1961, 1990), 80, 1.1)}
    with pytest.raises(ValueError, match="overlaps"):
        sf.quantile_ratios(runs, (1961, 1990), (1985, 2010))
    with pytest.raises(ValueError, match="fewer than 20"):
        sf.quantile_ratios(runs, (1961, 1990), (2061, 2090))
    with pytest.raises(ValueError, match="no runs"):
        sf.quantile_ratios({}, (1961, 1990), (2041, 2070))


def test_simulated_change_summarises_the_ensemble():
    factors = {"a": 1.0, "b": 1.2, "c": 1.4}
    runs = {
        k: shifted(daily(1961, 1990, seed=i), 80, f) for i, (k, f) in enumerate(factors.items())
    }
    change = sf.simulated_change(
        runs,
        (1961, 1990),
        (2041, 2070),
        name="test site",
        scenario="RCP8.5",
        citation=sf.CRCC_CITATION,
        aeps=(0.1, 0.01),
        historical={0.1: 1000.0, 0.01: 2000.0},
    )
    summary = change.summary.set_index("aep")
    assert summary["n_models"].tolist() == [3, 3]
    assert summary["mean_ratio"].to_numpy() == pytest.approx(1.2, rel=1e-6)
    assert summary["min_ratio"].to_numpy() == pytest.approx(1.0, rel=1e-6)
    assert summary["max_ratio"].to_numpy() == pytest.approx(1.4, rel=1e-6)
    assert summary.at[0.01, "projected"] == pytest.approx(2400.0, rel=1e-6)
    assert summary.at[0.1, "lower_cl"] > 1.0 > 0.0 and summary.at[0.1, "upper_cl"] < 1.4
    assert len(change.ratios) == 6
    assert change.factor_set.level == "site" and change.factor_set.scenario == "RCP8.5"
    assert change.factor_set.horizon == "2041-2070 over 1961-1990"
    observed = pd.DataFrame({"aep": [0.1, 0.01], "flow_cfs": [1000.0, 2000.0]})
    future = apply_change_factors(observed, change.factor_set)
    assert future.table["future_flow_cfs"].to_numpy() == pytest.approx([1200.0, 2400.0], rel=1e-6)


def test_one_run_is_not_an_ensemble():
    runs = {"a": shifted(daily(1961, 1990), 80, 1.1)}
    with pytest.raises(ValueError, match="fewer than two runs"):
        sf.simulated_change(runs, (1961, 1990), (2041, 2070), name="x", scenario="y", citation="z")
