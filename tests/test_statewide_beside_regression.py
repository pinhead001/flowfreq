"""``statewide.beside_regression``: a regional estimate beside each at-site fit."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from flowfreq import statewide


def run_table() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "site_no": ["08AA001", "08AA002", "08AA003"],
            "status": ["fitted", "refused", "fitted"],
            "reason": ["", "8 peaks, fewer than 10", ""],
            0.1: [1000.0, np.nan, 500.0],
            0.01: [2000.0, np.nan, 900.0],
        }
    ).set_index("site_no")


def regression_table() -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "site_no": ["08AA001", "08AA002", "08AA003"],
            "status": ["estimated", "estimated", "refused"],
            "reason": ["", "", "no polygon"],
            0.1: [900.0, 300.0, np.nan],
            0.01: [2200.0, 600.0, np.nan],
            0.005: [2500.0, 700.0, np.nan],
        }
    ).set_index("site_no")
    frame.attrs["flow_kind"] = "1-day mean peak flow, not an instantaneous peak"
    return frame


def test_ratio_is_regression_over_fit_at_shared_aeps():
    out = statewide.beside_regression(run_table(), regression_table())
    assert sorted(out["aep"].unique()) == [0.01, 0.1]  # 0.005 is not in the run
    row = out[(out.site_no == "08AA001") & (out.aep == 0.1)].iloc[0]
    assert (row.flow, row.regression, row.note) == (1000.0, 900.0, "")
    assert row.ratio == pytest.approx(0.9)
    assert out.attrs["flow_kind"].startswith("1-day mean")


def test_a_refusal_on_either_side_is_a_note_not_a_ratio():
    out = statewide.beside_regression(run_table(), regression_table()).set_index(["site_no", "aep"])
    assert out.loc[("08AA002", 0.1), "note"] == "fit refused: 8 peaks, fewer than 10"
    assert out.loc[("08AA003", 0.1), "note"] == "regression refused: no polygon"
    assert out.loc[["08AA002", "08AA003"], "ratio"].isna().all()


def test_a_station_without_an_estimate_says_so():
    out = statewide.beside_regression(run_table(), regression_table().drop(index="08AA001"))
    assert set(out[out.site_no == "08AA001"]["note"]) == {"no regression estimate"}


def test_no_shared_aep_is_an_error():
    with pytest.raises(ValueError, match="share no AEP"):
        statewide.beside_regression(run_table(), regression_table()[["status", "reason", 0.005]])
