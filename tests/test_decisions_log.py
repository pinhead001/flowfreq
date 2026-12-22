"""docs/DECISIONS.md parses, is in order, and points at things that exist."""

from __future__ import annotations

import importlib
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
ENTRIES = re.split(r"^### ", TEXT, flags=re.M)[1:]


def _resolves(name: str) -> bool:
    """A dotted ``flowfreq`` name: a module, or an attribute of one."""
    try:
        importlib.import_module(name)
        return True
    except ModuleNotFoundError:
        module, _, attribute = name.rpartition(".")
        return hasattr(importlib.import_module(module), attribute)


def test_headings_are_dated_newest_first():
    assert ENTRIES
    dates = [date.fromisoformat(e.split(" — ")[0]) for e in ENTRIES]
    assert dates == sorted(dates, reverse=True)


def test_what_an_entry_points_at_exists():
    for entry in ENTRIES:
        where = " ".join(re.findall(r"(?:Lives in|Source):(.*?)(?=Source:|\Z)", entry, flags=re.S))
        for name in re.findall(r"`([^`\s]+)`", where):
            if name.startswith("flowfreq."):
                assert _resolves(name), name
            elif "/" in name:
                assert (ROOT / name).exists(), name
