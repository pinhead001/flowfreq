# Spot-Check Packets Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** proposed 2026-12-16; do not start until the owner approves the spec and answers its open questions.

**Goal:** A per-state Markdown sheet that puts stored equations beside where the report prints them, for a person to sign.

**Architecture:** One tool, `tools/gen_spot_check.py`, reading `flowfreq/data/regression/<ST>.json` through `regression.library`; output in `docs/spot_checks/`. One PR.

**Tech Stack:** Python 3.11+, the standard library and flowfreq; no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-16-spot-check-packets-design.md`

## Global Constraints

- Must parse on Python 3.11. `make check` (black, isort, mypy, pytest) passes before each PR; `PYTHONSAFEPATH=1 PYTHONUTF8=1`.
- NumPy docstrings, type hints, no `print` in `flowfreq/`, no bare `except`. Do not edit `vendor/`.
- No network in tests outside `requires_network`. Every stored number has a citation with page or table.
- Lint covers `tools/` too. Never push `release/*`; never tag. CHANGELOG.md, Unreleased, in each PR.

## Review Focus

1. Stored precision: a coefficient prints exactly as stored, never rounded for the page (Task 1).
2. A state with several source reports, or sets used only with `region=` (GA, NC, SC, TX): every set appears under its own report (Task 1).
3. Determinism: two runs on an unchanged JSON give identical bytes, so a signed sheet's diff is the reviewer's marks only (Task 1).
4. `--stale` compares git blob hashes, not modification times (Task 3).

---

### Task 1: the sheet (branch `feat/spot-check-packets` from `origin/main`)

**Files:** Create `tools/gen_spot_check.py`, `tests/test_gen_spot_check.py`.

**Interfaces:** `build_sheet(state: str, *, aeps: Sequence[float] = (0.5, 0.01, 0.002)) -> str`; `main(argv) -> int`.

- [ ] **Step 1: failing tests**

```python
def test_every_region_appears():
    sheet = build_sheet("WA")
    for region in ("Regression Region 1", "Regression Region 2", "Regression Region 3", "Regression Region 4"):
        assert region in sheet

def test_coefficients_print_as_stored():
    assert "0.745" in build_sheet("WA") and "0.5850092799024611" in build_sheet("WA")

def test_deterministic():
    assert build_sheet("WA") == build_sheet("WA")

def test_unknown_state_is_refused():
    with pytest.raises(ValueError, match="ZZ"):
        build_sheet("ZZ")
```

- [ ] **Step 2:** run them; they fail on the import.
- [ ] **Step 3:** implement sections 1, 2, 4 and 5 of the spec. The generation date comes from an argument (default today) so the tests fix it.
- [ ] **Step 4:** `make check`.

### Task 2: one evaluation per region

**Files:** Modify `tools/gen_spot_check.py`, its tests.

- [ ] **Step 1: failing test:** for WA region 1 at AEP 0.5 the sheet's printed flow equals `regression.equations`' evaluation at the midpoint characteristics, and the sheet lists those characteristics with units.
- [ ] **Step 2:** implement: geometric midpoint for a log10 variable, arithmetic otherwise; a variable with no stored range is named as "no range stored" and the evaluation is left out for that region, not guessed.
- [ ] **Step 3:** `make check`.

### Task 3: the register and `--stale`

**Files:** Create `docs/spot_checks/README.md` (the register: state, date, blob hash, who) and the four Wave 1 sheets, unsigned. Modify the tool (`--stale`).

- [ ] **Step 1: failing test:** `stale_states(register_text, hashes)` returns the states whose hash differs and none whose hash matches.
- [ ] **Step 2:** implement; generate WA, OR, ID, MT; add a line to `docs/VERIFICATION_PLAN.md` ("What `verified` rests on here") and TODO.md item 10 pointing at the sheets.
- [ ] **Step 3:** `make check`, commit, push, PR. The owner signs sheets in later commits of their own.
