# Plan: the three larger Canadian pieces

Status 2026-12-28, closing: piece 1 is done for every jurisdiction with published equations that could be read.
Piece 2 is done as far as the polygon, its area and its centroid (`flowfreq.wsc_basins`); grid characteristics are
not built. Piece 3 is not started and waits on the owner; its input, a province-wide run, is built
(`statewide.run_province`). What is left is listed under "Left open" at the end.

## 1. Provincial regression equations — Newfoundland first

Status 2026-12-28: Newfoundland and Labrador is built (`flowfreq.regression.newfoundland`), steps 1 to 4 below, with
the region caller-supplied. Not done: region polygons, and the comparison with the report's table of regression
estimates at gauged sites (the two worked examples are the acceptance). Next province: Ontario.

Ontario, status 2026-12-28: built (`flowfreq.regression.ontario`). The current method is MTO's Unified Ontario
Flood Method (2016; Sehgal, University of Toronto), which the 2026 draft Flooding Hazard guide says supersedes the
Modified Index Flood Method. MTO's Design Charts print only its coefficients, as an image; the equation and its
variables came from the thesis. All eight verification stations of the thesis reproduce. The older methods
(Modified Index Flood, Northern Ontario Hydrology Method) are charts read by eye and are superseded; they are not
planned. 
British Columbia, status 2026-12-28: built (`flowfreq.regression.british_columbia`). The plan's note that BC
publishes only zone curves was wrong: the Extreme Flood Project's Bulletin 2020-1-RFFA has equations by ecozone
and ecoprovince for the 10-, 100- and 200-year floods. They are N-day mean flows, not instantaneous peaks, and
carry no limits; the module says both. The bulletin's Kitimat example reproduces.

Alberta, status 2026-12-28: no province-wide regression equations were found, so none are built. Alberta
Transportation's guidelines (2006) do not use return-period floods: they set design flow from channel capacity,
historic high water, and a runoff-supply bound. That bound is built (`flowfreq.alberta.runoff_supply_bound`), with
the runoff depth given by the caller from the department's map. It is an upper bound, not a T-year flood. Alberta's
flood hazard studies fit each river on its own. The 1999 University of Calgary thesis for the southwest (Xu) was read
and is not built. It fits 65 stations in five regions of 9 to 16. Its final equations are mostly linear with large
negative intercepts, so they can give a negative flood: its own test gives -12.6 m3/s for the Castle River from one
region's equation. It prints the same R2 (0.88) for all five mean-flood equations, its scanned text leaves the
prairie region's exponents unreadable, and it covers only the mean annual flood and the 100-year flood. The
province has not adopted it.

New Brunswick, status 2026-12-28: built (`flowfreq.regression.new_brunswick`), from Aucoin and others (2011). Daily
mean floods, no limits. The area-only equations refit to the printed digits from the report's own station tables.

The rest, status 2026-12-28 (`flowfreq.regression.canada.coverage()` holds this as a table):
- Quebec: no fixed equations. The province's 2025 guide has each study do its own regional analysis.
- Saskatchewan, Nova Scotia, Prince Edward Island, Northwest Territories, Nunavut: none found. Saskatchewan's 1974
  and 1986 provincial reports are cited in the literature but were not found online.
- Manitoba: none province-wide. Its corner of the Lake of the Woods-Rainy River basin is in USGS SIR 2019-5012,
  already in the library under Minnesota (region B1).
- Yukon: basins draining to Alaska are in USGS SIR 2016-5024, already in the library under Alaska. Yukon's own 2023
  equations (Northwest Hydraulic Consultants) are on yukon.ca, which is now allowed but answers automated requests
  with a browser check. The owner can download the report by hand into `downloads/canada_ffa/`.

Next: a common shape for the three provincial modules, which now differ in variables, in return
periods, in what the flow is (instantaneous or N-day) and in what range, if any, they report.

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

## Left open

Superseded 2026-12-28 by `2026-12-28-canada-remaining.md`, which plans these. Since then: the
`statewide --province` command and the skew tool are built, and the owner decided the skew is tool only.


- Yukon's 2023 equations: yukon.ca refuses automated clients. Needs the report downloaded by hand.
- Basin characteristics from national grids (elevation, precipitation, land cover): needs a raster dependency and
  hosts for the grids. Until then the provincial equations take those values from the caller.
- Canadian regional skew: the owner's decision whether to ship one or only the tool (recommendation: tool only).
- Region polygons for Newfoundland, Ontario and British Columbia: the caller names the region.
- Not reproduced, cause not found (each a strict xfail): seven Ontario lognormal stations, four BC low-flow
  stations, and Newfoundland's Table 3-5 lognormal method.
- Two EGBC guidelines that could not be downloaded.
- A `flowfreq statewide --province` command.
