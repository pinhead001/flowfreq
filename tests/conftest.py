"""Hooks shared by the whole suite."""

import pytest
import requests

from tests.live_outage import HOSTS, pytest_runtest_makereport  # noqa: F401


@pytest.fixture(autouse=True)
def _no_bylocation_pause(request, monkeypatch):
    """Stubbed NSS ``bylocation`` calls skip the pause between requests.

    A live test keeps it: the pause is for the service (issue #365).
    """
    # Each test reads NSS's statistic-group list from its own stub, not a neighbour's.
    monkeypatch.setattr("flowfreq.streamstats._GROUP_CODES_BY_ID", {})
    if request.node.get_closest_marker("requires_network") is None:
        monkeypatch.setattr("flowfreq.streamstats.BYLOCATION_PAUSE", 0.0)


@pytest.fixture(autouse=True)
def _give_up_on_dead_hosts(request, monkeypatch):
    """A live test does not wait on a host that has already timed out repeatedly."""
    if request.node.get_closest_marker("requires_network") is not None:
        adapter = requests.adapters.HTTPAdapter
        monkeypatch.setattr(adapter, "send", HOSTS.wrap(adapter.send))
