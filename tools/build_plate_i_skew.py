"""Build flowfreq's Bulletin 17B Plate I generalized-skew data for MT, ND, SD and WY.

USGS practice in Montana, North Dakota, South Dakota and Wyoming (Siefken and others,
2025, SIR 2025-5019, pp. 9-10; Sando and McCarthy, 2018, SIR 2018-5046) weights the
station skew with the Bulletin 17B Plate I generalized skew, SE 0.55, because no
B-WLS/B-GLS regional skew study covers the area. This script writes the two files
:mod:`flowfreq.plate_i` reads:

``flowfreq/data/plate_i_gages.csv``
    The generalized skew USGS itself tabulated for a gage:

    - SIR 2025-5019 data release (Siefken and others, 2024,
      https://doi.org/10.5066/P1WHRK8H), ``ffa_2022examples.psf``: ``GenSkew`` of every
      analysis with ``SkewOpt Weighted``.
    - SIR 2018-5046 data release (McCarthy, Sando and Chase, 2018, ver. 1.1,
      https://doi.org/10.5066/F7C827GQ), ``wymt_exffa_2015.xlsx`` Table 1-4: the
      "Generalized skew" column of every analysis whose skew type is "Weighted" (its
      source column reads "Bulletin 17B").

    A gage in both takes the SIR 2025-5019 value (newer); the script fails if they
    disagree. Only gages whose Water Data API ``state_code`` is MT, ND, SD or WY are
    kept.

``flowfreq/data/plate_i_grid.json`` and ``plate_i_grid.csv.gz``
    Plate I itself, as USGS PeakFQ ships it: ``inst/extdata/skew_tif/b17b_skew.tif``
    of the ``peakfq`` R package (CC0; https://code.usgs.gov/water/peakfqr), 4 km cells
    in USA Contiguous Albers Equal Area (USGS version, ESRI:102039). PeakFQ's
    ``RegSkewPolys_PeakFQ_G100`` map assigns this raster, SE 0.55, to all four states.
    The window covering them (plus a buffer) is copied cell for cell; the JSON holds
    its origin, cell size and projection parameters.

Usage::

    pip install rasterio pyproj   # this script only; flowfreq needs neither
    python tools/build_plate_i_skew.py

Downloads are kept in ``.cache/plate_i/`` (gitignored), a fixed directory: no
command-line argument names a path the script writes.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Dict, List, Tuple

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _xlsx import read_sheet  # noqa: E402

from flowfreq import plate_i  # noqa: E402
from flowfreq.regional_skew import STATE_FIPS  # noqa: E402
from flowfreq.waterdata import fetch_monitoring_location  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "flowfreq" / "data"
CACHE = ROOT / ".cache" / "plate_i"

STATES = ("MT", "ND", "SD", "WY")
#: (south, west, north, east) of the four states, degrees, with a 0.5 degree buffer.
WINDOW_DEG = (40.5, -116.6, 49.5, -95.9)

PEAKFQ_PROJECT = 10038  # code.usgs.gov/water/peakfqr
PEAKFQ_COMMIT = "c2d88433c2db8b4d54c54e95ad093a42287e26e8"  # main, 2026-11-23
PEAKFQ_TIF = "inst/extdata/skew_tif/b17b_skew.tif"

SB = "https://www.sciencebase.gov/catalog/item/{item}?format=json"
SB_FILES = {
    "ffa_2022examples.psf": "6750da38d34e5c4500ced636",  # SIR 2025-5019 data release
    "wymt_exffa_2015.xlsx": "5aabf6b6e4b081f61aaf036c",  # SIR 2018-5046 data release
}


def _download(cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    for name, item in SB_FILES.items():
        path = cache / name
        if path.exists():
            continue
        meta = requests.get(SB.format(item=item), timeout=120).json()
        url = next(f["url"] for f in meta["files"] if f["name"] == name)
        r = requests.get(url, timeout=600)
        r.raise_for_status()
        path.write_bytes(r.content)
    tif = cache / "b17b_skew.tif"
    if not tif.exists():
        quoted = urllib.parse.quote(PEAKFQ_TIF, safe="")
        url = (
            f"https://code.usgs.gov/api/v4/projects/{PEAKFQ_PROJECT}/repository/files/"
            f"{quoted}/raw?ref={PEAKFQ_COMMIT}"
        )
        r = requests.get(url, timeout=600)
        r.raise_for_status()
        tif.write_bytes(r.content)


def _psf_values(path: Path) -> Dict[str, float]:
    """``GenSkew`` per gage for the weighted-skew analyses of a .psf."""
    out: Dict[str, float] = {}
    text = path.read_text(encoding="latin-1")
    for block in re.split(r"(?m)^Station ", text)[1:]:
        site = block.split()[0][:8]
        fields = {
            k: m.group(1)
            for k in ("SkewOpt", "GenSkew", "SkewSE")
            if (m := re.search(rf"(?m)^\s*{k}\s+(\S+)", block))
        }
        if fields.get("SkewOpt", "").lower() != "weighted":
            continue
        if not math.isclose(float(fields["SkewSE"]), 0.55):
            raise ValueError(f"{site}: SkewSE {fields['SkewSE']}, expected 0.55")
        value = round(float(fields["GenSkew"]), 3)
        if out.get(site, value) != value:
            raise ValueError(f"{site}: analyses disagree, {out[site]} and {value}")
        out[site] = value
    return out


def _table_1_4_values(path: Path) -> Dict[str, float]:
    """Table 1-4's generalized skew per gage, for its weighted-skew analyses."""
    rows = read_sheet(path, 4)  # README, Table 1-1, 1-2, 1-3, 1-4
    if not rows[0][0].startswith("Table 1"):
        raise ValueError(f"sheet 4 is {rows[0][0][:20]!r}, not Table 1-4")
    out: Dict[str, float] = {}
    for row in rows:
        if len(row) < 15 or not re.fullmatch(r"\d{8}\.\d\d", row[1].strip()):
            continue
        if row[11].strip() != "Weighted":
            continue
        if not row[14].strip().startswith("Bulletin 17B"):
            raise ValueError(f"{row[1]}: generalized skew source {row[14]!r}")
        site, value = row[1][:8], round(float(row[13]), 3)
        if out.get(site, value) != value:
            raise ValueError(f"{site}: analyses disagree, {out[site]} and {value}")
        out[site] = value
    return out


def _gage_rows(cache: Path) -> List[Dict[str, str]]:
    new = _psf_values(cache / "ffa_2022examples.psf")
    old = _table_1_4_values(cache / "wymt_exffa_2015.xlsx")
    for site in sorted(set(new) & set(old)):
        if new[site] != old[site]:
            raise ValueError(f"{site}: SIR 2025-5019 {new[site]} vs SIR 2018-5046 {old[site]}")
    # Each gage's state, cached: the Water Data API allows 1,000 requests/hour without a key.
    states_path = cache / "states.json"
    states: Dict[str, str] = (
        json.loads(states_path.read_text(encoding="utf-8")) if states_path.exists() else {}
    )
    rows = []
    for site in sorted(set(new) | set(old)):
        if site not in states:
            props = fetch_monitoring_location(site)
            states[site] = STATE_FIPS.get(str(props.get("state_code") or "").zfill(2), "")
            states_path.write_text(json.dumps(states, indent=1, sort_keys=True), encoding="utf-8")
        state = states[site]
        if state not in STATES:
            continue
        if site in new:
            source, table = "SIR 2025-5019", "ffa_2022examples.psf, GenSkew (SkewSE 0.55)"
        else:
            source, table = "SIR 2018-5046", "wymt_exffa_2015.xlsx Table 1-4, Generalized skew"
        value = new.get(site, old.get(site))
        rows.append(
            {
                "site_no": site,
                "state": state,
                "generalized_skew": f"{value:.3f}",
                "source": source,
                "table": table,
            }
        )
    return rows


def _grid(cache: Path) -> Tuple[Dict[str, object], List[List[str]]]:
    import pyproj
    import rasterio
    from rasterio.windows import Window

    src = rasterio.open(cache / "b17b_skew.tif")
    if src.crs.to_string() != "ESRI:102039":
        raise ValueError(f"unexpected CRS {src.crs}")
    a = src.transform
    if (a.a, a.b, a.d, a.e) != (4000.0, 0.0, 0.0, -4000.0):
        raise ValueError(f"unexpected transform {a}")
    proj = pyproj.Transformer.from_crs("EPSG:4269", src.crs, always_xy=True)
    s, w, n, e = WINDOW_DEG
    xs, ys = [], []
    for lat in (s, n, (s + n) / 2):
        for lon in (w, e, (w + e) / 2):
            x, y = proj.transform(lon, lat)
            xs.append(x)
            ys.append(y)
    col0 = math.floor((min(xs) - a.c) / 4000.0)
    col1 = math.ceil((max(xs) - a.c) / 4000.0)
    row0 = math.floor((a.f - max(ys)) / 4000.0)
    row1 = math.ceil((a.f - min(ys)) / 4000.0)
    # Clip to the raster: Plate I stops at the Canadian border.
    col0, row0 = max(col0, 0), max(row0, 0)
    col1, row1 = min(col1, src.width), min(row1, src.height)
    values = src.read(1, window=Window(col0, row0, col1 - col0, row1 - row0))
    if values.shape != (row1 - row0, col1 - col0):
        raise ValueError(f"read {values.shape}, asked for {(row1 - row0, col1 - col0)}")
    cells = [["" if v > 1e30 or not math.isfinite(v) else f"{v:.3f}" for v in r] for r in values]
    meta: Dict[str, object] = {
        "description": (
            "Bulletin 17B Plate I generalized skew, a window of USGS PeakFQ's "
            "b17b_skew.tif covering MT, ND, SD and WY; values in plate_i_grid.csv.gz, "
            "row 0 northernmost, blank = no data. Built by tools/build_plate_i_skew.py."
        ),
        "source": (
            f"USGS peakfq R package, {PEAKFQ_TIF} at commit {PEAKFQ_COMMIT} "
            "(https://code.usgs.gov/water/peakfqr; CC0)"
        ),
        "crs": "ESRI:102039 (USA Contiguous Albers Equal Area Conic, USGS version; NAD83)",
        "albers": plate_i.ALBERS,
        "x_west": a.c + col0 * 4000.0,
        "y_north": a.f - row0 * 4000.0,
        "cell_m": 4000.0,
        "rows": len(cells),
        "cols": len(cells[0]),
    }
    # The library's own projection must agree with pyproj's, to well within a cell.
    for lat, lon in ((44.5, -116.0), (49.0, -104.0), (41.0, -96.5), (46.9, -113.9)):
        x, y = proj.transform(lon, lat)
        mx, my = plate_i.albers_xy(lat, lon)
        if math.hypot(x - mx, y - my) > 1.0:
            raise ValueError(f"albers_xy({lat}, {lon}) is {math.hypot(x - mx, y - my):.2f} m off")
    return meta, cells


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    _download(CACHE)

    meta, cells = _grid(CACHE)
    (DATA / "plate_i_grid.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    with gzip.GzipFile(DATA / "plate_i_grid.csv.gz", "wb", mtime=0) as raw:
        raw.write("".join(",".join(r) + "\n" for r in cells).encode("ascii"))

    rows = _gage_rows(CACHE)
    with open(DATA / "plate_i_gages.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    by_state: Dict[str, int] = {}
    for r in rows:
        by_state[r["state"]] = by_state.get(r["state"], 0) + 1
    print(f"grid {meta['rows']} x {meta['cols']}; gages {by_state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
