# Water Survey of Canada gages: routing, regulation, water years, ice, GEV

Status: built on the owner's "go" of 2026-12-28 (next-step items 1, 2, 3, 5, 6, 7, 8; the
crosswalk, item 4, is excluded). Written with the build, not before it; the choices marked
**lead's choice** below were not put to the owner first and are open to reversal.

## Intent

A Water Survey of Canada (WSC) station number should work where a USGS number does, for the
parts that have a Canadian source, and the daily tools should have a published Canadian check.

## What was built

| Item | What | Where |
|---|---|---|
| 1 | Flow duration and 7-day low flow against BC's Kootenay inventory (2020), Tables 9 and 8 | `tests/test_daily_tools_bc_kootenay.py` |
| 2 | `WSCGage`, `open_gage`, `is_wsc_station`; `analyze_gage` and `flowfreq ice-events` take a WSC number | `flowfreq/wsc.py`, `flowfreq/__init__.py`, `flowfreq/cli.py` |
| 3 | `ice_days_from_hydat_symbols` | `flowfreq/ice.py` |
| 5 | `water_year_daily_maxima` | `flowfreq/wsc.py` |
| 6 | HYDAT's regulation flag: `station_info`, `require_unregulated` | `flowfreq/wsc.py`, `flowfreq/data/hydat_stations.csv.gz` |
| 7 | `fit_gev`, and a `gev` column in `compare_distributions` | `flowfreq/alt_distributions.py` |
| 8 | Investigated only; nothing built (below) | |

## Choices

- **A class of its own, not a `USGSgage` that switches** (lead's choice). `USGSgage` has about
  forty methods, most with no Canadian source (instantaneous values, stage, StreamStats, HUC,
  state). `WSCGage` has the shared ones; `open_gage` picks by the number's shape; `USGSgage`
  given a WSC number says where to go. A WSC number (two digits, two letters, three digits)
  cannot be a USGS number.
- **Station attributes and the regulation flag ship with the package** (258 kB,
  `tools/build_hydat_stations.py`). HYDAT's `STN_REGULATION` is not in the GeoMet API, only in
  the quarterly SQLite file (280 MB zipped). The file's date is in `hydat_stations.meta.json`.
  It goes stale by one HYDAT release a quarter; refresh is one command.
- **A regulated station is refused, as a regulated USGS gage is** (lead's choice).
  `analyze_gage("05AE027")` raises `RegulatedRecordError` unless `allow_regulated=True`. HYDAT
  flags 3,126 of 8,057 stations. Its flag is coarser than the USGS screen: one value per
  station, a first year where known (often not), no degree, no urbanization. A station with no
  flag (399) proceeds with a warning. None of the 314 Reference Hydrometric Basin Network
  stations is flagged, which is the one consistency check available.
- **Water-year peaks are daily maxima, coded 1.** Instantaneous annual maxima cannot be moved
  between year definitions. A year needs 350 daily values by default.
- **HYDAT ice is ice, estimated is estimated, never both.** HYDAT gives a day one symbol.
- **GEV by maximum likelihood by default** (lead's choice), because that is what reproduces
  the published Canadian table: Caissie, Goguen and El-Jabi (2021, Fisheries and Oceans Canada
  Tech. Rep. 3443), Table 2, all nine stations within the printed digits. L-moments, which
  Ontario's draft and Yukon studies name, is `method="lmoments"`; on the same records it is up
  to 13 percent off the published 100-year values. The shape's sign is Caissie's and Coles's
  (positive is a heavy tail), the opposite of Hosking's and scipy's.
- **`compare_distributions` gains two columns** (`gev`, `gev_over_bulletin17c`), and a
  distribution with no solution is now a blank column with a note instead of an error. This
  changes an unreleased function.

## Acceptance

- Flow duration: 5 of 5 stations within 0.1 percent of Table 9 or half its last digit.
- 7-day low flow: 1 of 5 stations within 1 percent of Table 8 (08NE117). The other four are
  strict xfails: three where the report fitted one more year than today's record has complete,
  one (08NB019) 1.04 percent off at the 1.01-year flow with the same 33 years. This is a thin
  check and is reported as one.
- GEV: 9 of 9 stations, six return periods each.
- Water-year maxima at 05AE027 against the USGS record of the same gage (05020500): 30 of 30
  years within 0.5 percent, on the same day.

## Real-time and sub-daily data (item 8): finding

GeoMet's `hydrometric-realtime` holds only the last 30 days (2026-11-27 onward on 2026-12-28),
at 5-minute steps, provisional, with level and discharge. There is no public archive of
sub-daily WSC flows; HYDAT holds daily means and annual instantaneous extremes only. St. Mary
River (05AE027) is flagged real-time in HYDAT and has no rows. So `subdaily.py` metrics cannot be
run on Canadian history. A reader for the 30-day window would serve monitoring, not frequency
analysis, and is not built.

## Non-goals

- No crosswalk of boundary gages (its own design, not approved).
- No Canadian regional skew, regression equations or basin characteristics
  (`docs/superpowers/plans/2026-12-28-canada-larger-pieces.md`).
- No `statewide` run by province. `run_state` already takes a backend; what it lacks is a
  catalog keyed by province, and `hydat_stations.csv.gz` is the start of one.
- No WSC routing in the other CLI commands; they take files or USGS-only services.

## Review focus

- The refusal of regulated Canadian stations: right default, or a warning only?
- `compare_distributions` returning a blank column where it used to raise.
- `water_year_daily_maxima` lives in `wsc.py` but works on any daily frame.
