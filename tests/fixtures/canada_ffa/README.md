# Canadian flood frequency fixtures

Published station tables and the HYDAT records behind them, for test development.
Sources and page numbers: `docs/canada_ffa/README.md`. Flows are m3/s, years are calendar years.

## HYDAT (Environment and Climate Change Canada, GeoMet API)

`python tools/fetch_canada_peaks.py NL ON BC` wrote these on 2026-12-28 (`hydat_fetched.json`).

| File | Content |
|---|---|
| `hydat_<prov>_instantaneous_peaks.csv.gz` | annual maximum instantaneous discharge: station, year, date, peak_cms, symbol |
| `hydat_<prov>_daily_maxima.csv.gz` | annual maximum daily mean discharge: station, year, max_daily_cms, date, symbol |

HYDAT is revised quarterly. A study that used an earlier release can differ from these files.

## Published tables (transcribed from the PDFs' text by script, not by hand)

| File | Source | Rows |
|---|---|---|
| `nl_rffa_2014_table_3_5_3pln_quantiles.csv` | NL Regional FFA 2014, Table 3-5: LN3 quantiles, 2- to 200-year | 90 |
| `nl_rffa_2014_table_3_6_3pln_confidence.csv` | same, Table 3-6: sample size and 95 percent limits as percentages | 90 |
| `on_flood_flow_statistics_appendix_c.csv` | Ontario Flood Flow Statistics user guide, Appendix C: sample statistics and LN3 parameters A, M, S | 297 |
| `bc_kootenay_2020_table_4_lp3_quantiles.csv` | BC Kootenay inventory 2020, Table 4: Bulletin 17B LP3 quantiles | 71 (2 stations with no values left out) |

## What reproduces

- **BC, tested** (`tests/test_bulletin17b_bc_kootenay.py`). With missing years estimated from
  the daily maximum by the mean instantaneous-to-daily ratio, 59 of 71 records have the
  published number of years. `Bulletin17B` with the station skew matches the table within
  0.2 percent at 52 of them, refuses one (8 peaks) and differs at six, which are strict xfails.
- **Ontario** (checked 2026-12-28, not yet a test). The table uses instantaneous peaks to 2012.
  At 42 stations the record count equals the published years; at 18 of those the mean and
  standard deviation agree to the printed digit. A maximum-likelihood LN3 fit gives the
  published A, M and S to three decimals at eight with positive skew (02BA005, 02ED013,
  02FE014, 02GA043, 02HA024, 02HB021, 02HK011, 02KF016). The published S is the n-1 standard
  deviation of ln(x - A). At negative skew the published A is above the largest peak: CFA fits
  ln(A - x), an upper bound, and that reproduces 02EA018, 02GH004 and 02HC049. Seven of the 18
  are not reproduced.
- **Newfoundland** (checked 2026-12-28, not a test). At 24 of 90 stations the HYDAT count to
  2012 equals the published sample size (the study filled gaps by regression). A quick LN3 fit
  is within 1 percent at 02YL008 and off by 5 to 20 percent at most others, so HEC-SSP's
  fitting method is not identified.

## A trap in the bulk download

GeoMet's pages overlap when a request has no `sortby`: the first fetch of Ontario returned 3626
rows twice and left as many out. `tools/fetch_canada_peaks.py` sorts by `IDENTIFIER` and refuses
a repeated station and year. `HydatGeometBackend` asks for one station, which fits in one page.

## Added 2026-12-28 (second batch)

- `bc_kootenay_2020_table_7_jun_sep_7day_low.csv`, `..._table_8_annual_7day_low.csv`,
  `..._table_9_flow_duration.csv`: BC's Kootenay inventory, pp. 44-49, in m3/s. Low-flow columns
  are return periods (`t200` ... `t1_01`) and the number of years; duration columns are percent
  of time exceeded. Table 7 (June-September) has no test yet.
- `hydat_bc_kootenay_daily_to_2017.csv.gz`: daily mean flows to 2017 at 08NB019, 08NB015,
  08NF005, 08NE117 and 08NP002, in m3/s, as `HydatGeometDailyBackend` returned them.
- `hydat_nb_*.csv.gz`: New Brunswick maxima, by `tools/fetch_canada_peaks.py NB`.
- `nb_caissie_2021_table_2_gev_quantiles.csv`: the AMS-GEV rows of Caissie, Goguen and El-Jabi
  (2021), Table 2 (p. 18), daily flows in m3/s, with each station's period from its Table 1.
  The station numbers are matched to the report's names by me from HYDAT; the test of record
  lengths (all nine equal the report's) is the check on that matching.

What reproduces: flow duration at all five BC stations; the 7-day low flow at one; the GEV
quantiles at all nine New Brunswick stations by maximum likelihood (not by L-moments).

- `on_uofm_2016_table_12_verification.csv`: Sehgal (2016), Tables 11 and 12 (pp. 54-55): eight
  stations' drainage area, lake and wetland area and precipitation, and the Unified Ontario Flood
  Method estimate with its lower and upper limit for five return periods, m3/s.
  `flowfreq.regression.ontario` reproduces all of it.

- `nb_aucoin_2011_tables_1_and_6.csv`: Aucoin and others (2011), Table 1 (station, drainage area,
  years) joined to Table 6 (GEV location, scale and shape), 56 stations in the report's order.
  Refitting the GEV quantiles on area reproduces the report's Table 7.
