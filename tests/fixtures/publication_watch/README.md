# Saved responses for `tools/check_publications.py`

Fetched 2026-12-22 and cut to the fields the checks read.

| File | From | It means |
|---|---|---|
| `nm_report_not_yet.json` | Publications Warehouse, `q=New Mexico magnitude frequency floods` | not published: no matching title from 2026 on |
| `wy_report_not_yet.json` | Publications Warehouse, `q=Wyoming peak regional regression` | not published |
| `co_report_published.json` | Publications Warehouse, `q=Kohn Colorado regional regression peak streamflow` | a published report (SIR 2025-5047), as the "yes" case |
| `nm_release_not_yet.json` | ScienceBase item 6abbe8201ba49b5433bab3fc | "(Under Revision)", no files |
| `al_release_published.json` | the first item of the ScienceBase search `Alabama urban flood frequency` | a released item with files, as the "yes" case |
| `atlas15_not_yet.html` | water.noaa.gov/about/atlas15, the timeline section | contiguous-US estimates "No earlier than September 2027" |

**Not watched:** whether NSS serves the Colorado, Wyoming and 2026 urban sets. That needs a request to StreamStats,
and the design's question about asking StreamStats first (issue #365) is still open.
