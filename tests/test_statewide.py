"""Statewide Bulletin 17C: every gage accounted for, offline reruns, published diffs."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import requests
from click.testing import CliRunner

from flowfreq.cli import cli
from flowfreq.statewide import compare_with_published, run_state
from flowfreq.workflow import run_ffa
from tests.fixtures.paths import SKIP_REASON, TESTDATA_AVAILABLE
from tests.fortran_parity.conftest import load_golden

RNG = np.random.default_rng(17)
FLOWS = np.round(10 ** RNG.normal(3.0, 0.25, 40))
LONG, SHORT, DAM, ABSENT = "12000001", "12000002", "12000003", "12000004"


def _gage(site_no, state="WA"):
    return {
        "site_no": site_no,
        "site_name": f"GAGE {site_no}",
        "state": state,
        "latitude": 47.0,
        "longitude": -122.0,
        "drainage_area_sqmi": 50.0,
        "huc8": "17110015",
        "n_peaks": 40,
        "regulation_class": "unknown",
    }


def _peaks(flows, first=1981, code=""):
    years = np.arange(first, first + len(flows))
    return pd.DataFrame(
        {
            "water_year": years,
            "peak_date": [f"{y}-01-15" for y in years],
            "peak_flow_cfs": flows,
            "qualification_code": code,
        }
    )


CATALOG = pd.DataFrame([_gage(s) for s in (LONG, SHORT, DAM, ABSENT)] + [_gage("13000001", "ID")])
PEAKS = {LONG: _peaks(FLOWS), SHORT: _peaks(FLOWS[:4]), DAM: _peaks(FLOWS, code="6")}


class Backend:
    """A peak service that counts requests and can refuse one gage."""

    def __init__(self, refuse=None):
        self.calls, self.refuse = [], refuse

    def fetch_peaks(self, site_no):
        self.calls.append(site_no)
        if site_no == self.refuse:
            raise requests.HTTPError("429 Too Many Requests")
        if site_no == ABSENT:
            raise ValueError("no peak-flow data")
        return PEAKS[site_no]


@pytest.fixture(scope="module")
def run():
    return run_state("wa", catalog=CATALOG, peaks=PEAKS)


def test_every_selected_gage_has_a_row(run):
    assert [r.site_no for r in run.rows] == [LONG, SHORT, DAM, ABSENT]
    assert [r.status for r in run.rows] == ["fitted", "refused", "refused", "refused"]


def test_refusals_carry_a_reason(run):
    reasons = {r.site_no: r.reason for r in run.rows}
    assert "4 peaks" in reasons[SHORT]
    assert "regulat" in reasons[DAM].lower()
    assert reasons[ABSENT] == "no peaks supplied"


def test_fit_is_run_ffas_with_the_regional_skew(run):
    direct = run_ffa(
        FLOWS, np.arange(1981, 2021), regional_skew=-0.07, regional_skew_se=0.18**0.5
    )["quantile_df"]
    expected = direct.loc[np.isclose(direct["AEP (%)"], 0.01), "Flow (cfs)"].iloc[0]
    assert run.table([0.01]).loc[LONG, 0.01] == pytest.approx(expected, rel=1e-9)


def test_table_keeps_the_refused(run):
    table = run.table([0.5, 0.01])
    assert len(table) == 4 and table[0.01].notna().sum() == 1


def test_through_year_and_overrides():
    overrides = {LONG: {"why": "report drops 2009", "drop_years": [2009]}}
    got = run_state("WA", catalog=CATALOG, peaks=PEAKS, through_year=2010, overrides=overrides)
    row = got.rows[0]
    assert (row.n_peaks, row.last_year, row.override) == (29, 2010, "report drops 2009")


def test_override_refusals():
    with pytest.raises(ValueError, match="why"):
        run_state("WA", catalog=CATALOG, peaks=PEAKS, overrides={LONG: {"drop_years": [1990]}})
    with pytest.raises(ValueError, match="not in the run"):
        run_state("WA", catalog=CATALOG, peaks=PEAKS, overrides={"99999999": {"why": "x"}})


def test_a_rerun_makes_no_request(tmp_path):
    catalog = CATALOG[CATALOG["site_no"] != ABSENT]
    first, second = Backend(), Backend()
    a = run_state("WA", catalog=catalog, cache_dir=tmp_path, fetch=True, backend=first)
    b = run_state("WA", catalog=catalog, cache_dir=tmp_path, fetch=True, backend=second)
    assert first.calls == [LONG, SHORT, DAM] and second.calls == []
    pd.testing.assert_frame_equal(a.table(), b.table())


def test_a_429_stops_the_run_and_the_next_one_resumes(tmp_path):
    with pytest.raises(requests.HTTPError, match="429"):
        run_state("WA", catalog=CATALOG, cache_dir=tmp_path, fetch=True, backend=Backend(DAM))
    again = Backend()
    got = run_state("WA", catalog=CATALOG, cache_dir=tmp_path, fetch=True, backend=again)
    assert again.calls == [DAM, ABSENT]
    assert "no peak-flow data" in got.rows[3].reason


def test_compare_pairs_aeps_written_differently_and_accounts_for_every_gage():
    table = pd.DataFrame(
        {"status": ["fitted", "refused"], "reason": ["", "4 peaks"], 0.67: [110.0, np.nan]},
        index=["1", "2"],
    )
    published = pd.DataFrame({"0.667": [100.0, 50.0, 60.0]}, index=["1", "2", "3"])
    out = compare_with_published(table, published).set_index("site_no")
    assert out.loc["1", "pct_diff"] == pytest.approx(10.0)
    assert out.loc["2", "note"] == "refused: 4 peaks" and np.isnan(out.loc["2", "pct_diff"])
    assert out.loc["3", "note"] == "not in this run"
    with pytest.raises(ValueError, match="no AEP"):
        compare_with_published(table, pd.DataFrame({0.01: [1.0]}, index=["1"]))


@pytest.mark.requires_peakfqr_testdata
@pytest.mark.skipif(not TESTDATA_AVAILABLE, reason=SKIP_REASON)
def test_montana_gages_reproduce_the_golden_fits():
    """Powder River and Cains Coulee as a "state", against peakfq 8.1.0."""
    from tests.fixtures.wymt_peaks import load_site

    names = {"06326500": "powder_river_06326500", "06327450": "cains_coulee_06327450"}
    peaks, overrides = {}, {}
    for site_no in names:
        site = load_site(f"{site_no}.00")
        years = sorted(site.peaks)
        peaks[site_no] = pd.DataFrame(
            {"water_year": years, "peak_flow_cfs": [site.peaks[y] for y in years]}
        )
        overrides[site_no] = {
            "why": "the .psf's skew",
            "regional_skew": site.regional_skew,
            "regional_skew_se": site.regional_skew_mse**0.5,
            "allow_regulated": True,
        }
    catalog = pd.DataFrame([_gage(s, "MT") for s in names])
    table = run_state("MT", catalog=catalog, peaks=peaks, overrides=overrides).table([0.01])
    for site_no, name in names.items():
        golden = load_golden(name)
        at = np.isclose(golden["inputs"]["aeps"], 0.01)
        expected = 10 ** np.asarray(golden["outputs"]["quantiles"]["yp"])[at][0]
        assert table.loc[site_no, 0.01] == pytest.approx(expected, rel=1e-4)


def test_cli_offline(tmp_path):
    PEAKS[LONG].to_csv(tmp_path / "14243000.csv", index=False)
    out = tmp_path / "wa.csv"
    args = ["statewide", "WA", "--cache-dir", str(tmp_path), "--out", str(out), "--offline"]
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 0, result.output
    table = pd.read_csv(out, dtype={"site_no": str}).set_index("site_no")
    assert len(table) > 700 and (table["reason"] == "no peaks supplied").sum() == len(table) - 1
    assert CliRunner().invoke(cli, ["statewide", "ZZ", *args[2:]]).exit_code == 1
