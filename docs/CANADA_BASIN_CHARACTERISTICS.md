# Basin characteristics for Canadian stations: what a national grid gives

Checked 2026-12-29. Two results. Median elevation for British Columbia reproduces the province's published values
(the section near the end). Lake and wetland area for Ontario does not, from either grid tried.

The first question: can the lake and wetland area that Ontario's regression needs be read from a national land
cover grid, so the equation runs from a station number?

**No.** Natural Resources Canada's 2020 Land Cover of Canada (30 m) does not reproduce the areas the regression was
fitted to, and the difference moves the flood estimate by 2 to 163 percent. `wsc_basins.class_areas` reads the grid
correctly; it is the wrong source for this equation, and nothing feeds its numbers to `regression.ontario`.

## The comparison

The thesis's values (Sehgal 2016, Table 12, the eight verification stations) came from Ontario's Flow Assessment
Tool, which uses the province's own land cover. Areas in km2. The last column is the change in the 100-year flood
if the grid's lake and wetland area replaced the thesis's.

| Station | Region | Area: thesis | polygon | Lakes and wetlands: thesis | grid water | grid wetland | grid total | Difference | 100-year flood with the grid's value |
|---|---|---|---|---|---|---|---|---|---|
| 02HL003 | BS | 424.1 | 433.4 | 50.39 | 37.91 | 3.24 | 41.14 | -18% | +10% |
| 02AC002 | BS | 2599.1 | 2622.9 | 256.09 | 228.33 | 16.36 | 244.69 | -4% | +2% |
| 02AE001 | BS | 605.5 | 608.9 | 54.15 | 58.13 | 5.68 | 63.81 | +18% | -6% |
| 02BF004 | BS | 49.8 | 49.9 | 3.34 | 1.13 | 0.05 | 1.18 | -65% | +21% |
| 05QD017 | BS | 2.4 | 2.5 | 0.01 | 0.65 | 0.03 | 0.69 | +6780% | -67% |
| 02FF007 | MWP | 462.0 | 459.3 | 4.90 | 1.94 | 0.20 | 2.13 | -56% | +3% |
| 02GA043 | MWP | 13.2 | 13.2 | 1.03 | 0.03 | 0.00 | 0.03 | -97% | +37% |
| 02HK008 | MWP | 89.3 | 90.8 | 25.86 | 1.87 | 0.75 | 2.62 | -90% | +163% |

## Why

- **Wetlands.** The national grid's wetland class is a small part of what Ontario's land cover calls wetland. At
  the thesis's example station 05PB018, Ontario's tool gives 17.18 km2 of wetland and the grid 1.76; treed swamp
  and fen are forest or shrubland in the national legend.
- **Open water is closer, not equal.** At 05PB018 the tool gives 54.89 km2 of lakes and open water and the grid
  58.9 (7 percent more).
- **Small and southern basins are worst.** Ponds and narrow wetlands are smaller than a 30 m cell resolves, and
  three of the eight basins have under 5 km2 of water.
- The basin polygons are not the cause: seven of eight are within 2 percent of the thesis's area.

## Ontario's own land cover (checked 2026-12-29)

The Ontario Land Cover Compilation v2 (15 m; the province's download service, 1.06 GB) was tried on the same
stations, taking classes 1 and 2 as open water and 5 to 8 as marsh, swamp, fen and bog. **It does not reproduce
the table either.**

| Station | Thesis | Open water | Wetland | Total | Difference | 100-year flood |
|---|---|---|---|---|---|---|
| 02HL003 | 50.39 | 17.95 | 23.04 | 40.99 | -19% | +10% |
| 02AC002 | 256.09 | 257.94 | 45.20 | 303.15 | +18% | -7% |
| 02AE001 | 54.15 | 68.79 | 18.44 | 87.23 | +61% | -20% |
| 02BF004 | 3.34 | 0.99 | 0.38 | 1.38 | -59% | +19% |
| 05QD017 | 0.01 | 0.66 | 0.00 | 0.66 | 66 times | -66% |
| 02FF007 | 4.90 | 1.65 | 22.47 | 24.12 | +392% | -16% |
| 02GA043 | 1.03 | 0.01 | 1.25 | 1.26 | +23% | -7% |
| 02HK008 | 25.86 | 0.85 | 26.23 | 27.09 | +5% | -4% |

It is closer than the national grid where wetland dominates (02HK008, 02GA043) and at the thesis's example station
05PB018 (67.7 against 72.07), and further off elsewhere. The package's layer file names the odd classes (3 shoreline, 5 marsh, 7 fen, 10 heath, 12 treed upland), which
fits the reading used here: 1 and 2 water, 5 to 8 marsh, swamp, fen and bog. The even classes are not named in it.

What the thesis itself says (its Table 5): the tool reports open water (`OpWAreaKm`), wetland (`WetlAreaKm`) and
their sum (`WatrAreaKm`), from land cover combining the Provincial Land Cover Database, Far North Land Cover and
SOLRIS. That describes this compilation, yet it does not reproduce. The tool's user guide (linked from Ontario's
page for the tool) would say whether open water came from land cover or from mapped waterbodies; the tool's
metadata record links it (`OWIT-UserGuide.docx` on the ministry's document server), and that server refused the
download on 2026-12-29 ("The request is blocked"). It needs a download by hand.

## What follows for Ontario

- The lake and wetland area stays an input the caller supplies, from Ontario's own tool.
- No grid tried reproduces it. Further work needs the tool's documentation, not another grid.
- `class_areas` stays: it is the reader any categorical grid needs.

## Median elevation for British Columbia: reproduces

British Columbia's bulletin (2020-1-RFFA, Tables 3-1, 3-7 and 3-9) prints the median basin elevation of five
stations. `wsc_basins.elevation`, on Natural Resources Canada's MRDEM-30 terrain model, gives:

| Station | River | Area, bulletin (km2) | polygon | Median elevation, bulletin (m) | MRDEM-30 | Difference |
|---|---|---|---|---|---|---|
| 08FF001 | Kitimat below Hirsch Creek | 1,990 | 1,999 | 840 | 834 | -0.7% |
| 08FF002 | Hirsch Creek near the mouth | 353 | 353 | 987 | 976 | -1.1% |
| 08EF005 | Zymoetz above O.K. Creek | 2,850 | 2,919 | 1,147 | 1,139 | -0.7% |
| 08EG012 | Exchamsiks near Terrace | 370 | 369 | 916 | 914 | -0.2% |
| 08DB001 | Nass above Shumal Creek | 18,400 | 18,338 | 1,119 | 1,118 | -0.1% |

At Kitimat the bulletin's worked example gives 1,197, 1,839 and 2,053 m3/s with 840 m and 1,198, 1,839 and 2,053
with 834 m: the difference does not reach the printed digits. The bulletin used other terrain data (Mapzen tiles
and the Canadian DEM), so agreement within about 1 percent is what can be expected.

A basin read takes 1 to 5 seconds; the Fraser at Hope (217,000 km2) takes 12, read at every fifth cell.

British Columbia's equations still cannot run from a station number alone: they also need mean annual
precipitation.

## Mean annual precipitation for British Columbia: reproduces with the 1961-1990 normal

The bulletin's regression used MAP from ClimateNA v5.10 (Wang et al., 2016) and does not state the normal period.
AdaptWest publishes ClimateNA normals as 1 km grids for North America (ClimateNA v7.3). The basin mean of two
periods, against the bulletin's five stations (checked 2026-12-29):

| Station | Bulletin (mm) | 1961-1990 | Difference | 1981-2010 | Difference |
|---|---|---|---|---|---|
| 08FF001 | 2,360 | 2,347 | -0.6% | 2,224 | -5.7% |
| 08FF002 | 2,590 | 2,556 | -1.3% | 2,444 | -5.7% |
| 08EF005 | 1,225 | 1,229 | +0.3% | 1,173 | -4.3% |
| 08EG012 | 3,288 | 3,284 | -0.1% | 3,045 | -7.4% |
| 08DB001 | 1,244 | 1,239 | -0.4% | 1,217 | -2.2% |

So the bulletin's MAP is the 1961-1990 normal, ClimateNA's default, and the basin mean, not the median (the Nass
median is 1,023). The file is `Normal_1961_1990_MAP.tif` inside `Normal_1961_1990_bioclim.zip` (1.1 GB; the grid
itself is 48 MB), so unlike the terrain model it cannot be read by window from the server: it is downloaded once.

`wsc_basins.mean_annual_precipitation` does this, and `regression.british_columbia.estimate_at_station` runs the
equations from a station number: polygon area, MRDEM-30 median elevation, ClimateNA mean. At Kitimat (08FF001,
ecoprovince 13.2) it gives 1,194, 1,834 and 2,048 m3/s against the bulletin's 1,197, 1,839 and 2,053, 0.2 percent
low. 
## The region from the basin: reproduces

The bulletin gives each station its "dominant ecoprovince" (Statistics Canada's 2017 classification).
`wsc_basins.zone_shares` gives a basin's share in each polygon of Agriculture Canada's ecoprovince layer, and
`british_columbia.region_of_basin` takes the largest, with ecozone 12's ecoprovinces added together because the
bulletin treats that ecozone as one region. All five stations the bulletin tabulates come out as printed:
Kitimat, Hirsch and Exchamsiks wholly in 13.2, Zymoetz 76 percent in 13.2, and the Nass in 14.1 with 50 percent
(31 percent in 13.2 and 19 in 13.3, so ecozone 13 holds as much as 14.1; the bulletin also prints 14.1).

With `region=None`, `estimate_at_station` now needs only the station number and three files the caller has
downloaded once (basin archive, precipitation grid, ecoprovince layer).

## The equations across British Columbia's reference network (2026-12-29)

All 85 reference (RHBN) stations in BC, from their numbers alone, against a Bulletin 17C fit with station skew to
each station's annual maximum daily mean flows (the kind of peak the equations give).

- 79 compared. One station has under 10 years; three are in ecoprovince 4.3 and one in 9.1, which have no
  equations; one (08MH016) is mostly outside Canada's ecoprovinces.
- Regression over at-site, median: 0.94 at 10 years, 0.97 at 100 years. Within a factor of 1.5 at 58 and 56
  stations; within a factor of 2 at 75 and 73.

| Region | Stations | Median ratio, 10-year | Mean abs. log10 error, 10-year | Bulletin's MAE | Median ratio, 100-year |
|---|---|---|---|---|---|
| 12 | 8 | 0.85 | 0.156 | 0.156 | 0.77 |
| 13.1 | 5 | 0.79 | 0.132 | 0.106 | 0.91 |
| 13.2 | 17 | 0.93 | 0.129 | 0.131 | 0.98 |
| 13.3 | 1 | 0.90 | 0.047 | 0.134 | 0.87 |
| 14.1 | 13 | 0.99 | 0.152 | 0.150 | 1.01 |
| 14.2 | 9 | 1.26 | 0.126 | 0.141 | 1.25 |
| 14.3 | 12 | 0.93 | 0.059 | 0.152 | 0.93 |
| 14.4 | 14 | 0.98 | 0.100 | 0.117 | 1.03 |

The error at these stations is the size the bulletin reports for its own equations, region by region. This is a
check that the chain from a station number is wired correctly, not an independent validation: most of these
stations were in the bulletin's fitting set, and the at-site fits here use today's record and calendar years.

Largest differences at 100 years: 07FB004 (85 km2; regression 0.19 of the at-site flow), 08OA005 and 08OB002 on
Haida Gwaii (2.4), 08NF001 and 08JE001 (2.1). Region 14.2 runs 25 percent high and region 12 about 20 percent low
at these stations.

## A note on area

The national grids are in Canada's Lambert conformal projection, which does not keep area: counting cells times
900 m2 overstates southern Ontario by about 5 percent. `class_areas` gives each class its share of the polygon's
area on the ellipsoid, so the classes sum to the basin area.
