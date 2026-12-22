# MT: regression equations to check against the report

- Generated: 2026-12-22 by `tools/gen_spot_check.py`
- JSON: `flowfreq/data/regression/MT.json`, status `verified`
- JSON blob: `e422b7910466cd68079879fa5a3dbcc65eb0b330`

Fill in **Report prints** from the report and tick **OK**, or write what differs. Stored values are
exactly as in the file. Where the report prints a multiplier instead of a base-10 intercept, compare
it with 10^b.

## Source reports

- Sando, Roy, Sando, S.K., McCarthy, P.M., and Dutton, D.M., 2016, Methods for estimating peak-flow frequencies at ungaged sites in Montana based on data through water year 2011 (ver. 1.1, February 2018): U.S. Geological Survey Scientific Investigations Report 2015-5019-F
  - version: 1.1, February 2018
  - doi: 10.3133/sir20155019F
  - url: https://pubs.usgs.gov/publication/sir20155019F
  - pdf: https://pubs.usgs.gov/sir/2015/5019F/sir20155019F.pdf
  - covariance_download: https://pubs.usgs.gov/sir/2015/5019F/sir20155019F_tables.xlsx
  - tables: ["Table 3", "Table 1-4", "Table 1-5"]
  - nss: {"state_region_id": 30, "citation_id": 88, "regression_region_ids": [313, 336, 339, 342, 345, 348, 351, 354]}
- Chase, K.J., Sando, R., Armstrong, D.W., and McCarthy, P., 2021, Regional regression equations based on channel-width characteristics to estimate peak-flow frequencies at ungaged sites in Montana using peak-flow frequency data through water year 2011 (ver. 1.1, September 2021): U.S. Geological Survey Scientific Investigations Report 2020-5142
  - version: 1.1, September 2021
  - doi: 10.3133/sir20205142
  - url: https://pubs.usgs.gov/publication/sir20205142
  - pdf: https://pubs.usgs.gov/sir/2020/5142/sir20205142.pdf
  - tables: ["Table 1", "Table 2", "Table 3", "Table 4", "Table 6", "Table 7", "Table 8", "Table 9"]
  - nss: {"state_region_id": 30, "citation_id": 163, "regression_region_ids": [858, 859, 860, 861, 862, 863, 864, 865, 866, 867, 868, 869, 870, 871, 872, 873, 874, 875, 876, 877, 878, 879, 880, 881]}

## Equations

### W: West hydrologic region (NSS GC1675, regression region 354)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.131) | -0.8827287043442357 | | | | |
| log10(CONTDA) | 0.92 | mi2 | 0.6 to 2465.66 | | |
| log10(PRECIP) | 2.24 | in | 14.62 to 62.02 | | |
| log10(FOREST + 1) | -0.845 | percent | 20.4 to 99.04 | | |
| sep_log | 0.228556 | | | | |
| avp | 0.052 | | | | |
| model_error_variance | 0.05 | | | | |
| n_sites | 113 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 21.5) | 1.3324384599156054 | | | | |
| log10(CONTDA) | 0.806 | mi2 | 0.6 to 2465.66 | | |
| log10(PRECIP) | 1.32 | in | 14.62 to 62.02 | | |
| log10(FOREST + 1) | -0.904 | percent | 20.4 to 99.04 | | |
| sep_log | 0.226928 | | | | |
| avp | 0.051 | | | | |
| model_error_variance | 0.048 | | | | |
| n_sites | 113 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 63.5) | 1.8027737252919758 | | | | |
| log10(CONTDA) | 0.783 | mi2 | 0.6 to 2465.66 | | |
| log10(PRECIP) | 1.12 | in | 14.62 to 62.02 | | |
| log10(FOREST + 1) | -0.915 | percent | 20.4 to 99.04 | | |
| sep_log | 0.245569 | | | | |
| avp | 0.06 | | | | |
| model_error_variance | 0.056 | | | | |
| n_sites | 113 | | | | |

**Worked value.** At CONTDA = 38.46 mi2, PRECIP = 30.11 in, FOREST = 59.72 percent:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 240.4 | | |
| 0.01 | 890.7 | | |
| 0.002 | 1170 | | |

### NW: Northwest hydrologic region (WLS) (NSS GC1768, regression region 342)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 19.4) | 1.287801729930226 | | | | |
| log10(CONTDA) | 0.903 | mi2 | 2.43 to 1556.17 | | |
| sep_log | 0.331431 | | | | |
| avp | 0.11 | | | | |
| model_error_variance | 0.103 | | | | |
| n_sites | 32 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 371) | 2.569373909615046 | | | | |
| log10(CONTDA) | 0.695 | mi2 | 2.43 to 1556.17 | | |
| sep_log | 0.058794 | | | | |
| avp | 0.004 | | | | |
| model_error_variance | 0.0 | | | | |
| n_sites | 32 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1171) | 3.068556895072363 | | | | |
| log10(CONTDA) | 0.614 | mi2 | 2.43 to 1556.17 | | |
| sep_log | 0.082885 | | | | |
| avp | 0.007 | | | | |
| model_error_variance | 0.0 | | | | |
| n_sites | 32 | | | | |

**Worked value.** At CONTDA = 61.49 mi2:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 800 | | |
| 0.01 | 6495 | | |
| 0.002 | 1.469e+04 | | |

### NWF: Northwest Foothills hydrologic region (NSS GC1677, regression region 339)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.034) | -1.4685210829577449 | | | | |
| log10(CONTDA) | 0.447 | mi2 | 0.19 to 1238.09 | | |
| log10(PRECIP) | 2.39 | in | 10.13 to 23.36 | | |
| sep_log | 0.342078 | | | | |
| avp | 0.117 | | | | |
| model_error_variance | 0.103 | | | | |
| n_sites | 31 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 16.3) | 1.212187604403958 | | | | |
| log10(CONTDA) | 0.487 | mi2 | 0.19 to 1238.09 | | |
| log10(PRECIP) | 1.2 | in | 10.13 to 23.36 | | |
| sep_log | 0.260584 | | | | |
| avp | 0.068 | | | | |
| model_error_variance | 0.053 | | | | |
| n_sites | 31 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 76.6) | 1.8842287696326039 | | | | |
| log10(CONTDA) | 0.53 | mi2 | 0.19 to 1238.09 | | |
| log10(PRECIP) | 0.844 | in | 10.13 to 23.36 | | |
| sep_log | 0.33301 | | | | |
| avp | 0.111 | | | | |
| model_error_variance | 0.088 | | | | |
| n_sites | 31 | | | | |

**Worked value.** At CONTDA = 15.34 mi2, PRECIP = 15.38 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 79.13 | | |
| 0.01 | 1637 | | |
| 0.002 | 3270 | | |

### NEP: Northeast Plains hydrologic region (NSS GC1678, regression region 336)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 8.24) | 0.9159272116971158 | | | | |
| log10(CONTDA) | 0.685 | mi2 | 0.18 to 2747.31 | | |
| log10(EL5000 + 1) | -0.111 | percent | 0.0 to 30.52 | | |
| sep_log | 0.35029 | | | | |
| avp | 0.123 | | | | |
| model_error_variance | 0.114 | | | | |
| n_sites | 64 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 257) | 2.4099331233312946 | | | | |
| log10(CONTDA) | 0.565 | mi2 | 0.18 to 2747.31 | | |
| log10(EL5000 + 1) | -0.292 | percent | 0.0 to 30.52 | | |
| sep_log | 0.221407 | | | | |
| avp | 0.049 | | | | |
| model_error_variance | 0.042 | | | | |
| n_sites | 64 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 506) | 2.7041505168397992 | | | | |
| log10(CONTDA) | 0.535 | mi2 | 0.18 to 2747.31 | | |
| log10(EL5000 + 1) | -0.308 | percent | 0.0 to 30.52 | | |
| sep_log | 0.265381 | | | | |
| avp | 0.07 | | | | |
| model_error_variance | 0.061 | | | | |
| n_sites | 64 | | | | |

**Worked value.** At CONTDA = 22.24 mi2, EL5000 = 15.26 percent:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 50.62 | | |
| 0.01 | 656.8 | | |
| 0.002 | 1127 | | |

### ECP: East-Central Plains hydrologic region (NSS GC1679, regression region 313)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 25.7) | 1.4099331233312946 | | | | |
| log10(CONTDA) | 0.54 | mi2 | 0.11 to 2550.96 | | |
| log10(SLOP30_30M + 1) | 0.112 | percent | 0.0 to 31.87 | | |
| log10(ET0306MOD) | -4.28 | in/month | 0.9 to 1.57 | | |
| sep_log | 0.344981 | | | | |
| avp | 0.119 | | | | |
| model_error_variance | 0.111 | | | | |
| n_sites | 90 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 692) | 2.840106094456758 | | | | |
| log10(CONTDA) | 0.442 | mi2 | 0.11 to 2550.96 | | |
| log10(SLOP30_30M + 1) | 0.299 | percent | 0.0 to 31.87 | | |
| log10(ET0306MOD) | -3.32 | in/month | 0.9 to 1.57 | | |
| sep_log | 0.285518 | | | | |
| avp | 0.082 | | | | |
| model_error_variance | 0.072 | | | | |
| n_sites | 90 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1290) | 3.110589710299249 | | | | |
| log10(CONTDA) | 0.418 | mi2 | 0.11 to 2550.96 | | |
| log10(SLOP30_30M + 1) | 0.337 | percent | 0.0 to 31.87 | | |
| log10(ET0306MOD) | -2.98 | in/month | 0.9 to 1.57 | | |
| sep_log | 0.343039 | | | | |
| avp | 0.118 | | | | |
| model_error_variance | 0.105 | | | | |
| n_sites | 90 | | | | |

**Worked value.** At CONTDA = 16.75 mi2, SLOP30_30M = 15.94 percent, ET0306MOD = 1.189 in/month:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 77.05 | | |
| 0.01 | 3155 | | |
| 0.002 | 6491 | | |

### SEP: Southeast Plains hydrologic region (NSS GC1680, regression region 345)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 32) | 1.505149978319906 | | | | |
| log10(CONTDA) | 0.616 | mi2 | 0.1 to 1962.05 | | |
| log10(FOREST + 1) | -0.36 | percent | 0.0 to 57.64 | | |
| log10(ET0306MOD) | -2.33 | in/month | 0.96 to 1.67 | | |
| sep_log | 0.482948 | | | | |
| avp | 0.233 | | | | |
| model_error_variance | 0.217 | | | | |
| n_sites | 68 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 649) | 2.812244696800369 | | | | |
| log10(CONTDA) | 0.531 | mi2 | 0.1 to 1962.05 | | |
| log10(FOREST + 1) | -0.039 | percent | 0.0 to 57.64 | | |
| log10(ET0306MOD) | -4.22 | in/month | 0.96 to 1.67 | | |
| sep_log | 0.277632 | | | | |
| avp | 0.077 | | | | |
| model_error_variance | 0.067 | | | | |
| n_sites | 68 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1240) | 3.093421685162235 | | | | |
| log10(CONTDA) | 0.511 | mi2 | 0.1 to 1962.05 | | |
| log10(FOREST + 1) | 0.012 | percent | 0.0 to 57.64 | | |
| log10(ET0306MOD) | -4.68 | in/month | 0.96 to 1.67 | | |
| sep_log | 0.31316 | | | | |
| avp | 0.098 | | | | |
| model_error_variance | 0.085 | | | | |
| n_sites | 68 | | | | |

**Worked value.** At CONTDA = 14.01 mi2, FOREST = 28.82 percent, ET0306MOD = 1.266 in/month:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 27.66 | | |
| 0.01 | 853.5 | | |
| 0.002 | 1650 | | |

### UYCM: Upper Yellowstone-Central Mountain hydrologic region (NSS GC1681, regression region 351)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 4.73) | 0.6748611407378116 | | | | |
| log10(CONTDA) | 0.802 | mi2 | 0.39 to 2039.76 | | |
| log10(EL6000 + 1) | 0.194 | percent | 0.0 to 100.0 | | |
| sep_log | 0.389086 | | | | |
| avp | 0.151 | | | | |
| model_error_variance | 0.144 | | | | |
| n_sites | 91 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 189) | 2.2764618041732443 | | | | |
| log10(CONTDA) | 0.695 | mi2 | 0.39 to 2039.76 | | |
| log10(EL6000 + 1) | -0.199 | percent | 0.0 to 100.0 | | |
| sep_log | 0.271009 | | | | |
| avp | 0.073 | | | | |
| model_error_variance | 0.067 | | | | |
| n_sites | 91 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 384) | 2.584331224367531 | | | | |
| log10(CONTDA) | 0.668 | mi2 | 0.39 to 2039.76 | | |
| log10(EL6000 + 1) | -0.258 | percent | 0.0 to 100.0 | | |
| sep_log | 0.296449 | | | | |
| avp | 0.088 | | | | |
| model_error_variance | 0.079 | | | | |
| n_sites | 91 | | | | |

**Worked value.** At CONTDA = 28.2 mi2, EL6000 = 50 percent:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 147.6 | | |
| 0.01 | 880.2 | | |
| 0.002 | 1296 | | |

### SW: Southwest hydrologic region (NSS GC1682, regression region 348)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 2.49) | 0.3961993470957364 | | | | |
| log10(CONTDA) | 0.93 | mi2 | 0.42 to 2472.17 | | |
| log10(EL6000 + 1) | 0.095 | percent | 0.0 to 100.0 | | |
| sep_log | 0.350989 | | | | |
| avp | 0.123 | | | | |
| model_error_variance | 0.114 | | | | |
| n_sites | 48 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 238) | 2.376576957056512 | | | | |
| log10(CONTDA) | 0.696 | mi2 | 0.42 to 2472.17 | | |
| log10(EL6000 + 1) | -0.391 | percent | 0.0 to 100.0 | | |
| sep_log | 0.286495 | | | | |
| avp | 0.082 | | | | |
| model_error_variance | 0.073 | | | | |
| n_sites | 48 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2015-5019-F; Table 1-4; Table 3; Table 1-5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 655) | 2.816241299991783 | | | | |
| log10(CONTDA) | 0.649 | mi2 | 0.42 to 2472.17 | | |
| log10(EL6000 + 1) | -0.501 | percent | 0.0 to 100.0 | | |
| sep_log | 0.306392 | | | | |
| avp | 0.094 | | | | |
| model_error_variance | 0.083 | | | | |
| n_sites | 48 | | | | |

**Worked value.** At CONTDA = 32.22 mi2, EL6000 = 50 percent:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 91.41 | | |
| 0.01 | 573.6 | | |
| 0.002 | 870 | | |

### W-AC: West hydrologic region, active-channel width (SIR 2020-5142; NSS GC1850, regression region 879)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.676) | -0.17005330405836405 | | | | |
| log10(WACTCH) | 1.85 | ft | 3.0 to 213.0 | | |
| sep_log | 0.258485 | | | | |
| avp | 0.066 | | | | |
| model_error_variance | 0.065 | | | | |
| n_sites | 103 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 5.74) | 0.7589118923979735 | | | | |
| log10(WACTCH) | 1.57 | ft | 3.0 to 213.0 | | |
| sep_log | 0.261481 | | | | |
| avp | 0.068 | | | | |
| model_error_variance | 0.066 | | | | |
| n_sites | 103 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 9.03) | 0.9556877503135057 | | | | |
| log10(WACTCH) | 1.51 | ft | 3.0 to 213.0 | | |
| sep_log | 0.281942 | | | | |
| avp | 0.08 | | | | |
| model_error_variance | 0.077 | | | | |
| n_sites | 103 | | | | |

**Worked value.** At WACTCH = 25.28 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 266.1 | | |
| 0.01 | 914.7 | | |
| 0.002 | 1185 | | |

### W-BF: West hydrologic region, bankfull width (SIR 2020-5142; NSS GC1851, regression region 880)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.228) | -0.6420651529995461 | | | | |
| log10(WBANKFULL) | 2.0 | ft | 5.0 to 246.0 | | |
| sep_log | 0.299392 | | | | |
| avp | 0.09 | | | | |
| model_error_variance | 0.088 | | | | |
| n_sites | 100 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 2.4) | 0.38021124171160603 | | | | |
| log10(WBANKFULL) | 1.69 | ft | 5.0 to 246.0 | | |
| sep_log | 0.283211 | | | | |
| avp | 0.081 | | | | |
| model_error_variance | 0.078 | | | | |
| n_sites | 100 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 3.87) | 0.5877109650189114 | | | | |
| log10(WBANKFULL) | 1.63 | ft | 5.0 to 246.0 | | |
| sep_log | 0.301526 | | | | |
| avp | 0.091 | | | | |
| model_error_variance | 0.088 | | | | |
| n_sites | 100 | | | | |

**Worked value.** At WBANKFULL = 35.07 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 280.4 | | |
| 0.01 | 979.8 | | |
| 0.002 | 1276 | | |

### W-RS: West hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1852, regression region 881)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.6) | 0.2041199826559248 | | | | |
| log10(CHANWD_RS) | 1.63 | ft | 2.3 to 203.8 | | |
| sep_log | 0.419093 | | | | |
| avp | 0.175 | | | | |
| model_error_variance | 0.171 | | | | |
| n_sites | 103 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 11.7) | 1.0681858617461617 | | | | |
| log10(CHANWD_RS) | 1.4 | ft | 2.3 to 203.8 | | |
| sep_log | 0.354197 | | | | |
| avp | 0.125 | | | | |
| model_error_variance | 0.122 | | | | |
| n_sites | 103 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 18.1) | 1.2576785748691846 | | | | |
| log10(CHANWD_RS) | 1.35 | ft | 2.3 to 203.8 | | |
| sep_log | 0.351794 | | | | |
| avp | 0.124 | | | | |
| model_error_variance | 0.12 | | | | |
| n_sites | 103 | | | | |

**Worked value.** At CHANWD_RS = 21.65 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 240.4 | | |
| 0.01 | 866.6 | | |
| 0.002 | 1150 | | |

### NW-AC: Northwest hydrologic region, active-channel width (SIR 2020-5142; NSS GC1838, regression region 867)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.22) | 0.08635983067474821 | | | | |
| log10(WACTCH) | 1.71 | ft | 9.5 to 234.5 | | |
| sep_log | 0.27166 | | | | |
| avp | 0.074 | | | | |
| model_error_variance | 0.071 | | | | |
| n_sites | 28 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 124) | 2.093421685162235 | | | | |
| log10(WACTCH) | 1.08 | ft | 9.5 to 234.5 | | |
| sep_log | 0.109006 | | | | |
| avp | 0.012 | | | | |
| model_error_variance | 0.009 | | | | |
| n_sites | 28 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 454) | 2.6570558528571038 | | | | |
| log10(WACTCH) | 0.952 | ft | 9.5 to 234.5 | | |
| sep_log | 0.113141 | | | | |
| avp | 0.013 | | | | |
| model_error_variance | 0.007 | | | | |
| n_sites | 28 | | | | |

**Worked value.** At WACTCH = 47.2 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 888.8 | | |
| 0.01 | 7967 | | |
| 0.002 | 1.781e+04 | | |

### NW-BF: Northwest hydrologic region, bankfull width (SIR 2020-5142; NSS GC1839, regression region 868)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.513) | -0.2898826348881837 | | | | |
| log10(WBANKFULL) | 1.8 | ft | 11.5 to 273.5 | | |
| sep_log | 0.296941 | | | | |
| avp | 0.089 | | | | |
| model_error_variance | 0.085 | | | | |
| n_sites | 28 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 78.9) | 1.8970770032094204 | | | | |
| log10(WBANKFULL) | 1.12 | ft | 11.5 to 273.5 | | |
| sep_log | 0.149623 | | | | |
| avp | 0.022 | | | | |
| model_error_variance | 0.018 | | | | |
| n_sites | 28 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 316) | 2.499687082618404 | | | | |
| log10(WBANKFULL) | 0.98 | ft | 11.5 to 273.5 | | |
| sep_log | 0.124229 | | | | |
| avp | 0.015 | | | | |
| model_error_variance | 0.009 | | | | |
| n_sites | 28 | | | | |

**Worked value.** At WBANKFULL = 56.08 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 721.1 | | |
| 0.01 | 7174 | | |
| 0.002 | 1.635e+04 | | |

### NW-RS: Northwest hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1840, regression region 869)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 2.45) | 0.3891660843645325 | | | | |
| log10(CHANWD_RS) | 1.55 | ft | 8.9 to 257.2 | | |
| sep_log | 0.354197 | | | | |
| avp | 0.126 | | | | |
| model_error_variance | 0.12 | | | | |
| n_sites | 30 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 178) | 2.250420002308894 | | | | |
| log10(CHANWD_RS) | 0.983 | ft | 8.9 to 257.2 | | |
| sep_log | 0.197009 | | | | |
| avp | 0.039 | | | | |
| model_error_variance | 0.034 | | | | |
| n_sites | 30 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 713) | 2.8530895298518657 | | | | |
| log10(CHANWD_RS) | 0.834 | ft | 8.9 to 257.2 | | |
| sep_log | 0.113141 | | | | |
| avp | 0.013 | | | | |
| model_error_variance | 0.006 | | | | |
| n_sites | 30 | | | | |

**Worked value.** At CHANWD_RS = 47.84 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 983.7 | | |
| 0.01 | 7974 | | |
| 0.002 | 1.795e+04 | | |

### NWF-AC: Northwest Foothills hydrologic region, active-channel width (SIR 2020-5142; NSS GC1835, regression region 864)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 3.39) | 0.5301996982030822 | | | | |
| log10(WACTCH) | 1.38 | ft | 1.0 to 77.0 | | |
| sep_log | 0.322283 | | | | |
| avp | 0.104 | | | | |
| model_error_variance | 0.092 | | | | |
| n_sites | 23 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 169) | 2.2278867046136734 | | | | |
| log10(WACTCH) | 1.08 | ft | 1.0 to 77.0 | | |
| sep_log | 0.318798 | | | | |
| avp | 0.102 | | | | |
| model_error_variance | 0.083 | | | | |
| n_sites | 23 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 355) | 2.550228353055094 | | | | |
| log10(WACTCH) | 1.08 | ft | 1.0 to 77.0 | | |
| sep_log | 0.38674 | | | | |
| avp | 0.149 | | | | |
| model_error_variance | 0.122 | | | | |
| n_sites | 23 | | | | |

**Worked value.** At WACTCH = 8.775 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 67.9 | | |
| 0.01 | 1764 | | |
| 0.002 | 3706 | | |

### NWF-BF: Northwest Foothills hydrologic region, bankfull width (SIR 2020-5142; NSS GC1836, regression region 865)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.926) | -0.033389013318065645 | | | | |
| log10(WBANKFULL) | 1.58 | ft | 3.5 to 93.5 | | |
| sep_log | 0.371858 | | | | |
| avp | 0.138 | | | | |
| model_error_variance | 0.124 | | | | |
| n_sites | 23 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 67.6) | 1.829946695941636 | | | | |
| log10(WBANKFULL) | 1.2 | ft | 3.5 to 93.5 | | |
| sep_log | 0.353397 | | | | |
| avp | 0.125 | | | | |
| model_error_variance | 0.104 | | | | |
| n_sites | 23 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 141) | 2.1492191126553797 | | | | |
| log10(WBANKFULL) | 1.21 | ft | 3.5 to 93.5 | | |
| sep_log | 0.412426 | | | | |
| avp | 0.17 | | | | |
| model_error_variance | 0.141 | | | | |
| n_sites | 23 | | | | |

**Worked value.** At WBANKFULL = 18.09 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 89.82 | | |
| 0.01 | 2182 | | |
| 0.002 | 4685 | | |

### NWF-RS: Northwest Foothills hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1837, regression region 866)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 2.35) | 0.37106786227173627 | | | | |
| log10(CHANWD_RS) | 1.42 | ft | 2.3 to 99.0 | | |
| sep_log | 0.419093 | | | | |
| avp | 0.175 | | | | |
| model_error_variance | 0.162 | | | | |
| n_sites | 30 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 112) | 2.0492180226701815 | | | | |
| log10(CHANWD_RS) | 1.14 | ft | 2.3 to 99.0 | | |
| sep_log | 0.421284 | | | | |
| avp | 0.178 | | | | |
| model_error_variance | 0.157 | | | | |
| n_sites | 30 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 213) | 2.3283796034387376 | | | | |
| log10(CHANWD_RS) | 1.16 | ft | 2.3 to 99.0 | | |
| sep_log | 0.48058 | | | | |
| avp | 0.231 | | | | |
| model_error_variance | 0.203 | | | | |
| n_sites | 30 | | | | |

**Worked value.** At CHANWD_RS = 15.09 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 110.9 | | |
| 0.01 | 2471 | | |
| 0.002 | 4962 | | |

### NEP-AC: Northeast Plains hydrologic region, active-channel width (SIR 2020-5142; NSS GC1832, regression region 861)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 2.34) | 0.3692158574101428 | | | | |
| log10(WACTCH) | 1.52 | ft | 1.5 to 133.0 | | |
| sep_log | 0.476981 | | | | |
| avp | 0.227 | | | | |
| model_error_variance | 0.215 | | | | |
| n_sites | 46 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 87.8) | 1.9434945159061026 | | | | |
| log10(WACTCH) | 1.31 | ft | 1.5 to 133.0 | | |
| sep_log | 0.354197 | | | | |
| avp | 0.126 | | | | |
| model_error_variance | 0.115 | | | | |
| n_sites | 46 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 177) | 2.247973266361807 | | | | |
| log10(WACTCH) | 1.26 | ft | 1.5 to 133.0 | | |
| sep_log | 0.374383 | | | | |
| avp | 0.141 | | | | |
| model_error_variance | 0.128 | | | | |
| n_sites | 46 | | | | |

**Worked value.** At WACTCH = 14.12 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 130.9 | | |
| 0.01 | 2817 | | |
| 0.002 | 4975 | | |

### NEP-BF: Northeast Plains hydrologic region, bankfull width (SIR 2020-5142; NSS GC1833, regression region 862)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.855) | -0.06803388527182737 | | | | |
| log10(WBANKFULL) | 1.59 | ft | 2.8 to 169.0 | | |
| sep_log | 0.506174 | | | | |
| avp | 0.256 | | | | |
| model_error_variance | 0.243 | | | | |
| n_sites | 44 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 35.4) | 1.5490032620257879 | | | | |
| log10(WBANKFULL) | 1.37 | ft | 2.8 to 169.0 | | |
| sep_log | 0.39156 | | | | |
| avp | 0.152 | | | | |
| model_error_variance | 0.141 | | | | |
| n_sites | 44 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 79.2) | 1.8987251815894934 | | | | |
| log10(WBANKFULL) | 1.29 | ft | 2.8 to 169.0 | | |
| sep_log | 0.414664 | | | | |
| avp | 0.172 | | | | |
| model_error_variance | 0.158 | | | | |
| n_sites | 44 | | | | |

**Worked value.** At WBANKFULL = 21.75 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 114.4 | | |
| 0.01 | 2406 | | |
| 0.002 | 4208 | | |

### NEP-RS: Northeast Plains hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1834, regression region 863)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.18) | 0.07188200730612536 | | | | |
| log10(CHANWD_RS) | 1.58 | ft | 2.4 to 99.4 | | |
| sep_log | 0.545424 | | | | |
| avp | 0.297 | | | | |
| model_error_variance | 0.285 | | | | |
| n_sites | 61 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 68.2) | 1.833784374656479 | | | | |
| log10(CHANWD_RS) | 1.24 | ft | 2.4 to 99.4 | | |
| sep_log | 0.410172 | | | | |
| avp | 0.168 | | | | |
| model_error_variance | 0.158 | | | | |
| n_sites | 61 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 147) | 2.167317334748176 | | | | |
| log10(CHANWD_RS) | 1.17 | ft | 2.4 to 99.4 | | |
| sep_log | 0.421284 | | | | |
| avp | 0.179 | | | | |
| model_error_variance | 0.167 | | | | |
| n_sites | 61 | | | | |

**Worked value.** At CHANWD_RS = 15.45 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 89.2 | | |
| 0.01 | 2033 | | |
| 0.002 | 3617 | | |

### ECP-AC: East-Central Plains hydrologic region, active-channel width (SIR 2020-5142; NSS GC1829, regression region 858)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 4.28) | 0.631443769013172 | | | | |
| log10(WACTCH) | 1.35 | ft | 2.0 to 91.0 | | |
| sep_log | 0.419093 | | | | |
| avp | 0.177 | | | | |
| model_error_variance | 0.169 | | | | |
| n_sites | 80 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 175) | 2.2430380486862944 | | | | |
| log10(WACTCH) | 1.14 | ft | 2.0 to 91.0 | | |
| sep_log | 0.354994 | | | | |
| avp | 0.126 | | | | |
| model_error_variance | 0.118 | | | | |
| n_sites | 80 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 348) | 2.5415792439465807 | | | | |
| log10(WACTCH) | 1.11 | ft | 2.0 to 91.0 | | |
| sep_log | 0.400998 | | | | |
| avp | 0.16 | | | | |
| model_error_variance | 0.15 | | | | |
| n_sites | 80 | | | | |

**Worked value.** At WACTCH = 13.49 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 143.5 | | |
| 0.01 | 3398 | | |
| 0.002 | 6250 | | |

### ECP-BF: East-Central Plains hydrologic region, bankfull width (SIR 2020-5142; NSS GC1830, regression region 859)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.53) | 0.1846914308175988 | | | | |
| log10(WBANKFULL) | 1.44 | ft | 3.5 to 220.0 | | |
| sep_log | 0.410172 | | | | |
| avp | 0.168 | | | | |
| model_error_variance | 0.161 | | | | |
| n_sites | 80 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 75.2) | 1.8762178405916423 | | | | |
| log10(WBANKFULL) | 1.2 | ft | 3.5 to 220.0 | | |
| sep_log | 0.352863 | | | | |
| avp | 0.124 | | | | |
| model_error_variance | 0.117 | | | | |
| n_sites | 80 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 158) | 2.1986570869544226 | | | | |
| log10(WBANKFULL) | 1.16 | ft | 3.5 to 220.0 | | |
| sep_log | 0.400998 | | | | |
| avp | 0.161 | | | | |
| model_error_variance | 0.151 | | | | |
| n_sites | 80 | | | | |

**Worked value.** At WBANKFULL = 27.75 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 183.2 | | |
| 0.01 | 4056 | | |
| 0.002 | 7462 | | |

### ECP-RS: East-Central Plains hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1831, regression region 860)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 2.18) | 0.33845649360460484 | | | | |
| log10(CHANWD_RS) | 1.53 | ft | 2.7 to 47.4 | | |
| sep_log | 0.487641 | | | | |
| avp | 0.238 | | | | |
| model_error_variance | 0.23 | | | | |
| n_sites | 89 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 132) | 2.12057393120585 | | | | |
| log10(CHANWD_RS) | 1.15 | ft | 2.7 to 47.4 | | |
| sep_log | 0.432017 | | | | |
| avp | 0.187 | | | | |
| model_error_variance | 0.178 | | | | |
| n_sites | 89 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 320) | 2.505149978319906 | | | | |
| log10(CHANWD_RS) | 1.04 | ft | 2.7 to 47.4 | | |
| sep_log | 0.469643 | | | | |
| avp | 0.22 | | | | |
| model_error_variance | 0.208 | | | | |
| n_sites | 89 | | | | |

**Worked value.** At CHANWD_RS = 11.31 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 89.18 | | |
| 0.01 | 2148 | | |
| 0.002 | 3988 | | |

### SEP-AC: Southeast Plains hydrologic region, active-channel width (SIR 2020-5142; NSS GC1841, regression region 870)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.85) | 0.26717172840301384 | | | | |
| log10(WACTCH) | 1.66 | ft | 1.5 to 119.0 | | |
| sep_log | 0.343396 | | | | |
| avp | 0.118 | | | | |
| model_error_variance | 0.112 | | | | |
| n_sites | 59 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 75.5) | 1.8779469516291882 | | | | |
| log10(WACTCH) | 1.28 | ft | 1.5 to 119.0 | | |
| sep_log | 0.316458 | | | | |
| avp | 0.1 | | | | |
| model_error_variance | 0.093 | | | | |
| n_sites | 59 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 163) | 2.2121876044039577 | | | | |
| log10(WACTCH) | 1.2 | ft | 1.5 to 119.0 | | |
| sep_log | 0.37689 | | | | |
| avp | 0.143 | | | | |
| model_error_variance | 0.134 | | | | |
| n_sites | 59 | | | | |

**Worked value.** At WACTCH = 13.36 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 136.8 | | |
| 0.01 | 2084 | | |
| 0.002 | 3657 | | |

### SEP-BF: Southeast Plains hydrologic region, bankfull width (SIR 2020-5142; NSS GC1842, regression region 871)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.702) | -0.15366288787019475 | | | | |
| log10(WBANKFULL) | 1.63 | ft | 3.8 to 131.0 | | |
| sep_log | 0.405617 | | | | |
| avp | 0.164 | | | | |
| model_error_variance | 0.157 | | | | |
| n_sites | 60 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 28.6) | 1.4563660331290431 | | | | |
| log10(WBANKFULL) | 1.37 | ft | 3.8 to 131.0 | | |
| sep_log | 0.319963 | | | | |
| avp | 0.102 | | | | |
| model_error_variance | 0.095 | | | | |
| n_sites | 60 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 61.3) | 1.787460474518415 | | | | |
| log10(WBANKFULL) | 1.31 | ft | 3.8 to 131.0 | | |
| sep_log | 0.369314 | | | | |
| avp | 0.136 | | | | |
| model_error_variance | 0.127 | | | | |
| n_sites | 60 | | | | |

**Worked value.** At WBANKFULL = 22.31 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 110.8 | | |
| 0.01 | 2013 | | |
| 0.002 | 3581 | | |

### SEP-RS: Southeast Plains hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1843, regression region 872)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.36) | 0.13353890837021754 | | | | |
| log10(CHANWD_RS) | 1.61 | ft | 2.4 to 120.3 | | |
| sep_log | 0.619618 | | | | |
| avp | 0.384 | | | | |
| model_error_variance | 0.371 | | | | |
| n_sites | 66 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 77.9) | 1.8915374576725645 | | | | |
| log10(CHANWD_RS) | 1.15 | ft | 2.4 to 120.3 | | |
| sep_log | 0.476981 | | | | |
| avp | 0.227 | | | | |
| model_error_variance | 0.217 | | | | |
| n_sites | 66 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 186) | 2.2695129442179165 | | | | |
| log10(CHANWD_RS) | 1.04 | ft | 2.4 to 120.3 | | |
| sep_log | 0.501244 | | | | |
| avp | 0.25 | | | | |
| model_error_variance | 0.238 | | | | |
| n_sites | 66 | | | | |

**Worked value.** At CHANWD_RS = 16.99 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 130.1 | | |
| 0.01 | 2024 | | |
| 0.002 | 3539 | | |

### UYCM-AC: Upper Yellowstone-Central Mountain hydrologic region, active-channel width (SIR 2020-5142; NSS GC1847, regression region 876)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.911) | -0.040481623027001735 | | | | |
| log10(WACTCH) | 1.76 | ft | 1.0 to 150.0 | | |
| sep_log | 0.280031 | | | | |
| avp | 0.078 | | | | |
| model_error_variance | 0.075 | | | | |
| n_sites | 83 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 96.8) | 1.9858753573083936 | | | | |
| log10(WACTCH) | 0.962 | ft | 1.0 to 150.0 | | |
| sep_log | 0.332841 | | | | |
| avp | 0.111 | | | | |
| model_error_variance | 0.104 | | | | |
| n_sites | 83 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 235) | 2.3710678622717363 | | | | |
| log10(WACTCH) | 0.823 | ft | 1.0 to 150.0 | | |
| sep_log | 0.38674 | | | | |
| avp | 0.15 | | | | |
| model_error_variance | 0.141 | | | | |
| n_sites | 83 | | | | |

**Worked value.** At WACTCH = 12.25 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 74.93 | | |
| 0.01 | 1078 | | |
| 0.002 | 1848 | | |

### UYCM-BF: Upper Yellowstone-Central Mountain hydrologic region, bankfull width (SIR 2020-5142; NSS GC1848, regression region 877)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.266) | -0.575118363368933 | | | | |
| log10(WBANKFULL) | 1.96 | ft | 2.5 to 170.0 | | |
| sep_log | 0.336763 | | | | |
| avp | 0.113 | | | | |
| model_error_variance | 0.11 | | | | |
| n_sites | 81 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 44.5) | 1.6483600109809315 | | | | |
| log10(WBANKFULL) | 1.09 | ft | 2.5 to 170.0 | | |
| sep_log | 0.34694 | | | | |
| avp | 0.121 | | | | |
| model_error_variance | 0.114 | | | | |
| n_sites | 81 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 122) | 2.0863598306747484 | | | | |
| log10(WBANKFULL) | 0.93 | ft | 2.5 to 170.0 | | |
| sep_log | 0.398663 | | | | |
| avp | 0.159 | | | | |
| model_error_variance | 0.15 | | | | |
| n_sites | 81 | | | | |

**Worked value.** At WBANKFULL = 20.62 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 100.2 | | |
| 0.01 | 1205 | | |
| 0.002 | 2035 | | |

### UYCM-RS: Upper Yellowstone-Central Mountain hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1849, regression region 878)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.945) | -0.024568191490737076 | | | | |
| log10(CHANWD_RS) | 1.72 | ft | 2.3 to 191.9 | | |
| sep_log | 0.492822 | | | | |
| avp | 0.244 | | | | |
| model_error_variance | 0.238 | | | | |
| n_sites | 90 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 112) | 2.0492180226701815 | | | | |
| log10(CHANWD_RS) | 0.897 | ft | 2.3 to 191.9 | | |
| sep_log | 0.410172 | | | | |
| avp | 0.169 | | | | |
| model_error_variance | 0.161 | | | | |
| n_sites | 90 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 276) | 2.4409090820652177 | | | | |
| log10(CHANWD_RS) | 0.757 | ft | 2.3 to 191.9 | | |
| sep_log | 0.438283 | | | | |
| avp | 0.192 | | | | |
| model_error_variance | 0.182 | | | | |
| n_sites | 90 | | | | |

**Worked value.** At CHANWD_RS = 21.01 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 177.8 | | |
| 0.01 | 1720 | | |
| 0.002 | 2767 | | |

### SW-AC: Southwest hydrologic region, active-channel width (SIR 2020-5142; NSS GC1844, regression region 873)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.674) | -0.17134010346468015 | | | | |
| log10(WACTCH) | 1.82 | ft | 1.8 to 223.0 | | |
| sep_log | 0.260817 | | | | |
| avp | 0.069 | | | | |
| model_error_variance | 0.066 | | | | |
| n_sites | 47 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 29.9) | 1.4756711883244296 | | | | |
| log10(WACTCH) | 1.13 | ft | 1.8 to 223.0 | | |
| sep_log | 0.326025 | | | | |
| avp | 0.107 | | | | |
| model_error_variance | 0.101 | | | | |
| n_sites | 47 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 2; Table 1; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 66.8) | 1.8247764624755456 | | | | |
| log10(WACTCH) | 0.995 | ft | 1.8 to 223.0 | | |
| sep_log | 0.38185 | | | | |
| avp | 0.146 | | | | |
| model_error_variance | 0.137 | | | | |
| n_sites | 47 | | | | |

**Worked value.** At WACTCH = 20.03 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 157.7 | | |
| 0.01 | 884.2 | | |
| 0.002 | 1318 | | |

### SW-BF: Southwest hydrologic region, bankfull width (SIR 2020-5142; NSS GC1845, regression region 874)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.206) | -0.6861327796308466 | | | | |
| log10(WBANKFULL) | 2.01 | ft | 3.5 to 260.0 | | |
| sep_log | 0.296019 | | | | |
| avp | 0.087 | | | | |
| model_error_variance | 0.084 | | | | |
| n_sites | 47 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 14) | 1.146128035678238 | | | | |
| log10(WBANKFULL) | 1.26 | ft | 3.5 to 260.0 | | |
| sep_log | 0.331148 | | | | |
| avp | 0.109 | | | | |
| model_error_variance | 0.103 | | | | |
| n_sites | 47 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 3; Table 1; Table 8

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 33.8) | 1.5289167002776547 | | | | |
| log10(WBANKFULL) | 1.11 | ft | 3.5 to 260.0 | | |
| sep_log | 0.384304 | | | | |
| avp | 0.148 | | | | |
| model_error_variance | 0.139 | | | | |
| n_sites | 47 | | | | |

**Worked value.** At WBANKFULL = 30.17 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 194 | | |
| 0.01 | 1024 | | |
| 0.002 | 1483 | | |

### SW-RS: Southwest hydrologic region, channel width from aerial photographs (SIR 2020-5142; NSS GC1846, regression region 875)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.46) | 0.1643528557844371 | | | | |
| log10(CHANWD_RS) | 1.51 | ft | 2.6 to 219.2 | | |
| sep_log | 0.484133 | | | | |
| avp | 0.234 | | | | |
| model_error_variance | 0.225 | | | | |
| n_sites | 46 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 52.4) | 1.7193312869837267 | | | | |
| log10(CHANWD_RS) | 0.907 | ft | 2.6 to 219.2 | | |
| sep_log | 0.405617 | | | | |
| avp | 0.164 | | | | |
| model_error_variance | 0.155 | | | | |
| n_sites | 46 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2020-5142; Table 4; Table 1; Table 9

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 111) | 2.0453229787866576 | | | | |
| log10(CHANWD_RS) | 0.792 | ft | 2.6 to 219.2 | | |
| sep_log | 0.43412 | | | | |
| avp | 0.188 | | | | |
| model_error_variance | 0.177 | | | | |
| n_sites | 46 | | | | |

**Worked value.** At CHANWD_RS = 23.87 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 175.8 | | |
| 0.01 | 931.2 | | |
| 0.002 | 1370 | | |

## Judgment calls stored with the state

### notes

- BASIN-CHARACTERISTICS METHOD (regions W, NW, NWF, NEP, ECP, SEP, UYCM, SW). Transcribed from SIR 2015-5019-F ver. 1.1 (February 2018). Equations, n, model error variance (sigma_delta^2), MVP and SEP from Table 1-4 and covariance matrices [X^T Lambda^-1 X]^-1 from Table 1-5, both in sir20155019F_tables.xlsx (the PDF only lists the appendix tables); variable limits from Table 3 (report p. 12). Table 1-4 and Table 3 were double-entered (hand transcription vs. a regex parse of the workbook's equation strings and of pdftotext -table output): 696 cells, 0 disagreements; all 80 NSS equation strings (Montana, citation 88) carry the same coefficients. Regions and NSS codes: W GC1675, NW GC1768, NWF GC1677, NEP GC1678, ECP GC1679, SEP GC1680, UYCM GC1681, SW GC1682 (there is no GC1676 in NSS; the Northwest region is GC1768). Variables use NSS codes: CONTDA (report A, contributing drainage area, mi2; the drainage variable is CONTDA, not DRNAREA), PRECIP (P, in.), FOREST (F, percent), EL5000 and EL6000 (E5000, E6000, percent of basin above 5,000/6,000 ft), SLOP30_30M (SLP30, percent), ET0306MOD (ETSPR, mean March-June evapotranspiration, in. per month). Transforms: A, P and ETSPR log10; terms printed as (X + 1)^b use log10_plus1. Intercept = log10 of the printed coefficient. Units: model_error_variance and avp are Table 1-4's sigma_delta^2 and MVP (mean variance of prediction), log10 units squared, as printed. sep_log is Table 1-4's SEP (percent) converted as sqrt(ln(1 + (SEP/100)^2)) / ln(10); SEM and pseudo/adjusted R2 are not stored. n_sites is Table 1-4's n, which is smaller for Q66.7 in several regions (Table 1-4 footnote 1). Covariance order and basis (intercept, then the variables in printed-equation order, all in the transformed basis) is confirmed two ways: the report's Case 1 worked example (p. 21, Southeast Plains Q1: x0 = [1, log A, log(F+1), log ETSPR], x0'Ux0 = 0.00924) and, for every region and AEP, MEV + mean x'Ux over the region's gages in Table 1-3 reproduces Table 1-4's MVP within 0.0013 (MVP is printed to 3 decimals). The Northwest region was fit by weighted least squares, not GLS (ver. 1.1 changed it; Table 1-4 footnote 3, Table 1-5 footnote 2): its model error variance is printed 0.000 for Q4 through Q0.2 and is stored as 0.0, so its site-specific prediction variance is x'Ux alone; its covariance entries are printed to fewer digits than the GLS regions'. Report inconsistency (not in this file): the Case 3 example (p. 24) evaluates the East-Central Plains Q2 equation with a = 433, but Table 1-4 and NSS give 497; Table 1-4 is used. CHANNEL-WIDTH METHODS (regions '<region>-AC', '-BF', '-RS'). Source: Chase, Sando, Armstrong and McCarthy, 2021, SIR 2020-5142 ver. 1.1 (September 2021; the version history revises five exponents in Tables 2 and 4, all as stored). For each of the 8 hydrologic regions and 10 AEPs, one equation per method: AC active-channel width (Table 2, NSS code WACTCH), BF bankfull width (Table 3, WBANKFULL) and RS channel width measured from aerial photographs (Table 4, CHANWD_RS), all in feet, of the form Q = K W^b (eq. 4), stored as intercept = log10(K) and the width log10. Width limits are Table 1's (NSS's are identical). The schema has no method tag and StateLibrary.equation looks up by region code alone, so each method gets its own region code, the hydrologic-region code plus '-AC', '-BF' or '-RS' (NSS GC1829-GC1852, regression regions 858-881, citation 163; each region_name names its NSS code); the basin-characteristics codes are unchanged. Error statistics: the channel-width regressions add a measurement error variance (MEV) for the measured width, and the report's site SEP is sqrt(sigma_delta^2 + MEV + x'Ux) (pp. 41-44), so model_error_variance stores sigma_delta^2 + MEV and evaluate()'s site-specific interval is the report's. MVP excludes MEV (on all 240 rows the SEP converted to log units squared equals MVP + MEV to the printed rounding, within 0.0016), so avp stores MVP + MEV; sep_log is the SEP converted as sqrt(ln(1 + (SEP/100)^2)) / ln(10). n_sites is each table's n (smaller for Q66.7 in several regions). The Northwest region is WLS: its sigma_delta^2 is printed 0.000 at several AEPs, so there model_error_variance is MEV alone. Covariance [X^T Lambda^-1 X]^-1 from Tables 7 (AC), 8 (BF) and 9 (RS), intercept then log10(width), as printed; both triangles are printed and every matrix is symmetric. Tables 1-4, 6 and 7-9 were double-entered (hand transcription from rendered pages vs. a regex parse of pdftotext -table output): 3,648 cells, 0 disagreements; all 240 NSS equation strings (citation 163) carry the same K and b. Table 6's cross-correlations between methods' residuals are stored under the top-level key 'cross_correlations' (outside the equation schema, which the library ignores) and used by flowfreq.regression.montana.estimate_weighted, which combines two or three methods at a site by the report's eqs. 5-12 (Parrett and Johnson, 2004); evaluate_weighted cannot, as its weights are fixed fractions. The report's worked examples reproduce (examples 1-3: 432 cfs SEPz 0.217; 415 and 257 cfs, area-weighted 358; 44.7 cfs SEPz 0.543) to the report's own intermediate rounding. Report inconsistencies (not in this file): example 3 calls Q66.7 the '1.5-percent AEP' flood; example 1 prints weights 0.623, 0.332, 0.045 computed from A, B and C rounded to 3 decimals (the system is ill-conditioned; unrounded weights are 0.624, 0.356, 0.019 with the same Z and SEPz); example 1's basin-characteristics estimate is 551 from rounded factors (558 unrounded). NSS discrepancy: its ASEp for NWF active-channel Q10 is 65.5, Table 2 prints 65.6. A basin in two regions is averaged in flow, not in log, by the drainage area in each (SIR 2015-5019-F, p. 13, and its example on p. 23: 0.36 x 339 + 0.64 x 420 = 391 ft3/s at the 10-percent AEP, 389 in log; SIR 2020-5142, p. 38, says the same of the channel-width equations), so weighting_space is 'linear'. Both reports add that for a basin with its upstream part in the Northwest region and its downstream part in the Northwest Foothills this weighting is appropriate only for AEPs greater than 4 percent, because large peaks attenuate downstream there; the library does not check for that pair. A caller's weighting_space overrides it.

### cross_correlations

- {"source": "SIR 2020-5142 ver. 1.1, Table 6 (report pp. 28-29)", "description": "Cross-correlation coefficients between regression residuals of pairs of estimation methods, by hydrologic region and AEP. BC is the basin-characteristics method (this file's regions W, NW, ..., SW; SIR 2015-5019-F); AC, BF and RS are the channel-width methods (regions '<region>-AC', '-BF', '-RS'). Used by flowfreq.regression.montana to weight combined estimates (report eqs. 5-12). Not part of the equation schema; flowfreq.regression.library ignores this key.", "pairs": ["BC,AC", "BC,BF", "BC,RS", "AC,BF", "AC,RS", "BF,RS"], "regions": {"W": {"0.667": {"BC,AC": "0.37", "BC,BF": "0.299", "BC,RS": "0.453", "AC,BF": "0.842", "AC,RS": "0.566", "BF,RS": "0.536"}, "0.5": {"BC,AC": "0.357", "BC,BF": "0.287", "BC,RS": "0.442", "AC,BF": "0.833", "AC,RS": "0.546", "BF,RS": "0.517"}, "0.429": {"BC,AC": "0.352", "BC,BF": "0.284", "BC,RS": "0.436", "AC,BF": "0.831", "AC,RS": "0.539", "BF,RS": "0.511"}, "0.2": {"BC,AC": "0.373", "BC,BF": "0.31", "BC,RS": "0.43", "AC,BF": "0.839", "AC,RS": "0.531", "BF,RS": "0.506"}, "0.1": {"BC,AC": "0.403", "BC,BF": "0.348", "BC,RS": "0.434", "AC,BF": "0.852", "AC,RS": "0.538", "BF,RS": "0.517"}, "0.04": {"BC,AC": "0.462", "BC,BF": "0.415", "BC,RS": "0.455", "AC,BF": "0.875", "AC,RS": "0.564", "BF,RS": "0.547"}, "0.02": {"BC,AC": "0.509", "BC,BF": "0.468", "BC,RS": "0.477", "AC,BF": "0.892", "AC,RS": "0.589", "BF,RS": "0.575"}, "0.01": {"BC,AC": "0.553", "BC,BF": "0.518", "BC,RS": "0.502", "AC,BF": "0.907", "AC,RS": "0.618", "BF,RS": "0.605"}, "0.005": {"BC,AC": "0.594", "BC,BF": "0.565", "BC,RS": "0.531", "AC,BF": "0.92", "AC,RS": "0.648", "BF,RS": "0.637"}, "0.002": {"BC,AC": "0.644", "BC,BF": "0.621", "BC,RS": "0.57", "AC,BF": "0.934", "AC,RS": "0.687", "BF,RS": "0.678"}}, "NW": {"0.667": {"BC,AC": "0.437", "BC,BF": "0.433", "BC,RS": "0.327", "AC,BF": "0.925", "AC,RS": "0.558", "BF,RS": "0.466"}, "0.5": {"BC,AC": "0.316", "BC,BF": "0.317", "BC,RS": "0.182", "AC,BF": "0.927", "AC,RS": "0.53", "BF,RS": "0.437"}, "0.429": {"BC,AC": "0.276", "BC,BF": "0.28", "BC,RS": "0.133", "AC,BF": "0.931", "AC,RS": "0.533", "BF,RS": "0.443"}, "0.2": {"BC,AC": "0.156", "BC,BF": "0.18", "BC,RS": "0.014", "AC,BF": "0.945", "AC,RS": "0.586", "BF,RS": "0.514"}, "0.1": {"BC,AC": "0.111", "BC,BF": "0.152", "BC,RS": "0.009", "AC,BF": "0.955", "AC,RS": "0.648", "BF,RS": "0.589"}, "0.04": {"BC,AC": "0.15", "BC,BF": "0.204", "BC,RS": "0.111", "AC,BF": "0.965", "AC,RS": "0.729", "BF,RS": "0.683"}, "0.02": {"BC,AC": "0.292", "BC,BF": "0.344", "BC,RS": "0.277", "AC,BF": "0.973", "AC,RS": "0.788", "BF,RS": "0.751"}, "0.01": {"BC,AC": "0.466", "BC,BF": "0.505", "BC,RS": "0.45", "AC,BF": "0.979", "AC,RS": "0.84", "BF,RS": "0.812"}, "0.005": {"BC,AC": "0.624", "BC,BF": "0.648", "BC,RS": "0.597", "AC,BF": "0.985", "AC,RS": "0.884", "BF,RS": "0.863"}, "0.002": {"BC,AC": "0.772", "BC,BF": "0.784", "BC,RS": "0.739", "AC,BF": "0.99", "AC,RS": "0.926", "BF,RS": "0.913"}}, "NWF": {"0.667": {"BC,AC": "0.598", "BC,BF": "0.507", "BC,RS": "0.427", "AC,BF": "0.883", "AC,RS": "0.549", "BF,RS": "0.448"}, "0.5": {"BC,AC": "0.642", "BC,BF": "0.596", "BC,RS": "0.477", "AC,BF": "0.92", "AC,RS": "0.736", "BF,RS": "0.696"}, "0.429": {"BC,AC": "0.637", "BC,BF": "0.602", "BC,RS": "0.464", "AC,BF": "0.924", "AC,RS": "0.748", "BF,RS": "0.71"}, "0.2": {"BC,AC": "0.648", "BC,BF": "0.637", "BC,RS": "0.459", "AC,BF": "0.938", "AC,RS": "0.789", "BF,RS": "0.758"}, "0.1": {"BC,AC": "0.686", "BC,BF": "0.679", "BC,RS": "0.491", "AC,BF": "0.948", "AC,RS": "0.814", "BF,RS": "0.789"}, "0.04": {"BC,AC": "0.736", "BC,BF": "0.722", "BC,RS": "0.552", "AC,BF": "0.958", "AC,RS": "0.839", "BF,RS": "0.821"}, "0.02": {"BC,AC": "0.768", "BC,BF": "0.747", "BC,RS": "0.599", "AC,BF": "0.963", "AC,RS": "0.854", "BF,RS": "0.84"}, "0.01": {"BC,AC": "0.793", "BC,BF": "0.768", "BC,RS": "0.642", "AC,BF": "0.968", "AC,RS": "0.868", "BF,RS": "0.856"}, "0.005": {"BC,AC": "0.813", "BC,BF": "0.785", "BC,RS": "0.68", "AC,BF": "0.972", "AC,RS": "0.88", "BF,RS": "0.87"}, "0.002": {"BC,AC": "0.834", "BC,BF": "0.805", "BC,RS": "0.72", "AC,BF": "0.976", "AC,RS": "0.893", "BF,RS": "0.884"}}, "NEP": {"0.667": {"BC,AC": "0.758", "BC,BF": "0.678", "BC,RS": "0.731", "AC,BF": "0.956", "AC,RS": "0.853", "BF,RS": "0.84"}, "0.5": {"BC,AC": "0.704", "BC,BF": "0.676", "BC,RS": "0.693", "AC,BF": "0.939", "AC,RS": "0.841", "BF,RS": "0.856"}, "0.429": {"BC,AC": "0.685", "BC,BF": "0.652", "BC,RS": "0.673", "AC,BF": "0.935", "AC,RS": "0.836", "BF,RS": "0.85"}, "0.2": {"BC,AC": "0.63", "BC,BF": "0.58", "BC,RS": "0.611", "AC,BF": "0.926", "AC,RS": "0.825", "BF,RS": "0.838"}, "0.1": {"BC,AC": "0.612", "BC,BF": "0.559", "BC,RS": "0.593", "AC,BF": "0.924", "AC,RS": "0.827", "BF,RS": "0.84"}, "0.04": {"BC,AC": "0.616", "BC,BF": "0.571", "BC,RS": "0.599", "AC,BF": "0.927", "AC,RS": "0.838", "BF,RS": "0.85"}, "0.02": {"BC,AC": "0.632", "BC,BF": "0.596", "BC,RS": "0.618", "AC,BF": "0.931", "AC,RS": "0.848", "BF,RS": "0.86"}, "0.01": {"BC,AC": "0.661", "BC,BF": "0.635", "BC,RS": "0.648", "AC,BF": "0.936", "AC,RS": "0.86", "BF,RS": "0.873"}, "0.005": {"BC,AC": "0.693", "BC,BF": "0.674", "BC,RS": "0.681", "AC,BF": "0.942", "AC,RS": "0.872", "BF,RS": "0.885"}, "0.002": {"BC,AC": "0.737", "BC,BF": "0.726", "BC,RS": "0.726", "AC,BF": "0.95", "AC,RS": "0.887", "BF,RS": "0.902"}}, "ECP": {"0.667": {"BC,AC": "0.674", "BC,BF": "0.688", "BC,RS": "0.547", "AC,BF": "0.944", "AC,RS": "0.694", "BF,RS": "0.717"}, "0.5": {"BC,AC": "0.702", "BC,BF": "0.716", "BC,RS": "0.585", "AC,BF": "0.943", "AC,RS": "0.701", "BF,RS": "0.72"}, "0.429": {"BC,AC": "0.679", "BC,BF": "0.691", "BC,RS": "0.558", "AC,BF": "0.94", "AC,RS": "0.684", "BF,RS": "0.702"}, "0.2": {"BC,AC": "0.629", "BC,BF": "0.632", "BC,RS": "0.509", "AC,BF": "0.933", "AC,RS": "0.66", "BF,RS": "0.674"}, "0.1": {"BC,AC": "0.641", "BC,BF": "0.642", "BC,RS": "0.535", "AC,BF": "0.936", "AC,RS": "0.681", "BF,RS": "0.695"}, "0.04": {"BC,AC": "0.687", "BC,BF": "0.69", "BC,RS": "0.6", "AC,BF": "0.944", "AC,RS": "0.727", "BF,RS": "0.744"}, "0.02": {"BC,AC": "0.726", "BC,BF": "0.732", "BC,RS": "0.65", "AC,BF": "0.951", "AC,RS": "0.763", "BF,RS": "0.78"}, "0.01": {"BC,AC": "0.763", "BC,BF": "0.771", "BC,RS": "0.697", "AC,BF": "0.957", "AC,RS": "0.795", "BF,RS": "0.812"}, "0.005": {"BC,AC": "0.797", "BC,BF": "0.805", "BC,RS": "0.737", "AC,BF": "0.963", "AC,RS": "0.823", "BF,RS": "0.839"}, "0.002": {"BC,AC": "0.833", "BC,BF": "0.842", "BC,RS": "0.781", "AC,BF": "0.969", "AC,RS": "0.853", "BF,RS": "0.868"}}, "SEP": {"0.667": {"BC,AC": "0.706", "BC,BF": "0.641", "BC,RS": "0.658", "AC,BF": "0.914", "AC,RS": "0.613", "BF,RS": "0.597"}, "0.5": {"BC,AC": "0.663", "BC,BF": "0.587", "BC,RS": "0.611", "AC,BF": "0.907", "AC,RS": "0.609", "BF,RS": "0.583"}, "0.429": {"BC,AC": "0.646", "BC,BF": "0.566", "BC,RS": "0.598", "AC,BF": "0.904", "AC,RS": "0.606", "BF,RS": "0.575"}, "0.2": {"BC,AC": "0.594", "BC,BF": "0.501", "BC,RS": "0.541", "AC,BF": "0.899", "AC,RS": "0.621", "BF,RS": "0.566"}, "0.1": {"BC,AC": "0.597", "BC,BF": "0.498", "BC,RS": "0.533", "AC,BF": "0.909", "AC,RS": "0.664", "BF,RS": "0.596"}, "0.04": {"BC,AC": "0.625", "BC,BF": "0.532", "BC,RS": "0.548", "AC,BF": "0.927", "AC,RS": "0.721", "BF,RS": "0.65"}, "0.02": {"BC,AC": "0.659", "BC,BF": "0.575", "BC,RS": "0.574", "AC,BF": "0.94", "AC,RS": "0.761", "BF,RS": "0.695"}, "0.01": {"BC,AC": "0.694", "BC,BF": "0.621", "BC,RS": "0.606", "AC,BF": "0.951", "AC,RS": "0.795", "BF,RS": "0.735"}, "0.005": {"BC,AC": "0.728", "BC,BF": "0.666", "BC,RS": "0.64", "AC,BF": "0.96", "AC,RS": "0.824", "BF,RS": "0.771"}, "0.002": {"BC,AC": "0.768", "BC,BF": "0.718", "BC,RS": "0.683", "AC,BF": "0.969", "AC,RS": "0.856", "BF,RS": "0.811"}}, "UYCM": {"0.667": {"BC,AC": "0.685", "BC,BF": "0.521", "BC,RS": "0.408", "AC,BF": "0.879", "AC,RS": "0.579", "BF,RS": "0.573"}, "0.5": {"BC,AC": "0.662", "BC,BF": "0.462", "BC,RS": "0.416", "AC,BF": "0.825", "AC,RS": "0.53", "BF,RS": "0.534"}, "0.429": {"BC,AC": "0.645", "BC,BF": "0.44", "BC,RS": "0.41", "AC,BF": "0.821", "AC,RS": "0.539", "BF,RS": "0.536"}, "0.2": {"BC,AC": "0.6", "BC,BF": "0.439", "BC,RS": "0.424", "AC,BF": "0.874", "AC,RS": "0.658", "BF,RS": "0.644"}, "0.1": {"BC,AC": "0.596", "BC,BF": "0.488", "BC,RS": "0.459", "AC,BF": "0.92", "AC,RS": "0.757", "BF,RS": "0.748"}, "0.04": {"BC,AC": "0.623", "BC,BF": "0.562", "BC,RS": "0.515", "AC,BF": "0.954", "AC,RS": "0.842", "BF,RS": "0.839"}, "0.02": {"BC,AC": "0.652", "BC,BF": "0.613", "BC,RS": "0.558", "AC,BF": "0.967", "AC,RS": "0.883", "BF,RS": "0.881"}, "0.01": {"BC,AC": "0.685", "BC,BF": "0.658", "BC,RS": "0.602", "AC,BF": "0.976", "AC,RS": "0.911", "BF,RS": "0.911"}, "0.005": {"BC,AC": "0.715", "BC,BF": "0.697", "BC,RS": "0.643", "AC,BF": "0.982", "AC,RS": "0.932", "BF,RS": "0.932"}, "0.002": {"BC,AC": "0.752", "BC,BF": "0.74", "BC,RS": "0.692", "AC,BF": "0.988", "AC,RS": "0.951", "BF,RS": "0.951"}}, "SW": {"0.667": {"BC,AC": "0.258", "BC,BF": "0.369", "BC,RS": "0.526", "AC,BF": "0.94", "AC,RS": "0.431", "BF,RS": "0.51"}, "0.5": {"BC,AC": "0.163", "BC,BF": "0.275", "BC,RS": "0.454", "AC,BF": "0.929", "AC,RS": "0.395", "BF,RS": "0.474"}, "0.429": {"BC,AC": "0.128", "BC,BF": "0.24", "BC,RS": "0.427", "AC,BF": "0.926", "AC,RS": "0.384", "BF,RS": "0.465"}, "0.2": {"BC,AC": "0.163", "BC,BF": "0.24", "BC,RS": "0.377", "AC,BF": "0.945", "AC,RS": "0.473", "BF,RS": "0.536"}, "0.1": {"BC,AC": "0.262", "BC,BF": "0.312", "BC,RS": "0.383", "AC,BF": "0.964", "AC,RS": "0.579", "BF,RS": "0.625"}, "0.04": {"BC,AC": "0.382", "BC,BF": "0.409", "BC,RS": "0.419", "AC,BF": "0.978", "AC,RS": "0.694", "BF,RS": "0.724"}, "0.02": {"BC,AC": "0.455", "BC,BF": "0.472", "BC,RS": "0.456", "AC,BF": "0.984", "AC,RS": "0.76", "BF,RS": "0.782"}, "0.01": {"BC,AC": "0.514", "BC,BF": "0.525", "BC,RS": "0.492", "AC,BF": "0.988", "AC,RS": "0.81", "BF,RS": "0.826"}, "0.005": {"BC,AC": "0.562", "BC,BF": "0.568", "BC,RS": "0.527", "AC,BF": "0.991", "AC,RS": "0.848", "BF,RS": "0.861"}, "0.002": {"BC,AC": "0.613", "BC,BF": "0.616", "BC,RS": "0.571", "AC,BF": "0.994", "AC,RS": "0.887", "BF,RS": "0.896"}}}}

### weighting_space

- linear

### method_groups

- {"what": "channel-width method", "methods": ["BF", "AC", "RS"], "regions": {"ECP": ["ECP-BF", "ECP-AC", "ECP-RS"], "NEP": ["NEP-BF", "NEP-AC", "NEP-RS"], "NW": ["NW-BF", "NW-AC", "NW-RS"], "NWF": ["NWF-BF", "NWF-AC", "NWF-RS"], "SEP": ["SEP-BF", "SEP-AC", "SEP-RS"], "SW": ["SW-BF", "SW-AC", "SW-RS"], "UYCM": ["UYCM-BF", "UYCM-AC", "UYCM-RS"], "W": ["W-BF", "W-AC", "W-RS"]}, "text": "SIR 2020-5142 fits one set per hydrologic region for each way of measuring the channel width: bankfull (BF, WBANKFULL), active channel (AC, WACTCH) and from aerial photographs (RS, CHANWD_RS). A channel width is measured one way at a site, so a basin spanning two regions is weighted over sets of one method. The report's own combination of methods (its equations 5-12, flowfreq.regression.montana) weights the methods' estimates for one region at one site by their variances, which is not this.", "source": "SIR 2020-5142 ver. 1.1, Tables 2-4; owner's decision of 2026-12-07"}

### weighting_cautions

- {"regions": ["NW", "NWF"], "aep_at_or_below": "0.04", "text": "This basin spans Montana's Northwest and Northwest Foothills hydrologic regions. SIR 2015-5019-F (p. 13, citing Parrett and Johnson, 2004) says that where the upstream part of a basin is in the Northwest region and the downstream part in the Northwest Foothills, weighting the two regions' estimates by drainage area is appropriate only for AEPs greater than 4 percent, because some large peaks that originate in the Northwest region attenuate downstream. The flows here are weighted at every AEP all the same; at 4 percent and rarer, judge them against the basin and both regions' separate estimates.", "source": "SIR 2015-5019-F ver. 1.1, p. 13"}
- {"regions": ["NW-BF", "NWF-BF"], "aep_below": "0.04", "text": "This basin spans Montana's Northwest and Northwest Foothills hydrologic regions. SIR 2020-5142 (pp. 38 and 47, citing Parrett and Johnson, 2004) says that where the upstream part of a basin is in the Northwest region and the downstream part in the Northwest Foothills, weighting the two regions' estimates by drainage area is appropriate only for floods with recurrence intervals of 25 years or less, because some large peaks that originate in the Northwest region may decrease downstream. The flows here are weighted at every AEP all the same; at rarer AEPs, judge them against the basin and both regions' separate estimates.", "source": "SIR 2020-5142 ver. 1.1, pp. 38 and 47"}
- {"regions": ["NW-AC", "NWF-AC"], "aep_below": "0.04", "text": "This basin spans Montana's Northwest and Northwest Foothills hydrologic regions. SIR 2020-5142 (pp. 38 and 47, citing Parrett and Johnson, 2004) says that where the upstream part of a basin is in the Northwest region and the downstream part in the Northwest Foothills, weighting the two regions' estimates by drainage area is appropriate only for floods with recurrence intervals of 25 years or less, because some large peaks that originate in the Northwest region may decrease downstream. The flows here are weighted at every AEP all the same; at rarer AEPs, judge them against the basin and both regions' separate estimates.", "source": "SIR 2020-5142 ver. 1.1, pp. 38 and 47"}
- {"regions": ["NW-RS", "NWF-RS"], "aep_below": "0.04", "text": "This basin spans Montana's Northwest and Northwest Foothills hydrologic regions. SIR 2020-5142 (pp. 38 and 47, citing Parrett and Johnson, 2004) says that where the upstream part of a basin is in the Northwest region and the downstream part in the Northwest Foothills, weighting the two regions' estimates by drainage area is appropriate only for floods with recurrence intervals of 25 years or less, because some large peaks that originate in the Northwest region may decrease downstream. The flows here are weighted at every AEP all the same; at rarer AEPs, judge them against the basin and both regions' separate estimates.", "source": "SIR 2020-5142 ver. 1.1, pp. 38 and 47"}

## Sign-off

- Name:
- Date:
- What was checked:
- What differed:
