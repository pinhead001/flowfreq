# Checking stored equations by hand

Every stored set was transcribed and checked by agents (`docs/VERIFICATION_PLAN.md`, "What `verified` rests on
here"). These sheets are for a person to check them against the reports.

1. Open the state's sheet and the report's PDF, linked at its top.
2. Fill in **Report prints**, tick **OK**, and do one worked value per region by hand.
3. Fill in the sign-off, commit the sheet, and update the table below.

A sheet samples AEPs 0.5, 0.01 and 0.002 in every region. It changes nothing in the library: a wrong number is
corrected in the state's JSON, with its test. `python tools/gen_spot_check.py ST` writes another state's sheet
and will not replace one with marks on it; `--stale` lists sheets whose JSON has changed since.

| State | Signed by | Date | JSON blob checked |
|---|---|---|---|
| WA | not yet | | |
| OR | not yet | | |
| ID | not yet | | |
| MT | not yet | | |
