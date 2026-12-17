"""The `extension` option of a `gaged_ffa` section: a record extended from an index gage.

The records are Bulletin 17C Appendix 8's own example (Suwanee Creek extended from the
Etowah River), carried inline, so nothing here makes a request.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from flowfreq.reporting import gaged  # noqa: E402
from flowfreq.reporting import (
    Bullets,
    Heading,
    Paragraph,
    ReportError,
    Table,
    build_section,
    sections,
)
from tests.test_peak_extension import CONCURRENT, ETOWAH_BEFORE, EXTENDED

ETOWAH: Dict[str, Any] = {
    "water_year": list(range(1892, 1985)) + [y for y, _, _ in CONCURRENT],
    "peak_flow_cfs": [float(q) for q in ETOWAH_BEFORE] + [float(e) for _, e, _ in CONCURRENT],
}
SUWANEE: Dict[str, Any] = {
    "site_no": "02334885",
    "site_name": "Suwanee Creek at Suwanee, GA",
    "drainage_area_sqmi": 47.0,
    "peaks": {
        "water_year": [y for y, _, _ in CONCURRENT],
        "peak_flow_cfs": [float(s) for _, _, s in CONCURRENT],
    },
    "station_skew_only": True,
    "apply_peak_codes": False,
}
EXTENSION: Dict[str, Any] = {
    "index": {
        "site_no": "02392000",
        "site_name": "Etowah River at Canton, GA",
        "peaks": ETOWAH,
    }
}


def _table(blocks: List[Any], caption: str) -> Table:
    (table,) = [b for b in blocks if isinstance(b, Table) and b.caption == caption]
    return table


@pytest.fixture(scope="module")
def built() -> Any:
    return build_section("gaged_ffa", {**SUWANEE, "extension": EXTENSION})


def test_the_extension_is_the_bulletins(built):
    facts = dict(_table(built.blocks, "Record extension from the index gage.").rows)
    assert facts["Concurrent years"] == "20" and facts["Peaks added"] == "13"
    assert facts["Correlation of the concurrent log10 peaks"] == "0.8519"
    assert facts["Mean of log10 flow, improved"] == "3.3024"
    assert facts["Extension line"] == "log10 Q = 3.4364 + 1.4416 (log10 Q_index - 4.1414)"
    text = "\n".join(b.text for b in built.blocks if isinstance(b, Paragraph))
    assert "index gage USGS 02392000 Etowah River at Canton, GA" in text
    assert "from the index gage's peaks of 1972 to 1984" in text
    assert "not estimates of what happened in those years" in text
    assert built.title.endswith("record extended")


def test_the_fit_and_the_table_of_peaks_use_the_extended_record(built):
    record = dict(_table(built.blocks, "Station and peak-flow record.").rows)
    assert record["Annual peaks"] == "20" and record["Peaks added by record extension"] == "13"
    assert record["Water years"] == "1985 to 2004"
    peaks = _table(built.blocks, "Annual peak flows used in the analysis.")
    assert peaks.header[-1] == "Source" and len(peaks.rows) == 33
    extended = [row for row in peaks.rows if row[-1] == "extended"]
    assert [row[0] for row in extended] == [str(y) for y in range(1972, 1985)]
    for row, printed in zip(extended, EXTENDED):
        assert float(row[1].replace(",", "")) == pytest.approx(printed, rel=6e-3)
    alone = build_section("gaged_ffa", dict(SUWANEE))
    caption = "Fitted log-Pearson Type III parameters and low-outlier screening."
    own = dict(_table(alone.blocks, caption).rows)
    fitted = dict(_table(built.blocks, caption).rows)
    # The Bulletin's point: the 20 dry years alone sit below the extended record.
    assert float(fitted["Mean of log10 flow"]) > float(own["Mean of log10 flow"])


def test_no_stationarity_screen_on_an_extended_record(built):
    assert not any(isinstance(b, Heading) and b.text == "Stationarity screen" for b in built.blocks)
    alone = build_section("gaged_ffa", dict(SUWANEE))
    assert any(isinstance(b, Heading) and b.text == "Stationarity screen" for b in alone.blocks)


def test_the_index_record_is_downloaded_once_and_stored(monkeypatch):
    asked: List[str] = []

    def fake(site_no: str) -> Dict[str, Any]:
        asked.append(site_no)
        return {"peaks": dict(ETOWAH), "site_name": "ETOWAH RIVER AT CANTON, GA"}

    monkeypatch.setattr(gaged, "download_peaks", fake)
    built = build_section(
        "gaged_ffa", {**SUWANEE, "extension": {"index": {"site_no": "02392000"}, "n_extend": 8}}
    )
    assert asked == ["02392000"]
    stored = built.options["extension"]
    assert stored["index"]["peaks"]["water_year"][0] == 1892 and stored["n_extend"] == 8
    assert stored["index"]["site_name"] == "ETOWAH RIVER AT CANTON, GA"
    again = build_section("gaged_ffa", built.options)
    assert asked == ["02392000"]
    assert (
        dict(_table(again.blocks, "Record extension from the index gage.").rows)["Peaks added"]
        == "8"
    )


def test_a_weak_relation_carries_its_caution():
    """Seed 19 with sigma 0.12: r = 0.762, extended, with the 0.80 caution.

    The draw used before (seed 11, sigma 0.18) was always refused, so the caution was
    never checked.
    """
    import numpy as np

    rng = np.random.default_rng(19)
    noisy = dict(SUWANEE["peaks"])
    noisy["peak_flow_cfs"] = [
        float(q * f) for q, f in zip(noisy["peak_flow_cfs"], 10 ** rng.normal(0.0, 0.12, 20))
    ]
    built = build_section("gaged_ffa", {**SUWANEE, "peaks": noisy, "extension": EXTENSION})
    facts = dict(_table(built.blocks, "Record extension from the index gage.").rows)
    assert float(facts["Correlation of the concurrent log10 peaks"]) == pytest.approx(
        0.7615, abs=1e-4
    )
    assert any(
        isinstance(b, Bullets) and any("not above the 0.80" in item for item in b.items)
        for b in built.blocks
    )


def test_a_small_gain_in_effective_record_carries_its_caution():
    """An index record from 1979 adds an effective 2.5 years, under the Bulletin's 4 or 5."""
    late = {
        key: [v for y, v in zip(ETOWAH["water_year"], values) if y >= 1979]
        for key, values in ETOWAH.items()
    }
    extension = {"index": {**EXTENSION["index"], "peaks": late}}
    built = build_section("gaged_ffa", {**SUWANEE, "extension": extension})
    assert any(
        isinstance(b, Bullets) and any("fewer than the 4 or 5" in item for item in b.items)
        for b in built.blocks
    )


@pytest.mark.parametrize(
    "extension,said",
    [
        ({"index": "02392000"}, "must be an object with an index gage"),
        ({"index": {}}, "needs site_no or peaks"),
        ({"index": {"peaks": ETOWAH}, "method": "MOVE.1"}, "unknown extension key"),
        ({"index": {"peaks": ETOWAH}, "years": [1990]}, "could not be extended"),
        (
            {
                "index": {
                    "peaks": {"water_year": [1985, 1986, 1987], "peak_flow_cfs": [1.0, 2.0, 3.0]}
                }
            },
            "could not be extended: only 3 concurrent",
        ),
    ],
)
def test_refusals(extension, said):
    with pytest.raises(ReportError, match=said):
        build_section("gaged_ffa", {**SUWANEE, "extension": extension})


def test_the_relation_of_the_two_gages_is_tabulated_by_part():
    caption = "Relation of the two gages' concurrent peaks, by part of the concurrent period."
    built = build_section("gaged_ffa", {**SUWANEE, "extension": EXTENSION})
    table = _table(built.blocks, caption)
    assert [row[0] for row in table.rows] == ["1985 to 1994", "1995 to 2004", "1985 to 2004"]
    assert table.rows[2][1] == "20" and table.rows[2][4] == "0.852"
    text = "\n".join(b.text for b in built.blocks if isinstance(b, Paragraph))
    assert "divided at its middle" in text
    chosen = build_section("gaged_ffa", {**SUWANEE, "extension": {**EXTENSION, "split_year": 1990}})
    assert [row[0] for row in _table(chosen.blocks, caption).rows][:2] == [
        "1985 to 1989",
        "1990 to 2004",
    ]
    assert "divided at the year the analyst gave" in "\n".join(
        b.text for b in chosen.blocks if isinstance(b, Paragraph)
    )
    with pytest.raises(ReportError, match="leaves one part"):
        build_section("gaged_ffa", {**SUWANEE, "extension": {**EXTENSION, "split_year": 2050}})


def test_a_zero_flow_year_is_not_extended_into_a_duplicate():
    peaks = {
        "water_year": [*SUWANEE["peaks"]["water_year"], 2005],
        "peak_flow_cfs": [*SUWANEE["peaks"]["peak_flow_cfs"], 0.0],
    }
    index = {
        "water_year": [*ETOWAH["water_year"], 2005],
        "peak_flow_cfs": [*ETOWAH["peak_flow_cfs"], 9000.0],
    }
    built = build_section(
        "gaged_ffa", {**SUWANEE, "peaks": peaks, "extension": {"index": {"peaks": index}}}
    )
    rows = _table(built.blocks, "Annual peak flows used in the analysis.").rows
    years = [row[0] for row in rows]
    assert len(years) == len(set(years)) and years.count("2005") == 1


@pytest.mark.parametrize(
    "change,said",
    [
        ({"n_extend": 2.7}, "n_extend must be a whole number"),
        ({"n_extend": True}, "n_extend must be a whole number"),
        ({"years": "1950"}, "years must be a list of water years"),
        ({"years": [1975.5]}, "years must be a list of water years"),
        ({"split_year": "1990"}, "split_year must be a water year"),
    ],
)
def test_extension_options_of_the_wrong_type_are_refused(change, said):
    with pytest.raises(ReportError, match=said):
        build_section("gaged_ffa", {**SUWANEE, "extension": {**EXTENSION, **change}})
