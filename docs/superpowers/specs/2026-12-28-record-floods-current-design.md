# Recorded floods through today

**Status:** approved and built 2026-12-28 (`docs/DECISIONS.md`, `docs/RECORD_FLOODS.md`). Extends `2026-12-24-record-flood-check-design.md`.

**Intent.** `record_floods.check` compares with floods that stop in 1974. Of the 632 gages in that table with later
peaks, 153 have since had a larger one. Add every catalog gage's largest recorded peak, so the comparison is current
and covers places with no extreme flood listed nearby.

**Source.** USGS Water Data API, `peaks` collection, for the 20,745 gages of the packaged catalog. WSP 1887's Table 1
stays, for floods the peak file does not hold.

## What changes

- `tools/build_record_maxima.py` downloads the peaks state by state and writes
  `flowfreq/data/gage_peak_maxima.csv.gz` (largest peak, date, codes, years of record) and its `.meta.json` (date,
  counts). Rerun about once a year. Nothing is downloaded when the check runs.
- Left out: peaks coded 3 (dam failure), 6 (regulated), C (urban), O (opportunistic) and 4 (less than), and zeros.
- `check` uses both sources by default. At a gage in both, the larger flood is used, except that where the peak file
  has the same flood at a different size, the peak file's figure replaces the printed one.
- The result names the flood's source and years of record; the caution gives the download date.

Found while building, and changed: gages under 0.2 square miles are left out, because a mistaken drainage area there
(a canal at 0.01) set the record for everything near it; and the default distance is 200 km, not 400, because with
this many gages 400 km compares unlike climates and flags almost nothing.

## Acceptance

Every maximum is reproduced from the raw peaks by an independent calculation. Big Sandy (03606500) and gages with a
known later record agree with the peak file. The Washington trial is rerun and stored in `docs/RECORD_FLOODS.md`.

## Non-goals

Floods measured after 1974 where there is no gage. Probabilities. Any change to an estimate.

## Review focus

Most gages have an ordinary record, not an extreme one, so "above the record" is weaker evidence than with Table 1
alone, more so where records are short. A gage's codes decide which peaks count; code 5 (unknown regulation) is kept.
