# USGS-WSC crosswalk for boundary gages

Status: approved by the owner 2026-12-28 with the answers below, and built
(`flowfreq/crosswalk.py`, `tools/build_crosswalk.py`). Ten pairs are listed. Results of the check:
the Milk River western crossing is USGS 06133000, not 06133500 as the table below says (that is
the North Fork Milk River; none of its 8 shared-date peaks agree). Kootenai River at Porthill
(12322000 / 08NH021) is one gage by name but has 10 shared dates with 8 agreeing, under the 90
percent rule, so it is not listed. The other nine USGS numbers were right. The CSV has
`usgs_name` and `wsc_name` in place of the single `name` column the design gave. `agreement`
gained a precise meaning for `differ`: one event (dates 3 days apart or fewer) whose date or
flow differs.
1. A pair is listed only when both agencies' station records name the same site; the numeric rule
   below (shared dates agreeing) is then the check on that, not a substitute for it.
2. The two records are shown side by side. No merged record.
3. No other gages first. The ten USGS numbers in the table that were written from memory are
   verified against USGS before any pair ships.

## Intent

Several gages on the international boundary are published by both the USGS and the Water Survey
of Canada (WSC), under different numbers, units and year conventions. St. Mary River at
International Boundary is WSC 05AE027 and USGS 05020500: WSC has 101 instantaneous peaks from
1908, USGS has 121. Neither record alone is the longest. This adds a checked list of such pairs
and one function that returns the two records side by side, so a cross-border analysis starts
from a record whose provenance is stated year by year.

## Non-goals

- No automatic merging into one record. The function reports both and where they disagree; the
  analyst chooses. A merged record is a later step, once the rule is agreed.
- No pair enters the list on the strength of matching names or coordinates alone.
- No basin delineation, regional skew or regression across the border.
- No daily values (a separate design).

## Design

`flowfreq/data/usgs_wsc_crosswalk.csv`: `usgs_site, wsc_station, name, basin, checked,
n_same_date, n_agree, note`. A row is added only after the check below has been run and its
counts written in.

`flowfreq/crosswalk.py`:

- `wsc_for(usgs_site)` / `usgs_for(wsc_station)`: the partner, or `None`.
- `paired_peaks(usgs_site_or_wsc_station)`: one row per year, both agencies' peak (cfs), date
  and code or symbol, and `agreement`: `same` (same date, within 0.5 percent), `differ`,
  `usgs_only`, `wsc_only`, `different_event` (dates more than 3 days apart).
- **Year basis.** WSC peaks are calendar-year maxima, USGS peaks are water-year maxima. Pairing
  is by date, then each row carries both `water_year` and `calendar_year`. An October-December
  WSC peak that is not the USGS water-year maximum is `wsc_only` for that water year, and the
  frame says so; it is not relabelled.
- **Option D, rebuilt water-year peaks** (deferred from the backend design): where WSC has
  instantaneous peaks only by calendar year, a water-year series cannot be rebuilt from them.
  It needs daily values, so it waits for the daily-values design. This design states that and
  does not approximate it.

First pairs, in the owner's order. The WSC stations exist under these names in HYDAT (checked
2026-12-28); the USGS numbers are from memory and are **not verified**. Each is confirmed by the
check before it is committed.

| Basin | WSC | Name | USGS (to verify) |
|---|---|---|---|
| St. Mary | 05AE027 | St. Mary River at International Boundary | 05020500 (verified) |
| Milk | 11AA025 | Milk River at Western Crossing of International Boundary | 06133500 |
| Milk | 11AA031 | Milk River at Eastern Crossing of International Boundary | 06135000 |
| Red | 05OC001 | Red River at Emerson | 05102500 |
| Souris | 05ND007 | Souris River near Sherwood | 05114000 |
| Souris | 05NF012 | Souris River near Westhope | 05124000 |
| Columbia | 08NE058 | Columbia River at International Boundary | 12399500 |
| Columbia | 08NH021 | Kootenai River at Porthill | 12322000 |
| Columbia | 08NE010 | Pend Oreille River at International Boundary | 12398600 |
| Columbia | 08NL022 | Similkameen River near Nighthawk | 12442500 |
| Columbia | 08NM127 | Okanogan River at Oroville | 12439500 |

## Acceptance

- St. Mary: 93 same-dated peaks, 91 within 0.5 percent, 1918 and 1988 named
  (`tests/test_hydat_geomet_backend.py` already holds this).
- A pair is listed when at least 10 peaks share a date and at least 90 percent of those agree
  within 0.5 percent. The counts go in the CSV and a test recomputes them from committed
  fixtures. A candidate that fails is recorded in the design's table with its counts, not listed.
- The two agencies' own published statement that a gage is jointly operated (IJC or the
  station description) is cited in `note` where found.

## Review focus

- That no row is in the CSV without its counts.
- Year handling: nothing relabels a calendar-year peak as a water-year peak.
- Regulated pairs (Columbia, Kootenai, Pend Oreille, Souris): the crosswalk lists them, and the
  existing regulation screen still refuses the fit unless the caller allows it.

## Open questions

1. Is the listing rule (10 shared dates, 90 percent within 0.5 percent) right, or should a
   heavily regulated pair with fewer instantaneous peaks be listed on daily maxima instead?
2. Should `paired_peaks` offer a merged record now, with the rule "USGS where both, WSC where
   only WSC", or stay side by side until you have looked at the disagreements?
3. Are there boundary gages beyond this table that you want first (Flathead, Poplar, Rainy,
   St. Croix, Saint John)?
