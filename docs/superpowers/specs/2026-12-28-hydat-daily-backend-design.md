# Daily flows for Water Survey of Canada stations

Status: approved by the owner 2026-12-28 with the proposed answers to the open questions, and
built (`flowfreq/daily_sources.py`). Two lines below did not survive the build: the collection has
no unit property, so there is no stated unit to refuse; and HYDAT's annual statistics give no
maximum for 1995 at 05AE027 although every day of that year has a value, so that year is left out
of the annual-maximum check by name.

## Intent

flowfreq's daily tools (low flow, regime, flow duration, baseflow, QPPQ, record extension,
seasonal maxima, ice) take a frame of daily mean flows. Only USGS gages can supply one today.
This adds daily mean flows for Water Survey of Canada (WSC) stations from the same Environment
and Climate Change Canada service the peak backend uses, in the same frame, so those tools run
on a Canadian gage without change.

## Non-goals

- No change to any daily tool. Where a tool assumes something US-specific (the water year, the
  `ICE` qualifier), this design lists it under "What the tools will meet"; adapting them is a
  following change, tool by tool, each with its own published acceptance.
- No real-time (provisional, sub-daily) data and no water levels.
- No `USGSgage` or CLI routing by station number. That is the next design; this backend is
  reached by name, like `hydat-geomet` peaks.
- No bulk HYDAT file.

## The source

`https://api.weather.gc.ca/collections/hydrometric-daily-mean/items` (HYDAT `DLY_FLOWS`, no key).
Properties: `STATION_NUMBER`, `DATE`, `DISCHARGE` (m3/s, single precision), `DISCHARGE_SYMBOL_EN`
(`Ice Conditions`, `Estimated`, `Partial Day`, `Dry`, or none), `LEVEL`. It filters by
`datetime=start/end` and sorts by `sortby=DATE` (both checked 2026-12-28). St. Mary River at
International Boundary (05AE027) has 45,048 rows, 1914 onward, so a full record is five pages.

Two traps, both seen:

- **Pages overlap without a sort.** The province-wide peak download returned rows twice and
  left as many out until it sorted. Every request here sends `sortby=DATE`, and a repeated date
  raises.
- **The last rows can be empty.** The newest row for 05AE027 is 2025-12-31 with no discharge.
  A day with no value is absent from the frame, as on the USGS backends.

## Design

`flowfreq/daily_sources.py`, mirroring `peak_sources.py`:

- `DailyDataBackend` protocol: `name`, `fetch_daily(site_no, start_date=None, end_date=None)`.
- `HydatGeometDailyBackend(timeout=60)`, `name = "hydat-geomet"`, and `get_daily_backend(name)`.
- The frame: indexed by `date` (naive calendar day), column `flow_cfs` (m3/s rounded to seven
  significant digits, then times `peak_sources.CFS_PER_CMS`), and `source_symbol` (HYDAT's
  symbol as published, empty for none). `attrs["attribution"]` and `attrs["units_source"] = "m3/s"`.
- `keep_symbols=True` by default. `USGSgage.download_daily_flow` returns `flow_cfs` alone; a
  caller that needs exactly that takes the one column.
- An unknown symbol raises, as the peak backend does. A stated unit raises.
- Station numbers are checked by `peak_sources._wsc_station` before any request.
- Requests go through `waterdata._get_all_features(..., send_api_key=False)`: the USGS key
  never reaches Environment Canada.
- Dates: `start_date` after `end_date` raises `ValueError`; no data raises `ValueError`, like
  the USGS method.

Nothing is filled, interpolated or dropped for its symbol. An ice-affected day keeps HYDAT's
value.

## What the tools will meet

Recorded so the follow-up changes are scoped; none is fixed here.

| Tool | What differs on a Canadian record |
|---|---|
| `lowflow`, `regime`, `qppq`, `mixed` | They default to the October-September water year. Canadian reports use the calendar year (BC's Kootenay inventory says so). The caller has to pass the year type; the default is not changed. |
| `ice.ice_days_from_qualifiers` | Reads USGS qualifiers. HYDAT's `Ice Conditions` in `source_symbol` is the same fact under another name and needs a mapping. |
| `lowflow` | 26 percent of 05AE027's days from 1990 to 2020 are `Ice Conditions`. Winter low flows are ice-affected estimates; USGS publishes many of the same days as estimates too. |
| anything using approval status | HYDAT has no provisional/approved flag in this collection. |

## Acceptance

- **Against USGS, same gage.** St. Mary River at International Boundary, WSC 05AE027 and USGS
  05020500, 1990-2020: 11,323 WSC days with no repeated date, 11,320 on both, 11,217 within
  0.5 percent after conversion and 11,302 within 2 percent (trial of 2026-12-28). The test pins
  those counts from a committed fixture of both records; the days that differ are counted, not
  tolerated.
- **Against HYDAT itself.** For each year, the largest daily value equals `ANNUAL_STATISTICS`
  `MAX_VALUE`, already a fixture for this station.
- **Against a published table**, in the follow-up on low flow: BC's Kootenay inventory (2020)
  prints 7-day low flows and flow-duration values by station from HYDAT to 2017.
- Offline tests use recorded responses; one `requires_network` test reads the live service.

## Review focus

- Paging: `sortby` on every request, and the repeated-date refusal.
- The USGS key is not sent (tested, as for peaks).
- That nothing silently relabels a calendar year as a water year.
- Fixture size: 31 years of one station, compressed, not the whole record.

## Open questions

1. A new module `daily_sources.py`, or the daily backend inside `peak_sources.py` next to the
   peak one?
2. Should `source_symbol` be on by default (proposed), or off so the frame is exactly the USGS
   one?
3. `Partial Day` values: keep as published (proposed), or leave those days out?
4. After this, which tool first for a published Canadian check: low flow and flow duration
   against BC's tables (proposed), or ice?
