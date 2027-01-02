# Future flow from climate grids: design and pilot findings

Date: 2026-12-31. Status: pilot run; the owner's decisions of 2027-01-01 are at the end. The owner asked for future flow from climate grids, with
British Columbia as the pilot and the Columbia River basin as the large-scale test.

## Intent

A future-condition flood estimate at a site from published climate grids, by the roadmap's "regression
space-for-time" route (`docs/MASTER_ROADMAP.md` section 6.3.1): put a projected climate input into a regional
equation that already uses one, and report the change with the spread across climate models
(`future_flow.regression_change_factors`, `ensemble_ratio_summary`).

## Non-goals

- A rainfall-runoff model, or downscaling.
- A shipped factor set. A factor from this route is site-level and carries its scenario, period and sources.
- Replacing the regulatory estimate: both columns stay, as `apply_change_factors` already does.

## Data

| What | Source | Note |
|---|---|---|
| Baseline precipitation | AdaptWest ClimateNA v7.3, 1961-1990 normal | Already used for BC's equations |
| Projected precipitation | Same product: 9 CMIP6 models and an 8-model mean, SSP1-2.6 to SSP5-8.5, 2011-2040 to 2071-2100 | One 48 MB grid per model, scenario and period, read from a 1.1 GB archive by byte range |
| Columbia test | Chegwidden, Nijssen, Rupp and Mote (2017), UW and Oregon State, doi:10.5281/zenodo.854763 | Daily streamflow 1950-2099 at 396 sites, 172 runs (CMIP5, RCP4.5 and 8.5). One 37 GB archive; streamflow only, no grids |

The study's gridded forcings and model output were on hydro.washington.edu, which no longer serves them. The
Zenodo record holds streamflow at sites.

## Pilot, British Columbia

BC's equations have the form Q = 10^A area^B MAP^C elevation^D, so with area and elevation fixed the change
factor is (future MAP / baseline MAP)^C. At 75 reference stations, eight-model mean, 100-year 1-day flow:

| Scenario | Period | Precipitation ratio | Factor (median) | Range across models |
|---|---|---|---|---|
| SSP2-4.5 | 2041-2070 | 1.07 | 1.07 | 1.02 to 1.13 |
| SSP2-4.5 | 2071-2100 | 1.09 | 1.10 | 1.04 to 1.16 |
| SSP5-8.5 | 2041-2070 | 1.08 | 1.09 | 1.01 to 1.14 |
| SSP5-8.5 | 2071-2100 | 1.13 | 1.14 | 1.01 to 1.24 |

The exponent C runs from 0.42 to 1.81 by region, so the same precipitation change gives 1.04 in region 14.4 and
1.20 in 14.2.

## Test against the Columbia projections (first pass)

At 24 unregulated Canadian Columbia stations that the UW/OSU dataset also simulates, the change in the 10-year
annual maximum daily flow from 1961-1990, RCP8.5 (nine of the ten VIC-P1 BCSD runs; the download dropped before
the tenth and before any RCP4.5 run), against the regression's factor for SSP5-8.5:

| Period | Simulated, median | Simulated, station range | Regression, median | Regression, station range | Correlation |
|---|---|---|---|---|---|
| 2041-2070 | 1.09 | 0.89 to 1.28 | 1.04 | 1.04 to 1.10 | -0.13 |
| 2070-2099 | 1.15 | 0.85 to 1.61 | 1.06 | 1.05 to 1.17 | 0.14 |

**The regression route does not reproduce the simulated change.** It gives a small, nearly uniform increase. The
simulations give decreases on the Kettle and Granby (0.85), little change on the Slocan and Lardeau, and large
increases on the Similkameen and Tulameen (1.5 to 1.6). Those differences come from snow and temperature, which
an equation in mean annual precipitation cannot see.

Limits of this comparison: nine runs of 172 and one hydrologic model; CMIP5 against CMIP6; 30-year samples; and
the simulation is a model, not an observation.

## Open decisions for the owner

1. Whether to build the regression route at all, given the test. It could ship as a labelled lower-information
   estimate, or be dropped.
2. Whether flowfreq should instead read simulated daily flows (this dataset, or PCIC's for BC) and report the
   change in fitted quantiles with the ensemble spread. That is the roadmap's "rainfall-runoff pathway"
   interface: accept simulated annual maxima, run the fit, apply `ensemble_ratio_summary`.
3. The scenarios and periods to report by default.

## Acceptance, when something is built

A published source for each: the NCHRP 15-61 worked examples already reproduced for the arithmetic, and the
RMJOC-II report's printed changes in peak flow at named sites for a reader of the Columbia dataset. (That report
prints none; Queen et al. (2021) Table 1 took its place, below.)

## Review focus

The baseline period must be the one the equations were fitted with (1961-1990 for BC). BC's bulletin prints no
calibrated range for precipitation, so the range check NCHRP 15-61 requires cannot be made there.

## Decided 2027-01-01, and the design that follows

Owner: the regression route is dropped; flowfreq reads simulated daily flows and reports the change in fitted
quantiles with the ensemble spread. The UW/OSU streamflow dataset is the product meant.

### `flowfreq.simulated_flows`

Intent: for one site, take each run's daily flows, fit Bulletin 17C (station skew) to the water-year maxima of a
baseline and a future period, and report each run's ratio of quantiles, the ensemble mean, its confidence limits
and the range across runs; return the mean ratios as a site-level `ChangeFactorSet`. `read_crcc` and
`read_crcc_archive` read the UW/OSU dataset's site files.

Non-goals: downloading the 37 GB archive; choosing runs, scenarios or periods for the caller; bias correction;
a statement about instantaneous peaks (the flows are daily means); NCHRP 15-61's substitution of the 10 percent
AEP ratio for rarer floods, which is for precipitation grids.

Acceptance: no published table is reproduced yet. The tests are arithmetic (a run scaled by 1.25 in the future
gives 1.25 at every AEP) and a real file's header. The RMJOC-II Part I report prints changes in peak flow at
named sites; comparing with it needs the report (bpa.gov, not reachable from the build session) and more of the
archive than the nine runs downloaded.

Review focus: a ratio is a run against itself, so model bias largely cancels, but a 30-year fit of a 1 percent
AEP flood is noisy on both sides; the confidence limits are of the ensemble mean and are far narrower than the
spread of runs, which the summary shows beside them; a run whose fit is refused is left out and logged.

### Large-scale run, 2027-01-01

All 396 sites, the nine RCP8.5 runs of one configuration (VIC-P1, BCSD), 2070-2099 over 1961-1990: 3,564 pairs
of Bulletin 17C fits, none refused.

| | 50 percent AEP | 10 percent AEP | 1 percent AEP |
|---|---|---|---|
| Median site, mean ratio over runs | 1.28 | 1.36 | 1.43 |

- 97 percent of sites have a mean ratio above 1 at the 10 percent AEP, and 73 percent above 1.2. At 70 percent
  of sites all nine runs agree on an increase; at none do all agree on a decrease.
- The pattern is by latitude: median 1.49 south of 44 N, 1.36 at 46-48 N, 1.14 north of 49 N. The lowest are the
  Kettle and Granby (0.85); the highest are near 2 (Owyhee, Packwood, Oak Grove, Elwha).
- The mainstem changes little: The Dalles 1.08, Grand Coulee 1.01, against Lower Granite 1.25 and the
  Willamette at Albany 1.53.
- The runs disagree by a typical factor of 1.5 at the 10 percent AEP and 2.0 at the 1 percent AEP (largest ratio
  over smallest at a site).

These are unregulated simulated flows, one scenario and one of the study's four hydrologic configurations. The
whole archive was read the next day (below).

### Check against a published table, 2027-01-02

Queen, Mote, Rupp, Chegwidden and Nijssen (2021), Hydrol. Earth Syst. Sci. 25, 257-272,
doi:10.5194/hess-25-257-2021, Table 1, prints the ratio of the 10-year and 100-year floods of 2050-2099 to those
of 1950-1999 at 75 sites: the average of 40 runs (RCP8.5, MACA downscaling, ten GCMs, four hydrologic
configurations), with the smallest and largest. The study fitted a generalized extreme value distribution. The
RMJOC-II report itself (Part I, 2018) shows flood changes only in figures.

The whole archive (36.7 GB, 172 runs) was downloaded and each run reduced to water-year maxima at all 396 sites.

| Compared with Table 1, 75 sites | 10-year mean ratio | 100-year mean ratio |
|---|---|---|
| GEV by maximum likelihood, the study's method (checks the data and the choice of runs) | within 0.02 at all 75; 54 within 0.01 | within 0.09 at all 75; 38 within 0.01 |
| `simulated_change`, Bulletin 17C, on the daily flows | within 0.02 at 74; worst 0.025 (Columbia Falls) | within 0.05 at 63, 0.10 at 74; worst 0.13 (Yakima, 2.15 against 2.28) |

Bulletin 17C's 100-year ratio is lower than the study's by a median 0.02. The smallest and largest 10-year
ratios among the runs agree to a median 0.01. A two-parameter Gumbel fit, which the study's text names, does not
reproduce the 100-year column (median 0.07 low); the three-parameter fit does.

`tests/test_simulated_flows_queen.py` holds two of the 75 sites (The Dalles and Albany; 80 fits each takes about
half a minute, so the test is marked `slow`): mean 10-year ratio within 0.02, 100-year within 0.10.

### Other scenarios and configurations, 2027-01-02

Bulletin 17C ratios, 2050-2099 over 1951-1999, at the same 75 sites for 160 runs (12,000 pairs of fits, none
refused). The 12 dynamically downscaled runs end in water year 2051 and are left out.

| Runs | 10-year, median site | 100-year, median site |
|---|---|---|
| RCP4.5, BCSD (40) | 1.18 | 1.18 |
| RCP4.5, MACA (40) | 1.18 | 1.20 |
| RCP8.5, BCSD (40) | 1.29 | 1.32 |
| RCP8.5, MACA (40) | 1.28 | 1.36 |
| RCP8.5, MACA, VIC P1 / P2 / P3 (10 each) | 1.27 / 1.28 / 1.29 | 1.34 / 1.29 / 1.37 |
| RCP8.5, MACA, PRMS (10) | 1.32 | 1.53 |

- RCP4.5's increase is 0.63 of RCP8.5's at the median site, which is the two-thirds the study reports.
- By river, the 10-year ratio under RCP4.5 and RCP8.5 (MACA): mainstem Columbia 1.08 and 1.08, Snake 1.16 and
  1.30, Willamette 1.34 and 1.45, Yakima 1.46 and 1.80, Salmon 1.04 and 1.07.
- What the runs disagree over, as the standard deviation of the 10-year ratio at the median site (RCP8.5): 0.11
  across GCMs, 0.07 across hydrologic configurations, 0.03 between downscaling methods. A set of runs from one
  hydrologic model understates the spread.
- The nine BCSD VIC-P1 runs of the large-scale run above are one of these sixteen groups, and 2070-2099 over
  1961-1990 is a later, shorter pair of periods; its medians are not comparable with this table's.

