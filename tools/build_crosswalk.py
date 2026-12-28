"""Check candidate USGS-WSC boundary pairs and write the crosswalk and its test fixture.

For each candidate both agencies' annual peaks are downloaded and the peaks they share are
counted (``flowfreq.crosswalk.compare_peaks``). A candidate goes into
``flowfreq/data/usgs_wsc_crosswalk.csv`` only if it is marked ``same_site`` below and meets the
listing rule. ``same_site`` is a person's reading of the two station names this script prints:
it is not computed. Every candidate's peaks, listed or not, go into the test fixture, so the
test can recompute every count.

    python tools/build_crosswalk.py
"""

from __future__ import annotations

import datetime
import logging
from pathlib import Path

import pandas as pd

from flowfreq import wsc
from flowfreq.crosswalk import compare_peaks, passes_listing_rule
from flowfreq.peak_sources import HydatGeometBackend
from flowfreq.usgs import USGSgage

ROOT = Path(__file__).resolve().parent.parent
CROSSWALK = ROOT / "flowfreq" / "data" / "usgs_wsc_crosswalk.csv"
FIXTURES = ROOT / "tests" / "fixtures" / "crosswalk"

#: usgs_site, wsc_station, basin, same_site (both station names read and found to be one site).
CANDIDATES = (
    ("05020500", "05AE027", "St. Mary", True),
    ("06133000", "11AA025", "Milk", True),
    ("06135000", "11AA031", "Milk", True),
    ("05102500", "05OC001", "Red", True),
    ("05114000", "05ND007", "Souris", True),
    ("05124000", "05NF012", "Souris", True),
    ("12399500", "08NE058", "Columbia", True),
    ("12322000", "08NH021", "Columbia", True),
    ("12398600", "08NE010", "Columbia", True),
    ("12442500", "08NL022", "Columbia", True),
    ("12439500", "08NM127", "Columbia", True),
    # Written from memory in the design, and wrong: this is the North Fork Milk River.
    ("06133500", "11AA025", "Milk", False),
)


def main() -> int:
    logging.basicConfig(level=logging.ERROR)
    today = datetime.date.today().isoformat()
    listed, rejected, peaks = [], [], []
    for usgs_site, wsc_station, basin, same_site in CANDIDATES:
        gage = USGSgage(usgs_site)
        usgs_peaks = gage.download_peak_flow()
        wsc_peaks = HydatGeometBackend().fetch_peaks(wsc_station)
        counts = compare_peaks(usgs_peaks, wsc_peaks)
        info = wsc.station_info(wsc_station)
        row = {
            "usgs_site": usgs_site,
            "wsc_station": wsc_station,
            "usgs_name": gage.site_name,
            "wsc_name": info.name,
            "basin": basin,
            "checked": today,
            **counts,
        }
        passes = passes_listing_rule(counts["n_same_date"], counts["n_agree"])
        if same_site and passes:
            flagged = "; WSC flags it regulated" if info.regulated else ""
            listed.append({**row, "note": f"both agencies name the site{flagged}"})
        else:
            why = "not the same site" if not same_site else "fails the listing rule"
            rejected.append({**row, "note": why})
        for agency, site, frame in (
            ("usgs", usgs_site, usgs_peaks),
            ("wsc", wsc_station, wsc_peaks),
        ):
            kept = frame.dropna(subset=["peak_date", "peak_flow_cfs"])
            code = kept.get("qualification_code" if agency == "usgs" else "source_symbol")
            peaks.append(
                pd.DataFrame(
                    {
                        "agency": agency,
                        "site": site,
                        "peak_date": pd.to_datetime(kept["peak_date"]).dt.strftime("%Y-%m-%d"),
                        "peak_flow_cfs": kept["peak_flow_cfs"].map(lambda v: f"{v:.10g}"),
                        "code": "" if code is None else code.fillna("").astype(str),
                    }
                )
            )
    FIXTURES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(listed).to_csv(CROSSWALK, index=False)
    pd.DataFrame(rejected).to_csv(FIXTURES / "rejected_candidates.csv", index=False)
    pd.concat(peaks).drop_duplicates().to_csv(FIXTURES / "candidate_peaks.csv.gz", index=False)
    for name, rows in (("listed", listed), ("rejected", rejected)):
        for row in rows:
            print(name, row)  # noqa: T201 - a command-line tool
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
