"""DIAGNOSTIC pytest plugin: re-run a numeric canary at every test-module boundary.

Records, in /tmp/canary.log, the canary's value after each module and flags the
first module after which it changes. Not for merging.
"""

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOG = Path(os.environ.get("CANARY_LOG", "/tmp/canary.log"))
_state = {"base": None, "tool": None, "region": None, "changed": False}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fingerprint():
    if _state["tool"] is None:
        tool = _load("canary_oregon_tool", ROOT / "tools" / "oregon_regression_fit.py")
        keep = ("log10 DRNAREA", "log10 PRECIP", "JANMAXT")
        tool.CANDIDATES = {k: tool.CANDIDATES[k] for k in keep}
        _state["tool"] = tool
        _state["region"] = _load(
            "canary_oregon_tests", ROOT / "tests" / "test_oregon_regression_selection.py"
        ).region
    out = {}
    out["daz"] = 5e-324 * 1.0 == 0.0
    out["ftz"] = 2.2250738585072014e-308 / 4.0 == 0.0
    rng = np.random.default_rng(7)
    a = rng.normal(size=(40, 40))
    a = a @ a.T + 1e-6 * np.eye(40)
    out["solve"] = float(np.linalg.solve(a, np.ones(40)).sum())
    out["slogdet"] = float(np.linalg.slogdet(a)[1])
    try:
        names, log = _state["tool"].select_multi(_state["region"]())
        out["oregon"] = (tuple(names), repr(log[0])[:300])
    except Exception as exc:  # noqa: BLE001 - diagnostic
        out["oregon"] = f"{type(exc).__name__}: {exc}"
    return out


def pytest_sessionstart(session):
    fp = _fingerprint()
    _state["base"] = fp
    LOG.write_text(f"START {fp}\n")


def pytest_runtest_teardown(item, nextitem):
    if nextitem is not None and nextitem.path == item.path:
        return
    fp = _fingerprint()
    rel = os.path.relpath(item.path, ROOT)
    with LOG.open("a") as f:
        if fp != _state["base"]:
            diff = {k: v for k, v in fp.items() if v != _state["base"][k]}
            tag = "FIRST-CHANGE" if not _state["changed"] else "changed"
            _state["changed"] = True
            f.write(f"{tag} after {rel} (last test {item.name}): {diff}\n")
        else:
            f.write(f"ok after {rel}\n")
    sys.stderr.flush()
