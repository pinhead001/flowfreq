"""Write a sheet for checking a state's stored regression equations against its report.

``docs/spot_checks/<ST>.md`` puts what ``flowfreq/data/regression/<ST>.json`` stores beside
an empty column for what the report prints. A person fills it in and signs it. The sheet is
built from the JSON alone: no network, and nothing is written back to the JSON.

Usage::

    python tools/gen_spot_check.py WA OR ID MT   # write sheets (a signed one is not replaced)
    python tools/gen_spot_check.py --stale       # sheets whose JSON has changed since
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from flowfreq.aep import match_aep
from flowfreq.regression.equations import OutOfRangeError, RegressionEquation, evaluate
from flowfreq.regression.library import parse_state

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "flowfreq" / "data" / "regression"
OUT = ROOT / "docs" / "spot_checks"
AEPS = (0.5, 0.01, 0.002)
#: Keys shown elsewhere on the sheet; every other key of the file is a judgment call, verbatim.
SHOWN = {"schema_version", "state", "status", "issue", "source_reports", "equations"}
#: Error statistics and options shown when an equation stores them.
STATISTICS = (
    "sep_log",
    "avp",
    "model_error_variance",
    "n_sites",
    "bias_correction",
    "equivalent_years",
    "form",
    "constant_cfs",
    "published_errors",
)
BLOB = re.compile(r"^- JSON blob: `([0-9a-f]{40})`$", re.M)
UNSIGNED = "- Name:\n- Date:\n"


def blob_hash(data: bytes) -> str:
    """The hash ``git hash-object`` gives a file, with line endings as git stores them."""
    data = data.replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _cell(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text.replace("|", "\\|").replace("\n", " ")


def _term(variable: Mapping[str, Any]) -> str:
    """The variable as it enters the equation."""
    code, transform = variable["code"], variable.get("transform", "log10")
    inner = code
    if float(variable.get("scale", 1)) != 1:
        inner = f"{variable['scale']} x {inner}"
    if float(variable.get("offset", 0)) != 0:
        inner = f"{inner} + {variable['offset']}"
    if transform == "log10_plus1":
        text = f"log10({inner} + 1)"
    elif transform == "power":
        text = f"({inner})^{variable['exponent']}"
    else:
        text = inner if transform == "identity" else f"{transform}({inner})"
    return f"{text} x {variable['times']}" if variable.get("times") else text


def _range(variable: Mapping[str, Any]) -> str:
    low, high = variable.get("minimum"), variable.get("maximum")
    if low is None and high is None:
        return "none stored"
    return f"{'' if low is None else low} to {'' if high is None else high}"


def _coefficient_table(raw: Mapping[str, Any]) -> List[str]:
    lines = ["| Term | Stored | Units | Range | Report prints | OK |", "|---|---|---|---|---|---|"]
    if raw.get("intercept") is not None:
        antilog = f"{10 ** float(raw['intercept']):.5g}"
        lines.append(f"| intercept (10^b = {antilog}) | {raw['intercept']} | | | | |")
    coefficients = raw.get("coefficients", [])
    for k, variable in enumerate(raw.get("variables", [])):
        stored = coefficients[k] if k < len(coefficients) else ""
        cells = [_term(variable), stored, variable.get("units", ""), _range(variable)]
        lines.append(f"| {' | '.join(_cell(c) for c in cells)} | | |")
    for variable in raw.get("applicability", []):
        cells = [f"limit on {variable['code']}", "", variable.get("units", ""), _range(variable)]
        lines.append(f"| {' | '.join(_cell(c) for c in cells)} | | |")
    for key in STATISTICS:
        if key in raw:
            lines.append(f"| {key} | {_cell(raw[key])} | | | | |")
    return lines


def midpoint(eq: RegressionEquation) -> Optional[Dict[str, float]]:
    """The middle of each input's range to four figures, or None where a range is missing.

    Geometric for a log10 variable with a positive minimum, else arithmetic.
    """
    values: Dict[str, float] = {}
    for v in (*eq.variables, *eq.applicability):
        if v.minimum is None or v.maximum is None:
            continue
        geometric = v.transform == "log10" and v.minimum > 0
        middle = math.sqrt(v.minimum * v.maximum) if geometric else (v.minimum + v.maximum) / 2
        values.setdefault(v.code, float(f"{middle:.4g}"))
    needed = {c for v in (*eq.variables, *eq.applicability) for c in v.input_codes}
    return values if needed <= set(values) else None


def _evaluation(equations: Sequence[RegressionEquation]) -> List[str]:
    values = midpoint(equations[0])
    if values is None:
        return ["No worked value: an input has no range stored."]
    units = {v.code: v.units for v in (*equations[0].variables, *equations[0].applicability)}
    inputs = ", ".join(f"{c} = {x:g} {units.get(c, '')}".strip() for c, x in values.items())
    lines = [f"At {inputs or 'any site'}:", "", "| AEP | flowfreq, cfs | By hand | OK |"]
    lines.append("|---|---|---|---|")
    for eq in equations:
        try:
            shown = f"{evaluate(eq, values).flow_cfs:.4g}"
        except (OutOfRangeError, KeyError, ValueError) as exc:
            shown = f"not evaluated: {_cell(str(exc.args[0]))}"
        lines.append(f"| {eq.aep:g} | {shown} | | |")
    return lines


def _reports(reports: Sequence[Any]) -> List[str]:
    lines = []
    for report in reports:
        if isinstance(report, str):
            lines.append(f"- {report}")
            continue
        lines.append(f"- {report.get('citation') or report.get('publication')}")
        rest = {k: v for k, v in report.items() if k not in ("citation", "publication")}
        lines += [f"  - {key}: {_cell(value)}" for key, value in rest.items()]
    return lines


def _judgment(raw: Mapping[str, Any]) -> List[str]:
    lines: List[str] = []
    for key, value in raw.items():
        if key in SHOWN or not value:
            continue
        lines += ["", f"### {key}", ""]
        for item in value if isinstance(value, list) else [value]:
            lines.append(f"- {item if isinstance(item, str) else json.dumps(item)}")
    return lines or ["", "None stored."]


def build_sheet(
    state: str, *, aeps: Sequence[float] = AEPS, generated: Optional[date] = None
) -> str:
    """The Markdown sheet of one state.

    Raises
    ------
    ValueError
        The state has no file, or no equations.
    """
    path = DATA / f"{state}.json"
    if not re.fullmatch(r"[A-Z]{2}", state) or not path.exists():
        raise ValueError(f"{state}: no regression file")
    text = path.read_text(encoding="utf-8")
    raw = json.loads(text, parse_float=str)  # numbers as they are written in the file
    library = parse_state(json.loads(text))
    if not library.equations:
        raise ValueError(f"{state}: no equations stored")
    lines = [
        f"# {state}: regression equations to check against the report",
        "",
        f"- Generated: {(generated or date.today()).isoformat()} by `tools/gen_spot_check.py`",
        f"- JSON: `flowfreq/data/regression/{state}.json`, status `{raw['status']}`",
        f"- JSON blob: `{blob_hash(path.read_bytes())}`",
        "",
        "Fill in **Report prints** from the report and tick **OK**, or write what differs. Stored values are",
        "exactly as in the file. Where the report prints a multiplier instead of a base-10 intercept, compare",
        "it with 10^b.",
        "",
        "## Source reports",
        "",
        *_reports(raw["source_reports"]),
        "",
        "## Equations",
    ]
    regions: Dict[str, List[int]] = {}
    for k, eq in enumerate(library.equations):
        regions.setdefault(eq.region_code, []).append(k)
    for region, indices in regions.items():
        stored = {library.equations[k].aep: k for k in indices}
        # An AEP the set does not have gives way to the nearest it does have.
        near = [match_aep(stored, a) or min(stored, key=lambda s: abs(s - a)) for a in aeps]
        picked = [stored[a] for a in dict.fromkeys(near)]
        first = library.equations[picked[0]]
        lines += ["", f"### {region}: {first.region_name or region}"]
        for k in picked:
            citation = raw["equations"][k].get("citation", {})
            # The report's series and number; its full citation heads the sheet.
            series = str(citation.get("publication", "")).rsplit(": ", 1)[-1]
            source = "; ".join(x for x in (series, str(citation.get("table") or "")) if x)
            lines += ["", f"**AEP {library.equations[k].aep:g}.** {source}", ""]
            lines += _coefficient_table(raw["equations"][k])
        worked = _evaluation([library.equations[k] for k in picked])
        lines += ["", f"**Worked value.** {worked[0]}", *worked[1:]]
    lines += ["", "## Judgment calls stored with the state", *_judgment(raw)]
    lines += ["", "## Sign-off", "", *UNSIGNED.splitlines(), "- What was checked:"]
    lines += ["- What differed:", ""]
    return "\n".join(lines)


def is_signed(sheet: str) -> bool:
    """True once the sign-off, or either of the reader's columns, has anything in it."""
    if UNSIGNED not in sheet:
        return True
    for line in sheet.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) < 4 or cells[-1] == "OK" or set("".join(cells)) <= {"-"}:
            continue
        if cells[-1] or cells[-2]:
            return True
    return False


def stale_states(sheets: Mapping[str, str], hashes: Mapping[str, str]) -> List[str]:
    """The states whose sheet names another version of the JSON than the present one."""
    out = []
    for state, sheet in sorted(sheets.items()):
        match = BLOB.search(sheet)
        if match is None or match.group(1) != hashes.get(state):
            out.append(state)
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("states", nargs="*", metavar="ST")
    parser.add_argument("--stale", action="store_true", help="list sheets whose JSON has changed")
    args = parser.parse_args(argv)
    if args.stale:
        sheets = {p.stem: p.read_text(encoding="utf-8") for p in OUT.glob("[A-Z][A-Z].md")}
        hashes = {
            s: blob_hash((DATA / f"{s}.json").read_bytes())
            for s in sheets
            if (DATA / f"{s}.json").exists()
        }
        stale = stale_states(sheets, hashes)
        print("\n".join(stale) if stale else "none")
        return int(bool(stale))
    if not args.states:
        parser.error("name a state, or use --stale")
    OUT.mkdir(parents=True, exist_ok=True)
    for state in args.states:
        path = OUT / f"{state}.md"
        if path.exists() and is_signed(path.read_text(encoding="utf-8")):
            print(f"{state}: has marks on it, not replaced; move it first", file=sys.stderr)
            return 1
        try:
            path.write_text(build_sheet(state), encoding="utf-8", newline="\n")
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 2
        print(path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
