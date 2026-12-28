# Three-parameter lognormal and GEV fits beside Bulletin 17C

Status: approved by the owner 2026-12-28; the lognormal fit is built, GEV is not. Answers to the
open questions: (1) names as proposed; (2) fit the measured peaks and warn; (3) GEV waits for a
published Canadian table; (4) no Gumbel or two-parameter lognormal. Two things were built
differently from the text below, and `docs/DECISIONS.md` says so: negative skew is fitted with an
upper bound as CFA does (Ontario's published table has such fits, and three reproduce), and
`compare_distributions` is in `alt_distributions` and takes a Bulletin 17C result. The acceptance
set grew to 11 stations once the fixture was fetched again without overlapping pages.

## Intent

Canadian guidance sanctions Bulletin 17C but local practice compares several distributions:
the three-parameter lognormal (LN3) in Ontario and Newfoundland, GEV in New Brunswick and
northern Ontario (`docs/canada_ffa/README.md`). A reviewer in Canada will ask how a
Bulletin 17C result sits beside those. This adds the two fits as a comparison, on the same
annual peaks, so the answer is a table and not a second analysis done elsewhere.

## Non-goals

- Not a replacement for Bulletin 17C, and not a default. Nothing computes these unless asked.
- No choosing a "best" distribution automatically. Goodness-of-fit numbers are reported; the
  analyst chooses.
- No censored data, historical periods, low-outlier test or regional information in these
  fits. A record that needs them is a Bulletin 17C record; the comparison says so and fits
  the systematic peaks only, or refuses.
- No Gumbel, lognormal, Pearson III, Wakeby or peaks-over-threshold fits in this change.
- No confidence limits in the first version.

## Design

`flowfreq/alt_distributions.py`:

- `fit_ln3(peaks, method="mle")` and `fit_gev(peaks, method="lmoments")`, each returning a
  frozen result: parameters, quantiles at the requested AEPs, method, n, and the
  Anderson-Darling statistic.
- LN3 by maximum likelihood as Environment Canada's CFA does (location and log-mean by
  likelihood, log-standard deviation with n-1), with moments as the fallback the Ontario
  draft guide names. GEV by L-moments (Hosking and Wallis), the method the Ontario draft and
  the Yukon study use.
- A fit that has no solution raises with the reason (LN3 at negative skew has no finite lower
  bound). It does not return a boundary value.
- `workflow.compare_distributions(peaks, aeps)` returns one frame: Bulletin 17C, LN3, GEV.
  AEPs are paired through `aep.match_aep`.

Units follow the input. The fixtures are m3/s; nothing converts.

## Acceptance (published sources)

- **LN3:** Ontario Flood Flow Statistics user guide, Appendix C
  (`tests/fixtures/canada_ffa/on_flood_flow_statistics_appendix_c.csv`). At 02BA005, 02GA043,
  02HA024 and 02KF016 the HYDAT record reproduces the published mean, standard deviation and
  skew, and a first trial reproduced the published A, M and S to three decimals. Those four are
  the acceptance set; stations that do not reproduce are named, not tolerated.
- **GEV:** Hosking and Wallis (1997) worked examples for the L-moment estimators. A published
  Canadian station table of GEV quantiles has not been found; Caissie and others (2021) gives
  nine New Brunswick stations and is the candidate, not yet checked.
- Newfoundland's Table 3-5 is recorded but is not acceptance: its HEC-SSP method is not identified.

## Review focus

- That nothing here can be mistaken for Bulletin 17C output: every label names the distribution.
- The refusal cases (negative skew, zero flows, fewer than 10 peaks).
- LN3 likelihood search: the likelihood is unbounded as the location nears the smallest peak;
  the search must find the interior maximum CFA finds, or refuse.

## Open questions

1. Module and function names as above?
2. Should a record with low outliers or a historical period be refused, or fitted on its
   systematic peaks with a warning?
3. Is the Hosking and Wallis example enough acceptance for GEV, or should GEV wait for a
   published Canadian table?
4. Add Gumbel and two-parameter lognormal now (the Yukon study and the Ontario draft list
   them), or keep to two?
