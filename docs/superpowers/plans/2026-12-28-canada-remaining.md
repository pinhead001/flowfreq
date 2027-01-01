# Plan: what remains for Canada

Three pieces, in the order proposed. Each is its own design and pull request. None is started.

## A. Basin characteristics from national grids

Status 2026-12-29: the owner approved `rasterio` as the optional `basins` extra. `wsc_basins.class_areas` is built.
The first check failed: the national land cover does not reproduce Ontario's lake and wetland areas
(`docs/CANADA_BASIN_CHARACTERISTICS.md`), so it is not wired to the Ontario equation. Ontario's own land cover was then tried and does not reproduce them either.
`wsc_basins.elevation` is built: median elevation from MRDEM-30 reproduces the five stations BC's bulletin prints
within 1.1 percent. Mean annual precipitation: AdaptWest's ClimateNA 1961-1990 normal reproduces the bulletin's five values within
1.3 percent (1981-2010 is 2 to 7 percent low). Built: `wsc_basins.mean_annual_precipitation` and
`british_columbia.estimate_at_station`. BC's region is now read from the basin (`region_of_basin`), and the
equations were run across BC's 85 reference stations. Left: Ontario's tool guide by hand.

Why first: it is what lets a provincial equation run from a station number. Today the caller supplies area,
precipitation, elevation and lake area by hand.

1. **Sources and hosts.** Searched 2026-12-28:

   | Characteristic | Grid | Where | State |
   |---|---|---|---|
   | Lake and water area (ON, NL) | 2020 Land Cover of Canada, 30 m, NRCan | NRCan's public storage on `amazonaws.com` (already allowed): `store/land/landcover/landcover-2020-classification.tif` | Reachable. One 2.1 GB cloud-optimized file, 512-pixel tiles, readable by byte range |
   | Elevation (BC) | MRDEM-30, NRCan, 30 m, national | Same storage; file paths come from the catalog at `datacube.services.geo.ca` | Host not yet allowed; the storage itself is |
   | Mean annual precipitation (ON, BC, NB) | No national grid found as a ready file. Candidates: NRCan's ANUSPLIN normals (1991-2020), PCIC's PRISM (BC only, 800 m), Open Canada's 30-year average precipitation | Not confirmed | Open. Each report used its own source, so the grid must be matched to the report or the difference stated |

   Each report's own precipitation source comes first: BC's bulletin, Ontario's thesis and New Brunswick's report
   say what they used. A different grid gives a different answer.
2. **Dependency: `rasterio`, as an optional extra `flowfreq[basins]`** (proposed; owner to confirm). Compared:

   | Option | For | Against |
   |---|---|---|
   | `rasterio` | Reads a window of a remote cloud-optimized file, reprojects, masks by polygon. Wheels on PyPI for Python 3.11 to 3.14, Linux and Windows (checked: 1.4.4 on 3.11, 1.5.2 on 3.14). NRCan's own examples use it | 35 to 38 MB wheel (it carries GDAL) |
   | `tifffile` + `imagecodecs` + `pyproj` | Smaller pure-Python reader | About the same download in total (27 MB of codecs, 9 MB of projections), and flowfreq would own the remote tile reads, the projection and the polygon mask |
   | A reader written here | No dependency | flowfreq would own a TIFF and LZW parser. Not worth it |
   | GDAL's own Python bindings | The reference library | No wheels on PyPI; needs a system GDAL |
   | `rioxarray` / `xarray` | Convenient arrays | Sits on top of `rasterio`; adds two more packages for nothing needed here |
   | NRCan's map services (server computes) | No dependency | Makes their server compute per basin, the pattern that got this project blocked by StreamStats; resolution set by the service |

   `wsc_basins.basin` keeps working without the extra; only the characteristics need it. Pin `rasterio>=1.4`.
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

Status 2026-12-29, items 2 and 3 and the Kootenay Bulletin 17B stations looked at; item 1 not started.

- **Ontario lognormal, seven stations: not reproduced, narrowed.** At five, CFA's parameters have a slightly lower
  likelihood on the record than ours, which fits a search stopped early. At two (02BA006, 02KF015) CFA's bound is
  above the smallest peak, so its fit is not to the whole record. Dropping low or high peaks and a moment fit were
  tried and do not reproduce any of the seven. CFA's station sheets were not available.
- **BC low flow: one of four explained.** 08NP002 reproduces within 0.9 percent once 1992 (307 days) is kept, and is
  now a passing test. 08NB015's row implies a record with a lower log mean and larger spread than today's. 08NF005's
  row is printed to one significant digit and the record has zero-flow years. 08NB019 stays 1.04 percent off;
  rounding the skew does not explain it.
- **Kootenay Bulletin 17B, six stations: none changed.** 08NJ168's row is 2.9 times the record. 08NJ026 and 08NH005
  fall between the ways of estimating missing peaks. Three are within 0.5 percent.

## Also open, waiting on something outside this repository

- Yukon's 2023 equations: the report must be downloaded by hand (yukon.ca refuses automated clients).
- Two EGBC guidelines, for the same reason.
