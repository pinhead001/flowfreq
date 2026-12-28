# `hydat-geomet`: annual peaks for Canadian gages from Environment Canada

Approved by the owner 2026-12-28 (`docs/DECISIONS.md`). Questions 2 and 3 were answered differently from the proposals
below: the frame carries a `year_basis` column (`"calendar"`) and a `source_symbol` column (HYDAT's own symbol), since
`attrs` and log lines do not survive a CSV cache; the peak values and NWIS codes are as designed. Built the same day: `flowfreq.peak_sources.HydatGeometBackend`, `tests/test_hydat_geomet_backend.py`.

## Intent

flowfreq reads annual peaks from USGS only, so Bulletin 17C cannot be run on a Water Survey of Canada (WSC) gage, and
a cross-border watershed has only its US half. The owner asked for both on 2026-12-27; neither TODO.md nor the
roadmap has it. Add a third `PeakDataBackend`, `hydat-geomet`, which reads Environment and Climate Change Canada's
MSC GeoMet OGC API (`api.weather.gc.ca`, no key) and returns the same `PEAK_COLUMNS` frame as the USGS backends.
RivRetrieve was looked at first and set aside: its `ca_eccc` provider holds daily means only, and it needs Python 3.13.

Non-goals: daily, monthly and real-time values (a later design); the bulk HYDAT SQLite file; the USGS-WSC station
crosswalk and any change to `peak_extension`, `transpose` or `nesting` (the next design, which uses this one);
regulation screening (GeoMet's station record has no regulation field; HYDAT's `STN_REGULATION` table does);
regional skew or regression equations for Canada, so a fit here is station skew only; stage peaks and annual minima;
making it the default backend; `USGSgage`, which stays USGS.

## What the source is (read live 2026-12-27 and 2026-12-28)

- `collections/hydrometric-annual-peaks/items`: HYDAT's `ANNUAL_INSTANT_PEAKS`. Filter `STATION_NUMBER`,
  `DATA_TYPE_EN=Discharge`, `PEAK_CODE_EN=Maximum`. Properties used: `IDENTIFIER` (`<name>.<year>.discharge-debit.
  maximum-maximale`), `DATE` (`YYYY-MM-DDTHH:MM` local, or `YYYY-MM-DD`), `TIMEZONE_OFFSET`, `PEAK` (m3/s),
  `SYMBOL_EN`. 88,550 such rows nationally; `SYMBOL_EN` is null on most, `Ice Conditions` on 5,259, `Estimated` on
  2,994, `Partial Day` on 551.
- `collections/hydrometric-annual-statistics/items`: HYDAT's `ANNUAL_STATISTICS`, the annual maximum **daily mean**
  (`MAX_VALUE`, `MAX_DATE`, `MAX_SYMBOL_EN`), `IDENTIFIER` `<station>.<year>.discharge-debit`.
- `collections/hydrometric-stations/items`: name, `PROV_TERR_STATE_LOC`, `DRAINAGE_AREA_GROSS` and
  `DRAINAGE_AREA_EFFECT` (km2), coordinates.
- The year is the **calendar year** of occurrence (`HYDAT_Definition_EN.pdf`: "YEAR, Year of occurrence"), not a
  water year. At 05AE027, HYDAT's 1999 peak is 1999-11-16, which USGS files under water year 2000.
- `PEAK` is single precision (`76.19999694824219` for 76.2).

## Design

`HydatGeometBackend(timeout=60, daily_max_fill=False)` in `flowfreq/peak_sources.py`, registered in `_BACKENDS` as
`"hydat-geomet"`. `fetch_peaks(station)` takes a WSC number (`05AE027`: two digits, two letters, three digits; anything else
raises `ValueError` before a request is made, so a USGS number sent here by mistake fails at once).

- Requests go through `waterdata.request(..., send_api_key=False)`, as `ghcn.py` does, and through the shared pager
  (`_get_all_features`), so a short page or an HTTP 200 error body is refused. These are reads of stored data.
- `peak_flow_cfs` is `PEAK`, rounded to 7 significant digits to undo the single-precision tail, times 35.3146667
  (1 / 0.3048^3). `UNITS_EN` is null on discharge rows; a non-null value raises.
- `water_year` holds HYDAT's calendar year, parsed from `IDENTIFIER` and checked against `DATE`'s year (a mismatch
  raises). It is not re-binned into October-September years: from annual maxima alone that cannot be done, and
  re-binning by date puts two peaks in one year (it did at 05AE027). `df.attrs["year_basis"] = "calendar"` says so;
  the USGS backends get `"water"`.
- `peak_date` is the local date in `DATE`; the time of day is dropped, as the USGS backends drop it.
- `qualification_code` uses NWIS codes, so `peak_codes` and `peak_code_kwargs` work unchanged: `Estimated` gives
  `"2"` (discharge is an estimate). `Ice Conditions` and `Partial Day` have no NWIS discharge code: the peak is kept
  with no code and the years are logged at warning level. Any other symbol is logged and left out, as
  `qualifiers_to_codes` does with an unknown token.
- `daily_max_fill=True` adds, for years with a daily maximum but no instantaneous peak, the annual maximum daily mean
  with code `"1"` (discharge is a maximum daily average), which is what NWIS uses for the same thing. Off by default.
- `fetch_station(station)` returns name, province, coordinates and both drainage areas in mi2 and km2. A fit made from
  this backend carries "Contains information licensed under the Open Government Licence - Canada." in its provenance.

## Acceptance

St. Mary River at International Boundary is one gage with two publishers: WSC 05AE027 and USGS 05020500. Fetched from
both on 2026-12-28 (fixtures from those responses; one live test, marked like the other live parity tests):

- the backend returns 101 peaks for 05AE027, 1908-2018, one coded `"2"` (1908, 1130 m3/s on 1908-06-05, 39,906 cfs
  against USGS's 40,000);
- of the 93 years where both give the same date, 91 agree within 0.5 percent after conversion (1964: 595 m3/s is
  21,012 cfs, USGS 21,000; 1975: 660 m3/s is 23,308, USGS 23,300). The two that do not are named in the test, not
  hidden by a wider tolerance: 1918 (147 m3/s is 5,191 cfs, USGS 4,970) and 1988 (51.0 m3/s is 1,801, USGS 1,850);
- the calendar-year case: HYDAT 1999 is 89.5 m3/s on 1999-11-16 and HYDAT 2000 is 62.3 m3/s on 2000-06-17, and both
  are returned under those years;
- with `daily_max_fill=True` 19 years are added, each coded `"1"` (1903-1907, 1909-1914, 1917, 1926, 1932, 2014,
  2019, 2020, 2023, 2024), 120 in all; a year whose daily maximum is null (2021, 2022) is not added;
- error cases: a USGS number raises `ValueError`; a WSC number with no discharge peaks raises `ValueError` naming the
  station and URL.

## Review focus

- The year label. Everything downstream calls the column `water_year`; check that nothing reads it as
  October-September (`peak_extension` pairing, `stationarity`, report text).
- The symbol mapping, above all `Ice Conditions`: an ice-affected peak discharge is kept as a plain peak.
- The float32 rounding and the conversion constant; no m3/s value may leave the module unlabelled.
- That the request path never sends the USGS API key to `api.weather.gc.ca`.

## Open questions for the owner

1. **Daily maxima where the instantaneous peak is missing.** Proposed: off by default, on with `daily_max_fill=True`
   and code `"1"`. At 05AE027 it adds 19 years (1903-1914 mostly, and five since 2014). A daily mean understates the peak,
   more on small basins.
2. **Year label.** Proposed: keep HYDAT's calendar year in `water_year` and mark the frame. The other choice, a
   renamed column, breaks the `PEAK_COLUMNS` contract for one backend.
3. **Ice-affected peaks.** Proposed: keep, uncoded, with a warning. The other choice is to treat them as estimates
   (code `"2"`).
4. **First basins for the crosswalk design that follows.** Proposed: St. Mary and Milk (Montana, where StreamStats
   already warns at the border), then Red and Souris. The owner added the upper Columbia.
5. **Bulk HYDAT.** Proposed: not now. It is 280 MB and quarterly; add it when regulation flags or statewide-style
   runs over many Canadian gages are wanted.
