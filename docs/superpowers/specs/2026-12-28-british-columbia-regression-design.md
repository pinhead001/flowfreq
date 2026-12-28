# British Columbia regional regression: the Extreme Flood Project equations

Status: built on the owner's "Alberta and BC next" of 2026-12-28. Written with the build; the
choices marked **lead's choice** were not put to the owner first.

## Intent

A flood estimate at an ungauged British Columbia site from the province's current published
equations, in the shape of the Newfoundland and Ontario modules.

## Source

British Columbia Extreme Flood Project, Bulletin 2020-1-RFFA (2020), section 2.7.5, Tables
2-18, 2-19 and 2-20: `Q = 10**A * Area**B * MAP**C * MedianZ**D`, for eight ecozones and
ecoprovinces (12, 13.1-13.3, 14.1-14.4), three return periods (10, 100, 200 years) and four
durations (1, 3, 5, 10 days): 96 equations, parsed from the PDF's text. Table 2-21 gives a
drainage-area scaling exponent for each of eleven regions.

## Choices

- **The flows are N-day means and the output says so** (lead's choice): a `duration_days`
  column and a `flow_kind` attribute reading "1-day mean peak flow, not an instantaneous
  peak". Nothing converts to an instantaneous peak; the bulletin leaves that to the user.
- **No limits are reported** (lead's choice). The bulletin says confidence limits were not
  developed. Each row carries the equation's mean absolute error in log10 units and its
  station count, as printed.
- No range check: the bulletin prints no ranges for these tables, and its own example
  (1,990 km2) is above the "approximately 10 to 1,000 km2" it gives for another table. Its
  cautions (lakes, glaciers, urban area, regulation; use several methods) go in the notes of
  every result.
- Ecozones 4, 9 and 11 are refused by name: too few stations for the bulletin to fit.
- `scaling_exponent(region)` returns Table 2-21's value. It is not wired into `transpose`.

## Acceptance

The bulletin's worked example (section 3, WSC Kitimat, Ecoprovince 13.2: 1,990 km2, 2,360 mm,
840 m): 1,200, 1,840 and 2,050 m3/s for 10, 100 and 200 years. Reproduced to the printed three
figures. It is the only published check, and covers three of the 96 equations.

## Non-goals

- Table 2-17 (the LP3 mean from area) and a regional standard deviation or skew.
- Instantaneous peaks from daily ones.
- Region polygons, precipitation and elevation lookups.

## Review focus

- One worked example checks three equations; the other 93 rest on the text parse (complete,
  96 distinct keys, four decimals as printed).
- Whether reporting an N-day flow beside the other provinces' instantaneous peaks needs more
  than a label.
