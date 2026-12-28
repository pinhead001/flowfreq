"""Which Canadian provinces and territories have regional regression equations here.

One row per jurisdiction: whether its equations are built (and in which module), partly
covered by a binational USGS study already in the library, or not found. ``none`` records a
search that found nothing on the date in ``attrs["checked"]``; it does not say none exists.
"""

from __future__ import annotations

import json
from importlib import import_module, resources
from pathlib import Path
from typing import Any

import pandas as pd

__all__ = ["coverage", "estimate"]

#: Province or territory code to the module that holds its equations.
_MODULES = {
    "BC": "british_columbia",
    "NB": "new_brunswick",
    "NL": "newfoundland",
    "ON": "ontario",
}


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


def estimate(code: str, **inputs: Any) -> pd.DataFrame:
    """A province's regional regression estimate, by its two-letter code.

    One door to the provincial modules. Their inputs differ because their sources do (a
    region, a lake index, an elevation), so they are passed through by keyword to the
    module's own ``estimate``; see that function for what it needs and what it returns.
    The result is that module's table, unchanged: what kind of flow it is, and what limits
    it carries, are the source's (``attrs`` says).

    Parameters
    ----------
    code : str
        ``BC``, ``NB``, ``NL`` or ``ON``.
    **inputs
        The keyword arguments of that province's ``estimate``.

    Returns
    -------
    pandas.DataFrame
        As the provincial module returns it, with ``attrs["jurisdiction"]`` added.

    Raises
    ------
    LookupError
        No equations are built for the jurisdiction; the message gives what
        :func:`coverage` records for it.
    ValueError
        Not a Canadian province or territory code.
    """
    key = str(code).strip().upper()
    if key not in _MODULES:
        table = coverage()
        row = table[table["code"] == key]
        if row.empty:
            raise ValueError(f"{code!r} is not a Canadian province or territory code")
        record = row.iloc[0]
        raise LookupError(
            f"no regression equations are built for {record['name']}: {record['note']}"
        )
    module = import_module(f"{__package__}.{_MODULES[key]}")
    result: pd.DataFrame = module.estimate(**inputs)
    result.attrs["jurisdiction"] = key
    return result
