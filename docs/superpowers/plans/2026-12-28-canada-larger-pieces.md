# Plan: the three larger Canadian pieces

Not started. Each is its own design and pull request. Order is by what unblocks what and by how
soon a published number can check the work.

## 1. Provincial regression equations — Newfoundland first

Status 2026-12-28: Newfoundland and Labrador is built (`flowfreq.regression.newfoundland`), steps 1 to 4 below, with
the region caller-supplied. Not done: region polygons, and the comparison with the report's table of regression
estimates at gauged sites (the two worked examples are the acceptance). Next province: Ontario.

Ontario, status 2026-12-28: not built. The current method is MTO's Unified Ontario Flood Method (2016; Sehgal and
Drake, University of Toronto), which the 2026 draft Flooding Hazard guide says supersedes the Modified Index Flood
Method. MTO's Hydrotechnical Design Charts (January 2023, p. 24, from Errata Sheet DMM1997-3) print its
coefficients x, a, b, c with adjusted R2 and standard error for return periods 2, 10, 25, 50 and 100 years in two
regions (Boreal Shield, 43 stations; Mixed Wood Plains, 75), and a range of plus or minus one standard error. The
chart is an image and does not say what a, b and c multiply. The equation and its variables are in Sehgal's thesis,
on a University of Toronto host this environment does not allow. Nothing is transcribed until the form is read from
the source: coefficients without their variables are not an equation. The older methods (Modified Index Flood,
Northern Ontario Hydrology Method) are charts to be read by eye and are superseded; they are not planned.

Why first: the document is downloaded (Newfoundland and Labrador regional flood frequency
analysis, 2014), the equations are few, and the report prints at-site quantiles to check
against. flowfreq already has the schema (`regression/equations.py`, per-state JSON,
`jurisdictions.py`).

1. Design: how a province enters `jurisdictions` (a code space beside the 56 US ones, not mixed
   in), SI inputs (km2, not mi2) and whether the evaluator converts or the JSON carries units.
2. Transcribe the 2014 equations and their regions to `data/regression/NL.json`, status
   `provisional` until spot-checked against the report's worked example.
3. Acceptance: the report's own example and its table of regression estimates at gaged sites.
4. Region lookup: the report's regions are drawn on a map. Either digitized polygons or a
   caller-supplied region; start with caller-supplied.
5. Then, one province per pull request, where an equation set is published and current:
   Ontario (MTO's index flood and the regional methods in the 2026 draft), Alberta, Quebec.
   British Columbia publishes regional curves by hydrologic zone, not equations: a different
   evaluator, later.

Risk: the Newfoundland quantiles are LN3 by a method not yet identified (HEC-SSP 2.0), so the
at-site check there is against their table, not our fit.
Size: design + NL about one session; each later province about one.

## 2. Basin characteristics from Environment Canada's basin polygons

Why second: regression equations at an ungaged site need them, and donor screening
(`donor_similarity`) needs them at gages.

1. Source: the National Hydrometric Network basin polygons (one polygon per station, about
   7,300), on ECCC's servers. Confirm the host and license, and ask for the host to be allowed.
2. `wsc.basin(station)`: polygon, area, centroid; check the area against HYDAT's gross area and
   refuse or flag a disagreement over a few percent.
3. Characteristics that need only the polygon and a public grid: mean elevation and slope
   (Canadian Digital Elevation Model), mean annual precipitation (ClimateNA or ECCC normals),
   lake and wetland fraction (CanVec or the 2020 land cover). One at a time, each checked
   against a table in a provincial report that lists them by station (Newfoundland's does).
4. Ungaged sites are out of scope: Canada has no StreamStats. A caller-supplied polygon is the
   route.

Risk: grid hosts and sizes; geometry dependencies (`shapely`, `rasterio`) are optional extras
today and should stay so. Size: two to three sessions.

## 3. Canadian regional skew

Why last: it is research, not transcription. No Canadian agency publishes a regional skew, and
the federal procedures (NRCan 2023) point to Bulletin 17C's method without supplying one.

1. Design decision for the owner first: is a flowfreq-developed skew something to ship, or
   only a tool the user runs? Recommendation: tool only. A skew flowfreq derives has no
   published source, which is the acceptance rule everything else here follows.
2. If a tool: `skew_study` (B-WLS/B-GLS) already exists. Feed it station skews from
   `statewide`-style runs over Reference Hydrometric Basin Network stations (314, unregulated
   by construction) with long records, by region.
3. Needs: a province run (`statewide` with a HYDAT catalog), pseudo record lengths for censored
   records, and cross-correlation of concurrent peaks, all of which exist for US gages.
4. Check: at boundary basins the result can be compared with the adjacent USGS regional skew
   (Montana, Washington, Idaho, Maine). Agreement there is the only external check available.

Until then a Canadian fit uses station skew, which is what BC's Kootenay report does.
Size: one session for the province run, two or more for the study.

## Smaller items left

- `statewide` by province (needed by 3; small once the catalog adapter exists).
- The crosswalk of boundary gages (designed, not approved).
- Identify HEC-SSP's LN3 method, to reproduce Newfoundland's Table 3-5.
- The seven Ontario stations and five BC low-flow stations that do not reproduce.
