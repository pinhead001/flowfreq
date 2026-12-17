"""A region named by words that are in more than one region's name is refused.

``estimate_from_characteristics(region=...)`` matched a caller's words against the region
names and used the first match: Tennessee's "2" gave hydrologic area 1 (its name has
"2-year"), Oregon's "3" gave region 2A ("3,000 ft"), Maryland's "Coastal Plain" gave the
Eastern one. Packaged libraries only; no service is called.
"""

from __future__ import annotations

import logging
import math
from typing import Dict

import pytest

from flowfreq.regression.library import EquationsUnavailable, load_state
from flowfreq.ungaged import estimate_from_characteristics


def _middle(state: str, *regions: str) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for eq in load_state(state).equations:
        if eq.region_code in regions:
            for v in (*eq.variables, *eq.applicability):
                lo, hi = v.minimum, v.maximum
                if lo is None or hi is None:
                    continue
                out[v.code] = math.sqrt(lo * hi) if lo > 0 else (lo + hi) / 2
    return out


def _used(state: str, characteristics: Dict[str, float], region: str) -> str:
    logging.disable(logging.CRITICAL)
    try:
        site = estimate_from_characteristics(
            state, characteristics, region=region, lat=40.0, lon=-86.0, aeps=[0.01]
        )
    finally:
        logging.disable(logging.NOTSET)
    return str(site.quantiles.iloc[0]["regions"])


CASES = [
    ("TN", ("HA1", "HA2"), "2", {"HA1", "HA2"}, {"DRNAREA": 100.0}),
    ("OR", ("2A", "E3"), "3", {"2A", "2B"}, {}),
    (
        "MD",
        ("Eastern Coastal Plain", "Western Coastal Plain"),
        "Coastal Plain",
        {"Eastern Coastal Plain", "Western Coastal Plain"},
        {"DRNAREA": 10.0},
    ),
]


@pytest.mark.parametrize("state, regions, words, candidates, extra", CASES)
def test_words_in_several_names_are_refused(state, regions, words, candidates, extra):
    ch = {**_middle(state, *regions), **extra}
    with pytest.raises(EquationsUnavailable, match="more than one region") as err:
        _used(state, ch, words)
    for code in candidates:
        assert code in str(err.value)


@pytest.mark.parametrize("state, regions, words, candidates, extra", CASES)
def test_each_region_is_still_reached_by_its_code(state, regions, words, candidates, extra):
    ch = {**_middle(state, *regions), **extra}
    for code in regions:
        assert _used(state, ch, code) == code


def test_an_nss_code_and_unique_words_still_resolve():
    ch = {**_middle("TN", "HA1", "HA2"), "DRNAREA": 100.0}
    assert _used("TN", ch, "GC2016") == "HA2"
    assert _used("TN", ch, "gc2016") == "HA2"
    ch = {**_middle("MD", "Western Coastal Plain"), "DRNAREA": 10.0}
    assert _used("MD", ch, "western coastal plain") == "Western Coastal Plain"
