"""An urban basin refused by a rural set's impervious limit is told which urban sets to name.

In AL, GA, MS, NC, SC and TN the state's file lists urban sets NSS does not serve
(``named_regions``: "Urban 2026" everywhere, and SIR 2014-5030's "Urban 2014 ..." sets in GA,
NC and SC), used only when the caller names one with ``region=``. A basin over a rural set's
impervious or developed-land limit is still refused, but the refusal now names those sets and
their drainage-area ranges, so the caller can find them. Which estimates succeed is unchanged.
"""

from __future__ import annotations

from typing import Dict

import pytest

from flowfreq.regression import OutOfRangeError, evaluate
from flowfreq.regression.library import load_state
from flowfreq.streamstats import RegressionRegionLocation
from flowfreq.ungaged import assemble, region_for_nss_code

KW: dict = dict(aeps=[0.01], allow_extrapolation=False, weighting_space="linear")

#: The rural set an urban basin is refused by, the characteristic, and an urban value of it.
CASES = {
    "GA": ("HR1-5", "LC19IMP", 30.0),
    "NC": ("HR1-5", "LC19IMP", 30.0),
    "SC": ("HR1-5", "LC19IMP", 30.0),
    "MS": ("A", "LC11DEV", 50.0),
    "TN": ("HA4", "LC11IMP", 30.0),
}

#: The drainage-area ranges the refusal prints, from the sets' equations.
RANGES = {
    "Urban 2026": {"AL": "1.06 to 53.6", "MS": "1.06 to 53.6", "default": "0.164 to 93.4"},
    "Urban 2014 HR1 large": "3 to 436",
    "Urban 2014 HR1 small": "0.1 to 3",
    "Urban 2014 HR3": "0.22 to 459",
    "Urban 2014 HR4": "0.1 to 53.5",
    "Urban 2014 HR5": "0.2 to 10",
}


def _nss(state: str, region: str) -> str:
    lib = load_state(state)
    return next(f"GC{n}" for n in range(1, 3000) if region_for_nss_code(lib, f"GC{n}") == region)


def _inputs(state: str, region: str) -> Dict[str, float]:
    """Characteristics inside every range of the region's equations."""
    lib = load_state(state)
    values: Dict[str, float] = {"DRNAREA": 20.0}
    for e in lib.equations:
        if e.region_code == region:
            for v in (*e.variables, *e.applicability):
                for code in v.input_codes:
                    if code in values:
                        continue
                    if code.startswith("PCTREG"):
                        values[code] = 0.0
                    elif v.minimum is not None and v.maximum is not None:
                        values[code] = (v.minimum + v.maximum) / 2
                    else:
                        values[code] = v.minimum if v.minimum is not None else 1.0
    if "PCTREG1" in values:
        values["PCTREG4"] = 100.0  # region 4 is HR1-5's base and has no term
    return values


def _assemble(state: str, region: str, characteristics: Dict[str, float]):
    located = RegressionRegionLocation(1, _nss(state, region), "located", 100.0, 20.0)
    return assemble(load_state(state), [located], characteristics, **KW)


def _range(name: str, state: str) -> str:
    spec = RANGES[name]
    return spec if isinstance(spec, str) else spec.get(state, spec["default"])


@pytest.mark.parametrize("state", sorted(CASES))
def test_a_rural_basin_is_estimated_as_before(state: str) -> None:
    region, _, _ = CASES[state]
    a = _assemble(state, region, _inputs(state, region))
    assert a.quantiles.loc[0, "flow_cfs"] > 0


@pytest.mark.parametrize("state", sorted(CASES))
def test_an_urban_basin_is_refused_with_the_urban_sets_named(state: str) -> None:
    region, code, value = CASES[state]
    inputs = {**_inputs(state, region), code: value}
    with pytest.raises(OutOfRangeError) as err:
        _assemble(state, region, inputs)
    text = str(err.value)
    # The refusal it always gave comes first, unchanged.
    assert text.startswith(f"{region} AEP 0.01: {code}={value}")
    assert "> max" in text
    assert "region=" in text
    urban = [r for r in load_state(state).named_regions if "urban" in r.lower()]
    assert urban
    for name in urban:
        assert f"{name!r} ({_range(name, state)} mi2)" in text
    assert ("Urban 2014" in text) is (state in ("GA", "NC", "SC"))


def test_the_georgia_example() -> None:
    inputs = {"DRNAREA": 20.0, "LC19IMP": 30.0, "PCTREG4": 100.0}
    inputs.update({f"PCTREG{n}": 0.0 for n in (1, 2, 3, 5)})
    with pytest.raises(OutOfRangeError, match=r"HR1-5 AEP 0\.01: LC19IMP=30\.0 > max 10\.0") as e:
        _assemble("GA", "HR1-5", inputs)
    assert "'Urban 2026' (0.164 to 93.4 mi2)" in str(e.value)
    assert "'Urban 2014 HR5' (0.2 to 10 mi2)" in str(e.value)


def test_a_refusal_on_another_limit_names_no_urban_set() -> None:
    inputs = {**_inputs("GA", "HR1-5"), "DRNAREA": 20000.0, "LC19IMP": 5.0}
    with pytest.raises(OutOfRangeError) as err:
        _assemble("GA", "HR1-5", inputs)
    assert "DRNAREA=20000.0 > max" in str(err.value)
    assert "Urban" not in str(err.value)


def test_too_little_imperviousness_names_no_urban_set() -> None:
    """Tennessee's HA4 takes LC11IMP from 0.26 percent: below that a basin is not urban."""
    inputs = {**_inputs("TN", "HA4"), "LC11IMP": 0.1}
    with pytest.raises(OutOfRangeError) as err:
        _assemble("TN", "HA4", inputs)
    assert "Urban" not in str(err.value)


def test_extrapolation_is_unaffected() -> None:
    region, code, value = CASES["GA"]
    inputs = {**_inputs("GA", region), code: value}
    located = RegressionRegionLocation(1, _nss("GA", region), "located", 100.0, 20.0)
    a = assemble(
        load_state("GA"),
        [located],
        inputs,
        aeps=[0.01],
        allow_extrapolation=True,
        weighting_space="linear",
    )
    assert bool(a.quantiles.loc[0, "extrapolated"])
