# PeakFQ 5 sample output

Source: Flynn, K.M., Kirby, W.H., and Hummel, P.R., 2006, User's manual for program PeakFQ, annual
flood-frequency analysis using Bulletin 17B guidelines: U.S. Geological Survey Techniques and Methods,
book 4, chap. B4, 42 p., <https://pubs.usgs.gov/tm/2006/tm4b4/tm4b4.pdf>. Printed page n is PDF page n + 8.

The PDF has a text layer. The text was extracted with pypdf (layout mode) and parsed by script; every
value in `big_sandy_03606500.json` is a string exactly as printed, and `--` is kept where the manual
prints it. The input listing was checked against the Bulletin 17B transcription in
`../appendix6_big_sandy.json`: the 44 systematic peaks are identical.

## `big_sandy_03606500.json`

Big Sandy River at Bruceton, TN (03606500), program "PeakFq Ver. 5.0 Beta 8, 05/06/2005", run
04/28/2006 13:03.

| Content | Manual |
|---|---|
| Specification file | Appendix D.1, p. 36 |
| Input file (WATSTORE cards) | Appendix D.2, p. 37 |
| Input summary and messages | Appendix D.3, p. 38 |
| Frequency curve parameters and table | p. 39 |
| Input data listing | p. 40 |
| Weibull plotting positions | pp. 41-42 |
| Expected probability (eqs. 17-18) and confidence limits (eqs. 19-22) | pp. 7-8 |

The printed run is not the Appendix D.1 specification: it uses the Plate I generalized skew, -0.189,
where D.1 says `GenSkew -0.2`, and its three historic peaks (1897, 1919, 1927) are minus-flagged and
bypassed where D.1 says `HistPeriod 77`. So it is a 44-year systematic record, 1930-1973, with no
outliers. What is compared is the output.

Printed values:

- Input summary: 47 peaks in record, 3 not used, 44 systematic, 0 historic, 0 years of historic record.
  Generalized skew -0.189, standard error 0.550, mean square error 0.303. Gage base 0.0, plotting
  position parameter 0.00.
- Messages: no low outliers below 921.3 (WCF195I); no high outliers above 26151.7 (WCF163I).
- Parameters (mean, standard deviation, skew of the logs): systematic record 3.6909, 0.2672, -0.187;
  Bulletin 17B estimate 3.6909, 0.2672, -0.188. Flood base 0.0 at exceedance probability 1.0000.
- Frequency table, AEP 0.9950 to 0.0020 (15 rows including 0.6667 and 0.4292): the Bulletin 17B
  estimate, the systematic record, the "expected probability" estimate and the 95-percent lower and
  upper limits, four significant figures. The 1-percent row is 18850, 18860, 20060, 14720, 26360.

## Findings

See `tests/test_bulletin17b_peakfq.py`.

- **Agree at the printed precision:** outlier thresholds, the systematic and Bulletin 17B moments,
  the weighted skew, the whole systematic-record column, and all 44 plotting positions.
- **Bulletin 17B column:** 13 of 15 rows agree with the generalized skew as printed. The 0.995 and
  0.01 rows are one unit off in the last digit (902.8 for 902.7, 18860 for 18850). The column pins
  PeakFQ's weighted skew to -0.18820..-0.18802, so its map skew is -0.19008..-0.18945, and the
  printed -0.189 narrows that to -0.18950..-0.18945. With -0.18948 every row agrees.
- **Confidence limits and expected probability:** with exact normal and t deviates flowfreq is up to
  2.2 (limits) and 6.5 (expected probability) half-units of the last printed digit away. With the
  normal deviate of Abramowitz and Stegun 26.2.23, and the Student t of their 26.7.5 in that deviate,
  every value is within 1.1. The manual gives the formulas, not how the deviates are computed; the
  approximation is inferred from the residuals, whose signs follow 26.2.23's error curve. These are
  strict xfails for flowfreq's exact deviates.
