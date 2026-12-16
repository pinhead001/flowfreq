# Decisions Log And Process Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** proposed 2026-12-16; do not start until the owner approves the spec and answers its open questions.

**Goal:** Move owner decisions into `docs/DECISIONS.md`, add a rule for when a design is written, and bring the roadmap's boxes in line with the code.

**Architecture:** Documentation only, one PR. No file under `flowfreq/` or `tests/` changes except a test that the log parses.

**Tech Stack:** Markdown; pytest for one structural test.

**Spec:** `docs/superpowers/specs/2026-12-16-decisions-log-and-process-design.md`

## Global Constraints

- Must parse on Python 3.11. `make check` (black, isort, mypy, pytest) passes before each PR; `PYTHONSAFEPATH=1 PYTHONUTF8=1`.
- NumPy docstrings, type hints, no `print` in `flowfreq/`, no bare `except`. Do not edit `vendor/`.
- No network in tests outside `requires_network`. Every stored number has a citation with page or table.
- Lint covers `tools/` too. Never push `release/*`; never tag. CHANGELOG.md, Unreleased, in each PR.

## Review Focus

1. Moved, not copied or reworded: every sentence that leaves TODO.md appears in DECISIONS.md with its date, and `git diff --stat` shows TODO.md shrinking (Task 1).
2. A finding is not a decision: nothing a report or a service said is filed as the owner's choice (Task 1).
3. No box is ticked on a filename: each tick names the function and the test that covers the box's own wording (Task 3).

---

### Task 1: seed `docs/DECISIONS.md` (branch `docs/decisions-log`)

- [ ] **Step 1:** list the candidates: `grep -n "owner's decision\|the owner's word\|decided 20\|Decided 20\|the owner chose\|the owner accepted\|the owner left" TODO.md CHANGELOG.md docs/*.md`. Read each in context.
- [ ] **Step 2:** write one entry per decision, newest first:

```markdown
### 2026-12-07 — `linear` is the default weighting space everywhere
Owner. States whose reports are silent average in flow, as StreamStats does; `weighting_space="log"` still
averages logarithms. Lives in: `ungaged.DEFAULT_WEIGHTING_SPACE`, `evaluate_weighted`. Source: TODO.md item 11.
```

- [ ] **Step 3:** remove each moved decision from TODO.md, leaving "(decision: DECISIONS.md, <date>)" where an open item depends on it. Decisions in CHANGELOG.md and other `docs/` files get an entry that points at them; their text stays.
- [ ] **Step 4:** `tests/test_decisions_log.py`: every entry heading has an ISO date, dates are in descending order, and every backticked `module.name` under "Lives in" imports. This is the only code.

### Task 2: the design rule

- [ ] **Step 1:** add the paragraph from the spec to CLAUDE.md under "Agent ops", and one line to `AGENTS.md` that a card cites its design when one exists.
- [ ] **Step 2:** add `docs/superpowers/README.md`: what a design must have (intent, non-goals, acceptance from a published source, review focus), with the 61-line daily-report-sections design as the model.

### Task 3: roadmap boxes

- [ ] **Step 1:** tick section 7's scheduled workflow (`.github/workflows/live.yml`) and section 2's Appendix 8 (`peak_extension.py`), each with the test that covers it.
- [ ] **Step 2:** reword section 5.2's leave-one-out box (per-method functions exist; the per-state comparison is `docs/superpowers/specs/2026-12-16-method-loo-harness-design.md`) and section 2's mixed-population box (the screen exists; the combination is the gaged-completeness design).
- [ ] **Step 3:** for every other open box in sections 1 to 8, grep for the capability and read what is found. Write the result as a table in the PR description: box, done / partly / open, evidence. Change only boxes with evidence.
- [ ] **Step 4:** `make check` (lint and the one test), commit, push, PR.
