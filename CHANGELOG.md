# Changelog

All notable changes to FlowFreq (formerly HydroLib) are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `flowfreq.simulated_flows`: future-condition change factors from simulated daily flows. For each run of a
  hydroclimate study it fits Bulletin 17C to a baseline and a future period and takes the ratio of quantiles;
  `simulated_change` reports the ensemble mean, its confidence limits and the range across runs, and returns a
  site-level `ChangeFactorSet`. `read_crcc` and `read_crcc_archive` read the Columbia River Climate Change
  dataset (UW and Oregon State, doi:10.5281/zenodo.854763), which is not shipped or fetched. Checked against
  Queen et al. (2021), Table 1: the mean 10-year ratio of 40 runs is within 0.02 of the printed value at 74 of
  75 sites, the 100-year within 0.10 at 74 (the study fitted a GEV); two sites are in the tests.

## [0.35.0] - 2027-01-01

Reports move to flowfreq-report; Water Survey of Canada gages, Canadian regional equations and basin
characteristics from national grids.

**Read before upgrading:** reports left flowfreq. They are now
[flowfreq-report](https://github.com/pinhead001/flowfreq-report), a separate package that depends on
flowfreq and carries the moved code's git history. Install it from that repository; it is not on PyPI.

| Before (flowfreq 0.34.0 and earlier) | Now (flowfreq-report) |
|---|---|
| `from flowfreq.reporting import ...` | `from flowfreq_report import ...` |
| `from flowfreq import HydroReport` | `from flowfreq_report import HydroReport` |
| `flowfreq report spec.json -o out.docx` | `flowfreq-report spec.json -o out.docx` |
| `flowfreq-mcp` (the `mcp` extra) | `flowfreq-mcp`, same name, from flowfreq-report's `mcp` extra |
| the `report` extra | flowfreq-report's `docx` extra |

Saved report specifications load unchanged.

### Removed

- `flowfreq.reporting`, `flowfreq.mcp_server` (`flowfreq-mcp`), `flowfreq.report` (`HydroReport`), the
  `flowfreq report` command, the `report` and `mcp` extras, and `docs/CHAT_REPORTS.md`: all moved to
  flowfreq-report.
- `analyze_gage` no longer writes `flood_frequency_report.md`, and its result has no `report_path`
  (`flowfreq_report.HydroReport(gage, analysis)` writes that report). It still draws the same figures.

### Added

- `wsc.instantaneous_peak_ratios`: each instantaneous annual peak against the daily mean flow of its day, with the
  peaks far above the station's usual ratio flagged. A screen: nothing is dropped. The factor is a required
  argument.
- `regression.british_columbia.estimate_at_stations` (the regional estimate for a list of stations, a refusal as a
  row) and `statewide.beside_regression` (that estimate beside each fit of a run, with their ratio).
- Fixed: `british_columbia.estimate`'s docstring said `duration_days=None` gives the instantaneous peak. The
  bulletin has no such equation and the function refuses None.
- Tests: BC Kootenay's 7-day low flow at 08NP002 now reproduces (the report kept the 307-day year 1992) and is no
  longer an expected failure. The other Canadian non-reproductions were looked at again and their notes say what
  was found.
- `wsc_basins.zone_shares` and `regression.british_columbia.region_of_basin`: a basin's share in each polygon of a
  zone layer, and from it the bulletin's region for a British Columbia basin (its dominant ecoprovince; all five
  stations the bulletin tabulates come out as printed). `estimate_at_station(station, None, ..., ecoprovinces=path)`
  reads the region this way. Across BC's 85 reference stations the equations' error against at-site fits of daily
  peaks is the size the bulletin reports, region by region (`docs/CANADA_BASIN_CHARACTERISTICS.md`).
- `regression.british_columbia.estimate_at_station`: British Columbia's regional equations from a WSC station
  number. Area is ECCC's polygon, median elevation is from MRDEM-30, and mean annual precipitation is from
  ClimateNA's 1961-1990 normal (`wsc_basins.mean_annual_precipitation`), which reproduces the bulletin's five printed
  values within 1.3 percent. At the Kitimat River the result is 0.2 percent below the bulletin's worked example.
  The region is still given by the caller. Needs the `basins` extra.
- `wsc_basins.elevation`: a station basin's median and mean elevation from Natural Resources Canada's MRDEM-30
  terrain model (the `basins` extra). It reproduces the median elevations British Columbia's flood bulletin prints
  for five stations within 1.1 percent.
- `wsc_basins.class_areas`: the area of each class of a categorical grid (by default Natural Resources Canada's
  2020 land cover) inside a station's basin. Needs the new optional extra, `pip install flowfreq[basins]`
  (`rasterio`). It does not feed a provincial equation: see `docs/CANADA_BASIN_CHARACTERISTICS.md`.
- `flowfreq statewide CODE --province`: the province-wide run from the command line, with `--reference-network`
  and `--allow-regulated`.
- `skew_study.station_table`, `peak_correlations` and `fit_from_table`: a constant regional skew study from a set
  of peak records, for a region with no published skew. flowfreq ships no skew derived this way.
- `statewide.run_province`: Bulletin 17C at every HYDAT station of a province or territory. A station HYDAT flags
  regulated is a refused row unless allowed. Fits use the station skew: no Canadian regional skew is published.
- `flowfreq.wsc_basins`: a Water Survey of Canada station's drainage polygon from Environment Canada's basin
  polygons, with its area and centroid. The archives are downloaded by the caller or with `fetch=True`. A polygon
  whose area is more than 5 percent from HYDAT's gross area is refused unless allowed.
- `regression.canada.estimate(code, ...)`: the provincial equations by province code.
- `flowfreq.record_floods`: `check` compares an estimate at 1 percent AEP or rarer with the largest recorded floods
  within 200 km on similar-sized basins. It warns and never changes an estimate. The floods are the largest peak at
  each of 18,341 catalog gages, downloaded 2026-12-28 (`load_gage_maxima`; `tools/build_record_maxima.py` rebuilds it), and
  the 883 floods of USGS Water-Supply Paper 1887's Table 1 (`load_record_floods`). See `docs/RECORD_FLOODS.md`.
- `validation.method_loo`: `compare_methods` and `summarize` score the regression, the area ratio, the
  regression-weighted transfer and the variance blend on one gage network, each gage left out in turn.
  Washington's result is in `docs/METHOD_LOO_WA.md`.
- `statewide.run_state` and `flowfreq statewide`: Bulletin 17C at every catalog gage of a state, each gage
  fitted or listed with the reason it was not; `compare_with_published` sets it beside a report's appendix.
- `mixed.combine` and `mixed.seasonal_maxima`: frequency curves of separate flood populations combined by the
  probability union (Crippen, 1978, USGS OFR 78-352, whose Merced River example it reproduces).
- `design_flows` and `flowfreq design-hydrograph`: design flows as a stepped inflow series, CSV and JSON.
- `freq_plot.plot_annual_peaks`: the annual peak bar chart `analyze_gage` draws (it was HydroReport's).
- `alberta`: Alberta Transportation's runoff-supply bound on peak flow, `q = d / (3.6 Tp)` times drainage area,
  from a runoff depth the caller reads from the department's map; composite for a basin over several map regions,
  and the map report's large-basin depth adjustment. An upper bound, not a T-year flood.
- `regression.new_brunswick`: New Brunswick's 2011 regional equations (Aucoin and others): 2- to 100-year daily
  mean floods and the mean annual flood from drainage area, with or without mean annual precipitation. Not
  instantaneous peaks; no limits. The area-only equations refit from the report's own station tables.
- `regression.canada.coverage()`: one row per province and territory saying whether its regional equations are
  built, partly covered by a binational USGS study in the library, or not found.
- `regression.british_columbia`: British Columbia's 2020 regional equations (Extreme Flood Project, Bulletin
  2020-1-RFFA): 10-, 100- and 200-year 1-, 3-, 5- and 10-day peak flows for eight ecozones and ecoprovinces from
  basin area, mean annual precipitation and median elevation. N-day mean flows, not instantaneous peaks; no limits,
  as the source gives none. Reproduces the bulletin's worked example.
- `regression.ontario`: Ontario's Unified Ontario Flood Method (MTO, 2016): 2- to 100-year floods in the Boreal
  Shield and Mixed Wood Plains from drainage area, lake and wetland area and mean annual precipitation, with the
  method's one-standard-error range. Reproduces all eight verification stations of the source.
- `crosswalk`: boundary gages published by both the USGS and the Water Survey of Canada. `wsc_for` / `usgs_for`
  give a gage's partner from a checked list of eleven pairs (ten on their peaks, one on its daily flows); `paired_peaks` puts the two peak records side by side,
  event by event, with both the water year and the calendar year and no merging.
- `regression.newfoundland`: Newfoundland and Labrador's 2014 regional regression equations (five regions, 2- to
  200-year floods, m3/s with cfs beside), with the guide's calibrated ranges, limits and station adjustment.
  Reproduces the Users' Guide's two worked examples.
- `wsc`: Water Survey of Canada gages. `WSCGage` (attributes, annual peaks, daily flows), `open_gage` (a USGS or a
  WSC gage by the number's shape), `station_info` and `require_unregulated` (HYDAT's regulation flag, from a station
  list shipped with the package), and `water_year_daily_maxima` (October-September maxima of daily flows as a peak
  frame). `analyze_gage` and `flowfreq ice-events` take a WSC number. `USGSgage` given one says to use `WSCGage`.
- `ice.ice_days_from_hydat_symbols`: HYDAT's "Ice Conditions" and "Estimated" as the flags the ice tools take.
- `alt_distributions.fit_gev`: a GEV fit, by maximum likelihood (reproduces Caissie and others' 2021 New Brunswick
  table at nine stations) or L-moments. `compare_distributions` gains `gev` and `gev_over_bulletin17c` columns, and
  a distribution with no solution is a blank column and a note, not an error.
- `tests/test_daily_tools_bc_kootenay.py`: flow duration reproduces BC's Kootenay Table 9 at five stations; the
  7-day low-flow frequency reproduces Table 8 at one of five (four strict xfails).
- `daily_sources.HydatGeometDailyBackend` (`get_daily_backend("hydat-geomet")`): daily mean flows for Water Survey
  of Canada stations, in the frame the daily tools take, in cfs, with HYDAT's symbol in `source_symbol`. At St. Mary
  River, 11,217 of 11,320 days shared with the USGS record agree within 0.5 percent.
- `alt_distributions.fit_ln3` and `compare_distributions`: a three-parameter lognormal fit beside a Bulletin 17C
  result, for Canadian review. Maximum likelihood as Environment Canada's CFA does it; reproduces Ontario's published
  parameters at 11 stations. Nothing computes it unless asked.
- `tests/test_bulletin17b_bc_kootenay.py`: `Bulletin17B` reproduces BC's published Kootenay quantiles (2020) at 52
  stations within 0.2 percent.
- `peak_sources.HydatGeometBackend` (`get_backend("hydat-geomet")`): annual peaks for Water Survey of Canada
  stations from Environment and Climate Change Canada's GeoMet API, in the same frame as the USGS backends.
  Flows are converted from m3/s to cfs. The `water_year` column holds HYDAT's calendar year, and a `year_basis`
  column says `"calendar"`; a frame without that column (the USGS backends) holds water years.
  `Estimated` becomes NWIS code 2; ice-affected and partial-day peaks are kept uncoded with a warning, and a
  `source_symbol` column carries HYDAT's symbol. `validate_peak_frame` keeps these two optional columns
  (`PEAK_OPTIONAL_COLUMNS`) after `PEAK_COLUMNS`.
  `daily_max_fill=True` fills years that have no instantaneous peak with the annual maximum daily mean, code 1.
  `fetch_station` gives the name, province, location and gross and effective drainage areas. Checked against the
  USGS record of St. Mary River at International Boundary (WSC 05AE027, USGS 05020500): of 93 peaks dated alike,
  91 agree within 0.5 percent. Regional skew and regression equations remain US-only.

### Fixed

- **`regulation.load_nid` no longer takes part of the National Inventory of Dams for the whole.** On
  2026-12-28 NID's national GeoPackage was a valid file holding a fraction of the inventory (14,689 dams kept
  from one download and 6,483 rows in another, of about 92,700); when that began is not known. `load_nid` cached it, so `use_current_nid=True` and `nid_storage_in_basin` counted a
  basin's storage from the dams that happened to be in it. A download with fewer than `NID_MIN_DAMS` (80,000)
  dams is now refused, and the national CSV is read instead; a cached copy that short is downloaded again whatever
  its age. A cache written from such a download is replaced by the next call.

## [0.34.0] - 2026-12-19

Regional skew for Montana, North Dakota, South Dakota and Wyoming: Bulletin 17B Plate I, as USGS applies it.

### Changed

- **Montana's regional skew is Bulletin 17B Plate I, as USGS Montana applies it.** No B-WLS/B-GLS study
  covers Montana, and current USGS practice (SIR 2025-5019 pp. 9-10; SIR 2018-5046) weights with Plate I,
  SE 0.55, statewide. `regional_skew_for_site`, `regional_skew_at` and `regional_skew_at_huc` (given a point
  or `site_no`) now return it for Montana sites:
  - the generalized skew USGS tabulated for the gage, from the SIR 2025-5019 and SIR 2018-5046 data
    releases (77 Montana gages; the 3 in both agree), else
  - the Plate I cell at the site, from the raster USGS PeakFQ ships (`b17b_skew.tif`, 4 km; a lookup of
    3,000 random points matches it exactly).

  Each carries MSE 0.3025 and a `BULLETIN 17B PLATE I` advisory (Bulletin 17C p. 31 does not recommend
  Plate I). **Read before upgrading:** western Montana (HU 1701) used to get the Pacific Northwest study's
  -0.07 with an advisory, and the rest of Montana raised; `regional_skew_at_huc` for a Montana HUC with
  neither a point nor `site_no` now raises, since Plate I varies by location. `allow_provisional=True`
  still returns the provisional east-of-the-Divide study where it applies. New: `flowfreq.plate_i`,
  `regional_skew.plate_i_skew`, `tools/build_plate_i_skew.py`.
- **North Dakota, South Dakota and Wyoming likewise.** SIR 2025-5019 is the current USGS method for all
  four states and applies Plate I, SE 0.55, in each (pp. 9-10); `plate_i.PLATE_I_STATES` is now MT, ND,
  SD and WY, with 28 more tabulated gages (16 ND, 6 SD, 6 WY). These states used to raise (pending rows);
  a Wyoming site in the Snake headwaters (HU 1704) used to raise as outside the Pacific Northwest study
  and now gets Plate I too. ND's NSS report (SIR 2015-5096) used zone means of station skews; SIR
  2025-5019 replaces that with Plate I.

## [0.33.0] - 2026-12-19

SonarQube findings: the two blockers, the report heading parse, and small fixes in the library and tools.

### Fixed

- **Report Markdown headings in linear time.** `reporting.blocks.parse_markdown` read headings with a regex that
  backtracked super-linearly: one 2,000-character heading line took 6 s, and a 20,000-character one did not
  finish. Report prose can come from a chat client through `flowfreq-mcp`. Headings are now read with string
  methods, with the same result on every line (checked against the old regex on 5,000 random lines).
- **`run_ffa` names a fit that left no results.** The check was an `assert` inside the function's
  `except Exception`, so the error came back as an empty string (and `python -O` removed the check).

## [0.32.0] - 2026-12-19

The priority-2 and -3 findings of the 2026-12-16 whole-repository review (items 14-39), each with a test that
fails without its fix.

**Read before upgrading:** results change in these cases.

- Native EMA confidence limits are kept monotone toward both tails, as `emafitpr`'s last step does: 48 of 1,519
  random records moved, by up to 28 %.
- QPPQ gives a tied donor flow the mean of its days' plotting positions; on records with many repeated flows,
  the driest transferred flows drop (one real gage: +22 % to under +1 % on its driest tenth).
- `estimate_from_characteristics` uses the region the caller names; a library selector (Indiana's `HIGHREG`)
  no longer replaces it.
- `leave_one_out` coverage is over scored rows only; negative gage heights count in the sub-daily metrics.
- The minimum versions are `pandas>=2.2` and `scipy>=1.10` (flowfreq raised on the old floors).
- New refusals:
  - a regional skew MSE of zero, half of the skew/MSE pair, or a negative MSE to the native engine;
  - duplicate water years and negative peak flows (the native engine fitted or dropped them);
  - historic peaks that no perception threshold covers, on the Fortran paths (`compare_engines`,
    `run_analysis(engine="fortran")`); the native engine still derives a period, and now logs it;
  - NaN or infinite basin characteristics and equation inputs;
  - a `gaged_ffa` perception threshold that is not whole years, runs backwards or is not positive, and a
    negative or non-finite low-outlier threshold;
  - a regional skew lookup for a state the HUC does not touch (unless their study is shared);
  - a validation comparison that leaves reference values uncompared or NaN, including one that compared nothing.

### Changed

- `validation.benchmarks.format_benchmark_report` returns the benchmark report as text.

### Deprecated

- `validation.benchmarks.print_benchmark_report` (it printed from library code); use `format_benchmark_report`.

### Fixed

- **`USGSgage.period_of_record` after assigning peaks.** It was cached on first read, and only
  `download_peak_flow` reset the cache: a gage read before its peaks were assigned through the
  `peak_data` setter kept returning `None` (or a replaced record's years). It is now computed from
  `peak_data` on each read.
- **LP3 density at small skew.** `core.log_pearson3_pdf` failed for every skew with 0.001 <= |skew| below
  about 0.167 (measured: it failed at 0.165 and worked at 0.17). There alpha = 4/skew² is large enough that
  `y ** (alpha - 1)` and `exp(gammaln(alpha))` overflow: a numpy float64 `log_q` got NaN (inf/inf; inf where
  only the second term overflowed, 0.16 to 0.165), and a Python float raised `OverflowError`. It is now
  computed in log space. Nothing in flowfreq calls it, so no fit result changes.
- **Frequency plot** (`freq_plot.plot_frequency_curve`): the curve and band are the fit's own quantiles and
  confidence limits (the band drawn was a textbook approximation, up to 13 % off, and the curve ignored MOM's
  conditional probability adjustment), and historic peaks are drawn at peakfq's Hirsch-Stedinger plotting
  positions (`hirsch_stedinger_positions`). `ReferenceResult.from_emafit` refuses more than 100 AEPs, which
  overran `emafitpr`'s arrays and ended the process.
- **Historic peaks without thresholds**: the engines fitted different records (Big Sandy's 1 % flood 26,380 vs
  28,849 cfs). peakfq has no default; the Fortran paths now refuse, naming the years.
- **Declared historic years**: when a perception threshold is declared for every historic year, `EMAParameters`
  and the perception-thresholds table no longer show a derived historic period as well. The fit is unchanged.
- **Monotone native EMA limits** (`emafit.f:485-491`), independent of the order the AEPs are asked in.
- **Regional skew MSE**: zero ended the Python process in the Fortran engine (`CHOL33`). The negative MSE
  `psf_convert` passes as `emafitpr`'s generalized-skew encoding still works with `engine="fortran"`.
- **After `engine="fortran"`**, `Bulletin17C.plot_frequency_curve` drew a native refit and overwrote `results`;
  it now draws the Fortran fit, and `get_perception_thresholds_table` refuses rather than refit.
- **Silent drops**: duplicate water years and negative flows are refused, naming the years; Method of Moments
  logs the zero-flow years it leaves out and records them in `n_zeros`.
- **`flowfreq validate` and `benchmark`**: comparisons pair AEPs through `flowfreq.aep`, fail on NaN or
  uncompared values (Big Sandy now compares all 14 flows), and print every group; both skews are compared and the
  tolerances tightened from 5 %/15 % to 0.1 %/0.5 %; `benchmark --format json` writes JSON alone to stdout
  (progress goes to stderr). `flowfreq --version` added.
- **Examples and docs**: `complete_example.py` repaired and run by the tests with downloads faked; the broken
  `Interactive-1.ipynb` and `santa_anna_17c_plot_01` removed; hard-coded output folders made relative. The
  vignettes' flow tables regenerated, the "-0.302 nationwide default" skew removed, and the CLI vignette shows
  real output. The record-extension caution tests now always reach their cautions. A CI job tests the declared
  dependency floors.
- **StreamStats regulated warnings** in every wording seen (Maine's "affected by regulation", Connecticut's
  "altered by upstream reservoirs"), wherever the warning sits in the list (`REGULATED_WARNING`).
- **NID download**: an HTTP 200 that is not a GeoPackage falls back to the cached copy instead of raising.
- **StreamStats batches**: an HTTP 200 that is not JSON, or not the expected shape, counts toward the
  three-failure stop (`StreamStatsBadReplyError`); 25 of 25 points were sent before. Minnesota's optional
  Rainy River lookup skips a timeout or 5xx and passes a 403/429 to the batch stop.
- **StreamStats refusals the batch stop missed**: a 403 or 429 from the NSS citations request is raised (it
  was logged and dropped), and a `bylocation` entry that is not an object (`[null]`) raises
  `StreamStatsBadReplyError`, so `BatchBreaker` counts both (issue #365).
- **Water Data peaks** page through the shared pager: an error body, a short page or a repeated next link is
  refused rather than read as fewer peaks. `waterdata.request` retries a connection dropped mid-body.
- **`load_flow_frame`** reads a local-time CSV across a clock change as UTC (it came back as text);
  **`parse_codes`** reads integer peak codes.
- **Report specifications** save an infinite perception threshold (no upper bound) in a `gaged_ffa` or
  `b17b_ffa` section as the string `"inf"`; `ReportSession.save` refused it, since strict JSON has no infinity.
- **Station skew** periods come from the peaks the fit kept, not the regulated peaks it dropped.
- **Ungaged AEPs** written 0.67 or 0.43 find the published 0.667 or 0.429 (library, Montana, future-flow section).
- **`transfer_variance.build_pairs`** leaves out the pairs of a gage without an at-site value or variance, and
  logs them (one NaN row failed `fit_dissimilarity` and `bootstrap_band`); `combine` refuses a NaN or infinite
  transfer, donor variance, `log_ar` or regression value instead of returning a NaN blend.
- **Report sections** take a deep copy of their options; Markdown figure links are URL-encoded (names with a
  space or `#`); `.docx` text is stripped of XML-invalid characters and the title and author properties cut to
  255 characters; the byline no longer ends "P.E..".
- **QPPQ**: seasonal transfers survive donor NaN days; `center_of_timing` counts days from dates and marks a year
  with missing days incomplete; `rank_donors` gives thin overlaps NaN and returns an empty ranking for no
  candidates.
- **`transfer_variance.leave_one_out`**: one gage without a value no longer breaks the other folds.
- **`report.HydroReport`** builds its figures after a fit with `engine="fortran"`. It plotted through the
  facade's native analyzer, which a Fortran fit leaves unset, and stopped on an assert; it now draws through
  `Bulletin17C.plot_frequency_curve`, which plots either engine's fit.

## [0.31.2] - 2026-12-18

From `release/0.31.x`; both fixes are in 0.32.0 as well.

### Fixed

- **numpy floor raised to 1.24.1** (was 1.23.2). numpy 1.23.x bundles OpenBLAS 0.3.20, which on CPUs it
  identifies as Cooperlake (AMD EPYC 9V45 and 9V74 among them) returns a wrong `np.linalg.solve`, and with it
  wrong GLS regressions, skew studies and transfer variances, with no error. It failed fifteen tests in the
  `Lowest dependencies` CI job on those runners only. numpy 1.24 bundles OpenBLAS 0.3.21, which is correct
  there; 1.24.0 is passed over because its `np.ma.masked_invalid` breaks matplotlib's `fill_between` on
  dates. `tests/test_linear_algebra_backend.py` names the cause if such a backend is installed again.

- **Sub-daily peak timing** (`subdaily.circular_hour_statistics`): peaks all at the same hour have
  concentration 1 and circular spread 0 whatever the hour. Rounding in the resultant length left a spread of
  ~1e-7 hours for about a third of hours, which failed the lowest-dependencies CI job on some runner CPUs.

## [0.31.1] - 2026-12-17

The thirteen priority-1 findings of a whole-repository review (2026-12-16), each with a test that fails without
its fix.

**Read before upgrading:** results change in these cases.

- Bulletin 17C fits of more than 150 years (systematic plus historic), fits whose EMA skew reaches -1.41 or
  passes +3, and fits whose confidence limits used to fall back to the symmetric formula now match peakfq 8.1.0
  where they did not.
- An ungaged estimate for a basin less than half in the state no longer blends alternative equation sets.
- New refusals:
  - a NaN regional skew, skew error or water year;
  - a perception-threshold row with neither form, or with bounds out of order;
  - a `region=` name whose words are in more than one region's name;
  - a report file name holding `< > : " / \ | ? *`, a control character, or a Windows device name.

### Fixed

- **EMA skew MSE for records over 150 years.** ADJE's reference record is capped at 150 years, as in
  `emafit.f`. Without the cap, 80 gaged years with history from 1800 gave a 1 % flood of 19,186 cfs against
  peakfq's 19,635.
- **EMA skew bounds.** The skew is floored at -1.41 on every EMA iteration, as `momsadj` does, and the +3 cap
  is gone: `kfactor` no longer clips. Jerome Fork (USGS 03134000, skew 3.605) had a 0.2 % flood 11.7 % low.
- **Confidence limits that fell back to the symmetric formula.** Where scipy's root-find stops,
  `mn2mvarb` falls back to peakfq's own step-halved Newton solver (MN2MVARB, with JMC2MNVB's Jacobian). On the
  worst record the limits now match peakfq within 0.07 %; they had been off by up to 3,520 %, and its
  `variance_log` up to 2.7 times too large. `FrequencyResults.ci_method`, `run_ffa`'s parameters and the
  limits frame's `attrs["ci_method"]` say how the limits were computed. The gaged report puts a caution in
  bold when they are not peakfq's.
- **Fortran-engine limits depended on AEP order**: `emafitpr` assumes ascending probabilities. The AEPs are
  now sorted, and rows come back in the order asked for.
- **`run_ffa` dropped `lower_cfs`/`upper_cfs` perception thresholds**, though its docstring accepts them.
- **NaN inputs.** A NaN regional skew or skew error more than doubled the 1 % flood. A NaN water year took
  memory until the process was stopped.
- **The regulated-record refusal missed station numbers without their leading zero.** `core.normalize_site_no`
  restores it in the regulation screen, `USGSgage`, `GageAttributes` and the legacy peak download.
- **Alternative equation sets for a basin partly out of state.** They were recognised only when their
  shares summed past 100 %, and were blended below that: Arizona's 1 % flow was 66 % high. The library's
  preference tiers, companions and gates now mark them as alternatives, and the in-state share
  replaces 100 % in the overlap rules.
- **An ambiguous `region=` name took the first match.** Tennessee's "2" gave hydrologic area 1, and Maryland's
  "Coastal Plain" gave the Eastern Coastal Plain. It is now refused, with the candidates listed.
- **`plot_frequency_curve`'s return-period axis** was copied before the x limits were set: 100 years sat at
  1.7 % AEP.
- **Report file names.** A colon on Windows wrote the report into a hidden stream of an empty file, and `NUL.docx`
  reported success and wrote nothing. `ReportSession.render`, `save` and `load` now refuse both.
- **Hamed-Rao Mann-Kendall on noise.** A factor of zero or less was clamped to 1e-12 and reported p ~ 0, on
  about 1.2 % of white-noise records. The uncorrected variance is used instead; `MannKendallResult` gains
  `variance_factor` and `variance_factor_note`.
- **StreamStats batches** stop at the first 403 or 429, across stages and chunks (issue #365's rule). A 403
  used to read as a bad point, so every remaining point was asked. `BatchBreaker` is public. The tools that
  loop over sites (`wave_qa`, `nationwide_smoke`, the Montana and Oregon builders) stop the same way and exit
  non-zero.

## [0.31.0] - 2026-12-15

A small release of checks and fixes. `Bulletin17B` compared with PeakFQ's printed output (PeakFq 5.0's Big Sandy
run and PEAKFQ 2.3's five examples): agreement to the printed digit except where PEAKFQ used approximate normal
and t deviates. Code-7 peaks take the caller's perception thresholds, as in a PeakFQ `.psf`.

**Read before upgrading:**

- `core.kfactor` raises `ValueError` for an AEP outside `[1e-8, 1 - 1e-8]` (`KFACTOR_MIN_AEP`), where it used to
  return a meaningless frequency factor. NaN still gives NaN.
- `Urban 2014 HR1 large` (GA, NC, SC) flags a basin under 0.1 percent impervious as extrapolation, and refuses it
  unless extrapolation is allowed.
- `run_ffa`, `compare_engines` and the `gaged_ffa` section no longer refuse `perception_thresholds` with peak codes
  applied; they are written after PeakFQ's default threshold line.

### Added

- **A comparison of `Bulletin17B` with PeakFQ's printed output** (`tests/test_bulletin17b_peakfq.py`). The
  sample run of PeakFq 5.0 Beta 8 in the PeakFQ manual (TM 4-B4, Appendix D.3, Big Sandy River) and, for the
  historic, low-outlier and zero-flow cases that run lacks, the five examples of PEAKFQ 2.3 in the 1998 draft
  manual, transcribed in `tests/fixtures/b17b/peakfq5/` and `peakfq23/` with the page numbers. Agree to the
  printed digit: outlier thresholds and outliers, moments, weighted skew, the historic adjustment, the
  frequency curve and plotting positions, once Big Sandy's map skew is given the digits PeakFQ did not print
  (-0.18948, printed -0.189). PEAKFQ's confidence limits and PeakFQ 5's expected-probability flows differ by
  up to 0.04 percent and are reproduced with the Abramowitz-Stegun approximations 26.2.23 and 26.7.5 for the
  normal and t deviates, which flowfreq does not use. PEAKFQ 2.3's conditional probability adjustment and its
  expected-probability column differ from flowfreq (up to a few percent), cause not found. All of these are
  strict xfails. No library change.

### Changed

- **Code-7 peaks combine with perception thresholds**, as in a PeakFQ `.psf`. `run_ffa`, `compare_engines`,
  `analyze_gage`'s route and the `gaged_ffa` section refused the caller's `perception_thresholds` whenever
  the codes were applied; `peak_code_kwargs` now writes them after PeakFQ's default line
  (`convert_peak_frame(perception_thresholds=...)`), later lines winning, as `siteQT` reads `PCPT_Thresh`.
  One set of options now builds both `gaged_ffa` and `b17b_ffa` for a record with historic peaks. Big
  Sandy with its historic peaks as code 7 gives the same fit as the hand-built record (to 1e-10) and agrees
  with live `emafitpr`. `historical_peaks` with applied codes is still refused.

### Fixed

- **A caution when a region gate refuses the set used.** In Maryland's Piedmont, with LIME or FOREST_MD missing,
  the rural set (GC1480) is skipped and the urban set (GC1481) stands in below 10 percent impervious when
  extrapolation is allowed. The estimate was marked extrapolated on IMPERV and said no more; it now says that
  the report's gate puts the basin in GC1480 and which characteristics that set needs, and records it as
  `provenance["gate_refused"]`. Nothing else changes.
- **`tools/build_urban_2026.py` keeps a note written after its own** in a state file; it dropped everything
  after " Urban 2026: ". No stored file was affected.
- **`core.kfactor` refuses an AEP it cannot compute.** Outside `[1e-8, 1 - 1e-8]` (`KFACTOR_MIN_AEP`) it raised
  nothing and returned nonsense: `emafit.f`'s inverse incomplete gamma is clamped past 1e-9, so skew 0.5 at AEP
  1e-10 gave a frequency factor of 2.25e99, and skew -0.5 at 1e-9 gave 4.0 where the quantile is 3.47. It now
  raises `ValueError`. NaN still gives NaN (`Bulletin17C`'s AEPs under the low-outlier threshold).
- **`Urban 2014 HR1 large` starts at 0.1 percent impervious** (GA, NC, SC), the least of the 235 gages over 3 mi2
  it was fitted to (SIR 2014-5030 Table 8). It had Table 11's 0 to 47.9 percent, which is for all of hydrologic
  region 1, gages under 3 mi2 included, so a basin under 0.1 percent impervious was not flagged as extrapolation.
  The set's caution gives the range.

## [0.30.0] - 2026-12-07

Every change since 0.28 independently reviewed, and the fixes. Three decisions on method: a basin spanning several
regression regions is averaged in flow in every state, an urban basin's refusal names the urban sets, and Montana
refuses a basin weighted across channel-width methods. A chat tool for the Bulletin 17B section. SIR 2014-5030's urban
sets (`Urban 2014`) checked live against NSS's own urban regions: within 0.46 percent at all 8 AEPs at seven gages.

**Read before upgrading:**

- A basin over two or more regression regions changes in the 35 states whose files did not set `weighting_space`:
  it is averaged in flow, not in logarithms (never lower than before). Pass `weighting_space="log"` for the old
  result. Single-region basins do not change.
- Flow-duration values move slightly (Weibull's plotting position, i/(n+1), in place of linear interpolation),
  most at the ends of the curve.
- `lyne_hollick` leaves runs of 30 days or fewer between missing days without baseflow.
- Montana: a basin weighted across channel-width methods (e.g. NW-BF with NWF-AC) is refused.
- `Urban 2014 HR1 small` refuses impervious area over 35.7 percent unless extrapolation is allowed.

### Added

- **`run_b17b_ffa`, a chat tool for the Bulletin 17B section.** `flowfreq-mcp` adds a `b17b_ffa` section (Bulletin
  17B, superseded by Bulletin 17C, for comparison with an older study) from a station's peaks or peaks given, with
  `run_ffa`'s regional skew, a station skew, or an earlier study's generalized skew, and the section's
  perception thresholds, historic period, peak codes, low-outlier threshold and AEPs. `compare_estimates` can then
  set it beside the Bulletin 17C section. The server has twenty-eight tools.

### Changed

- **A basin spanning several regression regions is averaged in flow in every state** (the owner's decision,
  2026-12-07). Sixteen states' files already said so (`weighting_space: "linear"`); the other 35 fell back to an
  average of the logarithms, and now average the flows by drainage area as well, as SIR 2013-5086 (p. 34, citing
  Ries and others, 2008) says StreamStats itself does. Their reports are silent on such basins. **Multi-region
  estimates change in those 35 states** (an average in flow is never lower than the one in log, and is higher
  wherever the regions' flows differ); **a basin in a single region does not change**. `evaluate_weighted`'s
  default `space` is now `"linear"` too, `ungaged.DEFAULT_WEIGHTING_SPACE` and `ungaged.weighting_space_for` say
  where the space comes from, and `weighting_space="log"` still averages the logarithms (and still refuses a
  printed `Q=0`, which has none). `tools/border_qa.py` follows the same default.
- **Montana: a basin is not weighted across channel-width methods.** SIR 2020-5142's sets come one per hydrologic
  region and method (bankfull BF, active channel AC, aerial photograph RS). A channel width is measured one way at
  a site, so an estimate weighting sets of two methods (`region={"NW-BF": 40, "NWF-AC": 60}`, or the same through
  `region=[...]`) is refused with `EquationsUnavailable`, naming the matching pairs (NW-BF with NWF-BF, NW-AC with
  NWF-AC or NW-RS with NWF-RS). The groups are data (`method_groups` in `MT.json`, `regression.library.MethodGroup`).
  Same-method combinations and the 2015 sets (NW, NWF) are unaffected.
- **An urban basin's refusal names the urban sets.** In GA, NC, SC, MS and TN a basin over a rural set's impervious
  or developed-land limit (GA's HR1-5 at `LC19IMP` 10 percent, for one) is still refused with `OutOfRangeError`,
  and the message now lists the state's urban sets used only when named, with their drainage-area ranges, and says
  they are chosen with `region=` ("Urban 2026", and in GA, NC and SC the "Urban 2014 ..." sets). The sets are read
  from the library's `named_regions`; no estimate that succeeded before is refused, nor the reverse.
- **Flow duration uses Weibull's plotting position, i/(n+1).** `flow_duration_curve`, the duration plot and the
  `flow_duration` report section used linear interpolation between ranked days. Against USGS SIR 2026-5021, Weibull's
  gives all nine printed columns at the three gages of `tests/fixtures/lowflow` to the figure printed, and linear
  interpolation misses three. `duration_transfer` already used it. Values move slightly, most at the ends of the curve.

### Fixed

- **`Urban 2014 HR1 small` stops at 35.7 percent impervious** (GA, NC, SC), the most of the 62 gages to 3 mi2 it
  was fitted to (SIR 2014-5030 Table 8). It had copied the stored HR1's 0 to 47.9 percent, Table 11's range for
  all of hydrologic region 1, so a 45-percent basin under 3 mi2 was not flagged as extrapolation. The stored HR1
  keeps Table 11's range; `tools/build_urban_2014.py` sets it and says so in the set's caution.
- **Lyne-Hollick leaves a run of 30 days or fewer between missing days without baseflow**, as Ladson and others'
  BFI.R does. Each run starts all baseflow, so one day alone between two gaps was counted as all baseflow and could
  raise the index of a year that still counted as complete.
- **Montana's channel-width sets (SIR 2020-5142) caution only below the 4-percent flood.** The report allows area
  weighting for recurrence intervals of 25 years or less, so the 25-year flood itself is not cautioned (`aep_below`,
  new). The 2015 sets keep 4 percent, as SIR 2015-5019-F says "greater than 4 percent".
- **The report's fit cache** keeps `FIT_CACHE_SIZE` fits, where it counted keys (a fit is kept under two), and no
  longer keeps a fit whose extension index gage was given by station number only: like a gage given without peaks,
  it is downloaded again.
- **A name with `$` on the Bulletin 17C figure.** `Bulletin17C.plot_frequency_curve` (and `HydroReport`, which draws
  it) raised on a site name matplotlib could not read as mathematics, and drew one it could; legend labels of the
  frequency plots are drawn as written too.
- **The `b17b_ffa` sentence on historic periods** no longer says a Bulletin 17C analysis counts one "only through
  perception thresholds" (the `Bulletin17C` class also takes one from historic peaks), and names Bulletin 17B and 17C.
- **Bulletin 17B reads peakfq's 1E+20 as "not observed".** A perception threshold of 1E+20 cfs, the way peakfq writes
  an unobserved period, was read as a real threshold: alone it became the historic period, and its years counted in
  H. It is now the same as an infinite threshold, as the Bulletin 17C engine has it, and the report says "not
  observed" for it.
- **Bulletin 17B: an unobserved stretch between a historic row and the record.** A historic threshold row followed
  by an infinite row up to the start of the record was refused as a gap covered by no period. The unobserved years
  are now left out of H, as anywhere else in the historic period.
- **A low-flow report no longer calls a year with all its days short.** With a long period (183 or 365 days) one
  missing day can leave a year with no whole period inside it, since #433 keeps periods inside the year. Such a year
  was left out and counted as having too few days of record; the report now says why it was left out, apart.
- **`ih_smoothed_minima_log_wy` after review.** Its blocks start on October 1 whatever the clock time or time zone
  of the daily stamps (a time-zone-aware index raised, and a noon stamp moved the blocks a day), and a `block_days`
  over 182 is refused where it became one block a year. The program it follows is named as Wahl and Wahl's (one of the
  USGS, one of the Bureau of Reclamation), not "the USGS BFI program", and the report cites Wahl and Wahl (1995).

## [0.29.0] - 2026-11-26

Bulletin 17B (superseded) for comparison with an older study, on request only. Report sections for monthly
statistics, a summary hydrograph and baseflow. Ice events from gauge qualifiers and cold air. More regional
equations used only when named: Texas's OmegaEM set, the 2026 urban equations in Georgia and the Carolinas, and SIR
2014-5030's urban equations there at the report's own drainage areas. Characteristics a caller supplies where
StreamStats returns none.

**Read before upgrading:**

- Low flows change: an n-day window that crosses the start of a climatic year (April 1) is no longer credited to
  the year it ends in. A 7Q10 or 30Q2 can move (one of 32 checked gages: 498 to 504 cfs). `n_day` over 365 is
  refused.
- Maryland averages a basin's regions in flow, not in logarithms, so Maryland estimates over two regions change.
- `flowfreq.engine` (`B17CEngine`), `flowfreq.batch` and `flowfreq.plots` are removed.

### Added

- **Bulletin 17B (superseded), on request.** `flowfreq.Bulletin17B` (with `bulletin17b_kwargs` for NWIS peaks, codes
  and perception thresholds) and a `b17b_ffa` report section run the 1982 procedure, for comparing a Bulletin 17C
  answer with an older study. A `comparison` section takes a `b17b_ffa` estimate, labels it
  "Bulletin 17B (superseded)" and then adds a plot of the curves; a record Bulletin 17B refuses shows a column of "-"
  and the reason. Nothing computes it unless asked: `Bulletin17C`, `run_ffa`, the command line, the chat tools
  (`compare_estimates` takes a `b17b_ffa` section only if the report already has one),
  `site_summary` (which refuses it) and every existing report are unchanged.
  - Checked against the bulletin: Appendix 12 examples 1 to 4, the Appendix 6 Big Sandy example, and the Appendix 9
    (confidence limits) and Appendix 11 (expected probability) checks. Of the 573 peak records in the vendored peakfq
    test data, 482 are accepted as input and 91 are refused with a reason (one of the 482 is then refused for
    its zero years).
  - The historic period's H leaves out the years an infinite perception threshold says were not observed
    (`unobserved_years`), because a flood larger than the historic ones could have gone unseen in them. It counts
    a gap with no threshold row. 10 of the 573 vendored records have such years; leaving them out raises their
    1-percent flood by 0.15 to 1.45 percent (generalized skew 0).
  - Known limits. In Example 4 the bulletin read its adjusted curve by eye. In the exact mode, the default, three of
    its rows differ by more than 5 percent (the largest 17 percent, at 99 percent AEP) and the others by less. By hand
    computation (`hand_computation=True`) the largest difference is 16 percent, at 0.2 percent AEP, because the
    weighted skew rounds to -0.5, not the printed -0.4. No PeakFQ 5 output has been checked. No person has reviewed
    the code; the reviews were by agents.

- **Ice events from gauge qualifiers and cold air.** `flowfreq.ice` (winter and event counting, cold-air days,
  gauge `ICE` qualifiers, gauge-versus-air QA/QC), `flowfreq.ghcn.fetch_ghcn_daily` (NCEI daily TMIN/TMAX) and the
  `flowfreq ice-events` command, whose every threshold is a required option. `waterdata.download_daily` takes
  `keep_null=True` to keep ice-affected days with no value; `waterdata.request` takes `send_api_key=False`, used for
  NCEI so the USGS key is never sent to another host.
- **Texas: SIR 2009-5087's OmegaEM equations** (Asquith and Roussel, 2009, Table 3; AEP 0.5 to 0.002), region
  `Statewide OmegaEM`. NSS does not serve them, so they are used only when the caller names the region, and the caller
  supplies the main-channel slope (`MCSLOPE`, feet per foot) and the contributing drainage area (`CONTDA`), which
  StreamStats did not return at the Texas gages checked. The default `Statewide` set now carries a caution that the
  later report's authors prefer these.
- **The 2026 urban equations of SIR 2025-5104 (Wagner and Ladd) in Georgia, North Carolina and South Carolina**, region
  `Urban 2026`, for urban basins above 1 mi2 and 10 percent impervious. They are used
  only when the caller names the region and supplies the two ecoregion percentages. An estimate carries a caution:
  the set is not valid in the Middle Atlantic or Southern Coastal Plain, it estimates high at its South Carolina
  gages (observed flow 0.69 of the equations' at 10 percent AEP), weighting at its own gages is inappropriate, and
  SIR 2014-5030 also covers urban basins there.
- **SIR 2014-5030's urban equations in Georgia, North Carolina and South Carolina at the report's own drainage areas**,
  regions `Urban 2014 HR1 small` (to 3 mi2), `Urban 2014 HR1 large` (3 to 436), `Urban 2014 HR3` (to 459), `Urban 2014
  HR4` (to 53.5) and, in Georgia, `Urban 2014 HR5` (to 10). They were stored only to 1 mi2, and region 1's over 3 mi2 not
  at all. They are used only when named, for the whole basin, and carry cautions: the largest urban basin behind each, and
  that the report sends a basin over 1 mi2 and under 10 percent impervious to the rural equations. No default changes.
- **`estimate_at_site(supplied_characteristics=)`**, `flowfreq ungaged --char CODE=VALUE`, and the same for the `ungaged`
  report section and `flowfreq-mcp`'s `estimate_ungaged`: values for characteristics StreamStats does not return.
  A code it did return is refused, not replaced.
- A regression's cautions are printed by `site_summary`, and by `comparison`, `weighted` and `future_flow` with
  `detail: false`, which dropped them; a `flowfreq-mcp` reply carries them as `cautions`. With them go StreamStats'
  own warnings about the basin, partial coverage and inputs outside the calibrated range.
- **Baseflow method `ih_smoothed_minima_log`**: the turning points of `ih_smoothed_minima` joined through the logarithms
  of their flows, as the USGS BFI program does. On 23 gages its mean annual index is 0.001 below the program's
  published one on average (0.033 at most), where the default is 0.016 above it (0.061 at most). The default method is
  unchanged.
- **Baseflow method `ih_smoothed_minima_log_wy`**: that with the 5-day blocks started again each October 1, as the USGS
  BFI program starts them. On the same gages it is 0.0005 above the published index on average (0.023 off at most) and
  within 0.005 at 17 of 23 (14 for `ih_smoothed_minima_log`), and does not depend on the date a record starts.
- **Report sections `monthly_statistics`, `summary_hydrograph` and `baseflow`**, from a gage's daily mean flows
  stored in the specification, as `low_flow` and `flow_duration` are. Monthly statistics are of the monthly mean
  flows of complete months, with box plots; the summary hydrograph gives the percentiles of the flow on each date
  of the year; baseflow gives the index by one named separation method, for the record and each water year, with
  a separated hydrograph for a typical year. `flowfreq-mcp` gets a tool for each, which makes twenty-seven.
- `flowfreq-mcp`: `run_ffa` takes `peaks` typed by hand (no `site_no` needed), `site_name`, `perception_thresholds`,
  `regional_skew_state` and `regional_skew_region`; `estimate_ungaged` takes `aeps`, `weighting_space` and
  `min_coverage_percent` (now an `ungaged` section option), `estimate_from_characteristics` `aeps` and
  `weighting_space`; `add_site_summary` documents a location's `basin` outline.

### Fixed

- **A named set's coverage where a state's regions share a limit.** Sets of one report under the same limit (SIR
  2014-5030's small rural regions in Georgia and the Carolinas, each to 1 mi2) were taken as alternatives, so a basin
  60 percent in one and 40 in another counted as 60 percent covered. They now add up; sets with different limits
  (Texas's small and large Colorado sets) are still alternatives.
- **The `Urban 2014` sets, after review.** `Urban 2014 HR3` starts at 0.22 mi2 (Table 7), not 0.14. The `HR1 small`
  caution gives its least urban impervious area as 13.2 percent, not 12.5 (a gage over 3 mi2). The command-line help
  and the chat tool's text name the sets by their codes, and `Urban 2014 HR5` in Georgia.
- **`region=` reaches the sets NSS does not serve.** `Urban 2026` (AL, MS and TN since 0.28.0) was refused by
  `estimate_at_site` wherever NSS located one of the state's regions, which is nearly everywhere; only
  `estimate_from_characteristics` could use it. A set in a library's new `named_regions` is now used for the whole
  basin when `region=` is its code, and what NSS located is listed as not used. Only the code names such a set:
  `region="Urban"` took `Urban 2026` in Georgia, Mississippi, North Carolina and South Carolina. Its
  `covered_percent` is the least NSS's located regions can cover (0 where it located none), so `min_coverage_percent`
  and the caution still work.
- SIR 2025-5104's two ecoregion percentages are refused where they sum to over 100, and cautioned where they look
  like fractions. Its Tennessee caution on the 1984 urban sets quotes the report's instruction to use the new ones.
- `SiteEstimate.to_markdown` prints how the region was chosen, where a rule or the caller chose it, and whether a
  basin in several regions was averaged in flow or in the logarithms of flow.
- Montana's channel-width sets carry the Northwest to Northwest Foothills weighting caution (SIR 2020-5142, pp. 38, 47).
- The summary hydrograph's flow axis is log only over a factor of five, as the other daily sections'; a record with no
  usable flow is refused in words by `flow_duration`.
- **The 99-percent flood is no longer left out of a comparison.** `flowfreq.aep.same_aep` took 0.99 and 0.995 for one
  flood, so a `comparison` of two Bulletin 17C fits kept one row for both, and a source with only one of them was paired
  with the other.
- A station or site name is drawn as written on every figure. One with a dollar sign (`Cash $^$ Creek`) stopped the
  section, because matplotlib read the name as mathematics.
- A drainage area that is not a positive number is refused in words by every report section built from daily flows.
- `Hydrograph`'s summary hydrograph and duration curve counted the calendar years touched, so 20 water years read as
  21 and a record with a gap counted what fell in it; they print the days with a value over 365.25. Its log axes
  labeled 0.1 cfs, 0.01 cfs and so on as 0.

### Changed

- **Low flows: an n-day window stays inside its year.** `annual_minimum_flow`, `LowFlowFrequency` and the `low_flow`
  report section credited a window that crosses the start of a year (April 1) to the year it ends in; it is now not
  used, as in USGS SIR 2026-5021. Of 32 of that report's gages, 7Q10 changes at one (498 to 504 cfs, the printed value)
  and 30Q2 noticeably at two (0.6 and 1.2 percent); 31 of the 32 now agree with the report to the figures printed
  (three values on a rounding tie), and the other has a printed value its record does not support. `n_day` over 365 is
  refused.
- **Maryland averages a basin's regions in flow**, weighted by drainage area (`weighting_space` is `linear`), as the Third
  Edition says (p. 2-11, in words). It averaged logarithms. The Sixth Edition repeats the words (p. 2-12), and the
  GISHydro code they name adds up flows.
- **A report fits each gage once.** `flowfreq.reporting.gaged` memoises the Bulletin 17C fit of a gage by its options
  with the peaks in them, downloaded or given (the last `FIT_CACHE_SIZE` fits, keyed on the options); `gaged.clear_fit_cache()` forgets
  them.
- A peak row with no value is still dropped with a warning, which now says this is what peakfq's `siteQT`
  does too (it removes gage-height-only rows before filling in the years), not a departure from it.
- **Agent ops dev tooling moved to the shared `agentops` package** (`D:/a/agentops`), which now has what
  flowfreq's own copy in `tools/agentops/` had. The copy, `tools/agentops_cli.py` and `agentops.toml` are gone;
  the config is `config/agents.toml` (delegate permissions `config/agy-settings.json`), `run.bat` runs it and
  `tools/agentops.sh` stays as the hooks' launcher. The push guards are tighter: they no longer block a command
  line that merely ends in `main`, and now catch `feat:main`, `HEAD:refs/heads/main`, `+branch`, `:branch`,
  `push -d` and `git -C <dir> push`. `filelock` left the `dev` extra. Not part of the published package.

### Removed

- **`flowfreq.engine` (`B17CEngine`), `flowfreq.batch` and `flowfreq.plots`**, deprecated in 0.28.0. They were a
  plain sample-moments fit under a Bulletin 17C name. Use `flowfreq.Bulletin17C` or `flowfreq.run_ffa`, and
  `flowfreq.freq_plot.plot_frequency_curve` for the figure. The `Interactive-1` example notebook no longer
  calls the old engine.

## [0.28.1] - 2026-11-23

### Fixed

- **The HYSEP baseflow windows were about twice as wide as the method's.** USGS WRIR 96-4040 makes the whole window
  2N*, the odd number of days from 3 to 11 nearest 2A^0.2; `hysep_fixed` used twice that, the other two twice that
  plus a day, and nothing limited it. Every `hysep_*` baseflow and baseflow index changes, mostly upward. On the
  report's own example (French Creek, 1969, local minimum) the annual base flow goes from 25.1 to 27.1 cfs, against
  27.00 published. `ih_smoothed_minima` (the default) and `lyne_hollick` are unchanged by it.
- **Baseflow is no longer interpolated across a long gap.** `ih_smoothed_minima` (the default) and
  `hysep_local_minimum` joined the last low point before a gap to the first after it, however far apart, and the
  days on either side took baseflow from that line. A gap of more than 15 days now ends one separation and starts
  another; records without one are unchanged.

## [0.28.0] - 2026-11-19

Reports for a study of one site: a comparison of several estimates, a site summary for the front of a report,
and record extension of annual peaks from an index gage (Bulletin 17C Appendix 8). The 2026 urban equations for
Alabama, Mississippi and Tennessee. The fixes of a review of the whole repository, the most important being that
requests which make StreamStats compute are no longer retried, and that the 1.5-year flood is no longer dropped
where a fit and a regression write its AEP differently.

**Read before upgrading:**

- Table numbers in a report shift, because every table now has a caption. Column headings of the `ungaged`
  section changed.
- A download that stops short, a legacy daily request at a site with several discharge series, and a report
  section given an all-zero, negative or one-peak record now raise where they returned something.
- `border_offsets` has 15 state pairs, not 17, so the border caution changes for a few borders.
- `flowfreq.engine.B17CEngine`, `flowfreq.batch` and `flowfreq.plots` are deprecated.
- Code that replaced `flowfreq.reporting.sections.download_peaks` in a test must replace
  `flowfreq.reporting.gaged.download_peaks`.

### Fixed
- **A transposition records an area outside the regression's range.** A donor or target drainage area outside
  `RegressionExponents.valid_area_range_sqmi` was only logged. `TranspositionProvenance.areas_outside_regression`
  now holds a sentence for each and `to_markdown` prints it under Caveats.
- **`interpolate_between_gages` says which AEPs it leaves out**, in `frame.attrs["dropped_aeps"]` and a warning,
  and pairs the two gages' AEPs through `flowfreq.aep`, so 0.67 at one meets 0.667 at the other. It dropped a row
  the downstream gage lacked without a word.
- **The legacy daily backend refuses a site with several discharge series.** It took whichever NWIS listed
  first. The default backend already refused and asked for a `ts_id`.
- **A peak row with no value is dropped with a warning that names the water years**, not at info level. The fit is
  unchanged: the year is a gap. peakfq's `siteQT` would give a year inside the record a censored row, and which is
  right depends on why the value is missing.
- **Every report table has a caption and so a number.** The regions and characteristics tables of an `ungaged`
  section and the stationarity tests of a `gaged_ffa` section had none. The `ungaged` quantile table spells its
  columns out with units ("Lower prediction limit (cfs)" for "Lower"), and `gaged_ffa` says "Recurrence interval"
  as the other kinds do. Table numbers in an existing report shift.
- **StreamStats requests that make the server compute are retried only where it cannot have started.** With
  `retry_abandoned=False` a dropped or reset connection, a 502 and any 5xx but 503 are no longer retried; only a
  connect timeout and a 503 are. NSS `Scenarios/Estimate`, in `estimate_flow_statistics` and in
  `tools/snapshot_nss.py`, was still sent up to three times at 60 s and now goes once with the 200 s compute
  timeout. This is the rest of what issue #365 was about.
- **A StreamStats batch stops when the service refuses or keeps failing.** `batch_get_characteristics` and
  `batch_estimate_flow_statistics` asked every remaining point after a 403, and abandoned a server-side computation
  per point when the service was timing out. A 403 or 429 now stops the batch, as do three transport failures in a
  row (`BATCH_MAX_CONSECUTIVE_FAILURES`); points not started send nothing and are reported as not attempted.
  `tools/border_qa.py run` stops the same way, and caps `--workers` at StreamStats' limit of 4.
- **The 1.5-year flood is no longer dropped, left unweighted or called extrapolated.** A Bulletin 17C fit tabulates
  it at AEP 0.67 and a regression report at 0.667, and each place that paired the two compared them exactly.
  `weight_with_regression` returned NaN with "no regression estimate at this AEP"; the `weighted`, `comparison`
  and `future_flow` report sections left the row out without a word; a transposition whose published exponents
  ended at 0.667 labelled 0.67 `extrapolated`, and refused it under `extrapolation="error"`. All of them now go
  through `flowfreq.aep` (`same_aep`, `match_aep`: two AEPs within 0.75 percent of each other are the same flood)
  and say where they paired unlike values. `site_summary` had its own absolute tolerance, which could take 0.002
  for 0.005 when an estimate lacked one of them.
- **A daily or peak download that stops short is an error.** A Water Data API page answered with HTTP 200 and no
  feature list ended paging, so a 366-day request could return 2 rows as if that were the record. That page, and a
  record shorter than the service's own `numberMatched`, now raise.
- **`extend_peaks` no longer generates a peak for a year the short gage observed at zero flow.** The zero was
  dropped before the non-concurrent years were worked out, so the year came back as a second, generated peak.
- **`flow_duration_curve` treats negative daily values as missing**, as `lowflow` does. A run of -999999 came back
  as a flow.
- **Low-flow limit columns are named for the level given**: confidence 0.58 gave `lower_57pct`.
- **Report tables print a missing qualification code or date as empty, not "nan"** (pandas 3), which affected every
  downloaded record. An `engine_check` reference stored for an extended record is refused when the extension
  changes; it was accepted. Refused in words where they crashed or built nonsense: an all-zero, negative or
  one-peak record, an extension `n_extend` of 2.7 or `years` given as text, a marker name matplotlib does not
  know, `min_days` of null. `flowfreq report` checks the output suffix before it builds.
- **A change factor asked for at an AEP outside (0, 1)** (a percent for a fraction) is refused; it returned NaN or
  the wrong end's factor.

### Changed
- **`fetch_nwis_batch` runs 2 workers without a Water Data API key** and 6 with one (it ran 6 either way). A
  keyless address is allowed 1,000 requests an hour.
- **`estimate_flow_statistics` reads NSS's national statistic-group list once per process**, not once per point.
- **`flowfreq.engine.B17CEngine`, `flowfreq.batch` and `flowfreq.plots` are deprecated.** The class is a plain
  sample-moments fit under a Bulletin 17C name (no EMA, no low-outlier test, no regional skew), and nothing in
  the library uses it or the two modules built on it. Creating one raises a `DeprecationWarning` pointing at
  `Bulletin17C` and `run_ffa`. Nothing is removed yet.
- **`flowfreq/reporting/sections.py` is split into one module per section kind** (`gaged`, `regional`, `weighted`,
  `transposed`, `engine_check`, `comparison`, `future`, over `_base`). `sections` is the registry and still
  exports every name it defined. Code that replaced `sections.download_peaks` in a test must now replace
  `gaged.download_peaks`.
- **The Water Data API client retries a dropped connection, a 502 and a 504** with backoff, as it did a 429 and a
  503. A multi-page download failed on the first blip.
- **An estimate whose regression regions cover only part of the basin says so.** `Assembly.covered_percent` and
  `provenance["covered_percent"]` record the regions' share before it is scaled to 100, and the advisory carries a
  caution below about 98 percent. A region at 40 percent of the basin gave the same answer as at 100 with no trace.
  No flow changes.

- **The cross-border comparison is complete, and `border_offsets` has 15 borders, not 17.** `tools/border_qa.py`
  finished on 2026-11-17 with one worker: 1,689 of 1,691 candidate gages attempted, 1,391 delineated, 649 compared
  at 1 percent (539 before). Three pairs are gone. Virginia against West Virginia: the six gages of the partial
  run gave 0.53, and all 27 give 1.0. Colorado against New Mexico, and a new Illinois against Indiana row that the
  last gages produced, both rested on a region the tool picked from a list: NSS returns every region of the
  neighbor at equal weight there, and the first was taken (New Mexico's Southeast mountain region for San Juan
  basins). A comparison with any set picked by default no longer counts as clean, where only an urban pick did
  before. Virginia against Tennessee now rests on 13 gages (1.40). Two New Mexico gages timed out once at
  StreamStats and were not asked again.

### Added
- **`estimate_at_site(min_coverage_percent=)`** refuses (`PartialCoverageError`) a basin whose regression regions
  cover less than the share given. Off by default: a partly covered basin is still estimated from the part
  covered, with the share recorded and a caution.
- **`ReportSession.weight` and the `weight_gage_with_regression` chat tool take `title` and `position`**, as the
  other section methods do.
- **`make test-quick`**: the suite without the one test marked `slow` (80 s of about 370). CI and `make test`
  still run it.
- **`allow_inaccurate`: a basin StreamStats warns "... MAY BE INACCURATE" about can be used.** StreamStats attaches
  that warning, naming characteristics, where a basin runs past its data (into Canada, for one), and flowfreq
  refused the basin outright, polygon and all. The default is unchanged. With `allow_inaccurate=True` on
  `delineate_watershed`, `delineate_and_get_characteristics` and `estimate_at_site` (and as an option of the
  `ungaged` report section and the `estimate_ungaged` chat tool), the warning is returned as an advisory and every
  characteristic it names moves from `characteristics` to `unavailable`, so it cannot reach an equation.
  `streamstats.inaccurate_codes` reads the names. Any other warning is still refused, and a `REGULATED` one is
  refused as regulated wherever it sits among several. Kept results have their own cache key.
- **`concurrent_relation`**, and a table of it in an extended `gaged_ffa` section: the median ratio of the two
  gages' concurrent peaks, its spread and their correlation in each part of the concurrent period (divided at its
  middle, or at `split_year`). Record extension assumes that relation held; this shows whether it did.
- **Chat tools and `ReportSession` methods for the site sections**: `compare_estimates` / `compare`,
  `add_site_summary` / `summarize` and `extend_gage_record` / `extend_record`, which makes twenty-four tools.
  `apply_future_change_factors` takes `level` and `geography`; it labelled every factor set site-level.

- **Record extension of annual peaks (Bulletin 17C Appendix 8)**: `flowfreq.extend_peaks(short, index)` extends a
  short gage's annual peaks from a nearby long-record index gage. It computes the Matalas-Jacobs mean and variance
  (equations 8-7 and 8-8), the effective record length the index gage is worth (8-18 for the mean, 8-19 for the
  variance), and generates that many peaks from the index gage's most recent non-concurrent years by the line of
  equations 8-20 to 8-24, so that observed and generated peaks together have the improved mean and variance.
  `PeakExtension` carries every intermediate value. It reproduces the Bulletin's own example (Suwanee Creek from
  the Etowah River: correlation 0.8519, 13 peaks added, the line of equation 8-25 and table 8-2). It needs 10
  concurrent years, refuses a negative squared slope as the Bulletin says to, and notes a correlation at or below
  0.80. Censored and historical peaks are not treated: every value is taken as an exact peak. A `gaged_ffa`
  report section takes it as `extension` (`{"index": {"site_no": ...}}`): the index gage's peaks are stored in
  the spec, the section shows the extension's statistics and line, marks the generated peaks in the table of
  peaks, fits the extended record, and does not run the stationarity screen on it.

- **Report section `site_summary`**: a summary of a study of one site, for the front of a report. It takes
  `locations` (each a name, a point, and optionally basin characteristics and a watershed outline as GeoJSON) and
  the same `estimates` a `comparison` section takes, and gives a table of the characteristics, printed as supplied
  and said to be; a map of the locations and watersheds, with no base map; the flood quantiles by each method from
  the 1.5-year to the 500-year flood; and the methods' frequency curves with their limits on one plot (`curves`
  chooses which). A gage's fit tabulates the 1.5-year flood at AEP 0.67 and some regressions at 0.667; the summary
  shows them as one row and says so. Discussion goes in the section's `narrative`.

- **Report section `comparison`**: several estimates of the flood quantiles at one site, side by side. It takes
  `estimates`, each a `label`, a `kind` (`gaged_ffa`, `transposed` or `ungaged`) and that kind's options, and
  tabulates the flows at the AEPs all of them give (or the `aeps` asked for), with the ratio of the largest to the
  smallest, then each estimate's limits, named for what they are: a gage's confidence limits, a transposition's
  scaled donor limits, a regression's prediction limits. Each estimate's own analysis follows under its label
  unless `detail` is false. Nothing is weighted or combined. It is the section for an ungaged site with a gage
  upstream, a gage downstream and a regional regression. `flowfreq-mcp` has no tool for it yet; build it from a
  specification or with `ReportSession.add_section`.

- **The 2026 urban equations for Alabama, Mississippi and Tennessee**, as region `Urban 2026` in each state's file.
  SIR 2026-5044 (Wagner and Anderson) gives one set for urban Alabama and Mississippi on drainage area and
  percent developed land (`DRNAREA`, `LC11DEV`), 1.06 to 53.6 mi2 and 20 to 100 percent; it is Mississippi's first
  urban set. SIR 2025-5104 (Wagner and Ladd) gives Tennessee's, with the percent of the basin in the Piedmont and in
  the Ridge and Valley ecoregions (`L3_PIEDMNT`, `L3_RDGVLY`), for basins 10 percent impervious or more. Neither
  report prints a coefficient: the equations come from the reports' data releases through the new
  `tools/build_urban_2026.py`, which stores them only if they reproduce the release's flow and variance of
  prediction at every gage (42 and 136). Alabama's and Mississippi's covariance is computed from the release's
  design and weight matrices, since none is published; Tennessee's is the release's own. NSS serves neither set
  (checked 2026-11-18), so nothing locates them: name the region, as in
  `estimate_from_characteristics("MS", {...}, region="Urban 2026")`. The older urban sets stay, because NSS and
  StreamStats still serve them: Alabama's `Urban` (SIR 2010-5012), which the new report says it supersedes, and
  Tennessee's `Urban statewide` and `Memphis urban` (1984), which the new report does not mention replacing. An
  estimate from any of the three now carries a caution naming the 2026 set. SIR 2025-5104 is stored for Tennessee
  only, though it was fitted on gages in six states.

## [0.27.1] - 2026-11-17

### Changed
- **A StreamStats delineation or basin-characteristics request is no longer retried after a timeout.** The two
  requests that make StreamStats compute a basin (ss-delineate's `delineate/sshydro` and ss-hydro's basin
  characteristics) waited 60 seconds and were sent up to three times. A large basin takes longer than that, so the
  same computation was started three times and each abandoned, which is the pattern issue #365 was about for
  `bylocation`. Both now wait at least `COMPUTE_TIMEOUT` (200 s) and are not retried on a read timeout or a 504; a
  connect timeout, a dropped connection and other 5xx are still retried. `delineate_and_get_characteristics`,
  `delineate_watershed` and `estimate_at_site` take the new limits, so a slow basin can take over three minutes
  to answer or to fail, where it failed after about three before. Whether these services keep working after the
  client disconnects, as NSS does, was not confirmed; the change assumes they may.

## [0.27.0] - 2026-11-16

Reports built from a JSON specification, as DOCX or Markdown, and `flowfreq-mcp`, which puts the report tools
behind a chat client. NSS `bylocation` calls no longer retry a timeout and go one at a time (issue #365).
Estimates change for a basin spanning two regions in twelve more states, which now average in flow as their
reports do. A Montana basin weighting the Northwest region with the Northwest Foothills carries a caution.

### Added
- **`flowfreq.reporting`** and **`flowfreq report`**: a report built from a JSON specification, written as DOCX or
  Markdown. A `ReportSpec` is a title and a list of sections, each a kind with its inputs: `gaged_ffa` (Bulletin 17C at
  a gage: record, method, fitted parameters, quantiles with confidence limits, frequency curve, stationarity screen,
  the peaks), `ungaged` (the regional regression from supplied basin characteristics) and `text`. `build_report`
  computes every table and figure from those inputs, so no number in a report is typed by hand. Prose flowfreq
  didn't compute goes in a section's `narrative`, limited to paragraphs and bullet lists, and prints under a draft
  label until its `narrative_status` is set to `reviewed`. The spec as built records what was fetched (a gage's peaks,
  a looked-up regional skew with its citation), so `report.spec.save(...)` gives a file that rebuilds the same report
  offline. DOCX needs the new `report` extra (`pip install "flowfreq[report]"`, python-docx); there is no PDF writer,
  since Word exports one. `flowfreq.report.HydroReport` is unchanged.

- **Report sections at a site.** An `ungaged` section given no `characteristics` delineates the point with
  StreamStats and writes what came back into the spec: every characteristic, the regions with their percent of
  the basin, and a `streamstats` record (retrieval date, snapped point, delineated area, advisories, regions set
  aside). The section is computed from those stored values, so the saved spec rebuilds it without StreamStats; if
  they don't reproduce the StreamStats estimate, the build is refused. Its characteristics table lists only what
  the equations use unless `all_characteristics` is set. A new `weighted` section takes a `gage` (the `gaged_ffa`
  inputs) and a `regression` (the `ungaged` inputs) and weights the at-site quantiles with the regression's by
  inverse variance (`weight_with_regression`, Bulletin 17C Appendix 9), followed by both analyses unless `detail`
  is false. It refuses a basin in more than one region and a regression with no variance of prediction.
  `ungaged` now requires only `state`, `lat` and `lon`; with `characteristics`, `region` is still needed.

- **Report sections `low_flow`, `flow_duration` and `future_flow`.** `low_flow` and `flow_duration` are computed
  from a gage's daily mean flows, downloaded for a `site_no` and written into the spec as `daily` (a `start` date
  and one `flow_cfs` value per day, `null` where the record has none), so the saved spec rebuilds them offline.
  `low_flow` is low-flow frequency (`LowFlowFrequency`): the annual minimum `n_day`-day mean flow fitted with a
  log-Pearson Type III or lognormal distribution, quantiles such as 7Q10 with 90-percent confidence limits, the
  fitted curve and the annual minima, with zero-flow and short-record cautions in the method text.
  `flow_duration` is the flow equaled or exceeded on a given percent of days (q10, q50, q90) and the curve.
  `future_flow` multiplies a `gage`'s or a `regression`'s flood quantiles by a `factor_set` the analyst supplies
  and cites (`apply_change_factors`); it scales only the AEPs within the factors' range unless `aeps` names
  others, marks each factor as published, interpolated or held, and gives no confidence limits. New:
  `flowfreq.reporting.download_daily`, `ReportSession.future_flow`, and three `flowfreq-mcp` tools
  (`low_flow_frequency`, `flow_duration`, `apply_future_change_factors`), which makes twenty-one.

- **Montana: a caution on weighting the Northwest region with the Northwest Foothills.** SIR 2015-5019-F (p. 13)
  says that for a basin whose upstream part is in the Northwest region and downstream part in the Northwest
  Foothills, weighting the two regions' estimates by drainage area is appropriate only for AEPs greater than 4
  percent. An estimate that weights `NW` with `NWF` now says so in `advisory`, naming the AEPs at 4 percent and
  rarer, and records it in `provenance["weighting_cautions"]`. No flow changes: every AEP is still weighted. New:
  `StateLibrary.weighting_cautions` (`WeightingCaution`), read from a state file's `weighting_cautions`.

- **`flowfreq-mcp`**: the report tools as a Model Context Protocol server, so a chat client (Claude Code, Claude
  Desktop) builds a report over a conversation (`docs/CHAT_REPORTS.md`; new `mcp` extra, `pip install
  "flowfreq[mcp]"`). Twenty-one tools: `find_gage`, `run_ffa`, `estimate_ungaged`, `estimate_from_characteristics`,
  `weight_gage_with_regression`, `transpose_gage_to_site`, `check_gage_against_reference`, `low_flow_frequency`,
  `flow_duration`, `apply_future_change_factors`, text and narrative
  editing, `get_section`, outline and ordering, `render_report`
  (DOCX or Markdown, with the specification beside it), `save_report` and `load_report`. flowfreq computes every
  table and figure; the model's prose is a narrative that prints as a draft until marked reviewed, and a narrative
  with a table or a heading is refused. An analysis's refusal reaches the model as an error naming the reason.
  Files are named inside one output directory (`--dir`, or `$FLOWFREQ_REPORT_DIR`), never given by path.
- **Report section `transposed`**: a gage's Bulletin 17C quantiles carried to an ungaged site on the same stream by
  the drainage-area ratio (`transpose_frequency`). Inputs are the `donor` (the `gaged_ffa` inputs), the
  `target_area_sqmi` and the `exponents` with their `citation`, as one `exponent` or as `aeps` with `exponents`.
  The table gives, per AEP, the gage's flow, the exponent and whether it was published, interpolated or
  extrapolated, the factor applied, and the transposed flow with the donor's confidence limits scaled; the caveats
  `TransposedResults.to_markdown()` writes follow it, with one more when an area is outside the range the cited
  regression was developed over. `ReportSession.transpose` and the MCP tool `transpose_gage_to_site` add it from
  a gage section already in the report. An area ratio outside 0.5 to 1.5 and a regulation mismatch are refused
  unless allowed, as in `flowfreq.transpose`.
- **Report section `engine_check`**: a gage's Bulletin 17C fit compared with a reference computation of the same
  record. With no `reference` the record goes through USGS peakfq 8.1.0 (`emafitpr`, by the Fortran extension)
  and what it returned is stored in the section's options with the date and a digest of the record, so the report
  rebuilds without the extension and a reference stored for other inputs is refused. A `reference` can instead
  carry the numbers of another program's run (`source`, `quantiles`, optionally `parameters` and the low-outlier
  count), and only what it gives is compared. The section opens with the verdict, then tabulates parameters,
  quantiles and 90-percent confidence limits side by side with each difference and whether it is within
  `tolerance_pct` (1), `parameter_tolerance_pct` (0.5) or `ci_tolerance_pct` (2); a different low-outlier count
  is a disagreement. Without the extension and without a `reference` it refuses and says how to build one.
  `ReportSession.engine_check` and the MCP tool `check_gage_against_reference` add it from a gage section.
- **`Bulletin17C.fortran_reference()`**: one live `emafitpr` call built from the object's own inputs, returning
  the `ReferenceResult`, for holding an existing native fit against peakfq without rebuilding the record
  (`compare_engines` does both from the raw record).
  Behind it, **`flowfreq.reporting.ReportSession`** builds a report a section at a time with stable section ids,
  and **`flowfreq.catalog.search`** finds gages by station-number prefix or words from the station name.

- **`USGSgage.peak_summary()`**, with `flowfreq.summarize_peaks(peaks)` behind it: the first and last water
  year of an annual peak record, its row count, and the largest peak with its date, as a `PeakSummary` dict of
  plain Python values. It reads the peaks already downloaded and makes no request. `flowfreq.record_years(start,
  end)` gives the span of a period of record in years. Both were in flowfreq-app's gage page; the app can drop
  its copies when its pin reaches a release with these.

- **`flowfreq.regression.border_offsets()`**, `border_offsets_between(state, other)` and
  `border_offsets_for(state)`: the borders (17 then; 15 since the check was completed) where one state's regression equations run systematically above or
  below its neighbor's on the same basins (`docs/VERIFICATION_PLAN.md`), as `BorderOffset` records: the number of
  gages, the median ratio at the 1 percent AEP, each state's median ratio to the at-site Bulletin 17C fits, and
  how often the home state's was the nearer. `BorderOffset.describe()` gives it as a sentence, and `BORDER_KM`
  (20) is the distance from the neighbor within which gages were compared. The table is
  `flowfreq/data/border_offsets.csv`, written by the new `python tools/border_qa.py offsets` from
  `docs/border_qa/rows.csv`; a test fails if the two disagree. No estimate changes: a difference is reported,
  not smoothed, and the module holds no geometry, so measuring a point's distance to a state line is the
  caller's.

### Changed
- **Twelve more states average a multi-region basin in flow**, as their reports do: Arizona, California,
  Colorado, Florida, Georgia, Iowa, Montana, Nevada, New Jersey, New York, North Carolina and South Carolina
  now set `weighting_space` to `linear`, as does Colorado's set awaiting NSS (SIR 2025-5047). An estimate for a
  basin spanning two regions in one of them changes, upward, since an average in flow is never below the
  average in log: New York's Genesee River example gives 79,900 ft3/s rather than about 74,800, Nevada's
  equation 6 example 1,680 rather than about 1,210, and Montana's 391 rather than 389. A basin in one region
  is unchanged, and a caller's `weighting_space` still overrides. Each file's notes cite the page. Florida's
  and New Jersey's reports give the rule in words only ("weighted on the percentage of drainage area in each
  flood region"), with no equation or example to confirm the reading. Montana's reports limit the rule to
  AEPs above 4 percent for a basin running from the Northwest region into the Northwest Foothills; such an
  estimate is still weighted at every AEP and carries a caution (see Added). The other verified states' reports say nothing on such basins and keep the
  average in log (TODO.md lists which were read).
- **NSS `bylocation` calls no longer retry a timeout, wait longer, and go one at a time** (issue #365). NSS
  keeps a `bylocation` query running after the client disconnects, so the old 60-second timeout and three
  attempts could run one slow basin's query three times at once, and `tools/border_qa.py` with three workers
  up to nine. That slowed the service for every user on 2026-11-09, and StreamStats blocked the address.
  `locate_regression_regions` now waits at least `BYLOCATION_TIMEOUT` (200 s, above the NSS load balancer's
  180 s), does not retry a read timeout or a 504, and holds a process-wide lock so `bylocation` calls run one
  at a time with `BYLOCATION_PAUSE` (1 s) between them. A connect timeout, a dropped connection and other 5xx
  are still retried. Region lookups through `estimate_at_site`, `estimate_flow_statistics` and the app's
  ungaged page take the new limits; other StreamStats requests are unchanged. `tools/border_qa.py run` now
  defaults to one worker.

### Removed
- `.bumpversion.cfg` and the `bump2version` dev dependency. The config was stuck at 0.7.0 and no bump has used it
  since; versions are edited by hand in the release and dev-bump PRs (CLAUDE.md, Branches and Releases).

## [0.26.0] - 2026-11-11

Estimates from caller-supplied characteristics where StreamStats can't delineate (Florida, Michigan, Nebraska),
flow averaging of multi-region basins where the report does it (South Dakota, Wyoming, Kentucky), New Hampshire's and
New York's drainage-area-only sets, Illinois's interval degrees of freedom, and the leap-year day of the water year.
Estimates change for SD, WY and KY basins spanning regions, Illinois urban intervals and NH/NY sites missing a
characteristic.

### Added
- **`estimate_from_characteristics`** and **`flowfreq ungaged-chars`**: the regional regression from basin
  characteristics and a region the caller supplies, with no StreamStats call. It's for sites StreamStats can't serve,
  chiefly Florida, Michigan and Nebraska, which have no stream grid and no NSS region lookup. Ranges, cautions,
  known-miss cautions and provenance are as for `estimate_at_site`. A basin spanning regions takes a percent per
  region.

### Changed
- **New Hampshire and New York drainage-area-only sets are usable.** NSS never locates them, so they were reachable
  only through `evaluate`. Each is now a companion of its full set (`StateLibrary.companion_regions`). NH uses
  drainage-area-only outside the four-variable set's ranges, as its report says, and both states use it where a
  characteristic is missing (a method choice for NY). `region=` reaches either set.
- **South Dakota, Wyoming and Kentucky** basins spanning regions are averaged in flow, as their reports do: SD's
  Willow Creek example now gives 9,190 rather than about 6,860, WY's North Fork Crazy Woman Creek 2,800 rather than
  2,630, and KY's Table 1 two-region gages reproduce at the report's own area split. A state's file may set `weighting_space`;
  `estimate_at_site` and `estimate_from_characteristics` default to it, and a caller's value overrides.

### Fixed
- **`Hydrograph.day_of_water_year`** counts on a leap-year calendar, as its docstring always said (1-366): Feb 29 is
  152, Mar 1 is 153 and Sep 30 is 366. It used 365 days, so Feb 29 and Mar 1 shared 152 and every date from March on
  was numbered one low. Summary statistics by day now keep Feb 29 apart from Mar 1, and a date labelled from a leap
  origin (the app's summary hydrograph) is no longer a day early from March.
- **Illinois's urbanization-adjusted intervals** use the report's degrees of freedom. The urban term is added to a
  fitted equation, not fitted with it, so it no longer costs a degree of freedom. New: `Variable.fitted`.

## [0.25.0] - 2026-11-08

Owner's calls for Texas, Louisiana's southern gap and Maryland, Iowa's CCM limit, sharper intervals in AL and TN, and a cross-border check tool. Estimates can change in TX, LA, IA, AL and TN; Maryland estimates carry a caution.

### Changed
- **Texas** uses its regional sets before the statewide set where both apply, and the Colorado River sets split at
  32 mi2. Urban sets still need `region=`.
- **Louisiana's southern gap** gets the 1998 Non-Pine Hills equations (TR 60) when NSS locates no current region,
  with a caution and no interval. New: `StateLibrary.fallback_region`.
- **Maryland** estimates carry a caution that the Sixth Edition (2023) replaces these equations for state practice.
  New: `StateLibrary.region_cautions`, added to `advisory`.
- **A preferred set passed over** for a missing characteristic now says so in `region_choice_source`.
- **Iowa:** above a CCM of 3.87, region 1's full set drops out and the drainage-area-only set is used, as SIR 2015-5055
  directs, instead of the estimate being refused.
- **Intervals in AL and TN:** where a printed AVP is a coarse rounding of the SEP's variance and the two differ by more
  than 5 percent, the interval uses the SEP. That affects 11 AL and 38 TN equations; nothing else changes.
- **Louisiana's alluvial plain slope** is settled as `CSL10_85`, the main channel slope SIR 2021-5046 defines. Notes only.

### Added
- `tools/border_qa.py` (dev tool, not shipped): the cross-border consistency check on every border between verified
  states, by AEP, with a resumable cache. First, partial results in `docs/BORDER_QA.md`.

### Fixed
- The live NSS tests for CO and WY ignore regions NSS serves for unpublished reports, which failed the scheduled
  run (#293).

## [0.24.0] - 2026-11-07

Indiana selects its region at the point, so no overlap call is left open, and estimates near three gages where the
regression is known to miss now carry a caution. Indiana estimates on region boundaries can move, and some that
were refused now return a value.

### Added
- **Known-miss cautions.** An estimate near a gage where the regression is known to miss the record by far, with no
  fault found in the equations, now carries a caution in `advisory` and `provenance["known_misses"]`. Values don't
  change. Three so far: Sweetwater Creek, OK, Little Cedar River, MN and White Bayou, LA. New: `KnownMiss`.

### Fixed
- **Indiana selects the region at the point, as its report does.** StreamStats' `HIGHREG` names the region, so
  sites that stopped on eight overlapping regions, or on a neighboring region's range, now get an estimate
  without `region=`. A basin crossing a region boundary now uses the point's region alone rather than an
  area-weighted flow, which can move its estimate. `region=` overrides. New: `RegionSelector`.

### Changed
- `SiteEstimate.to_markdown` names the inputs outside the calibrated range in its extrapolation caveat.

## [0.23.0] - 2026-11-06

Delaware is verified, making 51 of 56, and five have no equations. Arkansas's alluvial plain slope is corrected,
and more overlapping sets resolve without `region=`. Estimates can change in AR, and an estimate can appear where
`region=` was needed in AL, AR, GA, NC and SC.

### Changed
- **Delaware is `verified`, making 51 of 56.** Coastal Plain model error variance now comes from Table 8 of
  SIR 2022-5005 rather than Table 6, which is 12-16 percent lower and disagrees with the data release. Flows
  don't change, and Coastal Plain intervals widen. `allow_nss_snapshot` now returns this set rather than
  Delaware's snapshot, so no jurisdiction uses a snapshot.
- **More overlapping sets resolve without `region=`.** AL uses Small streams at 5 mi2 or less, AR uses the
  Mississippi Alluvial Plain set over region D where it covers the basin, and GA, NC and SC use SIR 2023-5006
  over the small rural sets at 1 mi2 or less. The AR and GA, NC, SC orders are flowfreq method choices.
- **GA, NC and SC small urban basins get the 2014 sets.** SIR 2023-5006 doesn't apply above 10 percent impervious,
  so at 1 mi2 or less those basins now use SIR 2014-5030 without `region=`. Above 1 mi2 they are refused with
  `OutOfRangeError`, as they already were, by the set's own `LC19IMP` range.

### Fixed
- **Arkansas's Mississippi Alluvial Plain set read the wrong slope.** NSS names `CSL1085LFP`, but the report's
  slope matches StreamStats' `CSLBlue` at Arkansas gages. It now reads `CSLBlue`, which raises Q1% wherever
  `CSLBlue` is the larger, by up to about 2 times at the gages checked.

## [0.22.0] - 2026-11-05

Regression equations verified in 37 more jurisdictions, making 50 of 56, with Delaware `partial` and
five that have no equations, and more real sites that get an estimate without `region=`.

- **What verified means here:** each state's set was transcribed by an agent and checked against its
  report's worked examples, per-gage estimates and NSS. No person has reviewed them, and some calls
  were judgment. `docs/VERIFICATION_PLAN.md` lists them.
- **Behaviour change:** these states now load without `allow_nss_snapshot`, and with it they return the
  verified set rather than the snapshot. Coefficients, limits and errors differ from NSS where the
  report does, so an estimate or an applicability refusal can change.
- **Fewer refusals on real sites:** in a live check of 102 gages in 34 states, 84 now return an estimate
  without `region=`, up from 53. A set drops out where its stated limits exclude the basin, CT, ME, VT, TN
  and IL have a stored order of preference, and StreamStats' karst warning is now a caveat rather than a
  refusal. An urban or NRCS-regulated basin still needs `region=`. The at-site Q1% was inside the prediction
  interval at 69 of 76 gages. See `docs/VERIFICATION_PLAN.md`.
- **NSS errors found:** MN region F's limits refused every real site, and PA, PR, KS, WI, DE, NY, AR, OH,
  TN and TX had wrong coefficients, limits, errors or citations. The report's values are stored.
- **Live checks:** full smoke run at 56/56 gaged and 48/56 ungaged, the same eight known gaps. FL, MI and
  NE verified sets could not run live, having no stream grid.

### Changed
- **`estimate_at_site` resolves more overlapping sets without `region=`.** `region=` still overrides all of this, and a set not used is listed in `alternative_regions`.
  - A new `RegionLimit` drops a set where its stated limits exclude the basin: the GA, NC and SC small rural sets above 1 mi2; AL's small-stream set above the report's 5 mi2, and its urban set under 20 percent developed or outside 1-43 mi2; MO's urban set under 5 percent impervious or outside 0.28-189 mi2; TN's urban sets outside their limits; OK's NRCS-regulated sets where `DAUNREG` equals `CONTDA`, where both sets give the same flow. A basin the limits do not exclude still needs `region=`, so an urban or regulated basin is not silently given the rural set. MO's 5 percent is read from the report's "about 5 percent or less".
  - CT, ME, VT and TN prefer the full set, else the drainage-area-only set where a characteristic is missing, as Iowa does. This is a flowfreq method choice, not a published rule.
  - IL prefers the urbanization-adjusted set, the report's procedure, else the unadjusted set where `URBTHE2010` is missing.
- **StreamStats' "Delineated basin may contain karst" warning no longer refuses the estimate.** It is kept as `WatershedCharacteristics.advisories`, in `provenance["delineation"]["advisories"]` and under Caveats in `to_markdown`. The match is on the whole message, and every other warning is still refused. This also applies to the other callers of `delineate_and_get_characteristics` and `delineate_watershed`.

### Added
- **Louisiana's equations are verified** (`LA.json`, SIR 2024-5031 with its data release, and SIR 2021-5046), replacing the NSS snapshot: the Coastal Plain, with covariance, and the Mississippi Alluvial Plain, at 8 AEPs. Regression flows reproduce at 261 gages and the release's variance at 211, and the kept equations equal NSS. TR No. 60's two regions and WRIR 85-4150's Delta region are left out as superseded, 22 snapshot equations. Southern Louisiana outside the 2024 study area has no current set.
- **Texas's equations are verified** (`TX.json`, seven USGS reports), replacing the NSS snapshot: 10 regions and 65 equations, with covariance for the Colorado, Brazos and statewide sets, all equal to NSS in value. The worked examples reproduce, as do Houston's 22 per-gage estimates. Two NSS citations are corrected (GC1489 is WRI 86-4069, GC1493 is WRI 98-4015). WRI 98-4178's printed region 3 matrix belongs to a different fit, so those intervals are about 10 percent too wide; it is stored as printed. SIR 2009-5087, which NSS does not serve and whose authors prefer it, follows the statewide set and is not stored.
- **Florida's equations are verified** (`FL.json`, SIR 2011-5034, WRI 84-4004 and WRI 82-42), replacing the NSS snapshot: rural regions 1-4 and urban Leon County and Tampa Bay, 52 equations. The worked examples reproduce, as do regression estimates at 275, 13 and 9 sites apart from nine pinned cells, and every coefficient equals NSS. NSS has no SEP for Leon County, and the report prints one. Florida has no StreamStats stream grid, so a caller must supply the region and characteristics.
- **Tennessee's equations are verified** (`TN.json`, SIR 2024-5130 with its data release, and the 1984 urban reports WRIR 84-4110 and 84-4182), replacing the NSS snapshot: 10 regions and 76 equations. WRI 03-4176's nine superseded regions are left out, so 63 snapshot equations are no longer served. The regression flows reproduce at all 454 gages but for pinned exceptions. NSS's region 3 drainage-area-only constant of 528 and exponent of 0.64 are misprints in the report's Table 5, corrected to Table 4's 540 and 0.643.
- **Ohio's equations are verified** (`OH.json`, SIR 2019-5018 with its model archive, and WSP 2432), replacing the NSS snapshot: full and simple models in regions A, B and C at 7 AEPs, with the full model's covariance, and the statewide urban set at 6 AEPs. SIR 2006-5312, which the 2019 report supersedes, is left out. The worked examples reproduce (Mill Creek: Q1% 13,357 ft3/s), as do Table 1's flows at all 275 regression gages and its limits. Coefficients are the archive's unrounded values, the only precision that reproduces them. NSS serves a misprinted 37.79 percent SEP at the 2 percent AEP, where the archive gives 38.81.
- **Kentucky's equations are verified** (`KY.json`, WRI 03-4180 and WRI 97-4219), replacing the NSS snapshot: seven rural regions and Jefferson County urban, 62 equations, with AVP and model error variance for the rural set. The worked examples reproduce, as do Table 1's regression flows at all 169 gages (five as two-region basins with inferred fractions) and 101 of Table 14's 102 values, with one misprint pinned. Every coefficient and range equals NSS. StreamStats doesn't compute the slope regions 1 and 4 need, so ungaged estimates there need caller-supplied characteristics.
- **Michigan's equations are verified** (`MI.json`, WRI 84-4207 Tables 7, 10 and 13-14), replacing the NSS snapshot: 25 equations in 5 regions, with error statistics NSS does not serve. Tables 4-6 reproduce the regression estimate at all 185 stations (182 within 1.2 percent, 3 pinned), and every coefficient equals NSS. The ranges are the report's, and NSS rounds them outward. Michigan has no StreamStats stream grid, so a caller must supply the region and characteristics.
- **Nebraska's equations are verified** (`NE.json`, WRI 99-4032 Tables 2-8), replacing the NSS snapshot: 64 equations for eight sets, with SEP, model error and equivalent years, all equal to NSS. There is no worked example; 2,550 of 2,584 per-gage regression flows reproduce within their printed rounding, and the other 34 are pinned. Nebraska has no StreamStats stream grid, so a caller must supply the region and characteristics.
- **South Dakota's equations are verified** (`SD.json`, WRI 98-4055), replacing the NSS snapshot: 7 subregions and 49 equations with model error, covariance and equivalent years. Table 7's matrices reproduce Table 4's average SEP for all 49, the worked examples reproduce (Willow Creek 9,190 ft3/s), Table 6's weighted flows reproduce at 197 gages but for pinned cells, one a misprint, and every value equals NSS. The report averages multi-subregion basins in flow, so a caller needs `weighting_space="linear"` to match it.
- **Indiana's equations are verified** (`IN.json`, Rao, 2006, FHWA/IN/JTRP-2005/18, Chapter 3), replacing the NSS snapshot: 48 equations in 8 regions at 6 AEPs, all equal to NSS. Knipe and Rao's three worked examples reproduce, as do Table 3.7.2's mean errors over 223 gages except region 3 (24.4 against 25.0). The report prints no covariance or standard error of prediction, so estimates have no interval, as before. NSS's HIGHREG limit, which selects nothing as stored, is left out.
- **Maryland's equations are verified but superseded** (`MD.json`, Thomas and Moglen, Appendix 3 of the Maryland Hydrology Panel's Third Edition, 2010), replacing the NSS snapshot: five Fixed Region sets at 10 AEPs. They are what NSS serves, but the panel's Sixth Edition (2023) has replaced them for Maryland practice; it uses inputs StreamStats doesn't compute and is not stored. The file adds the Piedmont urban set, which NSS serves separately, gated from the rural set on the report's 10 percent impervious rule. Urban Piedmont basins used to get the rural flow, about 30 percent low at 01650500. The worked examples reproduce and every equation equals NSS.
- **New York's equations are verified** (`NY.json`, SIR 2006-5112), replacing the NSS snapshot: 120 equations in six full and six drainage-area-only regions at 10 recurrence intervals. Examples 1-3 reproduce, as do Table 8's regression flows at 375 of 388 gages, with two-region and preregulation gages pinned. NSS serves the full equations' SE on all 60 drainage-area-only equations, so its intervals there were too narrow; the file has the report's. The WRI 84-4350 urban regions stay out of scope (#212).
- **Illinois's equations are verified** (`IL.json`, Illinois Center for Transportation report 23-019 and USGS data release P9XPWUMI), replacing the NSS snapshot: seven hydrologic regions and six urbanization-adjusted sets at 8 AEPs, 104 equations with covariance and model error variance, all equal to NSS. Both worked examples reproduce, as do the regression flows and variances at 422 gages, apart from a pinned offset of under 0.5 percent in regions 1 and 3.
- **Arkansas's and Mississippi's equations are verified** (`AR.json`, `MS.json`; SIR 2016-5081, SIR 2018-5148 and the shared SIR 2021-5046), replacing the NSS snapshots: Arkansas 6 regions and 43 equations, with covariance for five, and Mississippi 4 regions and 32 equations. No report prints a worked example; regression flows reproduce at all 281 Arkansas, 251 Mississippi (two misaligned release rows pinned) and 50 Alluvial Plain gages. Three misprinted covariance cells in Arkansas region B2 are corrected, one of them by inference, and NSS's Arkansas SEPs turn out to be the previous study's column.
- **Georgia's, North Carolina's and South Carolina's equations are verified** (`GA.json`, `NC.json`, `SC.json`; SIR 2023-5006 with its data releases, and SIR 2014-5030 version 1.1), replacing the NSS snapshots: the region-indicator rural set and the small rural sets, each with covariance, at 8 AEPs, kept with no preference. The worked examples reproduce (Yadkin River: Q1% 93,525 ft3/s; Unnamed Creek: 509 ft3/s), as do the 2023 regression flows at all 807 gages and their variances at the 670 regressed. The report's 4-percent AVP and MEV are transposed (0.0251 and 0.0261); the file has 0.0260 and 0.0251. NSS's region 4 minimum impervious area is 0.2 for 0.02.
- **Oklahoma's equations are verified** (`OK.json`, SIR 2019-5143 version 1.1 and SIR 2015-5134), replacing the NSS snapshot: six regions and 42 equations at 7 AEPs. Table 5, the worked examples and all 224 Panhandle per-gage estimates reproduce, and every constant and exponent equals NSS. The report's Figure 4 disagrees with Table 4 for region 2 at 10 percent, and Table 4 is stored. The report's limits are carried over from a 2010 study and run wider than its gages.
- **Wisconsin's equations are verified** (`WI.json`, SIR 2022-5118 and its model archive for four rural regions, WRI 86-4005 for the urban and Milwaukee County sets), replacing the NSS snapshot: 44 equations, with covariance for the rural regions, which reproduces the archive's variance of prediction at all 257 gages. NSS has a transposed region 4 limit (1,304 mi2 for 1,034), an urban minimum of 0.47 mi2 for 0.22, and one coefficient off in its fourth decimal. Rural coefficients are stored at the archive's full precision, because Table 2's three decimals move flows by up to about 11 percent. Milwaukee's ranges are inferred, because the report prints none.
- **Delaware's equations are stored as `partial`** (`DE.json`, SIR 2022-5005 for the Coastal Plain and Piedmont, SIR 2006-5146 for urban): 24 equations, all equal to NSS, with regression flows reproducing at all 121 data-release gages. Table 6's Coastal Plain model error variance is 12-16 percent below what Table 8 and the data release imply, which makes those intervals too narrow; the owner decides which to use. NSS's urban drainage-area limit (117 mi2, report 319) and two urban SEPs are corrected.
- **Alabama's equations are verified** (`AL.json`, SIR 2020-5032 for rural regions 1-4 and small streams, SIR 2010-5012 for urban), replacing the NSS snapshot: 48 equations at 8 AEPs, all equal to NSS (the reports print no covariance). Appendix 1 reproduces at 106 gage rows in regions 1-3 (0.55 %). Its 15 small-stream rows were computed from region 3's equations rather than Table 4's, and part of its region 4 rows follow other coefficients; the tests pin both.
- **Iowa's equations are verified** (`IA.json`, SIR 2013-5086 and SIR 2015-5055), replacing the NSS snapshot: full sets for three regions with covariance, and drainage-area-only sets, at 8 AEPs, keeping the full-set preference. Both worked examples reproduce, as do 3,110 of 3,112 regression flows at 389 gages (five more gages on a pinned characteristic), all 640 drainage-area-only flows and Table 14's 3,152 variances. Every coefficient equals NSS.
- **Missouri's equations are verified** (`MO.json`, SIR 2014-5165 for rural regions 1-3 and SIR 2010-5073 for the statewide urban set), replacing the NSS snapshot: 31 equations with covariance. Neither report prints a worked example; the regression flows reproduce at all 278 rural and 35 urban gages, as do Table 12's 2,224 rural variances, and every coefficient and range equals NSS. The urban and rural sets overlap, so an estimate needs `region=`, as it did before.
- **Minnesota's equations are verified** (`MN.json`, SIR 2023-5079 and its data release for regions A-F, SIR 2019-5012 Table 3 for the Rainy River region), replacing the NSS snapshot: seven regions at 8 AEPs, with covariance and model error variance for A-F. The release's variances confirm the covariance at all 298 gages. NSS's region F limits on PMPE are in inches but labeled mm, which put every real site out of range; the file has the report's. NSS also differs in two SEPs and in last digits of region A and B coefficients, by up to 0.9 % in flow.
- **New Jersey's equations are verified** (`NJ.json`, SIR 2009-5167 version 2.0 equations 7-13, Tables 4, 5 and 6), replacing the NSS snapshot: five regions sharing one set of slopes with regional constants, at 7 AEPs, with SEP and equivalent years (the report prints no covariance). The worked examples reproduce (Rahway River: Q1% 4,770 ft3/s), appendix 2's regression flows reproduce at 249 of 254 gages, with five pinned where they imply a drainage area other than Table 3's, and every equation equals NSS. The equations take population density, which the report developed on 1990 data while StreamStats serves 2000.
- **North Dakota's equations are verified** (`ND.json`, SIR 2015-5096 Table 4), replacing the NSS snapshot: three hydrologic zones at 7 AEPs, with AVP and SEP (the report prints no covariance). There is no worked example; Table 1's regression flows reproduce at all 230 gages that print them, and a fit of those flows recovers every Table 4 coefficient. Every coefficient equals NSS. Limits and SEP are the report's, which NSS rounds.
- **Rhode Island's equations are verified** (`RI.json`, SIR 2012-5109 version 1.2), replacing the NSS snapshot: the statewide set on DRNAREA, STRDEN and STORNHD with its covariance, and Table 16's drainage-area-only set, which NSS does not serve, as a separate region, at 7 AEPs. All 294 Table 13 regression flows and 133 Table 15 flows reproduce, as do Table 9's average errors, and the statewide set equals NSS. The report's p. 25 worked example does not: it prints 3,590 ft3/s where the equations give 3,418, and Table 13 prints 3,410 for the same basin.
- **New Hampshire's equations are verified** (`NH.json`, SIR 2008-5206), replacing the NSS snapshot: the statewide four-variable set with its Table 11 covariance and the statewide drainage-area-only set, at 7 AEPs. The worked example reproduces (Q1% 3,110 ft3/s, xUx 0.00117, 90-percent interval 1,710-5,660 ft3/s), as do the printed average errors and, through at-site residuals at 117 gages, the printed standard errors of regression. Every equation equals the NSS snapshot.
- **Virginia's and West Virginia's equations are verified** (`VA.json`, `WV.json`, SIR 2025-5110 Tables 6, 7 and 8), replacing the NSS snapshots: drainage-area equations at 8 AEPs for the 11 and 6 regions NSS serves in each, from the report's 12 regions, with AVP, model error variance and SEP (the report prints no covariance). The worked examples reproduce (Ellis Creek: Q1% 2,880 ft3/s; Little Coal River: 31,200 ft3/s), and every equation equals the NSS snapshot.
- **Pennsylvania's equations are verified** (`PA.json`, SIR 2019-5094 version 1.1 Tables 3 and 5), replacing the NSS snapshot: five flood-flow regions at 8 AEPs, with AVP and SEP (the report prints no covariance). The worked example reproduces (Tioga River: Q1% 23,300 ft3/s), and appendix 2's regression flows reproduce at all 285 gages. NSS differs in four ways, and the report's values are stored: region 2's 4-percent STORAGE coefficient (NSS -0.0831, report -0.0813), its maximum drainage area (NSS 1,160 mi2, report 1,610), and two SEPs.
- **Vermont's equations are verified** (`VT.json`, SIR 2025-5088 equations 3-10 and 21-28, Tables 2, 4, 5 and 6), replacing the NSS snapshot: the statewide three-variable set with its covariance matrix and the statewide drainage-area-only set, at 8 AEPs. The worked example reproduces (Wells River: Q1% 5,730 ft3/s, standard error 0.1876, upper 90-percent limit 11,700 ft3/s), and every equation equals the NSS snapshot.
- **Puerto Rico's equations are verified** (`PR.json`, SIR 2021-5062 Table 3), replacing the NSS snapshot: two regions on DRNAREA at 8 AEPs, with AVP, SEP and model error variance (the report prints no covariance). The worked example reproduces (Rio Valenciano: Q1% 39,800 ft3/s), and every equation equals the NSS snapshot. The one difference is that NSS gives region 2 at the 0.2 percent AEP region 1's SEP (18.7 percent, against the report's 39.3), so its interval there was too narrow; the file has the report's.
- **Kansas's equations are verified** (`KS.json`, SIR 2017-5063 version 1.1 Tables 7 and 8), replacing the NSS snapshot: region 1 on CONTDA and PRECPRIS10, and region 2, the irrigation-affected west, on CONTDA alone, at 8 AEPs. The report prints no worked example or covariance; its regression estimates reproduce at all 170 gage rows in Tables 3 and 4, and every equation equals the NSS snapshot. Ranges come from the report, which is narrower than NSS: region 2 now stops at 3,555 mi2, where NSS serves it to 14,600.
- **Maine's equations are verified** (`ME.json`, SIR 2020-5092 Tables 1, 3 and 4 and appendix table 1.8), replacing the NSS snapshot: the statewide three-variable set with covariance and the statewide drainage-area-only set, at 8 AEPs. The report prints no worked example; its regression flows reproduce within rounding at 96 gages, and every equation equals the NSS snapshot. Appendix table 1.8's labels disagree at the 2 and 1 percent AEPs, which changes the standard error by at most 0.002 log units (see the file's notes).
- **Connecticut's equations are verified** (`CT.json`, SIR 2020-5054 Tables 7-10), replacing the NSS snapshot: the statewide three-variable set with covariance and the statewide drainage-area-only set, at 8 AEPs. The worked example reproduces (Quinnipiac River: Q1% 13,300 ft3/s, standard error 0.1545, 90-percent interval 7,360-24,000 ft3/s), and every equation equals the NSS snapshot. Table 9's stated variable order is wrong: only constant, DRNAREA, SOILCorD, precipitation reproduces the example, so that is the stored order.
- **Massachusetts's equations are verified** (`MA.json`, SIR 2016-5156 equations 2-9 and Tables 5, 6 and 8), replacing the NSS snapshot: one statewide set at 8 AEPs on DRNAREA, ELEV and LC06STOR, with model error variance and covariance, so prediction intervals are site-specific. The worked example reproduces (18 mi2: Q1% 1,967 ft3/s, standard error 0.2121), and every equation equals the NSS snapshot.

## [0.21.0] - 2026-11-03

Alaska, California and Hawaii verified, region rules that resolve overlapping equation sets, and
the fixes from the first full live check since the StreamStats outage.
- **Verified equations:** Alaska (SIR 2016-5024), California (SIR 2012-5113) and Hawaii
  (SIR 2023-5014), bringing the verified count to 13 jurisdictions. Their prediction intervals
  use the published covariance where the report prints one.
- **Overlapping regions:** region gates for Arizona's High Elevation region and Oregon's Regions
  1, 2A and 2B, and a stated preference for Iowa's full sets over its drainage-area-only sets.
- **Behaviour change:** `load_state(code, allow_nss_snapshot=True)` now returns a verified set
  where one exists. It returned the snapshot before, so the opt-in hid the verified Alaska,
  California and Hawaii equations.
- **Montana:** a channel width of 0 from StreamStats counts as not measured, which had stopped
  estimates with an overlap error.
- **Live checks:** full smoke run at 56/56 gaged and 48/56 ungaged. The weekly live run reports a
  service outage as a skip, so read its job summary.
- mypy now checks every module.

Patch releases for 0.20 continue from `release/0.20.x`.

### Fixed
- A Montana estimate stopped with `OverlappingRegionsError` on StreamStats' channel widths: it returns `WACTCH`, `WBANKFULL` and `CHANWD_RS` as 0 because it cannot compute them, and 0 was taken as a value, making the three SIR 2020-5142 width methods candidates beside the basin-characteristics set. A width of 0 now counts as not measured; a width the caller supplies is still a candidate.
- `load_state(code, allow_nss_snapshot=True)` returned the NSS snapshot even where a verified set exists, so with the opt-in Alaska, California and Hawaii did not get the verified equations added below or their covariance-based prediction intervals. A verified published set now wins; the flag only permits a snapshot where nothing better exists. The three snapshot files stay, as the evidence the equations match NSS.

### Added
- Iowa no longer stops with `OverlappingRegionsError`: `assemble` uses the full equation sets (SIR 2013-5086, GC1561-GC1563) where the basin has their characteristics and the drainage-area-only sets (SIR 2015-5055, GC1564, GC1627, GC1628) otherwise, recording why in `region_choice_source`. A basin on a region boundary gets one kind of equation throughout. This is a flowfreq method choice, not a published rule, so it is `StateLibrary.region_preference` rather than a `RegionGate`; `region=` still overrides it, and a full set whose input is out of range is still refused rather than replaced.
- Oregon Region 1 gate on NSS's `ORREG2` selector (729). NSS's Region 1 polygon also covers the western interior, so a real interior basin is located in GC729, GC730 and GC731 at 100 % each. With Region 1 ungated, the 2A/2B gates never applied to one and `estimate_at_site` stopped with `OverlappingRegionsError`. A live McKenzie River estimate now resolves to Region 2A: 103,483 cfs at the 1 % AEP against the report's 99,900. A basin crossing the coast/interior boundary (Nehalem River, `ORREG2` 10003) stays the caller's choice.
- **Hawaii's equations are verified** (`HI.json`, SIR 2023-5014 Tables 5 and 6), replacing the NSS snapshot: ten regions at 8 AEPs with AVP, SEP, model error variance and site counts (the report prints no covariance, so intervals use the average SEP). The printed 3-decimal coefficients are stored; each is NSS's 4-decimal value rounded, and the p. 34 worked example reproduces (Kawaikoi Stream, Q1% 7,240 ft3/s).
- **California's equations are verified** (`CA.json`, SIR 2012-5113 Tables 5, 6, 8 and 9), replacing the NSS snapshot: six hydrologic regions at 8 AEPs, with Table 8's model error variance and covariance for regions 1-5 (the desert region has neither) and per-region site counts that reproduce the report's t values. The covariances reproduce Table 10's variance of prediction at 732 of 734 gages, the p. 25 worked examples reproduce, and every equation equals the NSS snapshot. NSS's four superseded WSP 2433 regions are out of scope.
- **Alaska's equations are verified** (`AK.json`, SIR 2016-5024 Tables 7 and 8), replacing the NSS snapshot: the single set of eight AEP equations on DRNAREA and PRECPRIS00, in NSS's two drainage-area classes (GC1656 up to 1,000 mi2, GC1657 above), with Table 8's model error variance and covariance, so prediction intervals are site-specific. The p. 27 worked example reproduces (USGS 15129500: Q1% 7,870 ft3/s, SEP 0.2884, 90-percent interval 2,630-23,500 ft3/s), and every equation equals the NSS snapshot.
- `USGSgage.download_peak_flow(site_metadata=False)` skips the OGC `monitoring-locations` request that fills in the site attributes, for a caller that already has them from `fetch_site_info` (the app's gage page made that request twice per view).
- Oregon Region 2A/2B gates (SIR 2005-5116 eq. 8): 2A alone at a mean elevation of 3,125 ft or more, 2B below 2,875 ft; in the transition zone the overlap error names `oregon.estimate_region2`.
- Region gates: `regression.library.RegionGate` and `StateLibrary.region_gates` (`region_gates` in the library JSON), a region-selection rule on a characteristic that is not a regression variable, with its threshold and source. NSS gates some regions on such values without publishing the thresholds. `assemble` uses them to choose between overlapping regions when every candidate covers the basin and has a gate, the characteristic is known, and exactly one gate admits the basin; the reason is recorded as `region_choice_source`. Arizona's SIR 2014-5211 regions carry them: region 1 (High Elevation, GC1618) at a mean basin elevation of 7,500 ft or more, regions 2-5 below. Sabino Creek near Tucson (about 5,980 ft) now resolves to region 5 without `region=`, and the AZ row leaves the smoke points file.

### Changed
- `agentops gov profile <name>` saves the choice for this machine in the gitignored state directory (`governor_profile`) rather than rewriting `agentops.toml`, so selecting `max` no longer leaves an uncommitted edit that fails two setup tests. The committed `profile = "pro"` stays the default.
- The weekly live-service run reports a service outage as a skip starting `service outage:`, in `-rs` and the job summary, rather than a failure (`tests/live_outage.py`). Only a transport failure or a 5xx counts; a 4xx, a wrong answer or any `AssertionError` still fails. All six runs from 2026-10-05 to 2026-11-02 were red, on WBD 504s, an NSS 500 and a missing ss-hydro raster (already skipped by #218), so the run could not signal a real break.
- mypy now checks `lowflow` and `hydrograph` (51 errors: `Optional` defaults, `None` narrowing after `run_analysis`, `DatetimeIndex` casts, a typed aggregation list), leaving four exemptions: `bulletin17c`, `freq_plot`, `report` and `workflow`. `core.lp3_frequency_factor_peakfq` gains typing overloads for the array input it already accepted. No behaviour changes.
- mypy now checks `workflow`, `report` and `freq_plot` (97 errors: 28, 32 and 37), leaving `bulletin17c` as the one exemption. Annotations widened to what the code already accepted: `perception_thresholds` is a `Mapping` (read-only) in `Bulletin17C`, `ExpectedMomentsAlgorithm` and the `fortran_engine` entry points; `peak_flows`/`water_years`/`aeps` take NumPy arrays as well as sequences in `peak_code_kwargs` and `fortran_engine`; `Bulletin17C`'s `water_years`, `ema_params` and `plot_frequency_curve` string arguments are `Optional`. No behaviour changes.

## [0.20.0] - 2026-10-31

Stationarity screening completed and on by default, a provisional Washington Region 2 set, and
the nationwide smoke failures resolved.
- `run_ffa` attaches the stationarity screen to every analysis (`result["stationarity"]`);
  the one-page figure is opt-in.
- `flowfreq.stationarity` gains the Lombard tests (abrupt and smooth, in level and in
  variability), bootstrap field significance, dam and land-use dates for change-point
  attribution, peaks-over-threshold count trends and a one-page `stationarity_report`.
- StreamStats failures that no pour point can fix get their own errors:
  `RegionNotDelineatedError` (FL, MI and NE have no stream grid) and
  `RegulatedDelineationError`.
- Overlapping drainage-area classes (Alaska's GC1656 and GC1657) are chosen by the basin's
  drainage area instead of refused.
- A provisional Washington set (`load_state("WA", allow_provisional=True)`) refits Peak
  Region 2 with mean basin elevation, for methow-flow.
- The smoke run's AZ outlier was a wrong region choice; NV and TX are the published equations.
- mypy checks eight more modules.

Patch releases for 0.19 continue from `release/0.19.x`.

### Added
- A provisional Washington set, `flowfreq/data/regression/provisional/WA.json` (`load_state("WA", allow_provisional=True)`; the default is unchanged): the published SIR 2016-5118 set with Peak Region 2 refit with mean basin elevation (`ELEV`, feet) at every AEP, built by `tools/wa_region2_provisional.py` from the methow-flow item 5 analysis. Every AEP is refit, not only the 50% and 20% where `ELEV` is significant, because refit equations next to published ones gave a frequency curve that decreased between the 20% and 10% AEPs at 7 of 90 high-elevation gages; refit throughout, the elevation coefficient tapers to zero and the curve increases everywhere. Each equation carries its GLS covariance for prediction intervals.
- `stationarity.pot_counts` and `pot_count_trend` (methow item 8, the last part): independent peaks over a threshold in a daily record, counted by complete water year (exceedances closer than `min_separation_days` are one event), and a Poisson-regression trend in the counts with a likelihood-ratio test, divided by the Pearson dispersion when the counts are overdispersed. Without a threshold, the highest one averaging `events_per_year` events (default 2) is used. A snowmelt river's freshet is one event over any moderate threshold, so two a year may be reached only near the median flow; that is logged as a warning and recorded as `PotCounts.quantile` (the Methow at Pateros needs `events_per_year=1`, giving 8,920 cfs).
- `stationarity.stationarity_report`: the screen as a one-page figure (the series with Sen's trend, the Pettitt change point and segment medians; Pettitt's statistic against its critical value; event counts with the Poisson trend) and a Markdown page with a table of every test, the flags, the change-point attribution and the count trend. `StationarityReport.save` writes the figure.
- `stationarity.lombard`: Lombard's (1987) rank tests for an abrupt or a smooth (gradual) change, with the Wilcoxon score (level) or the Mood score (variability), as USACE's Nonstationarity Detection Tool runs them. The statistic is normalized as Rouge, Ge and Cai (2013) give it; its simulated null quantiles match the Cramer-von Mises critical values for the abrupt test (0.347, 0.461, 0.743), and the p-value comes from permutations. The change is located by the candidate with the largest variance-normalized contrast. `stationarity_screen` now reports all four Lombard tests (seeded, reproducible) and flags a gradual change in level that Pettitt misses and a change in variability.
- `stationarity.field_significance_bootstrap`: field significance of Mann-Kendall trends by resampling whole years (Douglas, Vogel and Kroll 2000), which keeps the correlation between nearby sites; `block_length` resamples moving blocks to keep serial correlation as well.
- `stationarity.basin_change_events`: dated events for `attribute_change_point` from the National Inventory of Dams (each dam holding at least 10% of the basin's NID storage at its completion year, and the year half of today's storage was in place) and from the NLCD impervious epochs StreamStats reports (the epoch impervious cover first reached 5%). On the Yakima at Kiona it names Cle Elum (1933), Kachess (1912), Tieton (1925) and Keechelus (1917).
- `regulation.nid_dams_in_basin`: the NID rows inside a watershed polygon, which `nid_storage_in_basin` now uses.
- `streamstats.RegionNotDelineatedError` (an `UnsupportedRegionError`): the snap service's HTTP 404 for a region it has no stream grid for ("Stream grid raster not found", "No such region"), as FL, MI and NE return. It used to surface as a bare `HTTPError`, which read as a transient failure. Any other 404 is still an `HTTPError`.
- `streamstats.RegulatedDelineationError` (a `DegenerateDelineationError`): a `REGULATED: ...` delineation warning, as North Dakota's Cannonball River returns, so a caller can tell the regulation screen from a broken delineation.
- `tests/test_smoke_failures.py`: each ungaged failure of the 2026-10-30 nationwide smoke run pinned as an offline test (FL/MI/NE, ND, AK, MT, OR; WY and MN were defects with their own tests).
- `assemble` / `estimate_at_site` choose between overlapping NSS regions that are drainage-area classes by the basin's DRNAREA, instead of refusing with `OverlappingRegionsError`: Alaska's statewide GC1656 (under 1,000 mi2) and GC1657 (over it) are both located everywhere. The overlap counts as classes only when every candidate covers the whole basin, every equation bounds DRNAREA, and the ranges do not overlap; a basin on a shared endpoint, or with ranges that overlap, is still the caller's choice. The reason is recorded as `region_choice_source`.

### Changed
- `run_ffa` attaches the stationarity screen of the annual peaks by default (`result["stationarity"]`, from `stationarity_screen`, in log10 unless a peak is zero; candidate causes of a change point come from `peak_codes`). It never changes the fit, costs 5-30 ms, and a screen that cannot run (fewer than ten peaks) is recorded as `{"error": ...}` rather than failing the analysis. `stationarity=False` turns it off; `stationarity_figure=True` also attaches `stationarity_report` (figure and Markdown) as `result["stationarity_report"]`.
- `tools/nationwide_smoke_points.csv`: the AZ point names region 5 (GC1622), not GC1618 (High Elevation), which NSS uses only at a mean basin elevation of 7,500 ft or more; Sabino Creek's is about 5,980 ft. That was the smoke run's AZ outlier (ratio 0.10, now 0.60). The NV and TX outliers were checked and are the published equations as applied (TODO.md).
- mypy now checks eight more modules: `flowfreq` (the package `__init__`), `_var_mom`, `batch`, `flowio`, `regime`, `usgs`, `validation.benchmarks` and `validation.reference`. Their 28 errors were annotations (`Optional` defaults, including `Bulletin17C`'s `regional_skew`, `historical_peaks` and `perception_thresholds`), narrowing and two pandas-stubs gaps; no behaviour changes. Six modules stay exempt: `bulletin17c`, `freq_plot`, `hydrograph`, `lowflow`, `report` and `workflow` (about 236 errors, most in the numerical core and the plotting code).
- `tools/nationwide_smoke_points.csv`: MT, ND and AK points moved to gages that snap, delineate without a warning and fall in one library region (MT 06035000, ND 06352000, AK 15290000). FL, MI and NE are listed as a known gap.

## [0.19.0] - 2026-10-31

Methow-flow follow-through and screening tools.
- Why the Washington Peak Region 2 equation is low at the Methow: mean basin elevation, which
  is not in the published design, explains about half the gap at common floods.
- Transfer variance is complete for monthly flows and median annual duration quantiles.
- New `flowfreq.stationarity` (trend, change point, field significance and change-point
  attribution) and `flowfreq.naturalize` (diversion add-back).
- `streamstats.delineate_watershed`: the watershed polygon without ss-hydro.
- `fit_gls` now handles an indefinite sampling covariance.
- Two rounds of independent-review fixes.

Patch releases for 0.18 continue from `release/0.18.x`.

### Added
- `flowfreq.streamstats.delineate_watershed`: snap and delineate a pour point and return the validated watershed polygon without the ss-hydro basin-characteristics request -- one round trip fewer, and unaffected when ss-hydro alone fails (it returned 502 for every point on 2026-10-31 while ss-delineate answered). The polygon gets every check the full pipeline makes except the area check against ss-hydro's `DRNAREA`. It shares its first half with `delineate_and_get_characteristics` through `_sshydro_delineation`, whose behaviour is unchanged. For the flowfreq-app map's Delineate action.
- `stationarity.attribute_change_point`: candidate non-climate causes within a window of a change point. It looks at the first year the peak codes show regulation (5/6) or alteration (C), and at caller-supplied events such as a dam's completion year, a gage move or a rating change. `stationarity_screen(..., peak_codes=, events=)` names the candidates in its change-point flag.
- `stationarity.cusum` (CUSUM change point with a permutation p-value) and `stationarity.field_significance` (Benjamini-Hochberg FDR rejections and Walker's test across sites, for statewide screening runs where some single-site significance is expected by chance).
- `flowfreq.naturalize` (methow item 11): `naturalize(gaged, [Diversion(...)])` adds each upstream diversion's consumptive part, rate × (1 − return fraction), back to a gaged daily or monthly series on the days it is in effect (season, start and end dates). It returns the naturalized flow, each diversion's add-back and a summary. Rates and return fractions are the caller's; there is no routing lag or storage.
- `flowfreq.stationarity` (roadmap section 6.1, methow items 8 and 9): `mann_kendall` (tie-corrected, optional Hamed-Rao correction for serial correlation), `sens_slope`, `spearman_trend`, `pettitt` (change point with its approximate p-value), and `stationarity_screen`, which runs them on an annual series in log10 and returns plain-language flags. `mixed_population_screen` reports the cool-season share of annual peaks and the concentration of their dates, and warns when the record looks split between rain/rain-on-snow and snowmelt floods. All are screening tools; none changes an estimate.
- `flowfreq.duration_transfer` (methow item 7, part 3): each complete water year's duration quantiles (q10, q50, q90 by default; Weibull plotting position). `duration_statistics` takes their median, the median annual flow-duration curve, or their mean, with log10 sampling variance and concurrent-year covariance. `build_duration_pairs`, `duration_transfers`, `blend_duration` and `duration_leave_one_out` are the monthly machinery keyed by exceedance percentage. `monthly_transfer`'s tabulation, pairs, transfers and leave-one-out now run through shared key-generic cores, with no change to its results.
- `flowfreq.monthly_transfer` part 2 (methow item 7): `monthly_transfers` builds one target's transfers and the donors' sampling covariance for `combine`. `blend_month` is the GLS blend of a month's transfers, optionally with a regression. `monthly_leave_one_out` holds out each connected gage, refits `s2_d` without it, and scores the blend's coverage against `V_blend + V_j - 2 sum w C_kj`, as the flood `leave_one_out` does. The donor correlation is a fixed input.
- `tools/wa_region2_elevation.py` and `docs/WA_REGION2_METHOW.md`: why the SIR 2016-5118 Peak Region 2 equation is 1.4-2.5x low at the Methow. Mean basin elevation, which is not in the published design, explains about half of the gap at the 50% AEP (t = 4.1, regional) and fades by the 1% AEP. Inputs and results are in `data/regression_study/wa_2016_5118_r2_*` (methow-flow item 5).

### Fixed
- Second review (2026-10-31):
  - `monthly_transfer` and `duration_transfer` refuse a gage connected to itself and a pair listed twice, which used to break leave-one-out or bias `s2_d`.
  - Both modules refuse a series with more than one value per date (sub-daily or duplicated), and water-year completeness counts distinct dates.
  - `naturalize` reads a rate series by calendar date, so time of day and timezone no longer matter; it refuses duplicate rate dates and warns when a rate misses more than a quarter of the days in effect.
  - `stationarity.pettitt`'s `shift` comes from the sign of its statistic instead of segment medians, which tied.
  - The monthly exclusion reason and the KeyError wording are as before the refactor.
- `regional_skew_at_huc` with no `state` on a multi-state unit considers only the rows that apply in a touched state, so a refusal names a study that is actually in play. It used to name Skew Region 2 for an Arkansas/Missouri HUC8 of HU 08 (review 2026-10-31).
- A non-finite `drainage_area_sqmi` is treated as unknown (the range becomes an advisory), and `regional_skew_for_site` ignores a non-numeric `drainage_area` on record.
- `locate_regression_regions`: a failure of an extra NSS region (MN's `RRB`) is logged and skipped, so it no longer fails every Minnesota lookup.
- `flowfreq.regression.gls.fit_gls` projects an indefinite sampling covariance's correlation matrix to the nearest positive semi-definite one, keeping the at-site variances (the known diagonal), before estimating the model error variance, and logs a warning. The WREG construction does not guarantee a positive semi-definite Σ. With an indefinite Σ the estimate could collapse to 0 and give nonsense coefficients (an intercept of 4.4 instead of 1.0 in one Washington Region 2 leave-one-out fold); an interim fix floored it at |λ_min| instead, inflating MEV (review 2026-10-31). `sampling_covariance` caps concurrent years at the shorter record. The committed Washington refit moves by at most 0.3%.

## [0.18.0] - 2026-10-31

Regional skew by hydrologic unit for every study a report defines that way, now that
overlapping studies are chosen by the site's state: Great Lakes and Ohio, Eastern New York
and Pennsylvania, SIR 2025-5110's Skew Regions 1 and 2, New England, Arkansas-Louisiana and
Alaska's two skew areas with their drainage-area ranges. Ungaged estimates take outlet
coordinates from the pour point (Wyoming region 1), Minnesota gains its Rainy River Basin
equations, and `SiteEstimate` carries the delineated basin polygon. Patch releases for 0.17
continue from `release/0.17.x`.

### Added
- `SiteEstimate.basin_geojson`: `estimate_at_site` now carries the delineated watershed polygon (the validated `WatershedCharacteristics.polygon_geojson` Feature, WGS84 `[lon, lat]`) on the estimate, for callers that draw the basin. It was already fetched to locate the regression regions and then discarded; no new network call. `to_markdown()` is unchanged.
- Minnesota's Rainy River Basin equations (GC1775, Sanocki and others, SIR 2019-5012) in the MN `nss_snapshot` set. SIR 2023-5079 covers Minnesota except that basin, and NSS files GC1775 under its own region `RRB`, so the per-state harvest missed it. `streamstats.NSS_EXTRA_REGIONS` (`MN -> RRB`) makes `locate_regression_regions` search RRB too. `nss_library.merge_snapshots` and `tools/build_nss_snapshot_library.py` merge the RRB snapshot (`data/nss_snapshots/RRB_2026-10-31.json`) into MN's library. Each of the 8 equations matches NSS's Estimate value (#246).
- `flowfreq.ungaged.outlet_coordinates`: `estimate_at_site` fills `LAT_OUT`/`LONG_OUT` from the snapped pour point when an equation uses them and StreamStats does not return them (WY region 1's `LONG_OUT`, regions 4 and 6's `LAT_OUT`; MN). The sign follows the equations' published ranges: positive degrees west for WY, signed for MN. `provenance["derived_characteristics"]` records each derived value.
- HUC membership rows (`regional_skew_hucs.csv`) for the skew studies the reports define by hydrologic unit: Great Lakes and Ohio (SIR 2019-5105), Eastern New York and Pennsylvania (SIR 2021-5015, HU 0203 excluded), SIR 2025-5110's Skew Regions 1 and 2, New England (SIR 2017-5037, Cape Cod excluded) and Arkansas-Louisiana (SIR 2016-5081, 13 HUC8s excluded). Sites in NY, PA, VA, WV, MA, LA, KY and TN now resolve without the state-level fallback (#204).
- Alaska's Regional Skew Areas 1 and 2 by hydrologic unit (SIR 2016-5024 Table 5: HUC8s, or HUC10s of split HUC8s); the rest of HU 19 is the exclusion area, which refuses with "use station skew". `DRAINAGE_AREA_RANGES` holds Table 6's ranges (1.2-25,560 and 1.7-123 mi2). `regional_skew_at_huc`, `regional_skew_at` and `regional_skew_for_site` take `drainage_area_sqmi=` and refuse outside the range; `regional_skew_for_site` uses the monitoring location's `drainage_area`, and without an area the result carries the range as an advisory (#204).

### Changed
- `regional_skew_at_huc`: a HUC may carry one membership row per study, provided their `valid_states` are disjoint, and the site's state picks the row. A state that no matched row covers, but whose single usable row belongs to a study bounded by the state line (Maine's statewide study inside New England's HU 01), is treated as having no membership. A multi-state unit that none of its states' rows cover asks for `state=`. An exclusion from a usable study now explains itself from its membership row (#204).
- `tools/build_regional_skew_hucs.py` no longer writes `regional_skew_huc8_states.csv`. That table is `tools/build_huc8_states.py`'s (#205), and the old narrow query would have overwritten it.

## [0.17.0] - 2026-10-30

Follow-through on the nationwide rollout. Every GA, NC and SC `nss_snapshot` equation now
parses, through the new interaction term `Variable.times`. The 32 LA, AR and MS equations
whose standard error NSS stores as a fraction get prediction intervals. `region=` accepts a
boundary basin's codes, and works where NSS locates no peak-flow region. The catalog's DC
rows are rebuilt. The nationwide smoke rerun gets 56 of 56 gaged fits and 42 of 56 ungaged
estimates. Patch releases for 0.16 continue from `release/0.16.x`.

### Added
- `region=` of `flowfreq.ungaged.assemble` / `estimate_at_site` (and `--region "GC1, GC2"`) accepts a sequence of codes, one per side of a region boundary, that together cover the basin.
- `flowfreq.monthly_transfer` (`monthly_statistics`, `build_monthly_pairs`): monthly mean/median flow statistics with concurrent-year sampling covariance and runoff-volume gage pairs that feed `fit_dissimilarity`.
- `bracket_weight` and `interpolate_between_gages` (`flowfreq.transpose`): log-area interpolation of flood quantiles transposed from an upstream and a downstream gage to a target between them; reproduces each gage at its own site.
- `bootstrap_band(profile=<term>, grid=...)` re-chooses that term's dissimilarity power in every replicate and reports `BandBootstrap.power_counts` and `estimate_power`.
- **Agent ops dev tooling** (`tools/agentops/`, not part of the published package). A port of
  flowfield2d's agentops: the agy delegate runner (one worktree and `card/<id>` branch per task
  card, never merges), the governor with `pro`/`max`/`overnight` threshold profiles, the
  Claude status-line usage meter, a per-pool agy usage report (`agentops usage`), quota-pool
  cooldowns and Claude Code hooks. Config `agentops.toml`, delegate rules `AGENTS.md`, procedure
  `docs/AGENTOPS.md`. `filelock` joins the dev extra.
- `tools/build_huc8_states.py` builds the nationwide HUC8-to-states table from the WBD HU8 layer; `data/regional_skew_huc8_states.csv` now lists every HUC8 (2,456 rows, the 417 old rows kept verbatim), so a border HU12 anywhere resolves its state without `state=` (#205).
- `Variable.times` (`flowfreq.regression.equations`): an interaction term, `T(scale*x + offset) * Y`. The NSS parser reads a power whose exponent is affine in characteristics, `A^(b0 + b2*PCTREG2)`, as `b0*log10(A) + b2*PCTREG2*log10(A)`, and the `times` characteristic keeps its NSS range as an applicability limit. The 24 SIR 2023-5006 region-indicator equations in the GA, NC and SC `nss_snapshot` sets (GC1934-GC1936) now load and evaluate; each matches NSS's Estimate value to NSS's rounding (#211, #208).
- `tools/nationwide_smoke.py`: one Bulletin 17C fit and one `estimate_at_site` call per jurisdiction, written to `docs/NATIONWIDE_SMOKE.md` (#201). `--points` reads a CSV of hand-checked pour points (#210), and its optional `region` column is passed as `region=`; a row with a region may leave `lat`/`lon` blank. The 2026-10-30 rerun (`tools/nationwide_smoke_points.csv`) gets 56 of 56 gaged fits and 42 of 56 ungaged estimates.

### Changed
- `flowfreq.regression.library.load_state` takes a keyword-only `warn: bool = True`; with `warn=False` an opt-in set's advisory is logged at DEBUG instead of WARNING, and the coverage report tool uses it.
- `region=` works where NSS locates no peak-flow region (Wyoming, Nevada), and the provenance says the caller chose it (#207).
- CI's Fortran parity job runs on `ubuntu-24.04`, the toolchain family of the golden files (#223).

### Fixed
- NSS's no-op factors `X^(0)` (GA/NC/SC `PCTREG4^(0)` and `LC19IMP^0`, IN `HIGHREG`, MS `LC11DEV`, TN `LC11IMPALT`) no longer become `log10(X)` terms with a zero coefficient, which refused any basin where `X` is 0 (the 2026-10-30 smoke run lost GA, NC and SC to it). They carry no term and keep their published range as an applicability limit (`ParsedEquation.zero_codes`).
- The 32 LA, AR and MS `nss_snapshot` equations whose NSS ASEp is below 1 carry `sep_log` (and so prediction intervals). NSS stores those regions' SEP as the report's percentage divided by 100, as checked against SIR 2021-5046 Table 2 and SIR 2024-5031 Table 3. `nss_library.ASEP_AS_FRACTION` lists the regions (#213).
- Catalog build: a site outside the United States gets no state and is skipped instead of being filed under the queried state. The Water Data API returns Yukon's 15388960 with `country_code` CA and `state_code` 11, which the DC build had catalogued as DC (#206). The packaged catalog's DC rows are rebuilt (`--states DC --refresh`, 2026-10-30): 15388960 is gone, 20,745 rows.
- **Parked `estimate_at_site` and regional skew minors from the rollout reviews.**
  `assemble(aeps=[])` raised nothing and made the missing-characteristic check vacuous; an
  empty `aeps` is now a `ValueError` (`None` still means the regions' common AEPs).
  `region=` is compared case-insensitively, and a library region code that more than one
  located NSS region reaches is refused as ambiguous when the regions overlap, where it used
  to take the first. The at-site `variance_log` refusal is shared with
  `weight_with_regression` (`gage_weighting.require_variance_log`), and
  `streamstats.PERCENT_WEIGHT_TOL` is public (the underscored name remains an alias). The
  Tennessee Skew Region 2 notes are shortened, `regional_skew_at_huc`'s docstring no longer
  contradicts its fallback, its membership test is shared with `regional_skew_at`, and one
  refusal that bypassed the shared no-study message now uses it.

## [0.16.0] - 2026-10-25

The nationwide rollout: every jurisdiction gets a regression equation tier, a regional skew
row and an ungaged-site entry point. Workstream A adds the `nss_snapshot` equation tier,
workstream B adds `estimate_at_site` and `flowfreq ungaged`, and workstream C fills the
regional skew table for all 56 jurisdictions. Patch releases for 0.15 continue from
`release/0.15.x`.

### Added
- **`nss_snapshot` equation status** (nationwide rollout, workstream A). A set harvested
  from the USGS NSS web service and parsed by machine, not transcribed from the reports and
  not double-entered, so it is never `verified`. It lives under
  `flowfreq/data/regression/nss_snapshot/` and, like the provisional and `awaiting_nss`
  sets, is returned only on opt-in: `load_state(code, allow_nss_snapshot=True)`. A published
  set always wins, and `awaiting_nss` wins over a snapshot when both are opted in. The
  default lookup is unchanged. Loading a snapshot logs an advisory (also on
  `StateLibrary.advisory`) saying the set is unreviewed and how many equations were
  refused. `nss_snapshot_states()` lists the jurisdictions that have one, and
  `StateLibrary.unparsed` lists the equations NSS serves that the parser refused, each with
  its region, equation string and reason, so the gap is visible rather than silent.
- **`snapshot_to_library`** (`flowfreq.regression.nss_library`) turns a `tools/snapshot_nss.py`
  snapshot into a library dict, and **`tools/build_nss_snapshot_library.py`** writes one file
  per snapshot. It never overrides a published set, skips a jurisdiction with no regions or
  with no parseable equations (every region unresolved or refused), reports an unreadable or
  duplicate snapshot and carries on, and exits 1 if any were bad.
- **`RegressionEquation.to_dict()`**, the inverse of `from_dict`, so a parsed equation can be
  stored and round-tripped.
- **Three NSS parser extensions** (`flowfreq.regression.nss`), each checked by evaluating the
  parsed form against the NSS string. Mixed-case variable codes (`CSLBlue`, `CSL10_85fm`,
  `SOILCorD`); `e` and `exp` are refused as codes, as `logN` already was. `logN(X, b)` and
  `LogN` in the exponent of 10, with constant products such as `0.589*0.001` folded into the
  coefficient (Minnesota, Massachusetts). Negated affine bases such as `(-1*(BDF-13))^p`,
  which `Variable` now carries as a negative `scale` (Florida); an argument outside the
  domain raises an error naming the variable.
- **41 jurisdictions with an `nss_snapshot` set**, harvested 2026-10-25: 1817 equations
  stored. 26 equations are not parsed: 24 region-indicator forms in Georgia, North Carolina and
  South Carolina (8 each), and New York's 2 urban regions (GC1077, GC1078), which NSS does not
  resolve. DC, VI, GU, MP and AS have no NSS peak-flow regions and no file. Arizona, Colorado,
  New Mexico, Nevada, Utah and Wyoming keep their published sets. `sep_log` is set on 1441
  equations. NSS's ASEp is read as a percent; where it is below 1 (32 equations in Louisiana,
  Arkansas and Mississippi) its units are unconfirmed, so `sep_log` is left unset and the
  library notes name the regions. `docs/REGRESSION_COVERAGE.md` shows each as
  `nss snapshot (N eqs, M unparsed)`.
- **`estimate_at_site` and `flowfreq ungaged`** (nationwide rollout, workstream B, #197).
  `flowfreq.estimate_at_site(lat, lon, state=..., aeps=None, at_site=None, region=None)`
  delineates the basin with StreamStats, locates the NSS regression regions at the point,
  matches them to the offline equation library (the `nss_snapshot` tier on opt-in with
  `allow_nss_snapshot=True`), evaluates the equations on the basin characteristics and
  area-weights a partition of regions by NSS's `percent_weight`. It returns a `SiteEstimate`:
  the quantile table, prediction intervals from the published standard error (`interval_method`
  says so when there is none), full provenance (regions located and used, fractions, library
  file and status, characteristics, out-of-range inputs, options, timestamp) and
  `to_markdown()`. Passing an at-site `FrequencyResults` weights it in by Bulletin 17C Appendix
  9, for a single region only. `flowfreq ungaged --lat --lon --state [--aep ...]
  [--allow-nss-snapshot] [--allow-extrapolation] [--region CODE]` prints the Markdown report,
  and every failure is a `ClickException` (exit 1, no traceback). Live checks
  (`tests/test_ungaged_live.py`, `requires_network`): Washington (Q1% 6,439 cfs against the
  Bulletin 17C at-site 7,183) and Tennessee (Sycamore Creek: three overlapping 100% regions
  refused; GC2016 chosen gives Q1% 19,572 cfs, 90% PI 10,540-36,344). The vignette is
  `docs/vignettes/ungaged_nationwide.py`.
- **What `estimate_at_site` refuses.** `EquationsUnavailable` names the NSS codes when nothing
  in the library matches them; a jurisdiction with no library file (DC, VI, GU, MP, AS) says
  NSS serves no peak-flow regions there. A characteristic StreamStats reports as unavailable
  (`-999`) skips that region for the requested AEPs only, and is recorded in
  `provenance["missing_characteristics"]` rather than crashing. NSS serves superseded and
  current equation sets side by side, each at its full weight, so overlapping sets are
  alternatives and never blended: `OverlappingRegionsError` (exported from `flowfreq`) lists
  the candidates with citation year, and `region=` (`--region` on the CLI) chooses one. A
  choice that covers only part of a boundary basin, or names a region not in use, is refused
  with the reason.
- **Regional skew rows for all 56 jurisdictions** (nationwide rollout, workstream C, #195).
  `flowfreq/data/regional_skew.csv` grows from 13 to 77 rows. 34 are `verified`, each
  transcribed from the cited USGS report and confirmed by a second check that re-opened the
  source; 41 are `pending` (the report prints only the Bulletin 17B Plate I map or a
  station-skew instruction, readings disagree, or no study exists: VI, MP, GU, AS); 2 are
  `provisional`. Multi-state studies carry one region name in every state, and Maine is
  verified without an effective record length (its report prints none).
- **State-level fallback for regional skew (a behaviour change for existing callers).**
  `regional_skew_at_huc`, `regional_skew_at` and `regional_skew_for_site` now take
  `allow_state_fallback`, which defaults to `True`: when no HUC membership covers a unit and
  the state has exactly one usable row, that row is returned with a `STATE-LEVEL FALLBACK`
  advisory (logged at WARNING), where these functions previously raised. Pass
  `allow_state_fallback=False` to restore the previous behaviour, a raise when no HUC
  membership covers the unit. Several usable rows raise naming them, pending-only states raise
  as before, and a border HU12 without `state=` is refused naming the WBD states. Units with
  HUC membership are unchanged. 18 states now resolve a published skew by location that
  previously raised.

### Fixed
- **Indiana's NSS regions now resolve** in `tools/snapshot_nss.py`. Its bounded regional
  parameters are the region number itself, so the harvest tries the region's GC number for a
  bounded parameter after the unbounded gating values (so a region that already resolved keeps its gate), and a region with no unbounded
  parameter is retried instead of reported unresolved. Indiana: 8 regions, 48 equations.

## [0.15.0] - 2026-10-25

The last tier 2 methow-flow item and a transfer-variance follow-up: the regulation guardrail
on every transfer, and non-squared dissimilarity terms with `profile_power` to choose the
power by likelihood. Patch releases for 0.14 continue from `release/0.14.x`.

### Added
- **Non-squared dissimilarity terms** in `flowfreq.transfer_variance` (#181). A term of
  `s2_d` can enter as `|x|^p`: `fit_dissimilarity(pairs, powers={"log_ar": 1})`. The
  default is still 2, so existing fits are unchanged. `DissimilarityModel.powers` carries
  the powers to `variance`, `combine` and the donor correlation; `bootstrap_band` and
  `leave_one_out` take `powers` too. `solve_band` solves the new form: a closed form for
  `p = 1` and `p = 2`, a bracketed root otherwise.
- **`profile_power`** fits one term's power over a grid and ranks the fits by Gaussian
  log-likelihood, returning a `PowerProfile` with every fit and its binned check. Over
  about 3.5 decades of area ratio, a quadratic in `log_ar` under-predicts the excess about
  3x at small ratios (methow-flow, Peak Region 2).
- **Regulation guardrail on transfers** (roadmap §5.2, TODO tier 2 #6).
  `transpose_frequency`, `transpose_duration`, `transpose_low_flow`, `qppq` and
  `regression_weighted_transfer` take `donor_regulation` and `target_regulation` (a
  `SiteClassification` or `SiteClass`) and refuse a regulated site on one side only with
  `RegulationMismatchError`, unless `allow_regulation_mismatch=True`. What was checked is
  recorded in a new `regulation` field on `TranspositionProvenance`, `QppqResult` and
  `RegressionWeightedTransfer`, and in `TransposedResults.to_markdown()`. Both are optional:
  without them a transfer proceeds as before, logs a warning, and records
  `regulation_checked=False`. The check itself is `regulation.check_transfer_regulation`.
- **`classify_site(..., known_diversions="...")`** marks a site regulated for a diversion the
  screen cannot see (an irrigation canal with no dam and no code-6 peaks, such as Beaver Creek
  in the Methow). The description is recorded in `basis`, `SiteClassification.caller_regulated`
  is set, and `require_unregulated` refuses a B17C fit on it.

## [0.14.1] - 2026-10-22

### Fixed
- **`transfer_variance.leave_one_out` no longer aborts on a negative donor correlation**
  (#177). A fold's re-estimated `rho` could be negative, and with `k` donors any
  `rho <= -1/(k - 1)` leaves the donors' errors without a valid covariance, so `combine`
  raised and the whole run stopped. Fold estimates are now floored at 0
  (`min_donor_correlation=0.0`; `None` keeps the estimate). Two donors' errors at one receiver
  share that receiver's deviation, so a negative estimate is noise. New columns
  `donor_correlation_estimate` and `donor_correlation_clipped` report the raw value and
  whether the floor applied. A gage whose fold still cannot be refitted or combined is
  recorded with NaN estimates and a `note` instead of being dropped or stopping the run.
  `combine` now names the `-1/(k - 1)` bound when it refuses a donor correlation.

## [0.14.0] - 2026-10-22

The first three methow-flow priorities: the variance of each quantile estimate with Bulletin 17C
Appendix 9 gage weighting, nested-gage finding from polygons and NLDI, and the SIR 2016-5118
regression-weighted area-ratio transfer. Patch releases for 0.13 continue from `release/0.13.x`.

### Added
- **Variance of each quantile estimate.** `FrequencyResults.confidence_limits` carries
  `variance_log`, the variance of the log10 quantile estimate. For EMA it is peakfq's
  `var_est` (`cv_yp_syp[1,1]` from `VAR_EMAB`), within 2.5e-6 relative of the Big Sandy
  golden file at every AEP; at near-zero skew it is the +skewmin call's value, as
  `emafit.f` returns. The Fortran engine passes `var_est` through. Method of moments
  reports the variance its symmetric bounds come from.
- **`RegressionEstimate.prediction_variance`**: the variance of prediction its interval uses
  (site-specific, AVP or SEP squared, as `interval_method` says), or `None`.
- **Bulletin 17C Appendix 9 weighting** (`flowfreq.gage_weighting.weight_with_regression`):
  at-site and regression log estimates combined by inverse variance, with the weighted
  variance and interval. AEPs with no regression, no variance of prediction, or a
  regression outside its calibrated range are left unweighted and say why. methow-flow's
  `weight_with_regression` back-solved the at-site variance from the interval width; this
  takes peakfq's own value.
- **Regression-weighted area-ratio transfer** (`transpose.regression_weighted_transfer`):
  Ries (2007) as SIR 2016-5118 eqs. 11-12 gives it for an ungaged site within 0.5-1.5 times
  a streamgage's area on the same stream. The gage's weighted estimate is transferred by
  `(A_u/A_g)^b` and then weighted with the ungaged site's regression estimate, linearly in
  flow, by `2|A_g - A_u|/A_g`. It reproduces the report's Mineral Creek example (12083000,
  2 % AEP, 7,530 cfs). The roadmap's earlier "Sauer R-ratio" formula was not SIR
  2016-5118's and is corrected.

- **Nested-gage finding** (`flowfreq.nesting`). `nested_gage_pairs` names every
  flow-connected pair among a list of gages from two independent sources: StreamStats basin
  polygons (`flow_relation`, outlet inside the other's polygon and area not larger) and NLDI
  upstream-with-tributaries navigation (`nldi_upstream_sites`, `api.water.usgs.gov/nldi`,
  verified live; two sites on one flowline are ordered by NHDPlus measure). Each pair
  carries both verdicts and a `conflict` flag where they differ. `connections` turns the
  result into the pair list `transfer_variance.build_pairs` takes. `Basin`,
  `basin_from_watershed` and `flow_relation` come from methow-flow's `reach_flows`, made
  general.

### Changed
- `docs/MASTER_ROADMAP.md` and `TODO.md` record a priority order for the work that serves the
  methow-flow analysis.

## [0.13.0] - 2026-10-21

Variance-based weighting of gage transfers against the regional regression.
Patch releases for 0.12 continue from `release/0.12.x`.

### Added
- **Variance-based gage-transfer weighting** (`flowfreq.transfer_variance`;
  `docs/TRANSPOSITION_DESIGN.md` section 11). This replaces a fixed area-ratio band with a
  measured error model. `build_pairs` takes flow-connected gage pairs, which the caller
  supplies. `fit_dissimilarity` fits the dissimilarity variance
  `s2_d = s0 + sum s_k x_k^2` (in `|log AR|` and, optionally, differences such as
  precipitation) to the pairs' squared transfer errors. Before fitting, it subtracts each
  pair's known sampling variance `V_i + V_j - 2 C_ij`, because the receiving gage's "truth"
  is itself an estimate and nested gages' sampling errors are correlated
  (`sampling_covariance_frame` labels `regression.gls.sampling_covariance` by site).
  Coefficients are constrained `>= 0`, and the fit reports which ones bind. `combine`
  merges several donors and the regression by GLS on their covariance.
  `estimate_donor_correlation` supplies the two-donor correlation. `solve_band` gives
  the derived band `AR*`, where a transfer's variance equals the regression's, and
  `bootstrap_band` gives its interval from resampling gages. `leave_one_out` scores the
  blend, transfers alone and the regression alone, by error and by 90 % interval
  coverage. On synthetic networks with a known error term, it recovers the coefficients
  and the intervals cover at the nominal rate. The module does not find the nesting, and
  it only approximates correlated errors; the module docstring says how.

## [0.12.0] - 2026-10-21

MOVE.1 record extension, Nevada and Colorado equation-set work, catalog regions for WY/NV/NM,
and the provisional Oregon regression update. Patch releases for 0.11 continue from
`release/0.11.x`.

### Added
- **Record extension by MOVE.1** (`flowfreq.record_extension`: `fit_move1`, `extend_record`,
  `Move1`). This is Hirsch (1982) Maintenance Of Variance Extension in base-10 logs. It
  lengthens a short gage's record over a correlated long-record index gage's, keeping
  the short gage's concurrent mean and variance, so a duration or frequency curve built
  from the result is not flattened the way an OLS extension flattens it. Pairs with a
  zero flow are excluded from the fit and counted. An index-gage zero gives no estimate.
  It does not do lags, seasonal fits, or B17C Appendix 8's MOVE.3 effective record
  length for peaks; the module docstring says so.
- **Gage catalog regions for WY, NV and NM.** These states have no region polygons, so their
  `regression_region` comes from the region each report prints for its own gages: WRIR 03-4107
  Table 10, WSP 2433's data section and SIR 2008-5119 Appendix 1. `tools/extract_station_regions.py`
  transcribes them to `data/catalog_regions/`, and checks every region's count against the
  report. The catalog builder accepts a row only when the station name, and the latitude where
  printed, agree with the gage's Water Data record. 595 gages are filled (WY 251, NV 151,
  NM 193). 5 listed gages whose report name disagrees with Water Data's stay blank.
- **Oregon regression station dataset** (Oregon regression update plan, task 2;
  `tools/build_oregon_regression_dataset.py`, `data/regression_study/oregon_stations.csv`).
  It covers Oregon gages and WA/ID/NV/CA gages within 25 miles of the state, with
  pre-regulation records of at least 10 nonzero peaks through WY2025. Each gets EMA/MGBT
  quantiles at 8 AEPs, weighted with the regional skew its HUC12 resolves to. 660 gages
  are kept. On the 29 gages shared with SIR 2016-5083 Table A2, the median ratio to USGS's
  quantiles is 0.999-1.001.
- **Provisional Oregon peak-flow equations** (Oregon regression update plan, tasks 3-5;
  `docs/OREGON_REGRESSION_UPDATE.md`). They are NOT USGS, and only
  `load_state("OR", allow_provisional=True)` returns them. Six HUC-defined regions are fitted
  by GLS on 577 gages. The basin characteristics come from PRISM 1991-2020, NOAA Atlas 2 and
  3DEP over StreamStats or NLDI polygons (`tools/build_oregon_basin_characteristics.py`);
  Oregon StreamStats still cannot compute the current equations' inputs. Every region is
  less precise than the current equations (SEP at 1 % AEP: 36-94 % against 29-75 %), so
  the published set remains the default and is preferred wherever its inputs are
  available.
- `study` optional extra (`rasterio`) for the raster-reading tools under `tools/`.
- **`ramping_rates(window_hours=...)`** (#152): the day's largest net rise and fall over a
  fixed window, the form compliance limits are stated in ("1 ft per hour"). Each reading is
  paired with the reading exactly that many hours earlier; with no partner, no window is
  formed. It reproduces Exelon (2012) S4.3.1's one-hour stage declines at Conowingo
  (01578310) for Studies 9-11. Study 12 is recorded, not pinned.

- **`awaiting_nss` regression status** (#156): USGS-published equation sets that NSS and
  StreamStats do not serve yet. They live in `data/regression/awaiting_nss/` and load only
  with `load_state(code, allow_awaiting_nss=True)`, with a warning naming the set
  StreamStats still uses. Colorado's SIR 2025-5047 set (#151) moved there and is keyed to
  NSS staging citation 200 (codes, region bounds, limits), with Table 1's coefficients.
  Its April 1 SWE is in inches, as stored. Table 1.2's "meters" is the SNODAS grid's unit,
  and Tables 1-5, the 0-33.8 range and the coefficients all imply inches.
- **Constant equations and published non-SEP errors** (#157): `RegressionEquation(form=
  "constant", constant_cfs=...)` and `PublishedError`. Nevada region 6's printed 2-year
  `Q=0` and WSP 2433's 11 hybrid-method errors are stored, and NV is `verified`. Log-space
  weighting, `future_flow` change factors and wave QA refuse or skip a zero flow.
- **Equivalent years of record and gaged-site weighting for Nevada**:
  `RegressionEquation.equivalent_years` (informational; no evaluator reads it) holds WSP 2433's
  35 printed values, which agree with NSS's `equivalentYears` in every cell. The new
  `flowfreq.regression.nevada.weight_gaged_estimate` is the report's eq. 1,
  `(QT(s) N + QT(r) E) / (N + E)`, and reproduces the data section's weighted 5- to 100-year
  peaks for two region 6 gages within the printed values' rounding. Region 6's 2-year cell
  prints no E and is refused unless one is passed.
- **`flowfreq.regression.nss.parse_constant_equation`**: NSS's form of a printed `Q=0`
  (`0*(...)^(0)`, Nevada region 6's 2-year equation) becomes a `form="constant"` equation with
  its variables kept for the range check. `tools/snapshot_nss.py` falls back to it, so a live
  Nevada snapshot parses all 36 equations (35 before).
- **Oregon provisional equations: soil and geology candidates** (#153, #158). STATSGO2 Ksat,
  the SGMC young-volcanic fraction (`VOLCQP_SGMC`) and NHD lake area (`LAKEAREA_NHD`) are
  added as basin characteristics. Region E's equations improve (SEP at 1 % AEP 94 -> 86 %);
  the other regions are unchanged, and all remain less precise than the current equations.
  #164 adds selection of one variable set across four AEPs (`tools/oregon_regression_fit.py
  --select multi`), and the OGDC-8 young-volcanic fraction (`VOLCQP_OGDC`). W-171003 and E
  improve at every AEP; for W-171003, SEP at 1 % AEP goes from 49 to 42 %.
- **Applicability limits on regression equations** (#166). `RegressionEquation.applicability`
  holds ranges on characteristics an equation does not use. `evaluate` requires them as inputs
  and range-checks them like variables; they carry no coefficient or covariance entry. The
  provisional Oregon equations use it for `LAKEAREA_NHD <= 5` percent: the five calibration
  basins above 5 % average -0.38 log units at the 1 % AEP. The same PR tests Wolock's (2003)
  base-flow index (not adopted) and refits W-170800 as DRNAREA, BSLOPD (leverage 0.59 -> 0.48).

### Fixed
- **Map-service gateway errors are retried (#140).** The Watershed Boundary Dataset HU12 query
  behind `regional_skew_at`, and StreamStats' Idaho region query, now retry HTTP 502/503/504 and
  timeouts twice, after 2 s and 4 s, before failing. One 504 from `hydro.nationalmap.gov` failed
  the 2026-10-19 scheduled live run. A 4xx is still not retried.
- **Five more Water Data peak qualifier tokens** are recognised: `UNAVAIL`, `RATINGDEV`,
  `DISCONTINUED`, `TEST` and `ZEROFLOW`. None has an NWIS peak code (legacy NWIS carries none
  on the same peaks), so each is dropped with a debug log instead of a warning, and B17C
  treatment is unchanged. A national catalog rebuild logged them.
- **`load_nid` reads the NID national GeoPackage** (#155). The national CSV has returned 403
  from NID's own proxy since 2026-10-13. `load_nid` now downloads `api/nation/gpkg` (82 MB),
  reads its `dams` table with `sqlite3` (new `parse_nid_gpkg`, the same filtering as
  `parse_nid_csv`, which is kept), and deletes it after writing the usual cached extract.
  The two dams with no NID ID are no longer merged into one by the dedupe.
- **Water Data peak qualifiers no longer warn per row** (#149). `YEARUNKNOWN` (NWIS code A) is
  dropped like `DAYUNKNOWN`, `OTHERAGENCY` maps to code F, and the gage-height flags
  `BACKWATER`, `NOTMAXGH`, `EQUIP`, `ICE` and `BLWMIN` are dropped like `GHNOTASSCPKQ`.
  None changes a B17C treatment.

## [0.11.0] - 2026-10-13

Countrywide regional-regression and regional-skew work (roadmap Waves 1 and 2, the
Northwest studies plan). Patch releases for 0.10 continue from `release/0.10.x`.

### Release process
- **The release workflow can be re-run.** The PyPI step now passes `skip-existing: true`, so
  a re-run after a failed "Create GitHub Release" step skips the files PyPI already has and
  goes on to create the release. v0.10.4's re-run stopped at PyPI's "File already exists".

### Fixed
- **Peak codes keep their case** (#135). `flowfreq.peak_codes` upper-cased single-character
  codes, so a lowercase `c` in a WATSTORE file became code C (urbanized) and the peak was
  dropped. peakfq's `siteQT` matches `"C"` case-sensitively and keeps it. On SIR 2025-5019's
  examples, 06163400.00 (39 such peaks) now gives station skew 0.2159 against PeakFQ's 0.216
  (was 3.0), and 06151000.00 -0.9788 against -0.979 (was -1.054). The Water Data API and
  legacy NWIS backends already emit upper-case codes, so online results do not change.

### Changed
- **Utah region 2 uses NSS's unrounded precipitation bases; `UT.json` is `verified`** (#96).
  SIR 2007-5158 Table 5 prints the bases b in b^PRECIP to 3 significant figures (1.07); NSS
  evaluates 4 (1.074). No published source gives the fourth digit, but every NSS base rounds
  to the printed one, and the base the report marks "not rounded" (PK200, 1.055) is
  identical, so the printed values are NSS's rounded. Region 2 estimates change by
  (NSS base / printed base)^PRECIP: at 35 in. of precipitation, from -9% (5- and 100-year)
  to +14% (2-, 10- and 500-year). They now equal StreamStats at every AEP.

### Added
- **Pending regional skew rows for CO, UT, WY and NV.** None has a B-WLS/B-GLS study. Each
  row cites what USGS uses instead: the Bulletin 17B Plate I map in Colorado (SIR 2025-5047
  p. 7, SIR 2016-5099 p. 19) and Wyoming (SIR 2025-5019 pp. 9-10), Perica and Stayner's
  (2004) contour map in Utah (SIR 2007-5158 p. 6), and WSP 2433's zero with MSE 0.31 in
  Nevada (pp. 74-79). A pending lookup's error now gives the first sentence of the row's
  notes.
- **Provisional regression equation sets** (Oregon regression update plan, task 1).
  Equations flowfreq develops itself go in `flowfreq/data/regression/provisional/<CODE>.json`
  with `status: "provisional"`. `load_state(code)` is unchanged; `load_state(code,
  allow_provisional=True)` returns the provisional set when there is one, with
  `StateLibrary.advisory` set and a logged warning. `provisional_states()` lists them. None is
  packaged yet.
- **New Mexico regional skew row, `pending`.** Records why NM has no verified skew yet:
  Waltemeyer (2008, SIR 2008-5119 p. 5) uses zero with MSE 0.31, a B17B-era value. Its
  successor, Tillery and others (2026), reports -0.145 (SE 0.454), but as of 2026-10-12 the
  report is unpublished and its data release (doi:10.5066/P9QWEXCY) has been withdrawn for
  revision. `regional_skew_for("NM")` now says why it is pending instead of "no entry".
- **Arizona regional skew** (Wave 2). Paretti and others (2014, SIR 2014-5211, appendix 1):
  a statewide B-GLS constant, G = -0.09, MSE 0.08, effective record length 85 years
  (Table 1-2, p. 55), `verified`. Every HUC8 the WBD lists as touching Arizona (84, of which
  33 are shared with NM, UT, NV, CA, CO or Mexico) is a member valid in AZ only, so a site
  in a shared HUC8 needs its state, and the New Mexico side of one raises.
- **Montana regional skew study v2 (provisional, not USGS)** (Northwest studies tasks 5-8;
  `docs/MONTANA_REGIONAL_SKEW_V2.md`). 300 gages, including WY/ID gages in shared basins, with
  the GAGES-II screen and StreamStats basin centroids, elevation and precipitation.
  - Mean annual precipitation is the significant predictor (t = 4.4).
  - The table gets the east-of-Divide constant as "Montana east of the Divide (provisional)":
    G = -0.04, MSE 0.385, 82 HUC8s, Montana only, opt-in. Its MSE exceeds the B17B map's
    0.302.
  - flowfreq's station skews match USGS PeakFQ on the SIR 2025-5019 data release, with a
    median |Δ| of 0.0003 over 63 analyses (`tools/check_montana_station_skews.py`).
- **Snake River Plain skew: not feasible** (`docs/SNAKE_RIVER_PLAIN_SKEW.md`). Only 2 of the
  47 region-0 gages pass the screens, so the ID row stays `pending`.
- **Oregon closed basins (HUC4 1712): a provisional Pacific Northwest skew** (Northwest
  studies task 9, `docs/OREGON_UNRESOLVED_SKEW.md`). SIR 2016-5118 leaves 1712 and 1801
  (Klamath) out of the PNW study region, so lookups there refused. A B-GLS test of the 8
  screened Oregon gages in 1712 is consistent with G = -0.07 (t = -0.59), so 1712 is now a
  member of "Pacific Northwest (Oregon closed basins, provisional)": G = -0.07, MSE 0.18,
  Oregon only, returned only with `allow_provisional=True`. The Klamath stays `unresolved`
  (2 gages). `tools/pnw_edge_skew_test.py`.
- `regional_skew_for` without `allow_provisional` now ignores provisional rows when deciding
  whether an unnamed lookup is ambiguous. `regional_skew_for("OR")` still returns the
  verified PNW row.
- **Washington Region 4 covariance; `WA.json` is now `verified`** (Northwest studies task 4,
  `docs/WA_REGION4_REFIT.md`). Table 7's Region 4 matrix, double-entered at all 8 AEPs
  (48 cells, 0 disagreements), is stored in the `[1, log10 A, P/10]` basis: PRECPRIS10
  gets `scale = 0.1` and its coefficient ×10, so estimates are unchanged. Two checks pick that
  basis:
  - Table 6's Sp is reproduced within 0.5 % with P/10, and is 2.6-2.9× too large with raw P;
  - a GLS refit of the report's own data (`tools/wa_region4_refit.py`) gives the P variance at
    1.23× Table 7's printed value with P/10, against 0.012× with raw P.

  **Behaviour change:** Region 4 prediction intervals are now site-specific and about 3×
  narrower than the report's Flood Q Tools workbook, which applies the matrix to raw P.
- **Washington SIR 2016-5118 regression dataset** (`data/regression_study/`, built by
  `tools/build_wa_gls_dataset.py`). It comes from the report's Table 2/5/8 spreadsheets,
  plus flowfreq EMA estimates for the 51 Idaho/Oregon calibration gages that Table 8 omits.
  `tools/_xlsx.py` reads `.xlsx` with the standard library.
- **`flowfreq.regression.gls`: GLS regression for flood quantiles** (roadmap §3.3). It is the
  Stedinger-Tasker procedure as USGS WREG implements it (Eng and others, 2009, TM 4-A8):
  - `lp3_quantile_sampling_variance`: the station log-quantile sampling variance, with a
    regional-skew MSE term;
  - `WregCorrelation` and `fit_correlation`: the correlation-distance model
    `theta^(d/(alpha d + 1))`;
  - `sampling_covariance`: the full Sigma, zero where records do not overlap;
  - `fit_gls`: method-of-moments model error variance, `(X' Lambda^-1 X)^-1`, AVP, SEP,
    pseudo-R², leverage and influence.

  Tested against OLS (zero sampling error) and simulated data. Validation against a
  published USGS regression is task 4 of the Northwest studies plan (Washington SIR
  2016-5118).

## [0.10.4] - 2026-10-12

### Changed

- `delineate_and_get_characteristics` logs a StreamStats cache hit at DEBUG instead of INFO. At INFO, a re-run of a 118-point batch printed one line per cached point and buried the messages worth reading.

## [0.10.3] - 2026-10-10

### Fixed
- **`StreamStatsCache` was not thread-safe.** `batch_get_characteristics(concurrency>1)`
  writes through from several worker threads; serializing the cache while another thread
  inserted into it raised `RuntimeError: dictionary changed size during iteration`, and
  the point whose write raised was reported as a failed delineation although StreamStats
  had answered. Seen live on 2026-10-07: 19 of 118 Methow pour points at concurrency 4,
  all present in the cache and recovered by a concurrency-1 re-run. The 0.10.0 cache-key
  change made it likely (every point a miss, and each write re-serializing a 50 MB file of
  polygons). `set` and `get` now hold a lock.
- **A failed cache write could truncate the cache file**, and an unserializable entry
  stayed in memory and failed every later write. The file is now written to a temporary
  sibling and swapped in with `os.replace`, and an entry reaches memory only once it is
  on disk.

### Changed
- `StreamStatsCache` writes compact JSON instead of `indent=2`. With polygons cached the
  indentation more than doubled the file (50 MB to about 21 MB for 113 Methow basins) and
  the time of every write, which now happens under the lock. Existing files load
  unchanged; keys and entries are the same.

## [0.10.2] - 2026-10-06

### Added
- **Future flow: state survey, NCHRP 15-61 procedures, side-by-side precedence** (#36).
  The Wave 1 and Wave 2 states (WA, OR, ID, MT, CO, UT, WY, NM, AZ, NV) were surveyed
  against their DOT manuals and related state and USGS reports. None tabulates per-AEP flood
  multipliers, so no `<STATE>.factors.json` ships; `docs/FUTURE_FLOW_GUIDANCE.md` records
  each state's findings and a status table. Washington *requires* a 2080s 100-year factor
  (WSDOT Hydraulics Manual 2026, §7-3.5.5), but it is read per site from WDFW's tool, not a
  table. Three NCHRP 15-61 per-site procedures are implemented on user-supplied
  projections, each reproducing the Guide's worked example: `ensemble_ratio_summary`
  (Ch. 6, Tables 6.8-6.9), `regression_change_factors` (Ch. 7, Table 7.1 from Lumia et al.
  2006's equations; strict range check) and `index_flood_projection` (Ch. 8, Table 8.1).
  Reproducing Table 7.1 shows its 0.2-AEP flows about 4 percent below the equation's, with
  the ratio intact. `apply_with_precedence` applies the governing set and reports the
  national result alongside a state override, labelled (`FutureQuantiles.national`,
  `national_*` columns, `provenance["basis"]`). `ChangeFactorSet` gains `level="site"`.
- **Gage catalog regression regions for Wave 2 (#33): CO, UT and AZ.**
  `tools/build_gage_catalog.py` now places Colorado, Utah and Arizona gages by
  point-in-polygon in the peak-flow regions of the reports `data/regression/` stores. The
  polygons come from NSS `regressionregions/{id}?includeGeometry=true` and are cached per
  region, so a rebuild resumes. CO and UT gages get one region each. Every AZ row reads
  `GC1618;<region 2-5>`, because NSS selects High Elevation region 1 by mean basin elevation
  (7,500 ft or more), not by location; this is the same convention as western Oregon's 2A/2B
  rows.
  - With these, 4,209 rows carry a region, up from 2,554: 806 in CO, 443 of 445 in UT and
    406 in AZ.
  - All 36 sampled CO, UT and AZ rows matched NSS's own `bylocation` answer for the gage
    point.
  - The catalog file stays at 659 KiB.
  - WY, NV and NM stay blank, verified live 2026-10-04. NSS returns no geometry for any WY
    or NV peak region, and `bylocation` and the `nss/regions` MapServer have none either.
    NM's nine regions all carry one statewide polygon; NSS picks among them by the
    `HIGHREG` basin characteristic, which needs a delineation per gage.
  - The Navajo Nation regions also have no geometry.
- **Wave 1 and 2 definition-of-done QA** (roadmap §3.2): `flowfreq.validation.wave_qa`
  (border geometry without a GIS dependency, NSS/StreamStats-to-library region mapping,
  one state's equations on a basin with area weighting, the discrepancy test, log-space
  bias/RMSE summaries and a drainage-area-ratio leave-one-out harness) and
  `tools/wave_qa.py`, which runs the cross-border consistency check, the equation-vs-B17C
  validation and the transposition LOOCV for WA/OR/ID/MT and CO/UT/WY/NM/AZ/NV from a
  resumable cache. Findings in `docs/WAVE_QA_W1_W2.md` (tables and CSVs in
  `docs/wave_qa/`); no equation was changed. Of 89 border site-pairs evaluable on both
  sides, one disagrees beyond the SEP-based threshold (Tongue River near Dayton, WY vs MT,
  2-year). Systematic offsets: ID above MT in the Idaho panhandle, WY above MT, WA below
  ID at the 2-year. Nevada could not be evaluated (no region geometry), nor WY/NM as the
  neighbouring state. Wave vignette:
  `docs/vignettes/wave1_wave2_ungaged.py`, one offline ungaged estimate per state with
  region weighting and 90 % prediction intervals.
- **Scheduled live-service tests** (`.github/workflows/live.yml`): the `requires_network`
  suite (Water Data API vs legacy NWIS parity for peaks, IV, daily and site info; NSS;
  StreamStats; NID; published-figure checks) runs every Monday and on demand. A failed
  scheduled run opens or updates a `live-tests` issue. Set the optional `USGS_API_KEY`
  repository secret to avoid the API's per-IP rate limit
  (keys: https://api.waterdata.usgs.gov/signup/).
- **Regulation screen on current basin data (#32), opt-in and per site.**
  `classify_site(site_no, use_current_nid=True, use_current_impervious=True)` re-applies the
  screen's two attribute rules to today's data instead of GAGES-II's 2009/2006 snapshot. It
  delineates the basin with StreamStats unless given a `watershed=`. The default stays
  offline.
  - *Dam storage:* the current National Inventory of Dams (`load_nid`) is summed over the dams
    inside the watershed polygon (`nid_storage_in_basin`). It is normalized as before:
    127.8 days of mean runoff (Dudley and others 2018). The runoff is GAGES-II `RUNAVE7100`,
    now stored in `regulation_screen.csv.gz` as `runave7100_mm`. Outside GAGES-II it is the
    gage's mean daily flow over complete water years. The NID is downloaded once (67 MB),
    then a 1.3 MB extract is cached under `~/.flowfreq/nid` (or `$FLOWFREQ_CACHE/nid`),
    refreshed after 90 days, and used stale if the host is unreachable. Associated
    structures, which repeat their parent dam's storage, are dropped. Point-in-polygon is
    numpy ray casting, with no geospatial dependency. On five dammed GAGES-II basins the sums
    agree with `STOR_NID_2009` to within 15%.
  - *Impervious cover:* the newest NLCD impervious epoch StreamStats computes for the region
    (`NLCD_IMPERVIOUS_CODES`: 2001, 2006, 2011, 2016, 2019, 2021 or 2023, verified live
    against every region's list). The year and the whole series are recorded: GA, NC, SC and
    VA have three or more epochs. Some regions compute none, including WA, MT, NM, IL, WI, NJ,
    VT, ME, LA, WV and AK; there the GAGES-II 2006 value stands. CO's `LC11IMP` is recorded
    but not used. It reads about 2.6 times GAGES-II's NLCD 2006 at both gages checked
    (`IMPERVIOUS_UNVERIFIED_REGIONS`), whereas GA and TN agreed.
  - A StreamStats "River is regulated" delineation warning is taken as `regulated`.
  - A GAGES-II `Ref` gage stays `reference`, with a note if current data would cross a
    threshold. Gages outside GAGES-II can now be classed `regulated` or `urban` on current
    data. Service failures are recorded in `basis` and never raised. The evidence is in the
    new `SiteClassification.current`, which provenance includes.
- **Arizona flood region 5; `AZ.json` is now `verified`** (#102). Region 5 (SIR 2014-5211,
  Southeastern Basin and Range) is printed `Q = 10^(a - b·DRNAREA^-c)`, a raw power inside the
  log-linear sum. `Variable` gains `transform="power"` with an `exponent` parameter (value
  `(scale·x + offset)^exponent`), so it is stored as intercept `a`, coefficient `-b`, exponent
  `-c`, with Table 10's statistics and Table 12's MEV and covariance. Backward compatible:
  `exponent` is optional, omitted from JSON when unset, and allowed only with `power`; every
  existing file loads and evaluates unchanged. `nss.parse_equation` now parses
  `10^(a-b*X^(k))` to the same form, so the committed AZ snapshot's eight region 5 refusals
  parse. Checks: double entry 648 cells, 0 disagreements; Table 12's basis
  `[1, DRNAREA^-c]` reproduces Table 10's AVP within 0.0006; Table 14's per-gage estimates
  all within 0.8%; live NSS equal at 3 significant figures except the 4-percent AEP, where
  NSS rounds the printed b = 2.988 to 2.99 (Table 14 agrees with 2.988).
- **Nevada transition zones and calibrated ranges** (#104). `flowfreq.regression.nevada`
  implements WSP 2433's equations 6 and 7 (p. 19): `estimate_area_weighted` for a basin in two
  low- to middle-elevation regions, and `estimate_elevation_transition` for a site within
  700 ft below the High-Elevation Region 1 boundary (7,500 ft south of 41° latitude; north
  of it the caller passes the boundary read from figure 5). Both reproduce the report's worked
  examples (pp. 41 and 44). `NV.json`'s variable limits are now the range over the gages each
  region used, from the report's data section (pp. 109-195), in place of NSS's untraceable
  limits; the selection rules reproduce every table's station count, and every stored limit
  was checked on the rendered page. NV stays `partial`: region 6's printed 2-year `Q=0` and
  the hybrid regions' non-comparable error statistics are still not stored.

### Changed
- **Utah region 2: no published source for NSS's 4-digit precipitation bases** (#96).
  SIR 2007-5158 ver. 4.0 prints region 2's `b^PRECIP` bases to 3 significant figures, while
  NSS evaluates 4. A search for a primary source found none: ver. 4.0 is still current, its
  revision history changes only PK200's base, the PDF's text layer and appendix carry nothing
  more, and no spreadsheet or data release exists. `UT.json` keeps the printed values, its
  notes record the search, and UT stays `partial`.

### Fixed
- Two live tests were brittle: the 06214500 ice-day test pinned provisional dates that USGS
  has since revised (it now asserts the invariant), and the NID test failed rather than
  skipped on a local DNS failure.
- **`download_peak_flow` set only name and drainage area on the Water Data backend.** It now
  sets every attribute `fetch_site_info` takes from the same `monitoring-locations` record
  (`waterdata.site_attributes`): latitude/longitude, 12-digit HUC and FIPS state code too.
  A failure there is still logged, and the peaks are still returned.
- **The Water Data peaks backend returned more than one row for some water years**, and
  `validate_peak_frame` then refused the record (25 of the Wave 1/2 QA gages). There are two
  causes, both checked live on 2026-10-06. Some sites have two discharge peak time series
  that repeat the same peaks (13296000: 31 years doubled). Some years carry a secondary
  peak beside the annual one (09447000 WY 2016, 13113000 WY 2018). Exact copies are now
  dropped, and in each year the largest row is kept as the annual peak, with its own date
  and codes; dropped secondary peaks are logged as a warning. All three sites now match
  legacy NWIS row for row.
- **`run_ffa` failed with `zero-size array to reduction operation minimum` when peak codes
  removed every peak**, e.g. code C (urbanization) on every peak at 29 Wave 1/2 gages.
  `peak_code_kwargs` now raises a `ValueError` naming the codes and pointing to
  `apply_peak_codes=False`; `run_ffa` reports it in `result["error"]`.

## [0.10.1] - 2026-10-03

### Changed
- **Native EMA is 5-10x faster, with results unchanged.** Since 0.10.0 the fixed point iterates
  as `p3est_ema` does (#81), so it needs many more iterations: 13 to 45 on Big Sandy, and 100
  to 827 with a 6000 cfs threshold. Each iteration's censored groups go through `m_p3`'s
  50-digit incomplete gamma, and that dominated the run time. The test suite went from about
  200 s at v0.9.0 to about 340 s on a Windows developer machine. Three changes, none of
  which changes the iteration or its stopping rule:
  - `_p3_moments._fp_g1_mom_trc_batch` gets P(alpha + k, x) for k = 1..kmax from P(alpha, x)
    by the exact recurrence P(a+1, x) = P(a, x) - x^a e^-x / Gamma(a+1), instead of solving
    each one separately. That is 2 solves per bound pair instead of 2 + 2*kmax.
  - `_p3_moments._lower_gamma_reg` runs its series and continued-fraction loops in
    fixed-point integers instead of on `mpf` objects, at the same 50-digit precision.
  - `var_emab`'s nine `regmoms` solves are cached apart from the quantiles they are
    evaluated at (`_var_emab._quadrature_grids`). A second call at other AEPs or another
    confidence level reuses them.

  MGBT's integrand now calls the scipy distributions' `_ppf`/`_pdf`/`_cdf` hooks directly
  (same values, bit for bit), which makes it 7x faster.

  **Numeric change: none.** The moments agree with the previous code to 1e-41 relative at
  the 50-digit working precision. Means, standard deviations, at-site and weighted skews,
  quantiles, 90% bounds and iteration counts are bit-identical for all 24 WY/MT `.psf`
  stations, Big Sandy and 12363000. A 6000 cfs fixed-threshold Big Sandy fit (827
  iterations) takes 2.2 s instead of 12.9 s, and the 26-record set takes 18 s instead of
  209 s. The test suite, without the Fortran extension, takes 70 s instead of 336 s. Its
  slowest test is 2 s; before, `TestPilfOverride`'s MOM-fallback tests took 20 s each.
- A StreamStats test no longer sleeps through 6 s of real retry backoff.
**Behaviour change:** `USGSgage.fetch_site_info` now reads the Water Data OGC API by
default, like peaks, daily and instantaneous values; `backend="nwis-legacy"` restores the
legacy site service.

### Added
- `USGSgage.huc` (hydrologic unit code, a string so leading zeros survive) and
  `USGSgage.state_code` (two-digit FIPS), set by `fetch_site_info`.
- `flowfreq.waterdata`: `fetch_monitoring_location_feature` (the whole feature, geometry
  included), `fetch_time_series_metadata`, `series_period_of_record`, `site_attributes`
  and `site_zone`.

### Fixed
- **Period of record from another parameter.** The legacy `fetch_site_info` took the first
  `dv`/`uv` row of the NWIS series catalog, which lists every parameter (the service
  ignores `parameterCd` there). At 12449500 the first daily row is 2002 water temperature,
  so `daily_por_start/end` came out 2002-04-18..2002-09-29 and a caller bounding a download
  with them got 165 days of discharge instead of 1919-2026. Rows are now filtered to
  discharge (`parm_cd` 00060), with `stat_cd` 00003 for daily values, and the RDB is read
  as strings so the codes keep their leading zeros. Several matching series give the
  envelope of their dates.
- **`fetch_site_info` no longer depends on legacy NWIS** (`waterservices.usgs.gov/nwis/site/`,
  503s on 2026-10-03). The default backend reads `monitoring-locations` (name, drainage
  area, coordinates, HUC, state) and discharge `time-series-metadata` (the daily-mean,
  statistic 00003, and instantaneous, 00011, periods of record, converted from UTC to
  the gage's local calendar day). Every attribute keeps its name and type. Live parity
  against legacy for 03606500, 12449500 and 12358500
  (`tests/test_site_info_backend_parity.py`) agrees exactly on name, drainage area,
  state and both start dates. Genuine differences between the services:
  - the API's HUC is 12 digits, legacy's 8 (the 8 are the 12's prefix);
  - coordinates agree to better than 1e-7 degree, but legacy rounds to 7-8 decimal places
    and the API does not (both NAD83);
  - end dates can differ by a day or two, as each service refreshes on its own schedule
    (on 2026-10-03 legacy listed daily means to 10-02, the API to 10-01).
  The legacy instantaneous download (`backend="nwis-legacy"`) still bounds a dateless
  request with the legacy catalog.
- **`peak_codes` raised `TypeError` on `pd.NA`.** A `qualification_code` column read with a
  nullable `string` dtype holds `pd.NA` for an uncoded peak; `parse_codes` tried to
  iterate it. `pd.NA`, `None`, NaN and `""` now all mean "no code", as a whole field or as
  an item in a list, through `parse_codes`, `peak_interval`, `classify_from_codes`,
  `peak_frame_intervals`, `count_acted_on_codes` and `run_ffa(peak_codes=...)`. A
  comma-separated item inside a list (`["2,6"]`) is now split like a bare string.

## [0.10.0] - 2026-10-03

**Breaking or behaviour changes -- read before upgrading:**
- Instantaneous and daily values now default to the USGS Water Data OGC API, like peaks did
  in 0.9.0 (`backend="nwis-legacy"` restores the old service). Set `USGS_API_KEY` for bulk
  use: without one the API allows 1000 requests/hour per IP.
- `analyze_gage` refuses a gage classified as regulated (GAGES-II storage, peak code 6)
  unless `allow_regulated=True`; `run_ffa` screens only when given `site_no=`.
- `FrequencyResults.n_low_outliers` is now peakfq's `gbnlow`; MGBT's own count is
  `n_mgbt_outliers`.
- Native-EMA results move closer to peakfq 8.1.0: the fixed point iterates as `p3est_ema`
  does, and confidence bounds at |skew| <= 0.0632 are interpolated as `emafit.f` does.
- `diel_variation` completeness on daylight-saving transition days now uses the day's real
  length.

### Added
- **National gage catalog** (`flowfreq.catalog`, roadmap §1.1, #33).
  `flowfreq/data/gage_catalog.csv.gz` lists every USGS peak-flow site, active or
  inactive, with at least 10 water years of discharge peaks. Each row has site_no, name,
  lat/lon, drainage area, state, HUC8, years of record (count, first, last), the
  regulation class from #32's screen and peak codes, and the regression region.
  - Regression region is filled for Wave 1 only (WA, OR, ID, MT). It is the NSS region
    code of the StreamStats peak-flow polygon that contains the gage point. Elsewhere it
    is blank.
  - `data/gage_catalog.meta.json` records the build date, sources and counts.
  - `load_catalog()` reads `.csv` or `.csv.gz` and now also validates the HUC8 and
    regulation class.
  - New helpers for the build: `peaks_by_site`, `location_fields`, `build_rows`,
    `write_catalog` and `load_catalog_meta`.
- `tools/build_gage_catalog.py` rebuilds the catalog from the Water Data OGC API.
  - Two bulk queries per state (`peaks` by `state_code`, and `monitoring-locations`)
    replace one or two requests per site. The national build took about 250 requests (20,745 sites, 56 jurisdictions).
  - Every request goes through `waterdata.request`.
  - Responses are cached per state, so a rate-limited build resumes. `--all` builds every
    state and territory; `--states` rebuilds and merges the states you name.
  - The per-site `--sites` mode remains. Its peak backend now defaults to
    `waterdata-ogc` (it was `nwis-legacy`).
- **Nevada peak-flow regression equations** (`flowfreq/data/regression/NV.json`, Wave 2,
  #104), `status: "partial"`: 35 equations from WSP 2433 (the only report NSS uses for
  Nevada), regions 1, 2, 3, 5 (GLS) and 6, 10 (hybrid) at 2-100 years. Partial because the
  report has no range table (stored limits are NSS's), region 6's 2-year equation is printed
  `Q=0`, and hybrid errors are not comparable standard errors and are not stored. The
  worked example reproduces; every stored equation equals live NSS at 3 significant figures.
  NSS snapshot `data/nss_snapshots/NV_2026-10-01.json`.
- **Regulation / urbanization screen** (`flowfreq.regulation`, roadmap §1.1, #32).
  `classify_site(site_no, peak_codes=None)` returns `reference`, `regulated`, `urban`
  or `unknown`, with the evidence behind it. `require_unregulated()` is the B17C refusal
  with an explicit override.
  - Packaged table `flowfreq/data/regulation_screen.csv.gz`: 9,322 GAGES-II gages,
    117 KiB. For each gage it holds the class, the NID-2009 storage, the normalized
    storage, NLCD-2006 impervious %, the source and the date. Rebuild it from the
    ScienceBase release (Falcone 2011, doi:10.5066/P96CPHOT) with
    `tools/build_regulation_screen.py`.
  - Rules, each cited:
    - GAGES-II `Ref` → reference.
    - Dam storage over 127.8 days of mean annual runoff → regulated. That is the
      75th-percentile cutoff of Dudley and others (2018), doi:10.5066/P9AEGXY0. It
      agrees with their Regulated class on 481 of 527 gages.
    - Impervious cover over 5% → urban (Mastin and others 2016, SIR 2016-5118 p. 23).
    - Peak code 6 → regulated. Code 5 is recorded but not decisive, as in SIR 2016-5118
      p. 20.
  - Bulletin 17C sets no regulation threshold (p. 36), so this screen refuses to fit a
    regulated record rather than fitting it.
  - Not yet included: current-NID storage (the live national CSV is verified, but summing
    it upstream needs basin polygons) and the NLCD impervious time series.
- **Arizona peak-flow regression equations** (`flowfreq/data/regression/AZ.json`, Wave 2,
  #102), `status: "partial"`: 53 equations. SIR 2014-5211 flood regions 1-4 at 8 AEPs with
  Table 12 model error variance and covariance, and SIR 2006-5306 Navajo Nation regions 8,
  11 and High Elevation. Partial because region 5's `10^(a - b DRNAREA^-c)` form has no
  schema representation. The p. 34 worked example (Q1 149,714 ft3/s, 90% interval
  98,000-229,000) reproduces; every stored equation equals live NSS at 3 significant
  figures. NSS snapshot `data/nss_snapshots/AZ_2026-10-01.json`.
- **New Mexico peak-flow regression equations** (`flowfreq/data/regression/NM.json`, Wave 2,
  #100), `status: "verified"`: 91 equations. SIR 2008-5119 flood regions 1-9 (63 equations,
  Tables 1-2) and SIR 2006-5306 Navajo Nation regions 8, 11, High Elevation and 6, at 7 AEPs
  each. Double-entered with 0 disagreements; Appendix 1's predicted values and the p. 11
  worked example reproduce; all 91 equations equal live NSS at 3 significant figures (the
  2008 regions through NSS's `HIGHREG` gating). Table 1's "12,7000" is stored as 12,700.
  NSS snapshot `data/nss_snapshots/NM_2026-10-01.json`.
- **Wyoming peak-flow regression equations** (`flowfreq/data/regression/WY.json`, Wave 2,
  #98), `status: "verified"`: 60 equations, regions 1-6 at 10 AEPs (1.5-500 years), from
  WRIR 03-4107 Tables 1-7. Shifted terms such as `((ELEV - 3,000)/1,000)^b` and
  `(LNG - 100)^c` are stored with `scale`/`offset`. Double-entered with 0 disagreements;
  all four worked examples (pp. 30-33) reproduce; all 60 equations equal live NSS at 3
  significant figures. NSS snapshot `data/nss_snapshots/WY_2026-10-01.json`.
- **National future-flow source review** (`flowfreq.future_flow`, roadmap §6.3.1, #36).
  FHWA HEC-17 (2nd ed., 2016) and NCHRP Project 15-61 (2019) were read against the primary
  PDFs. Neither tabulates national per-AEP flood change factors; both give methods for
  deriving site-specific factors from downscaled projections, with single-site worked
  examples. **No national factor set ships**, by design. The review, with every table and
  page checked, is in `flowfreq/data/future/national_sources.json`
  (`national_source_review()`) and `docs/FUTURE_FLOW_GUIDANCE.md`. NOAA Atlas 15 future
  precipitation is not yet published.
  - `available_factor_sets()` and `factor_set_from_dict()` load transcribed sets from
    `flowfreq/data/future/*.factors.json` (none yet), for the state waves to fill.
  - The module docstring now says national sources first, matching the roadmap.
  - A test reproduces NCHRP 15-61 Table 7.1 (p. 80) with `apply_change_factors`.
- **Historic interval peaks** (a peak coded 7 and 4 or 8): the new `historical_interval_peaks`
  argument to `Bulletin17C`, `ExpectedMomentsAlgorithm`, `fortran_engine.build_emafit_arrays`,
  `run_fortran_reference` and `run_fortran_ema`, shaped like `interval_peaks`:
  `(water_year, lower_cfs, upper_cfs)`.
  - Both engines build the row the way `siteQT` does: the interval with `dtype = 1`. That keeps
    it out of MGBT's sample, since `gbtest` samples only `dtype = 0` rows. It is still recoded
    below the low-outlier cutoff and counted in `n_low_outliers`.
  - It is a separate argument, not a fourth element of `interval_peaks`, for the same reason
    `historical_peaks` is separate from `peak_flows`: each argument keeps one tuple shape and
    one meaning, and existing callers are untouched.
  - `psf_convert` (`StationInputs.historical_interval_peaks`) and `peak_code_kwargs` /
    `run_ffa` / `compare_engines` / `analyze_gage` now pass such peaks through.
  - **Result change:** a record with a code 7+4 or 7+8 peak is now fitted rather than refused
    with `UnsupportedSpecError`. No record that fitted before changes.
- **Utah peak-flow regression equations** (`flowfreq/data/regression/UT.json`, Wave 2, #96),
  `status: "partial"`: 63 equations in 8 regions.
  - SIR 2007-5158 ver. 4.0: regions 1-7 at 8 AEPs (Table 5, limits Table 8). The
    exponential terms (`1.39^(ELEV/1,000)`, `1.07^PRECIP`, `2.72^(...)`) are identity
    transforms with `scale`.
  - SIR 2006-5306: Navajo Nation region 8, 7 AEPs.
  - Partial because region 2 does not match NSS: Table 5 prints its precipitation bases to
    3 significant figures, while NSS uses 4 (for example 1.07 against 1.074). The printed
    values are stored; the gap is pinned by tests. Every other region and AEP equals live
    NSS at 3 significant figures. NSS snapshot `data/nss_snapshots/UT_2026-10-01.json`.
- **Colorado peak-flow regression equations** (`flowfreq/data/regression/CO.json`, Wave 2,
  #93), `status: "verified"`: 62 equations in 8 regions, the three reports NSS combines for
  Colorado.
  - SIR 2009-5136 ver. 1.2: Mountain, Northwest, Rio Grande and Southwest, 8 AEPs each
    (figures 3-6; SEP and SME, no covariance published).
  - SIR 2016-5099: Foothills and Plains, 8 AEPs each (figures 9-10), with model error
    variance, AVP and covariance from the Appendix 6 WREG output.
  - SIR 2006-5306 (Navajo Nation): region 8 and the High Elevation region, 7 AEPs each.
  - Double-entered with 0 disagreements; all 62 equations equal live NSS at its 3
    significant figures; SIR 2016-5099 Appendix 5's 1,496 per-gage regression estimates
    reproduce. NSS snapshot `data/nss_snapshots/CO_2026-10-01.json`.
- **Regional skew by location** (`flowfreq.regional_skew`, roadmap §1.3):
  `regional_skew_at_huc(huc, state=None)`, `regional_skew_at(lat, lon)` and
  `regional_skew_for_site(site_no)`. They return the verified regional skew for the study
  whose region contains the site, and raise `RegionalSkewUnavailable` everywhere else,
  never defaulting.
  - Regions are defined by hydrologic unit in the new `flowfreq/data/regional_skew_hucs.csv`,
    regenerated by `tools/build_regional_skew_hucs.py`. Every row carries its citation.
  - Pacific Northwest (SIR 2016-5118 pp. 1, 23): HUC4 1701-1711 in ID/MT/OR/WA.
  - Snake River Plain exclusion (SIR 2016-5083 p. 52, region 0): 143 HU12s are wholly on the
    Plain. 68 HU12s straddle it; `regional_skew_at` decides those with a live query of the
    StreamStats 2016-5083 region polygons.
  - Oregon closed basins (1712) and the Klamath (1801) hold 5 study gages, but the report's
    region wording leaves them out, so the lookup treats them as `unresolved` and raises.
  - Western Montana (HUC 1701) returns the PNW value with the new `RegionalSkew.advisory`
    set, because USGS Montana has not adopted that study.
  - `regional_skew_at` finds the HU12 through the USGS Watershed Boundary Dataset map
    service. `regional_skew_for_site` uses the Water Data API monitoring location's
    `hydrologic_unit_code`.
  - Cross-check: 284 of the study's 290 gages resolve to the PNW value. The other 6 are the
    5 unresolved gages and one on the ID/UT border that needs `state=`. None falls on the
    Plain.
- **Regional skew development tooling** (`flowfreq.skew_study`, roadmap §1.3): the
  B-WLS/B-GLS procedure of Veilleux and others (2011) and Reis and others (2005), as SIR
  2016-5083 app. B and SIR 2012-5130 app. 3 print it.
  - Station inputs: unbiased station skews (eq. B5); pseudo record length (B2); the
    Griffis-Stedinger sampling variance at the OLS regional skew (B6-B7).
  - Cross-correlation of concurrent skews (B8-B10), from a fitted Fisher-Z
    correlation-distance model (B11).
  - Model error variance posterior, with the exponential prior (λ = 10).
  - Diagnostics: GLS precision of the WLS parameters, ASEV, AVPnew, effective record
    length, pseudo-R², EVR, MBV*, leverage and influence.
  - `station_skew()` takes a station's skew, MSE and PRL from flowfreq's own EMA with MGBT,
    using the same ADJE/B17B `as_G_mse` switch as a regular fit.
- **Validated against the Pacific Northwest study.** The model is refitted from SIR 2016-5083
  Table B1's own inputs, with gage historical periods taken from NWIS. It reproduces Tables
  B2/B3: β = -0.07 (SD 0.10), σ²δ = 0.17 (SD 0.022), AVPnew 0.18, 41 years effective record
  length, EVR 0.7. MBV* comes out 9.3 against a published 10. 17 of the 19 published
  high-influence gages are recovered. Inputs: `tests/fixtures/skew_study/pnw_table_b1.csv`
  (`tools/build_pnw_skew_validation_data.py`).
- **Provisional Montana regional skew study.** Not a USGS study, not a default, and not in
  `regional_skew.csv`. Inputs are in `data/skew_study/` (`tools/build_montana_skew_study.py`,
  from the Water Data OGC API). `docs/MONTANA_REGIONAL_SKEW_PROVISIONAL.md` gives the
  result, diagnostics and limitations.
- **`subdaily` checked against a published figure for a real gage.**
  `tests/test_subdaily_published.py` (`requires_network`) runs `daily_extreme_timing` on
  USGS 01578310 (Susquehanna at Conowingo, MD) against Exelon (2012), *Final Study Report:
  Downstream Flow Ramping and Stranding Study, RSP 3.8*, Conowingo Hydroelectric Project, FERC
  No. 405.
  - Five discharges from SS4.1.1/4.3.1 match exactly at the report's 100-cfs precision:
    141,000 cfs on 2010-10-03, the 26,100 / 46,200 / 80,000 cfs morning survey peaks, and the
    36,500 cfs prior-day peak. The 80,000 cfs peak falls at 08:45 EST, inside the report's
    0600-0900 h.
  - One figure, 80,900 vs 81,100 cfs, is recorded in the test module and not pinned. The
    report's one-hour stage declines need a fixed-window ramp metric that `ramping_rates`
    does not have; it is filed in TODO.md.
- **Water Data API key and backoff.** Every call to `api.waterdata.usgs.gov` (peaks,
  instantaneous and daily values, monitoring locations) now goes through
  `flowfreq.waterdata.request`: it sends an `X-Api-Key` from `USGS_API_KEY` or
  `waterdata.set_api_key()`, retries HTTP 429/503 up to 4 times honouring `Retry-After`
  (else exponential backoff, capped at 60 s), and on a persistent 429 says how to supply a
  key. Without a key the API allows 1000 requests/hour per IP, which bulk use of the new
  default backends reaches. A rejected key (403) is reported, not retried.
- **Paired discharge and stage retrieval.**
  `USGSgage.download_instantaneous_flow_and_stage(start, end, *, tz, chunk_years, ts_id_flow,
  ts_id_stage, timeout, backend)` downloads 00060 and 00065 for one window and backend and
  returns them on one index. The public `join_flow_and_stage(flow, stage)` pairs frames
  already on hand.
  - **Alignment:** an outer join on the UTC instant. An instant only one series reported
    keeps the other's value and code NaN. Nothing is interpolated or nearest-matched.
  - Each parameter keeps its own code in `qualification_code_flow` and
    `qualification_code_stage`.
  - `datetime_local`/`tz_cd` must agree at every shared instant. A disagreement raises
    `ValueError` rather than picking one frame's value.
  - A site with no stage record raises `NoInstantaneousDataError`; there is no silent
    flow-only fallback. Both `ts_id`s are checked for backend form before any request.
- **`flowfreq.waterdata.download_daily`**: daily mean values (00060, statistic 00003) from
  the USGS Water Data OGC API `daily` collection, with paging and `ts_id`. It returns
  `flow_cfs` plus the same `qualification_code` as the instantaneous backend (`A`, `P:e`,
  `A:e:ICE`).
  - Captures under `tests/fixtures/waterdata_ogc/daily_*` are paired with legacy `dv_*.rdb`
    captures of the same windows (`tools/capture_daily_fixtures.py`).
- **NSS region selection by watershed polygon.** `locate_regression_regions(region,
  polygon)` asks NSS which regression regions a basin falls in, and with what area
  percentage (`POST /nssservices/regions/{region}/regressionregions/bylocation`, verified
  live; `docs/STREAMSTATS_NSS_ADDENDUM.md` S5). The answer is checked against the
  polygon's own area.
  - `estimate_flow_statistics(..., watershed_polygon=...)` now estimates only the located
    regions, labelled `located=True` with `percent_weight`.
  - When a basin spans several in-range regions whose weights sum to 100, NSS's own
    area-weighted mean is returned as an extra result with `area_averaged=True`, after
    checking it against the weighted mean.
  - `include_unlocated=True`, or passing no polygon, keeps the old every-in-range-region
    behaviour.
  - `batch_estimate_flow_statistics` uses each point's own polygon by default
    (`select_by_location=False` to opt out).
  - Goat Creek, WA locates to Peak Region 2 (`GC1751`, 50% AEP 3,290 cfs), not the Region
    1 (`GC1750`, 4,370 cfs) the earlier live test pinned.

### Changed
- **Regression-file status is now defined** (`flowfreq.regression.library.STATUSES`):
  `verified` means everything the cited reports publish for the stored regions is stored,
  double-entered and cross-checked (live NSS where it serves the region, otherwise the
  report's own worked examples and per-gage estimates) -- a report that publishes no
  covariance can still be `verified`; `partial` means something the reports *do* publish is
  missing or unresolved. Under it **Oregon moves from `partial` to `verified`**; Washington
  stays `partial` (its region 4 covariance is published but deliberately not stored).
- `catalog_row`'s `regulation_class` comes from `flowfreq.regulation.classify_site`
  (`reference`/`regulated`/`urban`/`unknown`) instead of peak codes alone
  (`regulated`/`altered`/`no_code_evidence`). `n_peaks` counts distinct water years with
  a discharge, not rows. `GageAttributes` and its 3-row `gage_attributes.csv` are
  unchanged.
- **`analyze_gage` now refuses a regulated gage** (#32). Before fitting, it classifies
  the gage with the new regulation screen. A gage classed `regulated` raises
  `flowfreq.regulation.RegulatedRecordError`, a `ValueError` subclass, unless you pass
  `allow_regulated=True`. A gage is classed `regulated` when the GAGES-II screen says so,
  or when any downloaded peak carries code 6. The override is logged and recorded in the
  returned `site_classification`. Gages classed reference, urban or unknown are fitted
  as before. So is a gage with no classification (not in GAGES-II, no code 6), with a
  warning. `run_ffa` screens only when you pass the new `site_no=`, so existing
  `run_ffa` calls are unchanged.
- **`FrequencyResults.n_low_outliers` is now peakfq's `gbnlow`** on the native engine, as it
  already was on the Fortran one: the number of EMA rows `gbtest` recodes below the
  low-outlier cutoff (`emafit.f` lines 1062-1076). That count covers exact peaks, zero-flow
  years, interval and historic rows, and years with no peak that a perception threshold below
  the cutoff censors. It used to be MGBT's own count of flagged peaks.
  - **Result change:** on the 24 WY/MT `.psf` stations the count changes at three stations,
    06328100 (17 -> 20), 06326960 (12 -> 15) and 06177820 (6 -> 8), and now equals `gbnlow`
    at all 24. No moment, quantile or bound moves.
  - The old count is kept as the new `FrequencyResults.n_mgbt_outliers` (also
    `Bulletin17C.n_mgbt_outliers` and `run_ffa`'s `parameters["n_mgbt_outliers"]`). It counts
    the members of `gbtest`'s MGBT sample below the threshold. With a user threshold it now
    also counts `gbtest`'s qualifying less-than values. The Fortran engine derives the same
    number from its arrays.
  - The frequency plots label the threshold and count "peak(s) below PILF threshold" with
    `n_mgbt_outliers`, since they mean peaks. The Markdown report shows both counts.
- **`USGSgage.download_daily_flow` now reads the Water Data OGC API by default** (#29).
  The new `backend` argument defaults to `peak_sources.DEFAULT_BACKEND` (`"waterdata-ogc"`);
  `backend="nwis-legacy"` gives the old NWIS daily-values service, unchanged.
  - The return shape is unchanged: index `date`, one column `flow_cfs`. The default range is
    also unchanged: `DEFAULT_START_DATE` to today's UTC date.
  - A live parity test, `tests/test_daily_backend_parity.py`, gates the switch. Every day
    matched on these records:
    - the whole records of Big Sandy 03606500 and Methow at Twisp 12449500;
    - water years with estimated, equipment-affected and ice-affected days at 03606500,
      12449500 and Yellowstone at Billings 06214500.
  - **Ice:** days with a published ice estimate are numbers on both backends. Days without
    one are dropped by both: legacy reads its `Ice` text as NaN, and the API returns a null
    value. Where the API publishes a number for a day legacy writes as `Ice`, it keeps the
    number, since that is USGS's estimate. The test classifies such days separately, and
    none were found.
  - `flow_cfs` is always float. Legacy inferred the dtype from the text, so a window of
    whole numbers could come back as int64.
- **StreamStats watershed polygon.** `delineate_and_get_characteristics` now returns
  the delineated basin as a GeoJSON Feature in `WatershedCharacteristics.polygon_geojson`
  (was always `None`), plus its area in `polygon_area_sq_mi`. No extra call: the polygon is
  in the `delineate/sshydro` response already fetched, verified live on four basins
  (`docs/STREAMSTATS_MODULE_DESIGN.md` S10). It is validated before it is returned, and a
  failure raises `DegenerateDelineationError`: rings must be closed, the snapped pour
  point must be inside (or within 100 m of the boundary), and the area must be within 2%
  of `DRNAREA`. Live, the area matches `DRNAREA` to under 0.1%. New public helper
  `geojson_area_sq_mi` computes the area with no GIS dependency. `include_polygon=False`
  still validates the polygon but drops the geometry, which keeps large caches small.
  Cache keys changed, so entries cached before this are re-fetched rather than returned
  without a polygon.
- **Instantaneous values now come from the USGS Water Data OGC API by default** (#29).
  `USGSgage.download_instantaneous_flow` and `download_instantaneous_stage` default to
  `backend="waterdata-ogc"` (`peak_sources.DEFAULT_BACKEND`), as `download_peak_flow` already
  did; `backend="nwis-legacy"` restores the retiring NWIS service unchanged.
  - A live parity test, `tests/test_iv_backend_parity.py`, gates the switch. Legacy and OGC
    agree row for row on the UTC index, values, `datetime_local`, `tz_cd` and
    `qualification_code` at Big Sandy 03606500 (both 2024 DST transitions), Methow at
    Pateros 12449950 (snowmelt and winter ice), 06191500, 06214500 (ice-null rows, dropped by
    both), and Olmsted 03612600 (headwater and tailwater stage, each chosen by `ts_id`).
  - **`ts_id` changes form with the backend.** On the OGC default it is the 32-hex
    `time_series_id` (`flowfreq.waterdata.list_instantaneous_series`), not the NWIS DD number.
    A DD number passed to the OGC backend, or a UUID passed to legacy, now raises a
    `ValueError` naming the right backend before any request is sent
    (`flowfreq.usgs.check_ts_id_form`).
  - `qualification_code` can carry qualifier tokens that the legacy RDB drops on rows that
    have a value: `A:e:ICE` where legacy says `A:e`, and `A:EQUIP:e`. The approval code and
    legacy's own tokens are unchanged.
  - Other OGC differences, documented since #45: `chunk_years` is capped at 3, because the
    API limits a window to 1100 days. Without `start_date`, the default start is the chosen
    series' own period of record.
- **Dev dependency: pytest `>=9.0.3,<10`** (was `>=8.0,<9`). 9.0.3 fixes PYSEC-2026-1845,
  which the 8.x pin carried. The last `importorskip("flowfreq.peakfqr")` without
  `exc_type=ImportError` (`tests/validation/test_reference.py`) is fixed, so the suite skips
  rather than errors on pytest 9.1 when the Fortran extension is absent. Supersedes
  dependabot #18.

### Fixed
- **`diel_variation` marks the two daylight-saving days of each year correctly.**
  `expected_obs` was a fixed 1440 minutes divided by the median step. It is now each local
  day's actual length (23 or 25 hours on a transition day) divided by that step, the
  convention `daily_extreme_timing` and `ramping_rates` already used.
  - **Numbers that move:** only `expected_obs` and `complete`, and only on the
    spring-forward and fall-back days of a zone that observes DST (e.g. 2024-03-10 and
    2024-11-03 in `America/*` zones). At 15-minute sampling a spring-forward day now expects
    92 readings, not 96, and a fall-back day expects 100, not 96. So a gap-free
    spring-forward day is now `complete` at any `min_completeness_frac`, where it was
    incomplete above 23/24 (~0.958). At the default 0.9, a spring-forward day with 83-86
    readings becomes complete, and a fall-back day with 87-89 readings becomes incomplete.
    `diel_variation_summary` changes only through those `complete` flags.
  - Every other day, and every day in a zone without DST (`UTC`, `America/Phoenix`,
    `Pacific/Honolulu`), is unchanged. `range_cfs`, `cv`, `n_obs` and the min/max/mean/std
    columns never depended on `expected_obs` and are unchanged everywhere.
  - `expected_obs` is now float64 in all three functions. It was an object column,
    because the local-day length was computed through a tz-aware `.to_numpy()`.
- **StreamStats `characteristic_codes` now filters.** ss-hydro's parameter is `BCs`, per
  its OpenAPI; the `bcLabels` this module sent was silently ignored, so every call
  computed the region's full set (`docs/STREAMSTATS_MODULE_DESIGN.md` S11, verified live).
  Codes are now sent semicolon-delimited, and `BCs=*` by default.
- **A characteristic ss-hydro cannot compute no longer becomes a value of -999.** The
  service answers such a code with HTTP 200, `value: -999.0` and "Basin Characteristic not
  found in database". Those entries now go to the new
  `WatershedCharacteristics.unavailable` field, never to `characteristics`.
- **NSS low-flow standard errors were dropped.** WA's Low-Flow equations report their
  standard error under code `SE`, not `ASEp`, so `standard_error_pct` was always `None`.
  Both codes are read now, and the one used is recorded in
  `FlowStatisticEstimate.standard_error_code`. Found in the first live Low-Flow
  estimate (Skookumchuck River near Vail, WA; `docs/STREAMSTATS_NSS_ADDENDUM.md` S6).
  Both results reproduce their own equation strings through
  `flowfreq.regression.nss.evaluate_expression`.
- **Native EMA fixed point now iterates as `p3est_ema` does** (`emafit.f:1149`): from
  `(0, 1, 0)`, until `dist_p3` between iterates is at most 1e-10 and has stopped decreasing,
  averaging iterates past 10,000 to break cycles. It used to start from the sample moments and
  stop once no moment moved by 1e-6, which left every fit ~1e-6 short of its fixed point.
  **Results change**, toward peakfq 8.1.0, on every record that needed more than a couple of
  iterations: at most 0.0035 % in any quantile and 5.5e-4 in at-site skew (WY/MT 06328100),
  typically 1e-4 %. Against live `emafitpr` on the 24 WY/MT `.psf` stations, at-site skew now
  agrees to 1e-10 (was 1e-6) and quantiles to ~1e-5 % (was ~1e-3 %), except the two
  near-zero-skew stations 06328100 (5e-4 %, was 3e-3 %) and 06329350 (0.012 %, unchanged).
  Big Sandy moves 8e-5 %; 12363000 (uncensored) does not move. `EMAParameters.max_iterations`/`tolerance` now default to
  20000 / 1e-10 and mean `p3est_ema`'s iteration cap and `dist_p3` bound; `ema_iterations` on
  an uncensored record is 3 (the Fortran's count), not 1.
- A record whose EMA used to stop at 100 iterations without converging (for example Big
  Sandy's systematic record with a 6000 cfs low-outlier override) now converges, so `run_ffa`
  reports EMA for it rather than falling back to the method of moments.
- The Wilson-Hilferty/incomplete-gamma blend weight (`_p3_moments._wh_weight`) uses the
  Fortran's single-precision literals (`0.0007`, `0.0010-0.0007`, `3.14159265359`); affects
  only `0.0007 < |skew| < 0.001`.

### Known differences
- A user-supplied (FIXED) low-outlier threshold record reported with a 2e-3 weighted-skew
  residual is **not** a native defect: `emafitpr`'s own weighted skew there is ill-conditioned
  (a 1e-5 relative change in `r_G_mse` moves it 2e-3) because `mP3`'s incomplete-gamma
  evaluation rounds at the 1e-3 level for skews of a few thousandths. Recorded as a strict
  xfail in `tests/fortran_parity/test_fixed_threshold_live.py`.
- Big Sandy with a 6000 cfs FIXED threshold (29 of 44 peaks censored): `emafitpr`'s
  `MN2MVARB` stops after 100 Newton iterations without converging, giving ADJE
  `as_G_mse` 2.74 where the converged value is 0.064; weighted skew -0.281 (peakfq) vs -0.166
  (native). Strict xfail in the same file.

## [0.9.0] - 2026-09-27

**Breaking changes -- read before upgrading:**
- `run_ffa`, `compare_engines` and `flowfreq compare` no longer default the regional skew to
  -0.302: pass a published skew and SE, `station_skew_only=True` (`--station-skew`), or
  `use_default_skew=True` (`--default-skew`) to keep the old numbers.
- `USGSgage.download_peak_flow` and `peak_sources.DEFAULT_BACKEND` now read the USGS Water Data
  OGC API; `backend="nwis-legacy"` restores the old service. `peak_date` is a UTC date there.
- NWIS peak qualification codes are applied by default (`apply_peak_codes=True`): historic,
  less-/greater-than, regulated/urban and opportunistic peaks are treated as peakfq's `siteQT`
  does. `apply_peak_codes=False` / `--ignore-peak-codes` restores the old behaviour.
- Several native-EMA fixes move results toward peakfq 8.1.0 (zero-flow years, perception
  thresholds, exact LP3 quantiles, the B17B skew-MSE switch, near-zero-skew bounds); see Fixed.

### Added
- **Montana channel-width peak-flow equations and method weighting** (`MT.json`,
  `flowfreq.regression.montana`, #40). Source: USGS SIR 2020-5142 ver. 1.1 (Chase and
  others, 2021).
  - 240 equations: 8 hydrologic regions × 3 methods × 10 AEPs. The methods are
    active-channel width (`WACTCH`), bankfull width (`WBANKFULL`) and width from aerial
    photographs (`CHANWD_RS`), from Tables 2-4, with Table 1 width limits and Tables 7-9
    covariance.
  - Each method has its own region code, `<region>-AC`, `-BF` or `-RS`, so the
    basin-characteristics lookups (`W`, `NW`, ...) are unchanged.
  - Measurement error is included: `model_error_variance` is σ²δ + MEV, so `evaluate()`
    gives the report's site intervals.
  - `montana.estimate_weighted` combines two or three methods at a site with the report's
    eqs. 5-12, using Table 6's cross-correlations, which are stored in `MT.json`.
  - Double entry covered 3,648 cells with 0 disagreements.
  - All 240 equations match live NSS (GC1829-GC1852) at 3 significant figures.
  - The report's three worked examples reproduce.
- **Eastern Oregon peak-flow regression equations** (`flowfreq/data/regression/OR.json`, #38).
  The source is Cooper, 2006, *Estimation of Peak Discharges for Rural, Unregulated Streams in
  Eastern Oregon*, Oregon Water Resources Department Open File Report SW 06-001. It is a State
  of Oregon report, not a USGS one, and it is not in NSS, so there is no NSS cross-check; the
  citation says both.
  - 42 equations: flood regions 1-6 at the 7 recurrence intervals, from Tables 21-26, with
    ranges and station counts from Table 27. They are stored as regions `E1`-`E6`, because
    western Oregon already uses region code `1`.
  - `(Elev/1,000)` and `(Aspect/100)` use `Variable.scale`.
  - Double entry covered 387 cells with 0 disagreements.
  - Appendix D's regression estimates reproduce to 1.4% at 199 gages. The exception is one
    report inconsistency, documented: Region 4's 10-year values sit a constant 3.7% above
    Table 24.
  - The report's three worked examples reproduce: West Birch Creek, Strawberry Creek and the
    Middle Fork John Day transfer.
  - OR stays `partial`.
- **Interval peaks and upper perception thresholds in `Bulletin17C`**, for both engines.
  WY/MT 06328100, the last station in peakfq's `wymt_ffa_2022A.psf` the native engine
  refused, now runs natively.
  - `interval_peaks=[(water_year, lower_cfs, upper_cfs), ...]` on `Bulletin17C`,
    `ExpectedMomentsAlgorithm` and `fortran_engine.build_emafit_arrays` /
    `run_fortran_reference` / `run_fortran_ema`. These are systematic years whose peak was
    observed but is known only to lie in an interval: `(wy, 0, q)` is less than q (code 4),
    and `(wy, q, inf)` is greater than q (code 8). The shape is `historical_peaks`' with the
    value replaced by its bounds.
    - Rows are built as `siteQT` builds them: bounds floored at `Qmin`, `inf` as `Qmax`, and a
      `[Qmin, Qmax]` interval dropped as no information.
    - `gbtest`'s low-outlier rule applies, so an interval whose upper bound lies below the
      cutoff becomes `(1e-6, cutoff)`.
    - An interval whose upper bound is at or below the smallest exact peak enters MGBT at that
      bound, as `gbtest` adds such "less-than" rows (never with a zero in the record).
    - A year given both an exact and an interval peak raises `ValueError`, as does
      `method="mom"` with interval peaks.
  - `perception_thresholds` values may be a `(lower, upper)` pair as well as a float. A float
    still means `(lower, 1e20)`, and fits bit-for-bit as before. The upper bound is carried
    per year (the new `FlowInterval.perception_upper`, default `1e20`) into the `(nobs, tl,
    tu)` groups for the skew MSE, the Halloween weighting and the confidence bounds, and into
    the Fortran engine's `tu`. As in `emafit.f`, it does not enter the moment fit itself.
  - `psf_convert`: `StationInputs.interval_peaks`. `perception_thresholds` now emits
    `(lower, upper)` for a `PCPT_Thresh` with a finite upper bound, so `bulletin17c_kwargs`
    covers code 4/8 peaks, `Interval` lines and upper thresholds. The `siteQT` row check is
    unchanged and now passes on all 24 WY/MT stations. The one construct left without an
    argument is a historic (code 7) interval peak; it is still refused.
  - 06328100 against live `emafitpr`: weighted skew within 2.0e-5, quantiles within
    0.0029%, confidence bounds within 0.067%. Across the other 23 WY/MT stations, Big Sandy
    and 12363000, every native result is unchanged, including the confidence bounds (the
    comparison ran to 8-12 significant figures before and after).
- **`flowfreq.regression.oregon`: the western Oregon Region 2A/2B transition-zone blend**
  (#38). SIR 2005-5116 splits Region 2 on mean watershed elevation at 3,000 ft and blends
  flows linearly across a zone W ft wide centred there (eq. 7). The report selects
  W = 250 ft, which is eq. 8: QT = Q2B (3,125 - E)/250 + Q2A (E - 2,875)/250.
  - `region2_weights(E, width=250)` returns the eq. 7 weights.
  - `estimate_region2(aep, characteristics, mean_elevation=...)` evaluates only the regions
    with a positive weight and combines them with `evaluate_weighted(space="linear")`, which
    expresses eq. 7 exactly. Elevation comes from the argument or NSS's `ELEV`.
  - Reproduces the report's Quartz Creek example (7,950 cfs; the report's text swaps its
    2A/2B labels). Selects 2A for McKenzie River near Vida (99,900 cfs) and 2B for Marks
    Creek, matching Appendix D even though Appendix A mislabels Marks Creek as 2A.
  - OR stays `partial`: no covariance is published, and NSS returns nothing for 2A/2B.
- **Peak qualification codes in `run_ffa`, `compare_engines` and `flowfreq compare`**
  (#30). `run_ffa` and `compare_engines` take `peak_codes=`, one NWIS
  `qualification_code` per peak aligned with `peak_flows`, and `apply_peak_codes=`
  (default `True`). `flowfreq compare --peaks` reads an optional `qualification_code`
  column, the frame `download_peak_flow` and the peak backends produce, and
  `--ignore-peak-codes` turns it off. All of these, and `analyze_gage`, go through the new
  `flowfreq.workflow.peak_code_kwargs`, which is `psf_convert.convert_peak_frame` plus
  checks. It checks that each engine will fit rebuilds exactly peakfq's `siteQT` rows,
  both engines in `compare_engines`, so the comparison stays like for like. Code 4/8
  peaks are fitted as interval peaks (see the behaviour change below); a record neither
  engine can express raises `UnsupportedSpecError` naming the years (`run_ffa` returns it
  under `error`), and so does the CLI, as a clean error. Codes peakfq acts on cannot be
  combined with caller-supplied historical peaks or perception thresholds; that raises a
  `ValueError`. `run_ffa` reports what it applied in
  `parameters["peak_codes_applied"]`. A record with no code peakfq acts on is fitted
  exactly as without `peak_codes`.
- **Western Oregon peak-flow regression equations** (`flowfreq/data/regression/OR.json`,
  status `partial`, #38): 21 equations, Regions 1, 2A and 2B at the report's 7 recurrence
  intervals, from USGS SIR 2005-5116 (Cooper, 2005) Tables 10-12 and 15. Double-entered
  against the PDF text and reproducing the report's worked examples and its Appendix D
  regression estimates; Region 1 matches live NSS (GC729). No covariance is published, and
  the 2A/2B elevation transition zone (eq. 8) is not modelled by the schema.
- **Montana peak-flow regression equations** (`flowfreq/data/regression/MT.json`, status
  `verified`, #40): 80 basin-characteristics equations, all 8 hydrologic regions at all
  10 AEPs, from USGS SIR 2015-5019-F ver. 1.1 Table 1-4, Table 3 and Table 1-5
  (covariance). Double-entered against the workbook and PDF text, reproducing the report's
  worked examples and every region's MVP, and matching live NSS at its
  three-significant-figure output for every region and AEP. The Northwest region was fit by
  WLS. The channel-width equations (SIR 2020-5142) are a separate method and out of scope.
- **Washington peak-flow regression equations** (`flowfreq/data/regression/WA.json`, status
  `partial`, #37): 32 equations, regions 1-4 at all 8 AEPs, from USGS SIR 2016-5118 ver. 1.2
  Table 6 and Table 7, with Regions 1-2 covariance at full precision from the report's Flood
  Q Tools workbook. Double-entered against the PDF text, reproducing the report's worked
  example and its Table 8 regression estimates, and matching live NSS at its
  three-significant-figure output for every region and AEP. Region 4 carries no covariance
  because Table 7's Region 4 matrix is inconsistent with the equation's raw-P basis.
- **`flowfreq.donor_similarity`: screen and rank donors on basin similarity, not drainage
  area alone** (#13). Opt-in; no existing number changes and `flowfreq.transpose`'s area
  screen is untouched.
  - `screen_donors`: the area-ratio screen (`DEFAULT_AREA_RATIO_RANGE` by default) plus an
    optional per-predictor ratio band (e.g. `PRECPRIS10`, `CANOPY_PCT`), reporting each
    donor's ratios, a combined `pass`/`fail`/`excluded` status and the criterion that failed.
    No predictor thresholds are shipped; they are local, like the area band.
  - `rank_donors_by_similarity`: region-of-influence distance in standardized
    basin-characteristic space (Burn, 1990; log10 drainage area as in Tasker and others,
    1996), equal weights unless supplied, with per-attribute standardized differences.
  - `similarity_donor_chooser`: plugs the ranking into `qppq.loocv_qppq`'s `donor_chooser`.
  - Missing, non-numeric or unit-mismatched attributes exclude a donor with the reason stated,
    or raise for the target. Nothing is imputed.
- **`flowfreq.psf_convert`: a PeakFQ `.psf` station converted into a Bulletin 17C analysis**
  (#31, the converter half). `station_rows` builds the station's EMA rows exactly as peakfq
  8.1.0's `siteQT` does: codes, `Peak`/`Interval` lines, perception thresholds in file order,
  gap years, and the no-information rule. `convert_station`/`convert_psf` then map the
  settings the way `main.R` does. The skew option keeps peakfq's `r_G_mse` sign encoding
  (weighted `SkewSE**2`, generalized `-SkewSE**2`, station-only sentinel). `LOType`
  MGBT/FIXED/NONE keeps the `gbthrsh0` encoding, along with `WeightOpt`, `ConfInterval`,
  `EXTENDED` AEPs and `O EMA`. Output-only options are logged as ignored.
  `StationInputs.bulletin17c_kwargs(engine)` gives `Bulletin17C` arguments only after
  rebuilding that engine's rows from them and checking the rows equal `siteQT`'s. When
  they don't, it raises `UnsupportedSpecError` and names the years.
  `StationInputs.fortran_reference()` runs any station through `emafitpr` directly.
  Validated on the vendored WY/MT file (24 stations):
  - BegYear/EndYear/HistPeaks/GagedPeaks match peakfq for all 24.
  - Powder River's and Cains Coulee's `emafitpr` rows equal the committed goldens' inputs.
  - Powder River refits to the golden within 1e-6.
  - The `Bulletin17C` Fortran route is bit-identical to a direct `siteQT` call on 23 of 24.
- `flowfreq.watstore`: a reader for legacy WATSTORE (`I ASCI`) peak files, following
  `readWATSTORE`. It returns the standard peak-frame columns plus `site_no`.
- `flowfreq.peak_codes.peak_frame_intervals` applies the `siteQT` code rules to a peak frame,
  and `count_acted_on_codes` counts the codes that change a peak's treatment. `analyze_gage`
  gains `apply_peak_codes` (via `psf_convert.convert_peak_frame`). It was opt-in at first
  and is now on by default; see Changed. With it off, `analyze_gage` logs which
  treatment-changing codes it is ignoring. (#30)
- `PsfFile.peak_file`, and `O Plot Style`/`O Plot Position` are now read as separate
  options (both were stored under one `Plot` key, so the second overwrote the first).
- **Wave 1 regional skew values** in `flowfreq/data/regional_skew.csv` (#34, #37-#40).
  Each value was transcribed from its primary source and cross-checked against a second
  report. WA, OR and ID are `verified` for the Pacific Northwest B-GLS CONSTANT model
  (A.G. Veilleux): G = -0.07, MSE = 0.18 (SE 0.4243), effective record length 41 years.
  Sources: SIR 2016-5083 app. B, Table B2 p. 53, and SIR 2016-5118 app. A, Table A2 p. 66.
  Two rows stay `pending`, with the reason in their notes:
  - Idaho's Snake River Plain gets its own row. SIR 2016-5083 p. 52 says the PNW model is
    not valid there.
  - MT: SIR 2025-5019 pp. 9-10 says no B-GLS study covers the state. USGS Montana practice
    uses the spatially varying B17B Plate I map, which this table never returns.
- **Idaho peak-flow regression equations** (`flowfreq/data/regression/ID.json`, status
  `verified`, #39): 66 equations, all 6 regions (1_2, 3, 4, 5, 6_8 and 7) at all 11 AEPs,
  from USGS SIR 2016-5083 ver. 1.1 Table 4, Table 5 and Table A5 (covariance),
  double-entered against the PDF text and matching live NSS at its
  three-significant-figure output for every region and AEP. Region 4's
  `(F/100 + 1)^b` and region 7's `(Emin/1,000)^b` terms are stored as published with
  `Variable.scale`/`offset`, so every covariance matrix is Table A5's, unrebased.
  `partial`, #39): 55 equations, regions 1_2, 3, 5, 6_8 and 7 at all 11 AEPs, from USGS
  SIR 2016-5083 ver. 1.1 Table 4, Table 5 and Table A5 (covariance), double-entered
  against the PDF text and matching live NSS at its three-significant-figure output for
  every region and AEP. Region 4 is left out because its `(F/100 + 1)^b` term has no
  schema transform yet.
- **`tools/snapshot_nss.py` and `flowfreq.regression.nss`** (#35). NSS templates carry no
  equations, and neither `apiconfig` nor `RegressionRegions` exposes them. The tool therefore
  fills each region's parameters with in-range midpoints, calls `Scenarios/Estimate`, and
  harvests each equation string, `sep` (stored verbatim as `nss_sep`, never as `sep_log`),
  ASEp, limits and citation into `data/nss_snapshots/<STATE>_<date>.json`. A re-run prints a
  diff against the previous snapshot. A region that Estimate will not answer, even after
  retrying its unbounded gating parameters, is recorded as `unresolved` with the reason.
  `parse_equation` rewrites an NSS string exactly into `RegressionEquation` form: the
  `log10`, `log10_plus1` and `10^(c*X)` identity terms, with scales folded into the
  intercept. An affine base in one variable, such as `(X+0.01)^b`, `(X-20)^b` or
  `(X/100+1)^b`, becomes `log10` with `Variable.scale`/`offset`, stored as written. It
  refuses anything else, such as `max(0, E-1)` or a base in two variables, rather than
  approximating it. `statistic_code_to_aep` maps `PK66_7AEP` to 0.667. The
  initial snapshot covers WA, ID, MT and OR peak flow: 437 equations, 420 parsed, and every
  parsed equation reproduces NSS within NSS's own 3-significant-figure rounding. Oregon
  regions 2A and 2B are unresolved.
- **Water Data OGC API backend for instantaneous values** (`flowfreq.waterdata`, #29).
  `USGSgage.download_instantaneous_flow` / `download_instantaneous_stage` take a new
  `backend=` keyword; `"waterdata-ogc"` reads 00060/00065 from
  `api.waterdata.usgs.gov/ogcapi/v1/collections/continuous` and returns the same frame as
  the legacy path (UTC index, value column, `datetime_local`, `tz_cd`,
  `qualification_code`). The default stays `"nwis-legacy"`, whose behaviour is unchanged.
  A site with several series for the parameter raises `AmbiguousTimeSeriesError` listing
  them, and `ts_id=` takes the 32-hex `time_series_id`; series are never merged, and
  conflicting duplicate timestamps within one series raise. Local time is derived from the
  monitoring location's time-zone fields (IANA zone with DST, fixed offset without). Windows
  are local calendar days, chunked (`chunk_years` at most 3 under the API's 1100-day cap),
  paged, half-open so no boundary instant is counted twice, and default to the series'
  period of record from `time-series-metadata`. `Approved`/`Provisional`/`ESTIMATED` map to
  `A`/`P`/`e`; other qualifier tokens such as `ICE` are kept verbatim. Tests run offline
  against trimmed live captures from 2026-09-25 (`tests/fixtures/waterdata_ogc/`, regenerated
  by `tools/capture_waterdata_fixtures.py`).
- **`waterdata-ogc` peak backend implemented** (`flowfreq.peak_sources.WaterDataApiBackend`),
  built against the live Water Data OGC API `peaks` collection, which was verified on
  2026-09-25. It adds the `USGS-` prefix to the site ID, filters to `parameter_code=00060` so
  gage-height rows do not duplicate water years, and follows `rel=next` paging. It takes
  `water_year` from the API's own field. `qualifiers_to_codes` translates qualifier tokens
  (`HISTORIC`, `LESSTHAN`, …) into the comma-separated NWIS code string that
  `flowfreq.peak_codes` expects, and drops date-precision and gage-height flags. Unknown tokens
  are logged at warning level and are never split into characters. An empty result raises.
  Big Sandy (03606500) and Orestimba (11274500) match their fixtures live. `nwis-legacy`
  remains the default until the parity test passes. (#29)
- **Roadmap scaffolding for Phase A (data foundation) and Wave 1 (Columbia River basin)**,
  per `docs/MASTER_ROADMAP.md`. Types, loaders, validation and tests only: no endpoint was
  live-verified and no published coefficient or skew value was transcribed.
  - `flowfreq.peak_codes`: NWIS peak qualification codes, turned into EMA intervals using
    peakfq 8.1.0's `siteQT` rules (codes 4, 8, 3/O, and 6/C), plus a regulation classifier
    based only on peak codes. It deliberately has no "reference" class. (#30, #32)
  - `flowfreq.psf`: a PeakFQ `.psf` specification reader, checked against the vendored WY/MT
    file and peakfq's own `RegSkew`/`RegMSEG` output. (#31)
  - `flowfreq.peak_sources`: a pluggable peak-data backend. `nwis-legacy` wraps
    `USGSgage`. `waterdata-ogc` raises until it is live-verified. (#29)
  - `flowfreq.catalog` and `tools/build_gage_catalog.py`: the gage catalog schema, a
    loader, and a build tool that needs network access. (#33)
  - `flowfreq.regional_skew` and `flowfreq/data/regional_skew.csv`: a regional skew lookup
    that never returns a `pending` row. Wave 1 rows are pending. (#34)
  - `flowfreq.regression`: the regression-equation schema, an offline evaluator with range
    checks and prediction intervals, and multi-region weighting. It includes the table of all
    56 jurisdictions and their waves, and per-state JSON libraries (Wave 1 files are pending,
    with no equations). (#35)
  - `flowfreq.future_flow`: `ChangeFactorSet`, `apply_change_factors`, and precedence of
    state sets over the national set. It ships no factor values. (#36)
  - `tools/gen_regression_coverage.py` generates `docs/REGRESSION_COVERAGE.md`. A test fails
    if the committed report is stale.
  - `docs/FUTURE_FLOW_GUIDANCE.md`, and a state-rollout issue template.
- **`flowfreq.subdaily`** -- a new module for instantaneous-series metrics, per
  `docs/SUBDAILY_METRICS_DESIGN.md`. Two families of metric plus the circular
  statistics they need:
  - `daily_extreme_timing()` -- hour of the daily maximum *and* minimum, per local
    calendar day, as a fractional local hour. The pair is what separates a snowmelt
    signal (morning minimum, late-afternoon peak) from an operations-driven one;
    either half alone is ambiguous. A flat day reports NaN rather than a fabricated
    midnight peak, and ties report their count rather than silently returning the
    first of several.
  - `circular_hour_statistics()` and `extreme_timing_summary()` -- pooled timing as
    **circular** statistics. An hour-of-day is an angle, not a point on a line: the
    arithmetic mean of hours 23.5 and 0.5 is noon, the one time such a site never
    peaks, and the error is worst for the sites whose timing is most consistent.
    Reports a mean hour beside the concentration `r` and a Rayleigh p-value, so a
    meaningless mean direction announces itself.
  - `ramping_rates()` and `ramping_rate_summary()` -- rate of change between
    consecutive observations, per day, as up-ramp, down-ramp and mean absolute rate
    in **cfs/hr, %/hr and ft/hr**, plus the standard hydropeaking reversal count and
    exceedance counts against a stated licence limit. Down-ramp is signed and never
    positive; `dt` is measured on the UTC axis, never on local wall-clock time (which
    runs backwards across a fall-back transition and turns a modest ramp into a large
    one of the wrong sign); an interval longer than `max_gap_hours` is counted as a
    gap rather than averaged in as a gentle ramp.
  - **Percent-per-hour on a stage series raises.** Gage height is measured from an
    arbitrary local datum, so a "5% rise in stage" has no physical referent while
    looking exactly like a regulatory ramping rate. Same stance as `transpose`'s
    `_require_kind`: refuse rather than return the plausible wrong number.
- **`USGSgage.download_instantaneous_stage()`** -- NWIS parameter 00065 (gage height),
  which is the series most FERC and HCP ramping-rate conditions are written against.
  Shares the whole retrieval path with `download_instantaneous_flow` (chunking, UTC
  axis, tz-abbreviation mapping, multi-sensor `ts_id` disambiguation), now
  parameterized over `IV_PARAMETERS` rather than duplicated. Cached on a separate
  `instantaneous_stage` property so a stage download cannot land where a caller
  expects `flow_cfs`.
- **`Variable.scale` and `Variable.offset`** in the regression-equation schema
  (`flowfreq.regression`). The value entering an equation is now
  `T(scale * x + offset)`, so published terms such as `(FOREST/100 + 1)^b`,
  `(ELEV/1000)^b` and `(GUTTER + 0.1)^b` are stored exactly as printed, with the
  published covariance matrix unchanged. Both fields are optional (defaults 1 and 0),
  so every existing file loads and evaluates identically and `schema_version` stays 1.
  `log10_plus1` remains as an alias for `log10` with offset 1. `minimum`/`maximum`
  still apply to the raw value in published units. A transform argument outside its
  domain (`<= 0` for `log10`) raises a `ValueError` naming the variable, even with
  `allow_extrapolation=True`. `Variable.to_dict()` writes the JSON form and omits
  the new fields at their defaults.

### Changed
- **Behaviour change: peak codes 4 and 8 are fitted, not refused.** `peak_code_kwargs`
  and so `run_ffa`, `compare_engines`, `analyze_gage` and `flowfreq compare` used to raise
  `UnsupportedSpecError` for a less-than (code 4) or greater-than (code 8) peak. They now
  pass it to both engines as an interval peak, as peakfq fits it. A code 7 peak that is
  also code 4 or 8 is a historic interval, which `Bulletin17C` cannot express, and still
  raises, naming the year. USGS 01362100 (HU02), station skew, whose WY1985 peak is
  "< 475 cfs": it used to raise. With `apply_peak_codes=False` it fits the value as exact,
  with a 1% AEP flow of 3,154 cfs and station skew 0.414. It now fits the interval: 3,139 cfs
  and 0.367, matching live `emafitpr` to 1e-5% (`compare_engines` passes).
- **Washington Region 4 covariance: investigated, still not stored** (`WA.json` notes,
  `tests/test_regression_washington.py::TestRegion4CovarianceBasis`, #37). SIR 2016-5118's
  Table 7 Region 4 matrix fits Table 6's Sp only if P is read as P/10. The report does not
  document P/10 anywhere: not in the text, the Flood Q Tools workbook's formulas or its VBA.
  Its own computations use raw P, both the workbook and the WIE weighted estimates in Table 8.
  Inverted gage by gage, Table 8 implies a regression variance whose median ratio to
  MEV + x'Ux is 0.985 with raw P and 4.0 with P/10, over 96 Region 4 gages. So neither basis
  is consistent with the whole report. Region 4 intervals still fall back to `sep_log`, and
  WA stays `partial`.
- **Behaviour change: `analyze_gage` now applies NWIS peak qualification codes by default,
  and its results change for any gage whose peaks carry them** (#30). `apply_peak_codes`
  now defaults to `True` (it was an opt-in `False`). Codes are applied as peakfq 8.1.0's
  `siteQT` applies them (`vendor/peakfqr/R/readInputs.R`), with PeakFQ's default
  perception threshold for a new site. Code 7 peaks are historic. Codes 3 and O (dam
  failure, opportunistic) remove the peak, and so do 6 and C (regulated, urbanized), as
  `siteQT` does unless `Urb/Reg` is `Yes`. In each case the year becomes missing data.
  Codes 4 and 8 make the peak a less-than or greater-than interval, fitted as
  `Bulletin17C`'s `interval_peaks` (see the entry above) instead of as an exact value. A coded
  record also needs `method="ema"` and no `historical_peaks`; either otherwise raises a
  `ValueError`. A gage with none of these codes fits exactly as before (tested
  bit-for-bit). **Pass `apply_peak_codes=False` for the old results.** Before/after on
  real coded records from the vendored WATSTORE files, station skew:
  - USGS 01426500, West Branch Delaware River at Hale Eddy, NY (HU02). 50 of 102 peaks
    carry code 6 and one carries code 7. Peaks fitted went from 102 to 52, and the 1% AEP
    flow from 36,336 to 38,772 cfs (+6.7%). Station skew went from -0.564 to 0.130.
  - USGS 06324500, Powder River at Moorhead, MT (WY/MT). One code 7 peak, now historic.
    Station skew went from 0.258 to 0.653, and the 1% AEP flow from 39,228 to 42,728 cfs
    (+8.9%).
  - USGS 01362100 (HU02) has one code 4 peak (WY1985). The 1% AEP flow went from 3,154
    to 3,139 cfs, and station skew from 0.414 to 0.367.
- **Montana regional skew stays `pending`, with corrected notes.** The PNW B-GLS study *does*
  cover western Montana (the Columbia River basin; SIR 2016-5118 pp. 1, 23; its 23 MT gages are
  all in HUC 1701), but USGS Montana deliberately keeps the Bulletin 17B map statewide (SIR
  2018-5046 pp. 20-21, SE 0.64; SIR 2025-5019 pp. 9-10, SE 0.55), so no table value is adopted.
- **NSS snapshots refreshed** (`data/nss_snapshots/*_2026-09-27.json`). With the scale/offset
  parser every peak-flow equation for WA, ID, MT and OR now parses (ID 66/66, OR 19/19; 11 and 6
  were refused before). NSS's equation strings themselves are unchanged. OR regions 2A/2B still
  do not resolve through NSS.
- **`peak_sources.DEFAULT_BACKEND` is now `waterdata-ogc`** (the USGS Water Data OGC API),
  replacing `nwis-legacy`, which USGS is retiring. `get_backend()` with no name returns the new
  backend; `get_backend("nwis-legacy")` still works. Switched because the #29 parity test
  (`tests/test_peak_backend_parity.py`) passed live on 03606500, 11274500 and 01638500: same
  water years, flows and discharge codes. One visible difference: `peak_date` is the API's UTC
  date when the time of day is known, so an evening peak can read one day later than legacy's
  local date. Water years are unaffected. `USGSgage.download_peak_flow` now follows it; see
  below.
- **Behaviour change: `USGSgage.download_peak_flow` now reads the Water Data OGC API by
  default** (#29). This changes the data source for every caller: `analyze_gage`,
  `fetch_nwis_peaks`, `fetch_nwis_batch`, the examples, and anything downstream. It gains
  `backend: str = peak_sources.DEFAULT_BACKEND`, and `backend="nwis-legacy"` gives the old
  RDB path unchanged. `fetch_nwis_peaks` and `fetch_nwis_batch` gain the same `backend`
  argument and keep their return types. The frame has the same columns either way
  (`water_year`, `peak_date`, `peak_flow_cfs`, `qualification_code`). The live parity
  test on 03606500, 11274500 and 01638500 found the same water years, flows and discharge
  codes on both. Three visible differences:
  - `peak_date` is a UTC date on the new backend when the time of day is known, so an
    evening peak can read one day later than the legacy local date. **Water years are
    unaffected.**
  - Legacy's date-precision codes `Bd`/`Bm` do not appear in `qualification_code`. The
    placeholder date carries that information on both backends.
  - `site_name` and `drainage_area` come from the OGC `monitoring-locations` record, one
    extra request, instead of the RDB header. The name is therefore upper-case
    (`BIG SANDY RIVER AT BRUCETON, TN`). If that request fails, the peaks are still
    returned, the two attributes are left as they were, and a warning is logged.

  The RDB fetch and parse moved to `usgs._download_peak_flow_rdb`, which both
  `download_peak_flow(backend="nwis-legacy")` and `peak_sources.LegacyNwisBackend` call.
  The backend no longer calls `download_peak_flow`, which now routes through it and would
  recurse.
- **Breaking: no silent regional skew.** `run_ffa`, `compare_engines` and `flowfreq compare`
  used to fall back to a regional skew of -0.302 (SE 0.55) whenever none was given. They now
  raise `ValueError` (the CLI raises a usage error) unless the caller makes exactly one choice:
  - `regional_skew` plus `regional_skew_se`, from a published study;
  - `station_skew_only=True` (`--station-skew`) for the at-site skew alone; or
  - `use_default_skew=True` (`--default-skew`) to accept -0.302 explicitly, which logs a
    warning.

  Why: Bulletin 17C (p. 31) gives no national default, and says the 17B plate 1 estimates
  "are not recommended for use in flood frequency studies". No publication giving -0.302 has
  been found; 0.302 is 0.55², plate 1's MSE. peakfq 8.1.0 likewise stops with an error when a
  weighted skew has no `GenSkew`/`SkewSE`.
  - The new `resolve_regional_skew()` implements the rule. `run_ffa` now records the choice
    under `parameters["regional_skew_source"]` (`user`, `default` or `station`).
  - `regional_skew_se` has no default either, because 0.55 was plate 1's SE.
  - **Migration:** add `use_default_skew=True` to reproduce old results exactly. Better, pass
    a published value; `flowfreq.regional_skew.regional_skew_for` covers the states that have
    one.
  - `Bulletin17C` itself is unchanged; it never defaulted, and `regional_skew=None` has always
    meant station skew there.
- **`diel_variation` and `diel_variation_summary` moved** from `flowfreq.regime` to
  `flowfreq.subdaily`, alongside the other instantaneous-series metrics they share
  their local-day and completeness conventions with. **No import path changed** --
  both are re-exported from `flowfreq.regime` and from the package top level, and
  `tests/test_regime.py` was deliberately left importing them from `regime` as the
  back-compatibility check. The move is to get them type-checked: `pyproject.toml`'s
  mypy override list exempts `flowfreq.regime` as pre-existing debt and states that
  nothing new is added to it, so a new module is the only place new public functions
  are checked at all.

### Fixed
- **EMA confidence bounds at near-zero skew now match peakfq.** When |weighted skew| <=
  skewmin (0.06324555), `emafit.f` section 4.2 computes the bounds with `var_emab` at -skewmin
  and +skewmin and interpolates them linearly in skew; the native engine evaluated `var_emab`
  at the skew itself. Bounds on such records were 0.77-0.96% off live `emafitpr`; they now
  agree to ~0.002%. Quantiles are unaffected (they still use the actual skew). **Results
  change** only for the confidence limits of fits whose weighted skew is within +/-0.0632.
- **`regional_skew_for` returned a verified skew where its study says it is invalid.** With no
  `skew_region`, it considered only *verified* rows, so `regional_skew_for("ID")` returned the
  Pacific Northwest value (-0.07) even though Idaho's Snake River Plain row is pending and SIR
  2016-5083 p. 52 says that value does not apply there. It now raises whenever a state has more
  than one skew-region row of any status, listing them; name the region. Found while
  researching Montana's options.
- **Native EMA: zero-flow years now get a row, and low-outlier censoring matches `gbtest`.**
  Three fixes, found by running all 24 WY/MT `.psf` stations against live `emafitpr`:
  - **Zero-flow rows.** `siteQT` records a zero year exactly at `Qmin` (1e-20), and `gbtest`
    then censors it below the MGBT cutoff like any low outlier. The native engine counted zeros
    in MGBT but gave them no row. It now does, as peakfq does.
  - **`gbtmin` lower bound.** Intervals censored below the low-outlier cutoff now run from
    `gbtest`'s `gbtmin` (1e-6 cfs, `emafit.f:946`), not from 0. With a strongly negative skew
    the P3 lower tail below 1e-6 carries real mass: WY/MT 06329570 was 4.6% off without it.
    Gap years not censored by `gbtest` start at `siteQT`'s `Qmin`.
  - **Exact MGBT cutoff.** The cutoff was returned as `10**log10(flow)`, which is not exact
    (`10**log10(5.0) == 5.000000000000001`), so a peak sitting exactly on the cutoff was censored
    too; `gbtest` keeps it. 06328900 was 75% off and 06326960 54%.

  **Results change** for records with zero flows, and for any record whose MGBT cutoff equals
  an observed peak. On the WY/MT file, every station but 06328100 now runs natively (12 of
  them have zeros and were refused before); all match live `emafitpr` to within 2e-4 in
  weighted skew and 0.05% in quantiles, most to about 1e-6 and 0.001%. The existing parity
  sites (Big Sandy, Powder River, Cains Coulee, 12363000) are unchanged. `psf_convert` no
  longer refuses zero-flow stations on the native engine.
- **Native EMA: at-site skew MSE now follows peakfq's B17B switch.** `emafit.f:707-711` uses
  the plain Bulletin 17B `mseg(n, G)` over the whole record (uncapped), not ADJE's
  censoring-adjusted MSE, whenever MGBT computes the low-outlier threshold and finds low
  outliers, and keeps that choice for the confidence bounds. The native engine always used
  ADJE. It now switches the same way (`ExpectedMomentsAlgorithm._at_site_option`); a
  user-supplied threshold keeps ADJE, as peakfq's FIXED option does.
  **Results change** for sites where MGBT finds low outliers and a regional skew is weighted
  in: the weighted skew, quantiles and confidence bounds move to peakfq's values.

  | Site | Weighted skew vs peakfq, before -> after | Worst quantile error, before -> after |
  |---|---|---|
  | Cains Coulee 06327450 (11 PILFs) | 0.058 -> 6e-6 | 9.06% -> 0.0012% (Q100: 2.06% -> 0.00013%) |
  | 06324500.00 / .01 (17 PILFs) | off -> within 3e-6 | -- |

  Big Sandy, Powder River and 12363000 (no MGBT low outliers) are unchanged. This resolves the
  long-standing Cains Coulee `skew_weighted` xfail and the three that followed from it; the
  "unexplained ~3x `as_G_mse` discrepancy" it was attributed to is this switch (a standalone
  `mseg_all` call runs ADJE). CLAUDE.md's Validation Status is corrected.
- **`USGSgage.download_peak_flow` silently dropped peaks with an unknown day or
  month.** NWIS writes these as `00` (`1897-03-00`), which `pd.to_datetime`
  coerced to NaT, so the row was lost. Those rows are typically the historic
  peaks, which a B17C analysis relies on most. Partial dates now follow peakfq
  8.1.0's reader: an unknown month becomes January, which keeps the water year
  equal to the calendar year, and an unknown day becomes the 1st. **This changes
  results**: sites with partial-date peaks now return more peaks than before.
- **`download_peak_flow` read an all-numeric `peak_cd` column as float**, so
  code `7` came back as `"7.0"`. Code columns are now read as strings.
- **The native EMA ignored perception thresholds that were not entirely before the
  systematic record.** `ExpectedMomentsAlgorithm` honoured only threshold periods ending
  before the first systematic year, and merged several of those into one period at the
  smallest threshold. A period over a gap inside the record was dropped, so those years were
  treated as having no information. It now applies every period to the years it covers, in
  order with the later period winning, as peakfq 8.1.0's `siteQT` does
  (`vendor/peakfqr/R/readInputs.R`). A year with no peak inside a nonzero-threshold period is
  censored below that threshold. An observed peak carries its year's threshold. Two
  `emafit.f` `gbtest` rules that only matter once such rows exist now apply too. The
  low-outlier cutoff applies to every row, not only systematic peaks (lines 1062-1075). A
  censored year whose threshold is no larger than the smallest peak enters MGBT as a
  systematic observation (lines 966-978). `EMAParameters` is unchanged. Its single
  historical period is still reported, but when it was summarised from `perception_thresholds`
  it no longer drives the fit. **This changes results** for any input with a threshold period
  that overlaps or lies inside the record, or with more than one historical period. Big
  Sandy, 12363000, Powder River and Cains Coulee are bit-identical, including confidence
  limits. On the WY/MT stations with in-record thresholds, native against live `emafitpr` on
  the same inputs:

  | Station | Rows (native / Fortran) | Weighted skew, before → after (Fortran) | Q(1% AEP) cfs, before → after (Fortran) |
  |---|---|---|---|
  | 06185500.10 | 74 → 81 / 81 | 1.0372 → 1.0195 (1.0195) | 83,919 → 82,918 (82,607) |
  | 06324500.00 | 143 → 145 / 145 | 0.3575 → 0.3553 (0.4894) | 38,362 → 38,209 (39,877) |
  | 06324500.01 | 145 → 145 / 145 | 0.2485 → 0.2485 (0.3100) | 41,353 → 41,353 (42,290) |
  | 06324710.00 | 17 → 47 / 47 | 0.1943 → 0.1210 (0.1210) | 33,668 → 27,938 (27,934) |
  | 06325500.00 | 25 → 32 / 32 | -0.1897 → -0.2166 (-0.2166) | 4,087 → 3,923 (3,922) |
  | 06327700.00 | 11 → 50 / 50 | 0.2507 → -0.0117 (-0.0117) | 14,256 → 7,849 (7,849) |

  Mean, standard deviation and both skews now agree with `emafitpr` to within 3e-6 on four
  of the six stations. The remaining quantile gap is in the quantile function, not the
  fit. The 06324500 pair still miss on the weighted skew because `emafitb` switches to the
  B17B skew MSE when MGBT finds low outliers (`emafit.f` lines 706-710), which the native
  engine does not do yet. That is a separate defect, marked `xfail(strict=True)` in
  `tests/fortran_parity/test_live_wymt_perception_thresholds.py`.
- **LP3 quantiles used the Wilson-Hilferty approximation instead of the exact Pearson III
  inverse.** `flowfreq.core.kfactor` computed the frequency factor K with Wilson-Hilferty at
  every skew. peakfq 8.1.0 computes its quantiles with `emafit.f`'s `qP3` (line 3266). That
  inverts the incomplete gamma function exactly and uses Wilson-Hilferty only for
  |skew| < 0.001, where the two agree. The approximation's error grows with |skew| and
  return period, so native quantiles drifted from peakfq's even where the fitted moments were
  identical. `kfactor` now calls `flowfreq._p3_moments.q_p3`, the existing port of `qP3`
  already checked against the Fortran. **This changes results**: every quantile, and every K
  factor, from `ExpectedMomentsAlgorithm`, `MethodOfMoments`, `Bulletin17C`, the frequency
  plots and anything else built on `kfactor`/`kfactor_array`. The change grows with |skew|
  and with smaller AEP. For example, at skew 0.87 and AEP 0.002 the flow is 1.3% lower. EMA
  confidence bounds are unchanged; they already came from `qP3` inside `var_emab`, so the
  table's central `flow_cfs` now matches the quantile those bounds were built around.
  Largest quantile error against peakfq 8.1.0 over each site's AEPs (0.995 to 0.002):

  | Site | Skew used | Worst error, before → after | Q(0.2% AEP) cfs, before → after (peakfq) |
  |---|---|---|---|
  | Big Sandy 03606500 | -0.156 | 0.056% → 0.0002% | 31,653 → 31,636 (31,636) |
  | 12363000 | 0.286 | 0.106% → 1.4e-6% | 154,279 → 154,116 (154,116) |
  | Powder River 06326500 | -0.184 | 0.100% → 2.7e-7% | 62,145 → 62,083 (62,083) |
  | Cains Coulee 06327450 | -0.662 | 9.74% → 9.06% | 2,853 → 2,822 (2,928) |
  | 06185500.11 (live `emafitpr`) | 0.871 | 1.35% → 3e-7% | 160,844 → 158,706 (158,706) |
  | 06329200.00 (live `emafitpr`) | -0.445 | 0.96% → 1e-5% | 10,358 → 10,260 (10,260) |

  The residual Big Sandy error is the moments' own 2e-6 gap, not the quantile function. On
  06329200.00 the 1e-5% (4e-8 in log10, at AEP 0.995) is the Fortran's own gamma inverse:
  `q_p3` and `emafit.f`'s `qp3sub` differ by exactly that on identical moments.
  Cains Coulee's error is its known weighted-skew gap, which Wilson-Hilferty had been partly
  hiding. Its Q100 error moves from 1.53% to 2.06%, so the recorded "< 2%" bound becomes a
  new `xfail(strict=True)` (`test_q100_error_under_two_percent`) with that reason, not a
  wider tolerance.
- `peak_codes.parse_codes` read the date-precision codes `Bd`/`Bm` one character at a
  time, so the legacy NWIS value `"7,Bd"` (Big Sandy 03606500, WY1897) parsed as
  {7, B, D}, and `"Bm"` (Orestimba 11274500, WY1947) as {B, M} with an "unrecognised code
  M" warning. They are now whole codes, and neither changes a peak's EMA interval. A
  float-formatted code (`"7.0"`, from a code column pandas inferred as float) is read as
  code 7 rather than {7, 0}. No numeric result changes: D and M were never acted on.

## [0.8.0]

### Added
- **`flowfreq.streamstats`** (Phase 1) -- USGS StreamStats watershed delineation and
  basin-characteristics retrieval for a pour point: `pourpoint` snap, `ss-delineate`
  `delineate/sshydro`, `ss-hydro`, per `docs/STREAMSTATS_MODULE_DESIGN.md`. Validates
  every response against what it's supposed to contain rather than trusting a 200 (an
  unsnappable point returns HTTP 200 with a `WarningMsg` string rather than an error);
  typed/indexable characteristics with provenance; an offline-capable cache; a batch
  entry point that returns results and failures side by side rather than aborting on
  one bad point. Confirmed against the live service, reproducing the design doc's
  published values exactly. Flow-statistics regression estimation (NSS) is deliberately
  out of scope for this phase, and so is the watershed polygon itself --
  `WatershedCharacteristics.polygon_geojson` is always `None`; no call in the verified
  protocol returns it, and getting it is an open question for later.
- **`flowfreq.streamstats`** (Phase 2) -- NSS (National Streamflow Statistics)
  flow-statistic estimation from real basin characteristics, per
  `docs/STREAMSTATS_NSS_ADDENDUM.md`: `list_statistic_groups()`,
  `estimate_flow_statistics()`, `batch_estimate_flow_statistics()`. Every estimate
  carries NSS's own regression-equation string and a resolved citation
  (title/author/DOI). Validates every parameter against the region's own valid range
  *before* submission -- confirmed live that NSS returns a plausible, silently-wrong
  extrapolated value for an out-of-range input with no warning at all. Region
  selection across NSS's several regressionRegions per state is not automatic (no
  available call filters by location without a watershed polygon, which Phase 1 does
  not produce) -- every geographically-plausible region is returned, unlabelled as to
  which is geographically correct; picking it is the caller's responsibility.

### Fixed
- **`USGSgage.download_daily_flow`**: the timeout was hardcoded at 30s even after an
  earlier fix made a full period-of-record request (tens of thousands of rows for a
  long-running site) the default -- now configurable, default 60s. The default end date
  used local wall-clock time rather than UTC, so a host clock behind UTC could silently
  request a narrower range than intended; now computed in UTC. `start_date`/`end_date`
  are now validated (parseable, `start_date` not after `end_date`) before any request is
  sent, rather than reaching NWIS unvalidated.

## [0.7.0]

### Added
- **`flowfreq.transpose`** -- moving a computed statistic from a gaged donor basin to a
  nearby ungaged target by drainage-area ratio, `Q_t(p) = Q_d(p) * (A_t/A_d)**b(p)`, with
  `b(p)` from the applicable published regression rather than assumed to be 1. Three
  functions, deliberately separate: `transpose_frequency` (floods),
  `transpose_duration` (flow-duration statistics) and `transpose_low_flow`.

  The failure mode this is built around is silent: a wrong exponent does not raise, it
  returns a plausible, monotone, right-order-of-magnitude discharge that is wrong by
  10-30%. So `RegressionExponents` will not construct without a citation, every quantile
  records whether its exponent was published, interpolated or extrapolated, and
  `TransposedResults` deliberately carries no LP3 moments -- no distribution was fitted at
  the target, and reporting the donor's would invent a fit nobody performed.

  `probability_kind` ("aep" / "exceedance" / "non_exceedance") makes the category error
  unreachable rather than merely documented: a flood regression's exponent describes flood
  response and says nothing about 7Q10, so handing one to `transpose_low_flow` raises.
  Separate functions were not enough on their own, because the *arguments* were still
  interchangeable.

  Transposed curves are checked for monotonicity in both directions and raise if they
  invert. That was a real defect found during development: with a groundwater-dominated
  donor (flat dry end) and an exponent set falling toward the dry end -- the combination
  the duration literature actually describes -- `transpose_duration` could return
  `Q99 > Q95` at area ratios inside the supported band.

- **`flowfreq.qppq`** -- QPPQ daily-series transfer through two flow-duration curves, with
  an invertible empirical `FlowDurationCurve`, seasonal curve construction, donor ranking,
  goodness-of-fit and a leave-one-out harness.

  Includes a measured result that contradicts the obvious fix. QPPQ assumes donor and
  target sit at the same position in their own curves on the same day; in a snowmelt basin
  a higher target melts later, breaking that systematically. Grouping the curves by season
  is the intuitive remedy and *makes it worse*: on a 25-day imposed offset, log-NSE was
  0.273 annual, 0.040 for three seasons, 0.605 monthly, and 0.895 once the donor series was
  lagged. A coarse season is longer than the offset being corrected. `estimate_donor_lag`
  recovers the offset from rank correlation; `center_of_timing` gives the route for a
  target with no record, since melt timing regresses on basin elevation.

  `performance()` reports NSE, log-NSE, KGE and dry-end bias together, because an estimate
  that is exact through the freshet and wrong by 10x in September still scores NSE > 0.99.

- **`regime.flow_duration_curve`** -- duration statistics were previously reachable only as
  a by-product of drawing a figure, at nine hardcoded percentiles.
  `Hydrograph.plot_flow_duration_curve` now delegates to it, so the table it has always
  returned is one computation rather than two that can drift.

### Fixed
- `fortran_engine.build_emafit_arrays` reused the scalar loop-local names `ql`/`qu`/`tl`
  for the arrays of the same name later in the function -- harmless at runtime, a real
  mypy error.

## [0.6.1]

### Added
- `plot_peak_flows_with_thresholds` gained a `yscale: str = "log"` parameter (same convention
  `plot_frequency_curve` already uses), the last gap against `flowfreq-app`'s
  `plot_peak_timeseries` -- a per-plot linear/log toggle the app exposes as a real sidebar
  control. Verified live that switching the app over loses nothing numerically: the
  quantile-line values this function computes analytically from `lp3_params` match
  `run_ffa`'s actual `quantile_df["Flow (cfs)"]` to 0.0% (uncensored and censored sites both
  checked, including the app's full return-period list), and `core.log_pearson3_cdf` matches
  the app's own max-peak-recurrence formula to ~1e-15.

## [0.6.0]

### Added
- `plot_peak_flows_with_thresholds`'s `mgbt_threshold` now also draws peaks below the cut as
  hollow outline bars, matching what `flowfreq-app`'s own `plot_peak_timeseries` did that this
  function previously didn't -- the third and last of the three features the app carried
  (0.5.0 moved the other two, return-period lines and the max-peak annotation). A new
  `mgbt_threshold_source` argument labels the threshold line's legend entry (`"override"` vs.
  the default `"MGBT"`), matching the app's own PILF-source distinction. This closes the plot
  dedupe: `flowfreq-app` can now switch to this function and delete its own copy entirely.

### Fixed
- `fortran_engine.build_emafit_arrays` reused the scalar loop-local names `ql`/`qu`/`tl` for
  the final `ql`/`qu`/`tl` arrays later in the same function -- harmless at runtime (Python
  doesn't care), but a real mypy violation (`error: Incompatible types in assignment`).
  Renamed the loop-locals to `row_ql`/`row_qu`/`row_tl`.
- **`make clean` never wiped `.mypy_cache`**, which is how the error above shipped in 0.5.0
  despite `clean-verify` passing repeatedly: mypy's incremental cache can mask a real error on
  a file it already has a (stale, error-free) entry for, the exact failure mode
  `clean-verify` exists to rule out for the rest of the tree. `clean` now removes it too.

## [0.5.0]

### Added
- **The vendored Fortran as a selectable analysis engine.** `Bulletin17C.run_analysis(engine=)`
  accepts `"fortran"` alongside the default `"native"` (which stays the default forever); the
  real feature is `flowfreq.workflow.compare_engines`, which runs both and returns an
  `EngineComparisonReport` with `.max_quantile_deviation_pct` and `.to_markdown()`, and the
  `flowfreq compare` CLI subcommand built on it. Both require the built f2py extension and
  raise the library's existing, actionable `ImportError` rather than falling back to committed
  golden files -- a comparison meant for a LOMR/CLOMR submittal has to mean "measured against
  PeakFQ 8.1.0 just now," not "replayed from a file in this repository" (`docs/
  FORTRAN_ENGINE_DESIGN.md` section 9). New module `flowfreq/fortran_engine.py`: a library-side
  interval builder translating a `Bulletin17C` input set into `emafitpr`'s `ql/qu/tl/tu/dtype`
  arrays, following `siteQT` (`vendor/peakfqr/R/readInputs.R`) rather than the parity suite's
  test-only builder. Handles gap years with and without a declared perception threshold (the
  worked example in the design doc: site 12363000's at-site skew is +0.435 omitting the four
  unmeasured years, +0.250 censoring them at the lower threshold -- both reproduced exactly
  through the new builder), historic-peak flagging restricted to the USGS historic flag rather
  than the whole historical period, zero flows floored at `Qmin = 1e-20` (peakfq has no special
  zero-flow case), a user-supplied PILF threshold, and overlapping perception-threshold periods
  (last-declared wins, per `siteQT`'s own documented priority rule). The adapter from
  `ReferenceResult` to `FrequencyResults` never synthesizes a field the Fortran did not report --
  `ema_iterations`/`ema_converged` are `None`, not a guess. Verified live against the built
  extension on all four parity sites: Big Sandy 0.0587%, Powder River 0.1003%, site 12363000
  0.1057% (matching the design doc's own worked example), all under tolerance; Cains Coulee
  9.741%, correctly surfaced as a failure -- it is the site carrying the pre-existing, still-open
  `skew_weighted` residual (see P3 below), not a defect in this feature.
- Tests for the four modules that had none: `hydrograph.py`, `plots.py`, `batch.py`, and
  `cli.py` (the last covering `validate`/`benchmark` and `compare`'s extension-agnostic paths;
  `compare`'s Fortran-backed happy path lives in `tests/fortran_parity/test_live_cli_compare.py`
  instead). Writing the `batch.py` tests surfaced a real, pre-existing defect, not introduced
  here and not fixed by this release: `batch.run_multi_site` passes NWIS records straight from
  `usgs.fetch_nwis_batch` (plain dicts) into `B17CEngine.fit`, which reads `.flow` as an
  attribute -- every real multi-site call has therefore been failing per-site, silently, caught
  by a broad `except Exception` and turned into `{"error": ...}`. Pinned as
  `tests/test_batch.py::TestAnalyzeSites::test_real_fetch_output_shape_is_analyzable`,
  `xfail(strict=True)`, so it stops the build the moment someone's fix makes it pass.
- `plot_peak_flows_with_thresholds` gained opt-in return-period reference lines and a max-peak
  recurrence annotation via a new `lp3_params=(mean_log, std_log, skew)` argument -- the
  library half of retiring `flowfreq-app`'s own duplicate plotting code. The app side (deleting
  its local copy) is a separate, later change gated on a release and a pin bump.

## [0.4.0]

### Added
- mypy runs in CI, enforced on the modules that already pass; the rest are
  exempted individually in `pyproject.toml` so the debt is countable and shrinks
  by deleting a stanza. The library ships `py.typed`, so downstream checkers
  trust these annotations -- nothing verified them before.
- `make cov` and a CI coverage step. `pytest-cov` had been a declared dev
  dependency that nothing invoked.
- `make clean-verify`, which wipes build artifacts and every `__pycache__`
  before running the gate, so a green result reflects the tree rather than
  whatever was left lying around.

### Changed
- **`B17CEngine.fit` now uses the Bulletin 17C Eq. 7-2 station skew. The
  numbers this public API returns have moved.** It computed
  `((x - mean)**3).mean() / std**3`, the biased population coefficient, while
  `Bulletin17C.run_analysis` in this same library used the unbiased sample
  estimator `n * sum((x - mean)**3) / ((n-1)(n-2) * std**3)`. The two differ by
  `n**2 / ((n-1)(n-2))` -- 7.2% at n=44, 39% at n=10, and short records are
  ordinary in flood frequency work.

  Measured on Big Sandy (n=44): station skew moves from -0.1748 to -0.1874,
  which is now exactly what the Bulletin 17C path reports for the same record.
  Quantiles move **Q2 +0.13%, Q10 -0.10%, Q100 -0.57%, Q500 -0.93%**. Anything
  derived from `B17CEngine` moves with it, including `batch.batch_summary_table`
  and `plots`. If you have reported a discharge from this class, it will not
  reproduce under 0.4.0 -- pin `v0.3.0` if you need the old figures, and expect
  the 0.4.0 value to be the defensible one.

  `Bulletin17C` is unaffected: it was always correct, and the release exists to
  make the two agree. Recorded in 0.3.0's test suite as a strict xfail; the
  three tests that replace it in `tests/test_engine.py` now guard against a
  revert, one of them naming the old estimator explicitly.

  One deliberate difference remains: `Bulletin17C` clips the station skew to
  ±3.0 (`MAX_ABS_SKEW`) and `B17CEngine` does not, so the two can still diverge
  on a record with extreme skew. That is a separate question from the estimator
  and was left alone.

- `flowfreq.freq_plot.plot_frequency_curve_streamlit` is now
  `plot_frequency_curve`. The old name remains as an alias, so pinned consumers
  keep working; it can go once none use it. The module imports matplotlib and
  returns a `Figure` -- the suffix was always a misnomer and became misleading
  once the app moved to its own repository.

### Fixed
- Four public signatures annotated names their modules never imported, so
  `typing.get_type_hints()` raised `NameError` on `engine.B17CEngine
  .frequency_table`, `batch.batch_summary_table`,
  `freq_plot.plot_peak_flows_with_thresholds` and `Bulletin17C.validate`.
  `from __future__ import annotations` kept it from raising at import, which is
  why it went unnoticed. The first three now resolve; `validate` keeps a
  `TYPE_CHECKING` import to avoid inverting the package's layering, and says so.

- `import flowfreq.peakfqr` without the f2py extension built raised a bare
  `ModuleNotFoundError` naming a private submodule. It now explains that the
  extension is built on demand, gives the command and the toolchain, and says
  that nothing else in the library depends on it -- the native EMA is the
  default path. Its docstring also cited `_shared/peakfqr/src/emafit.f`, a path
  that does not exist here; the sources are under `vendor/peakfqr/`.

## [0.3.0]

### Changed
- **Split into two repositories.** This repo is the analysis library; the Streamlit
  application moved to [pinhead001/flowfreq-app](https://github.com/pinhead001/flowfreq-app),
  which installs this library as a pinned dependency. `app/` and its three test
  modules are gone from here, along with the `smoke` make target and the CI job
  that ran it.
- `flowfreq.workflow` — new module holding the high-level entry points that used to
  live in the app: `run_ffa`, `compute_skew_tables`, `build_skew_curves_dict`. The
  display formatters stayed with the app.
- The gage attributes table moved into the package at `flowfreq/data/`, replacing a
  `package-data` entry that reached outside the package and only ever resolved in a
  source checkout.
- **Renamed to `flowfreq`** — package, import name, distribution and display name.
  `from hydrolib.core import kfactor` is now `from flowfreq.core import kfactor`;
  the console script is `flowfreq`. Historical entries below keep the old name,
  since they describe what shipped at the time.

  The old name was unusable. Deltares publishes `hydrolib` and `hydrolib-core` on
  PyPI, both installing a top-level `hydrolib/` package, and `hydrolib-core` ships
  `hydrolib/core/` against this project's `hydrolib/core.py`. Installed together
  one silently destroys the other -- in one order this library's entire API
  disappears, in the other neither package imports at all -- and `pip check`
  reports nothing wrong. `flowfreq` names what the library does (flood *and*
  low-flow frequency) and cannot be mistaken for HYDROLIB.

### Added
- Native Python port of `var_mom` and its dependency tree (`mn2mvarb`/`mse_ema`, `detrat`,
  `VAR_EMAB`/`regmoms`/`ci_ema_m3b`), verified routine-by-routine against the vendored
  peakfq 8.1.0 Fortran. See TODO.md's P3 section for the full account.
- `MethodOfMoments` now applies the Bulletin 17B conditional-probability adjustment: a
  low-outlier (PILF) threshold — Grubbs-Beck or user-supplied — censors the fit instead of
  only being reported.

### Changed
- `ExpectedMomentsAlgorithm` confidence intervals are now Cohn's asymmetric bounds
  (`hydrolib._var_emab.var_emab`) instead of the symmetric `log_Q ± z*se` approximation.
- `ExpectedMomentsAlgorithm`'s at-site EMA moment iteration on censored intervals now uses
  the Fortran-verified truncated-moment code (`hydrolib._p3_moments.m_p3`) and the correct
  bias-correction sample size, closing a real accuracy gap on any record with censored
  intervals (Big Sandy's historical gap years included, not just MGBT-flagged PILFs).
- Regional skew weighting now includes ADJE's censoring bias adjustment and the Halloween
  determinant ratio (`detrat`), matching peakfq's default `at_site_option`.

### Fixed
- `hydrolib/peakfqsa/` (a subprocess wrapper around a PeakfqSA binary that does not exist)
  removed; it was mock-tested only. `hydrolib/validation/reference.py` covers what it
  contributed, pointed at references that actually exist.
- Bare `except:` in `usgs.py` narrowed to the actual failure modes.
- `analyze_gage()` no longer prints unconditionally to stdout; uses `logging` like the rest
  of the library.

### Removed
- `hydrolib/peakfqsa/` and its mock-only test suite (see Fixed, above).

---

## [0.2.0] - 2026-08-31

### Added
- Instantaneous (unit-value) flow retrieval from USGS NWIS
- Low-flow frequency analysis module (`hydrolib.lowflow`)
  - Annual n-day low-flow frequency with LP3 or lognormal distribution
  - Climatic/water/calendar year definitions
  - Zero-flow-year handling
  - Analytic and bootstrap confidence intervals
- Flow regime metrics module (`hydrolib.regime`)
  - Richards-Baker flashiness index
  - TQmean metric
  - Baseflow separation (UKIH, Lyne-Hollick, HYSEP variants)
  - Monthly and seasonal flow summaries
- Diel (sub-daily) variation analysis
  - Within-day flow range and coefficient of variation
  - Timezone-correct local-day grouping
- Flow series I/O with Parquet backend (`hydrolib.flowio`)
  - Save/load for daily and instantaneous flow data

### Changed
- Improved EMA algorithm convergence handling for edge cases
- Documentation vignettes reorganized (Low-Flow & Flow Regime guide)

### Fixed
- MGBT outlier detection edge case with small sample sizes
- Flow duration curve calculation precision

---

## [0.1.0] - 2026-01-28

### Added
- **USGS Data Retrieval** — Download mean daily, annual peak, and instantaneous flow from NWIS
- **Bulletin 17C Analysis**
  - Expected Moments Algorithm (EMA) — USGS standard method
  - Method of Moments (MOM) fallback
  - Weighted regional skew (MSE weighting per B17C Appendix 6)
  - Multiple Grubbs-Beck test (MGBT) for low outlier detection
  - 90% confidence intervals (5%/95% limits)
- **Hydrograph Plotting**
  - Daily time series plots
  - Summary hydrographs (day of water year with percentile bands)
  - Flow duration curves
- **Frequency Curve Plotting**
  - Log-probability axis
  - LP3 fitted curve with confidence interval band
  - Multi-skew overlay (station / weighted / regional)
- **Streamlit Web Application**
  - Interactive single/multi-gage analysis
  - Regional skew input controls
  - ZIP export (PNG plots, CSV data, LP3 parameters)
  - Multi-gage comparison tables
- **CLI Tools**
  - `hydrolib validate` — EMA validation against reference fixtures
  - `hydrolib benchmark` — Numerical benchmarking (text/JSON output)
- **Technical Reports** — Automated Markdown report generation
- **Validation Framework** — Parity testing against USGS Fortran reference implementation

### Fixed
- Initial release

---

## Notes on Versioning

- **0.x.x** — Pre-release. API may change without warning.
- **1.0.0** — Stable API. Breaking changes require major version bump.

For upgrade guidance, see the [migration guides](docs/) directory.
