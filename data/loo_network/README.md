# Gage networks for the leave-one-out comparison

`WA.csv` (one row per gage) and `WA_connections.csv` (pairs on the same stream) are written by
`python tools/build_loo_network.py` from files already in this repository, on 2026-12-22. The tool's docstring
gives the sources, which gages are taken, how each at-site variance is computed, and what the same-stream rule by
station name misses. Used by `flowfreq.validation.method_loo`; the result is `docs/METHOD_LOO_WA.md`.
