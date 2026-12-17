"""``estimate_from_characteristics``: the regression without StreamStats (FL, MI, NE)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from click.testing import CliRunner

from flowfreq import estimate_from_characteristics
from flowfreq.cli import cli
from flowfreq.regression import evaluate
from flowfreq.regression.equations import OutOfRangeError
from flowfreq.regression.library import EquationsUnavailable, load_state

FIX = Path(__file__).resolve().parent / "fixtures" / "regression"


def _fl_gage():
    g = json.loads((FIX / "florida_gages.json").read_text("utf-8"))["rural"]["02327100"]
    return g["region"], {k: float(v) for k, v in g.items() if k not in ("region", "flows")}


def test_florida_matches_the_equation_and_needs_no_streamstats(monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("StreamStats must not be called")

    monkeypatch.setattr("flowfreq.ungaged.delineate_and_get_characteristics", no_network)
    monkeypatch.setattr("flowfreq.ungaged.locate_regression_regions", no_network)
    region, chars = _fl_gage()
    est = estimate_from_characteristics(
        "FL", chars, region=region, lat=30.4, lon=-84.3, aeps=[0.01]
    )
    expected = evaluate(load_state("FL").equation(region, 0.01), chars).flow_cfs
    assert est.quantiles.loc[0, "flow_cfs"] == pytest.approx(expected)
    assert est.basin_geojson is None
    assert est.provenance["characteristics_source"] == "caller"
    assert est.provenance["regions_given"] == {region: 100.0}
    assert est.library_status == "verified"


def test_michigan_and_nebraska_rows_reproduce():
    mi = json.loads((FIX / "michigan_gages.json").read_text("utf-8"))["04001000"]
    chars = {k: float(v) for k, v in mi.items() if k not in ("region", "flows")}
    est = estimate_from_characteristics("MI", chars, region=mi["region"], lat=46.9, lon=-89.6)
    assert len(est.quantiles) >= 1
    row = json.loads((FIX / "nebraska_gages.json").read_text("utf-8"))["rows"][0]
    chars = {k: float(str(v).replace(",", "")) for k, v in row["characteristics"].items()}
    est = estimate_from_characteristics(
        "NE", chars, region=row["region"], lat=42.0, lon=-102.0, aeps=[0.01]
    )
    expected = evaluate(load_state("NE").equation(row["region"], 0.01), chars).flow_cfs
    assert est.quantiles.loc[0, "flow_cfs"] == pytest.approx(expected)


def test_a_basin_spanning_regions_is_weighted():
    _, chars = _fl_gage()
    one = estimate_from_characteristics("FL", chars, region="1", lat=30.4, lon=-84.3, aeps=[0.01])
    two = estimate_from_characteristics("FL", chars, region="2", lat=30.4, lon=-84.3, aeps=[0.01])
    both = estimate_from_characteristics(
        "FL", chars, region={"1": 60.0, "2": 40.0}, lat=30.4, lon=-84.3, aeps=[0.01]
    )
    q = [e.quantiles.loc[0, "flow_cfs"] for e in (one, both, two)]
    assert min(q[0], q[2]) < q[1] < max(q[0], q[2])
    assert len(both.regions) == 2


def test_refusals_say_why():
    _, chars = _fl_gage()
    with pytest.raises(EquationsUnavailable, match="choose from"):
        estimate_from_characteristics("FL", chars, region="9", lat=30.4, lon=-84.3)
    with pytest.raises(ValueError, match="sum to 100"):
        estimate_from_characteristics("FL", chars, region={"1": 60.0}, lat=30.4, lon=-84.3)
    with pytest.raises(OutOfRangeError):
        estimate_from_characteristics(
            "FL", {**chars, "DRNAREA": 1e7}, region="1", lat=30.4, lon=-84.3
        )
    with pytest.raises(EquationsUnavailable):
        estimate_from_characteristics("FL", {}, region="1", lat=30.4, lon=-84.3)


def test_cli_ungaged_chars():
    region, chars = _fl_gage()
    args = ["ungaged-chars", "--state", "FL", "--region", region, "--lat", "30.4", "--lon", "-84.3"]
    for k, v in chars.items():
        args += ["--char", f"{k}={v}"]
    out = CliRunner().invoke(cli, args)
    assert out.exit_code == 0, out.output
    assert "# Regression estimate at 30.4000, -84.3000 (FL)" in out.output
    bad = CliRunner().invoke(cli, args[:-2] + ["--char", "DRNAREA"])
    assert bad.exit_code != 0 and "CODE=VALUE" in bad.output


#: Inside every Indiana region's ranges; HIGHREG 1008 is the selector's value for region 4.
IN_INPUTS = {"CONTDA": 100.0, "CSL10_85": 5.0, "URBAN": 1.0, "WETLAND": 1.0}


def test_the_region_named_is_used_over_a_library_selector():
    """Indiana's HIGHREG selector used to replace region 1 with region 4 (4,056 -> 5,451 cfs)."""
    kw = dict(lat=40.0, lon=-86.0, aeps=[0.01])
    plain = estimate_from_characteristics("IN", IN_INPUTS, region="1", **kw)
    est = estimate_from_characteristics("IN", {**IN_INPUTS, "HIGHREG": 1008.0}, region="1", **kw)
    assert est.quantiles.loc[0, "regions"] == "1"
    assert est.quantiles.loc[0, "flow_cfs"] == pytest.approx(plain.quantiles.loc[0, "flow_cfs"])
    choice = est.provenance["region_choice_source"]
    assert choice.startswith("caller") and "HIGHREG" in choice and "region 4" in choice
    assert "region_choice_source" not in plain.provenance  # nothing was overruled
    both = estimate_from_characteristics(
        "IN", {**IN_INPUTS, "HIGHREG": 1008.0}, region={"3": 85.0, "4": 15.0}, **kw
    )
    assert both.quantiles.loc[0, "regions"] == "3, 4"
    assert [r.percent_weight for r in both.regions] == [85.0, 15.0]


#: Georgia's HR1-5 set: PCTREG1 enters the equation, LC19IMP only limits it.
GA_INPUTS = {
    "DRNAREA": 100.0,
    "PCTREG1": 40.0,
    "PCTREG2": 0.0,
    "PCTREG3": 30.0,
    "PCTREG5": 30.0,
    "LC19IMP": 2.0,
}


@pytest.mark.parametrize("code", ["PCTREG1", "LC19IMP"])
@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_a_non_finite_characteristic_is_refused(code, bad):
    """A NaN gave a NaN flow, or skipped the imperviousness limit, without a word."""
    kw = dict(region="HR1-5", lat=33.0, lon=-84.0, aeps=[0.01])
    ok = estimate_from_characteristics("GA", GA_INPUTS, **kw)
    assert math.isfinite(ok.quantiles.loc[0, "flow_cfs"])
    with pytest.raises(ValueError, match=f"{code} must be a finite number"):
        estimate_from_characteristics("GA", {**GA_INPUTS, code: bad}, **kw)


@pytest.mark.parametrize("written, published", [(0.67, 0.667), (0.43, 0.429)])
def test_an_aep_written_to_fewer_digits_finds_the_published_equation(written, published):
    lib = load_state("ID")
    assert lib.equation("3", written) is lib.equation("3", published)
    chars = {}
    for e in lib.equations:
        if e.region_code == "3":
            for v in (*e.variables, *e.applicability):
                chars[v.code] = math.sqrt(v.minimum * v.maximum) if v.minimum else v.maximum / 2
    kw = dict(region="3", lat=44.0, lon=-115.0)
    asked = estimate_from_characteristics("ID", chars, aeps=[written, 0.01], **kw)
    exact = estimate_from_characteristics("ID", chars, aeps=[published, 0.01], **kw)
    assert list(asked.quantiles["flow_cfs"]) == pytest.approx(list(exact.quantiles["flow_cfs"]))
    assert asked.quantiles.loc[0, "aep"] == written
