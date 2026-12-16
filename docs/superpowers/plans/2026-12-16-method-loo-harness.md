# Method Leave-One-Out Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** proposed 2026-12-16; do not start until the owner approves the spec and answers its open questions.

**Goal:** One table of leave-one-out errors for regression, drainage-area ratio, regression-weighted transfer and the variance blend on one gage network.

**Architecture:** A new module `flowfreq/validation/method_loo.py` over the existing `dar_loocv`, `regression_weighted_transfer`, `transfer_variance.leave_one_out` and `summarize_log_errors`; a tool builds a state's network once. Two PRs: the module on a synthetic network, then one state.

**Tech Stack:** Python 3.11+, numpy, pandas; no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-16-method-loo-harness-design.md`

## Global Constraints

- Must parse on Python 3.11. `make check` (black, isort, mypy, pytest) passes before each PR; `PYTHONSAFEPATH=1 PYTHONUTF8=1`.
- NumPy docstrings, type hints, no `print` in `flowfreq/`, no bare `except`. Do not edit `vendor/`.
- No network in tests outside `requires_network`. Every stored number has a citation with page or table.
- Lint covers `tools/` too. Never push `release/*`; never tag. CHANGELOG.md, Unreleased, in each PR.

## Review Focus

1. Leakage: no method may see the held-out gage's own quantile, including through a refitted exponent or dissimilarity variance (Task 1's zero-RMSE test).
2. Common sites: a comparison of two methods uses only the sites both estimated, and the summary labels which figure is which (Task 2).
3. AEPs paired through `aep.match_aep`, never `==` (Tasks 1, 2).
4. A site a method cannot estimate is a row with a reason, not a missing row (Task 1).

---

### Task 1: `compare_methods` on a synthetic network (branch `feat/method-loo`)

**Files:** Create `flowfreq/validation/method_loo.py`, `tests/test_method_loo.py`.

**Interfaces:** `compare_methods(network: pd.DataFrame, library: StateLibrary, aeps: Sequence[float], *, methods: Sequence[str] = METHODS, connections: Sequence[tuple[str, str]] = ()) -> pd.DataFrame` with columns `site_no, region, aep, method, log_obs, log_est, variance, reason`.

- [ ] **Step 1: failing tests** on a generated network (40 gages, one region, flows from the equation plus known model error; connected pairs sharing a known deviation):

```python
def test_one_row_per_site_aep_method(frame):
    assert len(frame) == 40 * len(AEPS) * len(METHODS)

def test_regression_rmse_matches_model_error(frame):
    rmse = summarize(frame).query("method == 'regression'")["rmse"]
    assert rmse.between(0.8 * SIGMA, 1.2 * SIGMA).all()

def test_no_method_reproduces_the_held_out_gage(frame):
    assert (frame.dropna(subset=["log_est"]).eval("abs(log_est - log_obs)") > 1e-9).any()

def test_site_without_a_donor_has_a_reason(frame):
    assert frame.query("site_no == @ISOLATED and method == 'dar'")["reason"].notna().all()
```

- [ ] **Step 2:** implement by calling the four existing functions and stacking their output; do not reimplement any of them.
- [ ] **Step 3:** `make check`.

### Task 2: `summarize`

- [ ] **Step 1: failing tests:** bias, RMSE and count by (region, method, AEP); coverage of the 90 percent interval where `variance` is present; `common_sites=True` drops sites any compared method lacks, and the synthetic blend's RMSE is the smallest of the four.
- [ ] **Step 2:** implement over `summarize_log_errors`. `make check`, PR.

### Task 3: one state (second PR)

**Files:** Create `tools/build_loo_network.py`, `data/loo_network/<ST>.csv` and its README (sources, date), `docs/METHOD_LOO_<ST>.md`. Modify `docs/MASTER_ROADMAP.md` (section 5.2).

- [ ] **Step 1:** build the network on a developer machine (peaks through the Water Data API; characteristics from the state's regression data set, not from StreamStats in a loop).
- [ ] **Step 2:** run, write the table and three sentences on what it shows per region. No default changes in this PR; a change of method order is the owner's decision, recorded in `docs/DECISIONS.md`.
