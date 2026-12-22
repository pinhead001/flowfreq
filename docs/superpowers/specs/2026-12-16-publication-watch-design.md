# Publication watch: a scheduled check for the reports and data releases flowfreq is waiting on

Proposed 2026-12-16. Approved by the owner 2026-12-22, with the proposed answers to the open questions. The owner chose the mechanism the same day: extend
`.github/workflows/live.yml`.

## Intent

TODO.md carries several "still not published on <date>" entries that a session rechecks by hand: New Mexico's
regional skew (Tillery and others, 2026) and its data release, the Colorado (Kohn) and Wyoming (Taylor and others)
peak-flow reports that NSS already serves under placeholder citations, NSS serving the two 2026 urban reports,
and NOAA Atlas 15 Volume 2. Each is a yes/no question about a public page. A weekly job asks them and opens an
issue the week an answer changes.

Non-goals: downloading or transcribing a report, changing any stored set, any StreamStats request that makes the
server compute (CLAUDE.md, Data Sources).

## Pieces

- **`tools/publication_watch.toml`**: one table per watched item: `id`, `waiting_for` (a sentence), `todo_ref`
  (where TODO.md or the roadmap mentions it), `kind`, the kind's parameters, and `expect` (what "not yet" looks
  like). Adding a watch is a data edit.
- **`tools/check_publications.py`**: reads the file, runs each check, prints one line per item
  (`unchanged`, `CHANGED`, `unreachable`) and exits 1 if any changed. `--json` for the workflow. No flowfreq
  import beyond `waterdata.request` for its backoff, with `send_api_key=False`.
- **Kinds**, each a small function with a recorded fixture of today's "not yet" response:
  - `pubs_warehouse`: a Publications Warehouse query that returns no record today.
  - `sciencebase`: a data release item whose status or file list reads "Under Revision" / empty today.
  - `nss_citation`: an NSS citation whose text holds a placeholder (`XXXX`) today, or a region code that NSS
    does not serve today. A plain read of stored data, one request per item.
  - `page_text`: a page that must still contain (or still lack) a phrase, for Atlas 15.
- **Workflow:** a second job in `live.yml`, after the live tests and independent of their result. On a change it
  opens (or comments on) an issue labelled `publication-watch` naming the item, its `todo_ref` and the evidence.
  `unreachable` is reported in the job summary and never opens an issue, as `tests/live_outage.py` treats outages.

## The rule this must keep

"Every data source is verified live before code is written against it" (roadmap, standing rules). None of the
four endpoints has been verified for this use: `pubs.usgs.gov` is not reachable from a Claude Code web session
(checked 2026-12-16, refused by the session's network policy), and StreamStats was not probed because of the
owner's promise on #365. So the plan's first task is a developer-machine session that captures each "not yet"
response as a fixture, and a kind whose endpoint cannot give a stable yes/no is dropped, not guessed.

## Approaches

A job in `live.yml` (chosen by the owner) against a scheduled Claude session (reads a page more flexibly, but
leaves no record in the repository and costs usage weekly) and a hand-run tool (what TODO.md does today).

## Open questions for the owner

- Whether one read-only NSS citation request per week needs a word to StreamStats first.
- Whether a `CHANGED` item should also be struck from the watch file automatically (proposed: no, a person
  closes it with the PR that acts on it).
