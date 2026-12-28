# `statewide --province` and a skew study from peaks

Status: owner asked for both, and decided "tool only" for a Canadian regional skew (2026-12-28).

## Intent

- `flowfreq statewide CODE --province [--reference-network] [--allow-regulated]`: `run_province` from the
  command line, same output file as a state run.
- `skew_study.station_table`, `peak_correlations`, `fit_from_table`: the steps from a set of peak records to a
  constant B-WLS/B-GLS regional skew, so a user can run a study where none is published. They call the existing
  `station_skew`, `skew_correlation_matrix` and `fit_regional_skew`; no new statistics.

## Non-goals

- A shipped Canadian regional skew. Nothing here writes to `regional_skew.csv`, and no lookup returns a derived
  value.
- Choosing stations or regions. The caller does.
- Explanatory variables. `fit_regional_skew` takes them; `fit_from_table` fits the constant model only.

## Acceptance

There is no published Canadian skew to reproduce, which is why none is shipped. The tool is checked by equality
with the functions it calls (already validated against USGS studies in `tests/test_skew_study.py`). A live run on
BC's reference network is recorded in `docs/CANADA_PROVINCE_RUN.md` as a trial.

## Review focus

- `station_table` adds an empty `qualification_code` where a frame has none (HYDAT frames read from a cache).
- `peak_correlations` drops zero peaks and duplicate years before taking logs.
