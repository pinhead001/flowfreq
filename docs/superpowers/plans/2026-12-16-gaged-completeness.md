# Gaged Completeness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved 2026-12-22 (`docs/DECISIONS.md`); built the same day except the envelope flag (Tasks 3 and 4), which is blocked.

**Goal:** Statewide Bulletin 17C runs with a published-appendix diff, an envelope-curve flag, and the probability-union combination for mixed populations.

**Architecture:** Three independent modules and three PRs, in order: `flowfreq/statewide.py`, `flowfreq/envelope.py`, `flowfreq/mixed.py`. Each has a verification task before its code where a published source is involved.

**Tech Stack:** Python 3.11+, numpy, pandas, scipy; no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-16-gaged-completeness-design.md`

## Global Constraints

- Must parse on Python 3.11. `make check` (black, isort, mypy, pytest) passes before each PR; `PYTHONSAFEPATH=1 PYTHONUTF8=1`.
- NumPy docstrings, type hints, no `print` in `flowfreq/`, no bare `except`. Do not edit `vendor/`.
- No network in tests outside `requires_network`. Every stored number has a citation with page or table.
- Lint covers `tools/` too. Never push `release/*`; never tag. CHANGELOG.md, Unreleased, in each PR.

## Review Focus

1. Statewide: a refused gage is a row with a reason; the count of rows equals the count of catalog gages selected (Task 1).
2. Statewide: a rerun with `cache_dir` populated makes no request, and a 403 or 429 stops the run (Task 2; CLAUDE.md, Data Sources).
3. Envelope: no coefficient without page and table; the flag never alters a quantile (Tasks 3, 4).
4. Mixed: the union is of annual exceedance probabilities at a flow, solved for flow; averaging quantiles is wrong and a test must distinguish the two (Task 5).
5. Mixed: no combined confidence limits are returned under any name (Task 5).

---

### Task 1: `run_state` offline (branch `feat/statewide-b17c`)

**Files:** Create `flowfreq/statewide.py`, `tests/test_statewide.py`. Modify `flowfreq/__init__.py`, CLAUDE.md (Architecture).

**Interfaces:** `run_state(state, *, catalog=None, peaks: Mapping[str, pd.DataFrame] | None = None, min_years=10, overrides=None, cache_dir=None, fetch=False) -> StateRun`; `StateRun.rows` (one per gage: `site_no, status, reason, result`), `StateRun.table(aeps) -> pd.DataFrame`; `compare_with_published(table, published) -> pd.DataFrame`.

- [ ] **Step 1: failing tests**, with a three-gage catalog frame and saved peaks (Big Sandy fixture; one regulated; one with four peaks):

```python
def test_every_selected_gage_has_a_row(run):
    assert [r.site_no for r in run.rows] == ["03606500", "REGULATED", "SHORT"]

def test_refusals_carry_a_reason(run):
    assert run.rows[1].status == "refused" and "regulated" in run.rows[1].reason
    assert run.rows[2].status == "refused" and "peaks" in run.rows[2].reason

def test_fit_matches_run_ffa(run):
    assert run.table([0.01]).loc["03606500", 0.01] == pytest.approx(BIG_SANDY_Q1, rel=1e-9)

def test_compare_pairs_aeps_written_differently():
    out = compare_with_published(TABLE_067, PUBLISHED_0667)
    assert out["pct_diff"].notna().all()
```

- [ ] **Step 2:** implement over `catalog.select`, the regulation screen, `regional_skew_for_site` and `workflow.run_ffa`. `make check`.
- [ ] **Step 3:** the 24 WY/MT `.psf` stations as a state (`requires_fortran` not needed: compare with the native fits the parity suite holds).

### Task 2: fetching and resuming

- [ ] **Step 1: failing tests** with a fake backend: a second run reads `cache_dir` and calls the backend zero times; a 429 raises after saving what was fetched; an interrupted run resumes at the next site.
- [ ] **Step 2:** implement; `flowfreq statewide ST --cache-dir ... --out table.csv`. `make check`, PR.
- [ ] **Step 3 (after the owner names the state):** save the published appendix as a fixture with its citation, run on a developer machine with an API key, write `docs/STATEWIDE_<ST>.md` with the differences and the reason for each traced one. Tick roadmap section 2.

### Task 3: read the envelope sources (no code)

**Stopped 2026-12-22:** WSP 1887 plots its curves and prints no coefficients. Needs Crippen (1982).

- [ ] **Step 1:** obtain Crippen and Bue (1977, WSP 1887) and Crippen (1982). Transcribe each region's curve to `flowfreq/data/envelope/crippen_bue.json` with page and table, and three of the report's own plotted or tabulated points per region as test fixtures.
- [ ] **Step 2:** record in the spec whether a digital region boundary exists. If the curves cannot be transcribed to the printed figures, stop and report; do not fit curves to a scanned plot.

### Task 4: `envelope` (branch `feat/envelope-flag`)

**Files:** Create `flowfreq/envelope.py`, `tests/test_envelope.py`. (Reports are flowfreq-report's; it prints the caution.)

- [ ] **Step 1: failing tests:** each region's fixture points reproduce to the printed figures; a drainage area outside the curve's stated range is refused; `check_quantiles` returns no caution below the envelope and one naming the envelope flow, region and citation above it; the quantiles passed in are unchanged.
- [ ] **Step 2:** implement, `make check`, PR. Tick roadmap section 2.

### Task 5: `mixed.combine` (branch `feat/mixed-populations`)

**Files:** Create `flowfreq/mixed.py`, `tests/test_mixed.py`.

**Interfaces:** `seasonal_maxima(daily: pd.Series, seasons: Mapping[str, Sequence[int]]) -> pd.DataFrame` (one column per season, indexed by water year; an incomplete season is NaN); `combine(curves: Mapping[str, Callable[[float], float]], aeps) -> pd.DataFrame`, each curve giving that population's annual exceedance probability at a flow.

- [ ] **Step 1: failing tests**

```python
def test_two_identical_populations():
    # p each at flow q -> 1 - (1 - p)^2 combined
    out = combine({"a": CURVE, "b": CURVE}, [0.01])
    assert CURVE(out.loc[0.01, "flow"]) == pytest.approx(1 - 0.99**0.5, rel=1e-6)

def test_a_negligible_population_changes_nothing():
    assert combine({"a": CURVE, "b": NEVER}, [0.01]).loc[0.01, "flow"] == pytest.approx(Q1_OF_CURVE, rel=1e-9)

def test_union_is_not_the_mean_of_quantiles():
    out = combine({"a": CURVE, "b": STEEPER}, [0.002])
    assert out.loc[0.002, "flow"] != pytest.approx((QA + QB) / 2, rel=0.01)

def test_no_confidence_limits():
    assert not [c for c in combine({"a": CURVE}, [0.01]).columns if "lower" in c or "upper" in c]
```

- [ ] **Step 2:** implement (root-finding in log flow, bracketed by the curves' own quantiles). `seasonal_maxima` tests: a season spanning the water-year boundary, a year missing more than `max_missing_days`.
- [ ] **Step 3:** find and cite a published mixed-population example and reproduce it, or record that none was found and leave the roadmap box open with that sentence. `make check`, PR.
