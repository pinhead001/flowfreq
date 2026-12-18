# Elf Audit Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Clear the "naughty" list of the 2026-12-18 Elf audit before 2026-12-25: untested code paths, missing docstrings, `print()` in library code, and the 1,016-line `mcp_server.build_server`.

**Architecture:** Six small PRs into `main`, one per task (an advent door each), each independently mergeable, plus a final local re-audit. No behavior changes except Task 1's deprecation; Task 6 is a pure refactor guarded by a characterization test written first.

**Tech Stack:** Python 3.11–3.14, pytest, numpy/scipy, click, mcp 2.x.

**Spec:** the Elf audit (main at 8247f73, 2026-12-18). Its naughty list, which this plan implements:

| # | Item | Evidence |
|---|---|---|
| A | `_var_emab.regmoms` regional-mean and regional-variance branches never run in tests | `_var_emab.py` lines 154–178 uncovered (89.4 %) |
| B | `core.log_pearson3_pdf` public and untested; `core.py` at 88.3 % | lines 193, 252–258, 512–534, 564–580 uncovered |
| C | 76 public functions/classes/methods without a docstring (21 `streamstats`, 20 `bulletin17c`, 14 `usgs`, 9 `core`, 7 `regression/library`, 2 `regression/nss`, 1 `report`, 1 `lowflow`) | AST scan |
| D | `validation/benchmarks.print_benchmark_report`: 11 `print()` calls in library code (CLAUDE.md: no `print()` in library code) | only caller `cli.validate` |
| E | `mcp_server.build_server` is one 1,016-line function | AST scan |
| F | `flowfreq/__init__.py` at 76.6 %: `analyze_gage`'s whole working path untested offline | lines 282–332 |
| G | stale, gitignored `build/lib/flowfreq/` (Nov 9) in the main checkout | local only |

## Global Constraints

- New code must parse on Python 3.11 (no nested same-quote f-strings).
- `make check` (black --check, isort --check-only, mypy flowfreq/, pytest) green; CI's black is 26.x: keep a trailing comma after a lone wrapped parameter.
- Run pytest with `PYTHONSAFEPATH=1` (and `PYTHONUTF8=1` on Windows); in a worktree also `PYTHONPATH=$PWD`.
- Do not edit anything under `vendor/`.
- Known-failing tests are `xfail(strict=True)`, never skipped or loosened.
- NumPy-format docstrings on public API; no `print()` in library code; logging via `logging.getLogger(__name__)`.
- CHANGELOG: an entry only for a user-visible change (Task 1). Put it before a heading no other open PR's entry precedes.
- One branch and PR per task, from `origin/main`; the owner merges (or says to).
- Never redirect `pytest ... | tail` into a commit chain; redirect to a file and test `$?`.

## Review Focus

1. `log_pearson3_pdf` outside the distribution's support (above the upper bound for negative skew, below the lower bound for positive skew) returns `0.0`, not NaN: Task 2 tests it.
2. `log_pearson3_pdf` either side of the `|skew|` 0.001 switch: below it the normal density (by design), above it scipy's Pearson III. Task 2 tests skew 0.0005 and 0.002.
3. `format_benchmark_report({})` (no benchmarks) reports `Total: 0/0 passed` without error: Task 1 tests it.
4. `analyze_gage` keeps going when the daily-flow download raises (it is optional) and refuses with `ValueError` when there are no peaks: Task 4 tests both.
5. After Task 6, every tool still runs under the server's one lock and reports errors the same way: the existing `tests/test_mcp_server.py` suite plus the new characterization test (names, order, descriptions, input schemas unchanged).

---

### Task 1 (Dec 19): Benchmark report as a string, printed by the CLI

**Files:**
- Modify: `flowfreq/validation/benchmarks.py`
- Modify: `flowfreq/cli.py` (`validate`)
- Test: `tests/test_validation_benchmarks.py` (create), `tests/test_cli.py`
- Modify: `CHANGELOG.md` (Unreleased, `### Changed`)

**Interfaces:**
- Produces: `format_benchmark_report(results: dict[str, ComparisonResult]) -> str` in `flowfreq/validation/benchmarks.py`, returning exactly the text `print_benchmark_report` prints today, lines joined with `"\n"`.
- `print_benchmark_report(results)` keeps its signature, emits `DeprecationWarning("print_benchmark_report is deprecated; use format_benchmark_report")`, and writes `format_benchmark_report(results)` with `click.echo`.

- [ ] **Step 1: Write the failing tests**

```python
def test_format_matches_what_print_wrote(capsys):
    results = {"big_sandy": _result(passed=True, max_diff_pct=0.012, summary="ok")}
    text = format_benchmark_report(results)
    assert "FlowFreq Benchmark Report" in text
    assert "[PASS] big_sandy" in text and "Max diff: 0.012%" in text
    assert "Total: 1/1 passed" in text

def test_format_with_no_benchmarks():
    assert "Total: 0/0 passed" in format_benchmark_report({})

def test_print_benchmark_report_is_deprecated(capsys):
    with pytest.warns(DeprecationWarning, match="format_benchmark_report"):
        print_benchmark_report({})
    assert "Total: 0/0 passed" in capsys.readouterr().out

def test_no_print_calls_in_benchmarks_module():
    tree = ast.parse(Path(benchmarks.__file__).read_text(encoding="utf-8"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name) and n.func.id == "print"]
```

`_result` builds a `ComparisonResult` (or a stand-in with `passed`, `max_diff_pct`, `summary`, `not_compared=[]`). In `tests/test_cli.py`, change both `TestValidate` monkeypatches from `print_benchmark_report` to `format_benchmark_report` (`lambda r: ""`) and add `test_validate_prints_the_report`: `format_benchmark_report` patched to return `"REPORT"`, assert `"REPORT" in result.output`.

- [ ] **Step 2: Run them to verify they fail**

Run: `pytest tests/test_validation_benchmarks.py tests/test_cli.py -v`
Expected: FAIL (`format_benchmark_report` not defined).

- [ ] **Step 3: Implement** `format_benchmark_report` (build a list of lines from the current `print` calls, same text), make `print_benchmark_report` the deprecated wrapper above, and make `cli.validate` call `click.echo(format_benchmark_report(results))`.

- [ ] **Step 4: Run the tests and `make check`**; expected PASS.

- [ ] **Step 5: CHANGELOG** under Unreleased `### Changed`: "`validation.benchmarks.format_benchmark_report` returns the benchmark report as text; `print_benchmark_report` is deprecated (it printed from library code)." Commit, push, PR.

---

### Task 2 (Dec 19): Tests for the LP3 helpers and `core` leftovers

**Files:**
- Test: `tests/test_core.py`

**Interfaces:**
- Consumes (unchanged): `log_pearson3_pdf(log_q, mean, std, skew) -> float`, `log_pearson3_cdf(x, mean, std, skew) -> float`, `grubbs_beck_critical_value(n, alpha=0.10) -> float`, `FlowInterval.from_peak`, `EMAParameters.systematic_years` / `historical_years`.
- Decision: `log_pearson3_pdf` stays (public API, and `bulletin17c` imports it); it is tested, not dropped.

- [ ] **Step 1: Write the tests**

```python
@pytest.mark.parametrize("skew", [-1.2, -0.3, 0.002, 0.4, 1.5])
def test_lp3_pdf_matches_scipy_pearson3(skew):
    mean, std = 3.5, 0.25
    for log_q in np.linspace(mean - 2 * std, mean + 2 * std, 9):
        want = stats.pearson3.pdf(log_q, skew, loc=mean, scale=std)
        assert log_pearson3_pdf(log_q, mean, std, skew) == pytest.approx(want, rel=1e-6, abs=1e-12)

def test_lp3_pdf_below_the_switch_is_the_normal_pdf():
    # |skew| < 0.001 uses the normal density by design (an O(skew) difference from Pearson III)
    for log_q in (3.0, 3.5, 3.9):
        assert log_pearson3_pdf(log_q, 3.5, 0.25, 0.0005) == pytest.approx(
            stats.norm.pdf(log_q, 3.5, 0.25), rel=1e-12)

@pytest.mark.parametrize("skew, log_q", [(1.5, 3.5 - 2 * 0.25 / 1.5 - 0.01), (-1.2, 3.5 + 2 * 0.25 / 1.2 + 0.01)])
def test_lp3_pdf_is_zero_outside_the_support(skew, log_q):
    assert log_pearson3_pdf(log_q, 3.5, 0.25, skew) == 0.0

@pytest.mark.parametrize("skew", [-1.2, -0.3, 0.4])
def test_lp3_cdf_matches_scipy_pearson3(skew):
    for x in (1500.0, 3162.0, 6000.0):
        want = stats.pearson3.cdf(np.log10(x), skew, loc=3.5, scale=0.25)
        assert log_pearson3_cdf(x, 3.5, 0.25, skew) == pytest.approx(want, rel=1e-6, abs=1e-12)

def test_grubbs_beck_interpolates_between_table_rows():
    assert grubbs_beck_critical_value(12) == pytest.approx(2.036 + 0.4 * (2.247 - 2.036))
    assert grubbs_beck_critical_value(5) == 2.036
    n = 150
    assert grubbs_beck_critical_value(n) == pytest.approx(
        -0.9043 + 3.345 * np.sqrt(np.log10(n)) - 0.4046 * np.log10(n))

def test_flow_interval_from_peak_is_an_exact_systematic_value():
    iv = FlowInterval.from_peak(1234.0, 1990)
    assert (iv.lower, iv.upper, iv.year) == (1234.0, 1234.0, 1990) and iv.is_systematic

def test_ema_parameters_year_counts():
    # build with systematic 1950-1999 and historic 1900-1949; assert 50 and 50; without historic years, 0
```

- [ ] **Step 2: Run them.** These pin existing behavior, so they should pass. If one fails, that is a real bug: stop and report it. Do not adjust the expected value to the code.

- [ ] **Step 3: Coverage check.** `pytest tests/test_core.py --cov=flowfreq.core --cov-report=term-missing`: lines 193, 252–258, 512–534 and 564–580 no longer listed. Commit, push, PR (tests only, no CHANGELOG).

---

### Task 3 (Dec 20): `regmoms` regional mean and variance branches

**Files:**
- Test: `tests/test_var_emab.py` (class `TestRegmomsRegionalMoments`)
- Test: `tests/fortran_parity/test_regmoms_regional_live.py` (create; `requires_fortran`)

**Interfaces:**
- Consumes (unchanged): `regmoms(nobs, tl_in, tu_in, mc_in, r_g_mse, r_m_mse=NO_REGIONAL_INFO, r_s2=0.0, r_s2_mse=NO_REGIONAL_INFO, at_site_option="ADJE") -> np.ndarray` (3×3), and the f2py `_emafort.regmoms(nobs, tl_in, tu_in, mc_in, r_g_mse, r_m_mse, r_s2, r_s2_mse)`, whose argument order is the Fortran's own.
- flowfreq never passes `r_m_mse`/`r_s2_mse` itself (`_var_emab` module docstring). These tests pin the port, not a feature.

- [ ] **Step 1: Write the property tests** (Big Sandy fixtures already in the module; `base = regmoms(..., r_g_mse=_BIG_SANDY_R_G_MSE)`):

```python
def test_sentinel_regional_mean_changes_nothing(self):
    assert np.array_equal(regmoms(..., r_m_mse=NO_REGIONAL_INFO), base)

def test_exact_regional_mean_removes_the_mean_variance(self):
    s = regmoms(..., r_m_mse=0.0)
    assert s[0, 0] == 0.0 and s[0, 1] == 0.0 and s[0, 2] == 0.0

def test_uncertain_regional_mean_shrinks_the_mean_variance(self):
    s = regmoms(..., r_m_mse=0.01)
    w = 0.01 / (base[0, 0] + 0.01)
    assert s[0, 0] == pytest.approx(w**2 * base[0, 0] + (1 - w) ** 2 * 0.01)
    assert s[0, 0] < base[0, 0]

def test_exact_regional_variance_removes_the_variance_variance(self):
    s = regmoms(..., r_s2=_BIG_SANDY_MC[1], r_s2_mse=0.0)
    assert s[1, 1] == 0.0

def test_uncertain_regional_variance_shrinks_it(self):
    s = regmoms(..., r_s2=_BIG_SANDY_MC[1], r_s2_mse=1e-4)
    assert 0.0 < s[1, 1] < base[1, 1]
```

- [ ] **Step 2: Write the Fortran oracle test.** Each case runs in a fresh `subprocess` (`sys.executable -c ...`), because `regmoms`/`var_emab` carry `SAVE` state that drifts ~2e-3 once anything else in the process has called `emafitpr` (`test_fortran_oracles.py` module docstring). The child calls `flowfreq.peakfqr._emafort.regmoms` on the Big Sandy inputs with `(r_m_mse, r_s2, r_s2_mse)` in `[(0.0, 0, 1e10), (0.01, 0, 1e10), (1e10, mc[1], 0.0), (1e10, mc[1], 1e-4)]` and prints `s_mc` as JSON. Assert the native `regmoms` matches to `rel=1e-9`. Mark `requires_fortran`; skip when `_emafort` is absent.

- [ ] **Step 3: Run.** `pytest tests/test_var_emab.py -v` passes. The oracle test runs in `ci / Fortran parity`; locally only where the extension is built. A mismatch is a port bug: report it, and do not loosen the tolerance.

- [ ] **Step 4: Coverage:** `_var_emab.py` lines 154–178 covered. Commit, push, PR.

---

### Task 4 (Dec 20): `analyze_gage` offline

**Files:**
- Test: `tests/test_analyze_gage.py` (create)

**Interfaces:**
- Consumes: `flowfreq.analyze_gage(site_no, method="ema", regional_skew=None, regional_skew_mse=None, historical_peaks=None, output_dir="./output", apply_peak_codes=True, allow_regulated=False) -> dict`. Patch `flowfreq.USGSgage` (the name `__init__` resolves) with a fake whose `download_peak_flow()` sets `peak_data` from the Big Sandy fixture (`tests/fixtures/`), `site_name` is set, and `download_daily_flow()` raises `requests.ConnectionError`. Use an unregulated site number so the regulation screen passes.

- [ ] **Step 1: Write the tests**

```python
def test_runs_end_to_end_without_daily_flow(fake_gage, tmp_path):
    out = flowfreq.analyze_gage("03606500", output_dir=str(tmp_path))
    assert set(out) == {"gage", "analysis", "results", "figures", "report_path", "site_classification"}
    assert out["report_path"] == str(tmp_path / "flood_frequency_report.md")
    assert (tmp_path / "flood_frequency_report.md").is_file()
    assert np.isfinite(out["results"].skew_station)

def test_refuses_a_gage_with_no_peaks(fake_gage_without_peaks, tmp_path):
    with pytest.raises(ValueError, match="no annual peak data for USGS 03606500"):
        flowfreq.analyze_gage("03606500", output_dir=str(tmp_path))
```

The six keys are the ones `analyze_gage` returns today (`flowfreq/__init__.py`). Don't compare skews with `PEAKFQ_810_*`: those come from a fit with a regional skew and historic information that this call does not pass.

- [ ] **Step 2: Run them.** They should pass: they pin existing behavior. A failure is a bug to report. Coverage: `__init__.py` lines 282–332 covered. Commit, push, PR.

---

### Task 5 (Dec 21–22): Docstrings for every public name, enforced

**Files:**
- Test: `tests/test_docstrings.py` (create)
- Modify: `flowfreq/streamstats.py`, `flowfreq/bulletin17c.py`, `flowfreq/usgs.py`, `flowfreq/core.py`, `flowfreq/regression/library.py`, `flowfreq/regression/nss.py`, `flowfreq/report.py`, `flowfreq/lowflow.py`

**Interfaces:**
- Produces: `test_every_public_name_has_a_docstring`. It walks `flowfreq/**/*.py` with `ast` and collects module-level and class-level `def`/`class` nodes whose name does not start with `_`, skipping `@<name>.setter`/`.deleter` functions and members of private classes. It asserts the list of those without `ast.get_docstring` is empty, and prints `module:Class.name` for each offender.

- [ ] **Step 1: Write the test and run it.** Expected: FAIL listing 76 names (the audit's count; the setter rule may lower it).

- [ ] **Step 2: Write the docstrings.** A one-line summary is enough for properties, `to_dict`/`from_dict` and cache `get`/`set` (e.g. `"""The station's skew, before weighting."""`; `"""This record as a JSON-ready dict."""`; `"""Rebuild from :meth:`to_dict`'s output."""`). Methods that take parameters or raise (`Bulletin17C.compute_quantiles`, `compute_confidence_limits`, `run_analysis`, `BatchBreaker.record`/`check`) get NumPy `Parameters`/`Returns`/`Raises` sections. Use the wording of the code's existing comments and of the facade's documented attributes. Do not invent behavior: read each body first.

- [ ] **Step 3: Run** `pytest tests/test_docstrings.py` (PASS) and `make check`. Commit, push, PR (no CHANGELOG).

---

### Task 6 (Dec 22–23): Split `build_server` into tool groups

**Files:**
- Modify: `flowfreq/mcp_server.py`
- Test: `tests/test_mcp_server.py` (characterization test), `tests/fixtures/mcp_tools_snapshot.json` (create)

**Interfaces:**
- Produces, in `flowfreq/mcp_server.py`, each returning its tools in today's order and closing over `report`:
  - `_session_tools(report: ReportSession) -> Tuple[Callable[..., Any], ...]`: `find_gage`, `report_outline`, `set_report_details`
  - `_gaged_tools(report)`: `run_ffa`, `run_b17b_ffa`
  - `_regional_tools(report)`: `estimate_ungaged`, `estimate_from_characteristics`, `weight_gage_with_regression`, `transpose_gage_to_site`, `check_gage_against_reference`
  - `_daily_tools(report)`: `low_flow_frequency`, `flow_duration`, `monthly_statistics`, `summary_hydrograph`, `baseflow`
  - `_other_analysis_tools(report)`: `apply_future_change_factors`, `extend_gage_record`, `compare_estimates`, `add_site_summary`
  - `_editing_tools(report)`: `add_text_section`, `edit_narrative`, `mark_narrative_reviewed`, `get_section`, `remove_section`, `move_section`, `render_report`, `save_report`, `load_report`
- `build_server` keeps its signature and docstring, builds `report`, sets the Agg backend, creates `server` and `lock`, concatenates the six groups in that order and registers each with `server.add_tool(_reported(tool, lock), description=inspect.cleandoc(tool.__doc__ or ""))`, exactly as today.

- [ ] **Step 1: Write the characterization test before touching the code.** Use the module's existing in-process `mcp.Client` helper to list tools. Write `{name: {"description": ..., "inputSchema": ...}}` in list order to `tests/fixtures/mcp_tools_snapshot.json`, generated once from current `main` with a one-off script that you then delete. Add `test_tools_match_the_snapshot`, asserting the listed tools equal the snapshot, order included.

- [ ] **Step 2: Run it on unchanged code.** Expected PASS. Commit the test and fixture first, on their own.

- [ ] **Step 3: Move the nested functions** into the six group functions, unchanged apart from indentation, and shorten `build_server`. A helper shared by two groups moves to module level as `_name`.

- [ ] **Step 4: Run** `pytest tests/test_mcp_server.py -v` and `make check`. Expected: PASS with the snapshot unchanged. Then `build_server` is under 60 lines (check with the audit's AST scan). Commit, push, PR (no CHANGELOG: no behavior change).

---

### Task 7 (Dec 24): Local tidy and re-audit (no PR)

- [ ] **Step 1:** In the main checkout, run `python tools/clean.py --help` and use it if it covers `build/`; otherwise delete `D:\a\flowfreq\build\` (gitignored, a Nov 9 leftover). Confirm with `git status` that nothing tracked changed.
- [ ] **Step 2:** On updated `main`, re-run the audit: the AST scan (docstrings, `print`, longest function) and the not-slow suite with `--cov=flowfreq --cov-report=json`. Report against the spec table: A–G each cleared, and total coverage (96.2 % before).
