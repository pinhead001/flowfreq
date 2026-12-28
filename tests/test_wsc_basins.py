"""ECCC's basin polygons (``flowfreq.wsc_basins``).

The fixture is five small basins cut from ECCC's ``MDA_ADP_11.zip`` (June 2024 version),
in the archive's own layout. ``PUBLISHED`` is the ``Area_km2`` ECCC prints for each.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from flowfreq import wsc_basins

FIXTURES = Path(__file__).parent / "fixtures" / "wsc_basins"
PUBLISHED = {
    "11AB025": 0.3159,
    "11AC032": 0.4716,
    "11AC035": 0.693,
    "11AC046": 1.935,
    "11AD002": 1.1133,
}


@pytest.mark.parametrize("station", sorted(PUBLISHED))
def test_area_matches_the_published_area(station: str) -> None:
    basin = wsc_basins.basin(station, FIXTURES)
    assert basin.published_area_km2 == pytest.approx(PUBLISHED[station])
    assert basin.area_km2 == pytest.approx(PUBLISHED[station], rel=1e-3)
    # HYDAT's gross area is printed to two decimals; the polygons agree within 1.3 percent.
    assert abs(basin.area_difference_percent) < 1.3


def test_basin_fields() -> None:
    basin = wsc_basins.basin("11ad002", FIXTURES)
    assert (basin.station, basin.name) == ("11AD002", "BROWN DITCH NEAR DIVIDE")
    assert basin.version.startswith("June 2024")
    latitude, longitude = basin.centroid
    ring = basin.polygons[0][0]
    assert ring[:, 1].min() < latitude < ring[:, 1].max()
    assert ring[:, 0].min() < longitude < ring[:, 0].max()
    assert (latitude, longitude) == pytest.approx((49.1601, -109.1483), abs=1e-4)


def test_read_basins_whole_file_and_subset() -> None:
    path = FIXTURES / "MDA_ADP_11.zip"
    assert sorted(wsc_basins.read_basins(path)) == sorted(PUBLISHED)
    assert list(wsc_basins.read_basins(path, ["11AC035", "11ZZ999"])) == ["11AC035"]


def test_a_square_degree_at_the_equator_and_a_hole() -> None:
    square = [(0, 0), (1, 0), (1, 1), (0, 1)]
    hole = [(0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75)]
    whole = wsc_basins.polygon_area_km2([[square]])
    # 111.319 km of longitude by 110.574 km of latitude.
    assert whole == pytest.approx(111.319 * 110.574, rel=2e-4)
    holed = wsc_basins.polygon_area_km2([[square, hole]])
    assert whole - holed == pytest.approx(wsc_basins.polygon_area_km2([[hole]]))
    assert wsc_basins.polygon_area_km2([[square], [hole]]) > whole


def test_area_mismatch_is_refused_unless_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wsc_basins, "_hydat_gross", lambda station: 2.0)
    with pytest.raises(wsc_basins.BasinAreaMismatch, match="HYDAT gross 2.0 km2"):
        wsc_basins.basin("11AD002", FIXTURES)
    basin = wsc_basins.basin("11AD002", FIXTURES, allow_area_mismatch=True)
    assert basin.area_difference_percent == pytest.approx(-44.3, abs=0.1)


def test_missing_archive_station_and_bad_number(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="MDA_ADP_08.zip"):
        wsc_basins.basin("08NH021", tmp_path)
    with pytest.raises(LookupError, match="none for 11AA001"):
        wsc_basins.basin("11AA001", FIXTURES)
    with pytest.raises(ValueError, match="not a Water Survey of Canada"):
        wsc_basins.archive_name("12322000")
    with pytest.raises(ValueError, match="at least three points"):
        wsc_basins.polygon_area_km2([[[(0, 0), (1, 1)]]])


def test_fetch_downloads_the_archive_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_download(name: str, target: Path) -> None:
        calls.append(name)
        shutil.copy(FIXTURES / name, target)

    monkeypatch.setattr(wsc_basins, "_download", fake_download)
    assert wsc_basins.basin("11AC046", tmp_path, fetch=True).area_km2 == pytest.approx(
        1.935, rel=1e-3
    )
    wsc_basins.basin("11AC032", tmp_path, fetch=True)
    assert calls == ["MDA_ADP_11.zip"]


def test_download_sends_no_usgs_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = {}

    class Response:
        content = b"zip bytes"

    def fake_request(url, params, timeout, *, send_api_key=True):  # type: ignore[no-untyped-def]
        seen.update(url=url, send_api_key=send_api_key)
        return Response()

    monkeypatch.setattr("flowfreq.waterdata.request", fake_request)
    wsc_basins._download("MDA_ADP_11.zip", tmp_path / "MDA_ADP_11.zip")
    assert seen == {"url": f"{wsc_basins.BASIN_POLYGONS_URL}/MDA_ADP_11.zip", "send_api_key": False}
    assert (tmp_path / "MDA_ADP_11.zip").read_bytes() == b"zip bytes"
