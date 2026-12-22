"""Ask whether the reports and data releases flowfreq is waiting on have appeared.

Reads ``tools/publication_watch.toml`` and prints one line per item: ``unchanged``,
``CHANGED`` or ``unreachable``. Exits 0 when nothing changed (an unreachable service
included), 1 when something did, 2 for a bad watch file. The weekly live workflow runs it.

Usage::

    python tools/check_publications.py [--only ID ...] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import requests

from flowfreq import waterdata

DEFAULT_PATH = Path(__file__).resolve().parent / "publication_watch.toml"
PUBS = "https://pubs.usgs.gov/pubs-services/publication/"
SCIENCEBASE = "https://www.sciencebase.gov/catalog/item/"

Fetch = Callable[[str, Optional[Mapping[str, Any]]], str]


@dataclass(frozen=True)
class Watch:
    """One thing waited for; ``options`` are its kind's parameters."""

    id: str
    waiting_for: str
    todo_ref: str
    kind: str
    options: Mapping[str, Any]


@dataclass(frozen=True)
class Result:
    """``status`` is ``unchanged``, ``changed`` or ``unreachable``."""

    status: str
    evidence: str


class Unreadable(ValueError):
    """The response is not the page or record it should be."""


def fetch_text(url: str, params: Optional[Mapping[str, Any]]) -> str:
    """GET with flowfreq's retries, and without the USGS API key."""
    return waterdata.request(url, params, 60.0, send_api_key=False).text


def _json(text: str) -> Dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Unreadable("not JSON") from exc
    if not isinstance(data, dict):
        raise Unreadable("not a JSON object")
    return data


def _pubs_warehouse(options: Mapping[str, Any], fetch: Fetch) -> Tuple[bool, str]:
    data = _json(fetch(PUBS, {"q": options["query"], "page_size": 100}))
    if "records" not in data or "recordCount" not in data:
        raise Unreadable("no record list")
    for record in data["records"]:
        title = str(record.get("title") or "")
        year = str(record.get("publicationYear") or "")
        recent = year.isdigit() and int(year) >= options["min_year"]
        if recent and re.search(options["title"], title, flags=re.I):
            return True, f"{record.get('indexId')} ({year}): {title}"
    return False, f"{data['recordCount']} records, none matching"


def _sciencebase(options: Mapping[str, Any], fetch: Fetch) -> Tuple[bool, str]:
    params = {"format": "json", "fields": "title,files"}
    data = _json(fetch(SCIENCEBASE + options["item"], params))
    if not data.get("title"):
        raise Unreadable("no title")
    files = len(data.get("files") or [])
    waiting = files == 0 and "under revision" in data["title"].lower()
    return not waiting, f"{files} files: {data['title']}"


def _page_text(options: Mapping[str, Any], fetch: Fetch) -> Tuple[bool, str]:
    text = " ".join(re.sub(r"<[^>]+>", " ", fetch(options["url"], None)).split())
    if options["anchor"] not in text:
        raise Unreadable(f"page lacks {options['anchor']!r}")
    found = options["not_yet"] in text
    return not found, f"page {'still says' if found else 'no longer says'} {options['not_yet']!r}"


#: kind -> (its check, the options it needs)
KINDS: Dict[str, Tuple[Callable[[Mapping[str, Any], Fetch], Tuple[bool, str]], Sequence[str]]] = {
    "pubs_warehouse": (_pubs_warehouse, ("query", "title", "min_year")),
    "sciencebase": (_sciencebase, ("item",)),
    "page_text": (_page_text, ("url", "anchor", "not_yet")),
}


def load_watches(path: Path) -> List[Watch]:
    """Read the watch file; ``ValueError`` for an entry that cannot be checked."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    watches = []
    for entry in data.get("watch", []):
        entry = dict(entry)
        try:
            common = [entry.pop(k) for k in ("id", "waiting_for", "todo_ref", "kind")]
        except KeyError as exc:
            raise ValueError(f"watch {entry} lacks {exc}") from exc
        watch = Watch(*common, options=entry)
        if watch.kind not in KINDS:
            raise ValueError(f"{watch.id}: unknown kind {watch.kind!r}")
        missing = [k for k in KINDS[watch.kind][1] if k not in entry]
        if missing or not watch.todo_ref:
            raise ValueError(f"{watch.id}: missing {missing or 'todo_ref'}")
        watches.append(watch)
    return watches


def check(watch: Watch, fetch: Fetch) -> Result:
    """Answer one watch. A failed or unreadable response is ``unreachable``, never a change."""
    try:
        changed, evidence = KINDS[watch.kind][0](watch.options, fetch)
    except (requests.RequestException, Unreadable) as exc:
        return Result("unreachable", f"{type(exc).__name__}: {exc}"[:300])
    return Result("changed" if changed else "unchanged", evidence)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Check every watch, or those named with ``--only``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--watches", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--only", nargs="+", metavar="ID")
    parser.add_argument("--json", type=Path, help="also write the results here")
    args = parser.parse_args(argv)
    try:
        watches = load_watches(args.watches)
    except ValueError as exc:
        print(f"bad watch file: {exc}", file=sys.stderr)
        return 2
    unknown = set(args.only or ()) - {w.id for w in watches}
    if unknown:
        print(f"no such watch: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    rows = []
    for watch in watches:
        if args.only and watch.id not in args.only:
            continue
        result = check(watch, fetch_text)
        label = "CHANGED" if result.status == "changed" else result.status
        print(f"{label:<12}{watch.id}: {result.evidence}")
        rows.append(
            {
                "id": watch.id,
                "waiting_for": watch.waiting_for,
                "todo_ref": watch.todo_ref,
                "status": result.status,
                "evidence": result.evidence,
            }
        )
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return int(any(r["status"] == "changed" for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
