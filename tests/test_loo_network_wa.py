"""data/loo_network/WA*.csv are what tools/build_loo_network.py builds."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bln", ROOT / "tools" / "build_loo_network.py")
bln = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bln)


def test_committed_files_are_current():
    network, connections = bln.build()
    ids = {"site_no": str, "huc8": str, "region": str}
    committed = pd.read_csv(bln.OUT / "WA.csv", dtype=ids)
    pd.testing.assert_frame_equal(network, committed, check_dtype=False, rtol=1e-6)
    pairs = pd.read_csv(bln.OUT / "WA_connections.csv", dtype=str)
    pd.testing.assert_frame_equal(connections, pairs, check_dtype=False)


@pytest.mark.parametrize(
    ("station", "stream"),
    [
        ("NACHES RIVER AT OAK FLAT NEAR NILE, WA", "NACHES RIVER"),
        ("SF TOLT RIVER BL REGULATING BASIN NR CARNATION, WA", "SOUTH FORK TOLT RIVER"),
        ("Hangman Creek at Spokane, WA", "HANGMAN CREEK"),
    ],
)
def test_stream_name(station, stream):
    assert bln.stream_name(station) == stream
