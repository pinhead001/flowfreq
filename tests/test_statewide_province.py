"""Bulletin 17C over a province's HYDAT stations (``statewide.run_province``)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from flowfreq import statewide, wsc

_PEAKS = pd.read_csv(
    Path(__file__).parent / "fixtures" / "crosswalk" / "candidate_peaks.csv.gz",
    dtype={"site": str},
    parse_dates=["peak_date"],
)
# Alberta's two boundary stations in the fixture; HYDAT flags both regulated.
ALBERTA = ("05AE027", "11AA025")


def hydat_peaks(station: str) -> pd.DataFrame:
    rows = _PEAKS[(_PEAKS["agency"] == "wsc") & (_PEAKS["site"] == station)]
    return pd.DataFrame(
        {"water_year": rows["peak_date"].dt.year, "peak_flow_cfs": rows["peak_flow_cfs"]}
    )


PEAKS = {station: hydat_peaks(station) for station in ALBERTA}
STATIONS = wsc.load_stations().loc[list(ALBERTA)]


def test_regulated_stations_are_refused_rows() -> None:
    run = statewide.run_province("AB", stations=STATIONS, peaks=PEAKS)
    assert run.state == "AB"
    assert [r.site_no for r in run.rows] == ["05AE027", "11AA025"]
    assert {r.status for r in run.rows} == {statewide.REFUSED}
    assert run.rows[0].reason == "HYDAT flags the record regulated"
    assert run.rows[1].reason == "HYDAT flags the record regulated since 1900"


def test_allowed_stations_fit_with_station_skew() -> None:
    run = statewide.run_province("ab", stations=STATIONS, peaks=PEAKS, allow_regulated=True)
    assert {r.status for r in run.rows} == {statewide.FITTED}
    row = run.rows[0]
    assert (row.n_peaks, row.first_year) == (len(PEAKS["05AE027"]), 1908)
    result = row.result
    assert result is not None and result["error"] is None
    table = run.table()
    assert len(table) == 2 and (table["status"] == statewide.FITTED).all()


def test_one_station_allowed_by_override_and_cut_at_a_year() -> None:
    run = statewide.run_province(
        "AB",
        stations=STATIONS,
        peaks=PEAKS,
        through_year=1990,
        overrides={"11aa025": {"why": "natural upstream of the canal", "allow_regulated": True}},
    )
    refused, fitted = run.rows
    assert refused.status == statewide.REFUSED
    assert fitted.status == statewide.FITTED and fitted.last_year <= 1990
    assert fitted.override == "natural upstream of the canal"


def test_without_peaks_or_fetch_a_station_is_refused() -> None:
    run = statewide.run_province("AB", stations=STATIONS, allow_regulated=True)
    assert [r.reason for r in run.rows] == ["no peaks supplied"] * 2
    short = {"05AE027": PEAKS["05AE027"].head(5)}
    run = statewide.run_province("AB", stations=STATIONS.head(1), peaks=short, allow_regulated=True)
    assert run.rows[0].reason == "5 peaks, fewer than 10"


def test_reference_network_only_and_the_shipped_list() -> None:
    # The whole shipped list for a small territory, nothing fetched: every row a refusal.
    run = statewide.run_province("NU", reference_network_only=True)
    listed = wsc.load_stations()
    expected = listed[(listed["province"] == "NU") & (listed["rhbn"] == 1)]
    assert len(run.rows) == len(expected) > 0
    assert {r.status for r in run.rows} == {statewide.REFUSED}


def test_bad_input() -> None:
    with pytest.raises(ValueError, match="no HYDAT station in province 'ZZ'"):
        statewide.run_province("ZZ")
    with pytest.raises(ValueError, match="need a 'why'"):
        statewide.run_province("AB", stations=STATIONS, overrides={"05AE027": {}})
    with pytest.raises(ValueError, match="not in the run"):
        statewide.run_province("AB", stations=STATIONS, overrides={"08NE058": {"why": "x"}})


def test_cli_province_offline(tmp_path: Path) -> None:
    from click.testing import CliRunner

    from flowfreq.cli import cli

    out = tmp_path / "nu.csv"
    base = ["statewide", "NU", "--cache-dir", str(tmp_path), "--out", str(out), "--offline"]
    result = CliRunner().invoke(cli, [*base, "--province", "--reference-network"])
    assert result.exit_code == 0, result.output
    listed = wsc.load_stations()
    table = pd.read_csv(out)
    assert len(table) == ((listed["province"] == "NU") & (listed["rhbn"] == 1)).sum()
    assert (table["status"] == "refused").all()
    # The province options mean nothing for a state, and an unknown province is an error.
    assert CliRunner().invoke(cli, [*base, "--reference-network"]).exit_code == 2
    unknown = CliRunner().invoke(cli, ["statewide", "ZZ", *base[2:], "--province"])
    assert unknown.exit_code == 1 and "no HYDAT station" in unknown.output
