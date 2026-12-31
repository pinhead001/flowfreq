"""``wsc.instantaneous_peak_ratios``: instantaneous peaks against their day's mean flow."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from flowfreq import wsc


def record(ratios, *, start=2000):
    """Peaks on 1 June of each year at ``ratio`` times that day's mean of 100 cfs."""
    days = pd.date_range(f"{start}-01-01", f"{start + len(ratios) - 1}-12-31", freq="D")
    daily = pd.DataFrame({"flow_cfs": 10.0}, index=days)
    dates = [pd.Timestamp(year=start + i, month=6, day=1) for i in range(len(ratios))]
    daily.loc[dates, "flow_cfs"] = 100.0
    peaks = pd.DataFrame(
        {
            "water_year": [d.year for d in dates],
            "peak_date": [d.strftime("%Y-%m-%d") for d in dates],
            "peak_flow_cfs": [100.0 * r for r in ratios],
        }
    )
    return peaks, daily


def test_ratio_is_peak_over_the_days_mean():
    peaks, daily = record([1.1, 1.2, 1.1, 1.3, 1.1])
    out = wsc.instantaneous_peak_ratios(peaks, daily, factor=2.0)
    assert out["ratio"].tolist() == pytest.approx([1.1, 1.2, 1.1, 1.3, 1.1])
    assert out["ratio_to_median"].tolist() == pytest.approx([1.0, 1.2 / 1.1, 1.0, 1.3 / 1.1, 1.0])
    assert (out["flag"] == "").all() and (out["note"] == "").all()


def test_a_peak_far_above_the_stations_usual_ratio_is_flagged_and_kept():
    peaks, daily = record([1.1, 1.1, 4.3, 1.1, 1.1])
    out = wsc.instantaneous_peak_ratios(peaks, daily, factor=2.0)
    assert out["flag"].tolist() == ["", "", "high ratio", "", ""]
    assert out["peak_flow_cfs"].tolist() == pytest.approx(peaks["peak_flow_cfs"].tolist())


def test_the_larger_neighbouring_day_is_used():
    peaks, daily = record([1.5, 1.5, 1.5])
    daily.loc[pd.Timestamp("2001-06-02"), "flow_cfs"] = 150.0
    out = wsc.instantaneous_peak_ratios(peaks, daily, factor=2.0)
    assert out["daily_mean_cfs"].tolist() == pytest.approx([100.0, 150.0, 100.0])
    assert out["ratio"].iloc[1] == pytest.approx(1.0)


def test_a_peak_below_its_own_days_mean_is_flagged():
    peaks, daily = record([1.1, 0.8, 1.1])
    out = wsc.instantaneous_peak_ratios(peaks, daily, factor=2.0)
    assert out["flag"].tolist() == ["", "below daily mean", ""]


def test_a_peak_with_no_daily_flow_or_no_date_is_not_compared():
    peaks, daily = record([1.1, 1.1, 1.1, 1.1])
    daily.loc["2001-05-25":"2001-06-10", "flow_cfs"] = np.nan
    peaks.loc[3, "peak_date"] = None
    out = wsc.instantaneous_peak_ratios(peaks, daily, factor=2.0)
    assert out["note"].tolist() == ["", "not compared", "", "not compared"]
    assert out["flag"].tolist() == ["", "", "", ""]
    assert np.isnan(out["ratio"].iloc[1])


def test_factor_and_columns_are_checked():
    peaks, daily = record([1.1, 1.1])
    with pytest.raises(ValueError, match="greater than 1"):
        wsc.instantaneous_peak_ratios(peaks, daily, factor=1.0)
    with pytest.raises(KeyError, match="peak_date"):
        wsc.instantaneous_peak_ratios(peaks.drop(columns="peak_date"), daily, factor=2.0)
    with pytest.raises(KeyError, match="flow_cfs"):
        wsc.instantaneous_peak_ratios(peaks, daily.rename(columns={"flow_cfs": "q"}), factor=2.0)
