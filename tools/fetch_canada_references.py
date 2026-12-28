"""Download the Canadian flood-frequency reference documents listed in a manifest.

The documents themselves are not committed: they are large and each publisher keeps its
copyright. ``docs/canada_ffa/references.json`` lists them, this script fetches them into
``downloads/canada_ffa/`` (gitignored), and ``docs/canada_ffa/fetched.json`` records what
arrived (size, SHA-256, content type, date), so a later fetch that differs is noticed.

    python tools/fetch_canada_references.py            # everything not yet on disk
    python tools/fetch_canada_references.py --force    # fetch again
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List

import requests

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs" / "canada_ffa" / "references.json"
FETCHED = ROOT / "docs" / "canada_ffa" / "fetched.json"
TARGET = ROOT / "downloads" / "canada_ffa"
TIMEOUT_S = 180

#: publications.gc.ca answers a bare request with an "archived on the Web" notice whose
#: link is the same URL; it serves the file when that notice is the referrer.
_ARCHIVE_NOTICE = "https://publications.gc.ca/site/archivee-archived.html?url="

logger = logging.getLogger("fetch_canada_references")


def _extension(content_type: str, body: bytes) -> str:
    if body[:5] == b"%PDF-":
        return ".pdf"
    if "html" in content_type:
        return ".html"
    return ".bin"


def fetch(entry: Dict[str, Any], session: requests.Session) -> Dict[str, Any]:
    """Fetch one manifest entry and return its record for ``fetched.json``."""
    url = entry["url"]
    headers = {"User-Agent": "reference-fetch (python-requests)"}
    if url.startswith("https://publications.gc.ca/"):
        headers["Referer"] = _ARCHIVE_NOTICE + url
    record: Dict[str, Any] = {"id": entry["id"], "url": url}
    try:
        response = session.get(url, headers=headers, timeout=TIMEOUT_S)
        response.raise_for_status()
    except requests.RequestException as exc:
        record["error"] = f"{type(exc).__name__}: {exc}"[:300]
        return record
    body = response.content
    content_type = response.headers.get("Content-Type", "")
    name = entry["id"] + _extension(content_type, body)
    (TARGET / name).write_bytes(body)
    record.update(
        file=name,
        bytes=len(body),
        sha256=hashlib.sha256(body).hexdigest(),
        content_type=content_type.split(";")[0],
        fetched=dt.date.today().isoformat(),
    )
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="fetch files already on disk")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    TARGET.mkdir(parents=True, exist_ok=True)
    manifest: List[Dict[str, Any]] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    known: Dict[str, Dict[str, Any]] = {}
    if FETCHED.exists():
        known = {r["id"]: r for r in json.loads(FETCHED.read_text(encoding="utf-8"))}

    session = requests.Session()
    failures = 0
    for entry in manifest:
        prior = known.get(entry["id"])
        if not args.force and prior and "file" in prior and (TARGET / prior["file"]).exists():
            continue
        record = fetch(entry, session)
        if "error" in record:
            failures += 1
            logger.info("FAILED  %s: %s", entry["id"], record["error"])
        else:
            if prior and prior.get("sha256") not in (None, record["sha256"]):
                logger.info("CHANGED %s: the file differs from the last fetch", entry["id"])
            logger.info("ok      %s (%d bytes, %s)", entry["id"], record["bytes"], record["file"])
        known[entry["id"]] = record

    ordered = [known[e["id"]] for e in manifest if e["id"] in known]
    FETCHED.write_text(json.dumps(ordered, indent=1) + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
