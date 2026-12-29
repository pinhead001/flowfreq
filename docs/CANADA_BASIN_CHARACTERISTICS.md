# Basin characteristics for Canadian stations: what a national grid gives

Checked 2026-12-29. The question: can the lake and wetland area that Ontario's regression needs be read from a
national land cover grid, so the equation runs from a station number?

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

## What follows

- Ontario's lake and wetland area stays an input the caller supplies, from Ontario's own tool or land cover.
- The next thing to try is Ontario's own land cover (the Ontario Land Cover Compilation), which is what the
  regression's values were measured on. It needs a host allowed and the same eight-station check.
- `class_areas` stays: it is the reader any categorical grid needs, and the class shares it gives are the grid's
  own, correctly weighted by the polygon's area.

## A note on area

The national grids are in Canada's Lambert conformal projection, which does not keep area: counting cells times
900 m2 overstates southern Ontario by about 5 percent. `class_areas` gives each class its share of the polygon's
area on the ellipsoid, so the classes sum to the basin area.
