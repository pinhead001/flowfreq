"""A Montana basin is never area-weighted across channel-width methods.

SIR 2020-5142 fits one set per hydrologic region and channel-width method: AC (active-channel
width), BF (bankfull width) and RS (width from aerial photographs), stored as regions such as
"NW-BF" and "NWF-AC". A channel width is measured one way at a site, so a basin spanning two
regions is weighted over sets of one method; a mix (NW-BF with NWF-AC) is refused, naming the
matching pairs. Same-method combinations and the 2015 sets (NW, NWF) are unaffected.
"""

from __future__ import annotations

import copy
import json

import pytest

from flowfreq import estimate_from_characteristics
from flowfreq.regression.library import DATA_DIR, EquationsUnavailable, load_state, parse_state
from flowfreq.streamstats import RegressionRegionLocation
from flowfreq.ungaged import assemble, region_for_nss_code

HYDRO = ["ECP", "NEP", "NW", "NWF", "SEP", "SW", "UYCM", "W"]
WIDTHS = {"WACTCH": 30.0, "WBANKFULL": 40.0, "CHANWD_RS": 50.0}


def _estimate(regions, **kwargs):
    return estimate_from_characteristics(
        "MT", dict(WIDTHS), region=regions, aeps=[0.1], lat=48.0, lon=-112.5, **kwargs
    )


def test_the_library_groups_the_sets_by_method():
    lib = load_state("MT")
    assert len(lib.method_groups) == 1
    group = lib.method_groups[0]
    assert group.methods == ("BF", "AC", "RS")
    assert sorted(group.regions) == HYDRO
    for hydro, sets in group.regions.items():
        assert sets == tuple(f"{hydro}-{m}" for m in group.methods)
    assert group.method_of("NWF-AC") == "AC" and group.method_of("NW") is None


@pytest.mark.parametrize(
    "mixed", [("NW-BF", "NWF-AC"), ("NW-AC", "NWF-RS"), ("ECP-RS", "SEP-BF"), ("W-AC", "SW-BF")]
)
def test_a_basin_weighted_across_methods_is_refused(mixed):
    with pytest.raises(EquationsUnavailable) as err:
        _estimate({mixed[0]: 40.0, mixed[1]: 60.0})
    text = str(err.value)
    assert all(code in text for code in mixed)
    assert "measured one way at a site" in text
    a, b = (code.split("-")[0] for code in mixed)
    for method in ("BF", "AC", "RS"):
        assert f"{a}-{method} with {b}-{method}" in text


def test_the_refusal_names_the_pairs():
    with pytest.raises(EquationsUnavailable) as err:
        _estimate({"NW-BF": 40.0, "NWF-AC": 60.0})
    assert "NW-BF with NWF-BF, NW-AC with NWF-AC or NW-RS with NWF-RS" in str(err.value)


@pytest.mark.parametrize("method", ["BF", "AC", "RS"])
def test_one_method_is_weighted_as_before(method):
    regions = {f"NW-{method}": 40.0, f"NWF-{method}": 60.0}
    alone = [float(_estimate(code).quantiles.loc[0, "flow_cfs"]) for code in regions]
    flow = float(_estimate(regions).quantiles.loc[0, "flow_cfs"])
    assert flow == pytest.approx(0.4 * alone[0] + 0.6 * alone[1])


def test_the_2015_sets_are_unaffected():
    est = estimate_from_characteristics(
        "MT",
        {"CONTDA": 100.0, "PRECIP": 15.0},
        region={"NW": 40.0, "NWF": 60.0},
        aeps=[0.1],
        lat=48.0,
        lon=-112.5,
    )
    assert float(est.quantiles.loc[0, "flow_cfs"]) > 0


def test_a_mix_named_with_region_where_nss_located_every_set_is_refused():
    lib = load_state("MT")
    located = []
    for code in ("NW", "NW-BF", "NW-AC", "NW-RS", "NWF", "NWF-BF", "NWF-AC", "NWF-RS"):
        nss = next(f"GC{n}" for n in range(1, 3000) if region_for_nss_code(lib, f"GC{n}") == code)
        located.append(RegressionRegionLocation(1, nss, code, 50.0, 20.0))
    nss_of = {loc.name: loc.code for loc in located}
    kw: dict = dict(aeps=[0.1], allow_extrapolation=False, weighting_space="linear")
    with pytest.raises(EquationsUnavailable, match="NW-BF with NWF-BF"):
        assemble(lib, located, WIDTHS, region=[nss_of["NW-BF"], nss_of["NWF-AC"]], **kw)
    same = assemble(lib, located, WIDTHS, region=[nss_of["NW-BF"], nss_of["NWF-BF"]], **kw)
    assert len(same.used) == 2


def _mt_data():
    return json.loads((DATA_DIR / "MT.json").read_text(encoding="utf-8"))


def test_a_group_naming_an_unknown_region_is_an_error():
    data = copy.deepcopy(_mt_data())
    data["method_groups"][0]["regions"]["NW"] = ["NW-BF", "NW-XX", "NW-RS"]
    with pytest.raises(ValueError, match="method_groups.*NW-XX"):
        parse_state(data)


def test_a_row_of_the_wrong_length_is_an_error():
    data = copy.deepcopy(_mt_data())
    data["method_groups"][0]["regions"]["NW"] = ["NW-BF", "NW-AC"]
    with pytest.raises(ValueError, match="method_groups"):
        parse_state(data)
