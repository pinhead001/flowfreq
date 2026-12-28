# Ontario regional regression: the Unified Ontario Flood Method

Status: built on the owner's "build the crosswalk, then Ontario" of 2026-12-28. Written with the
build; the choices marked **lead's choice** were not put to the owner first.

## Intent

A flood estimate at an ungauged Ontario site from the province's current method, in the shape
`regression.newfoundland` set.

## Which method (lead's choice)

Ontario has several. The 2026 draft Flooding Hazard technical guide (section 1.11.1) says the
Ministry of Transportation's Unified Ontario Flood Method (UOFM, 2016) supersedes MTO's Modified
Index Flood Method, and treats the 1985-86 regional studies as dated and for checking only.
UOFM is also the only one that is equations: the Modified Index Flood and Northern Ontario
Hydrology methods are charts. So UOFM is built and the others are not.

## Source

- Sehgal, K., 2016, A Unified Ontario Flood Method (M.A.Sc. thesis, University of Toronto):
  Equation 33, Tables 8 to 12.
- MTO Hydrotechnical Design Charts, January 2023, p. 24 (Errata Sheet DMM1997-3, 31 March
  2016): the same coefficient table, as an image. Read by eye, it agrees with the thesis text at
  every value. The chart alone does not say what the coefficients multiply; the thesis does.

`Q = 10**x * A**a * LI**b * P**c`, with `LI = 1 + WA / A`. Two regions (Boreal Shield, 43
stations; Mixed Wood Plains, 75), five return periods (2, 10, 25, 50, 100 years).

## Choices

- Same shape as Newfoundland: `data/regression/canada/ON.json` as printed, `estimate()`
  returning m3/s with cfs beside, the region given by the caller (the ecozone map).
- **The range is the method's, one standard error either side** (lead's choice), in columns
  named `lower_cms` and `upper_cms`, not `lower_95_cms`. Newfoundland's guide uses 1.96 standard
  errors; each module reports what its source prescribes and names it for what it is.
- The caller gives lake and wetland area, not the index, because that is what the method's
  steps have the user measure.
- Outside the calibration stations' ranges (thesis Table 9) is refused unless
  `allow_extrapolation=True`. The ranges are of A, WA and P, as the table gives them.

## Acceptance

Thesis Tables 11 and 12: eight verification stations, five return periods, estimate and both
limits. All reproduce: estimates within 0.6 percent plus the printed rounding, limits within 1
percent plus rounding (the thesis applies rounded percentages to rounded estimates). The worked
example of section 4.2 (02AE001: 56, 94, 113, 127, 139 m3/s) reproduces to the unit.

## Non-goals

- Mean annual precipitation is the caller's to read from the method's isohyetal map; the map
  is not digitized.
- No Hudson Plains equations exist.
- The superseded MTO methods, and the 1985-86 regional studies.
- A shared schema for the two provincial modules. Two cases already differ in variables and
  in what the range means; a third should show what a common shape must carry.

## Review focus

- The choice of UOFM over the regional studies the draft guide lists for checking.
- Reporting a one-standard-error range beside Newfoundland's 1.96.
