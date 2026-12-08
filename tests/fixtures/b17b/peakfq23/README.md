# PEAKFQ 2.3 example output

Source: Thomas, W.O., Jr., Lumb, A.M., Flynn, K.M., and Kirby, W.H., "Users manual for program PEAKFQ,
annual flood frequency analysis using Bulletin 17B guidelines", U.S. Geological Survey
Water-Resources Investigations Report (number left blank), marked "DRAFT - 1/30/98, subject to
revision". Copy at <https://www.novaregion.org/DocumentCenter/View/236/peakfq>. Printed page n is PDF
page n + 7. The output is from "Program peakfq (Version 2.3, Jan, 1997)", run 1997 JAN 7 15:55:09.

This is not PeakFQ 5. It is here because the PeakFQ 5 manual (`../peakfq5/`) prints one station with
no historic peaks, low outliers or zero years, and this draft prints five that have them. The method
descriptions (pp. 11-14, PDF 18-21) are the same as the 2006 manual's.

Values are strings exactly as printed (pypdf text layer, parsed by script). The peaks of the four
Bulletin 17B examples were checked against `../example1.json` to `../example4.json` and are identical.

| File | Station | Figure, pages | What it exercises |
|---|---|---|---|
| `fishkill_01373500.json` | Fishkill Creek at Beacon, NY | Fig. 4, pp. 17-21 | 24 years, generalized skew 0.600 |
| `floyd_06600500.json` | Floyd River at James, IA | Fig. 5, pp. 22-26 | 1953 high outlier (71,500) with H = 82; user high-outlier threshold 70000.0 replaces eq. 7's 62394.9; skew -0.300 |
| `back_creek_01614000.json` | Back Creek nr Jones Springs, WV | Fig. 6, pp. 27-31 | 1969 low outlier (536) below 945.8; skew 0.500 |
| `orestimba_11274500.json` | Orestimba Creek nr Newman, CA | Fig. 7, pp. 32-36 | 6 zero years and the 1955 low outlier (16) below 23.9; skew -0.300 |
| `sugar_03339500.json` | Sugar Creek at Crawfordsville, IN | Fig. 8, pp. 37-41 | historic peak 1913 (36,000) with H = 102; 1927 and 1937 bypassed; 1941 low outlier (903) below 1457.8; user high threshold 35000.0; skew -0.400 |

The historic period is printed only as its length. Floyd's is 1892-1973 (Bulletin 17B Example 2);
Sugar's is taken as 1876-1977, 102 years ending with the record. flowfreq has no user high-outlier
threshold; at Floyd and Sugar the user value and flowfreq's rule select the same peaks.

Printed parameters (mean, standard deviation, skew of the logs; flood base and its exceedance
probability):

| Station | Systematic record | Bulletin 17B estimate |
|---|---|---|
| Fishkill | 3.3684, 0.2456, 0.730 | 3.3684, 0.2456, 0.668 |
| Floyd | 3.5553, 0.4642, 0.357 | 3.5374, 0.4377, 0.075 |
| Back Creek | 3.7220, 0.2804, -0.731 | 3.7407, 0.2328, 0.565; base 945.8 at 0.9737 |
| Orestimba | 2.9140, 0.7661, -0.942; base 0.0 at 0.8571 | 2.9628, 0.6749, -0.487; base 23.9 at 0.8333 |
| Sugar | 3.9501, 0.2944, -1.135 | 3.9730, 0.2562, -0.371; base 1457.8 at 0.9746 |

## Findings

See `tests/test_bulletin17b_peakfq.py`.

- **Agree:** Fishkill and Floyd throughout, apart from the confidence limits and expected probability
  below: thresholds, moments, the historic adjustment (H, Z), the weighted skew, both frequency columns
  and the historically weighted plotting positions. At all five stations: the low-outlier thresholds
  and the outliers found, the flood base and its exceedance probability, and the plotting positions
  (Sugar's historically weighted ones included). The systematic-record row and column at Back Creek
  and Sugar.
- **Confidence limits:** as for PeakFQ 5, within 1.1 half-units of the printed digit with the
  Abramowitz and Stegun 26.2.23 normal deviate, up to 4.4 with the exact one.
- **Near misses, pinned:** high-outlier thresholds at Orestimba (41785.92 against 41786.0) and Sugar
  (43331.86 against 43331.8), about 1.5e-6 relative, the size of one single-precision ulp of a log10
  flow near 4.6; systematic flows at Fishkill 0.80 (1.06 half-units) and Back Creek 0.005 (1.03).
- **Not explained:** the conditional probability adjustment of Appendix 5. Back Creek's Bulletin 17B
  skew is 0.565 against flowfreq's 0.577, Orestimba's systematic skew -0.942 against -0.955, and the
  Bulletin 17B curves at Back Creek, Orestimba and Sugar differ by up to a few percent. Ruled out:
  solving eq. 13 exactly instead of eq. 5-3, interpolating K in the Appendix 3 table (linear in the
  normal deviate, log probability or probability), weighting the skew before the adjustment, and the
  record length used for the skew MSE. Also not explained: the expected-probability column, up to 22
  half-units off at Fishkill with exact or approximate deviates. Both are strict xfails.
