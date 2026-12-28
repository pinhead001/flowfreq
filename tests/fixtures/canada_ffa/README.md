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

## What reproduces (checked 2026-12-28, not yet a test)

- **Ontario.** The table uses instantaneous peaks to 2012. At 23 stations the record count
  equals the published years; at 15 of those the mean agrees within 0.1 percent, and the standard
  deviation and bias-corrected skew agree to the printed digit. A maximum-likelihood LN3 fit
  gives the published A and M to three decimals at 02BA005, 02GA043, 02HA024 and 02KF016; the
  published S is the n-1 standard deviation of ln(x - A), not the maximum-likelihood one.
  At negative skew the published fit and a plain likelihood search part ways.
- **Newfoundland.** At 24 of 90 stations the HYDAT count to 2012 equals the published sample
  size (the study filled gaps by regression). A quick LN3 fit by moments or by maximum
  likelihood is within 1 percent at 02YL008 and off by 5 to 20 percent at most others, so
  HEC-SSP's fitting method is not yet identified.
- **BC.** Not yet compared with `Bulletin17B`.
