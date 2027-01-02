# Master Roadmap: national flood frequency coverage

**Goal.** Make flowfreq able to produce a defensible flood-frequency estimate at **any gaged or
ungaged site in the 50 states, DC, and the five inhabited territories**. It should do this
with Bulletin 17C at gages, published USGS regional regression equations (RREs) at ungaged
sites, a weighted combination of the two where both exist, and documented methods for
transposition, nonstationarity, and future-condition quantiles.

**Status legend:** `[ ]` open · `[~]` partial (scaffolded; the linked issue carries the live status) · `[x]` done in this repo today.
**Phase A epic:** [#27](https://github.com/pinhead001/flowfreq/issues/27) · **Wave 1 epic:** [#28](https://github.com/pinhead001/flowfreq/issues/28) (closed) · **Wave 2 states:** #93-#104 (§3.2; no epic issue) · status as of 2026-10-26 · generated per-state status: `docs/REGRESSION_COVERAGE.md`.
**Relationship to `TODO.md`:** `TODO.md` is the day-to-day log of open items and history.
This file is the long-range plan. When an item here starts, give it an entry in `TODO.md`.

Standing rules carried over from this repo's history, which apply to every phase:

- **Every coefficient has a citation.** An exponent, a regression constant, or a regional skew
  with no report ID and table number is not accepted (see `RegressionExponents`).
- **A 200 is not an answer.** Validate inputs against the published parameter limits
  *before* evaluating, not after (see `STREAMSTATS_NSS_ADDENDUM.md`).
- **Every data source is verified live before code is written against it.** Earlier guesses
  about endpoints were wrong three times.
- **Each jurisdiction's equations are validated against at least one worked example from
  its source report** before that jurisdiction is marked supported.
- Do not edit `vendor/`. Known gaps are `xfail(strict=True)`.

---

## 0. Where the repo stands (baseline)

| Capability | State | Where |
|---|---|---|
| B17C EMA + MGBT, parity with peakfq 8.1.0 | [x] | `bulletin17c.py`, `tests/fortran_parity/` |
| Fortran engine as a selectable backend | [x] | `fortran_engine.py`, `peakfqr/` |
| USGS peak/daily/IV retrieval | [x] Water Data OGC API by default (peaks, IV, daily), API key and 429 backoff; legacy NWIS via `backend="nwis-legacy"` | `usgs.py`, `peak_sources.py`, `waterdata.py` |
| StreamStats delineation + basin characteristics | [x] Phase 1, with validated watershed polygon | `streamstats.py` |
| NSS regression evaluation via web service | [x] PFS and LFS verified live in WA; regions selected by watershed polygon | `streamstats.py` |
| Regional skew | [~] a row for all 56 jurisdictions (77 rows: 34 verified, 41 pending, 2 provisional); lookup by hydrologic unit membership (`regional_skew_at`, `regional_skew_for_site`) with a state-level fallback to the state's one usable row where no membership is encoded; B-WLS/B-GLS tooling; the pending rows await a published study or a reading of the report (§1.3) | `regional_skew.py`, `skew_study.py`, `data/regional_skew*.csv` |
| Offline regression-equation library | [~] schema, evaluator and NSS snapshot tool; 50 jurisdictions `verified`, DE `partial` with an opt-in `nss_snapshot` set, 5 with no equations (2026-11-04). `docs/VERIFICATION_PLAN.md` says what that rests on | `regression/`, `data/regression/`, `tools/snapshot_nss.py` |
| Gage/regression weighting (B17C App. 9 style) | [x] inverse-variance weighting from `confidence_limits["variance_log"]`; used by `estimate_at_site(at_site=...)` for a single region | `gage_weighting.py` |
| Ungaged-site estimate (`estimate_at_site`) | [x] regression branch (§4): StreamStats basin, NSS regions, offline equations, provenance; overlapping sets need `region=`; CLI `flowfreq ungaged`. The transposition branch is open | `ungaged.py`, `cli.py` |
| Drainage-area-ratio transposition | [x] | `transpose.py` |
| QPPQ daily-series transfer | [x] | `qppq.py` |
| Record extension (MOVE) | [~] MOVE.1 for daily records; MOVE.3 / App. 8 peaks open | `record_extension.py` |
| Nonstationarity tests / models | [ ] | — |
| Future-condition quantiles | [~] change-factor framework and national source review; no factor sets (none published nationally) | `future_flow.py` |
| Low-flow frequency, regime, sub-daily metrics | [x] | `lowflow.py`, `regime.py`, `subdaily.py` |
| Peak codes, PeakFQ `.psf` input, regulation screen, national gage catalog | [x] / [~] (§1.1) | `peak_codes.py`, `psf.py`, `psf_convert.py`, `regulation.py`, `catalog.py` |

---

## 1. Data foundation (prerequisite for everything else)

### 1.1 Gage data retrieval
- [x] [#29](https://github.com/pinhead001/flowfreq/issues/29) **Migrate off legacy NWIS web services.** USGS is retiring `waterservices.usgs.gov`
      in favor of the Water Data OGC APIs (`api.waterdata.usgs.gov`). Verify the peak,
      daily-value, and site-metadata endpoints live, then add an adapter layer so
      `USGSgage` works with both backends. Existing fixtures must stay byte-identical.
      *Done:* the OGC API is the default for peaks (#63, #70), instantaneous values (#77)
      and daily values (#79), each switched behind a live parity test against legacy NWIS.
      `waterdata.request` sends an optional API key (`USGS_API_KEY`) and backs off on
      429/503 (#84). `backend="nwis-legacy"` keeps the old services.
- [x] [#30](https://github.com/pinhead001/flowfreq/issues/30) Parse **all peak qualification codes** (historic `7`, estimated, regulated `6`/`C`,
      urbanization, dam failure, `<`/`>` values) into `PeakRecord` flags. Map each code to
      an explicit B17C treatment: include, censor, exclude, or flag for review.
      *Done:* `peak_codes.py` follows peakfq's `siteQT`, applied by default (#52, #68), with
      codes 4/8 fitted as intervals (#72) and code 7 with 4/8 as historic intervals (#90).
- [x] [#31](https://github.com/pinhead001/flowfreq/issues/31) Retrieve and store **perception thresholds and historical-period information** when
      published. Accept a PeakFQ `.psf` specification file as input so a published analysis
      can be replicated exactly (`psf` → `EMAParameters`).
      *Done:* `psf.py`, `psf_convert.py` and `watstore.py` (#52). All 24 WY/MT stations of
      `wymt_ffa_2022A.psf` run natively and match live `emafitpr`. Published perception
      thresholds are not retrievable: the Water Data API carries none, so they stay
      analyst inputs or come from a `.psf`.
- [x] [#32](https://github.com/pinhead001/flowfreq/issues/32) **Regulation and urbanization screen.** Use the peak codes, GAGES-II/NID dam storage,
      and NLCD impervious fraction to classify each gage as reference, regulated, or urban.
      Refuse, or require an override for, B17C on a regulated record.
      *Substantive:* `flowfreq/regulation.py` and `data/regulation_screen.csv.gz` (all
      9,322 GAGES-II gages, built by `tools/build_regulation_screen.py`): GAGES-II `Ref`
      → reference; NID-2009 storage over 127.8 days of mean runoff (Dudley and others
      2018) → regulated; NLCD-2006 impervious over 5% (SIR 2016-5118 p. 23) → urban;
      peak code 6 → regulated. `analyze_gage` refuses a regulated gage, and `run_ffa`
      does too when it is given `site_no=`, unless `allow_regulated=True`, which is
      recorded in provenance. *Current data (opt-in):*
      `classify_site(..., use_current_nid=True, use_current_impervious=True)` re-applies
      the same rules to today's NID storage inside the StreamStats watershed polygon
      (pure-numpy point-in-polygon; within 15% of GAGES-II's NID-2009 sums on the five dammed
      basins checked) and to the newest NLCD impervious epoch StreamStats computes for
      the region (2001-2023 depending on region; GA, NC, SC and VA give a time series),
      which also classifies gages outside GAGES-II. *Not available from any verified
      source:* impervious cover in StreamStats regions with no NLCD impervious
      characteristic (WA, MT, NM and others), and CO's `LC11IMP`, which failed the
      cross-check against GAGES-II and is recorded but not used.
- [~] [#33](https://github.com/pinhead001/flowfreq/issues/33) Offline **gage catalog**: expand `flowfreq/data/gage_attributes.csv` (3 rows today) into
      a versioned national table covering every active and inactive peak-flow site with
      ≥10 years of record. Columns: site_no, name, lat/lon, DA, state, HUC8, years of
      record, regulation class, and the regression region it falls in.
      Rebuild it with a script in `tools/`; never edit it by hand.
      *Substantive:* `data/gage_catalog.csv.gz` (national, built 2026-10 from the Water
      Data API `peaks` and `monitoring-locations` collections by
      `tools/build_gage_catalog.py`), with the schema validated on load. The regulation
      class comes from #32 (#105: 20,745 sites, 56 jurisdictions). *Partial:*
      `regression_region` is filled by gage point-in-polygon for Wave 1 (StreamStats
      peak-region layers) and for Wave 2's CO, UT and AZ (NSS `regressionregions`
      geometry). AZ rows list High Elevation region 1 as a candidate beside their
      region 2-5, because region 1 is chosen by mean basin elevation. WY, NV and NM
      stay blank: NSS has no locatable region geometry for WY or NV, and NM's regions
      are selected by the `HIGHREG` basin characteristic, which takes a delineation per
      gage.

### 1.2 Geospatial inputs
- [x] **Watershed polygon** (the open Phase 1 gap). Verify a live source, such as the
      StreamStats `delineate` geometry or the NLDI `basin` endpoint, and populate
      `WatershedCharacteristics.polygon_geojson`. *Done 2026-09-27:* it is in the
      `delineate/sshydro` response already fetched; verified live and validated against
      `DRNAREA` (`docs/STREAMSTATS_MODULE_DESIGN.md` S10).
- [~] **NLDI integration** for upstream/downstream navigation. This is needed for
      same-stream donor search (§5) and for nested-gage checks. *Nested-gage checks
      done:* `nesting.nldi_upstream_sites` and `nested_gage_pairs`, cross-checked against
      StreamStats polygons. Same-stream donor search is still open.
- [ ] **Regression-region polygons** for every jurisdiction. Source these from the report
      data releases on ScienceBase or from the StreamStats state layers, and store them as
      compressed GeoPackage/Parquet with the citation. This removes the open "region
      selection without a polygon" item: point-in-polygon picks the region, including
      area-weighted multi-region basins. *Partly superseded 2026-09-27:* online, NSS's
      own `regressionregions/bylocation` now selects regions from the watershed polygon,
      with area weights (`streamstats.locate_regression_regions`, addendum S5). An
      offline store is still needed for the offline backend.
- [ ] **Local basin-characteristic computation (fallback).** For jurisdictions or
      characteristics StreamStats does not serve, compute the common RRE variables (DRNAREA,
      PRECIP, slope, forest %, impervious %, storage %, elevation) from NHDPlus HR, 3DEP,
      NLCD, PRISM, and SSURGO. Validate each one against StreamStats on ≥10 basins per state
      and document the tolerance.

### 1.3 Regional skew
- [~] [#34](https://github.com/pinhead001/flowfreq/issues/34) **National regional-skew table.** For each jurisdiction, record the currently adopted
      skew source: the B17C-era Bayesian WLS/GLS study value and MSE, or a documented
      fallback. Do not use the B17B Plate I map silently.
      The table records the value (or map/raster), MSE, effective record length, report
      citation, and validity region.
      *Wave 1 done, issue closed:* `data/regional_skew.csv` holds the verified Pacific
      Northwest value for WA/OR/ID (#51, #69), the Snake River Plain exclusion, and MT as
      `pending` (below). Wave 2: Arizona is verified (SIR 2014-5211 app. 1, G = -0.09,
      MSE 0.08; every HUC8 touching AZ, valid in AZ only). CO, UT, WY and NV have no
      B-WLS/B-GLS study (checked 2026-10-12) and NM's is unpublished, so each is `pending`
      with the reason in its notes.
- [x] `regional_skew_at(lat, lon)` lookup returning `(skew, mse, citation)` and plugging
      straight into `Bulletin17C`. Raise, rather than default, where no study applies.
      (The silent `-0.302` default is gone: since #44, `run_ffa`/`compare_engines` and the
      CLI require a supplied skew, station-only, or an explicit `use_default_skew=True`.)
      Membership is by hydrologic unit (`data/regional_skew_hucs.csv`, built by
      `tools/build_regional_skew_hucs.py`): `regional_skew_at_huc`, `regional_skew_at`
      (WBD point query) and `regional_skew_for_site` (the monitoring location's HUC). Only
      the Pacific Northwest and Arizona studies are verified so far, the former with its
      Snake River Plain exclusion. The Klamath is left `unresolved`: the report's region wording omits it,
      although one of its gages is there. Every further verified study needs its own HUC
      rows; since #204 the Great Lakes and Ohio, Eastern NY and PA, SIR 2025-5110 Skew
      Regions 1 and 2, New England and Arkansas-Louisiana studies have them, and a HUC
      may carry one row per overlapping study, chosen by the site's state. *Provisional (opt-in, `allow_provisional=True`, #130):*
      - the Oregon closed basins (1712), where a B-GLS test is consistent with the PNW
        value (#133, `docs/OREGON_UNRESOLVED_SKEW.md`);
      - Montana east of the Divide (#134).

      The Snake River Plain was tested and is not feasible: 2 usable gages
      (`docs/SNAKE_RIVER_PLAIN_SKEW.md`).
- [x] **Rows for all 56 jurisdictions, and a state-level fallback** (0.16.0, #195/#196).
      `regional_skew.csv` has 77 rows (34 `verified`, 41 `pending`, 2 `provisional`). Lookup
      is no longer membership-only: where no HUC membership row covers a unit and the state
      has exactly one usable row, that row is returned with a `STATE-LEVEL FALLBACK`
      advisory (`allow_state_fallback=False` restores the raise). A unit with a membership
      row that excludes it or leaves it unresolved still raises. Open: HUC membership rows
      for the 15 new studies, and a nationwide HUC8-states table (§4 follow-ups).
- [x] Tooling to **develop a new regional skew** (B-WLS/B-GLS, Veilleux/Reis-Stedinger) for
      jurisdictions without one. This is lower priority and research-grade.
      `flowfreq.skew_study`: B-WLS/B-GLS with a correlation-distance cross-correlation model
      and the full diagnostic set. Validated by refitting the Pacific Northwest CONSTANT
      model from SIR 2016-5083 Table B1, which reproduces Tables B2/B3 to their printed
      precision. MBV* is the exception: 9.3 against 10, because the gage historical periods
      are approximated from NWIS.
- [ ] **Complete a Bayesian (B-WLS/B-GLS) regional skew study for Montana.** Montana is the
      one Wave 1 state with no B17C-era skew: SIR 2025-5019 (pp. 9-10) states no B-WLS/B-GLS
      study covers any part of MT/ND/SD/WY, and USGS Montana applies the Bulletin 17B map
      statewide (SE 0.55; SIR 2018-5046 used 0.64), which B17C p. 31 does not recommend. The
      Pacific Northwest study (SIR 2016-5083 app. B, G = -0.07, MSE 0.18) covers only western
      MT's Columbia basin (HUC 1701, 23 gages), and USGS Montana does not adopt it.
      `flowfreq/data/regional_skew.csv` keeps MT `pending` until this exists.
      Scope: the Missouri basin east of the Divide (and its SW-MT headwaters) and the St.
      Mary/Belly (Hudson Bay) drainages at minimum, ideally statewide for consistency with
      USGS MT practice; reuse the gage catalog (#33), peak-code screening (#30/#32), and the
      tooling item above. Coordinate with the USGS WY-MT Water Science Center, which B17C
      directs users to consult and which SIR 2025-5019 says anticipates such a study -- a
      published USGS study, once available, supersedes anything developed here.
      *Provisional, not USGS (#91):* `docs/MONTANA_REGIONAL_SKEW_PROVISIONAL.md` gives a statewide
      B-WLS/B-GLS result built from the Water Data OGC API with flowfreq's EMA/MGB. Its
      inputs are in `data/skew_study/` and `tools/build_montana_skew_study.py` regenerates
      them.
      *v2, provisional (#134, `docs/MONTANA_REGIONAL_SKEW_V2.md`):* 300 gages, including WY/ID
      gages in shared basins, the GAGES-II screen and StreamStats basin characteristics;
      station skews cross-checked against PeakFQ (median |Δ| 0.0003). Mean annual
      precipitation is significant (t = 4.4). The east-of-Divide constant, G = -0.04 with MSE
      0.385 (above the B17B map's 0.302), is in `regional_skew.csv` as an opt-in
      `provisional` row. This item stays open for a published USGS study.

---

## 2. Bulletin 17C completeness at gaged sites

- [x] EMA, MGBT, weighted skew, CIs (parity with peakfq 8.1.0). Beyond the golden files,
      all 24 WY/MT `.psf` stations match live `emafitpr`, including zero-flow years, interval
      peaks, upper and per-year perception thresholds, and historic interval peaks
      (CLAUDE.md, Validation Status). The remaining strict xfails are the 2012 PeakfqSA
      manual comparisons and two places where `emafitpr` itself is ill-conditioned or
      unconverged (`tests/fortran_parity/test_fixed_threshold_live.py`).
- [x] Close the Cains Coulee `as_G_mse` discrepancy or document it as permanent (`TODO.md` P3).
      Closed by #64: `emafitpr` switches the at-site skew MSE to the B17B formula when MGBT
      finds low outliers, and the native engine now does the same.
- [x] **Batch B17C for a whole state.** Run every catalog gage with its regional skew and
      emit a table matching the form of the state report's at-site appendix. Diff it against
      the published appendix values as a per-state validation (§7). *Done:* `statewide.py`,
      `flowfreq statewide`.
- [x] **B17C Appendix 8 record extension** from a correlated long-record gage, feeding the
      extended record into EMA with correct effective-record accounting. *Done:*
      `peak_extension.py`, checked against the appendix's own example
      (`tests/test_peak_extension.py`).
- [x] **B17C Appendix 9-style weighting** of the at-site estimate with the regression
      estimate by inverse variance: `log Qw = (log Qg·V_r + log Qr·V_g)/(V_g+V_r)`.
      *Done:* `gage_weighting.weight_with_regression`, with the EMA variance exposed as
      `confidence_limits["variance_log"]` (peakfq's `var_est`) and the regression's as
      `RegressionEstimate.prediction_variance`. The two are treated as independent.
- [~] Mixed-population analysis (e.g., snowmelt vs. rain, tropical vs. frontal). *Done:* the
      seasonal screen that warns (`stationarity.mixed_population_screen`). and the
      union of separately fitted curves (`mixed.combine`, checked against USGS OFR 78-352).
      Open: instantaneous peaks per population; `mixed.seasonal_maxima` has daily means only.
- [~] Crippen-Bue / envelope-curve sanity check on every quantile. It is a flag, not a
      correction. *Done:* against recorded floods, WSP 1887's 883 and each gage's largest peak
      through 2026 (`record_floods.check`, `docs/RECORD_FLOODS.md`). *Blocked:* the curves themselves, which WSP 1887 plots without
      coefficients; needs Crippen (1982).

---

## 3. Regional regression equations: all states and territories

### 3.1 Architecture
- [x] [#35](https://github.com/pinhead001/flowfreq/issues/35) **Equation schema** (`flowfreq/regression/`): a typed, serializable definition holding
      region ID, statistic (AEP), functional form (log-linear, power, with transforms such as
      `log10(X+1)` and rescaled forms such as `log10(X/100 + 1)`, via `Variable.scale`
      and `Variable.offset`), coefficients, variable definitions and units, calibrated
      min/max per variable, SEP / average variance of prediction, model-error variance, and
      the `(XᵀΛ⁻¹X)⁻¹` matrix where published. Carry the report citation, table number, and
      effective date. *Done* (#35 closed); `Variable.scale`/`offset` added in #58/#60.
- [~] **Two evaluation backends**; both exist, but as separate calls
      (`streamstats.estimate_flow_statistics`, `ungaged.estimate_at_site`), not one interface:
      1. *Online:* the existing NSS `Scenarios/Estimate` client.
      2. *Offline:* a local evaluator over the equation library, so results are reproducible
         with no network and pinned to a library version.
      A cross-check test asserts that both backends agree to a tight tolerance for every
      equation.
      Both halves exist separately (`streamstats.estimate_flow_statistics`,
      `regression.evaluate`). The cross-check exists per state: each state's tests evaluate
      every stored equation against live NSS (`requires_network`) at NSS's 3 significant
      figures, and the dated NSS responses are kept in `data/nss_snapshots/`. The shared
      interface does not exist yet.
- [x] **Bootstrapping the offline library from NSS.** `GET /nssservices/regions/{r}/Scenarios`
      returns templates with variable limits but **no equation field**; equation strings
      appear only in `POST /nssservices/Scenarios/Estimate` results. So
      `tools/snapshot_nss.py` (#47) POSTs synthetic in-range inputs for every
      region, parses each returned equation string into intercept and coefficients, and
      dumps every region/statistic group to dated JSON under `data/nss_snapshots/` (outside
      the package, never loaded as equations), with a diff report on re-run so equation
      changes upstream are visible in review. NSS does not carry the report table number,
      covariance, model-error variance or `n_sites`, so `flowfreq/data/regression/` files
      are transcribed from the reports and the snapshot is the cross-check.
- [x] Out-of-range handling: raise by default; `allow_extrapolation=True` records the
      violation (same pattern as `transpose.py`). `regression.evaluate` raises
      `OutOfRangeError`; with the flag it logs and records each violation in
      `RegressionEstimate.out_of_range`.
- [~] **Multi-region basins**: area-weighted estimates, following the method each state's
      report prescribes, since some reports weight flows and others weight logs.
      The generic mechanism exists: `regression.evaluate_weighted(..., space="log"|"linear")`,
      with the caller choosing the space. State-specific procedures exist where a
      report prescribes one: `regression.oregon.estimate_region2` (the 2A/2B elevation
      blend, #67) and `regression.montana.estimate_weighted` (channel-width method
      weighting, #73). Other states' rules (which space) are not recorded, and the generic
      weighted result carries no prediction interval.
- [x] **Prediction intervals** at ungaged sites from the equation's variance terms
      (Tasker & Driver form). Fall back to average SEP where the covariance matrix is not
      published, and label it as such. `regression.equations._prediction_sd`: model error +
      `xᵀUx` when covariance and model-error variance are present, else AVP, else SEP;
      `RegressionEstimate.interval_method` names which. Checked against published
      worked-example intervals (e.g. Arizona's p. 34 example, 90% interval 98,000-229,000).
- [ ] **Region-of-influence (ROI)** evaluator for states whose published method is ROI
      rather than fixed equations. This requires the state's gage dataset and the ROI
      parameters from the report.
- [~] Urban adjustment equations. *Done:* the state urban sets stored in the libraries (for
      example `Urban 2014` and `Urban 2026`). Open: the Sauer et al. national urban equations.

### 3.2 Jurisdiction coverage, rolled out in regional waves
`docs/REGRESSION_COVERAGE.md` is generated by `tools/gen_regression_coverage.py` rather
than typed, and `tests/test_catalog.py` fails if it is stale. It gets one row per
jurisdiction. Target columns: NSS peak-flow equations present? · report
citation(s) and year · number of regions · ROI? · urban equations? · regional skew source ·
future-flow guidance source · validation worked example located? · offline library
validated? · status.

**Why waves by river basin instead of alphabetical order:** regional skew studies,
regression calibration datasets, and donor gages cross state lines along major basins.
Neighbors share gages, border effects, and often a single USGS report, so doing them
together saves re-work and exposes cross-border inconsistencies. Each state is assigned
to exactly one wave. Where a state drains to several basins, the assignment follows the
basin that dominates its flood hydrology.

| Wave | Region | Jurisdictions (in order) | Notes |
|---|---|---|---|
| 1 | Columbia River basin ([#28](https://github.com/pinhead001/flowfreq/issues/28), closed) | [#37](https://github.com/pinhead001/flowfreq/issues/37) WA (pilot): verified · [#38](https://github.com/pinhead001/flowfreq/issues/38) OR: verified · [#39](https://github.com/pinhead001/flowfreq/issues/39) ID: verified · [#40](https://github.com/pinhead001/flowfreq/issues/40) MT: verified | All four issues closed. WA became `verified` with the Region 4 refit (it was `partial` while its published region 4 covariance was not stored, #65). Regional skew: PNW for WA/OR/ID; MT pending (§1.3). Wave-level QA ran 2026-10-06 with Wave 2 (`docs/WAVE_QA_W1_W2.md`): no per-site flag on a Wave 1-internal border; systematic offsets ID above MT in the panhandle (1.83x at 1 %, MT West carried into wetter basins) and WA below ID at the 2-year (0.68x); OR's eastern variables and `ELEV` are not computed by OR StreamStats. Snowmelt/rain mixed populations and regulated mainstem gages are the main hazards. |
| 2 | Colorado River basin | [#93](https://github.com/pinhead001/flowfreq/issues/93) CO: verified · [#96](https://github.com/pinhead001/flowfreq/issues/96) UT: verified · [#98](https://github.com/pinhead001/flowfreq/issues/98) WY: verified · [#100](https://github.com/pinhead001/flowfreq/issues/100) NM: verified · [#102](https://github.com/pinhead001/flowfreq/issues/102) AZ: verified · [#104](https://github.com/pinhead001/flowfreq/issues/104) NV: verified | Equations landed for all six (#94, #97, #99, #101, #103, #106); CO, WY and NM issues are closed. UT: region 2 stores NSS's unrounded precipitation bases (the report prints them to 3 significant figures). AZ: region 5 stored with the `power` transform. NV: no published range table, region 6's 2-year equation printed `Q=0`. Regional skew: AZ verified (SIR 2014-5211 app. 1); CO, UT, WY, NV pending (no B-GLS study), NM pending (2026 report unpublished). No future-flow factors tabulated. Wave-level QA ran 2026-10-06 (`docs/WAVE_QA_W1_W2.md`): 1 of 89 evaluable border site-pairs beyond the SEP threshold (Tongue River, WY-MT, Q2, MT plains polygon over a Bighorn basin); WY above MT at 10 %/50 %; no offset inside Wave 2. NV not evaluable (no region geometry in NSS or StreamStats); WY/NM regions locatable only on their own delineations (`WYPK_IND`, `HIGHREG`). CA is a Colorado compact state but goes to wave 3. Arid regions have large SEPs, zero-flow years, and heavy use of PILF (potentially influential low flood) screening. |
| 3 | West coast and Pacific | [ ] CA · [ ] AK · [ ] HI | CA, AK and HI have an `nss_snapshot` set (not supported). OR and WA were done in wave 1. AK and HI are grouped here as Pacific states with sparse networks. |
| 4a | Upper Mississippi and Great Lakes | [ ] MN · [ ] WI · [ ] IA · [ ] IL · [ ] MO · [ ] MI | All six have an `nss_snapshot` set (not supported). MI is mostly Great Lakes drainage, placed here as the nearest wave. |
| 4b | Missouri basin | [ ] ND · [ ] SD · [ ] NE · [ ] KS | All four have an `nss_snapshot` set (not supported). Snowmelt/ice-jam peaks and prairie non-contributing area. |
| 4c | Ohio basin | [ ] OH · [ ] IN · [ ] KY · [ ] TN · [ ] WV | All five have an `nss_snapshot` set (not supported). TN holds the Big Sandy primary test site. |
| 4d | Lower Mississippi, Arkansas-Red, and Gulf | [ ] AR · [ ] LA · [ ] MS · [ ] OK · [ ] TX | All five have an `nss_snapshot` set (not supported); AR, LA and MS leave `sep_log` unset where NSS ASEp is below 1. TX is mostly Gulf drainage, placed here for its Red River border and shared skew work with OK/LA. |
| 5 | East coast | [ ] ME · [ ] NH · [ ] VT · [ ] MA · [ ] RI · [ ] CT · [ ] NY · [ ] NJ · [ ] PA · [ ] DE · [ ] MD · [ ] DC · [ ] VA · [ ] NC · [ ] SC · [ ] GA · [ ] FL · [ ] AL | All but DC have an `nss_snapshot` set (not supported): 17 of 18. NY's 2 urban regions are out of scope (#212: Sauer and others' 1983 urban adjustments of a rural estimate); GA, NC and SC's region-indicator equations parse since #211. AL (Mobile basin, Gulf) is grouped with GA/FL because Southeast regional skew and regression studies span those states. |
| 6 | Territories | [ ] PR · [ ] USVI · [ ] Guam · [ ] CNMI · [ ] American Samoa | Expect old, sparse, or absent equations. Document the fallback for each: nearest applicable equations, index-flood from the few gages, or "not supported" with the reason. PR has an `nss_snapshot` set (not supported); USVI, Guam, CNMI and American Samoa have none (NSS serves no regions). |

**Equation status** (the `status` field of `flowfreq/data/regression/<STATE>.json`, defined
in `flowfreq/regression/library.py`, #107) describes how faithfully a file transcribes its
source reports, not how much those reports publish. `verified`: everything the cited reports
publish for the stored regions is stored, double-entered and cross-checked, against live NSS
where NSS serves the region and otherwise against the report's own worked examples and
per-gage estimates. A report that publishes no covariance can still be `verified`.
`partial`: something the reports *do* publish is missing or unresolved. `pending`: nothing
transcribed. `nss_snapshot`: harvested from the NSS web service and parsed by machine, not
transcribed or double-entered, kept under `data/regression/nss_snapshot/` and returned only
on `load_state(..., allow_nss_snapshot=True)`; it is a stage before `verified`, never
`verified` itself, and the equations the parser refuses are listed in the library's
`unparsed`, not dropped. This is narrower than the per-jurisdiction definition of done
below, which also needs skew, polygons, the B17C appendix re-run and future-flow guidance.

**For the mid-November 2026 goal, `docs/VERIFICATION_PLAN.md` replaced the wave order below,** and has
finished: `docs/REGRESSION_COVERAGE.md` holds each jurisdiction's current status. The checkboxes and
"not supported" notes in this table predate that and track the wider definition of done.

All 56 jurisdictions are covered: 50 states, DC, and 5 territories. Wave boundaries are
milestones. Do not start wave *n+1* until wave *n*'s cross-border consistency check (below)
passes.

Per jurisdiction, the definition of done:
- [ ] Equations for every published peak AEP (typically 50% down to 0.2%) are in the offline
      library with citation and limits.
- [ ] One or more published worked examples are reproduced to the report's printed precision.
- [ ] Online and offline backends agree.
- [ ] A regional skew is available (§1.3).
- [ ] Region polygons are loaded and point-in-polygon selection is tested on a known site.
- [ ] The state's at-site B17C appendix is re-run and compared (§7).
- [ ] **State-specific future-flow guidance** is researched and recorded (§6.3.2). "None
      published" counts as a valid, recorded answer.

Per wave, the definition of done:
- [~] **Cross-border consistency check:** evaluate each state's equations on border gages
      and on basins that straddle the line. Report the discontinuity at the border by AEP.
      Large jumps are documented, not smoothed. *Waves 1 and 2: run* (`tools/wave_qa.py`,
      `docs/WAVE_QA_W1_W2.md`). Open for Nevada (no region geometry) and for WY/NM as the
      neighbouring state.
- [~] Transposition LOOCV (§5.2) run on the wave's gage network. *Waves 1 and 2:*
      drainage-area ratio, 980 targets in seven states, median absolute error 0.15-0.20
      log10 by AEP; WY, NM and NV not covered (no region for the exponent).
- [~] A wave vignette with one worked ungaged-site example per state. *Waves 1 and 2:*
      `docs/vignettes/wave1_wave2_ungaged.py`, 9 of 10 states (no NV region can be located).

**Expected gaps to plan for (verify each one; these are not assumptions to code against):**
- Some states publish equations only in report PDFs that are not yet in NSS, or have newer
  reports than NSS carries. Track the "newest report" separately from the "NSS version".
- Arid Southwest and Alaska: many regions use few variables and have very large SEP. Surface
  the SEP prominently.

### 3.3 Regression development toolkit (for gaps and updates)
- [ ] OLS/WLS/**GLS regression** (Stedinger & Tasker) with cross-correlation from concurrent
      record, in Python, matching the capabilities of the USGS WREG R package.
      Validate it against WREG output on a published dataset. *Core done:*
      `flowfreq.regression.gls` provides the WREG sampling covariance, the
      correlation-distance model and `fit_gls`. It is tested on OLS and simulated data.
      Validated against a published regression, Washington SIR 2016-5118, in all four
      regions (`docs/WA_REGION4_REFIT.md`: MEV within 0.89-1.13 of Table 7). Since 0.19.0,
      `fit_gls` projects an indefinite Σ to the nearest PSD matrix and `sampling_covariance`
      caps concurrent years (`docs/WA_REGION2_METHOW.md`). The closest existing code is `skew_study` (§1.3), whose B-WLS/B-GLS,
      cross-correlation model and diagnostics (leverage, influence, pseudo-R², AVP) are
      specific to regional skew.
- [ ] Model diagnostics: VIF, leverage/influence, pseudo-R², SEP, AVP, residual maps.
- [ ] Hydrologic-region delineation aids: residual clustering and a region-of-influence
      search.

---

## 4. Ungaged-site estimation workflow

A single entry point, `estimate_at_site(lat, lon, …)`, that decides and documents. Shipped in
0.16.0 (#197) as `flowfreq.ungaged.estimate_at_site` and `flowfreq ungaged`; the regression
branch and the at-site weighting for a single region are done, the transposition branch is
open.

- [~] **On a gage** → B17C at-site, weighted with RRE (§2). `at_site=` takes a
      `FrequencyResults` and weights it with the regression by Appendix 9 for a basin in a
      single region; choosing the gage from the point is not done.
- [ ] **Near a gage on the same stream** (area ratio within the state's band, typically
      0.5–1.5) → regression-weighted transposition (§5.1). Open: `estimate_at_site` does
      not look for a donor; `flowfreq.transpose` does the transfer once a caller picks one.
- [x] **Otherwise** → RRE (offline or NSS), with prediction intervals. Overlapping NSS
      equation sets are alternatives, so the caller chooses with `region=`.
- [x] Every result carries full provenance: regions located, used and set aside, library
      status and file, basin characteristics, out-of-range inputs and options (`SiteEstimate.provenance`);
      the per-quantile arithmetic for a transposition is still `TransposedResults.to_markdown`.
- [ ] Report output suitable for a FEMA/DOT submittal. Reports are now
      [flowfreq-report](https://github.com/pinhead001/flowfreq-report)'s, so this belongs there.

Status, 2026-10-25 smoke run: 56 of 56 gaged (55 valid; DC is a catalog defect), 30 of 56
ungaged. See [`docs/NATIONWIDE_SMOKE.md`](NATIONWIDE_SMOKE.md).

Follow-ups found by the 0.16.0 rollout reviews (recorded in `TODO.md`):

- [x] **Multi-code `region=`** for boundary basins where each side has its own overlapping
      sets (#203): `region=` takes a sequence.
- [x] **NSS region mismatches** (#207, #211) the nationwide smoke run found (WY, NC; NV located no
      region), where the located NSS region has no library region; detail in `TODO.md`.
- [x] **States that need a region choice** by default (overlapping sets at every point):
      `region=` stays explicit (`docs/DECISIONS.md`, 2026-10-30).
- [x] **HUC membership rows** (#204) for the 15 new skew studies, so they resolve by unit and not
      only through the state-level fallback.
- [x] **A nationwide HUC8-states table** (#205, 2026-10-30): `tools/build_huc8_states.py` from the
      WBD HU8 layer; `regional_skew_huc8_states.csv` lists every HUC8 (2,456 rows), so a border
      HU12 resolves its state without `state=`.

---

## 5. Transposition of gage data to ungaged locations

### 5.1 Methods to implement (most common in USGS state reports first)
- [x] **Drainage-area ratio** with regression exponent `b(p)` (`transpose_frequency`).
- [~] **Regression-weighted drainage-area ratio.** Each state's exact variant must be taken
      from its report. *Done for SIR 2016-5118 (Washington):* `transpose.regression_weighted_transfer`,
      Ries (2007) eqs. 11-12, `Q_u,wtd = (2ΔA/A_g) Q_u,reg + (1 − 2ΔA/A_g)(A_u/A_g)^b Q_g,wtd`
      for `0.5 ≤ A_u/A_g ≤ 1.5`, linear in flow, reproducing the report's Mineral Creek
      example. (An earlier draft of this item gave a Sauer `R`-ratio form; that is not
      SIR 2016-5118's.) Other states' variants are open.
- [x] **Interpolation between two gages** on the same stream (upstream and downstream):
      `transpose.interpolate_between_gages` (`tests/test_bracket_interpolation.py`).
- [x] **QPPQ** daily-series transfer (`qppq.py`). Follow-up: **map-correlation donor
      selection** (Archfield & Vogel 2010) as an alternative to nearest/most-similar donor.
- [~] **Multiple-donor weighting** (inverse-distance or inverse-variance) and donor ranking by
      hydrologic similarity (DA, slope, precip, BFI screen already in `transpose_low_flow`).
      [#13](https://github.com/pinhead001/flowfreq/issues/13) measures why area alone is not
      enough (Methow, orographic precipitation) and asks for a predictor-similarity screen.
      *Ranking done* (#13 closed, #54): `donor_similarity.screen_donors` and
      `rank_donors_by_similarity` (Burn 1990 region-of-influence distance). Multiple-donor
      weighting is still open.
- [~] **Record extension** (MOVE.1/MOVE.3/KTRL) to lengthen a short gage before transposing
      (shares code with §2's Appendix 8 item).
- [ ] **Index-flood / regional growth curves** as an option for data-sparse regions
      (territories, Alaska), clearly labeled as non-USGS-standard where it is.
- [ ] **Geostatistical methods** (top-kriging along the network): research-grade, optional.

### 5.2 Guardrails
- [x] Area-ratio band, probability-kind checks, extrapolation flags (existing pattern).
- [~] Same-stream / nested-basin check via NLDI. Refuse cross-basin DAR unless forced.
      *The check exists* (`nesting.nested_gage_pairs`); `transpose` does not call it yet.
- [x] Regulation check. Refuse a regulated donor for an unregulated target and the
      reverse, unless forced. `transpose_*`, `qppq` and `regression_weighted_transfer` take
      `donor_regulation`/`target_regulation` (`regulation.check_transfer_regulation`);
      `classify_site(known_diversions=...)` marks a diversion the screen cannot see. The
      statuses are optional (a warning without them), and the transfer functions do not
      classify sites themselves.
- [~] Leave-one-out validation harness for each method on a state's gage network, reporting
      bias and RMSE in log space by AEP, so method choice is evidence-based per region.
      *Done:* `validation.method_loo` and Washington (`docs/METHOD_LOO_WA.md`). Open: other
      states, and flow-connected pairs from the stream network instead of station names.

---

## 6. Nonstationarity and future flood quantiles

B17C assumes stationarity and says to evaluate it. It does not prescribe a nonstationary
method. Everything here is **advisory tooling with explicit labeling**. None of it replaces
the B17C estimate in a regulatory product unless the reviewing agency accepts it.

### 6.1 Detection (implement first; widely accepted)
- [x] **Monotonic trend tests** on annual peaks and on log peaks: Mann-Kendall (with
      Hamed-Rao / pre-whitening options for autocorrelation), Sen's slope, and Spearman's rho.
      *Done:* `flowfreq.stationarity` (Hamed-Rao; pre-whitening not implemented).
- [x] **Change-point tests**: Pettitt, CUSUM and Lombard smooth and abrupt, Wilcoxon and Mood (*done*, `stationarity.pettitt` / `cusum` / `lombard`), matching the
      set in USACE's Nonstationarity Detection Tool, so results are comparable with
      USACE ECB 2018-14 practice.
- [x] Trends in **variance and in peaks-over-threshold counts**, not only in the mean.
      *Variance:* the Lombard Mood test (`stationarity.lombard(score="mood")`). *Counts:*
      `stationarity.pot_counts` (declustered events per water year from the daily record)
      and `pot_count_trend` (Poisson regression, quasi-Poisson when overdispersed).
- [x] **Field significance** across a region (Walker / FDR, block-bootstrap for spatial
      correlation). *Walker and FDR done* (`stationarity.field_significance`); the block
      bootstrap is `stationarity.field_significance_bootstrap`. Single-site significance is expected by chance in a statewide run.
- [x] **Attribution screen** (*done*: `stationarity.attribute_change_point` with peak-code evidence and caller events, and `stationarity.basin_change_events` for NID dam completion years and NLCD impervious epochs): overlay detected change points on regulation dates (NID dam
      completion year), urbanization history (NLCD time series), gage relocation, and
      datum/rating changes. A change point that lines up with a dam is not a climate signal.
- [~] `stationarity_report(peaks)` giving a one-page summary with plots (*done*:
      `stationarity.stationarity_report`, a figure and a Markdown page). **Recommendation:**
      run this on every B17C analysis by default and attach it to the output. *Done:*
      `run_ffa` attaches the screen dictionary by default; the figure is opt-in
      (`stationarity_figure=True`), the owner's decision of 2026-10-31.

### 6.2 Handling detected nonstationarity (recommended hierarchy)
1. [ ] **Remove the cause if it is known and physical.** Analyze only the homogeneous period
       (post-dam, post-urbanization) using B17C with historical information where possible,
       or adjust the record, for example with an urbanization adjustment. This is the most
       defensible option and is B17C-consistent.
2. [ ] **Time-varying-parameter LP3/GEV.** Location, and optionally scale, are linear in
       time or in a covariate such as a climate index, urban %, or CO₂. Estimate by MLE
       and Bayesian MCMC, with GEV/GLO comparison. Use profile-likelihood or posterior
       intervals, a likelihood-ratio test and AIC/BIC against the stationary model, and
       reject the nonstationary model unless it is clearly supported.
3. [ ] **Covariate models with physically meaningful drivers** (ENSO/PDO/AMO indices,
       basin precipitation, impervious fraction) are preferred over time as a covariate,
       because time trends extrapolate without bound.
4. [ ] Report **design-life risk** rather than a single "return period" under
       nonstationarity: the probability of ≥1 exceedance over an N-year service life, and
       expected waiting time (Salas & Obeysekera; Read & Vogel).

### 6.3 Future flood quantiles

Build the **general, nationally applicable framework first (6.3.1)**. Then add
**state-specific guidance (6.3.2) one state at a time, as each state is developed in the
§3.2 waves**. Never add state guidance ahead of that state's regression work.

#### 6.3.1 General framework (build first, applies everywhere)
Recommended approaches, most defensible first:
- [~] [#36](https://github.com/pinhead001/flowfreq/issues/36) **Change-factor ("delta") scaling of B17C/RRE quantiles.** Use a pluggable
      `ChangeFactorSet` with per-AEP multipliers, scenario, horizon, source citation, and
      applicable geography. The first factor sets are national/federal sources only: FHWA
      HEC-17, NCHRP 15-61 guidance, and NOAA Atlas 15 future precipitation once released,
      mapped to flow through a documented precipitation-to-flow elasticity. This is the
      simplest option to review and should be the default.
      *Substantive:* the framework (`future_flow.py`), the `data/future/*.factors.json`
      loader (`available_factor_sets`), and a review of the national sources against the
      primary documents (`data/future/national_sources.json`, `docs/FUTURE_FLOW_GUIDANCE.md`;
      #92). The issue stays open. HEC-17 and NCHRP 15-61 give methods and single-site examples, **not tabulated national
      factors**, so no national set ships; NOAA Atlas 15 Volume 2 is unpublished (planned
      2027). Revisit then. NCHRP 15-61's mechanical per-site procedures are implemented
      (`ensemble_ratio_summary`, Ch. 6; `regression_change_factors`, Ch. 7;
      `index_flood_projection`, Ch. 8), each reproducing the Guide's worked example.
- [ ] **Regression space-for-time.** In RREs whose explanatory variables include
      precipitation or temperature, substitute downscaled projected values (e.g.,
      LOCA2 / CMIP6 ensemble). Report the ensemble spread, not only the median, and flag
      it when projected values fall outside the equation's calibrated range, which is
      common.
- [ ] **Nonstationary-model projection** (§6.2 #2/#3) by extrapolating covariates to a
      horizon. Allow this only with a covariate projection from an external source, never by
      extrapolating a fitted time trend by itself.
- [~] **Rainfall-runoff pathway** (continuous simulation or design storm with future IDF
      curves). This is out of scope for the library core; provide an interface to accept
      simulated annual-maximum series and run B17C on them.
      *Substantive:* `flowfreq.simulated_flows` takes simulated daily flows by run, fits both periods
      and summarises the ratios; it reads the UW/OSU Columbia dataset. No published table reproduced yet.
- [ ] Uncertainty accounting that combines sampling (EMA CI), model (regression SEP), and
      climate-ensemble spread. Present these separately and never collapse them into one
      number without showing the parts.
- [~] Output labeling: every future-condition quantile carries scenario, horizon, method, and
      source, and is visually distinct from the regulatory B17C value in plots and reports.
      `apply_change_factors` keeps `regulatory_flow_cfs` and `future_flow_cfs` as separate
      columns, and `FutureQuantiles.provenance` carries scenario, horizon, citation, level and
      legal status. Nothing in `plots.py`/`report.py` renders it yet.
- [~] **Precedence rule:** a state factor set, when present and applicable, overrides the
      national default. The override is always recorded in provenance, and the national
      result is still reported alongside it for comparison.
      `future_flow.select_factor_set` implements the override (and raises if two state sets
      apply), and `FutureQuantiles.provenance["overrode"]` records it.
      `apply_with_precedence` produces the national result alongside a state override,
      labelled (`FutureQuantiles.national`, `national_*` columns, `provenance["basis"]`).

#### 6.3.2 State-specific guidance (added per state, during its wave)
For each state, as part of its definition of done in §3.2:
- [ ] Survey the state DOT drainage/hydraulics manual, the state water-resources or
      environmental agency, the state climate office, and any USGS/state cooperative
      future-flow study.
- [ ] Record the findings in `docs/FUTURE_FLOW_GUIDANCE.md`, one section per state, with
      these fields: source and citation, legal status (required, recommended, or
      informational), method type (multiplier, projected-precip regression, or
      simulation), scenario, horizon, and applicable geography.
- [ ] Where the guidance is quantitative, encode it as a `ChangeFactorSet` under
      `flowfreq/data/future/` with a test reproducing one published example.
- [ ] Where the guidance is qualitative only, record it as text, and have outputs cite it
      without inventing numbers.
- [ ] Where no guidance exists, record "none published as of <date>". The national default
      then applies and is labeled as such.

---

## 7. Validation and QA program

- [~] **Per-state at-site validation** (Washington done: `docs/STATEWIDE_WA.md`): re-run B17C on each state report's gage appendix and
      compare quantiles. The expected tolerance is small but non-zero, because record
      lengths differ from the report's data cutoff, so compare against the report's cutoff
      year.
- [~] **Per-state regression validation:** worked examples (§3.2). Done for the ten
      transcribed states (Wave 1 and Wave 2). Each state's tests reproduce the report's
      worked examples or per-gage estimates and compare every equation with live NSS.
- [~] **Transposition LOOCV** per region (§5.2). Waves 1 and 2 done for the drainage-area
      ratio (`docs/WAVE_QA_W1_W2.md`, `docs/wave_qa/dar_loocv_by_region.csv`).
- [ ] **Nonstationarity methods** validated against published USGS/USACE case studies
      (e.g., USACE NSD tool outputs on the same record).
- [x] Golden-file regeneration tooling analogous to `tools/gen_fortran_golden.py` for the
      regression library snapshot. `tools/snapshot_nss.py` (#47) writes dated snapshots to
      `data/nss_snapshots/` and prints a diff against the previous one;
      `tools/gen_regression_coverage.py` regenerates `docs/REGRESSION_COVERAGE.md`.
- [x] CI: offline tests always; `requires_network` live checks (NSS, Water Data API) on a
      scheduled workflow, not on every push: `.github/workflows/live.yml`, Mondays, with
      outages reported as skips (`tests/live_outage.py`).

---

## 8. Packaging, data management, docs

- [ ] Data-size budget: regression library JSON (small), region polygons (large). Consider a
      separate `flowfreq-data` package or a lazy download with checksum pinned to the
      library version.
- [ ] Data versioning and a `flowfreq.data_versions()` report embedded in every output's
      provenance.
- [ ] Vignettes: "Ungaged site in state X", "Gage-to-ungaged transposition",
      "Stationarity screening", "Future-condition quantiles with change factors".
- [ ] API-stability policy for the new modules; mypy-enforced by default (see
      `pyproject.toml` override list).
- [ ] Coordinate pin bumps with `pinhead001/flowfreq-app` as each phase ships.

---

## 9. Suggested sequencing

| Phase | Scope | Unblocks |
|---|---|---|
| A | §1.1 Water Data API migration, gage catalog; §1.3 regional-skew table schema | Everything |
| B | §3.1 equation schema + NSS snapshot tool + offline evaluator; §3.2 matrix generated | Regression everywhere |
| C | §1.2 region polygons + watershed polygon; §3.1 multi-region, prediction intervals | Correct region selection |
| D | §2 App. 9 weighting, App. 8 record extension; §5.1 regression-weighted DAR | Full ungaged workflow |
| E | §4 `estimate_at_site`, proven end to end on the **WA pilot** | The per-state template |
| F | §6.1 stationarity detection + report; §6.3.1 general future-flow framework | Default screening; national future-flow default |
| G | **State rollout by wave** (§3.2): 1 Columbia → 2 Colorado → 3 West coast/Pacific → 4a–d Mississippi → 5 East coast → 6 Territories. Each state includes its §6.3.2 guidance. | "Supported" status per jurisdiction |
| H | §6.2 nonstationary models; §3.3 GLS toolkit, ROI, geostatistics | Gap-filling and research |

**Current order (2026-10-21):** items serving the methow-flow analysis come first: §2's
quantile variance and Appendix 9 weighting, §1.2/§5.2 nested-gage finding, and §5.1's
regression-weighted and two-gage transfers. `TODO.md`, "Priorities for methow-flow",
holds the full ordering.

Phases A–E are the critical path to the first supported state. F can proceed in parallel
because it depends only on peak data, which already exists. G is the long tail: it is
mostly data work per state, once the machinery exists.

---

## 10. Tracking: roadmap file vs. GitHub issues vs. PRs

- **This file is the plan.** Land it on `main` through one docs-only PR, so everyone
  reviews and works from the same version.
- **GitHub issues are the execution tracker.** Create them just in time, not all up front:
  - One **milestone per phase A–F** and **one per wave**.
  - One issue per roadmap item in the current phase.
  - One issue per state, created when its wave starts, using a template that copies the
    §3.2 definition-of-done checklist. Creating 56 issues today would mostly produce
    stale tickets.
- **Each issue is closed by its own PR.** Keep each PR to roughly one item or one state, so
  it stays reviewable and CI stays green.
- **Avoid two sources of truth for status.** When an item gets an issue, replace its
  checkbox here with the issue link and let the issue carry the status. Update this file
  only when the *plan* changes.
