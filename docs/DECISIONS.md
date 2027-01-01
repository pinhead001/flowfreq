# Decisions

What the owner chose where the sources allowed more than one answer, newest first. A finding (what a report
says, what a service returned) is not a decision and stays where it is. Text moved here from TODO.md on
2026-12-22; a decision recorded in another file is entered here by pointer and its text stays there. An entry
that reverses an earlier one names it.

### 2027-01-01 — Future flow comes from simulated daily flows, not from the regional equations
Owner, asked whether to build the regression route (projected precipitation in BC's equations) after it failed
to track the UW/OSU Columbia simulations: no. Asked whether flowfreq should read simulated daily flows and report
the change in fitted quantiles with the spread across models: yes. Lead's choices, open to reversal: Bulletin 17C
with the station skew on each period; each AEP keeps its own ratio; the archive is not shipped or fetched.
Lives in: `docs/superpowers/specs/2026-12-31-future-flow-from-climate-grids-design.md`.

### 2026-12-29 — BC's region is the basin's dominant ecoprovince
Owner: "BC region from a point, then check the reference network". Lead's choices, open to reversal: the region is
read from the whole basin, not one point, because that is the bulletin's rule and a point gets the Nass wrong;
ecozone 12's ecoprovinces are added together; the ecoprovince layer is downloaded by the caller, not shipped; a
basin whose dominant ecoprovince has no equations is refused. Lives in: `docs/CANADA_BASIN_CHARACTERISTICS.md`.

### 2026-12-29 — BC's equations run from a station number
Owner: "Yes" to building a precipitation function and the station-number route. Precipitation is ClimateNA's
1961-1990 normal (AdaptWest, 1 km), the period that reproduces the bulletin; the caller downloads the grid and
gives its path. Lead's choices, open to reversal: the region stays the caller's; no default precipitation path.
Lives in: `docs/CANADA_BASIN_CHARACTERISTICS.md`.

### 2026-12-29 — Median elevation for BC is built; Ontario's lake and wetland area stays the caller's
Owner: "look for Ontario's own land cover and then move to elevation for bc". Ontario's Land Cover Compilation does
not reproduce the thesis's areas either, so nothing is wired there. `wsc_basins.elevation` (MRDEM-30) reproduces
BC's five printed median elevations within 1.1 percent and is built. Lead's choices, open to reversal: not yet
wired into `regression.british_columbia` (precipitation is still missing); basins over 25 million cells are read
coarser. Lives in: `docs/CANADA_BASIN_CHARACTERISTICS.md`.

### 2026-12-29 — `rasterio` is an optional extra; a national grid does not feed Ontario's equation
Owner: approved `rasterio` as the `basins` extra, and lake and water area first, checked against Ontario's station
table. The check failed (2 to 163 percent change in the 100-year flood at the eight stations), so by the plan's
rule the grid's value is not wired to `regression.ontario`. Lead's choice, open to reversal: keep
`wsc_basins.class_areas` as a reader with no provincial use yet.
Lives in: `docs/CANADA_BASIN_CHARACTERISTICS.md`.

### 2026-12-28 — A Canadian regional skew is a tool, not a shipped value
Owner: "4 tool only". flowfreq ships no regional skew it derived: there is no published source to check one
against. `skew_study.station_table`, `peak_correlations` and `fit_from_table` let a user run a study; nothing
writes the result into the regional skew table, and Canadian fits keep the station skew unless the caller gives
one. A trial on BC's reference network is in `docs/CANADA_PROVINCE_RUN.md`, labelled as a trial.
Lives in: `docs/superpowers/specs/2026-12-28-province-command-and-skew-tool-design.md`.

### 2026-12-28 — Canada work is closed out: province runs, basin polygons, one door to the equations
Owner: "Leave thesis unbuilt, finish up all Canada work and consolidate into next pr". Built: `statewide.run_province`
(station skew, HYDAT-regulated stations refused), `wsc_basins` (ECCC's polygons, refused where the area is over
5 percent from HYDAT's), `regression.canada.estimate`. Lead's choices, open to reversal: the 5 percent tolerance;
no grid characteristics; no regional skew. What stays open is in the plan under "Left open".
Lives in: `docs/superpowers/specs/2026-12-28-canada-province-run-and-basins-design.md`.

### 2026-12-28 — The southwest Alberta thesis is not built (owner agreed)
Owner: "investigate thesis", and allowed its host. Lead's finding, open to reversal: Xu (1999) is not a basis for
equations here. Its linear equations can give negative floods (its own example does), its regions hold 9 to 16
stations, parts of the scan are unreadable, and the province has not adopted it. Yukon's 2023 report was not obtained:
yukon.ca refuses automated clients, and the lead did not work around that. Lives in: the plan,
`regression.canada.coverage()`.

### 2026-12-28 — Alberta's runoff-supply bound is built
Owner: "Build Alberta runoff supply bound and investigate thesis". Built as `flowfreq.alberta`, outside `regression`,
because it is not a regression and not a T-year flood; its output says so. The lead chose: the runoff depth is the
caller's to read from the map; a basin over several map regions takes the area-weighted mean unit discharge (the
guidelines ask for a composite without giving the rule); above 3,000 km2 is refused unless allowed. Lives in:
`flowfreq/alberta.py`, `docs/superpowers/specs/2026-12-28-alberta-runoff-supply-design.md`.

### 2026-12-28 — New Brunswick is built; the other provinces and territories are recorded as found
Owner: "Then Sask, Quebec and border provinces, and finish up with remaining provinces and territories". New
Brunswick's 2011 equations are built. For the rest the lead built nothing where no published equations were found
(Saskatchewan, Quebec, Nova Scotia, Prince Edward Island, Northwest Territories, Nunavut) and did not substitute old
or academic sets; Manitoba's and Yukon's border basins are already covered by two binational USGS studies in the
library. `regression.canada.coverage()` records each jurisdiction, with "none" meaning none found on the date. Lives
in: `flowfreq/regression/new_brunswick.py`, `flowfreq/regression/canada.py`, the plan.

### 2026-12-28 — British Columbia's equations are built; Alberta has none to build
Owner: "Alberta and BC next". BC: the Extreme Flood Project's 2020 equations, as printed, with two things the lead
chose and the output states: the flows are N-day means, not instantaneous peaks, and no limits are reported because
the source gives none. Alberta: no province-wide regression equations were found, so nothing was built; the lead did
not substitute Alberta Transportation's runoff-supply bound without asking, since it is not a T-year flood. Open for
the owner: build that bound or leave Alberta. Lives in: `flowfreq/regression/british_columbia.py`,
`docs/superpowers/specs/2026-12-28-british-columbia-regression-design.md`, the plan.

### 2026-12-28 — Kootenai is listed, on its daily flows
Owner: "yes" to listing Kootenai River at Porthill, asked as either relaxing the 90 percent peak rule or checking it
on daily flows. The lead took the second, because it leaves the peak rule as approved: a pair both agencies name
whose peaks fall short is listed where at least 365 shared days of daily flow agree at the same rate (3,010 of 3,014
here), and its `basis` column says `daily`. The 365-day figure is the lead's. Reverses "Kootenai is left out" in the
crosswalk entry below.

### 2026-12-28 — Ontario's regression method is the Unified Ontario Flood Method
Owner: "then Ontario". The lead chose the method, open to reversal: MTO's Unified Ontario Flood Method (2016), because
Ontario's 2026 draft guide names it as superseding MTO's earlier methods, and because it is equations, where the
earlier ones are charts. Its range is reported as the method gives it, one standard error either side, not relabelled
as a confidence limit. The owner allowed `utoronto.scholaris.ca` so the thesis that defines the equation could be
read. Lives in: `flowfreq/regression/ontario.py`, `docs/superpowers/specs/2026-12-28-ontario-regression-design.md`.

### 2026-12-28 — The crosswalk is built with ten pairs; Kootenai is left out
Owner: "build the crosswalk, then Ontario". Ten boundary pairs are listed, each with both agencies' names and its
counts. Kootenai River at Porthill is not listed: the approved rule (90 percent of shared-date peaks within 0.5
percent) gives 8 of 10. Listing it needs the owner to relax the rule or accept daily maxima as the check; the lead
did neither. Lives in: `flowfreq/crosswalk.py`, `flowfreq/data/usgs_wsc_crosswalk.csv`,
`tests/fixtures/crosswalk/rejected_candidates.csv`.

### 2026-12-28 — Regulated Canadian stations are refused; the crosswalk is approved; Newfoundland first
Owner, three answers. (1) A station HYDAT flags regulated is refused by default (`allow_regulated=True` to fit
it); this confirms the lead's choice in the entry below. (2) The USGS-WSC crosswalk design is approved: a pair is
listed only when both agencies name the same site, the records are shown side by side with no merging, and the ten
USGS numbers written from memory are verified first. Lives in:
`docs/superpowers/specs/2026-12-28-usgs-wsc-crosswalk-design.md`. (3) Provincial regression equations start with
Newfoundland and Labrador's 2014 set. Built as `flowfreq.regression.newfoundland`, with the lead's choices open to
reversal: a library of its own beside the US state libraries, in the published units; the region is the caller's to
give; the limits are the guide's (1.96 standard errors of estimate); Labrador defaults to the one-parameter
equations, as the guide recommends. Lives in: `docs/superpowers/specs/2026-12-28-newfoundland-regression-design.md`.

### 2026-12-28 — A WSC station number works where a USGS number does; GEV is built
Owner: "go" on routing, ice, water-year peaks, regulation, GEV and real-time; the crosswalk is excluded for now.
The lead chose, without asking first, and each is open to reversal: a class of its own (`wsc.WSCGage`, with
`open_gage` routing) in place of a switching `USGSgage`; a station HYDAT flags regulated is refused unless
`allow_regulated=True`; GEV by maximum likelihood by default, because that reproduces the New Brunswick table
(Caissie and others, 2021) and L-moments does not; `compare_distributions` gives a blank column, not an error,
where a distribution has no solution. Real-time data was investigated and not built: the public service holds 30
days. This entry ends "GEV waits" in the entry below. Lives in: `flowfreq/wsc.py`,
`docs/superpowers/specs/2026-12-28-wsc-gage-design.md`; the plan for regression equations, basin characteristics
and regional skew is `docs/superpowers/plans/2026-12-28-canada-larger-pieces.md`.

### 2026-12-28 — Canadian daily flows come from the same service as the peaks
Owner. The design is approved with its proposed answers: a module of its own (`daily_sources`), HYDAT's symbol kept
in `source_symbol` by default, partial-day values kept as published, and low flow and flow duration against BC's
Kootenay tables as the first published check of a daily tool. Routing a WSC number through `USGSgage` and the CLI,
and adapting the tools (year type, ice), are later changes. Lives in: `flowfreq.daily_sources.HydatGeometDailyBackend`,
`docs/superpowers/specs/2026-12-28-hydat-daily-backend-design.md`.

### 2026-12-28 — A three-parameter lognormal fit sits beside Bulletin 17C; GEV waits
Owner. The design is approved with these answers: names as proposed; a record with low outliers or a historical
period is fitted on its measured peaks with a warning, not refused; GEV waits for a published Canadian table to
check it against; Gumbel and the two-parameter lognormal are left out. Built with two departures from the design,
both the lead's and open to reversal: at negative skew the fit follows CFA and Ontario's published table (an upper
bound, logged) where the design said refuse, and `compare_distributions` lives in `alt_distributions` and takes the
caller's Bulletin 17C result so that the skew choice stays with the caller. Lives in: `flowfreq.alt_distributions`,
`docs/superpowers/specs/2026-12-28-ln3-gev-comparison-design.md`.

### 2026-12-28 — Canadian peaks come straight from Environment Canada; the `hydat-geomet` design is approved
Owner. Not through RivRetrieve, whose Canadian provider holds daily means only and needs Python 3.13. Decided:
daily maxima fill missing years only on request (code 1); St. Mary and Milk, then Red and Souris, then the upper
Columbia, come first in the crosswalk design; no bulk HYDAT file yet. The year stays HYDAT's calendar year in `water_year`, and a
`year_basis` column says so (`attrs` do not survive the CSV cache); rebuilding October-September peaks is left to the
crosswalk design as an option. Ice-affected peaks keep their published value and no NWIS code, and a `source_symbol`
column carries HYDAT's symbol so they can be told from open-water peaks. Lives in:
`flowfreq.peak_sources.HydatGeometBackend`, `docs/superpowers/specs/2026-12-28-hydat-geomet-backend-design.md`.

### 2026-12-28 — The recorded-floods check runs through today
Owner. Each catalog gage's largest peak is added to WSP 1887's table, which stops in 1974, and rebuilt about once a
year. Lives in: `flowfreq.record_floods.load_floods`, `tools/build_record_maxima.py`. Source:
`docs/superpowers/specs/2026-12-28-record-floods-current-design.md`.

### 2026-12-24 — Check estimates against recorded floods, not envelope curves
Owner. WSP 1887 prints no curve coefficients, so its Table 1 is used by distance and drainage area. Lives in:
`flowfreq.record_floods.check`. Source: `docs/superpowers/specs/2026-12-24-record-flood-check-design.md`.

### 2026-12-22 — The designs of 2026-12-16 are approved and built in a set order
Owner. Decisions log, publication watch, leave-one-out comparison and then statewide 17C, spot-check sheets,
hydrograph export. The designs' open questions were not answered one by one: each build takes the design's own
proposed answer and says so. Lives in: `docs/superpowers/specs/`.

### 2026-12-19 — Reports leave flowfreq, removed outright
Owner. Reporting, the chat server and `HydroReport` moved to flowfreq-report with no compatibility layer. Source:
CHANGELOG.md, Unreleased; commit 7a27f55.

### 2026-12-16 — The publication watch extends the weekly live workflow; the hydrograph export is a table
Owner. Not a scheduled Claude session, and no HDF5 in flowfreq. Lives in: `.github/workflows/live.yml`,
`docs/superpowers/specs/2026-12-16-design-hydrograph-export-design.md`.

### 2026-12-07 — Averaging in flow is the default for a basin in several regions
Owner. States whose reports are silent average in flow by drainage area, as StreamStats does (SIR 2013-5086,
p. 34); their files set nothing. `weighting_space="log"` still averages the logarithms. Lives in:
`flowfreq.ungaged.DEFAULT_WEIGHTING_SPACE`. Source: CHANGELOG.md.

### 2026-12-07 — Montana's channel-width sets are never weighted across methods
Owner. NW-BF with NWF-AC is refused, and the refusal names the same-method pairs. Lives in: `method_groups` in
`flowfreq/data/regression/MT.json`.

### 2026-12-07 — A basin over a rural set's impervious limit stays refused, and the refusal names the urban sets
Owner. GA, NC, SC, MS and TN; the urban set is chosen with `region=`. Alabama's rural sets have no such limit.
Lives in: `flowfreq.ungaged`.

### 2026-11-25 — Lyne-Hollick baseflow does not reflect the ends of the record
Owner. Ladson and others' BFI.R reflects 30 days; the difference matters only on a record of a year or two.
Lives in: `flowfreq.regime.separate_baseflow`.

### 2026-11-24 — `ih_smoothed_minima_log_wy` restarts the blocks each October 1
Owner. As the USGS BFI program does. Lives in: `flowfreq.regime.separate_baseflow`.

### 2026-11-24 — N-day low-flow windows stay inside each year
Owner. Lives in: `flowfreq.lowflow`.

### 2026-11-24 — Bulletin 17B leaves years under an infinite perception threshold out of H
Owner. A gap with no row is counted. Lives in: `flowfreq.bulletin17b.bulletin17b_kwargs`.

### 2026-11-24 — SIR 2014-5030's other urban equations are stored as `Urban 2014`, used only when named
Owner. GA, NC and SC, to the report's own drainage areas; a basin in two of its regions is not averaged.
Lives in: `flowfreq/data/regression/GA.json`, `flowfreq/data/regression/NC.json`,
`flowfreq/data/regression/SC.json`. Source: `docs/VERIFICATION_PLAN.md`.

### 2026-11-23 — SIR 2025-5104 is stored in GA, NC and SC as well, used only with `region="Urban 2026"`
Owner. That it may be used there is this decision, not the report's statement. Source:
`docs/VERIFICATION_PLAN.md`.

### 2026-11-23 — Texas's `Statewide OmegaEM` set stays out of the order
Owner. SIR 2009-5087 is used only with `region=`. Lives in: `flowfreq/data/regression/TX.json`.

### 2026-11-23 — `ih_smoothed_minima_log` is an option; the default baseflow method is unchanged
Owner. Lives in: `flowfreq.regime.separate_baseflow`.

### 2026-11-17 — Alabama's and Mississippi's derived covariance is accepted
Owner. It is derived, not printed. Lives in: `tools/build_urban_2026.py`.

### 2026-11-08 — The region choices of #340 and the method-choice orders are confirmed
Owner. Lives in: `flowfreq.ungaged`.

### 2026-11-06 — Delaware's Coastal Plain takes Table 8's model error variance, not Table 6's
Owner; the date is that of the entry in `docs/VERIFICATION_PLAN.md`. Lives in: `flowfreq/data/regression/DE.json`.

### 2026-11-05 — `allow_extrapolation` stays allowed everywhere
Owner; the date is that of the check that raised it, and no date was recorded for the choice. It includes GA, NC
and SC above 10 percent impervious, and Maryland's Piedmont urban set below its limit. The estimate is marked
and says why. Lives in: `flowfreq.regression.equations.evaluate`. Source: `docs/VERIFICATION_PLAN.md`.

### 2026-10-31 — Issue #36 (future flow) is closed
Owner. Reverses 2026-10-11, which kept it open for per-site state tools. Source: `docs/FUTURE_FLOW_GUIDANCE.md`.

### 2026-10-31 — The stationarity figure is on request
Owner. `run_ffa(stationarity_figure=True)`. Lives in: `flowfreq.workflow.run_ffa`. Source:
`docs/MASTER_ROADMAP.md`.

### 2026-10-30 — Where sets overlap, `region=` stays explicit, with no per-state default
Owner (#209). Lives in: `flowfreq.ungaged.estimate_at_site`, `tools/nationwide_smoke_points.csv`.

### 2026-10-11 — Issue #36 (future flow) stays open
Owner. Reversed 2026-10-31.
