# Plan: what remains for Canada

Three pieces, in the order proposed. Each is its own design and pull request. None is started.

## A. Basin characteristics from national grids

Why first: it is what lets a provincial equation run from a station number. Today the caller supplies area,
precipitation, elevation and lake area by hand.

1. **Sources and hosts (half a session, no code).** For each characteristic the built equations use, name the grid,
   its host, licence, resolution and size, and ask the owner to allow the host:
   - median and mean elevation (BC): Canada's national elevation model (NRCan);
   - mean annual precipitation (ON, BC, NB): each report names its own source (BC's uses ClimateBC normals,
     Ontario's and New Brunswick's station normals). Use the report's source where it can be had; otherwise say so
     in the result, because a different precipitation grid gives a different answer;
   - lake and water area (ON, NL): NRCan's hydrography or the national land cover.
2. **Dependency decision for the owner.** Reading rasters needs `rasterio` (and GDAL). Proposal: an optional
   extra, `flowfreq[basins]`, never a core dependency; `wsc_basins.basin` keeps working without it.
3. **`wsc_basins.characteristics(basin, grids)`**: zonal statistics over the polygon, one characteristic per
   function, cloud-optimized reads of only the polygon's window. Each returns the value, the grid's name and date.
4. **Acceptance, one characteristic at a time.** The provincial reports list characteristics by station: Ontario's
   thesis (area, water area, precipitation for its stations), New Brunswick's Table 1 (area, precipitation, 56
   stations), BC's bulletin appendix. A characteristic ships only when it reproduces the report's table within a
   stated tolerance; where it does not, the difference is reported, not tuned away.
5. **Wire-up.** `regression.canada.estimate(code, station=...)` fills what it can from the basin and says which
   values it computed and which the caller gave.

Risks: grid hosts may refuse automated clients (as yukon.ca does); precipitation sources differ by report; polygon
area already differs from HYDAT's by up to a few percent. Size: three to four sessions.

## B. Region polygons for Newfoundland, Ontario and British Columbia

Why second: it removes the last hand-supplied input, and it needs A's polygon handling.

1. **Find published boundaries before digitizing.** BC's regions are ecoprovinces and ecozones, which the province
   publishes as GIS layers; Ontario's two regions follow a physiographic boundary (Shield and non-Shield) that the
   province also publishes. Newfoundland's four regions exist only as a report figure.
2. **BC and Ontario from the published layers**, simplified and shipped as small GeoJSON with their source and date.
3. **Newfoundland by digitizing the figure**, checked against the report's own station-to-region table: every
   station must fall in its listed region. Ship only if all do.
4. **`region_at(code, latitude, longitude)`**, and a basin that straddles a boundary is refused or split by area
   as the report says; where the report is silent, refused.

Acceptance: each report's station-to-region table. Size: one session for BC and Ontario, one for Newfoundland.

## C. The results that do not reproduce

Why last: research with no certain result, and nothing else waits on it. Each is already a strict xfail, so a fix
announces itself. Time-box each to half a session and record what was tried.

1. **Newfoundland's Table 3-5 (lognormal by HEC-SSP).** Try HEC-SSP's documented options in turn (method of
   moments in log space, product moments with the lower bound from the quantile method, L-moments). Stop at the
   first that reproduces three stations to the printed digits.
2. **Seven Ontario lognormal stations.** The records reproduce and the parameters do not. Compare which years CFA
   used (its station sheets print the period) and try CFA's historical-information option.
3. **Four BC low-flow stations.** Three differ by one year of record: test whether the report's completeness rule
   admits a year with a few missing days. The fourth is 1.04 percent off against a 1 percent tolerance: check
   rounding of the published value before anything else.

## Also open, waiting on something outside this repository

- Yukon's 2023 equations: the report must be downloaded by hand (yukon.ca refuses automated clients).
- Two EGBC guidelines, for the same reason.
