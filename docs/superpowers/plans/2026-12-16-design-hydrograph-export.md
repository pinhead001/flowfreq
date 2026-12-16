# Design Hydrograph Export Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** proposed 2026-12-16; do not start until the owner approves the spec and answers its open questions.

**Goal:** Write a stepped or ramped flow series, with provenance, from a set of design flows.

**Architecture:** One module, `flowfreq/design_flows.py`, pure functions over a mapping of label to flow; a CLI subcommand. One PR. No HDF5.

**Tech Stack:** Python 3.11+, numpy, pandas; no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-16-design-hydrograph-export-design.md`

## Global Constraints

- Must parse on Python 3.11. `make check` (black, isort, mypy, pytest) passes before each PR; `PYTHONSAFEPATH=1 PYTHONUTF8=1`.
- NumPy docstrings, type hints, no `print` in `flowfreq/`, no bare `except`. Do not edit `vendor/`.
- No network in tests outside `requires_network`. Every stored number has a citation with page or table.
- Lint covers `tools/` too. Never push `release/*`; never tag. CHANGELOG.md, Unreleased, in each PR.

## Review Focus

1. Off-by-one at plateau ends: the last index of each hold is the row before the next ramp begins, and the last hold ends on the last row (Task 1).
2. A hold or ramp that is not a whole number of timesteps is refused, not rounded (Task 1).
3. Flows are written unrounded, and the CSV reads back to the same floats (Task 2).
4. `flows_from_estimate` pairs AEPs through `aep.match_aep`; an AEP the estimate lacks is an error naming it (Task 3).

---

### Task 1: `stepped_hydrograph` (branch `feat/design-hydrograph`)

**Files:** Create `flowfreq/design_flows.py`, `tests/test_design_flows.py`. Modify `flowfreq/__init__.py`, CLAUDE.md (Architecture).

- [ ] **Step 1: failing tests**

```python
FLOWS = {"a": 100.0, "b": 200.0, "c": 300.0, "d": 400.0}

def test_span_and_plateaus():
    h, plateaus = stepped_hydrograph(FLOWS, hold_hours=[191, 72, 72, 97], ramp_hours=48, return_plateaus=True)
    assert h["hours"].iloc[-1] == 191 + 72 + 72 + 97 + 48 * 3
    assert h["hours"].diff().dropna().eq(1.0).all()
    assert [p.last_index for p in plateaus] == [191, 311, 431, 576]
    assert [h["flow_cfs"].iloc[p.last_index] for p in plateaus] == [100.0, 200.0, 300.0, 400.0]

def test_ramp_is_linear():
    h = stepped_hydrograph({"a": 100.0, "b": 200.0}, hold_hours=2, ramp_hours=4)
    assert list(h["flow_cfs"]) == [100, 100, 100, 125, 150, 175, 200, 200, 200]

def test_no_ramp_steps():
    h = stepped_hydrograph({"a": 100.0, "b": 200.0}, hold_hours=2)
    assert list(h["flow_cfs"]) == [100, 100, 100, 200, 200]

@pytest.mark.parametrize("kw", [dict(hold_hours=0), dict(hold_hours=1.5), dict(hold_hours=2, dt_hours=0)])
def test_refusals(kw):
    with pytest.raises(ValueError):
        stepped_hydrograph(FLOWS, **kw)
```

The expected lists above are worked by hand from the spec's hold semantics; check each against the spec before
writing code, and correct the test, not the semantics, if one is wrong.

- [ ] **Step 2:** implement. `order="ascending"` sorts by flow; `"given"` keeps the mapping's order.
- [ ] **Step 3:** `make check`.

### Task 2: `write_hydrograph`

- [ ] **Step 1: failing tests:** the CSV has exactly the header `hours,flow_cfs` and reads back equal; the JSON beside it lists each plateau's label, flow, first and last index, and `flowfreq.__version__`; an existing file is not overwritten without `overwrite=True`.
- [ ] **Step 2:** implement.

### Task 3: `flows_from_estimate` and the CLI

- [ ] **Step 1: failing tests:** flows from a Big Sandy fit at AEPs 0.1 and 0.01 equal the fit's quantiles; `limit="upper"` gives the upper confidence limits; AEP 0.667 matches a fit's 0.67; a missing AEP raises naming it.
- [ ] **Step 2:** `flowfreq design-hydrograph` taking either `--flows label=value,...` or a saved report specification and a section id, plus `--holds-hr`, `--ramp-hr`, `--dt-hr`, `--out`. It prints the `--flows` and `--holds-hr` lists for the boundary-condition tool.
- [ ] **Step 3:** `docs/vignette_cli.md` gains a short example. `make check`, commit, push, PR.
