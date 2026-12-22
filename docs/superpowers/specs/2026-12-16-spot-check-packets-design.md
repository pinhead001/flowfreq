# Spot-check packets: one sheet per state for a person to check against the report

Proposed 2026-12-16. Approved by the owner 2026-12-22, with the proposed answers to the open questions.

## Intent

`docs/VERIFICATION_PLAN.md` ("What `verified` rests on here") says no person has reviewed any stored equation
set, and TODO.md, Next steps item 10, asks for a person to spot-check the highest-use states. A check today means
opening a state's JSON, its tests and the report PDF side by side. This builds one Markdown sheet per state that
puts the stored numbers next to where the report prints them, so a check is a read down a page with a pen.

Non-goals: a new verification method, any change to a stored number, any network call, marking a state
`verified` or otherwise changing `status`.

## The sheet

`tools/gen_spot_check.py ST [ST ...]` writes `docs/spot_checks/<ST>.md` from `flowfreq/data/regression/<ST>.json`
alone, so it runs offline and a rerun on an unchanged file gives the same bytes.

1. **Header:** the state, each source report's citation, version, DOI, PDF link and the tables named in
   `source_reports[].tables`; the file's `status`; the sheet's generation date and the JSON's git blob hash, so a
   signed sheet names exactly what was checked.
2. **Sampled equations:** for each region, the equations at AEP 0.5, 0.01 and 0.002 (or the nearest stored), one
   row per coefficient: variable code, transform, units, the stored value at full stored precision, the
   applicable range, `sep_log` or `model_error_variance`, and an empty "report prints" and "ok" column. Every
   region appears, since a region is the unit a transcription error would hide in.
3. **One evaluation per region:** the flow at the midpoint of each variable's range (geometric midpoint for a
   log10 variable), at the three AEPs, computed by `regression.equations`. A person with the report and a
   calculator can reproduce it without flowfreq.
4. **Judgment calls:** the file's `notes`, `known_misses`, `region_cautions` and `weighting_cautions`, verbatim.
5. **Sign-off:** name, date, what was checked, what differed.

## Recording a check

A signed sheet is committed as edited. Nothing is written back into the JSON: a `human_checked` field would be a
second status the library must then explain. `docs/spot_checks/README.md` lists each state, the date and the
blob hash checked; `tools/gen_spot_check.py --stale` lists states whose JSON has changed since.

## Approaches

Markdown from the JSON alone (chosen) against a DOCX through flowfreq-report (prints better, but adds
another package to a development tool and a layout nobody has opened in Word) and against pulling the report's
tables from the PDF to fill the "report prints" column (that is the agents' transcription again, which is what
the person is there to check independently).

## Open questions for the owner

- Which states first. Proposed: WA, OR, ID, MT (Wave 1), then by your own use.
- Three AEPs per region, or every stored AEP.
- Whether a signed sheet should change anything a user sees (proposed: no).
