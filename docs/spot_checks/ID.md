# ID: regression equations to check against the report

- Generated: 2026-12-22 by `tools/gen_spot_check.py`
- JSON: `flowfreq/data/regression/ID.json`, status `verified`
- JSON blob: `9321509d6d146789e85e0210181f0f58d45f07ca`

Fill in **Report prints** from the report and tick **OK**, or write what differs. Stored values are
exactly as in the file. Where the report prints a multiplier instead of a base-10 intercept, compare
it with 10^b.

## Source reports

- Wood, M.S., Fosness, R.L., Skinner, K.D., and Veilleux, A.G., 2016, Estimating peak-flow frequency statistics for selected gaged and ungaged sites in naturally flowing streams and rivers in Idaho (ver. 1.1, April 2017): U.S. Geological Survey Scientific Investigations Report 2016-5083
  - version: 1.1, April 2017
  - doi: 10.3133/sir20165083
  - url: https://pubs.usgs.gov/publication/sir20165083
  - pdf: https://pubs.usgs.gov/sir/2016/5083/sir20165083.pdf
  - covariance_download: https://pubs.usgs.gov/sir/2016/5083/sir20165083_appendixa.xlsx
  - tables: ["Table 4", "Table 5", "Table A5"]
  - nss: {"state_region_id": 16, "citation_id": 39, "regression_region_ids": [137, 138, 139, 140, 141, 142]}

## Equations

### 1_2: Region 1_2 (NSS GC1735, regression region 137)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.00238) | -2.623423042943488 | | | | |
| log10(DRNAREA) | 0.93 | mi2 | 1.11 to 10700 | | |
| log10(PRECPRIS10) | 2.34 | in | 21.3 to 66.8 | | |
| sep_log | 0.257817 | | | | |
| avp | 0.066 | | | | |
| model_error_variance | 0.063 | | | | |
| n_sites | 59 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.0239) | -1.6216020990518623 | | | | |
| log10(DRNAREA) | 0.844 | mi2 | 1.11 to 10700 | | |
| log10(PRECPRIS10) | 2.11 | in | 21.3 to 66.8 | | |
| sep_log | 0.304555 | | | | |
| avp | 0.093 | | | | |
| model_error_variance | 0.086 | | | | |
| n_sites | 59 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.0355) | -1.449771646944906 | | | | |
| log10(DRNAREA) | 0.823 | mi2 | 1.11 to 10700 | | |
| log10(PRECPRIS10) | 2.09 | in | 21.3 to 66.8 | | |
| sep_log | 0.329448 | | | | |
| avp | 0.108 | | | | |
| model_error_variance | 0.101 | | | | |
| n_sites | 59 | | | | |

**Worked value.** At DRNAREA = 109 mi2, PRECPRIS10 = 37.72 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 913.2 | | |
| 0.01 | 2658 | | |
| 0.002 | 3327 | | |

### 3: Region 3 (NSS GC1736, regression region 138)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 17.2) | 1.235528446907549 | | | | |
| log10(DRNAREA) | 0.796 | mi2 | 2.13 to 2500 | | |
| sep_log | 0.337877 | | | | |
| avp | 0.114 | | | | |
| model_error_variance | 0.097 | | | | |
| n_sites | 13 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 117) | 2.0681858617461617 | | | | |
| log10(DRNAREA) | 0.761 | mi2 | 2.13 to 2500 | | |
| sep_log | 0.145639 | | | | |
| avp | 0.021 | | | | |
| model_error_variance | 0.014 | | | | |
| n_sites | 13 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 171) | 2.2329961103921536 | | | | |
| log10(DRNAREA) | 0.764 | mi2 | 2.13 to 2500 | | |
| sep_log | 0.097767 | | | | |
| avp | 0.01 | | | | |
| model_error_variance | 0.003 | | | | |
| n_sites | 13 | | | | |

**Worked value.** At DRNAREA = 72.97 mi2:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 523.1 | | |
| 0.01 | 3062 | | |
| 0.002 | 4534 | | |

### 4: Region 4 (NSS GC1737, regression region 139)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.00272) | -2.5654310959658013 | | | | |
| log10(DRNAREA) | 0.962 | mi2 | 5.36 to 13400 | | |
| log10(0.01 x LC11FOREST + 1.0) | -1.93 | percent | 2.35 to 94.4 | | |
| log10(PRECPRIS10) | 2.57 | in | 18.7 to 46.8 | | |
| sep_log | 0.226112 | | | | |
| avp | 0.051 | | | | |
| model_error_variance | 0.044 | | | | |
| n_sites | 28 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.292) | -0.5346171485515817 | | | | |
| log10(DRNAREA) | 0.884 | mi2 | 5.36 to 13400 | | |
| log10(0.01 x LC11FOREST + 1.0) | -2.92 | percent | 2.35 to 94.4 | | |
| log10(PRECPRIS10) | 1.8 | in | 18.7 to 46.8 | | |
| sep_log | 0.156746 | | | | |
| avp | 0.025 | | | | |
| model_error_variance | 0.019 | | | | |
| n_sites | 28 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.09) | 0.037426497940623665 | | | | |
| log10(DRNAREA) | 0.859 | mi2 | 5.36 to 13400 | | |
| log10(0.01 x LC11FOREST + 1.0) | -3.11 | percent | 2.35 to 94.4 | | |
| log10(PRECPRIS10) | 1.56 | in | 18.7 to 46.8 | | |
| sep_log | 0.160284 | | | | |
| avp | 0.026 | | | | |
| model_error_variance | 0.019 | | | | |
| n_sites | 28 | | | | |

**Worked value.** At DRNAREA = 268 mi2, LC11FOREST = 14.89 percent, PRECPRIS10 = 29.58 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 2720 | | |
| 0.01 | 1.212e+04 | | |
| 0.002 | 1.7e+04 | | |

### 5: Region 5 (NSS GC1738, regression region 140)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.000802) | -3.0958256317158366 | | | | |
| log10(DRNAREA) | 0.943 | mi2 | 8.63 to 1040 | | |
| log10(PRECPRIS10) | 2.67 | in | 30.6 to 49.7 | | |
| sep_log | 0.107347 | | | | |
| avp | 0.012 | | | | |
| model_error_variance | 0.01 | | | | |
| n_sites | 20 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.00644) | -2.191114132640188 | | | | |
| log10(DRNAREA) | 0.936 | mi2 | 8.63 to 1040 | | |
| log10(PRECPRIS10) | 2.37 | in | 30.6 to 49.7 | | |
| sep_log | 0.147235 | | | | |
| avp | 0.022 | | | | |
| model_error_variance | 0.018 | | | | |
| n_sites | 20 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.00912) | -2.040005161671584 | | | | |
| log10(DRNAREA) | 0.931 | mi2 | 8.63 to 1040 | | |
| log10(PRECPRIS10) | 2.34 | in | 30.6 to 49.7 | | |
| sep_log | 0.161852 | | | | |
| avp | 0.026 | | | | |
| model_error_variance | 0.021 | | | | |
| n_sites | 20 | | | | |

**Worked value.** At DRNAREA = 94.74 mi2, PRECPRIS10 = 39 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 1038 | | |
| 0.01 | 2690 | | |
| 0.002 | 3336 | | |

### 6_8: Region 6_8 (NSS GC1739, regression region 141)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.00557) | -2.254144804826271 | | | | |
| log10(DRNAREA) | 0.754 | mi2 | 2.77 to 3740 | | |
| log10(PRECPRIS10) | 2.34 | in | 18.9 to 54.6 | | |
| sep_log | 0.245295 | | | | |
| avp | 0.06 | | | | |
| model_error_variance | 0.056 | | | | |
| n_sites | 48 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.314) | -0.5030703519267851 | | | | |
| log10(DRNAREA) | 0.679 | mi2 | 2.77 to 3740 | | |
| log10(PRECPRIS10) | 1.58 | in | 18.9 to 54.6 | | |
| sep_log | 0.290441 | | | | |
| avp | 0.084 | | | | |
| model_error_variance | 0.078 | | | | |
| n_sites | 48 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.789) | -0.10292299679057967 | | | | |
| log10(DRNAREA) | 0.659 | mi2 | 2.77 to 3740 | | |
| log10(PRECPRIS10) | 1.41 | in | 18.9 to 54.6 | | |
| sep_log | 0.317337 | | | | |
| avp | 0.101 | | | | |
| model_error_variance | 0.093 | | | | |
| n_sites | 48 | | | | |

**Worked value.** At DRNAREA = 101.8 mi2, PRECPRIS10 = 32.12 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 610.3 | | |
| 0.01 | 1741 | | |
| 0.002 | 2212 | | |

### 7: Region 7 (NSS GC1740, regression region 142)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 17.2) | 1.235528446907549 | | | | |
| log10(DRNAREA) | 0.529 | mi2 | 0.15 to 1400 | | |
| log10(0.001 x MINBELEV) | 0.104 | ft | 2230 to 7020 | | |
| sep_log | 0.38185 | | | | |
| avp | 0.146 | | | | |
| model_error_variance | 0.127 | | | | |
| n_sites | 24 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 4000) | 3.6020599913279625 | | | | |
| log10(DRNAREA) | 0.478 | mi2 | 0.15 to 1400 | | |
| log10(0.001 x MINBELEV) | -2.13 | ft | 2230 to 7020 | | |
| sep_log | 0.348024 | | | | |
| avp | 0.121 | | | | |
| model_error_variance | 0.1 | | | | |
| n_sites | 24 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5083; Table 4; Table 5; Table A5

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 11600) | 4.064457989226918 | | | | |
| log10(DRNAREA) | 0.476 | mi2 | 0.15 to 1400 | | |
| log10(0.001 x MINBELEV) | -2.56 | ft | 2230 to 7020 | | |
| sep_log | 0.371858 | | | | |
| avp | 0.138 | | | | |
| model_error_variance | 0.112 | | | | |
| n_sites | 24 | | | | |

**Worked value.** At DRNAREA = 14.49 mi2, MINBELEV = 3957 ft:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 81.63 | | |
| 0.01 | 766.8 | | |
| 0.002 | 1224 | | |

## Judgment calls stored with the state

### notes

- All 6 regions (1_2, 3, 4, 5, 6_8, 7) at all 11 AEPs. Transcribed from SIR 2016-5083 ver. 1.1 (April 2017): equations, MEV, AVP, SEP and n from Table 4 (report pages 20-21); variable limits from Table 5 (page 23); covariance matrices [X^T Lambda^-1 X]^-1 from Table A5 of sir20165083_appendixa.xlsx. Values were double-entered (hand transcription vs. programmatic parse of the PDF text) with zero disagreements, and cross-checked against the live NSS service (Idaho = NSS region 16, citation 39). Units: model_error_variance and avp are Table 4's MEV and AVP columns, log10 units squared, copied as printed. sep_log is derived from Table 4's SEP (percent) as sqrt(ln(1 + (SEP/100)^2)) / ln(10); the report's SEM and pseudo-R2 are not stored. Intercept is log10 of the printed power-form coefficient. AEP 0.667 and 0.429 are the report's Q67 and Q43 (1.5- and 2.33-year recurrence; NSS PK66_7AEP and PK42_9AEP). Scaled terms are stored as published, using Variable.scale/offset, so every Table A5 covariance matrix is copied as printed with no rebasing: region 4's (F/100 + 1)^b, F = LC11FOREST in percent, is log10 with scale 0.01 and offset 1, and region 7's (Emin/1,000)^b, Emin = MINBELEV in feet, is log10 with scale 0.001. Limits stay in the published units (percent, feet). Table A5's row order is the intercept followed by the variables in printed-equation order (region 4: A, F, P); for region 4 this was confirmed by MEV + mean x'Ux over Table A2's 28 region 4 sites reproducing Table 4's AVP (to 0.23% when MEV and AVP are recovered from the SEM and SEP percents), while the same check is off by a factor of 25 or more if P and F are swapped or F is taken as log10(F + 1). PRECPRIS10 is NSS's code for the report's mean annual precipitation (Table 2 lists it as PRECIP, PRISM). NSS discrepancies found while cross-checking (NSS, not this file, is wrong): region 1_2 DRNAREA maximum is 107,000 mi2 in NSS but 10,700 in Table 5; NSS reports region 6_8's SEP percentages for region 7.

## Sign-off

- Name:
- Date:
- What was checked:
- What differed:
