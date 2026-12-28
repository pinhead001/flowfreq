# Alberta: the runoff-supply bound

Status: built on the owner's "Build Alberta runoff supply bound" of 2026-12-28. Written with
the build; the choices marked **lead's choice** were not put to the owner first.

## Intent

Alberta has no regional regression equations to build. Give the one calculation Alberta
Transportation's guidelines do prescribe for an ungauged basin, labelled for what it is.

## Source

- Alberta Transportation, Hydrotechnical Design Guidelines for Stream Crossings (2006), p. 6:
  `q = d / (3.6 Tp)`, `Qp = q * DA`; four printed examples; not applicable above 3,000 km2,
  seldom governs above 100 km2.
- Alberta Transportation, Development of Runoff Depth Map for Alberta (2006): `Tp` = 20 hours
  with the map's rainfall depths; 35 mm at 40 hours where snowmelt governs; the large-basin
  adjustment `dA = d25 (1 - 0.0033 (A - 25)^0.517)` for rainfall depths.

## Choices

- **Its own module, `flowfreq.alberta`, not under `regression`** (lead's choice): it is not a
  regression. Every result carries `kind`: "upper bound on peak flow from runoff supply; not a
  T-year flood". No AEP or return period appears anywhere in it.
- The runoff depth is the caller's to read from the map. The map is an image and is not
  stored or digitized.
- **A basin over several map regions takes the area-weighted mean unit discharge** (lead's
  choice). The guidelines say a composite value is required and give no rule.
- The large-basin adjustment is a separate function the caller applies to a depth. It is not
  applied automatically: the guidelines' own examples do not apply it.
- Above 3,000 km2 is refused unless `allow_extrapolation=True`; above 100 km2 a note says the
  bound will seldom govern.

## Acceptance

The guidelines' four printed unit discharges (0.25, 0.55, 0.83, 1.1 m3/s per km2), to the two
figures printed. The adjustment has no printed example; its test is the formula evaluated by
hand at one area.

## Non-goals

- The other two checks of the guidelines (channel capacity, historic high water).
- A design hydrograph from `d` and `Tp`; routing through lakes.
- Any link to `ungaged`, `gage_weighting` or `transpose`, which take AEP-indexed flows.

## Review focus

- The area-weighted composite, which is the lead's reading.
- Whether an unlabelled bound could be mistaken for a flood quantile downstream.
