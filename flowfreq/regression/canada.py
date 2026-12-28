"""Which Canadian provinces and territories have regional regression equations here.

One row per jurisdiction: whether its equations are built (and in which module), partly
covered by a binational USGS study already in the library, or not found. ``none`` records a
search that found nothing on the date in ``attrs["checked"]``; it does not say none exists.
"""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

import pandas as pd

__all__ = ["coverage"]


def coverage() -> pd.DataFrame:
    """Regional regression coverage of Canada's thirteen provinces and territories.

    Returns
    -------
    pandas.DataFrame
        Columns ``code, name, status`` (``built``, ``partial`` or ``none``), ``where`` (the
        module or library to use), ``estimates`` (what the equations give: instantaneous
        peaks, daily or N-day mean flows), ``source`` and ``note``. ``attrs["checked"]`` is
        the date of the search.
    """
    path = Path(
        str(resources.files("flowfreq") / "data" / "regression" / "canada" / "coverage.json")
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    table = pd.DataFrame(data["jurisdictions"])
    table.attrs.update(checked=data["checked"], note=data["note"])
    return table
