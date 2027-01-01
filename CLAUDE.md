# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**FlowFreq** is a Python library for hydrologic frequency analysis with USGS data retrieval and
Bulletin 17C flood frequency analysis. It has a native Python EMA implementation, validated
against the USGS Fortran reference that is vendored into this repository.

**Reference implementation:** `vendor/peakfqr/` — the USGS `peakfq` R package v8.1.0 (CC0),
containing the authoritative Fortran EMA code. Read `vendor/peakfqr/src/emafit.f` for the
computation and `vendor/peakfqr/R/fortranWrappers.R` for call conventions. It is a verbatim
reference copy: **do not edit anything under `vendor/`**, since a change there silently
invalidates every comparison made against it.

There is no PeakfqSA binary. Earlier work assumed one existed and built `flowfreq/peakfqsa/`
as a subprocess wrapper around it; that premise was wrong, and the subsystem has been removed
— it was mock-tested only and its `requires_peakfqsa` tests collected nothing. What it
contributed to validation now lives in `flowfreq/validation/reference.py`, pointed at
references that exist. The f2py bridge in `flowfreq/peakfqr/` is the only working route to
the reference implementation. `AGENT_BUILD_INSTRUCTIONS_Claude.md` is the original build
brief and explains that history.

## Repository Layout

Everything lives in this repository; there is no external workspace to consult.

```
flowfreq/            the library (flat package, NOT src/flowfreq/)
├── peakfqr/         f2py bridge to the vendored Fortran (built, gitignored)
└── validation/      comparison engine, benchmarks, reports, reference loaders
vendor/peakfqr/      USGS peakfq 8.1.0 reference — Fortran, R, test data (do not edit)
build_fortran/       f2py build script and .pyf signature file
tools/               gen_fortran_golden.py — regenerates parity golden files
config/             agentops config (agents.toml, agy-settings.json); run.bat runs it (docs/AGENTOPS.md)
tests/fixtures/      shared fixture data (Big Sandy, HU02, Wyoming/Montana, peakfqr respec)
tests/fortran_parity/  native-vs-Fortran parity suite and committed golden files
```

The Streamlit application is no longer in this repository. It lives in
[pinhead001/flowfreq-app](https://github.com/pinhead001/flowfreq-app) and consumes
this library as a pinned dependency, so a change here reaches it only when that
repo bumps its pin.

## Build & Development Commands

```bash
pip install -e ".[dev]"

# Full suite. ~380 s with the Fortran extension present, measured 2026-11-19 on a Windows
# developer machine (CPython 3.12; 5786 passed, 6 xfailed, plus the 2 Windows-only strict
# xfails described under Validation Status). On 2026-10-31 it was ~225 s (4018 passed).
# About 130 s of it is live emafitpr calls in the vendored Fortran;
# test_fixed_threshold_live.py alone takes ~100 s (80 s of it in
# test_regional_weighting_inputs_match). The native code accounts for very little of it.
# `make test-quick` leaves that one out (it is marked `slow`; ~290 s); CI and `make test` run it.
# `pytest --durations=12` lists the slow ones; outside tests/fortran_parity the slowest is
# test_regression_gls.py::test_known_model_error_variance_recovered at ~14 s.
# History, same machine: ~200 s at v0.9.0 (1970 tests), then ~340 s (absent) / ~880 s (present) at
# 0.10.0, because #81 made the EMA fixed point iterate as p3est_ema does (Big Sandy 13 -> 45
# iterations, a 6000 cfs FIXED threshold 100 -> 827). Each iteration costs one m_p3 per
# censored group, and m_p3 is a 50-digit mpmath incomplete gamma. The perf fix that
# followed changed no results and no iteration counts. The incomplete gamma runs its loops in
# fixed-point integers and gets P(a+k, x) by recurrence; var_emab's regmoms grids are cached
# apart from the AEPs; MGBT's integrand skips scipy.stats' wrappers. Profile before
# assuming the fixed point is the problem again: it is cheap per iteration now, and
# _lower_gamma_reg / var_emab are where a cold fit's time goes. A single cold
# run_analysis() with a regional skew supplied costs ~0.5-1.5 s.
pytest tests/ -v

# What CI actually runs -- the same thing. The marker selection lives in
# pyproject.toml's addopts, so a bare `pytest` is the CI selection.
pytest tests/

# Build the Fortran extension and check the golden files against it. CI runs
# this too, in its own job (gfortran + meson). The parity tests read committed
# golden files and pass without it.
make parity

# Regenerate golden files after changing anything under vendor/peakfqr
python tools/gen_fortran_golden.py

black flowfreq/ tests/ && isort flowfreq/ tests/

# mypy over flowfreq/. A separate CI job (`ci / lint`) from the black/isort
# check, and easy to miss: this command list ran black+isort+pytest for a
# while with no mention of it, which is exactly how v0.7.0 shipped ten mypy
# errors in transpose.py/qppq.py straight to main without anyone running it
# locally first -- pytest was, and stayed, fully green throughout. No module
# is exempt any more (pyproject.toml [tool.mypy] has no overrides), so a new
# module is checked from its first commit.
mypy flowfreq/

# make check == lint (black --check + isort --check-only) + typecheck (mypy) + test,
# in CI's exact order -- the one command that actually reproduces the `ci / lint`
# and `ci / test` jobs together.
make check
```

**Reproduce CI faithfully.** Two traps have both cost a red build:

- `python -m pytest` puts the working directory on `sys.path`; CI runs the `pytest` console
  script, which does not. The `test`, `cov`, `test-all` and `parity` targets set
  `PYTHONSAFEPATH=1` for you; invoking pytest by hand, set it yourself.
- CI tests Python 3.11–3.14 (see Python Compatibility below). A green run on one interpreter
  says nothing about the others -- fixture plumbing and dependency behavior can both diverge
  across the matrix, which is why all four are tested rather than assumed from one.

**Prefer the `make` targets to the bare commands above**, and on Windows treat them as the
only supported route. Four things differ there. The last three the Makefile handles; the
first is on you at every invocation:

- **Run make with the virtualenv on PATH** — activate it, or go through a runner that does
  (`uv run make check`). The Makefile invokes `python`, and a bare `python` in `cmd.exe`
  resolves to the Microsoft Store shim rather than the venv's interpreter when nothing has
  put the venv on PATH. The failure names the wrong problem — `No module named black`
  against a `WindowsApps\...` path — which reads as a missing package but is the wrong
  interpreter, so reinstalling the package cannot help. Passing `PYTHON=<venv>\python.exe`
  covers every target that only needs the interpreter, but not `fortran` or `parity`:
  `build_fortran/build.py` locates meson with `shutil.which`, a PATH lookup, and meson is
  normally pip-installed into the venv — so with the venv off PATH it exits
  `ERROR: meson not found on PATH` however correct the interpreter is.
- `make` is not installed by default (`winget install ezwinports.make`), and its recipes run
  through `cmd.exe`, which cannot parse Unix inline env-var syntax. Both variables are
  therefore set with `export`, which make applies itself rather than handing to a shell.
- `PYTHONUTF8=1` is exported globally. Eleven files under `flowfreq/` and `tests/` contain
  non-ASCII characters; without UTF-8 mode isort cannot encode them to cp1252, reports
  "Unable to parse file", and **skips the file** — `isort --check` then passes without
  having checked it. Linux CI defaults to UTF-8 and never sees this. Note that a
  `Skipped N files` line in isort's output is unrelated: that is its default skip list
  catching `.venv` and similar, and it appears with or without UTF-8 mode. The signal is
  the "Unable to parse" warning, not the count.
- Install the dev tooling with `pip install -e ".[dev]"`, never by naming packages. The
  extra pins `black>=24.0,<27`. CI installs the newest black in that range (26.10 on
  2026-11-19) and a venv keeps whichever it was built with (24.10 on the main development
  machine). The two can disagree: on 2026-11-19 a local `make lint` passed and `ci / lint`
  failed, because black 26 wants a trailing comma after a lone wrapped parameter that black
  24 leaves alone (black 24 accepts the comma once it is there). `ci / lint` is the
  authority. Lint covers `flowfreq/`, `tests/`, `tools/` and `build_fortran/`.
- **New code must parse on Python 3.11.** A venv on 3.12 or later accepts a nested
  same-quote f-string (`f"{d["k"]}"`), which 3.11 rejects; one reached a PR on 2026-11-18
  and failed `ci / test (3.11)` and `ci / Fortran parity`. Local pytest cannot see it.
- **Do not chain a commit after `pytest ... | tail`.** The pipeline's exit status is
  `tail`'s, so `&& git commit` runs on a failing suite. Redirect to a file and test `$?`.

## Branches and Releases

`main` carries the next minor release as a `.dev0` version (currently `0.35.0.dev0`), so
`flowfreq.__version__` shows whether a session is running development code or a release.
Patch releases for the current minor line come from `release/0.34.x` (cut at `v0.34.0`): branch
a fix from it, PR it there, and tag `v0.34.N` on that merge commit. Port the fix to `main` as
well. If `origin` doesn't have that branch yet (the owner pushes `release/*`; a hook blocks it for
agents), cut it from the tag, `git switch -c release/0.34.x v0.34.0`, never from `main`, which
carries the next minor's unreleased work. Earlier `release/0.N.x` branches are kept for reference.
Version bumps are hand edits of `pyproject.toml` in the release PR and the following dev-bump PR;
there is no bump tool.
Downstream projects (methow-flow, flowfreq-app) pin release tags such as
`flowfreq @ git+https://github.com/pinhead001/flowfreq@v0.28.1`, so work on `main` never
reaches them. Never move or delete a pushed release tag.

## Agent ops (Claude lead + agy delegates)

Multi-agent development as in flowfield2d: the lead writes failing tests on `spec/<id>` and a
card in `.agentops/cards/`; `agy` implements it headless in a worktree (`card/<id>`); the lead
reviews (`.claude/agents/reviewer.md`) and opens the PR. Tool: the shared `agentops` package
(`D:/a/agentops`, `pip install -e` into `.venv`; not a flowfreq dependency), config
`config/agents.toml`, delegate rules `AGENTS.md`, procedure `docs/AGENTOPS.md`.
`run.bat gov next` says what to do (`bash tools/agentops.sh ...` is the same from bash);
`run.bat usage` reports the Claude meter and agy tokens per quota pool; `cards show`/`diff`,
then `cards accept` (archive) or `cards reject --reason`, after review. The governor profile
(`pro`, `max`, `overnight`) sets when teammates/workflows are allowed. `config/agents.toml` is
committed with `profile = "pro"`; `gov profile <name>` overrides it for one machine in the
gitignored state directory and never touches the committed file.

**Design first.** Write a design in `docs/superpowers/specs/` before the first test when a change adds
a public function, stores numbers from a new source, or changes a default. A fix, a single-function
refactor and a data correction with a citation need none. Twenty lines will do; it must have intent,
non-goals, acceptance from a published source, and review focus (`docs/superpowers/README.md`). The
lead may waive it by saying so in the PR description. What the owner decides goes in
`docs/DECISIONS.md`, not TODO.md.

## Python Compatibility

flowfreq supports Python 3.11–3.14.

Python 3.9 and 3.10 are not supported.

Do not introduce syntax or standard-library features that prevent
support for Python 3.11 unless explicitly approved.

When changing dependencies, verify compatibility across all supported
Python versions.

CI should test the supported Python matrix.

## Architecture

- **`core.py`** — data structures (`PeakRecord`, `FlowInterval`, `EMAParameters`,
  `FrequencyResults`, `LowFlowResults`), enums, LP3 utilities (`kfactor`,
  `grubbs_beck_critical_value`, `log_pearson3_*`, `compute_ci_lp3`)
- **`bulletin17c.py`** — `FloodFrequencyAnalysis` (ABC), `MethodOfMoments`,
  `ExpectedMomentsAlgorithm`, `Bulletin17C` (facade), and the MGBT three-sweep
- **`bulletin17b.py`** — `Bulletin17B`, the superseded 1982 procedure, for comparison with 17C,
  and `bulletin17b_kwargs` (its inputs from NWIS peaks and codes). Nothing computes it unless
  asked: the class, a `b17b_ffa` section, or a `comparison` with a `b17b_ffa` estimate. Whatever
  shows its numbers says "Bulletin 17B (superseded)"
- **`fortran_engine.py`** — the vendored `emafitpr` as a selectable engine (`engine="fortran"`)
- **`workflow.py`** — `run_ffa` / `compare_engines` entry points, `peak_code_kwargs`
- **`usgs.py`** — `USGSgage` retrieval (peaks, daily, instantaneous, paired flow+stage),
  `GageAttributes`
- **`waterdata.py`** — USGS Water Data OGC API client: `request` (API key, 429/503 backoff),
  instantaneous and daily values
- **`peak_sources.py`** — peak-data backends (`waterdata-ogc` default, `nwis-legacy`, and `hydat-geomet` for
  Water Survey of Canada stations: cfs from m3/s, calendar years marked in a `year_basis` column, HYDAT's symbol
  in `source_symbol`)
- **`daily_sources.py`** — daily mean flows from other agencies in `download_daily_flow`'s frame: `hydat-geomet`
  for Water Survey of Canada stations (cfs from m3/s, HYDAT's symbol in `source_symbol`, nothing dropped for it)
- **`wsc.py`** — Water Survey of Canada gages: `WSCGage`, `open_gage` (USGS or WSC by the number's shape), HYDAT's
  station list and regulation flag (`data/hydat_stations.csv.gz`, rebuilt by `tools/build_hydat_stations.py` from the
  quarterly SQLite file), `require_unregulated`, `water_year_daily_maxima`, `instantaneous_peak_ratios` (peaks far
  above their day's mean flow, flagged and never dropped)
- **`wsc_basins.py`** — a WSC station's drainage polygon from ECCC's basin polygons (archives not shipped; `basin`,
  `read_basins`), its area and centroid; refused where the area is over 5 percent from HYDAT's gross area;
  `class_areas` (land cover classes inside the basin), `elevation` (median and mean, MRDEM-30) and
  `mean_annual_precipitation` (ClimateNA 1961-1990, a file the caller downloads); the last two match BC's bulletin
  within 1.3 percent at five stations and feed `regression.british_columbia.estimate_at_station`; `zone_shares` (a basin's share in each polygon of a layer)
  gives BC's region, the dominant ecoprovince (`region_of_basin`). They need the
  `basins` extra, `rasterio`, imported only when called and not installed in CI. Ontario's lake and wetland area is
  not reproduced by any grid tried (`docs/CANADA_BASIN_CHARACTERISTICS.md`)
- **`crosswalk.py`** — USGS-WSC boundary pairs (`data/usgs_wsc_crosswalk.csv`, eleven pairs, each with its shared-peak
  or shared-day counts; `tools/build_crosswalk.py` rechecks them) and `paired_peaks`, the two records side by side, never merged
- **`peak_codes.py`** — NWIS peak qualification codes → B17C treatment (peakfq's `siteQT`)
- **`psf.py`** / **`psf_convert.py`** / **`watstore.py`** — PeakFQ `.psf` reader, `.psf` →
  `Bulletin17C` arguments, legacy WATSTORE peak-file reader
- **`regulation.py`** — regulation/urbanization screen (GAGES-II + peak code 6) and the
  regulated-record refusal
- **`catalog.py`** — national gage catalog (`data/gage_catalog.csv.gz`), `search` by station number or name
- **`regional_skew.py`** — verified regional skew by state, HUC or location;
  **`skew_study.py`** — B-WLS/B-GLS regional skew development (`station_table`, `peak_correlations`,
  `fit_from_table`: a study from peak records; a derived skew is never shipped, DECISIONS 2026-12-28)
- **`regression/`** — offline regional regression equations: `equations` (schema,
  evaluator, prediction intervals), `library` (per-state JSON, status definitions),
  `jurisdictions` (the 56 jurisdictions and their waves), `nss` (NSS equation parser),
  `oregon` / `montana` / `nevada` (state-specific procedures), `gls` (GLS regression fitting), `nss_library` (NSS snapshots as libraries), `newfoundland`, `ontario`, `british_columbia` and `new_brunswick` (the provinces' own
  equations, libraries of their own in `data/regression/canada/`, m3/s and km2, region given by the caller; BC's and
  New Brunswick's are daily or N-day mean flows, not instantaneous peaks), `canada` (`coverage()`: which of the
  thirteen provinces and territories has equations here, and where; `estimate(code, ...)` reaches them by code), `border` (the systematic differences
  between neighboring states' equations near their border, from `tools/border_qa.py`)
- **`streamstats.py`** — StreamStats delineation, basin characteristics, NSS estimates
- **`transpose.py`** / **`qppq.py`** / **`donor_similarity.py`** — transposition to ungaged
  sites, QPPQ daily transfer, donor screening and ranking by basin similarity
- **`gage_weighting.py`** — Bulletin 17C Appendix 9 weighting of at-site and regression
  estimates by inverse variance (`confidence_limits["variance_log"]`, peakfq's `var_est`)
- **`nesting.py`** — flow-connected gage pairs from StreamStats polygons and NLDI navigation
- **`transfer_variance.py`** — variance-based weighting of gage transfers against the
  regression: pair-fitted dissimilarity variance, GLS blend, derived area-ratio band,
  leave-one-out coverage
- **`monthly_transfer.py`** / **`duration_transfer.py`** — monthly mean/median flow statistics, and median annual duration quantiles (q10, q50, q90), with sampling covariance, runoff-volume gage pairs for `fit_dissimilarity`, the GLS blend and leave-one-out
- **`future_flow.py`** — future-condition change-factor framework
- **`simulated_flows.py`** — change factors from simulated daily flows: each run's future quantile over its own
  baseline quantile (Bulletin 17C on both periods), the ensemble mean and the range across runs; `read_crcc` reads the
  UW/OSU Columbia River Climate Change dataset (37 GB, not shipped). Daily means, not instantaneous peaks
- **`aep.py`** — `same_aep` / `match_aep`: pairing AEPs that two sources write differently (0.67 in a Bulletin 17C fit, 0.667 in a regression report). Anything that pairs AEPs from two sources goes through it, never `==` or a `1e-9` tolerance
- **`ungaged.py`** — `estimate_at_site` / `estimate_from_characteristics` / `assemble`: the regional regression at a site, with region selection, overlap rules, cautions and provenance
- **`statewide.py`** — Bulletin 17C at every catalog gage of a state (`run_state`, a refusal is a row with its
  reason), `run_province` for a province's HYDAT stations (station skew, regulated stations refused), `flowfreq statewide CODE --province`, `compare_with_published` and `beside_regression` (a regional estimate beside each fit); `flowfreq statewide`
- **`record_floods.py`** — a flood estimate against the largest recorded floods nearby: WSP 1887 Table 1
  (`data/record_floods.csv`) and every catalog gage's largest peak (`data/gage_peak_maxima.csv.gz`, rebuilt
  yearly by `tools/build_record_maxima.py`); warns, never corrects, and "not compared" is not a pass
- **`mixed.py`** — mixed populations: seasonal maxima from daily flows, and the probability union of
  per-population curves (OFR 78-352). No confidence limits
- **`design_flows.py`** — design flows as a stepped inflow series for a hydraulic model (CSV and JSON);
  `flowfreq design-hydrograph`
- **`validation/method_loo.py`** — leave-one-out comparison of the ungaged-site methods on one gage network
- **`alt_distributions.py`** — `fit_ln3` (three-parameter lognormal, maximum likelihood as Environment Canada's CFA,
  an upper bound at negative skew), `fit_gev` (maximum likelihood or L-moments; shape positive for a heavy tail) and
  `compare_distributions` (their quantiles beside a Bulletin 17C result). For
  Canadian review; nothing computes it unless asked, and every label names the distribution
- **`alberta.py`** — Alberta Transportation's runoff-supply bound on peak flow (`q = d / (3.6 Tp)` times area, the
  depth read from the department's map by the caller). An upper bound with no probability, not a T-year flood
- **`peak_extension.py`** — record extension of annual peaks from an index gage (Bulletin 17C Appendix 8: Matalas-Jacobs moments, effective record length, the MOVE line); `record_extension.py` is MOVE.1 for daily flows
- **`naturalize.py`** — naturalization add-back of upstream diversions (caller-supplied rates, return fractions, seasons)
- **`stationarity.py`** — Mann-Kendall (Hamed-Rao), Sen's slope, Spearman, Pettitt, CUSUM and Lombard screening of annual series; field significance (FDR/Walker, block bootstrap); change-point attribution (peak codes, NID dams, NLCD impervious); peaks-over-threshold count trends; `stationarity_report` (one-page figure and Markdown); mixed-population seasonality screen
- **`ice.py`** — ice events: winters, event counting with gap merging, cold-air days, gauge `ICE`
  qualifiers, gauge-versus-air QA/QC; behind `flowfreq ice-events`, every threshold a required option
- **`ghcn.py`** — NCEI daily TMIN/TMAX (`fetch_ghcn_daily`) through `waterdata.request`, without the USGS key
- **`lowflow.py`** / **`regime.py`** / **`subdaily.py`** — low-flow frequency, flow-regime and
  sub-daily metrics
- Reports (`reporting/`, `mcp_server.py` / `flowfreq-mcp`, `report.py` / `HydroReport`) moved to
  [pinhead001/flowfreq-report](https://github.com/pinhead001/flowfreq-report) in 0.35.0, with their
  history. Nothing here may import it: flowfreq-report depends on flowfreq, not the reverse
- **`hydrograph.py`**,
  **`freq_plot.py`** (`plot_annual_peaks`, the frequency curve), **`flowio.py`**, **`cli.py`**

## Data Sources

The USGS Water Data OGC API (`api.waterdata.usgs.gov`) is the default backend for annual
peaks (#63/#70), instantaneous values (#77) and daily values (#79), each switched behind a
live parity test against legacy NWIS. Every call goes through `waterdata.request` (#84): it
sends an `X-Api-Key` from `USGS_API_KEY` or `waterdata.set_api_key()`, and retries HTTP
429/503 with `Retry-After` or exponential backoff. Without a key the API allows 1000
requests/hour per IP. Legacy NWIS remains available with `backend="nwis-legacy"`. On the OGC
backend an IV `ts_id` is the 32-hex `time_series_id`, not the NWIS DD number, and
`peak_date` is a UTC date. NCEI daily summaries (`ghcn.py`) go through `waterdata.request` too,
with `send_api_key=False`, so the USGS key is never sent to NCEI. `waterdata.request` also
retries a dropped connection, a 502 and a 504: these are reads of stored data. Canadian annual peaks
(`peak_sources.HydatGeometBackend`, ECCC's GeoMet API at `api.weather.gc.ca`, no key) take the same route. So do Canadian
daily flows (`daily_sources`). GeoMet's pages overlap unless the request sends `sortby`: any request there that can
exceed one page (10,000 rows) must sort, and should refuse a repeated key.

**StreamStats is the opposite case, and USGS blocked this machine's address over it once
(issue #365).** Its delineation, basin-characteristics, NSS `bylocation` and NSS
`Scenarios/Estimate` requests make the server compute, and it goes on computing after the
client gives up. So in `streamstats.py` each of those goes through
`_request_with_backoff(..., retry_abandoned=False)` with a timeout of at least
`COMPUTE_TIMEOUT` (200 s): it is retried only on a connect timeout or a 503, where the server
cannot have started. `bylocation` calls also run one at a time per process. The batch
functions and `tools/border_qa.py` stop at the first 403 or 429 and after three service
failures in a row. Give any new request that makes StreamStats compute the same treatment,
and never loop over sites against it without those stops. A basin StreamStats warns "... MAY
BE INACCURATE" about (it crosses into Canada or Mexico) is refused unless the caller passes
`allow_inaccurate=True`, which withholds the characteristics the warning names.

## Conventions

- Run `black` and `isort` before every commit; CI lints `flowfreq/` and `tests/` only
- Type hints on all signatures; NumPy-format docstrings on public API
- No bare `except:`; no `print()` in library code — use `logging.getLogger(__name__)`
- Tests for every public function (happy path + one error case minimum)
- All data in log10 space when interfacing with Fortran conventions
- **Notation in docs, docstrings and comments.** A flow-duration quantile is a lowercase q:
  q10, q50, q95 is the daily flow equaled or exceeded on 10, 50, 95 percent of days. Flood
  quantiles keep the capital (Q2, Q100, Q1%) or are given as AEP in percent. The case keeps
  an AEP-indexed value from being read as a duration-indexed one, which `_require_kind`
  enforces in code. Identifiers and column names are unaffected.
- **Known-failing tests are `xfail(strict=True)`, never skipped or hidden behind a widened
  tolerance.** Strict means the build fails the moment one starts passing, which is the alarm
  you want. Do not add one without saying so.

## Fortran Reference

`emafitpr` in `vendor/peakfqr/src/emafit.f`:

- Inputs: n, ql, qu, tl, tu (all log10), dtype, reg_M/mse, reg_SD/mse, r_G/mse, gbthrsh0,
  pq, nq, eps, wght_opt_n
- Outputs: cmoms(3,3), yp, ci_low, ci_high, var_est, as_G_PRL_o, Wdout, MGBT results
- Call pattern: `vendor/peakfqr/R/fortranWrappers.R::emafit()`; interval construction:
  `vendor/peakfqr/R/readInputs.R::siteQT()` (every year in range gets a row; a year with no
  peak is censored at the *lower* threshold; `dtype` is 1 only for the USGS historic flag)
- Skew MSE encoding: 0 = generalized (no error), <0 = generalized (MSE = −value),
  >0 = weighted, >1e10 = station-only
- MGBT encoding: `gbthrsh0 <= -6` computes MGBT, `> -6` uses it as the threshold
- Weight options: 1=HWN, 2=ERL, 3=INV
- Build note: `build_fortran/build.py` **must** pass `_emafort.pyf`. Without it f2py wraps
  every symbol including QUADPACK's `dqag`, whose callback wrapper does not compile.

## Validation Status

`tests/fortran_parity/` compares the native EMA against committed golden files generated from
peakfq 8.1.0. The `var_mom` port (TODO.md P3) is complete — ADJE's censoring bias adjustment,
`detrat` (the Halloween determinant ratio), the at-site EMA moment iteration on censored
intervals, and the confidence-interval shape (`flowfreq._var_emab.var_emab`, Cohn's
inverse-Gaussian-quadrature method) are all ported and wired into `Bulletin17C`. On the parity
sites this reproduces peakfq 8.1.0 to within measurement noise: weighted skew to 2.4e-6 on Big
Sandy, confidence bounds within 0.06% at every AEP tested, asymmetry ratio within
0.0007-0.0022 of peakfq's own.

**Beyond the golden files: all 24 WY/MT stations** in
`vendor/peakfqr/inst/testdata/wymt_ffa_2022A.psf` now run natively (through `psf_convert`)
and match a live `emafitpr` call on the same inputs. What it took, by PR:

- every perception-threshold period applied per year, as `siteQT` does (#61);
- the exact Pearson III inverse for LP3 quantiles (#62);
- the B17B at-site skew-MSE switch when MGBT finds low outliers (#64, below);
- zero-flow rows, the `gbtmin` censoring bound and the exact MGBT cutoff (#66);
- interval peaks (codes 4/8) and upper perception thresholds (#72);
- confidence bounds interpolated between ±`skewmin` at near-zero skew (#74);
- the EMA fixed point iterating as `p3est_ema` does (#81): at-site skew to 1e-10 and
  quantiles to ~1e-5 % (the near-zero-skew stations 06328100 and 06329350 to 5e-4 % and
  0.012 %).

#90 then added historic interval peaks (code 7 with 4 or 8, `historical_interval_peaks`),
the one `siteQT` construct still refused. No vendored record has one, so it is checked
against live `emafitpr` on a synthetic record
(`tests/fortran_parity/test_historic_interval_peaks_live.py`).

`FrequencyResults.n_low_outliers` is peakfq's `gbnlow` on both engines (#88): every EMA row
`gbtest` recodes below the cutoff. MGBT's own count of flagged peaks is `n_mgbt_outliers`.

The strict xfails, from `grep -rn -A1 "xfail(" tests/` (the marker spans lines, so a
one-line `grep "xfail(strict=True"` finds only docstrings):

- `tests/validation/test_big_sandy.py`: four comparisons against the 2012 PeakfqSA manual
  (quantiles at AEP 0.99 and 0.995, confidence bounds at 0.01 and 0.02). That reference is not
  reproducible by peakfq 8.1.0 (see Test Data).
- `tests/fortran_parity/test_fixed_threshold_live.py` (`requires_fortran`, from #81), two
  places where `emafitpr` itself is the problem:
  - `test_weighted_skew_matches_emafitpr`: a synthetic record with a FIXED 300 cfs threshold
    and at-site skew 0.056. `emafitpr`'s weighted skew is ill-conditioned there, because
    `mP3`'s incomplete gamma rounds at 1e-3 for skews of a few thousandths. Native -0.0037
    sits inside the Fortran's own 1e-5-perturbation band of -0.0073 to -0.0003.
  - `test_big_sandy_6000_weighted_skew_matches`: Big Sandy's systematic record with a
    6000 cfs FIXED threshold (29 of 44 censored). `emafitpr`'s `MN2MVARB` stops after 100
    Newton iterations without converging and returns that iterate unflagged. Its ADJE
    `as_G_mse` is 2.74 against 0.064 at the true root, giving weighted skew -0.281 (peakfq)
    vs -0.166 (native). The at-site fit agrees to 5e-8.
- `GOLDEN_TOOLCHAIN_ONLY` (Windows only): the two bit-exact golden reproductions described
  at the end of this section.
- `tests/test_bulletin17b_peakfq.py`: Bulletin 17B against printed PEAKFQ output (PeakFQ 5's
  Big Sandy run in TM 4-B4, and PEAKFQ 2.3's five examples in its 1998 draft manual; fixtures in
  `tests/fixtures/b17b/peakfq5/` and `peakfq23/`). Strict xfails where PEAKFQ is not reproduced
  to the printed digit: confidence limits and PeakFQ 5's expected probability (PEAKFQ's
  approximate normal and t deviates; the `*_with_approximate_deviates` tests reproduce them),
  two Big Sandy B17B rows (PeakFQ's map skew carries unprinted digits), PEAKFQ 2.3's
  conditional probability adjustment and expected-probability column (cause not found), and two
  high-outlier thresholds off by about one single-precision step.

- `tests/test_bulletin17b_bc_kootenay.py`: Bulletin 17B against BC's Kootenay streamflow
  inventory (2020, Table 4; HEC-SSP). 52 stations match within 0.2 percent. Six are strict
  xfails (`OUTSIDE_TOLERANCE`): the table and today's HYDAT are not the same record there
  (08NJ168's published 2-year flow is above every peak HYDAT holds).

- `tests/test_alt_distributions.py`: the lognormal fit against Ontario's published CFA parameters. 11 stations
  match to three decimals; seven whose record reproduces but whose parameters do not are strict xfails
  (`NOT_REPRODUCED`, cause not established).

- `tests/test_daily_tools_bc_kootenay.py`: the 7-day low-flow frequency against BC's Kootenay Table 8. Two stations
  of five match within 1 percent (08NP002 with its 307-day year 1992 kept, as the report did); three are strict
  xfails (`LOW_NOT_REPRODUCED`: a record that is not today's, a row printed to one digit, one 1.04 percent off).
  Flow duration matches at all five.

The B17B switch (#64) closed the last golden-file xfail. Cains Coulee's `skew_weighted`, 0.058
skew units off for a long time, now matches to 6e-6 (quantiles to 0.0012%). The cause was `emafit.f:707-711`: when MGBT
computes the low-outlier threshold and finds low outliers, `emafitpr` switches the at-site skew
MSE from ADJE to the plain Bulletin 17B `mseg(n, G)` over the whole record (uncapped), and
leaves `at_site_option` there for the confidence bounds too. The native engine now follows the
same switch (`ExpectedMomentsAlgorithm._at_site_option`); a user-supplied threshold keeps ADJE,
as peakfq's FIXED option does. The "unexplained ~3x `as_G_mse` discrepancy" this was once
attributed to is that switch: a standalone `mseg_all` call runs ADJE
(`tests/fortran_parity/test_fortran_oracles.py::TestCainsCouleeAsGMseDiscrepancy`).

MGBT is the one part verified line-by-line against the Fortran (`GGBCRITP` / `FP_TNC_CDF`),
validated on Orestimba Creek (USGS 11274500, B17C Appendix 10).

**Two `requires_fortran` tests are strict xfails on Windows, by design.** They ask a live
`emafitpr` call to reproduce a golden file to the last bit
(`TestSkewMseOracle::test_reproduces_emafitpr_as_g_mse[big_sandy_03606500]` and
`tests/validation/test_reference.py::TestFromEmafit::test_live_call_matches_the_golden_file`),
and they are marked `GOLDEN_TOOLCHAIN_ONLY` (`tests/fortran_parity/conftest.py`). The golden
files were generated with gfortran 13.3.0 on Linux (`docs/FORTRAN_UPLOAD.md` §6.0). A Windows
(MSYS2 mingw-w64) build of the same Fortran gives Big Sandy's `mseg_all_sub` 1.1e-8 relative
from the golden value, and gives it identically at `-O0` and `-O3` (checked 2026-12-19), so it
is the platform's math runtime, not the compiler's optimization. An older gfortran on Windows
would not remove it. `emafitpr`'s EMA fit is a fixed point with condition number ~1e13 -- one
ulp of input moves the converged at-site skew by 3e-3 (see
`tests/fortran_parity/test_fortran_oracles.py`'s module docstring) -- which turns that into a
1e-5 difference in `skew_weighted` and `mse_skew`. A newer gfortran on Linux drifts the same
way, which is why `ci / Fortran parity` pins `ubuntu-24.04`. That CI job runs both tests for
real and is the authoritative parity check. Any *other* `requires_fortran` failure on Windows
is a real failure.

## Test Data

- Primary site: Big Sandy River at Bruceton, TN (USGS 03606500). The fixture carries **two**
  sets of expectations: `PEAKFQ_810_*` for parity work, and `EXPECTED_*` from the 2012
  PeakfqSA manual kept as historical record. The 2012 values are **not reproducible** by
  peakfq 8.1.0 — its HWN skew weighting differs by design when censored data are present.
  See `docs/FORTRAN_UPLOAD.md` §6.0b.
- Additional fixtures resolve from `vendor/peakfqr/inst/testdata/`, auto-skipping if absent.
