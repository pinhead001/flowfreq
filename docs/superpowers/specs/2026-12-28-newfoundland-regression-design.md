# Newfoundland and Labrador regional regression equations

Status: built on the owner's "yes, start Newfoundland" of 2026-12-28. Written with the build;
the choices marked **lead's choice** were not put to the owner first and are open to reversal.

## Intent

Give a flood estimate at an ungauged site in Newfoundland and Labrador from the province's own
equations, the way `flowfreq.regression` does for a US state: the first Canadian regression
set, and the pattern for the next province.

## Source

AMEC, Regional Flood Frequency Analysis for Newfoundland and Labrador, 2014 Update, Users'
Guide (Government of Newfoundland and Labrador, December 2014). Seventy equations: five regions
(NW, NE, SW, SE, Labrador) by seven return periods (2 to 200 years) by one or two parameters.
The guide prints the coefficients twice (Tables 3-2 and 3-3, and Tables 3-4 to 3-13). Both
printings were parsed from the PDF text and agree at every value.

## Choices

- **A library of its own, in the published units** (lead's choice):
  `data/regression/canada/NL.json` holds c, exponents, SMR and SEE as printed, in m3/s and km2.
  The US schema assumes cfs, StreamStats codes and a standard error of prediction; converting
  the coefficients would make them unrecognizable against the report. The result carries cfs
  beside m3/s.
- **The region is the caller's to give** (lead's choice). The guide's regions are a map. No
  polygons yet.
- **LAF and LSF are inputs.** Estimating them is the guide's Appendix A (GIS work).
- **Limits are the guide's**: plus or minus 1.96 SEE in log10 units, each equation's own SEE.
  A standard error of estimate is not a standard error of prediction; the docstring says the
  limits are narrower than a prediction interval.
- **Labrador defaults to the one-parameter equations** (lead's choice), because the guide
  recommends them there (section 4.1). `parameters="two"` overrides.
- **Outside Table 4-1's range is refused** unless `allow_extrapolation=True`, as the US
  evaluator does. Between the extreme and the second extreme is a note, which is the
  distinction the guide's examples draw.
- A LAF of zero becomes 50, as the guide directs.

## Acceptance

The guide's worked examples (section 4.4):

- Example 1, NE, DA 49.9 km2, LAF 222: Q20 = 23.2 m3/s, limits 41.1 and 13.2; at the gauge
  (59.8 km2, LAF 128) 31.6; adjusted station estimate 19.7. All reproduced.
- Example 2, SW, DA 83.9 km2, LSF 1.32: Q100 = 653.9 (two-parameter) and 163.5
  (one-parameter). Reproduced.
- Example 2's printed limits (288.7 and 92.6) are **not** reproduced, by decision. The guide
  reaches them with an offset of 0.247, which is Example 1's (1.96 x 0.126). The equation's own
  SEE is 0.382, giving 916 and 29 m3/s. The test records both.

## Non-goals

- No entry in `jurisdictions.py`, `ungaged.assemble` or the CLI. Those are keyed by US state
  and StreamStats; a province joins them when there is a second province to shape the interface.
- No regional flood index method (the guide's alternative).
- No check of the station-adjustment conditions (years of record, area ratio).
- The 1999 equations, which the 2014 set replaces.

## Review focus

- Refusing to reproduce Example 2's printed limits.
- Labrador's default.
- Whether the next province should share this module's shape or force a common schema now.
