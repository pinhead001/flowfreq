# WA: regression equations to check against the report

- Generated: 2026-12-22 by `tools/gen_spot_check.py`
- JSON: `flowfreq/data/regression/WA.json`, status `verified`
- JSON blob: `91abe6da7bd51c0f6f34e67e21aef73663a1bad2`

Fill in **Report prints** from the report and tick **OK**, or write what differs. Stored values are
exactly as in the file. Where the report prints a multiplier instead of a base-10 intercept, compare
it with 10^b.

## Source reports

- Mastin, M.C., Konrad, C.P., Veilleux, A.G., and Tecca, A.E., 2016, Magnitude, frequency, and trends of floods at gaged and ungaged sites in Washington, based on data through water year 2014 (ver. 1.2, November 2017): U.S. Geological Survey Scientific Investigations Report 2016-5118
  - version: 1.2, November 2017
  - doi: 10.3133/sir20165118
  - url: https://pubs.usgs.gov/publication/sir20165118
  - pdf: https://pubs.usgs.gov/sir/2016/5118/sir20165118.pdf
  - covariance_download: https://pubs.usgs.gov/sir/2016/5118/sir20165118_floodqtools.xlsm
  - tables: ["Table 6", "Table 7"]
  - nss: {"state_region_id": 51, "citation_id": 150, "regression_region_ids": [717, 718, 719, 720]}

## Equations

### 1: Regression Region 1 (NSS GC1750, regression region 717)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (full precision from sir20165118_floodqtools.xlsm)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 3.846) | 0.5850092799024611 | | | | |
| log10(DRNAREA) | 0.745 | mi2 | 0.25 to 3304 | | |
| PRECPRIS10 | 0.032 | in | 9.82 to 52.45 | | |
| CANOPY_PCT | -0.0078 | percent | 0.0 to 77.4 | | |
| sep_log | 0.348403 | | | | |
| model_error_variance | 0.113 | | | | |
| n_sites | 93 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (full precision from sir20165118_floodqtools.xlsm)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 92.47) | 1.966000857628784 | | | | |
| log10(DRNAREA) | 0.649 | mi2 | 0.25 to 3304 | | |
| PRECPRIS10 | 0.022 | in | 9.82 to 52.45 | | |
| CANOPY_PCT | -0.013 | percent | 0.0 to 77.4 | | |
| sep_log | 0.344353 | | | | |
| model_error_variance | 0.108 | | | | |
| n_sites | 93 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (full precision from sir20165118_floodqtools.xlsm)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 193.2) | 2.2860071220794747 | | | | |
| log10(DRNAREA) | 0.624 | mi2 | 0.25 to 3304 | | |
| PRECPRIS10 | 0.02 | in | 9.82 to 52.45 | | |
| CANOPY_PCT | -0.0143 | percent | 0.0 to 77.4 | | |
| sep_log | 0.407196 | | | | |
| model_error_variance | 0.152 | | | | |
| n_sites | 93 | | | | |

**Worked value.** At DRNAREA = 28.74 mi2, PRECPRIS10 = 31.14 in, CANOPY_PCT = 38.7 percent:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 232.4 | | |
| 0.01 | 1243 | | |
| 0.002 | 1843 | | |

### 2: Regression Region 2 (NSS GC1751, regression region 718)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (full precision from sir20165118_floodqtools.xlsm)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 1.445) | 0.15986784709256668 | | | | |
| log10(DRNAREA) | 0.877 | mi2 | 0.42 to 1322 | | |
| PRECPRIS10 | 0.0253 | in | 8.86 to 84.2 | | |
| CANOPY_PCT | -0.002 | percent | 0.0 to 81.8 | | |
| sep_log | 0.29688 | | | | |
| model_error_variance | 0.082 | | | | |
| n_sites | 89 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (full precision from sir20165118_floodqtools.xlsm)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 68.549) | 1.836001123638301 | | | | |
| log10(DRNAREA) | 0.814 | mi2 | 0.42 to 1322 | | |
| PRECPRIS10 | 0.0151 | in | 8.86 to 84.2 | | |
| CANOPY_PCT | -0.0132 | percent | 0.0 to 81.8 | | |
| sep_log | 0.353504 | | | | |
| model_error_variance | 0.116 | | | | |
| n_sites | 89 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (full precision from sir20165118_floodqtools.xlsm)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 169.82) | 2.229988836544811 | | | | |
| log10(DRNAREA) | 0.796 | mi2 | 0.42 to 1322 | | |
| PRECPRIS10 | 0.013 | in | 8.86 to 84.2 | | |
| CANOPY_PCT | -0.0159 | percent | 0.0 to 81.8 | | |
| sep_log | 0.409244 | | | | |
| model_error_variance | 0.155 | | | | |
| n_sites | 89 | | | | |

**Worked value.** At DRNAREA = 23.56 mi2, PRECPRIS10 = 46.53 in, CANOPY_PCT = 40.9 percent:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 287.5 | | |
| 0.01 | 1305 | | |
| 0.002 | 1892 | | |

### 3: Regression Region 3 (NSS GC1752, regression region 719)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.0294) | -1.5316526695878427 | | | | |
| log10(DRNAREA) | 0.899 | mi2 | 0.08 to 2605 | | |
| log10(PRECPRIS10) | 1.75 | in | 33.29 to 168.0 | | |
| sep_log | 0.179725 | | | | |
| model_error_variance | 0.031 | | | | |
| n_sites | 142 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.182) | -0.7399286120149252 | | | | |
| log10(DRNAREA) | 0.898 | mi2 | 0.08 to 2605 | | |
| log10(PRECPRIS10) | 1.587 | in | 33.29 to 168.0 | | |
| sep_log | 0.211627 | | | | |
| model_error_variance | 0.043 | | | | |
| n_sites | 142 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 0.281) | -0.5512936800949201 | | | | |
| log10(DRNAREA) | 0.9 | mi2 | 0.08 to 2605 | | |
| log10(PRECPRIS10) | 1.542 | in | 33.29 to 168.0 | | |
| sep_log | 0.232675 | | | | |
| model_error_variance | 0.052 | | | | |
| n_sites | 142 | | | | |

**Worked value.** At DRNAREA = 14.44 mi2, PRECPRIS10 = 74.78 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 616.5 | | |
| 0.01 | 1884 | | |
| 0.002 | 2408 | | |

### 4: Regression Region 4 (NSS GC1753, regression region 720)

**AEP 0.5.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (covariance in the P/10 basis; see notes)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 15.346) | 1.185995193864714 | | | | |
| log10(DRNAREA) | 0.911 | mi2 | 0.18 to 2230 | | |
| 0.1 x PRECPRIS10 | 0.073 | in | 11.94 to 186.6 | | |
| sep_log | 0.214097 | | | | |
| model_error_variance | 0.045 | | | | |
| n_sites | 139 | | | | |

**AEP 0.01.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (covariance in the P/10 basis; see notes)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 91.411) | 1.9609984599773036 | | | | |
| log10(DRNAREA) | 0.921 | mi2 | 0.18 to 2230 | | |
| 0.1 x PRECPRIS10 | 0.04 | in | 11.94 to 186.6 | | |
| sep_log | 0.22044 | | | | |
| model_error_variance | 0.047 | | | | |
| n_sites | 139 | | | | |

**AEP 0.002.** U.S. Geological Survey Scientific Investigations Report 2016-5118; Table 6; Table 7 (covariance in the P/10 basis; see notes)

| Term | Stored | Units | Range | Report prints | OK |
|---|---|---|---|---|---|
| intercept (10^b = 134.28) | 2.128011332575975 | | | | |
| log10(DRNAREA) | 0.926 | mi2 | 0.18 to 2230 | | |
| 0.1 x PRECPRIS10 | 0.033 | in | 11.94 to 186.6 | | |
| sep_log | 0.234006 | | | | |
| model_error_variance | 0.053 | | | | |
| n_sites | 139 | | | | |

**Worked value.** At DRNAREA = 20.03 mi2, PRECPRIS10 = 99.27 in:

| AEP | flowfreq, cfs | By hand | OK |
|---|---|---|---|
| 0.5 | 1249 | | |
| 0.01 | 3605 | | |
| 0.002 | 4581 | | |

## Judgment calls stored with the state

### notes

- Transcribed from SIR 2016-5118 ver. 1.2 (November 2017; the version history says ver. 1.2 revised Regression Regions 1 and 2 in Tables 6 and 7). Equations, n, Sp and ranges from Table 6 (report p. 36); model error variance and covariance [X^T Lambda^-1 X]^-1 from Table 7 (pp. 39-42). Table 6 and Table 7 were double-entered (hand transcription from rendered pages vs. a regex parse of pdftotext -table output): 804 cells, 0 disagreements. Every equation also reproduces the report's own Table 8 regional-regression estimates at the Table 5 gage characteristics (4,064 of 4,120 values exact at 3 significant figures, 46 more within 1%), and matches live NSS (Washington, citation 150, regression regions 717-720, codes GC1750-GC1753), whose equation strings carry the same coefficients. Equation forms: Regions 1 and 2 Q = a A^b 10^(cP) / 10^(d CAN); Region 3 Q = a A^b P^c; Region 4 Q = a A^b 10^(cP). Stored as intercept = log10(a), DRNAREA log10, PRECPRIS10 identity (log10 in Region 3), CANOPY_PCT identity with coefficient -d. PRECPRIS10 and CANOPY_PCT are NSS's codes for the report's P (PRISM 1981-2010 mean annual precipitation, Table 5 PRECIP) and CAN (NLCD 2001 area-weighted canopy, percent). Limits are Table 6's ranges; NSS's differ slightly (it rounds them: Region 1 DRNAREA max 3310 vs 3,304; Region 3 PRECPRIS10 min 33.2 vs 33.29). Units: model_error_variance is Table 7's sigma_delta^2 (log10 units squared) as printed. sep_log is Table 6's Sp (average standard error of prediction, percent) converted as sqrt(ln(1 + (Sp/100)^2)) / ln(10). The report publishes no AVP, so avp is not stored; SEM and pseudo-R2 are not stored. n_sites is Table 6's number of stations; with it evaluate() reproduces Table 7's t critical values (1.662, 1.6630, 1.6559, 1.656). Covariance: Regions 1 and 2 are taken at full precision from the report's Flood Q Tools workbook (sir20165118_floodqtools.xlsm, sheet 'Flood Q Regression Tool'), whose values round to Table 7's 4 significant figures except at three cells where Table 7 is misprinted: Region 1 AEP 0.01 (CAN, A) is printed +1.560e-5 below the diagonal but -1.560e-5 above it (workbook -1.5602854e-5); Region 2 AEP 0.5 (P, Intercept) is printed -1.276e-4 below the diagonal but -1.267e-4 above it (workbook -1.2665308e-4); Region 2 AEP 0.1 (P, P) is printed 5.287e-6 (workbook 5.2784385e-6). The workbook matrix reproduces the report's worked example (p. 43: Region 2, AEP 0.01, x'Ux = 0.00868359) exactly; Table 7's rounded values give 0.0086777. Region 3's covariance is Table 7 as printed (the workbook carries the same 4 significant figures). The row order is intercept then A, P, CAN, in the log10(A), raw P, raw CAN basis: MEV + mean x'Ux over each region's calibration gages (Table 5, 'Used in Regional Regression? = Yes') reproduces Sp^2 within 0.5% (Regions 1 and 2) and 1.1% (Region 3). Region 4's covariance is Table 7 as printed (p. 42; column header 'P (inches)', no footnote), double-entered (48 cells, 0 disagreements), in the basis [1, log10(A), P/10]: PRECPRIS10 carries scale = 0.1 and its coefficient is stored times 10 (0.004 -> 0.04 at AEP 0.01), so every Region 4 estimate is unchanged. The P/10 basis is the regression's own. (1) With P/10, MEV + mean x'Ux over the 139 calibration gages reproduces Table 6's Sp within 0.5 percent at every AEP; with raw P it is 2.6 to 2.9 times Sp, and the P coefficient would be insignificant (t about 1.3). (2) An independent GLS refit of the report's own data (tools/wa_region4_refit.py; docs/WA_REGION4_REFIT.md) puts the P variance of [X' Lambda^-1 X]^-1 at 1.2 times Table 7's printed value in the P/10 basis and 0.012 times it with raw P; the same refit reproduces Regions 1-4's coefficients and MEV (MEV within 0.89-1.13 of Table 7). The report's downstream computations nevertheless apply the printed matrix to raw P: the text (eq. 8) defines X_i as the characteristics 'as used in the regression equation', the Flood Q Tools workbook builds Region 4's row as [1, LOG10(DA), P] (cell BN4), and Table 8's WIE weighted estimates invert to a regression variance matching raw P (median ratio 0.985 over 338 Region 4 gage-AEP pairs; PR #65). flowfreq follows the regression, so its Region 4 prediction intervals are about 3 times narrower than the workbook's and its weighted estimates give the regression more weight than Table 8 does. tests/test_regression_washington.py pins both the stored basis and the report's raw-P usage. The Flood Q Tools workbook's own Region 2 DRNAREA range (0.42-1820) disagrees with Table 6 (0.42-1,322) and with NSS (1330); Table 6 is used. The workbook also gives a to more digits than Table 6 at three AEPs (Region 2 AEP 0.002 169.824; Region 4 AEP 0.005 108.893 and 0.002 134.276); Table 6's printed values, which NSS also uses, are stored. NSS labels its citation ver. 1.1 (October 2016) but its Region 1 and 2 coefficients are ver. 1.2's.

## Sign-off

- Name:
- Date:
- What was checked:
- What differed:
