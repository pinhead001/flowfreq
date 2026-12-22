"""tools/gen_spot_check.py: sheets print what is stored, and marks are never overwritten."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from datetime import date
from pathlib import Path

import pytest

from flowfreq.regression.equations import evaluate
from flowfreq.regression.library import load_state

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("gsc", ROOT / "tools" / "gen_spot_check.py")
gsc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gsc)

DAY = date(2026, 12, 22)
STATES = sorted(
    p.stem
    for p in gsc.DATA.glob("[A-Z][A-Z].json")
    if json.loads(p.read_text(encoding="utf-8")).get("equations")
)


@pytest.fixture(scope="module")
def wa():
    return gsc.build_sheet("WA", generated=DAY)


@pytest.mark.parametrize("state", STATES)
def test_every_region_and_its_stored_numbers_appear(state):
    sheet = gsc.build_sheet(state, generated=DAY)
    raw = json.loads((gsc.DATA / f"{state}.json").read_text(encoding="utf-8"), parse_float=str)
    for region in {e["region_code"] for e in raw["equations"]}:
        assert f"\n### {region}: " in sheet
    for e in raw["equations"]:
        if e["aep"] in ("0.01", "0.002") and e.get("intercept") is not None:
            assert f"| {e['intercept']} |" in sheet
            assert all(f"| {c} |" in sheet for c in e["coefficients"])


def test_coefficients_print_as_stored(wa):
    assert "| 0.745 |" in wa and "| 0.5850092799024611 |" in wa


def test_deterministic(wa):
    assert wa == gsc.build_sheet("WA", generated=DAY)


def test_worked_value_is_the_librarys(wa):
    at = {"DRNAREA": 28.74, "PRECPRIS10": 31.14, "CANOPY_PCT": 38.7}
    flow = evaluate(load_state("WA").equation("1", 0.5), at).flow_cfs
    assert "At DRNAREA = 28.74 mi2, PRECPRIS10 = 31.14 in, CANOPY_PCT = 38.7 percent:" in wa
    assert f"| 0.5 | {flow:.4g} | | |" in wa


@pytest.mark.parametrize("state", ["ZZ", "../WA"])
def test_unknown_state_is_refused(state):
    with pytest.raises(ValueError, match="no regression file"):
        gsc.build_sheet(state)


def test_blob_hash_is_gits(wa):
    path = gsc.DATA / "WA.json"
    git = subprocess.run(["git", "hash-object", str(path)], capture_output=True, text=True)
    if git.returncode:
        pytest.skip("git is not available")
    assert gsc.BLOB.search(wa).group(1) == git.stdout.strip()


def test_any_mark_makes_a_sheet_signed(wa):
    row = "| log10(DRNAREA) | 0.745 | mi2 | 0.25 to 3304 | | |"
    assert row in wa and not gsc.is_signed(wa)
    assert gsc.is_signed(wa.replace(row, row[:-2] + " x |", 1))
    assert gsc.is_signed(wa.replace(row, row[:-5] + "| 0.754 | |", 1))
    assert gsc.is_signed(wa.replace("- Name:", "- Name: A Reader"))


def test_a_signed_sheet_is_not_replaced(tmp_path, monkeypatch, wa):
    monkeypatch.setattr(gsc, "OUT", tmp_path)
    monkeypatch.setattr(gsc, "ROOT", tmp_path)
    assert gsc.main(["WA"]) == 0 and gsc.main(["WA"]) == 0
    signed = wa.replace("- Name:", "- Name: A Reader")
    (tmp_path / "WA.md").write_text(signed, encoding="utf-8")
    assert gsc.main(["WA"]) == 1
    assert (tmp_path / "WA.md").read_text(encoding="utf-8") == signed


def test_stale_compares_hashes(wa):
    now = gsc.BLOB.search(wa).group(1)
    assert gsc.stale_states({"WA": wa}, {"WA": now}) == []
    assert gsc.stale_states({"WA": wa, "OR": wa}, {"WA": now, "OR": "0" * 40}) == ["OR"]
