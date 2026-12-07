"""A station or site name is drawn as written: matplotlib must not read it as mathematics."""

from __future__ import annotations

from typing import Any, Dict

import pytest

from flowfreq.reporting import build_section
from tests.test_reporting_daily import STATION
from tests.test_reporting_sites import GAGE
from tests.test_reporting_summary import LOCATIONS, SUMMARY

NAME = "Cash $^$ Creek"

CASES: Dict[str, Dict[str, Any]] = {
    "gaged_ffa": {**GAGE, "site_name": NAME, "stationarity": True},
    "b17b_ffa": {
        **{k: GAGE[k] for k in ("peaks", "regional_skew", "regional_skew_se")},
        "site_name": NAME,
    },
    "low_flow": {**STATION, "site_name": NAME},
    "flow_duration": {**STATION, "site_name": NAME},
    "monthly_statistics": {**STATION, "site_name": NAME},
    "summary_hydrograph": {**STATION, "site_name": NAME},
    "baseflow": {**STATION, "site_name": NAME},
    "site_summary": {**SUMMARY, "site_name": NAME},
}


@pytest.mark.parametrize("kind", CASES)
def test_a_name_with_a_dollar_sign_builds(kind: str) -> None:
    built = build_section(kind, dict(CASES[kind]))
    assert NAME in built.title


def test_so_does_a_location_on_the_summary_map() -> None:
    odd = [{**LOCATIONS[0], "name": NAME}, {**LOCATIONS[1], "name": "_hidden"}]
    built = build_section("site_summary", {**SUMMARY, "locations": odd})
    assert any(NAME in str(getattr(b, "header", "")) for b in built.blocks)


def _drawn(fig: Any) -> str:
    """Every piece of text matplotlib draws on ``fig``, after drawing it."""
    import matplotlib.pyplot as plt

    fig.canvas.draw()  # raises if a text is read as bad mathematics
    texts = [t.get_text() for t in fig.findobj(lambda o: hasattr(o, "get_text"))]
    plt.close(fig)
    return "\n".join(texts)


def test_the_bulletin_17c_curve_draws_the_name_as_written() -> None:
    import numpy as np

    from flowfreq import Bulletin17C

    flows = np.exp(np.random.default_rng(3).normal(8.0, 0.4, 40))
    b17 = Bulletin17C(flows, water_years=np.arange(1980, 2020))
    fig = b17.plot_frequency_curve(site_name=NAME, site_no="01234567")
    assert NAME in _drawn(fig)


def test_a_curve_label_on_the_frequency_plot_is_drawn_as_written() -> None:
    import numpy as np

    from flowfreq import Bulletin17C
    from flowfreq.freq_plot import plot_frequency_curve

    flows = np.exp(np.random.default_rng(3).normal(8.0, 0.4, 40))
    b17 = Bulletin17C(flows, water_years=np.arange(1980, 2020))
    r = b17.run_analysis()
    fig = plot_frequency_curve(
        b17,
        site_name=NAME,
        site_no="01234567",
        extra_curves={"Up $^$ stream": (r.mean_log, r.std_log, r.skew_used, 40)},
    )
    drawn = _drawn(fig)
    assert NAME in drawn and "Up $^$ stream" in drawn
