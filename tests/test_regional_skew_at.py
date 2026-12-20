"""Location lookup of the regional skew: ``regional_skew_at_huc``/``_at``/``_for_site``.

The 12-digit HUs below are the real ones of each named USGS gage, taken from
the Watershed Boundary Dataset point query at the gage's NWIS coordinates on
2026-09-27 (for 12340500 also equal to the Water Data API's own
``hydrologic_unit_code``). Offline tests use them directly; network calls are
mocked except in the ``requires_network`` tests.
"""

from __future__ import annotations

import contextlib
from typing import Any, Dict, List

import pandas as pd
import pytest
import requests

import flowfreq.regional_skew as rs_mod
from flowfreq.regional_skew import (
    HUC8_STATES_TABLE,
    RegionalSkewUnavailable,
    load_huc_table,
    regional_skew_at,
    regional_skew_at_huc,
    regional_skew_for_site,
)

PNW_SKEW, PNW_MSE = -0.07, 0.18

PNW_SITES = {
    # site: (HU12, state)
    "12048000": ("171100200306", "WA"),  # Dungeness River near Sequim, WA
    "14306500": ("171002050403", "OR"),  # Alsea River near Tidewater, OR
    "13336500": ("170603020403", "ID"),  # Selway River near Lowell, ID
}

#: Western Montana gages in the Pacific Northwest study's HU 1701. USGS Montana does
#: not use that study; they take Bulletin 17B Plate I (flowfreq.plate_i).
WESTERN_MT_SITES = {
    # site: (HU12, state, approximate (lat, lon))
    "12340500": ("170102040104", "MT", (46.877, -113.932)),  # Clark Fork above Missoula
    "12354000": ("170102040712", "MT", (47.30, -115.09)),  # St. Regis River near St. Regis
}


# ----------------------------------------------------------------------------
# Tables
# ----------------------------------------------------------------------------


def test_packaged_tables_load():
    hucs = load_huc_table()
    assert set(hucs["rule"]) == {"member", "excluded", "boundary", "unresolved"}
    members = hucs[(hucs["rule"] == "member") & (hucs["skew_region"] == "Pacific Northwest")]
    assert sorted(members["huc"]) == [f"17{n:02d}" for n in range(1, 12)]
    assert (members["valid_states"] == "ID;MT;OR;WA").all()
    # 1712 became a provisional Oregon-only member (docs/OREGON_UNRESOLVED_SKEW.md).
    closed = hucs[hucs["skew_region"] == "Pacific Northwest (Oregon closed basins, provisional)"]
    assert closed[["huc", "rule", "valid_states"]].values.tolist() == [["1712", "member", "OR"]]
    # 12040201 (Sabine Lake, LA): SIR 2016-5081 excludes part of it (#204).
    assert sorted(hucs.loc[hucs["rule"] == "unresolved", "huc"]) == ["12040201", "1801"]
    srp = hucs[hucs["skew_region"] == "Snake River Plain"]
    assert srp["huc"].str.len().eq(12).all() and srp["huc"].str[:4].isin(["1704", "1705"]).all()
    assert srp["source"].str.contains("SIR 2016-5083 p. 52").all()
    states = pd.read_csv(HUC8_STATES_TABLE, dtype=str)
    assert states["huc8"].str.len().eq(8).all()
    # #205: the table is nationwide (2,456 HUC8s from WBD on 2026-10-30), so a border HU12
    # in a HUC8 the old 417-row table lacked resolves its states without state=.
    assert len(states) >= 2400 and states["huc8"].is_unique
    assert rs_mod._states_of("010100040101", None) == {"CN", "ME"}  # Aroostook River
    assert rs_mod._states_of("01010002", None) == {"ME"}
    assert rs_mod._states_of("20090009", None) == set()  # Midway Islands: WBD lists no state


@pytest.mark.parametrize(
    "mutate, match",
    [
        (lambda df: df.assign(rule="maybe"), "unknown rule"),
        (lambda df: df.drop(columns=["source"]), "missing columns"),
        (lambda df: pd.concat([df, df.iloc[:1]]), "duplicate HUC"),
        (lambda df: df.assign(huc="170"), "malformed"),
    ],
)
def test_huc_table_validation(tmp_path, mutate, match):
    bad = mutate(load_huc_table())
    path = tmp_path / "hucs.csv"
    bad.to_csv(path, index=False)
    with pytest.raises(ValueError, match=match):
        load_huc_table(path)


# ----------------------------------------------------------------------------
# regional_skew_at_huc -- offline
# ----------------------------------------------------------------------------


@pytest.mark.parametrize("site", sorted(PNW_SITES))
def test_pnw_sites(site, caplog):
    huc, state = PNW_SITES[site]
    rs = regional_skew_at_huc(huc, state)
    assert (rs.skew_region, rs.skew, rs.skew_mse) == ("Pacific Northwest", PNW_SKEW, PNW_MSE)
    assert rs.effective_record_years == 41.0
    assert rs.state == state
    assert "sir2016" in rs.citation


def test_state_inferred_from_huc8():
    # Alsea HUC8 17100205 is Oregon-only.
    rs = regional_skew_at_huc(PNW_SITES["14306500"][0])
    assert rs.state == "OR" and rs.advisory == ""


def test_multistate_huc8_inside_the_study():
    # Lower Selway HUC8 touches ID and MT, both in the study: no state needed,
    # but MT has not adopted it, so the advisory is set.
    rs = regional_skew_at_huc(PNW_SITES["13336500"][0])
    assert rs.state == "ID,MT" and "MT" in rs.advisory


def test_huc8_touching_canada_needs_state():
    # Dungeness-Elwha HUC8 17110020 is tagged CN,WA in the WBD.
    with pytest.raises(RegionalSkewUnavailable, match="Pass state="):
        regional_skew_at_huc(PNW_SITES["12048000"][0])


@pytest.mark.parametrize("site", sorted(WESTERN_MT_SITES))
def test_western_montana_is_plate_i_not_pnw(site, caplog):
    """USGS MT applies Plate I statewide (SIR 2018-5046, SIR 2025-5019), not the PNW study."""
    huc, state, point = WESTERN_MT_SITES[site]
    with pytest.raises(RegionalSkewUnavailable, match="Plate I, which varies by location"):
        regional_skew_at_huc(huc, state)
    rs = regional_skew_at_huc(huc, state, site_no=site, point=point)
    assert rs.skew_region == "Bulletin 17B Plate I" and rs.skew_mse == 0.3025
    assert rs.advisory.startswith("BULLETIN 17B PLATE I") and "BULLETIN 17B PLATE I" in caplog.text
    assert not rs.provisional


def test_western_montana_tabulated_and_mapped_values():
    # Clark Fork above Missoula: SIR 2018-5046 Table 1-4 tabulates -0.189; the Plate I
    # cell at the gage reads -0.188.
    huc = WESTERN_MT_SITES["12340500"][0]
    tab = regional_skew_at_huc(huc, "MT", site_no="12340500")
    assert tab.skew == -0.189 and "Table 1-4" in tab.table and "sir20185046" in tab.citation
    mapped = regional_skew_at_huc(huc, "MT", point=(46.87676389, -113.9321194))
    assert mapped.skew == -0.188 and mapped.table.startswith("Plate I grid cell")
    # A tabulated gage keeps its tabulated value even with a point.
    both = regional_skew_at_huc(huc, "MT", site_no="12340500", point=(46.87676389, -113.9321194))
    assert both.skew == -0.189


def test_snake_river_plain_raises():
    # Snake River near Blackfoot, ID (13069500): an HU12 wholly on the Plain.
    with pytest.raises(RegionalSkewUnavailable, match="Snake River Plain.*p. 52"):
        regional_skew_at_huc("170402061001", "ID")
    with pytest.raises(RegionalSkewUnavailable, match="Snake River Plain"):
        regional_skew_at_huc("170402061001")


@pytest.mark.parametrize(
    "huc, point",
    [
        ("170402090301", (42.7675, -112.8794444)),  # Snake River at Neeley, ID (13077000)
        ("170402180803", (43.5822222, -113.2705556)),  # Big Lost River nr Arco, ID (13132500)
    ],
)
def test_snake_river_plain_boundary_gages_raise(monkeypatch, huc, point):
    # Both HU12s are only partly Plain; both gages are on it (live point
    # query, 2026-09-28).
    monkeypatch.setattr(rs_mod, "_on_snake_river_plain", lambda lat, lon, timeout=60: True)
    with pytest.raises(RegionalSkewUnavailable, match="Snake River Plain"):
        regional_skew_at_huc(huc, "ID", point=point)


def test_snake_river_plain_boundary_needs_a_point():
    # Medicine Lodge Creek near Small, ID (13116500): a PNW study gage in an
    # HU12 that is mostly Plain. Its code alone cannot decide.
    with pytest.raises(RegionalSkewUnavailable, match="regional_skew_at"):
        regional_skew_at_huc("170402150206", "ID")


@pytest.mark.parametrize("on_plain", [True, False])
def test_snake_river_plain_boundary_decided_by_point(monkeypatch, on_plain):
    calls: List[Any] = []

    def fake(lat: float, lon: float, *, timeout: int = 60) -> bool:
        calls.append((lat, lon))
        return on_plain

    monkeypatch.setattr(rs_mod, "_on_snake_river_plain", fake)
    point = (44.25916667, -112.4102778)
    if on_plain:
        with pytest.raises(RegionalSkewUnavailable, match="Snake River Plain"):
            regional_skew_at_huc("170402150206", "ID", point=point)
    else:
        assert regional_skew_at_huc("170402150206", "ID", point=point).skew == PNW_SKEW
    assert calls == [point]


@pytest.mark.parametrize(
    "huc, what",
    [
        ("100301021602", "Missouri River at Fort Benton, MT (06090800)"),
        ("100700041006", "Yellowstone River at Billings, MT (06214500)"),
        ("090400010404", "St. Mary River near Babb, MT (05017500; Hudson Bay)"),
    ],
)
def test_eastern_montana_is_plate_i(huc, what):
    # Plate I by location; the provisional flowfreq study
    # (docs/MONTANA_REGIONAL_SKEW_V2.md) still wins with opt-in.
    with pytest.raises(RegionalSkewUnavailable, match="Plate I"):
        regional_skew_at_huc(huc, "MT")
    rs = regional_skew_at_huc(huc, "MT", point=(47.82, -110.67))
    assert rs.skew_region == "Bulletin 17B Plate I" and not rs.provisional
    assert regional_skew_at_huc(huc, "MT", allow_provisional=True).provisional


def test_state_with_no_huc_membership_raises_or_falls_back():
    # Henry Fork near Henry River, NC (02143000). The Southeastern US study has no
    # HUC membership; NC's single verified row applies only as a labelled state
    # fallback. (Big Sandy River at Bruceton, TN, was this test's site until #204
    # gave Skew Region 2 its HU 05/06/08 rows.)
    with pytest.raises(RegionalSkewUnavailable, match="No verified regional skew study"):
        regional_skew_at_huc("030501020000", "NC", allow_state_fallback=False)
    rs = regional_skew_at_huc("030501020000", "NC")
    assert rs.state == "NC" and rs.advisory.startswith("STATE-LEVEL FALLBACK")
    big_sandy = regional_skew_at_huc("060400050505", "TN")
    assert big_sandy.skew_region == "Skew Region 2 (Gulf of America drainage)"
    assert not big_sandy.advisory


@pytest.mark.parametrize(
    "huc, state, match",
    [
        ("171200030108", "OR", "provisional"),  # Donner und Blitzen, OR (10396000): opt-in
        ("180102010605", "OR", "1801.*unresolved"),  # Williamson River, OR (11502500)
        # Cache Creek near Jackson, WY (13018300): Wyoming is Plate I, which needs a location.
        ("170401030103", "WY", "Plate I, which varies by location"),
        ("170401030103", None, "WY"),  # Greys-Hoback HUC8 touches ID and WY
        ("17020017", None, "CN, outside"),  # Headwaters Columbia River, Canada only
        ("170402100403", None, "Pass state="),  # ID/UT border HU of study gage 13078000
    ],
)
def test_edges_raise(huc, state, match):
    with pytest.raises(RegionalSkewUnavailable, match=match):
        regional_skew_at_huc(huc, state)


def test_wyoming_in_the_pnw_study_area_is_plate_i():
    # Cache Creek near Jackson, WY, in the Snake headwaters (HU 1704). The PNW study does not
    # cover WY; USGS WY practice (SIR 2025-5019) is Plate I.
    rs = regional_skew_at_huc("170401030103", "WY", point=(43.32, -110.68))
    assert (rs.state, rs.skew_region, rs.skew) == ("WY", "Bulletin 17B Plate I", -0.324)


@pytest.mark.parametrize(
    "huc, state, touched",
    [
        ("10190003", "IA", "CO"),  # gave Iowa's statewide skew to a Colorado unit
        ("12040104", "AZ", "TX"),  # gave Arizona's to a Texas one
        ("030501020000", "IA", "NC"),  # an NC/SC unit, asked as IA: Iowa's statewide skew
    ],
)
def test_a_state_the_huc_is_not_in_is_refused(huc, state, touched):
    """A wrong state returned that state's skew (a STATE-LEVEL FALLBACK advisory, no
    word of the mismatch): in a sample of every 25th HUC8, 1,332 of 2,814 such pairs."""
    with pytest.raises(RegionalSkewUnavailable, match=f"lies in {touched}.*not in {state}"):
        regional_skew_at_huc(huc, state)


@pytest.mark.parametrize(
    "huc, state, region, skew",
    [
        # A WA unit; the Pacific Northwest study covers WA and OR.
        ("17020008", "OR", "Pacific Northwest", PNW_SKEW),
        # An OH/PA/WV unit; the Great Lakes and Ohio study covers NY too.
        ("05030101", "NY", "Great Lakes and Ohio River Basins", 0.086),
    ],
)
def test_a_study_shared_with_the_hucs_states_still_answers(huc, state, region, skew):
    rs = regional_skew_at_huc(huc, state)
    assert (rs.skew_region, rs.skew) == (region, skew)


def test_border_hu_resolves_with_state():
    assert regional_skew_at_huc("170402100403", "ID").skew == PNW_SKEW


def test_coarse_huc_partly_excluded_raises():
    # HUC8 17040206 (American Falls) is part Plain, part not.
    with pytest.raises(RegionalSkewUnavailable, match="only partly covered"):
        regional_skew_at_huc("17040206", "ID")


def test_coarse_huc_wholly_inside_resolves():
    assert regional_skew_at_huc("1709").skew_region == "Pacific Northwest"  # Willamette


@pytest.mark.parametrize("huc", ["17010", "abc", "", "1701020401041"])
def test_malformed_huc(huc):
    with pytest.raises(ValueError, match="2-12 digits"):
        regional_skew_at_huc(huc)


# ----------------------------------------------------------------------------
# regional_skew_at / regional_skew_for_site -- mocked network
# ----------------------------------------------------------------------------


class _Resp:
    def __init__(self, payload: Any = None, status: int = 200) -> None:
        self._payload = payload
        self.status_code = status

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Server Error")

    def json(self) -> Dict[str, Any]:
        return self._payload


def _wbd(huc: str, states: str):
    def get(url: str, params: Dict[str, Any], timeout: int) -> _Resp:
        assert url == rs_mod.WBD_HU12_QUERY_URL
        assert params["geometry"] == "-113.9321194,46.87676389"
        return _Resp({"features": [{"attributes": {"huc12": huc, "states": states}}]})

    return get


def test_regional_skew_at_mocked(monkeypatch):
    monkeypatch.setattr(rs_mod.requests, "get", _wbd("170603020403", "ID"))
    rs = regional_skew_at(46.87676389, -113.9321194)
    assert (rs.skew, rs.state) == (PNW_SKEW, "ID")


def test_regional_skew_at_montana_mocked(monkeypatch):
    # The WBD names MT: Plate I at the point.
    monkeypatch.setattr(rs_mod.requests, "get", _wbd("170102040104", "MT"))
    rs = regional_skew_at(46.87676389, -113.9321194)
    assert (rs.skew, rs.state, rs.skew_region) == (-0.188, "MT", "Bulletin 17B Plate I")


def test_regional_skew_at_montana_needs_no_wbd(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("no WBD query is needed when state='MT'")

    monkeypatch.setattr(rs_mod.requests, "get", refuse)
    rs = regional_skew_at(46.87676389, -113.9321194, "MT")
    assert rs.skew == -0.188


def test_regional_skew_at_no_hu(monkeypatch):
    monkeypatch.setattr(rs_mod.requests, "get", lambda *a, **k: _Resp({"features": []}))
    with pytest.raises(RegionalSkewUnavailable, match="No hydrologic unit"):
        regional_skew_at(46.87676389, -113.9321194)


def test_regional_skew_at_service_error(monkeypatch):
    monkeypatch.setattr(rs_mod.requests, "get", lambda *a, **k: _Resp({"error": {"code": 500}}))
    with pytest.raises(rs_mod.requests.RequestException, match="WBD HU12"):
        regional_skew_at(46.87676389, -113.9321194)


def test_regional_skew_at_bad_coordinates():
    with pytest.raises(ValueError, match="latitude"):
        regional_skew_at(146.0, -113.9)


def _hu12(huc: str, states: List[str]):
    def fake(lat: float, lon: float, *, timeout: int = 60):
        return huc, states

    return fake


def test_regional_skew_at_border_hu12_names_the_wbd_states(monkeypatch):
    # An IA/MN border HU12 outside every encoded study: the refusal names the
    # states WBD reported, not the HUC8-states table (which lists no 0708 HUC8).
    monkeypatch.setattr(rs_mod, "huc12_at", _hu12("070802090101", ["MN", "IA"]))
    with pytest.raises(RegionalSkewUnavailable) as exc:
        regional_skew_at(43.5, -93.0)
    msg = str(exc.value)
    assert "touches IA, MN; pass state= to choose the state-level fallback" in msg
    assert "no known state" not in msg
    rs = regional_skew_at(43.5, -93.0, state="IA")  # the caller picks the state
    assert (rs.state, rs.skew) == ("IA", -0.40)
    assert rs.advisory.startswith("STATE-LEVEL FALLBACK")


def test_regional_skew_at_single_state_hu12_falls_back(monkeypatch):
    monkeypatch.setattr(rs_mod, "huc12_at", _hu12("070802090101", ["IA"]))
    rs = regional_skew_at(43.5, -93.0)
    assert (rs.state, rs.skew) == ("IA", -0.40)
    assert rs.advisory.startswith("STATE-LEVEL FALLBACK")


def test_regional_skew_at_border_hu12_with_membership_skips_the_check(monkeypatch):
    # Membership decides there, so the WBD states never block it.
    monkeypatch.setattr(rs_mod, "huc12_at", _hu12("170401030103", ["ID", "WY"]))
    with pytest.raises(RegionalSkewUnavailable) as exc:
        regional_skew_at(43.5, -110.8)
    assert "state-level fallback" not in str(exc.value)


def test_regional_skew_at_passes_the_flag(monkeypatch):
    seen: Dict[str, Any] = {}
    monkeypatch.setattr(rs_mod, "huc12_at", _hu12("070802090101", ["IA", "MN"]))

    def fake(huc, state, **kw):
        seen.update(kw, huc=huc, state=state)
        raise RegionalSkewUnavailable("stop")

    monkeypatch.setattr(rs_mod, "regional_skew_at_huc", fake)
    with pytest.raises(RegionalSkewUnavailable, match="stop"):
        regional_skew_at(43.5, -93.0, allow_state_fallback=False)
    assert seen["allow_state_fallback"] is False
    assert (seen["huc"], seen["state"]) == ("070802090101", None)


def test_regional_skew_for_site_mocked(monkeypatch):
    import flowfreq.waterdata as wd

    monkeypatch.setattr(
        wd,
        "fetch_monitoring_location",
        lambda site, timeout=60: {"hydrologic_unit_code": "170603020403", "state_code": "16"},
    )
    rs = regional_skew_for_site("13336500")
    assert (rs.skew, rs.state) == (PNW_SKEW, "ID")


def test_regional_skew_for_site_without_huc(monkeypatch):
    import flowfreq.waterdata as wd

    monkeypatch.setattr(wd, "fetch_monitoring_location", lambda site, timeout=60: {})
    with pytest.raises(RegionalSkewUnavailable, match="no hydrologic_unit_code"):
        regional_skew_for_site("00000000")


# ----------------------------------------------------------------------------
# Live
# ----------------------------------------------------------------------------


@contextlib.contextmanager
def _skip_on_service_outage():
    """Skip, not fail, when a remote service is down (5xx, connection, timeout).

    The weekly live run failed on 2026-10-05 on a 504 Gateway Time-out from
    hydro.nationalmap.gov (WBD). An outage is not a regression in this code; a
    4xx or a wrong answer still fails.
    """
    try:
        yield
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else 0
        if status >= 500:
            pytest.skip(f"remote service unavailable: {exc}")
        raise
    except (requests.ConnectionError, requests.Timeout) as exc:
        pytest.skip(f"remote service unreachable: {exc}")


@pytest.mark.requires_network
def test_live_point_lookups():
    with _skip_on_service_outage():
        assert regional_skew_at(46.87676389, -113.9321194).skew == -0.188  # 12340500, Plate I
        assert regional_skew_at(44.25916667, -112.4102778).skew == PNW_SKEW  # 13116500
        with pytest.raises(RegionalSkewUnavailable, match="Snake River Plain"):
            regional_skew_at(43.12527778, -112.5188889)  # 13069500
        billings = regional_skew_at(45.800119, -108.468031)  # 06214500
        assert billings.skew_region == "Bulletin 17B Plate I"


@pytest.mark.requires_network
def test_live_site_lookup():
    with _skip_on_service_outage():
        assert regional_skew_for_site("12048000").state == "WA"
        billings = regional_skew_for_site("06214500")
        assert billings.skew_region == "Bulletin 17B Plate I" and billings.state == "MT"
        assert regional_skew_for_site("12340500").skew == -0.189  # tabulated, SIR 2018-5046


def test_outage_helper_skips_5xx_but_not_4xx():
    resp = requests.Response()
    resp.status_code = 504
    with pytest.raises(pytest.skip.Exception):
        with _skip_on_service_outage():
            raise requests.HTTPError("504", response=resp)
    resp4 = requests.Response()
    resp4.status_code = 404
    with pytest.raises(requests.HTTPError):
        with _skip_on_service_outage():
            raise requests.HTTPError("404", response=resp4)


# ----------------------------------------------------------------------------
# provisional regions through the HUC lookup
# ----------------------------------------------------------------------------


def _provisional_tables(tmp_path):
    skew = tmp_path / "skew.csv"
    skew.write_text(
        "state,skew_region,skew,skew_mse,effective_record_years,citation,table,status,notes\n"
        'MT,Test Region,-0.05,0.33,25,"flowfreq study",T,provisional,n\n'
    )
    hucs = tmp_path / "hucs.csv"
    hucs.write_text(
        "huc,skew_region,rule,valid_states,source,notes\n"
        "1003,Test Region,member,MT,src,Missouri headwaters\n"
    )
    return skew, hucs


def test_provisional_huc_region_needs_opt_in(tmp_path):
    skew, hucs = _provisional_tables(tmp_path)
    kw = dict(path=skew, huc_path=hucs)
    # Without opt-in Montana is Plate I, which needs the site's location.
    with pytest.raises(RegionalSkewUnavailable, match="Plate I"):
        regional_skew_at_huc("100301021602", "MT", **kw)
    rs = regional_skew_at_huc("100301021602", "MT", allow_provisional=True, **kw)
    assert rs.provisional and rs.skew == -0.05
    assert rs.advisory.startswith("PROVISIONAL (not USGS)")


def test_provisional_huc_region_respects_valid_states(tmp_path):
    skew, hucs = _provisional_tables(tmp_path)
    with pytest.raises(RegionalSkewUnavailable, match="WY is outside"):
        regional_skew_at_huc("100301021602", "WY", path=skew, huc_path=hucs, allow_provisional=True)


def test_packaged_lookups_unchanged_by_opt_in():
    # No packaged provisional rows change a verified answer.
    a = regional_skew_at_huc(PNW_SITES["12048000"][0], "WA")
    b = regional_skew_at_huc(PNW_SITES["12048000"][0], "WA", allow_provisional=True)
    assert a == b and not b.provisional


# ----------------------------------------------------------------------------
# Map-service retries (#140)
# ----------------------------------------------------------------------------


def _scripted_get(monkeypatch, replies: List[Any]) -> List[float]:
    """Make ``requests.get`` answer ``replies`` in order; return the sleeps taken."""
    sleeps: List[float] = []
    it = iter(replies)

    def fake_get(url, params=None, timeout=None):
        reply = next(it)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr(rs_mod.requests, "get", fake_get)
    monkeypatch.setattr(rs_mod.time, "sleep", sleeps.append)
    return sleeps


HU12_PAYLOAD = {"features": [{"attributes": {"huc12": "170102040104", "states": "MT"}}]}


def test_huc12_at_retries_a_gateway_timeout(monkeypatch):
    sleeps = _scripted_get(
        monkeypatch, [_Resp(status=504), requests.Timeout("read timed out"), _Resp(HU12_PAYLOAD)]
    )
    assert rs_mod.huc12_at(46.8, -114.0) == ("170102040104", ["MT"])
    assert sleeps == [2.0, 4.0]


def test_huc12_at_gives_up_after_three_attempts(monkeypatch):
    sleeps = _scripted_get(monkeypatch, [_Resp(status=504)] * 3)
    with pytest.raises(requests.RequestException, match="WBD HU12 query failed.*504"):
        rs_mod.huc12_at(46.8, -114.0)
    assert sleeps == [2.0, 4.0]


def test_huc12_at_does_not_retry_a_client_error(monkeypatch):
    sleeps = _scripted_get(monkeypatch, [_Resp(status=400)])
    with pytest.raises(requests.RequestException, match="400"):
        rs_mod.huc12_at(46.8, -114.0)
    assert sleeps == []


def test_snake_river_plain_query_retries(monkeypatch):
    sleeps = _scripted_get(monkeypatch, [_Resp(status=502), _Resp({"features": []})])
    assert rs_mod._on_snake_river_plain(43.1, -112.5) is True
    assert sleeps == [2.0]
