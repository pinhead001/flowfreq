# Recorded-floods check

`flowfreq.record_floods` compares a flood estimate with the largest recorded floods on similar-sized basins nearby.
Designs: `docs/superpowers/specs/2026-12-24-record-flood-check-design.md` and `2026-12-28-record-floods-current-design.md`.

```python
from flowfreq import record_floods

result = record_floods.check({0.01: 27000, 0.002: 41000}, 36.04, -88.23, drainage_area_sqmi=205)
result.compared, result.record_flow_cfs, result.ratios, result.cautions, result.sites
```

`compared` is False when fewer than three floods are near enough; that is not a pass. The defaults, 200 km and a
factor of 3 in area, are flowfreq's judgment.

## The floods

| Source | Floods | Through |
|---|---:|---|
| Largest usable peak at each catalog gage (`gage_peak_maxima.csv.gz`) | 18,341 | 2026-12-28 |
| WSP 1887, Table 1 (`record_floods.csv`) | 883 | September 1974 |

At a gage in both, the larger is used. Where the peak file has the same flood at another size (29 floods), its figure
replaces the printed one: Conecuh River's 154,000 ft3/s of 1929 is now 92,000.

**Left out:** peaks coded dam failure, regulated, urban, opportunistic or less-than, which leaves 2,404 catalog gages
with none; and gages under 0.2 mi2, WSP 1887's own limit (p. 3), where a wrong drainage area does the most harm.

**Checked:** all 18,359 stored maxima (18 are Table 1 gages outside the catalog) and their years of record were recalculated from the 798,520 raw peaks by separate
code, with no difference.

**To update:** `python tools/build_record_maxima.py`, about once a year. It makes about 60 requests and takes about
10 minutes run as three groups of states.

**Limits.** Most gages have an ordinary record, not an extreme one (median 24 years), so being above it is weaker
evidence than being above Table 1. Floods measured since 1974 where there is no gage are missing. A wrong drainage
area above 0.2 mi2 in the USGS record would still count.

## How Table 1 was read

`flowfreq/data/record_floods.csv` has all 883 floods. The scan is clear but its text layer is not, so the page images
were read twice, by the PDF's text layer and by a separate OCR. Where the two differed, or the arithmetic failed, the
row was read from the image (305 rows, and the last page's seven).

| Check | Result |
|---|---|
| Rows, numbered without gaps in 48 states | 883 of 883 |
| Peak / area equals the printed unit discharge | 882; VT 8 is misprinted (17 for 165) |
| Floods with coordinates (catalog or Water Data API) | 746 |
| Of those, same peak and date in the USGS peak file, 2026-12-24 | 651 |
| Same peak, another date | 26 |
| Same date, another peak | 31 |
| Neither | 32 |
| No peaks in the file | 6 |

The 89 that differ keep the report's figures: later revisions, floods the peak file does not carry (Bijou Creek 1965,
466,000 ft3/s), and misprinted dates. The 137 without
coordinates are stored and never compared: 133 miscellaneous sites, three stations not on file, and VA 12, whose
number now belongs to a smaller basin. AL 14's printed number is another stream's; the name and area are those of
03575000, which is stored.

## Trial on Washington

SIR 2016-5118's at-site estimates, 582 gages, each gage's own flood left out, area within a factor of 3:

| Floods | Within | Gages compared | 1% AEP above the record | 0.2% AEP above | Median floods compared |
|---|---:|---:|---:|---:|---:|
| Table 1 only | 400 km | 349 | 3 | 16 | 17 |
| Both | 400 km | 581 | 1 | 10 | 258 |
| **Both (default)** | **200 km** | **581** | **13** | **30** | **110** |
| Both | 150 km | 581 | 20 | 48 | 69 |
| Both | 100 km | 578 | 33 | 74 | 31 |

At 400 km a desert stream is compared with the wet coast, and almost nothing is flagged. At 200 km, 99 percent of a
random 500 catalog gages nationwide can be compared, with a median of 65 floods.

The 13 at 1 percent AEP have ratios of 1.02 to 3.14. The largest are 12465100 and 13343450 (3.14 each) and 12137290
(2.23). 13343450, with 15 peaks, is also one of the unexplained gages in `docs/STATEWIDE_WA.md`.
