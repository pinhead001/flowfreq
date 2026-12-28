"""Download HYDAT annual maxima for whole provinces, as fixtures for Canadian test work.

Two files per province in ``tests/fixtures/canada_ffa/``:

``hydat_<prov>_instantaneous_peaks.csv.gz``
    ``ANNUAL_INSTANT_PEAKS``, maximum discharge only: station, year, date, peak (m3/s), symbol.
``hydat_<prov>_daily_maxima.csv.gz``
    ``ANNUAL_STATISTICS``, discharge: station, year, maximum daily mean (m3/s), date, symbol.

Values are as Environment and Climate Change Canada's GeoMet API serves them: m3/s, calendar
years, nothing converted or recoded. ``hydat_fetched.json`` records the date and row counts.
HYDAT is revised quarterly, so a refetch can differ from a published study's snapshot.

    python tools/fetch_canada_peaks.py NL ON BC
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from flowfreq.peak_sources import (
    _GEOMET_PAGE_LIMIT,
    _GEOMET_SERVICE,
    GEOMET_ANNUAL_PEAKS_URL,
    GEOMET_ANNUAL_STATISTICS_URL,
    HYDAT_ATTRIBUTION,
)
from flowfreq.waterdata import _get_all_features

TARGET = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "canada_ffa"
TIMEOUT_S = 180

logger = logging.getLogger("fetch_canada_peaks")


def _rows(url: str, province: str, what: str) -> List[Dict[str, Any]]:
    params = {
        "f": "json",
        "skipGeometry": "true",
        "limit": _GEOMET_PAGE_LIMIT,
        "PROV_TERR_STATE_LOC": province,
        "DATA_TYPE_EN": "Discharge",
        # Without a sort the service's pages overlap past the first: a 2026-12-28 fetch of
        # Ontario returned 3626 rows twice and so left as many out.
        "sortby": "IDENTIFIER",
    }
    features = _get_all_features(
        url, params, TIMEOUT_S, what, send_api_key=False, service=_GEOMET_SERVICE
    )
    return [f["properties"] for f in features]


def _unique(frame: pd.DataFrame) -> pd.DataFrame:
    """``frame`` sorted, or ``ValueError`` if a station has a year twice."""
    repeated = frame[frame.duplicated(["station", "year"], keep=False)]
    if not repeated.empty:
        raise ValueError(
            f"{len(repeated)} rows repeat a station and year, first "
            f"{repeated.iloc[0]['station']} {repeated.iloc[0]['year']}: the pages overlapped"
        )
    return frame.sort_values(["station", "year"]).reset_index(drop=True)


def _year(identifier: str, position: int) -> int:
    return int(identifier.split(".")[position])


def instantaneous_peaks(province: str) -> pd.DataFrame:
    """Annual maximum instantaneous discharges of every station in ``province``."""
    rows = [
        r
        for r in _rows(GEOMET_ANNUAL_PEAKS_URL, province, f"{province} annual peaks")
        if r["PEAK_CODE_EN"] == "Maximum" and r["PEAK"] is not None
    ]
    frame = pd.DataFrame(
        {
            "station": [r["STATION_NUMBER"] for r in rows],
            # <name>.<year>.discharge-debit.maximum-maximale; a name can hold a period.
            "year": [int(r["IDENTIFIER"].rsplit(".", 3)[1]) for r in rows],
            "date": [r["DATE"] for r in rows],
            "peak_cms": [float(f"{float(r['PEAK']):.7g}") for r in rows],
            "symbol": [r["SYMBOL_EN"] or "" for r in rows],
        }
    )
    return _unique(frame)


def daily_maxima(province: str) -> pd.DataFrame:
    """Annual maximum daily mean discharges of every station in ``province``."""
    rows = [
        r
        for r in _rows(GEOMET_ANNUAL_STATISTICS_URL, province, f"{province} annual statistics")
        if r["MAX_VALUE"] is not None
    ]
    frame = pd.DataFrame(
        {
            "station": [r["STATION_NUMBER"] for r in rows],
            "year": [_year(r["IDENTIFIER"], 1) for r in rows],
            "max_daily_cms": [float(f"{float(r['MAX_VALUE']):.7g}") for r in rows],
            "date": [r["MAX_DATE"] for r in rows],
            "symbol": [r["MAX_SYMBOL_EN"] or "" for r in rows],
        }
    )
    return _unique(frame)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("provinces", nargs="+", help="two-letter codes, such as NL ON BC")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    TARGET.mkdir(parents=True, exist_ok=True)
    log_path = TARGET / "hydat_fetched.json"
    log: Dict[str, Any] = json.loads(log_path.read_text()) if log_path.exists() else {}
    log["attribution"] = HYDAT_ATTRIBUTION
    for province in (p.upper() for p in args.provinces):
        peaks = instantaneous_peaks(province)
        daily = daily_maxima(province)
        low = province.lower()
        peaks.to_csv(TARGET / f"hydat_{low}_instantaneous_peaks.csv.gz", index=False)
        daily.to_csv(TARGET / f"hydat_{low}_daily_maxima.csv.gz", index=False)
        log[province] = {
            "fetched": dt.date.today().isoformat(),
            "instantaneous_rows": len(peaks),
            "instantaneous_stations": int(peaks["station"].nunique()),
            "daily_rows": len(daily),
            "daily_stations": int(daily["station"].nunique()),
        }
        logger.info("%s: %s", province, log[province])
    log_path.write_text(json.dumps(log, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
