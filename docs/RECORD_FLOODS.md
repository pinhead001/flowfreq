# Recorded-floods check

2026-12-24. `flowfreq.record_floods` compares a flood estimate with the largest recorded floods on similar-sized
basins nearby, from Table 1 of Crippen and Bue (1977, USGS Water-Supply Paper 1887). Design:
`docs/superpowers/specs/2026-12-24-record-flood-check-design.md`.

```python
from flowfreq import record_floods

result = record_floods.check({0.01: 27000, 0.002: 41000}, 36.04, -88.23, drainage_area_sqmi=205)
result.compared, result.record_flow_cfs, result.ratios, result.cautions, result.sites
```

`compared` is False when fewer than three floods are near enough; that is not a pass. The floods end in September
1974. The 400 km and factor-of-3 limits are flowfreq's judgment, not the report's.

## The data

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

SIR 2016-5118's at-site estimates, 582 gages, each gage's own flood left out:

| Sites within | Gages compared | 1% AEP above the record | 0.2% AEP above |
|---|---:|---:|---:|
| 200 km, area factor 3 | 272 | 3 | 13 |
| **400 km, area factor 3 (default)** | **349** | **3** | **16** |
| 400 km, area factor 5 | 390 | 5 | 23 |

The three at 1 percent AEP are 12020800 (ratio 1.02), 12039300 (1.15) and 12137500 (1.27), all on wet
west-side basins. The other 233 gages had fewer than three similar floods nearby.
