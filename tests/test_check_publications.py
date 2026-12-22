"""tools/check_publications.py against saved responses (tests/fixtures/publication_watch)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "publication_watch"


def _tool():
    spec = importlib.util.spec_from_file_location(
        "check_publications", ROOT / "tools" / "check_publications.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cp = _tool()
WATCHES = {w.id: w for w in cp.load_watches(cp.DEFAULT_PATH)}
NOT_YET = {
    "nm-report": "nm_report_not_yet.json",
    "nm-data-release": "nm_release_not_yet.json",
    "wy-report": "wy_report_not_yet.json",
    "atlas-15-volume-2": "atlas15_not_yet.html",
}


def _fetch(name: str):
    return lambda url, params: (FIXTURES / name).read_text(encoding="utf-8")


def _raises(exc: BaseException):
    def fetch(url, params):
        raise exc

    return fetch


def _watch(**options):
    return cp.Watch("x", "something", "TODO.md", options.pop("kind"), options)


def test_every_watch_has_a_not_yet_fixture():
    assert set(WATCHES) == set(NOT_YET)


@pytest.mark.parametrize("name", sorted(NOT_YET))
def test_not_yet_is_unchanged(name):
    assert cp.check(WATCHES[name], _fetch(NOT_YET[name])).status == "unchanged"


def test_a_published_report_is_changed():
    watch = _watch(kind="pubs_warehouse", query="q", title="Colorado.*2019", min_year=2025)
    result = cp.check(watch, _fetch("co_report_published.json"))
    assert result.status == "changed" and "sir20255047" in result.evidence


def test_a_released_item_is_changed():
    result = cp.check(WATCHES["nm-data-release"], _fetch("al_release_published.json"))
    assert result.status == "changed"


def test_a_page_that_drops_the_phrase_is_changed():
    page = (FIXTURES / "atlas15_not_yet.html").read_text(encoding="utf-8")
    page = page.replace("September 2027", "today")
    assert cp.check(WATCHES["atlas-15-volume-2"], lambda u, p: page).status == "changed"


@pytest.mark.parametrize("name", sorted(NOT_YET))
@pytest.mark.parametrize(
    "fetch",
    [
        _raises(requests.ConnectionError("down")),
        _raises(requests.HTTPError("503")),
        lambda u, p: "<html>Service temporarily unavailable</html>",
        lambda u, p: "{}",
    ],
    ids=["connection", "http", "error page", "empty json"],
)
def test_an_outage_is_unreachable_not_changed(name, fetch):
    assert cp.check(WATCHES[name], fetch).status == "unreachable"


def test_main_reports_and_exits_1_on_a_change(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cp, "fetch_text", _fetch("al_release_published.json"))
    out = tmp_path / "out.json"
    assert cp.main(["--only", "nm-data-release", "--json", str(out)]) == 1
    assert "CHANGED" in capsys.readouterr().out
    row = json.loads(out.read_text(encoding="utf-8"))[0]
    assert row["status"] == "changed" and row["todo_ref"].startswith("TODO.md")


def test_main_exits_0_when_nothing_changed(monkeypatch):
    monkeypatch.setattr(cp, "fetch_text", _fetch("nm_release_not_yet.json"))
    assert cp.main(["--only", "nm-data-release"]) == 0


@pytest.mark.parametrize(
    "text",
    [
        '[[watch]]\nid="a"\nwaiting_for="b"\ntodo_ref="c"\nkind="nope"\n',
        '[[watch]]\nid="a"\nwaiting_for="b"\ntodo_ref=""\nkind="sciencebase"\nitem="1"\n',
        '[[watch]]\nid="a"\nwaiting_for="b"\ntodo_ref="c"\nkind="sciencebase"\n',
        "not toml",
    ],
    ids=["unknown kind", "no todo_ref", "missing option", "not toml"],
)
def test_a_bad_watch_file_exits_2(tmp_path, text):
    path = tmp_path / "w.toml"
    path.write_text(text, encoding="utf-8")
    assert cp.main(["--watches", str(path)]) == 2


@pytest.mark.requires_network
@pytest.mark.parametrize("name", sorted(NOT_YET))
def test_live_responses_still_parse(name):
    """Either answer is fine; an unreadable one is an outage or a changed service."""
    result = cp.check(WATCHES[name], cp.fetch_text)
    if result.status == "unreachable":
        pytest.skip(f"service outage: {result.evidence}")
