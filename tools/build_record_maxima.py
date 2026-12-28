"""Build ``flowfreq/data/gage_peak_maxima.csv.gz``: the largest recorded peak at each catalog gage.

Peaks come from the USGS Water Data API, one bulk query per state, paced and cached as in
``tools/build_gage_catalog.py``. A national build is under 100 requests; without a key the API
allows 1000 an hour. An interrupted build resumes from ``--cache``.

It also compares WSP 1887's Table 1 (``flowfreq/data/record_floods.csv``) with the peak file and
stores, for a flood the peak file has on the same date at another size, the peak file's figure
(``revised_1887_cfs``), so that a superseded value is not used.

Usage::

    python tools/build_record_maxima.py --cache build/record_maxima
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from build_gage_catalog import BASE, POSTAL_FIPS, Paced, _cached  # noqa: E402

from flowfreq.catalog import load_catalog  # noqa: E402
from flowfreq.peak_codes import parse_codes  # noqa: E402
from flowfreq.peak_sources import DATE_PRECISION_TOKENS, qualifiers_to_codes  # noqa: E402
from flowfreq.record_floods import (  # noqa: E402
    EXCLUDED_CODES,
    MAXIMA_META_PATH,
    MAXIMA_PATH,
    load_record_floods,
)

logger = logging.getLogger("build_record_maxima")

COLUMNS = [
    "site_no",
    "peak_cfs",
    "date",
    "codes",
    "years",
    "first_water_year",
    "last_water_year",
    "revised_1887_cfs",
]
#: Two printings of one flood: closer than this is rounding, not a revision.
ROUNDING = 0.006


def state_peaks(api: Paced, fips: str, cache: Path, refresh: bool) -> List[Dict[str, Any]]:
    """Every discharge peak of a state, as the API's properties."""
    params = {
        "f": "json",
        "state_code": fips,
        "parameter_code": "00060",
        "properties": "monitoring_location_id,water_year,value,qualifier,time",
        "skipGeometry": "true",
        "limit": 50000,
    }
    return list(
        _cached(
            cache / f"peaks_{fips}.json",
            refresh,
            lambda: [f["properties"] for f in api.all_features(f"{BASE}/peaks/items", params)],
        )
    )


def printed_date(time: Optional[str], qualifiers: Optional[Iterable[str]]) -> str:
    """The date as precisely as it is known: ``1897-03`` when the day is not."""
    text = str(time or "")[:10]
    tokens = {str(q).upper() for q in qualifiers or ()} & DATE_PRECISION_TOKENS
    if "MONTHUNKNOWN" in tokens:
        return text[:4]
    return text[:7] if "DAYUNKNOWN" in tokens else text


def site_maximum(peaks: Sequence[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """The largest usable peak of one gage, or None when no peak is usable."""
    best: Optional[Dict[str, Any]] = None
    years = set()
    for peak in peaks:
        if peak.get("value") in (None, "") or not float(peak["value"]) > 0:
            continue
        codes = qualifiers_to_codes(peak.get("qualifier"))
        if parse_codes(codes) & EXCLUDED_CODES:
            continue
        years.add(int(peak["water_year"]))
        flow = float(peak["value"])
        if best is None or flow > best["peak_cfs"]:
            date = printed_date(peak.get("time"), peak.get("qualifier"))
            best = {"peak_cfs": flow, "date": date, "codes": codes}
    if best is None:
        return None
    return {
        **best,
        "years": len(years),
        "first_water_year": min(years),
        "last_water_year": max(years),
    }


def revised(printed_cfs: float, date: str, peaks: Sequence[Mapping[str, Any]]) -> Optional[float]:
    """The peak file's figure for a printed flood, when it has that flood at another size."""
    same = []
    for peak in peaks:
        if peak.get("value") in (None, ""):
            continue
        flow = float(peak["value"])
        if abs(flow / printed_cfs - 1) <= ROUNDING:
            return None
        # A bare year would match any peak of that year.
        if len(date) >= 7 and str(peak.get("time") or "").startswith(date):
            same.append(flow)
    return max(same) if same else None


def build(by_site: Mapping[str, Sequence[Mapping[str, Any]]]) -> pd.DataFrame:
    """One row per gage that has a usable peak or a revised Table 1 flood."""
    table = load_record_floods()
    printed = table[table["site_no"] != ""].drop_duplicates("site_no").set_index("site_no")
    rows = []
    for site, peaks in by_site.items():
        row = site_maximum(peaks) or {}
        if site in printed.index:
            flood = printed.loc[site]
            row["revised_1887_cfs"] = revised(float(flood["peak_cfs"]), str(flood["date"]), peaks)
        if any(value is not None for value in row.values()):
            rows.append({"site_no": site, **row})
    out = pd.DataFrame(rows).reindex(columns=COLUMNS).sort_values("site_no", ignore_index=True)
    for name in ("years", "first_water_year", "last_water_year"):
        out[name] = out[name].astype("Int64")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, default=ROOT / "build" / "record_maxima")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache")
    parser.add_argument("--pace", type=float, default=1.0, help="seconds between requests")
    parser.add_argument("--states", nargs="+", help="only download these states to the cache")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    catalog = load_catalog()
    wanted = set(catalog["site_no"]) | set(load_record_floods()["site_no"]) - {""}
    api = Paced(args.pace)
    by_site: Dict[str, List[Dict[str, Any]]] = {}
    for state in args.states or sorted(catalog["state"].unique()):
        peaks = state_peaks(api, POSTAL_FIPS[state], args.cache, args.refresh)
        logger.info("%s: %d peaks (%d requests so far)", state, len(peaks), api.calls)
        for peak in peaks:
            site = str(peak["monitoring_location_id"]).split("-", 1)[1]
            if site in wanted:
                by_site.setdefault(site, []).append(peak)
    if args.states:
        return 0
    out = build(by_site)
    out.to_csv(
        MAXIMA_PATH,
        index=False,
        lineterminator="\n",
        float_format="%.10g",
        compression={"method": "gzip", "mtime": 0},
    )
    meta = {
        "built": dt.date.today().isoformat(),
        "gages": int(out["peak_cfs"].notna().sum()),
        "catalog_gages": len(catalog),
        "peaks_read": sum(len(p) for p in by_site.values()),
        "excluded_codes": sorted(EXCLUDED_CODES),
        "table_1_floods_revised": int(out["revised_1887_cfs"].notna().sum()),
        "source": "USGS Water Data OGC API, collections/peaks (parameter_code 00060)",
        "tool": "tools/build_record_maxima.py",
    }
    MAXIMA_META_PATH.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n")
    logger.info("%s", json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
