# OR: regression equations to check against the report

- Generated: 2026-12-22 by `tools/gen_spot_check.py`
- JSON: `flowfreq/data/regression/OR.json`, status `verified`
- JSON blob: `9f0549ddc62e370c4f1397f3494e138157932cb2`

Fill in **Report prints** from the report and tick **OK**, or write what differs. Stored values are
exactly as in the file. Where the report prints a multiplier instead of a base-10 intercept, compare
it with 10^b.

## Source reports

- Cooper, R.M., 2005, Estimation of peak discharges for rural, unregulated streams in western Oregon: U.S. Geological Survey Scientific Investigations Report 2005-5116
  - version: 2005 (no later version posted)
  - doi: 10.3133/sir20055116
  - url: https://pubs.usgs.gov/publication/sir20055116
  - pdf: https://pubs.usgs.gov/sir/2005/5116/pdf/sir2005-5116.pdf
  - tables: ["Table 10", "Table 11", "Table 12", "Table 15"]
  - nss: {"state_region_id": 41, "citation_id": 118, "regression_region_ids": [478, 479, 480]}
- Cooper, R.M., 2006, Estimation of peak discharges for rural, unregulated streams in eastern Oregon: State of Oregon, Water Resources Department Open File Report SW 06-001
  - publisher: Oregon Water Resources Department (a state agency report, not USGS)
  - version: March 2006 (PDF created 2017, modified 2019; no revision notes)
  - url: https://www.oregon.gov/owrd/WRDPublications1/EstimationOfPeakDischargesForRuralUnregulatedStreamsInEasternOregon.pdf
  - pdf: https://www.oregon.gov/owrd/WRDPublications1/EstimationOfPeakDischargesForRuralUnregulatedStreamsInEasternOregon.pdf
  - tables: ["Table 21", "Table 22", "Table 23", "Table 24", "Table 25", "Table 26", "Table 27"]
  - nss: null

## Equations

### 1: Region 1, coastal watersheds (NSS GC729, regression region 478)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 10; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.05056) | -1.2961929347256713 | | | | |
| log10(DRNAREA) | 0.9489 | mi2 | 0.28 to 673.0 | | |
| log10(I24H2Y) | 1.36 | in | 2.52 to 5.79 | | |
| log10(JANMAXT2K) | 1.28 | degF | 42.4 to 53.9 | | |
| log10(WATCAPORC) | -0.4421 | in | 0.1 to 0.23 | | |
| log10(SOILPERM) | -0.1576 | in/hr | 0.72 to 4.76 | | |
| sep_log | 0.114379 | | | | |
| model_error_variance | 0.011882 | | | | |
| n_sites | 91 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 10; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.003048) | -2.5159850373324373 | | | | |
| log10(DRNAREA) | 0.9176 | mi2 | 0.28 to 673.0 | | |
| log10(I24H2Y) | 1.126 | in | 2.52 to 5.79 | | |
| log10(JANMAXT2K) | 2.325 | degF | 42.4 to 53.9 | | |
| log10(WATCAPORC) | -0.5701 | in | 0.1 to 0.23 | | |
| log10(SOILPERM) | -0.3319 | in/hr | 0.72 to 4.76 | | |
| sep_log | 0.12382 | | | | |
| model_error_variance | 0.013177 | | | | |
| n_sites | 91 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 10; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.00189) | -2.7235381958267557 | | | | |
| log10(DRNAREA) | 0.9099 | mi2 | 0.28 to 673.0 | | |
| log10(I24H2Y) | 1.078 | in | 2.52 to 5.79 | | |
| log10(JANMAXT2K) | 2.527 | degF | 42.4 to 53.9 | | |
| log10(WATCAPORC) | -0.5855 | in | 0.1 to 0.23 | | |
| log10(SOILPERM) | -0.377 | in/hr | 0.72 to 4.76 | | |
| sep_log | 0.138021 | | | | |
| model_error_variance | 0.016254 | | | | |
| n_sites | 91 | | | | |

**Worked value.** At DRNAREA = 13.73 mi2, I24H2Y = 3.82 in, JANMAXT2K = 47.81 degF, WATCAPORC = 0.1517 in, SOILPERM = 1.851 in/hr:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 1108 | | |
| 0.01 | 2927 | | |
| 0.002 | 3647 | | |

### 2A: Region 2A, western interior, mean elevation greater than 3,000 ft (NSS GC730, regression region 479)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 11; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.003119) | -2.5059846252428564 | | | | |
| log10(DRNAREA) | 1.021 | mi2 | 0.22 to 3940.0 | | |
| log10(BSLOPD) | 0.8124 | degrees | 6.24 to 28.0 | | |
| log10(I24H2Y) | 2.05 | in | 1.72 to 4.34 | | |
| log10(JANMINT2K) | 3.541 | degF | 20.5 to 34.0 | | |
| log10(JANMAXT2K) | -1.867 | degF | 33.9 to 47.3 | | |
| sep_log | 0.162243 | | | | |
| model_error_variance | 0.024323 | | | | |
| n_sites | 107 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 11; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.08492) | -1.070990014506039 | | | | |
| log10(DRNAREA) | 1.022 | mi2 | 0.22 to 3940.0 | | |
| log10(BSLOPD) | 1.03 | degrees | 6.24 to 28.0 | | |
| log10(I24H2Y) | 1.182 | in | 1.72 to 4.34 | | |
| log10(JANMINT2K) | 3.621 | degF | 20.5 to 34.0 | | |
| log10(JANMAXT2K) | -2.44 | degF | 33.9 to 47.3 | | |
| sep_log | 0.14524 | | | | |
| model_error_variance | 0.017952 | | | | |
| n_sites | 107 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 11; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.1974) | -0.7046528516663821 | | | | |
| log10(DRNAREA) | 1.023 | mi2 | 0.22 to 3940.0 | | |
| log10(BSLOPD) | 1.053 | degrees | 6.24 to 28.0 | | |
| log10(I24H2Y) | 1.079 | in | 1.72 to 4.34 | | |
| log10(JANMINT2K) | 3.601 | degF | 20.5 to 34.0 | | |
| log10(JANMAXT2K) | -2.566 | degF | 33.9 to 47.3 | | |
| sep_log | 0.159107 | | | | |
| model_error_variance | 0.021327 | | | | |
| n_sites | 107 | | | | |

**Worked value.** At DRNAREA = 29.44 mi2, BSLOPD = 13.22 degrees, I24H2Y = 2.732 in, JANMINT2K = 26.4 degF, JANMAXT2K = 40.04 degF:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 694.3 | | |
| 0.01 | 2181 | | |
| 0.002 | 2863 | | |

### 2B: Region 2B, western interior, mean elevation less than 3,000 ft (NSS GC731, regression region 480)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 12; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 9.136) | 0.9607560909017728 | | | | |
| log10(DRNAREA) | 0.9004 | mi2 | 0.37 to 7270.0 | | |
| log10(BSLOPD) | 0.4695 | degrees | 5.62 to 28.3 | | |
| log10(I24H2Y) | 0.8481 | in | 1.53 to 4.48 | | |
| sep_log | 0.138021 | | | | |
| model_error_variance | 0.018278 | | | | |
| n_sites | 178 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 12; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 31.85) | 1.5031094366713693 | | | | |
| log10(DRNAREA) | 0.9114 | mi2 | 0.37 to 7270.0 | | |
| log10(BSLOPD) | 0.4501 | degrees | 5.62 to 28.3 | | |
| log10(I24H2Y) | 0.6252 | in | 1.53 to 4.48 | | |
| sep_log | 0.1524 | | | | |
| model_error_variance | 0.021796 | | | | |
| n_sites | 178 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2005-5116; Table 12; Table 15

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 41.72) | 1.6203442997544932 | | | | |
| log10(DRNAREA) | 0.9141 | mi2 | 0.37 to 7270.0 | | |
| log10(BSLOPD) | 0.4365 | degrees | 5.62 to 28.3 | | |
| log10(I24H2Y) | 0.6059 | in | 1.53 to 4.48 | | |
| sep_log | 0.163807 | | | | |
| model_error_variance | 0.025065 | | | | |
| n_sites | 178 | | | | |

**Worked value.** At DRNAREA = 51.86 mi2, BSLOPD = 12.61 degrees, I24H2Y = 2.618 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 2377 | | |
| 0.01 | 6649 | | |
| 0.002 | 8348 | | |

### E1: Eastern Oregon flood region 1, eastern slope of the Cascade Range (OWRD OFR SW 06-001)

**AEP 0.5.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 21; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.7516) | -0.12401322857151198 | | | | |
| log10(DRNAREA) | 0.8787 | mi2 | 4.64 to 525.0 | | |
| log10(BSLOPD) | 1.984 | degrees | 5.03 to 19.3 | | |
| log10(0.001 x ELEV) | -1.069 | ft | 2770.0 to 6060.0 | | |
| sep_log | 0.201834 | | | | |
| model_error_variance | 0.036633 | | | | |
| n_sites | 41 | | | | |

**AEP 0.01.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 21; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 9.242) | 0.9657659641826862 | | | | |
| log10(DRNAREA) | 0.7783 | mi2 | 4.64 to 525.0 | | |
| log10(BSLOPD) | 2.045 | degrees | 5.03 to 19.3 | | |
| log10(0.001 x ELEV) | -1.765 | ft | 2770.0 to 6060.0 | | |
| sep_log | 0.192149 | | | | |
| model_error_variance | 0.031863 | | | | |
| n_sites | 41 | | | | |

**AEP 0.002.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 21; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 14.73) | 1.1682027468426308 | | | | |
| log10(DRNAREA) | 0.7636 | mi2 | 4.64 to 525.0 | | |
| log10(BSLOPD) | 2.088 | degrees | 5.03 to 19.3 | | |
| log10(0.001 x ELEV) | -1.912 | ft | 2770.0 to 6060.0 | | |
| sep_log | 0.221836 | | | | |
| model_error_variance | 0.04239 | | | | |
| n_sites | 41 | | | | |

**Worked value.** At DRNAREA = 49.36 mi2, BSLOPD = 9.853 degrees, ELEV = 4097 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 479.1 | | |
| 0.01 | 1716 | | |
| 0.002 | 2316 | | |

### E2: Eastern Oregon flood region 2, north-central eastern Oregon (OWRD OFR SW 06-001)

**AEP 0.5.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 22; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 31.63) | 1.500099191915723 | | | | |
| log10(DRNAREA) | 0.7947 | mi2 | 0.293 to 1630.0 | | |
| log10(JANAVPRE2K) | 1.335 | in | 1.52 to 7.97 | | |
| log10(JULAVPRE2K) | -0.542 | in | 0.234 to 1.28 | | |
| log10(WATCAPORC) | 1.337 | in | 0.102 to 0.196 | | |
| sep_log | 0.251764 | | | | |
| model_error_variance | 0.056173 | | | | |
| n_sites | 58 | | | | |

**AEP 0.01.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 22; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 520.6) | 2.716504163773217 | | | | |
| log10(DRNAREA) | 0.7507 | mi2 | 0.293 to 1630.0 | | |
| log10(JANAVPRE2K) | 0.6468 | in | 1.52 to 7.97 | | |
| log10(JULAVPRE2K) | -1.154 | in | 0.234 to 1.28 | | |
| log10(WATCAPORC) | 1.445 | in | 0.102 to 0.196 | | |
| sep_log | 0.174278 | | | | |
| model_error_variance | 0.022506 | | | | |
| n_sites | 58 | | | | |

**AEP 0.002.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 22; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 702.7) | 2.8467699535372186 | | | | |
| log10(DRNAREA) | 0.7407 | mi2 | 0.293 to 1630.0 | | |
| log10(JANAVPRE2K) | 0.53 | in | 1.52 to 7.97 | | |
| log10(JULAVPRE2K) | -1.348 | in | 0.234 to 1.28 | | |
| log10(WATCAPORC) | 1.33 | in | 0.102 to 0.196 | | |
| sep_log | 0.211372 | | | | |
| model_error_variance | 0.033658 | | | | |
| n_sites | 58 | | | | |

**Worked value.** At DRNAREA = 21.85 mi2, JANAVPRE2K = 3.481 in, JULAVPRE2K = 0.5473 in, WATCAPORC = 0.1414 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 196.7 | | |
| 0.01 | 1402 | | |
| 0.002 | 2233 | | |

### E3: Eastern Oregon flood region 3, northeast eastern Oregon (OWRD OFR SW 06-001)

**AEP 0.5.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 23; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 21.83) | 1.3390537357091392 | | | | |
| log10(DRNAREA) | 0.7546 | mi2 | 0.24 to 3870.0 | | |
| sep_log | 0.234566 | | | | |
| model_error_variance | 0.052739 | | | | |
| n_sites | 76 | | | | |

**AEP 0.01.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 23; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 84.03) | 1.9244343635432306 | | | | |
| log10(DRNAREA) | 0.7402 | mi2 | 0.24 to 3870.0 | | |
| sep_log | 0.199612 | | | | |
| model_error_variance | 0.03721 | | | | |
| n_sites | 76 | | | | |

**AEP 0.002.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 23; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 111.9) | 2.04883008652835 | | | | |
| log10(DRNAREA) | 0.7388 | mi2 | 0.24 to 3870.0 | | |
| sep_log | 0.220763 | | | | |
| model_error_variance | 0.04545 | | | | |
| n_sites | 76 | | | | |

**Worked value.** At DRNAREA = 30.48 mi2:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 287.7 | | |
| 0.01 | 1054 | | |
| 0.002 | 1397 | | |

### E4: Eastern Oregon flood region 4, central eastern Oregon (OWRD OFR SW 06-001)

**AEP 0.5.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 24; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.051) | 0.021602716028242194 | | | | |
| log10(DRNAREA) | 0.8723 | mi2 | 1.7 to 7630.0 | | |
| log10(BSLOPD) | -0.8984 | degrees | 5.35 to 22.6 | | |
| log10(JANAVPRE2K) | 2.381 | in | 1.37 to 5.28 | | |
| log10(JANMINT2K) | 2.169 | degF | 16.4 to 23.1 | | |
| log10(STATSGODEP) | -1.257 | in | 21.3 to 50.7 | | |
| sep_log | 0.215002 | | | | |
| model_error_variance | 0.039993 | | | | |
| n_sites | 51 | | | | |

**AEP 0.01.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 24; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 109.2) | 2.0382226383687185 | | | | |
| log10(DRNAREA) | 0.8375 | mi2 | 1.7 to 7630.0 | | |
| log10(BSLOPD) | -0.8971 | degrees | 5.35 to 22.6 | | |
| log10(JANAVPRE2K) | 1.538 | in | 1.37 to 5.28 | | |
| log10(JANMINT2K) | 2.205 | degF | 16.4 to 23.1 | | |
| log10(STATSGODEP) | -1.941 | in | 21.3 to 50.7 | | |
| sep_log | 0.192899 | | | | |
| model_error_variance | 0.029704 | | | | |
| n_sites | 51 | | | | |

**AEP 0.002.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 24; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 152.8) | 2.184123354239671 | | | | |
| log10(DRNAREA) | 0.8316 | mi2 | 1.7 to 7630.0 | | |
| log10(BSLOPD) | -0.9183 | degrees | 5.35 to 22.6 | | |
| log10(JANAVPRE2K) | 1.416 | in | 1.37 to 5.28 | | |
| log10(JANMINT2K) | 2.449 | degF | 16.4 to 23.1 | | |
| log10(STATSGODEP) | -2.097 | in | 21.3 to 50.7 | | |
| sep_log | 0.206988 | | | | |
| model_error_variance | 0.033658 | | | | |
| n_sites | 51 | | | | |

**Worked value.** At DRNAREA = 113.9 mi2, BSLOPD = 11 degrees, JANAVPRE2K = 2.69 in, JANMINT2K = 19.46 degF, STATSGODEP = 32.86 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 620.7 | | |
| 0.01 | 2432 | | |
| 0.002 | 3336 | | |

### E5: Eastern Oregon flood region 5, southwest eastern Oregon (OWRD OFR SW 06-001)

**AEP 0.5.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 25; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.4165) | -0.38038499425719363 | | | | |
| log10(DRNAREA) | 0.6647 | mi2 | 0.609 to 2992.0 | | |
| log10(0.001 x ELEV) | 2.888 | ft | 4850.0 to 7050.0 | | |
| log10(JANAVPRE2K) | -1.375 | in | 1.78 to 4.46 | | |
| log10(JULAVPRE2K) | -0.6152 | in | 0.197 to 0.915 | | |
| sep_log | 0.221479 | | | | |
| model_error_variance | 0.040141 | | | | |
| n_sites | 28 | | | | |

**AEP 0.01.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 25; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.1174) | -0.9303319030884043 | | | | |
| log10(DRNAREA) | 0.7737 | mi2 | 0.609 to 2992.0 | | |
| log10(0.001 x ELEV) | 4.505 | ft | 4850.0 to 7050.0 | | |
| log10(JANAVPRE2K) | -1.781 | in | 1.78 to 4.46 | | |
| log10(JULAVPRE2K) | -0.8428 | in | 0.197 to 0.915 | | |
| sep_log | 0.170804 | | | | |
| model_error_variance | 0.020175 | | | | |
| n_sites | 28 | | | | |

**AEP 0.002.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 25; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.08444) | -1.0734517753643813 | | | | |
| log10(DRNAREA) | 0.8011 | mi2 | 0.609 to 2992.0 | | |
| log10(0.001 x ELEV) | 4.892 | ft | 4850.0 to 7050.0 | | |
| log10(JANAVPRE2K) | -1.863 | in | 1.78 to 4.46 | | |
| log10(JULAVPRE2K) | -0.8859 | in | 0.197 to 0.915 | | |
| sep_log | 0.198126 | | | | |
| model_error_variance | 0.027089 | | | | |
| n_sites | 28 | | | | |

**Worked value.** At DRNAREA = 42.69 mi2, ELEV = 5847 ft, JANAVPRE2K = 2.818 in, JULAVPRE2K = 0.4246 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 337.6 | | |
| 0.01 | 1987 | | |
| 0.002 | 2991 | | |

### E6: Eastern Oregon flood region 6, southeast eastern Oregon (OWRD OFR SW 06-001)

**AEP 0.5.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 26; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 29.38) | 1.4680517914542377 | | | | |
| log10(DRNAREA) | 0.7718 | mi2 | 0.152 to 453.0 | | |
| log10(0.01 x ASPECT) | -2.2 | degrees | 133.0 to 244.0 | | |
| sep_log | 0.371858 | | | | |
| model_error_variance | 0.120556 | | | | |
| n_sites | 22 | | | | |

**AEP 0.01.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 26; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 255.6) | 2.4075608494863627 | | | | |
| log10(DRNAREA) | 0.812 | mi2 | 0.152 to 453.0 | | |
| log10(0.01 x ASPECT) | -2.872 | degrees | 133.0 to 244.0 | | |
| sep_log | 0.289817 | | | | |
| model_error_variance | 0.070287 | | | | |
| n_sites | 22 | | | | |

**AEP 0.002.** Oregon Water Resources Department Open File Report SW 06-001 (State of Oregon report, not a U.S. Geological Survey publication; not in NSS); Table 26; Table 27

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 389.6) | 2.590618948206578 | | | | |
| log10(DRNAREA) | 0.8267 | mi2 | 0.152 to 453.0 | | |
| log10(0.01 x ASPECT) | -3.039 | degrees | 133.0 to 244.0 | | |
| sep_log | 0.312923 | | | | |
| model_error_variance | 0.081467 | | | | |
| n_sites | 22 | | | | |

**Worked value.** At DRNAREA = 8.298 mi2, ASPECT = 180.1 degrees:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 41.23 | | |
| 0.01 | 263 | | |
| 0.002 | 374.8 | | |

## Judgment calls stored with the state

### region_gates

- {"1": {"variable": "ORREG2", "minimum": "729.0", "maximum": "730.0", "source": "NSS's selector for Region 1 (GC729): it returns an estimate for GC729 only with ORREG2 = 729, and StreamStats computes ORREG2. NSS's Region 1 polygon also covers the western interior, so an interior basin is located in GC729, GC730 and GC731 at 100 % each; there StreamStats gives ORREG2 = 10001 (live 2026-11-03, nine gages). A basin crossing the coast/interior boundary gives 10003 (Nehalem River near Foss, 14301000) and stays the caller's choice, since a gate needs its region to cover the whole basin."}, "2A": {"variable": "ELEV", "minimum": "3125.0", "units": "ft", "source": "Cooper, SIR 2005-5116, eq. 8 (p. 44): Region 2A alone above a mean watershed elevation of 3,125 ft, Region 2B alone below 2,875 ft, and a linear blend of the two in between (3,000 ft +/- W/2, W = 250 ft). The blend is flowfreq.regression.oregon.estimate_region2; a gate cannot express it, so neither gate admits a basin in the transition zone."}, "2B": {"variable": "ELEV", "maximum": "2875.0", "units": "ft", "source": "Cooper, SIR 2005-5116, eq. 8 (p. 44): Region 2A alone above a mean watershed elevation of 3,125 ft, Region 2B alone below 2,875 ft, and a linear blend of the two in between (3,000 ft +/- W/2, W = 250 ft). The blend is flowfreq.regression.oregon.estimate_region2; a gate cannot express it, so neither gate admits a basin in the transition zone."}}

### notes

- WESTERN OREGON (regions 1, 2A, 2B). Transcribed from Cooper, 2005, SIR 2005-5116 (western Oregon only; no revisions on the pubs page). Equations and error statistics from Tables 10 (Region 1), 11 (Region 2A) and 12 (Region 2B), report pp. 35-37; variable limits and station counts from Table 15 (p. 47). Tables 10-12 and 15 were double-entered (hand transcription from rendered pages vs. a regex parse of pdftotext -table output): 225 cells, 0 disagreements. The report's recurrence intervals 2, 5, 10, 25, 50, 100 and 500 years are stored as AEP 0.5, 0.2, 0.1, 0.04, 0.02, 0.01 and 0.002; there is no 200-year (0.5%) equation. All variables are log-transformed (Tables 7-9 headnotes), so every term is log10 and intercept = log10 of the printed coefficient. Variable codes are NSS's: DRNAREA (Area, mi2), I24H2Y (I24-2, 2-year 24-hour precipitation intensity, in.), JANMAXT2K (Mx Jan T, mean maximum January temperature, deg F), JANMINT2K (Mn Jan T, mean minimum January temperature, deg F), WATCAPORC (Soil C, soil storage capacity, in.), SOILPERM (Soil P, soil permeability, in./hr), BSLOPD (Slope, mean watershed slope, degrees). NSS's ORREG2 and ELEV are region-selection (gating) parameters, not regression variables, and are not stored. Error statistics: the report publishes percent standard error of the model, average standard error of sampling, average prediction error and average equivalent years of record. sep_log is the average prediction error converted as sqrt(ln(1 + (p/100)^2)) / ln(10); model_error_variance is the percent standard error of the model converted the same way and squared (log10 units squared). The report publishes no covariance matrix [X^T Lambda^-1 X]^-1 (none in the text or Appendices A-G) and no AVP, so covariance and avp are not stored and intervals use sep_log. n_sites is Table 15's number of stations (91, 107, 178). Every equation reproduces the report's own regression estimates: evaluated at Appendix G's characteristics for the 290 gages with an Appendix D 'R' row, 874 of 2,030 values match exactly at 3 significant figures and 1,091 more within 1%; the largest difference is 1.6%, consistent with Appendix G printing characteristics to about 3 significant figures. Appendix A lists Marks Creek near Roseburg (14312300; mean elevation 752 ft) as Region 2A, but its Appendix D values are the Region 2B equations' (the 2A equations are 55-69% off). Worked examples: Lobster Creek (Region 1, Q100 = 10,200 cfs) reproduces; Quartz Creek (p. 45) reproduces too, but the report's text swaps its region labels (it calls 7,690 cfs the Region 2A estimate and 8,380 the Region 2B one; the equations give 8,428 for 2A and 7,700 for 2B at Table 14's characteristics), and with the labels corrected its arithmetic is equation 8 as printed. Transition zone: Regions 2A (mean watershed elevation E >= 3,000 ft) and 2B (< 3,000 ft) are blended linearly on elevation across a zone of width W feet centred on 3,000 ft (eq. 7, p. 31: QT = Q2B ((3,000 + W/2) - E)/W + Q2A (E - (3,000 - W/2))/W); the report selected W = 250 ft (Table 13), giving eq. 8 (p. 44): QT = Q2B (3,125 - E)/250 + Q2A (E - 2,875)/250 for E between 2,875 and 3,125 ft, Region 2B alone below 2,875 ft and Region 2A alone above 3,125 ft. The blend is of flows, not logarithms. Elevation is not a regression variable, so this file cannot express the split; flowfreq.regression.oregon.estimate_region2 applies it (mean elevation from its mean_elevation argument or NSS's ELEV), computing the eq. 7 weights and delegating to evaluate_weighted(space='linear'), which expresses eq. 7 exactly. Outside the transition zone one region applies alone, and region_gates (2A: ELEV >= 3,125 ft; 2B: ELEV < 2,875 ft) let assemble choose it when NSS locates both; in the zone neither gate admits the basin and the blend is the caller's. The report gives no prediction interval for a blended estimate. Region 2A and 2B were not cross-checked against NSS: NSS lists them (GC730, GC731) but returns no estimate for them. Out of scope: NSS's Northwest_Region_2_Thomas_1997 (GC727; Thomas and others, 1997, superseded for western Oregon by this report) and Portland-Vancouver_Urban (GC728; Laenen, 1980, urban equations, outside the rural scope). EASTERN OREGON (regions E1-E6). Source: Cooper, R.M., 2006, Estimation of peak discharges for rural, unregulated streams in eastern Oregon, Oregon Water Resources Department Open File Report SW 06-001 (March 2006). This is a State of Oregon report, not a USGS publication, and it is not in NSS/StreamStats, so there is no NSS cross-check for these regions. The report numbers its flood regions 1-6; they are stored as E1-E6 because western Oregon already uses region code 1. Equations and error statistics from Tables 21-26 (report pp. 64-69); variable limits and station counts from Table 27 (p. 80). Tables 21-27 were double-entered (hand transcription from rendered pages vs. a regex parse of pdftotext -table output): 387 cells, 0 disagreements. Recurrence intervals 2-500 years are stored as AEP 0.5-0.002 as for western Oregon (no 0.5% equation). All equations are power forms fitted in log space (GLSNET, eq. 5-6), so every term is log10 and intercept = log10 of the printed coefficient; (Elev/1,000)^b is stored as ELEV with scale 0.001 and (Aspect/100)^b as ASPECT with scale 0.01, limits in the published units (ft, degrees). Variable codes: the report's characteristics are not computed by StreamStats for eastern Oregon, so each code is the NSS variable catalogue's code for the same characteristic, reusing western Oregon's where the characteristic is shared: DRNAREA (Area, mi2), BSLOPD (Slope, mean watershed slope, degrees), ELEV (Elev, mean watershed elevation, ft), JANAVPRE2K and JULAVPRE2K (Jan P and Jul P, mean January and July precipitation, in.; PRISM 1961-1990 from the Oregon Climate Service, 4,000 m grid per Table 6), WATCAPORC (Soil C, soil storage capacity, in.; NSS's 'available water capacity ... using methods from SIR 2005-5116', the same author's method), JANMINT2K (Mn Jan T, mean minimum January temperature, deg F), STATSGODEP (Soil D, soil depth, in.; NRCS 1:250,000 soils, i.e. STATSGO), ASPECT (Aspect, mean watershed aspect, degrees). Values must be computed as the report defines them (Table 6; Appendix F lists the grids), not taken from StreamStats. Error statistics are converted exactly as for western Oregon: sep_log from the average prediction error, model_error_variance from the percent standard error of the model; no covariance or AVP is published, so intervals use sep_log. n_sites is Table 27's number of stations (41, 58, 76, 51, 28, 22), which matches Appendix A's region counts (276 gages) and Table 5's totals; the captions of Tables 7-12 give different counts (59, 76, 25, 49, 41, 29), which are not used. Every equation reproduces the report's own regression estimates: evaluated at Appendix G's characteristics for the 199 gages with an Appendix D 'R' row (regions from Appendix A; every one within Table 27's ranges), 656 of 1,342 values match exactly at 3 significant figures, 671 more within 1%, and the largest difference is 1.4%, excluding one inconsistency: Region E4's 10-year R values are 2.7% to 4.6% above Table 24's Q(10) equation at all 51 Region 4 gages, a constant ratio (median 1.037, s.d. 0.005, the same scatter as every other region and interval), so Appendix D was computed with a coefficient about 3.7% larger than the printed 28.15 while the exponents agree; Table 24 as printed is stored. Table 25's headnote defines 'Mn Jul T, mean minimum July temperature', but its equations print 'Jul P'; Table 27 gives a Region 5 Jul P range (0.197-0.915 in.) and no Mn Jul T column, and Appendix D reproduces with Jul P (substituting Mn Jul T puts the estimates about 98% off), so Jul P is stored. Table 6 calls the aspect characteristic 'maximum watershed aspect'; Table 26 and Appendix G call it 'mean watershed aspect', which is stored. Worked examples: West Birch Creek above Jack Canyon (Region 2, p. 79, eq. 9): Q100 = 2,470 cfs reproduces; Strawberry Creek above Slide Creek near Prairie City (14037500, Region 4, p. 78): R100 = 169 cfs reproduces; Middle Fork John Day River at the mouth (p. 81, eq. 10, a = Table 24's Q100 area exponent 0.8375): 5,200 x (791/523)^0.8375 = 7,350 cfs reproduces, although the example's Qg = 5,200 matches none of Appendix D's values for 14044000 (S 5,040, R 5,210, W 5,050). Region selection is geographic (Figure 14) and is not encoded here; the report notes the High Lava Plains and the middle third of the Basin and Range belong to no flood region, and the equations are not for spring-dominated streams in regions 2-6.

## Sign-off

- Name:
- Date:
- What was checked:
- What differed:
