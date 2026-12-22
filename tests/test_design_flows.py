"""Stepped design-flow series: plateau ends, exact values, refusals."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from click.testing import CliRunner

import flowfreq
from flowfreq.bulletin17c import Bulletin17C
from flowfreq.cli import cli
from flowfreq.design_flows import flows_from_estimate, stepped_hydrograph, write_hydrograph

FLOWS = {"a": 100.0, "b": 200.0, "c": 300.0, "d": 400.0}


def test_span_and_plateaus():
    # By hand: 191; 191+48+72 = 311; 311+48+72 = 431; 431+48+97 = 576.
    h, plateaus = stepped_hydrograph(FLOWS, hold_hours=[191, 72, 72, 97], ramp_hours=48)
    assert h["hours"].iloc[-1] == 191 + 72 + 72 + 97 + 48 * 3
    assert h["hours"].diff().dropna().eq(1.0).all()
    assert [p.last_index for p in plateaus] == [191, 311, 431, 576]
    for p in plateaus:
        assert h["flow_cfs"].iloc[p.first_index : p.last_index + 1].eq(p.flow_cfs).all()
        outside = [i for i in (p.first_index - 1, p.last_index + 1) if 0 <= i < len(h)]
        assert h["flow_cfs"].iloc[outside].ne(p.flow_cfs).all()


def test_ramp_is_linear():
    h, _ = stepped_hydrograph({"a": 100.0, "b": 200.0}, hold_hours=2, ramp_hours=4)
    assert list(h["flow_cfs"]) == [100, 100, 100, 125, 150, 175, 200, 200, 200]


def test_no_ramp_steps():
    h, plateaus = stepped_hydrograph({"a": 100.0, "b": 200.0}, hold_hours=2)
    assert list(h["flow_cfs"]) == [100, 100, 100, 200, 200]
    assert (plateaus[1].first_index, plateaus[1].last_index) == (3, 4)


def test_fractional_timestep():
    h, plateaus = stepped_hydrograph(
        {"a": 1.0, "b": 2.0}, hold_hours=0.3, ramp_hours=0.2, dt_hours=0.1
    )
    assert len(h) == 9 and h["hours"].iloc[-1] == pytest.approx(0.8)
    assert plateaus[-1].last_index == 8


def test_order():
    flows = {"big": 5.0, "small": 1.0}
    assert [p.label for p in stepped_hydrograph(flows, hold_hours=1).plateaus] == ["small", "big"]
    given = stepped_hydrograph(flows, hold_hours=1, order="given")
    assert [p.label for p in given.plateaus] == ["big", "small"]


@pytest.mark.parametrize(
    "kw",
    [
        dict(hold_hours=0),
        dict(hold_hours=float("nan")),
        dict(hold_hours=1.5),
        dict(hold_hours=2, dt_hours=0),
        dict(hold_hours=2, ramp_hours=1.5),
        dict(hold_hours=2, ramp_hours=-1),
        dict(hold_hours=[1, 2]),
        dict(hold_hours=2, order="random"),
        dict(hold_hours=2, flows={}),
        dict(hold_hours=2, flows={"a": -1.0}),
        dict(hold_hours=2, flows={"a": float("nan")}),
    ],
)
def test_refusals(kw):
    with pytest.raises(ValueError):
        stepped_hydrograph(kw.pop("flows", FLOWS), **kw)


def test_files_read_back_exactly(tmp_path):
    h = stepped_hydrograph({"x": 1234.5678901234567, "y": 1e4 / 3}, hold_hours=2, ramp_hours=3)
    csv, sidecar = write_hydrograph(h, tmp_path / "bc.csv", {"site": "03606500"})
    assert csv.read_text(encoding="utf-8").splitlines()[0] == "hours,flow_cfs"
    rows = [line.split(",") for line in csv.read_text(encoding="utf-8").splitlines()[1:]]
    assert [float(flow) for _, flow in rows] == h.frame["flow_cfs"].tolist()
    record = json.loads(sidecar.read_text(encoding="utf-8"))
    assert record["flowfreq_version"] == flowfreq.__version__
    assert record["provenance"] == {"site": "03606500"}
    assert record["plateaus"][1] == {
        "label": "y",
        "flow_cfs": 1e4 / 3,
        "first_index": 5,
        "last_index": 7,
    }


def test_existing_files_are_kept(tmp_path):
    h = stepped_hydrograph(FLOWS, hold_hours=1)
    (tmp_path / "bc.json").write_text("mine", encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_hydrograph(h, tmp_path / "bc.csv")
    assert not (tmp_path / "bc.csv").exists()
    write_hydrograph(h, tmp_path / "bc.csv", overwrite=True)
    with pytest.raises(ValueError, match="CSV"):
        write_hydrograph(h, tmp_path / "bc.json", overwrite=True)


@pytest.fixture(scope="module")
def fit():
    flows = np.round(10 ** np.random.default_rng(3).normal(3, 0.2, 40))
    b17c = Bulletin17C(flows, regional_skew=-0.1, regional_skew_mse=0.18)
    return b17c.run_analysis(method="ema")


def test_flows_from_a_fit(fit):
    q = fit.quantiles.set_index("aep")["flow_cfs"]
    assert flows_from_estimate(fit, [0.1, 0.01]) == {"10% AEP": q[0.1], "1% AEP": q[0.01]}
    upper = fit.confidence_limits.set_index("aep")["upper_5pct"]
    assert flows_from_estimate(fit, [0.01], limit="upper") == {"1% AEP": upper[0.01]}


def test_flows_from_a_weighted_table():
    table = pd.DataFrame(
        {"aep": [0.67, 0.01], "flow_cfs": [1.0, 2.0], "weighted_flow_cfs": [3.0, np.nan]}
    )
    assert flows_from_estimate(table, [0.667]) == {"66.7% AEP": 3.0}
    with pytest.raises(ValueError, match="AEP 0.01"):
        flows_from_estimate(table, [0.01])
    with pytest.raises(ValueError, match="no upper"):
        flows_from_estimate(table, [0.667], limit="upper")
    with pytest.raises(ValueError, match="limit"):
        flows_from_estimate(table, [0.667], limit="middle")


def test_cli(tmp_path):
    out = tmp_path / "bc.csv"
    args = ["design-hydrograph", "--flows", "10%=4210,1%=9870.5", "--holds-hr", "4,6"]
    args += ["--ramp-hr", "2", "--out", str(out)]
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 0, result.output
    assert "--flows 4210,9870.5 --holds-hr 4,6" in result.output
    assert pd.read_csv(out)["flow_cfs"].iloc[-1] == 9870.5
    again = CliRunner().invoke(cli, args)
    assert again.exit_code == 1 and "exists" in again.output
    bad = CliRunner().invoke(cli, [*args[:2], "10%:4210", *args[3:]])
    assert bad.exit_code == 2 and "label=value" in bad.output
