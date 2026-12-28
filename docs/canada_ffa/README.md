# Canadian flood frequency practice: references and what they say

Reference documents for Canadian test development. The documents are not committed (size,
and each publisher keeps its copyright). `references.json` lists them,
`python tools/fetch_canada_references.py` downloads them into `downloads/canada_ffa/`
(gitignored), and `fetched.json` records size and SHA-256 of what arrived on 2026-12-28.
Tables transcribed from them, and the HYDAT records they were computed from, are in
`tests/fixtures/canada_ffa/`.

## What was read (page numbers are PDF pages)

No province prescribes one method as Bulletin 17C does in the United States.

| Jurisdiction | Document | What it says |
|---|---|---|
| Canada | Federal procedures v2.0 (2023), pp. 64-80 | Either "a USGS 17C Log-Pearson Type III" fit or the best of several distributions by goodness of fit (p. 74). Bulletin 17C for zero flows, low outliers (multiple Grubbs-Beck) and regional skew (pp. 74, 76, 80); EMA for censored or historical records (p. 79). More than 10 years for a single-station fit, regional methods under 25 (p. 75). Calendar or hydrologic year is the analyst's choice (p. 76). Design flood by jurisdiction: Table 5.2 (p. 64). |
| ON | Draft Flooding Hazard guide (2026), pp. 66-72 | Lists Gumbel, lognormal, LN3, LP3 and GEV; GEV tends to fit the north, LN3 the centre and south (p. 71). Maximum likelihood and L-moments preferred, moments as fallback (p. 72). Bulletin 17C for low outliers (p. 66). |
| ON | Flood Flow Statistics user guide | LN3 reported for 297 Great Lakes gauges, CFA 3.1, maximum likelihood, HYDAT to 2012, calendar years (pp. 13-16, 28). Appendix C: sample statistics and LN3 parameters by station. |
| QC | Guide méthodologique (2025), pp. 41-42 | Names log-normal, gamma, log-Pearson and GEV as examples; prescribes none; the choice rests with the analyst. |
| NL | Regional FFA, 2014 update, pp. 18-33 | LN3, kept from the 1999 study; HEC-SSP 2.0; instantaneous peaks to 2012, gaps estimated from daily maxima by regression. Table 3-5: quantiles by station. |
| NB | Caissie and others (2021), pp. 11-13 | GEV for annual maxima, generalized Pareto for peaks over threshold. |
| BC | Kootenay streamflow inventory (2020), p. 11 | Bulletin 17B, LP3, HEC-SSP. Table 4: quantiles by station. |
| AB | Six case studies (2001); Extreme flood guidelines (2004) | Downloaded, not yet read closely. |
| MB | Structures design manual (2011) | No flood frequency distribution named. |
| YT | Upper Liard flood study (2026), p. 18 | Six distributions (Gumbel, GEV, LN2, LN3, LP3, PE3) fitted by L-moments and compared. |
| NT | Ice jam flood mapping guidelines | Stage frequency for ice jams; no discharge distribution named. |

Not read: Saskatchewan, Nova Scotia, Prince Edward Island and Nunavut (no document obtained).

## Not downloaded

| Document | Why |
|---|---|
| EGBC Legislated Flood Assessments (2018); APEGBC Flood Mapping in BC (2017) | www.egbc.ca answers an automated request with 403. Download by hand. |
| Ontario MNR Technical Guide (2002) | thamesriver.on.ca answers 406; the 2026 draft replaces it. |
| Alberta open-water hydrology reports (Red Deer; Bow, Elbow, Highwood, Sheep) | The URLs are wrong (404). |
| Nova Scotia Municipal Flood Line Mapping (2024) | 404. |
