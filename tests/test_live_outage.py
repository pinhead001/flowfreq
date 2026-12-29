"""What the live run counts as a service outage (tests/live_outage.py)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import requests

from flowfreq.streamstats import StreamStatsTransportError
from tests.live_outage import MAX_TIMEOUTS, OUTAGE_PREFIX, HostGuard, HostRefused, outage_reason

REPO_ROOT = Path(__file__).resolve().parent.parent


def _http_error(status: int) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(f"{status} error", response=response)


def _wrapped(inner: BaseException) -> requests.RequestException:
    """The WBD lookup's shape: a bare RequestException raised from the real error."""
    try:
        try:
            raise inner
        except BaseException as exc:
            raise requests.RequestException("WBD HU12 query failed") from exc
    except requests.RequestException as outer:
        return outer


class TestOutageReason:
    @pytest.mark.parametrize(
        "exc",
        [
            _http_error(500),
            _http_error(504),
            requests.ConnectionError("refused"),
            requests.Timeout("slow"),
            StreamStatsTransportError("failed after 3 attempts"),
            _wrapped(_http_error(504)),
        ],
    )
    def test_outages(self, exc: BaseException) -> None:
        reason = outage_reason(exc)
        assert reason is not None and reason.startswith(OUTAGE_PREFIX)

    @pytest.mark.parametrize(
        "exc",
        [
            None,
            _http_error(403),
            _http_error(404),
            requests.HTTPError("no response attached"),
            ValueError("unexpected JSON shape"),
            AssertionError("assert 503 == 200"),
            _wrapped(_http_error(404)),
        ],
    )
    def test_not_outages(self, exc: BaseException) -> None:
        assert outage_reason(exc) is None

    def test_assertion_raised_while_handling_an_outage_still_fails(self) -> None:
        try:
            try:
                raise _http_error(503)
            except requests.HTTPError:
                raise AssertionError("wrong answer")
        except AssertionError as exc:
            assert outage_reason(exc) is None

    def test_a_cycle_in_the_chain_terminates(self) -> None:
        a, b = ValueError("a"), ValueError("b")
        a.__cause__, b.__cause__ = b, a
        assert outage_reason(a) is None

    def test_long_reason_is_cut(self) -> None:
        reason = outage_reason(requests.Timeout("x" * 5000))
        assert reason is not None and len(reason) <= 300


class TestHostGuard:
    """A host that keeps timing out is not contacted again (live run of 2026-12-21)."""

    @staticmethod
    def _guarded(outcomes):
        """A guarded ``send`` that plays back ``outcomes``, and the URLs it really sent."""
        sent, left = [], iter(outcomes)

        def send(adapter, request, **kwargs):
            sent.append(request.url)
            outcome = next(left)
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

        guarded = HostGuard().wrap(send)

        def get(url: str):
            return guarded(None, requests.Request("GET", url).prepare())

        return get, sent

    @pytest.mark.parametrize("kind", [requests.ConnectTimeout, requests.ReadTimeout])
    def test_stops_contacting_a_host_that_keeps_timing_out(self, kind) -> None:
        get, sent = self._guarded([kind("slow")] * MAX_TIMEOUTS)
        for _ in range(MAX_TIMEOUTS):
            with pytest.raises(kind):
                get("https://down.example/a")
        with pytest.raises(requests.ConnectTimeout, match="down.example not contacted") as exc:
            get("https://down.example/b")
        assert len(sent) == MAX_TIMEOUTS
        assert (outage_reason(exc.value) or "").startswith(OUTAGE_PREFIX)

    def test_other_hosts_are_still_contacted(self) -> None:
        get, sent = self._guarded([requests.Timeout("slow")] * MAX_TIMEOUTS + ["ok"])
        for _ in range(MAX_TIMEOUTS):
            with pytest.raises(requests.Timeout):
                get("https://down.example/a")
        assert get("https://up.example/a") == "ok"
        assert sent[-1] == "https://up.example/a"

    def test_an_answer_resets_the_count(self) -> None:
        slow = [requests.Timeout("slow")] * (MAX_TIMEOUTS - 1)
        get, sent = self._guarded([*slow, "ok", *slow, "ok"])
        for _ in range(2):
            for _ in slow:
                with pytest.raises(requests.Timeout):
                    get("https://flaky.example/a")
            assert get("https://flaky.example/a") == "ok"
        assert len(sent) == 2 * MAX_TIMEOUTS

    @staticmethod
    def _answer(status: int) -> requests.Response:
        response = requests.Response()
        response.status_code = status
        return response

    @pytest.mark.parametrize("status", [403, 429])
    def test_stops_contacting_streamstats_after_a_refusal(self, status: int) -> None:
        """The live run of 2026-12-28 sent 20 more NSS requests in 4.5 s after its first 403."""
        get, sent = self._guarded([self._answer(200), self._answer(status)])
        assert get("https://streamstats.usgs.gov/nssservices/statisticgroups").status_code == 200
        # The refusal itself is returned, so the test that met it fails and is seen.
        assert get("https://streamstats.usgs.gov/nssservices/Scenarios/Estimate").status_code == (
            status
        )
        for url in (
            "https://streamstats.usgs.gov/nssservices/Scenarios/Estimate",
            "https://prodweba.streamstats.usgs.gov/ss-delineate/v1/delineate/sshydro/WA",
        ):
            with pytest.raises(HostRefused, match=f"answered {status}") as exc:
                get(url)
            assert (outage_reason(exc.value) or "").startswith(OUTAGE_PREFIX)
        assert len(sent) == 2

    def test_a_refusal_elsewhere_stops_nothing(self) -> None:
        get, sent = self._guarded([self._answer(403), self._answer(200), self._answer(200)])
        assert get("https://nid.example/api/nation/csv").status_code == 403
        assert get("https://nid.example/api/nation/gpkg").status_code == 200
        assert get("https://streamstats.usgs.gov/nssservices/statisticgroups").status_code == 200
        assert len(sent) == 3

    @pytest.mark.parametrize("status", [400, 404, 500, 503])
    def test_other_statuses_from_streamstats_stop_nothing(self, status: int) -> None:
        get, sent = self._guarded([self._answer(status), self._answer(200)])
        get("https://streamstats.usgs.gov/a")
        assert get("https://streamstats.usgs.gov/b").status_code == 200


SAMPLE = """
import pytest, requests

def _503():
    response = requests.Response()
    response.status_code = 503
    return requests.HTTPError("503 error", response=response)

@pytest.fixture
def needs_service():
    raise _503()

@pytest.mark.requires_network
def test_outage():
    raise _503()

@pytest.mark.requires_network
def test_outage_in_fixture(needs_service):
    pass

@pytest.mark.requires_network
def test_wrong_answer():
    assert 1 == 2

@pytest.mark.requires_network
def test_client_error():
    response = requests.Response()
    response.status_code = 404
    raise requests.HTTPError("404 error", response=response)

def test_offline_test_keeps_its_failure():
    raise _503()
"""


def test_hook_end_to_end(tmp_path: Path) -> None:
    """Outages skip with the reason listed and summarized; everything else still fails."""
    (tmp_path / "test_sample.py").write_text(SAMPLE, encoding="utf-8")
    (tmp_path / "conftest.py").write_text(
        "from tests.live_outage import pytest_runtest_makereport  # noqa: F401\n",
        encoding="utf-8",
    )
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\nmarkers =\n    requires_network: live\n", encoding="utf-8"
    )
    summary = tmp_path / "summary.md"
    env = {
        **os.environ,
        "PYTHONPATH": str(REPO_ROOT),
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-rs", "-p", "no:cacheprovider", str(tmp_path)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert "3 failed, 2 skipped" in done.stdout, done.stdout
    assert done.stdout.count(OUTAGE_PREFIX) == 2, done.stdout
    assert done.returncode == 1

    written = summary.read_text(encoding="utf-8")
    assert "test_outage`" in written and "test_outage_in_fixture`" in written
    assert "test_wrong_answer" not in written
    assert "test_offline_test_keeps_its_failure" not in written
