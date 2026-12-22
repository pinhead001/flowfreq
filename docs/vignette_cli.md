# Vignette: Command-Line Usage

FlowFreq installs a `flowfreq` CLI entry point (via `pyproject.toml`). This vignette covers its two
validation commands, which fit the packaged benchmark records natively and compare them against the
USGS peakfq 8.1.0 reference. `flowfreq --help` lists the others (`compare`, `ungaged`,
`ungaged-chars`, `statewide`, ...), and `flowfreq --version` prints the installed version.

## Setup

```bash
cd /path/to/flowfreq

# Activate your virtual environment
.venv\Scripts\activate         # Windows
# source .venv/bin/activate    # macOS/Linux

# Install (if not already done)
pip install -e ".[dev]"
```

After install, `flowfreq` is available on your PATH.

---

## Commands

### `flowfreq validate`

Fits each packaged benchmark with the native EMA and compares it with the peakfq 8.1.0
reference stored beside it (`flowfreq/validation/data/`). There is one today: Big Sandy River at
Bruceton, TN (03606500), its 44 systematic peaks and three historic floods. Every reference value
is compared: the mean and standard deviation in percent, both skews in skew units, 14 flows and
the confidence limits at three AEPs. Exits with code 1 if any benchmark fails.

```bash
flowfreq validate
```

Output:
```
Running validation benchmarks...

============================================================
  FlowFreq Benchmark Report
============================================================

  [PASS] big_sandy
         Max diff: 0.008%
         PASS: max diff 0.008% (params=2, quantiles=14, CIs=3, skews=2 (worst 0.0001))

------------------------------------------------------------
  Total: 1/1 passed
============================================================
```

### `flowfreq benchmark`

Runs the same benchmarks and prints every difference. Use `--format json` to pipe results into
other tools: the progress line goes to stderr, so stdout is the report alone.

```bash
# Human-readable text report
flowfreq benchmark

# JSON (for programmatic consumption)
flowfreq benchmark --format json

# Save JSON to file
flowfreq benchmark --format json > benchmark_results.json
```

JSON output (the 14 flows shortened to three). Differences are in percent, except the skews,
which are absolute; `not_compared` lists any reference value that was not compared, and a
benchmark with one fails.
```json
{
  "big_sandy": {
    "passed": true,
    "max_diff_pct": 0.00836816460395683,
    "tolerance_pct": 0.1,
    "summary": "PASS: max diff 0.008% (params=2, quantiles=14, CIs=3, skews=2 (worst 0.0001))",
    "parameter_diffs": {
      "mean_log": 8.491033635945822e-06,
      "std_log": 0.00017028623546056412
    },
    "skew_diffs": {
      "skew_weighted": 2.2132786500761448e-06,
      "skew_at_site": 0.0001442729783081879
    },
    "quantile_diffs": {
      "0.002": 0.00014157735269891618,
      "0.01": 9.052666943096649e-05,
      "0.6667": 1.1149942234976787e-05
    },
    "ci_diffs": {
      "0.01": 0.006792183645657758,
      "0.02": 0.00836816460395683,
      "0.1": 0.0030630258888338572
    },
    "not_compared": []
  }
}
```

---

### `flowfreq design-hydrograph`

Writes design flows as a stepped inflow series for a steady-state-by-ramp model run, with a JSON file
beside it giving the row at which each plateau ends:

```bash
flowfreq design-hydrograph --flows "10%=4210,1%=9870" --holds-hr 191,72 --ramp-hr 48 --out bc.csv
```

### `flowfreq statewide`

Fits Bulletin 17C at every catalog gage of a state, one row per gage with the reason where there is no fit.
Peaks are saved to `--cache-dir`, so a stopped run resumes:

```bash
flowfreq statewide WA --cache-dir peaks/ --through-year 2014 --out wa.csv
```

## Exit Codes

| Code | Meaning |
|------|---------|
| `0`  | All benchmarks passed |
| `1`  | One or more benchmarks failed (`validate` only; `benchmark` reports the failure and exits 0) |

---

## Running Tests

```bash
# The whole suite. The default marker selection lives in pyproject.toml's
# addopts, so a bare pytest is already what CI runs.
pytest tests/

# Specific module
pytest tests/test_cli.py -v

# With coverage
pytest tests/ --cov=flowfreq --cov-report=term-missing
```

---

## Formatting and Linting

```bash
# Format all source files
black flowfreq/ tests/ tools/ build_fortran/
isort flowfreq/ tests/ tools/ build_fortran/

# Type checking
mypy flowfreq/
```
