# Province-wide runs, basin polygons and one door to the provincial equations

Status: built with this design; owner's instruction "finish up all Canada work" (2026-12-28). Open to reversal.

## Intent

Three pieces the Canada plan left: Bulletin 17C over every HYDAT station of a province, a station's drainage
polygon, and one way to reach the four provincial equation modules.

- `statewide.run_province(province, ...)`: `run_state`'s counterpart. Stations from `wsc.load_stations()`, peaks
  from the caller, a cache directory or `hydat-geomet`. A station HYDAT flags regulated is a refused row unless
  allowed for the run or for that station. Station skew only, since no Canadian regional skew is published; a
  caller's regional skew goes through `overrides`.
- `wsc_basins.basin(station, directory, fetch=False)`: the polygon from ECCC's National Hydrometric Network Basin
  Polygons, its area on the ellipsoid, its centroid, and HYDAT's gross area beside it. A difference over 5 percent
  is refused unless allowed. The archives (4 to 340 MB) are not shipped.
- `regression.canada.estimate(code, **inputs)`: dispatches to the province's own `estimate` and returns its table
  unchanged. A jurisdiction with no equations raises with what `coverage()` records.

## Non-goals

- Basin characteristics from grids (elevation, precipitation, land cover). They need national rasters and a raster
  dependency. The provincial modules still take those values from the caller.
- Delineating an ungaged site. Canada has no StreamStats.
- A Canadian regional skew. `run_province` gives the station skews a study would start from; the study is the
  owner's call (plan, piece 3).
- A common result schema for the provinces. Their sources differ in what the flow is and what limits it carries;
  the dispatcher does not hide that.
- A `flowfreq statewide --province` command. The function first.

## Acceptance

- Basin areas: ECCC prints `Area_km2` for each polygon. All 166 polygons of major drainage area 11 reproduce it
  within 0.05 percent; five are the test fixture. Against HYDAT's gross area all 166 are within 1.3 percent.
- `run_province`: rows and reasons on the crosswalk fixture's two Alberta stations (both regulated in HYDAT);
  the fits are `run_ffa`'s, already checked elsewhere.
- Dispatcher: equal to the provincial module's own result.

## Review focus

- `run_province` does not pass `site_no` to `run_ffa`: that screen is for USGS numbers. HYDAT's flag is applied
  before the fit, so nothing is unscreened.
- `read_basins` parses one line per station and relies on ECCC's one-feature-per-line layout.
- `_download` holds an archive in memory before writing it (340 MB at most).

## Addendum 2026-12-29: `class_areas`

Intent: the area of each class of a categorical grid inside a basin, by share of the polygon's area. Non-goal:
feeding a provincial equation. Acceptance: arithmetic on grids written in the test; the published check against
Ontario's eight stations failed and is recorded in `docs/CANADA_BASIN_CHARACTERISTICS.md`. Review focus: shares of
the polygon's area, not cell counts times cell size; `rasterio` imported only inside the function.

## Addendum 2026-12-29: `elevation`

Intent: a basin's median and mean elevation from an elevation grid, by default NRCan's MRDEM-30. Non-goals: slope,
hypsometry, wiring into `regression.british_columbia`. Acceptance: BC Bulletin 2020-1-RFFA Tables 3-1, 3-7 and 3-9
print median elevation for five stations; all five reproduce within 1.1 percent (the bulletin used other terrain
data). Tests are arithmetic on grids written in the test, since the real grid and archives are not shipped. Review
focus: the coarser read of large basins (`max_cells`), and statistics unweighted by cell area.

## Addendum 2026-12-29: `mean_annual_precipitation` and `british_columbia.estimate_at_station`

Intent: BC's regional equations from a station number, with area, median elevation and mean annual precipitation
computed from the station's polygon. Non-goals: choosing the region; downloading the 1.1 GB normals archive;
other provinces. Acceptance: the bulletin's five printed MAP values within 1.3 percent with the 1961-1990 normal,
and its Kitimat worked example within 0.2 percent. Review focus: the normal period (1981-2010 is 2 to 7 percent
low); nothing here is a frequency analysis of the station's record.

## Addendum 2026-12-29: `zone_shares` and `british_columbia.region_of_basin`

Intent: BC's region for a basin without the caller naming it. Non-goals: shipping the ecoprovince layer; exact
polygon intersection (shares are from about 40,000 sample points, good to about 1 percent); regions for other
provinces. Acceptance: the dominant ecoprovince the bulletin prints for five stations (Tables 3-1, 3-7, 3-9), the
Nass at 14.1 among them. Review focus: ecozone 12 summed before taking the largest; the refusal where the
dominant ecoprovince has no equations or most of the basin is in none.

## Addendum 2026-12-31: `wsc.instantaneous_peak_ratios`

Intent: list the instantaneous peaks that are far above their day's mean flow, relative to the station's own
median ratio, so they are looked at before a fit. Non-goals: dropping or correcting a peak; deciding whether one
is real; a default factor. Acceptance: no published screen exists, so the tests are arithmetic on records written
in the test; on BC's 83 reference stations with both series, a factor of 2 flags 18 of 3,910 peaks at 11
stations, 08NE006's 1968 peak (4.3 times its day's mean) among them. Review focus: the neighboring days in the
comparison (the two series may count days differently); "not compared" is not a pass.

## Addendum 2026-12-31: `british_columbia.estimate_at_stations` and `statewide.beside_regression`

Intent: BC's regional estimate for a list of stations, a refusal as a row, and that estimate beside each fit of
a province run. Non-goals: a `run_province` argument or CLI option (four file paths; left to the caller); other
provinces, whose equations need inputs no grid here supplies. Acceptance: the same arithmetic as
`estimate_at_station`, already checked against the bulletin. Review focus: the equations are N-day mean flows, so
the ratio is only meaningful against a run of daily maxima; the frame carries `flow_kind` to say so.

