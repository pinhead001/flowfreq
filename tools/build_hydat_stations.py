"""Build ``flowfreq/data/hydat_stations.csv.gz`` from a HYDAT SQLite file.

HYDAT's regulation table (``STN_REGULATION``) is not served by Environment and Climate Change
Canada's GeoMet API, only in the quarterly SQLite file (about 280 MB zipped, 1.3 GB open):
https://collaboration.cmc.ec.gc.ca/cmc/hydrometrics/www/ . This script reads that file once and
writes the station list with the regulation flag, so flowfreq needs the big file only to refresh.

    python tools/build_hydat_stations.py /path/to/Hydat.sqlite3
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "flowfreq" / "data"

QUERY = """
SELECT s.STATION_NUMBER AS station, s.STATION_NAME AS name, s.PROV_TERR_STATE_LOC AS province,
       s.HYD_STATUS AS status, s.LATITUDE AS latitude, s.LONGITUDE AS longitude,
       s.DRAINAGE_AREA_GROSS AS drainage_area_gross_km2,
       s.DRAINAGE_AREA_EFFECT AS drainage_area_effective_km2,
       s.RHBN AS rhbn, s.REAL_TIME AS real_time,
       r.REGULATED AS regulated, r.YEAR_FROM AS regulated_from, r.YEAR_TO AS regulated_to
FROM STATIONS s LEFT JOIN STN_REGULATION r ON r.STATION_NUMBER = s.STATION_NUMBER
ORDER BY s.STATION_NUMBER
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sqlite", type=Path, help="path to Hydat.sqlite3")
    args = parser.parse_args()
    database = args.sqlite.resolve()
    if not database.is_file():
        raise SystemExit(f"{database} is not a file")
    # A plain path, not a URI: nothing in the argument can add connection options.
    with sqlite3.connect(database) as connection:
        stations = pd.read_sql_query(QUERY, connection)
        version = connection.execute("SELECT Version, Date FROM VERSION").fetchone()
    if stations["station"].duplicated().any():
        raise SystemExit("a station has more than one regulation row; the join needs a rule")
    for column in ("rhbn", "real_time", "regulated", "regulated_from", "regulated_to"):
        stations[column] = stations[column].astype("Int64")
    stations.to_csv(DATA / "hydat_stations.csv.gz", index=False)
    meta = {
        "source": "HYDAT, Water Survey of Canada, Environment and Climate Change Canada",
        "hydat_version": str(version[0]),
        "hydat_date": str(version[1])[:10],
        "stations": int(len(stations)),
        "with_regulation_flag": int(stations["regulated"].notna().sum()),
        "regulated": int((stations["regulated"] == 1).sum()),
    }
    (DATA / "hydat_stations.meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(meta)  # noqa: T201 - a command-line tool
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
