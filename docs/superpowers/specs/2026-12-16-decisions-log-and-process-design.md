# A decisions log, a rule for when to write a design, and the roadmap's stale boxes

Proposed 2026-12-16. Approved by the owner 2026-12-22, with the proposed answers to the open questions. Documentation only: no code under `flowfreq/` changes.

## Intent

Three small things about how the work is recorded.

1. **Owner decisions are scattered.** TODO.md says "the owner's decision, <date>" or "decided <date>" about two
   dozen times, and CHANGELOG.md, the state JSON `notes` and several `docs/` files repeat others. A session that
   needs to know whether something was decided reads all of TODO.md (1,664 lines) to find out, and a decision
   leaves TODO.md when its item is done.
2. **Designs are written only for the largest features.** Since late September `main` has 15 `fix/` merges to 14
   `feat/`, many titled "Fixes from the review of #...". `docs/superpowers/` holds three designs. A page of
   intent, non-goals and review focus before a mid-size feature is cheaper than a review round after it.
3. **The roadmap has boxes open for work that is done.** Found 2026-12-16: section 7's scheduled live workflow
   (`.github/workflows/live.yml` runs Mondays) and section 2's Appendix 8 record extension (`peak_extension.py`).
   Section 5.2's leave-one-out and section 2's mixed-population box are partly done.

## Decisions log

`docs/DECISIONS.md`: one entry per decision, newest first, each three lines at most: the date, who decided, the
decision in one sentence, and where it lives in code or data (`ungaged.DEFAULT_WEIGHTING_SPACE`, `MD.json`
`region_cautions`). An entry that reverses an earlier one names it. It is seeded by moving, not copying, every
dated decision out of TODO.md; TODO.md keeps a pointer where the decision affects an open item. The state JSON
`notes` stay as they are, since they travel with the data.

A decision is something the owner chose where the sources allowed more than one answer. A finding (what a report
says, what a service returned) is not one and stays where it is.

## When to write a design

One paragraph in CLAUDE.md, under Agent ops: write a design in `docs/superpowers/specs/` before the first test
when a change adds a public function, stores numbers from a new source, or changes a
default. A fix, a single-function refactor and a data correction with a citation need none. The design may be
twenty lines; what it must have is intent, non-goals, acceptance from a published source, and review focus.

## Roadmap boxes

Tick the two that are done, with the module named, and reword the two that are partly done to say what is left.
Check every other open box of sections 1 to 8 against the code the same way and list what was found; do not tick
a box on the strength of a filename.

## Open questions for the owner

- Whether DECISIONS.md also takes decisions recorded only in CHANGELOG.md and `docs/VERIFICATION_PLAN.md`
  (proposed: yes, by pointer, without moving their text).
- Whether the design rule is a rule or a default the lead may waive in the PR description (proposed: the latter).
