"""Build a state's gage network for ``flowfreq.validation.method_loo``.

Writes ``data/loo_network/WA.csv`` (gages) and ``WA_connections.csv`` (pairs on the same
stream) from files already in the repository, with no network access:

- ``data/regression_study/wa_2016_5118_sites.csv``: SIR 2016-5118's Table 5 basin
  characteristics and Table 8 line 1 (at-site EMA) quantiles. A gage is taken when the
  report prints a regression estimate for it, so whether the equations apply is the
  report's judgment. ``used`` says whether it was in the regressions: the gages that were
  not (redundant with a neighbor, for example) test the equations out of sample;
- the gage catalog: HUC8, coordinates, station name, and the regulated and urban classes,
  which are left out.

The variance of each at-site quantile is computed as the report's refit does
(``tools/wa_region4_refit.py``): the station's standard deviation, weighted skew and number
of peaks, with the regional skew's MSE of 0.18. Table 8 prints no interval for line 1.

**Same stream** is taken from the station name: two gages with the same stream name in the
same HUC8 and an area ratio of 0.5 to 2. That misses a tributary-to-mainstem pair and
would join two creeks of one name in one HUC8.

Usage::

    python tools/build_loo_network.py            # writes the two files
    python tools/build_loo_network.py --report   # and prints docs/METHOD_LOO_WA.md's tables
"""

from __future__ import annotations

import argparse
import re
from itertools import combinations
from pathlib import Path
from typing import List, Tuple

import numpy as np
import pandas as pd

from flowfreq.catalog import load_catalog
from flowfreq.regression.gls import lp3_quantile_sampling_variance
from flowfreq.regression.library import load_state
from flowfreq.validation.method_loo import compare_methods, summarize

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "data" / "regression_study" / "wa_2016_5118_sites.csv"
OUT = ROOT / "data" / "loo_network"
AEPS = (0.5, 0.2, 0.1, 0.04, 0.02, 0.01, 0.005, 0.002)
SKEW_MSE = 0.18  # SIR 2016-5118, Pacific Northwest regional skew
PLACE = re.compile(r"\s+(?:NEAR|NR|AT|ABOVE|ABV|AB|BELOW|BLW|BL|IN|ON|DOWNSTREAM|UPSTREAM)\s+")
AREA_RATIO = 2.0


def stream_name(station: str) -> str:
    """The stream in a station name: ``NACHES RIVER AT OAK FLAT NEAR NILE, WA``."""
    name = PLACE.split(station.upper().split(",")[0])[0]
    for short, full in (("NF", "NORTH FORK"), ("SF", "SOUTH FORK"), ("MF", "MIDDLE FORK")):
        name = re.sub(rf"^{short}\b", full, name)
    return " ".join(name.split())


def build() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """The network and its same-stream pairs."""
    study = pd.read_csv(STUDY, dtype={"site_no": str})
    study = study[(study["state"] == "WA") & study["mu"].notna() & study["qreg_0.01"].notna()]
    catalog = load_catalog()
    catalog = catalog[~catalog["regulation_class"].isin(["regulated", "urban"])]
    catalog = catalog[["site_no", "site_name", "latitude", "longitude", "huc8", "regulation_class"]]
    net = study.merge(catalog, on="site_no", how="inner").sort_values("site_no")
    out = net[["site_no", "state", "site_name", "huc8", "latitude", "longitude"]].copy()
    out.insert(2, "region", net["region"].astype(int).astype(str))
    out["drainage_area_sqmi"] = out["DRNAREA"] = net["DRNAREA"].round(4)
    out["PRECPRIS10"] = net["PRECIP"].round(4)
    out["CANOPY_PCT"] = net["CANOPY_PCT"].round(4)
    out["regulation_class"] = net["regulation_class"]
    out["used"] = net["used"]
    out["n_peaks"] = net["n_peaks"].astype(int)
    for aep in AEPS:
        out[f"log_q_{aep:g}"] = np.log10(net[f"q_{aep:g}"]).round(5)
        variance = lp3_quantile_sampling_variance(
            net["sd"], net["skew_w"], net["n_peaks"], aep, SKEW_MSE
        )
        out[f"variance_{aep:g}"] = np.round(variance, 6)
    stream = out["site_name"].map(stream_name)
    pairs: List[Tuple[str, str, str]] = []
    for (_, name), group in out.groupby([out["huc8"], stream]):
        area = dict(zip(group["site_no"], group["drainage_area_sqmi"]))
        for a, b in combinations(sorted(area), 2):
            if 1 / AREA_RATIO <= area[a] / area[b] <= AREA_RATIO:
                pairs.append((a, b, str(name)))
    return out.reset_index(drop=True), pd.DataFrame(pairs, columns=["site_a", "site_b", "stream"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    network, connections = build()
    OUT.mkdir(parents=True, exist_ok=True)
    network.to_csv(OUT / "WA.csv", index=False, lineterminator="\n")
    connections.to_csv(OUT / "WA_connections.csv", index=False, lineterminator="\n")
    print(f"{len(network)} gages, {len(connections)} pairs")
    if not args.report:
        return
    pairs = list(zip(connections["site_a"], connections["site_b"]))
    frame = compare_methods(network, load_state("WA"), AEPS, connections=pairs)
    for common in (True, False):
        table = summarize(frame, common_sites=common)
        table = table[table["aep"].isin([0.5, 0.01, 0.002])]
        print(f"\ncommon_sites={common}\n{table.round(3).to_string(index=False)}")
    unused = frame[frame["site_no"].isin(network.loc[~network["used"], "site_no"])]
    table = summarize(unused[unused["method"] == "regression"])
    table = table[table["aep"].isin([0.5, 0.01, 0.002])]
    print(f"\nregression, gages not used to fit it\n{table.round(3).to_string(index=False)}")
    print("\nno estimate\n", frame.groupby(["method", "reason"])["site_no"].nunique().to_string())


if __name__ == "__main__":
    main()
