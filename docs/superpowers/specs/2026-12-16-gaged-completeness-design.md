# Bulletin 17C at gaged sites: statewide runs, an envelope-curve flag, mixed populations

Proposed 2026-12-16. Approved by the owner 2026-12-22, with the proposed answers to the open questions. Three independent parts, three PRs, in this order.

The fourth open box of roadmap section 2, Appendix 8 record extension, is already built (`peak_extension.py`);
the box is stale and is ticked by the decisions-log plan.

## Part 1: statewide Bulletin 17C

**Intent.** Roadmap section 2: run every catalog gage of a state with its regional skew and print a table in the
form of the state report's at-site appendix, then diff it against the published values (section 7).

`flowfreq.statewide.run_state(state, *, min_years=10, peaks=None, cache_dir=None, ...) -> StateRun`: for each
row of `catalog.select(load_catalog(), state=...)`, the regulation screen, `regional_skew_for_site`, the peaks,
`workflow.run_ffa`. A gage that is refused (regulated, no skew, too few peaks, a code the fit refuses) is a row
with `status` and `reason`, never an exception and never a silent drop. `StateRun.table(aeps)` is one row per
gage; `compare_with_published(table, published)` pairs AEPs through `aep.match_aep` and reports percent
differences and which gages are in one table and not the other.

Peaks come from a caller-supplied mapping or a directory of saved files; a `fetch=True` option uses the Water
Data API through `waterdata.request`, one site at a time, saving each response to `cache_dir` so a stopped run
resumes and a rerun is offline. Without a key the API allows 1000 requests an hour, so a large state needs one.
StreamStats is not called.

**Acceptance.** Offline: the 24 WY/MT stations of the vendored `.psf` run as a "state" and reproduce the fits the
parity suite already holds. Then one state against its published appendix.

**Non-goals.** Parallel runs; analyst judgment a report applied by hand (perception thresholds, dropped peaks),
except through a per-gage overrides file that the comparison names as the reason for a difference.

## Part 2: envelope-curve flag

**Intent.** Roadmap section 2: a Crippen-Bue envelope check on every quantile, "a flag, not a correction".

`flowfreq.envelope.envelope_flow(region, drainage_area_sqmi)` and `check_quantiles(quantiles, region,
drainage_area_sqmi) -> list[str]`: a caution when a quantile at 1 percent AEP or rarer exceeds the regional
envelope of maximum observed floods, naming the envelope value and the source. Nothing changes the quantile. A
caller prints it; showing it in a report is flowfreq-report's to do, since reports moved there on 2026-12-19.

**Blocked, found 2026-12-22:** WSP 1887 only plots its curves (figures 3-19) and prints no equation or
coefficient, and a curve is not to be read off a scanned plot. USGS WRIR 94-4002 cites Crippen (1982) for the
fitted form and prints one value from it (101,000 ft3/s in region 3), but not the coefficients. The part waits on
a copy of Crippen (1982).

**What must be verified before code.** The 17 regions' curves are in Crippen and Bue (1977, USGS Water-Supply
Paper 1887) and the fitted form in Crippen (1982). Neither the coefficients nor the equation is written here from
memory: they are transcribed from the report with page and table numbers, and the report's own examples are the
acceptance test. The regions are a printed map, with no digital boundary known. Until one is verified the caller
names the region; nothing guesses it from a location.

## Part 3: mixed populations

**Intent.** Roadmap section 2: "detect and warn; then support separate fits combined by the probability-union
rule". Detection exists (`stationarity.mixed_population_screen`, a seasonal share). The second half is open.

`flowfreq.mixed.combine(fits, aeps)`: given one fitted frequency curve per population, each of that population's
annual maxima, the combined annual exceedance probability at flow q is `1 - prod(1 - p_i(q))`, solved for the
flow at each AEP. Confidence limits are not combined (Bulletin 17C gives no method); the result says so.

**The hard part is the data, and it decides the scope.** The union rule needs each population's maximum in every
year. The annual peak file holds one peak a year, so the smaller population's maxima are missing in most years.
They have to come from the daily or instantaneous record, with the season boundary or the event classification
an analyst's input. So this part's first deliverable is `seasonal_maxima(daily, seasons)` and the combination on
caller-supplied series; fetching and classifying is a later step with its own design.

**Acceptance.** A synthetic two-population record with a known union; then a published mixed-population example,
to be found and cited before the part is called done.

## Open questions for the owner

- Part 1: the first state and its published appendix (it needs a table in a data release, not only a PDF).
- Part 2: whether a flag with a caller-named region is worth shipping before a digital region map exists.
- Part 3: daily-mean seasonal maxima stand in for instantaneous peaks only with a stated bias. Accept that with
  a caution, or require instantaneous values.
