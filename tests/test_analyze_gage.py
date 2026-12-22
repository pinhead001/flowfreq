"""``flowfreq.analyze_gage`` offline: every download is faked, nothing touches the network."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests

import flowfreq
from flowfreq.regulation import classify_site
from tests.fixtures.big_sandy import SYSTEMATIC_PEAKS

SITE = "03606500"


def _make_fake_gage(with_peaks: bool):
    class _FakeGage:
        """Stands in for USGSgage: peaks from the Big Sandy fixture, no daily flow."""

        instances: list = []

        def __init__(self, site_no):
            self.site_no = site_no
            self.site_name = "BIG SANDY RIVER AT BRUCETON, TN"
            self.peak_data = None
            self.daily_data = None
            self.drainage_area = 787.0
            _FakeGage.instances.append(self)

        def download_daily_flow(self):
            raise requests.ConnectionError("offline")

        def download_peak_flow(self):
            if not with_peaks:
                return
            years = sorted(SYSTEMATIC_PEAKS)
            self.peak_data = pd.DataFrame(
                {
                    "water_year": years,
                    "peak_flow_cfs": [SYSTEMATIC_PEAKS[y] for y in years],
                    "peak_date": pd.to_datetime([f"{y}-03-01" for y in years]),
                    "qualification_code": [""] * len(years),
                }
            )

    return _FakeGage


@pytest.fixture
def fake_gage(monkeypatch):
    cls = _make_fake_gage(True)
    monkeypatch.setattr(flowfreq, "USGSgage", cls)
    return cls


@pytest.fixture
def fake_gage_without_peaks(monkeypatch):
    cls = _make_fake_gage(False)
    monkeypatch.setattr(flowfreq, "USGSgage", cls)
    return cls


def test_site_is_not_regulated():
    assert classify_site(SITE).site_class != "regulated"


def test_runs_end_to_end_without_daily_flow(fake_gage, tmp_path):
    out = flowfreq.analyze_gage(SITE, output_dir=str(tmp_path))
    assert set(out) == {
        "gage",
        "analysis",
        "results",
        "figures",
        "site_classification",
    }
    assert out["gage"] is fake_gage.instances[0]
    # The Markdown report moved to flowfreq-report (flowfreq_report.HydroReport).
    assert not (tmp_path / "flood_frequency_report.md").exists()
    assert set(out["figures"]) == {"annual_peaks", "frequency_curve"}
    for path in out["figures"].values():
        assert Path(path).is_file() and Path(path).parent == tmp_path
    assert np.isfinite(out["results"].skew_station)
    assert "daily_timeseries" not in out["figures"]


def test_refuses_a_gage_with_no_peaks(fake_gage_without_peaks, tmp_path):
    with pytest.raises(ValueError, match="no annual peak data for USGS 03606500"):
        flowfreq.analyze_gage(SITE, output_dir=str(tmp_path))


def test_uses_daily_flow_and_regional_skew_when_available(fake_gage, tmp_path, monkeypatch):
    def download_daily_flow(self):
        self.daily_data = pd.DataFrame(
            {"flow_cfs": [100.0, 120.0]},
            index=pd.to_datetime(["1990-01-01", "1990-01-02"]),
        )

    monkeypatch.setattr(fake_gage, "download_daily_flow", download_daily_flow)
    out = flowfreq.analyze_gage(
        SITE, output_dir=str(tmp_path), regional_skew=-0.1, regional_skew_mse=0.302
    )
    assert "daily_timeseries" in out["figures"]
    assert out["results"].skew_weighted is not None
