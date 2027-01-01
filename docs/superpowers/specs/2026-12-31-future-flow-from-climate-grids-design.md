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
RMJOC-II report's printed changes in peak flow at named sites for a reader of the Columbia dataset.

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

These are unregulated simulated flows, one scenario and one of the study's four hydrologic configurations; the
other 163 runs were not downloaded.

