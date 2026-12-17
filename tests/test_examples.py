"""The shipped examples and the clean script.

Two examples imported names that no longer existed (``USGSGage``, ``B17CEngine`` from the
package root) and failed on their first line. Checking only that imports resolve missed
the next breakage: ``complete_example.py`` called a method that no longer exists
(``get_peak_records``) and formatted a station-only ``None`` skew with ``:.3f``. So each
``.py`` example is now run, offline: the USGS downloads are replaced by the packaged Big
Sandy peaks and a synthetic daily record, and any other request raises.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import runpy
from pathlib import Path
from typing import Any, Optional

import matplotlib
import numpy as np
import pandas as pd
import pytest
import requests

from flowfreq.usgs import USGSgage
from flowfreq.validation.benchmarks import load_case

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("*.py"))


def test_there_are_examples_to_check():
    assert len(EXAMPLES) >= 3


def test_every_example_is_a_python_file_or_a_notebook():
    """``santa_anna_17c_plot_01`` had no extension, so nothing checked it (it imported hydrolib)."""
    shipped = [p for p in (ROOT / "examples").iterdir() if p.is_file()]
    assert all(p.suffix in {".py", ".ipynb"} for p in shipped), shipped


class _PackagedPeaks:
    """A peak backend that answers every site with the 44 packaged Big Sandy peaks."""

    def fetch_peaks(self, site_no: str, *args: Any, **kwargs: Any) -> pd.DataFrame:
        peaks = load_case("big_sandy_03606500")["systematic_peaks"]
        years = sorted(int(y) for y in peaks)
        return pd.DataFrame(
            {
                "water_year": years,
                "peak_date": [pd.Timestamp(y, 2, 1) for y in years],
                "peak_flow_cfs": [float(peaks[str(y)]) for y in years],
                "qualification_code": [""] * len(years),
            }
        )


def _site_metadata(self: USGSgage) -> None:
    self.site_name = "BIG SANDY RIVER AT BRUCETON, TN"
    self.drainage_area = 205.0


def _synthetic_daily(
    site_no: str,
    parameter: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    **kwargs: Any,
) -> pd.DataFrame:
    dates = pd.date_range(
        start_date or "1990-10-01", end_date or "2010-09-30", freq="D", name="date"
    )
    days = np.arange(len(dates))
    seasonal = 300 + 250 * np.sin(2 * np.pi * days / 365.25)
    flow = seasonal * np.random.default_rng(0).lognormal(0.0, 0.3, len(dates))
    return pd.DataFrame({"flow_cfs": flow}, index=dates)


def _no_network(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("an example tried the network; fake the download in this test")


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_an_example_runs_offline(path, tmp_path, monkeypatch):
    monkeypatch.setattr(requests.Session, "request", _no_network)
    monkeypatch.setattr("flowfreq.peak_sources.get_backend", lambda *a, **k: _PackagedPeaks())
    monkeypatch.setattr(USGSgage, "_site_metadata_from_waterdata", _site_metadata)
    monkeypatch.setattr("flowfreq.waterdata.download_daily", _synthetic_daily)
    monkeypatch.chdir(tmp_path)
    try:
        runpy.run_path(str(path), run_name="__main__")
    finally:
        plt.close("all")
    written = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert written, f"{path.name} wrote nothing"
    assert all(p.stat().st_size > 0 for p in written)


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_an_examples_flowfreq_imports_resolve(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    checked = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or not (node.module or "").startswith("flowfreq"):
            continue
        module = importlib.import_module(node.module)
        for alias in node.names:
            assert hasattr(
                module, alias.name
            ), f"{path.name} line {node.lineno}: {node.module} has no {alias.name}"
            checked += 1
    assert checked, f"{path.name} imports nothing from flowfreq"


def _clean():
    spec = importlib.util.spec_from_file_location(
        "flowfreq_tools_clean", ROOT / "tools" / "clean.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_clean_finds_artifacts_and_leaves_the_vendored_tree(tmp_path):
    clean = _clean()
    for made in (
        "build_fortran/mbuild/x.o",
        "flowfreq/peakfqr/_emafort.cp312-win_amd64.pyd",
        ".pytest_cache/v",
        "build/lib/a.py",
        "flowfreq/__pycache__/a.pyc",
        "vendor/peakfqr/__pycache__/a.pyc",
        ".venv/lib/__pycache__/a.pyc",
    ):
        target = tmp_path / made
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x", encoding="utf-8")
    plain = {p.relative_to(tmp_path).as_posix() for p in clean.targets(tmp_path, False)}
    assert plain == {
        "build_fortran/mbuild",
        "flowfreq/peakfqr/_emafort.cp312-win_amd64.pyd",
        ".pytest_cache",
    }
    everything = {p.relative_to(tmp_path).as_posix() for p in clean.targets(tmp_path, True)}
    assert everything == plain | {"build", "flowfreq/__pycache__"}
