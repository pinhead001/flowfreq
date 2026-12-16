# Publication Watch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** proposed 2026-12-16; do not start until the owner approves the spec and answers its open questions.

**Goal:** A weekly job that reports when a report or data release flowfreq is waiting on appears.

**Architecture:** A watch list (`tools/publication_watch.toml`), a checker (`tools/check_publications.py`) and a second job in `.github/workflows/live.yml`. Task 1 is done on a developer machine, because a Claude Code web session cannot reach `pubs.usgs.gov`.

**Tech Stack:** Python 3.11+ (`tomllib`), `flowfreq.waterdata.request`, GitHub Actions; no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-16-publication-watch-design.md`

## Global Constraints

- Must parse on Python 3.11. `make check` (black, isort, mypy, pytest) passes before each PR; `PYTHONSAFEPATH=1 PYTHONUTF8=1`.
- NumPy docstrings, type hints, no `print` in `flowfreq/`, no bare `except`. Do not edit `vendor/`.
- No network in tests outside `requires_network`. Every stored number has a citation with page or table.
- Lint covers `tools/` too. Never push `release/*`; never tag. CHANGELOG.md, Unreleased, in each PR.

## Review Focus

1. An outage is `unreachable`, never `CHANGED`: a 5xx, a timeout or an HTML error page must not open an issue (Task 2).
2. No request makes StreamStats compute, and NSS is read once per item per run with no retry on a timeout (Task 2; CLAUDE.md, Data Sources).
3. The USGS API key is never sent to a host other than the Water Data API (`send_api_key=False`) (Task 2).
4. The workflow's issue step cannot be made to run arbitrary text from a fetched page: evidence is passed through a file, not interpolated into the shell (Task 3).

---

### Task 1: verify each source live and capture "not yet" (developer machine, no code)

**Files:** Create `tests/fixtures/publication_watch/` with one saved response per watched item and a `README.md` (URL, date, what in the response means "not yet").

- [ ] **Step 1:** for each item in the spec's Intent, find the request that answers it and save the response: Publications Warehouse query (NM skew; CO and WY reports), ScienceBase item (NM data release), NSS citation or region read (CO GC1949-GC1952, WY GC2151-GC2154, AL/MS/TN Urban 2026), the Atlas 15 page.
- [ ] **Step 2:** for each, also save a response for something already published (a "yes"), so the parser is tested both ways.
- [ ] **Step 3:** drop any kind whose response cannot give a stable yes/no, and say so in the README. Ask the owner about the NSS read before making it (spec, open questions).

### Task 2: the checker (branch `feat/publication-watch`)

**Files:** Create `tools/publication_watch.toml`, `tools/check_publications.py`, `tests/test_check_publications.py`.

**Interfaces:** `load_watches(path) -> list[Watch]`; `check(watch, fetch) -> Result` with `status in {"unchanged", "changed", "unreachable"}` and `evidence: str`; `main(argv) -> int` (0 nothing changed, 1 something changed, 2 bad watch file).

- [ ] **Step 1: failing tests**, with `fetch` a function returning the saved fixtures:

```python
@pytest.mark.parametrize("item", ITEMS)
def test_not_yet_fixture_is_unchanged(item):
    assert check(item.watch, fixture_fetch(item.not_yet)).status == "unchanged"

@pytest.mark.parametrize("item", ITEMS)
def test_published_fixture_is_changed(item):
    assert check(item.watch, fixture_fetch(item.published)).status == "changed"

def test_outage_is_unreachable_not_changed():
    assert check(WATCHES[0], raising_fetch(requests.ConnectionError())).status == "unreachable"

def test_every_watch_names_where_todo_mentions_it():
    assert all(w.todo_ref for w in load_watches(DEFAULT_PATH))
```

- [ ] **Step 2:** implement one function per kind; an unknown `kind` in the file is exit 2.
- [ ] **Step 3:** one `requires_network` test per kind that the live response still parses (it joins the Monday run).
- [ ] **Step 4:** `make check`.

### Task 3: the workflow job

**Files:** Modify `.github/workflows/live.yml`, `docs/MASTER_ROADMAP.md` (section 7), TODO.md (each watched entry gains "watched weekly, `publication-watch`").

- [ ] **Step 1:** add job `watch`: checkout, setup-python, `pip install -e .`, `python tools/check_publications.py --json out.json`; on exit 1 open or comment on the `publication-watch` issue from `out.json`; write the summary either way. Actions pinned by commit hash as the file's others are.
- [ ] **Step 2:** run it by `workflow_dispatch` on the branch and read the summary; it is green with every item `unchanged`.
- [ ] **Step 3:** commit, push, PR.
