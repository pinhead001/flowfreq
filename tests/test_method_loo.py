"""The leave-one-out comparison on a network whose errors are known."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from flowfreq.regression.equations import evaluate
from flowfreq.regression.library import load_state
from flowfreq.validation.method_loo import METHODS, compare_methods, summarize

AEPS = (0.5, 0.01)
#: Region 4's model error, and the part of it two gages on one stream do not share.
SIGMA = 0.20
OWN = 0.04
SAMPLING = 0.02
ISOLATED = "90000000"


@pytest.fixture(scope="module")
def library():
    return load_state("WA")


@pytest.fixture(scope="module")
def network(library):
    """150 streams of two gages each, plus one gage alone in its HUC8."""
    rng = np.random.default_rng(20261222)
    rows, connections = [], []
    for i in range(151):
        shared = math.sqrt(SIGMA**2 - OWN**2) * rng.standard_normal()
        area, precip = 10 ** rng.uniform(1, 2.5), rng.uniform(40, 120)
        lat, lon = 46 + rng.uniform(0, 2), -122 + rng.uniform(0, 1)
        names = [ISOLATED] if i == 150 else [f"1{i:06d}0", f"1{i:06d}1"]
        for j, name in enumerate(names):
            row = {
                "site_no": name,
                "state": "WA",
                "region": "4",
                "huc8": f"17{i:06d}",
                "latitude": lat + 0.02 * j,
                "longitude": lon,
                "drainage_area_sqmi": area * (1 + 0.25 * j),
                "DRNAREA": area * (1 + 0.25 * j),
                "PRECPRIS10": precip,
            }
            deviation = shared + OWN * rng.standard_normal()
            for aep in AEPS:
                regional = evaluate(library.equation("4", aep), row).log_flow
                error = deviation + SAMPLING * rng.standard_normal()
                row[f"log_q_{aep:g}"] = regional + error
                row[f"variance_{aep:g}"] = SAMPLING**2
            rows.append(row)
        if len(names) == 2:
            connections.append((names[0], names[1]))
    return pd.DataFrame(rows), connections


@pytest.fixture(scope="module")
def frame(network, library):
    gages, connections = network
    return compare_methods(gages, library, AEPS, connections=connections)


def _rmse(frame, method, **kwargs):
    table = summarize(frame, **kwargs)
    return table[table["method"] == method].set_index("aep")["rmse_log"]


def test_one_row_per_site_aep_method(frame):
    assert len(frame) == 301 * len(AEPS) * len(METHODS)
    assert not frame.duplicated(["site_no", "aep", "method"]).any()


def test_a_row_has_an_estimate_or_a_reason(frame):
    assert (frame["log_est"].isna() == frame["reason"].notna()).all()


def test_regression_rmse_is_the_model_error(frame):
    assert _rmse(frame, "regression").between(0.85 * SIGMA, 1.15 * SIGMA).all()


def test_transfer_rmse_is_the_pair_dissimilarity(frame):
    expected = math.sqrt(2 * OWN**2 + 2 * SAMPLING**2)
    assert _rmse(frame, "dar").between(0.85 * expected, 1.15 * expected).all()


def test_the_blend_is_the_best_on_common_sites(frame):
    table = summarize(frame, common_sites=True)
    assert table["n"].nunique() == 1
    best = table.loc[table.groupby("aep")["rmse_log"].idxmin(), "method"]
    assert set(best) == {"blend"}
    assert table.query("method == 'blend'")["coverage"].between(0.8, 0.98).all()


def test_changing_the_held_out_gage_changes_no_estimate_at_it(network, library, frame):
    gages, connections = network
    changed = gages.copy()
    site = changed.loc[0, "site_no"]
    for aep in AEPS:
        changed.loc[0, f"log_q_{aep:g}"] += 1.0
    after = compare_methods(changed, library, AEPS, connections=connections)
    before = frame[frame["site_no"] == site]
    after = after[after["site_no"] == site]
    assert before["log_est"].to_numpy() == pytest.approx(after["log_est"].to_numpy(), abs=1e-12)


def test_a_site_without_a_donor_has_reasons(frame):
    alone = frame[frame["site_no"] == ISOLATED].set_index("method")
    assert alone.loc[["regression"], "log_est"].notna().all()
    for method in METHODS[1:]:
        assert alone.loc[[method], "reason"].notna().all()


def test_out_of_range_is_a_reason(network, library):
    gages = network[0].head(2).assign(PRECPRIS10=[500.0, 60.0])
    got = compare_methods(gages, library, AEPS, methods=["regression"])
    assert got["reason"].str.contains("PRECPRIS10", na=False).tolist() == [True, True, False, False]


def test_refusals(network, library):
    gages = network[0].head(2)
    with pytest.raises(ValueError, match="unknown method"):
        compare_methods(gages, library, AEPS, methods=["guess"])
    with pytest.raises(ValueError, match="twice"):
        compare_methods(pd.concat([gages, gages]), library, AEPS)
    with pytest.raises(KeyError, match="log_q_0.04"):
        compare_methods(gages, library, [0.04])
    with pytest.raises(KeyError, match="nowhere"):
        compare_methods(gages, library, AEPS, connections=[("nowhere", "10000000")])
