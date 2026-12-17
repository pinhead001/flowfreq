"""Water Data API key and 429/503 backoff (flowfreq.waterdata.request)."""

from __future__ import annotations

from typing import Any, Dict, List
from unittest.mock import Mock

import pytest
import requests

from flowfreq import waterdata


def _response(status: int, retry_after: str = "") -> Mock:
    r = Mock()
    r.status_code = status
    r.headers = {"Retry-After": retry_after} if retry_after else {}
    if status >= 400:
        r.raise_for_status.side_effect = requests.HTTPError(f"{status} error")
    else:
        r.raise_for_status.return_value = None
    return r


@pytest.fixture
def calls(monkeypatch):
    """Record every requests.get call and every sleep; clear any configured key."""
    seen: Dict[str, List[Any]] = {"get": [], "sleep": []}
    monkeypatch.delenv(waterdata.API_KEY_ENV, raising=False)
    waterdata.set_api_key(None)
    monkeypatch.setattr("time.sleep", lambda s: seen["sleep"].append(s))
    yield seen
    waterdata.set_api_key(None)


def _serve(monkeypatch, calls, responses):
    it = iter(responses)

    def fake_get(url, params=None, timeout=None, **kwargs):
        calls["get"].append(kwargs)
        return next(it)

    monkeypatch.setattr(waterdata.requests, "get", fake_get)


def test_no_key_sends_no_header(monkeypatch, calls):
    _serve(monkeypatch, calls, [_response(200)])
    waterdata.request("u", {}, 5)
    assert calls["get"] == [{}]


def test_key_from_environment_is_sent(monkeypatch, calls):
    monkeypatch.setenv(waterdata.API_KEY_ENV, " abc123 ")
    _serve(monkeypatch, calls, [_response(200)])
    waterdata.request("u", {}, 5)
    assert calls["get"] == [{"headers": {"X-Api-Key": "abc123"}}]


def test_set_api_key_overrides_the_environment(monkeypatch, calls):
    monkeypatch.setenv(waterdata.API_KEY_ENV, "from-env")
    waterdata.set_api_key("explicit")
    _serve(monkeypatch, calls, [_response(200)])
    waterdata.request("u", {}, 5)
    assert calls["get"][0]["headers"]["X-Api-Key"] == "explicit"


def test_429_is_retried_honouring_retry_after(monkeypatch, calls):
    _serve(monkeypatch, calls, [_response(429, "7"), _response(503), _response(200)])
    r = waterdata.request("u", {}, 5)
    assert r.status_code == 200
    assert calls["sleep"] == [7.0, 4.0]  # Retry-After, then 2**2 backoff


def test_retry_after_is_capped(monkeypatch, calls):
    _serve(monkeypatch, calls, [_response(429, "3600"), _response(200)])
    waterdata.request("u", {}, 5)
    assert calls["sleep"] == [waterdata.MAX_BACKOFF_S]


def test_persistent_429_names_the_api_key(monkeypatch, calls):
    _serve(monkeypatch, calls, [_response(429)] * (waterdata.MAX_RETRIES + 1))
    with pytest.raises(requests.HTTPError, match=waterdata.API_KEY_ENV):
        waterdata.request("u", {}, 5)
    assert len(calls["sleep"]) == waterdata.MAX_RETRIES


def test_rejected_key_is_not_retried(monkeypatch, calls):
    waterdata.set_api_key("bogus")
    _serve(monkeypatch, calls, [_response(403)])
    with pytest.raises(requests.HTTPError, match="rejected the API key"):
        waterdata.request("u", {}, 5)
    assert calls["sleep"] == []


def test_other_errors_are_not_retried(monkeypatch, calls):
    _serve(monkeypatch, calls, [_response(404)])
    with pytest.raises(requests.HTTPError, match="404"):
        waterdata.request("u", {}, 5)
    assert calls["sleep"] == []


def test_peak_backend_goes_through_the_shared_request(monkeypatch, calls):
    """The peaks backend gets the key and backoff too, not its own bare GET."""
    from flowfreq.peak_sources import WaterDataApiBackend

    waterdata.set_api_key("k")
    ok = _response(200)
    ok.json.return_value = {"features": [], "links": []}
    _serve(monkeypatch, calls, [_response(429), ok])
    with pytest.raises(ValueError, match="No discharge peaks"):
        WaterDataApiBackend().fetch_peaks("03606500")
    assert calls["get"][1]["headers"]["X-Api-Key"] == "k"
    assert len(calls["sleep"]) == 1


@pytest.mark.parametrize("status", [502, 504])
def test_a_gateway_error_is_retried(monkeypatch, calls, status):
    _serve(monkeypatch, calls, [_response(status), _response(200)])
    assert waterdata.request("u", {}, 5).status_code == 200
    assert len(calls["get"]) == 2 and len(calls["sleep"]) == 1


@pytest.mark.parametrize(
    "drop",
    [
        requests.exceptions.ChunkedEncodingError("Connection broken: IncompleteRead(512 bytes)"),
        requests.exceptions.ChunkedEncodingError("Connection broken: ConnectionResetError(10054)"),
    ],
    ids=["incomplete-read", "reset-mid-body"],
)
def test_a_connection_dropped_mid_body_is_retried(monkeypatch, calls, drop):
    """requests raises ChunkedEncodingError, neither ConnectionError nor Timeout, for a
    drop while reading the body; one such drop lost the whole download."""
    replies = iter([drop, _response(200)])

    def flaky(url, params=None, timeout=None, **kwargs):
        calls["get"].append(kwargs)
        reply = next(replies)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr(waterdata.requests, "get", flaky)
    assert waterdata.request("u", {}, 5).status_code == 200
    assert len(calls["get"]) == 2 and len(calls["sleep"]) == 1


def test_a_dropped_connection_is_retried_then_raised(monkeypatch, calls):
    failures = iter([requests.ConnectionError("reset"), requests.Timeout("slow")])

    def flaky(url, params=None, timeout=None, **kwargs):
        calls["get"].append(kwargs)
        try:
            raise next(failures)
        except StopIteration:
            return _response(200)

    monkeypatch.setattr(waterdata.requests, "get", flaky)
    assert waterdata.request("u", {}, 5).status_code == 200
    assert len(calls["get"]) == 3 and len(calls["sleep"]) == 2

    def dead(url, params=None, timeout=None, **kwargs):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(waterdata.requests, "get", dead)
    with pytest.raises(requests.ConnectionError):
        waterdata.request("u", {}, 5)
    assert len(calls["sleep"]) == 2 + waterdata.MAX_RETRIES


def test_send_api_key_false_sends_no_key_even_when_configured(monkeypatch, calls):
    waterdata.set_api_key("configured-key")
    _serve(monkeypatch, calls, [_response(200)])
    waterdata.request("u", {}, 5, send_api_key=False)
    assert calls["get"] == [{}]


def test_send_api_key_false_429_message_omits_the_usgs_key(monkeypatch, calls):
    waterdata.set_api_key("configured-key")
    _serve(monkeypatch, calls, [_response(429)] * (waterdata.MAX_RETRIES + 1))
    with pytest.raises(requests.HTTPError) as err:
        waterdata.request("u", {}, 5, send_api_key=False)
    assert waterdata.API_KEY_ENV not in str(err.value)
