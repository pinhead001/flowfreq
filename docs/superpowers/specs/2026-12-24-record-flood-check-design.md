# Compare an estimate with the largest recorded floods nearby

**Status:** approved and built 2026-12-24 (`docs/DECISIONS.md`, `docs/RECORD_FLOODS.md`). Replaces Part 2 of
`2026-12-16-gaged-completeness-design.md` unless Crippen (1982) turns up.

**Intent.** Warn when a flood estimate is larger than any extreme flood on record for similar-sized basins nearby. It
is a prompt to look again. It never changes an estimate.

**Source.** Crippen and Bue (1977, USGS Water-Supply Paper 1887), Table 1: 883 extreme floods through September 1974,
in basins under 10,000 mi2. The report itself suggests inspecting Table 1 against the site of interest (p. 4).

## What it does

`record_floods.check(estimates, latitude, longitude, drainage_area_sqmi)`:

1. Takes the Table 1 sites within 400 km whose drainage area is within a factor of 3.
2. Multiplies the largest of their peaks per square mile by the site's area.
3. Returns the ratio of each estimate at 1 percent AEP or rarer to that flow, a caution where it is above 1, and the
   sites compared (name, distance, area, peak, date).

With fewer than three sites it says "not compared", never "passed". No region has to be named: 676 of the 707 station
numbers read so far are in the gage catalog, which has their coordinates. The caution says the record ends in 1974
and that the table has no probabilities.

## The data

`flowfreq/data/record_floods.csv`, one row per flood, with the printed page. The page images are clear but their text
layer is not, so each row must pass two checks before it is stored: peak / area equals the printed unit discharge,
and the area agrees with the catalog's. Rows that fail are read from the page image, and marked. Miscellaneous sites
have no station number and so no coordinates; they are stored and not compared.

## What a trial showed

On the 431 rows a first pass verified, against Washington's published at-site estimates (SIR 2016-5118):

| Sites within | Gages compared, of 582 | 1% AEP above the record | 0.2% AEP above |
|---|---:|---:|---:|
| 200 km, area factor 3 | 219 | 3 | 11 |
| 400 km, area factor 3 | 294 | 4 | 12 |
| 400 km, area factor 5 | 342 | 4 | 12 |

So it stays quiet on about 99 percent of the 1 percent estimates it can compare. About half the gages had too few sites;
the full table should lower that.

## Approaches

- **Table 1 by distance and area (proposed).** Printed numbers only; no region map. Ends in 1974.
- **Table 1 by the report's 17 regions.** Closer to the report, but the caller must name the region.
- **Largest peak at every catalog gage, through today.** Current, but needs every gage's peaks from the Water Data API,
  and a rule for dam failures and regulated peaks that Table 1's authors already applied.

## Acceptance

All 883 rows accounted for, by state; every stored row passes the unit-discharge check or is marked with the reason;
the Washington trial is rerun on the full table and the counts are stored in a document.

## Non-goals

An envelope curve, a maximum possible flood, or any change to a quantile. Printing it in a report is flowfreq-report's.

## Review focus

Rows read by eye; the 400 km and factor-of-3 choices, which are judgment and not from the report; and peak per
square mile, which falls as basins grow, so a larger comparison basin understates the record for a smaller site.
