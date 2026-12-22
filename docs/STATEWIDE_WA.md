# Statewide Bulletin 17C, Washington, against SIR 2016-5118

2026-12-22. `statewide.run_state` on the 581 Washington gages that are in both the catalog and the report's Table 8,
with peaks through water year 2014 (Water Data API) and the Pacific Northwest regional skew. No analyst choices were
supplied. Compared with Table 8, line 1 (the at-site estimate). Per-gage results: `data/statewide/WA_WY2014.csv`.

## Result

553 gages fitted; 28 refused (22 as regulated, 6 because their peak codes leave no peaks to fit).

| AEP | Median difference | Median size | 90th percentile | Within 1% | Within 5% |
|---|---:|---:|---:|---:|---:|
| 0.5 | -0.01% | 0.17% | 1.4% | 85% | 98% |
| 0.01 | 0.02% | 0.34% | 7.3% | 62% | 85% |
| 0.002 | 0.02% | 0.45% | 11.1% | 58% | 78% |

## Why some differ (1 percent AEP)

Each gage is counted in the first group it fits. The groups come from the report's Table 2 and the peak file.

| Group | Gages | Median size | Within 5% |
|---|---:|---:|---:|
| Another number of peaks than the report used | 47 | 1.3% | 70% |
| The report's skew is the station skew alone | 32 | 7.0% | 38% |
| The report set a historic period | 40 | 5.2% | 50% |
| The report censored low outliers | 120 | 1.5% | 81% |
| Codes 3, 6, C or O drop peaks here | 5 | 1.2% | 60% |
| None of these | 309 | 0.14% | 99% |

- **Station skew: explained.** Refitted with the station skew, the 32 differ by 0.08 percent at the median and 0.6
  percent at most.
- **Historic periods: checked at the three largest.** With Table 2's thresholds, Sauk River at Darrington goes from
  53 to 2.3 percent, Baker River below Anderson Creek from 42 to -0.4, and Cascade River at Marblemount from 20 to 4.2.
- **Dropped codes: checked at one.** Mercer Creek (12120000) goes from -34 to -3.8 percent when its urban-coded peaks
  are kept, as the report kept them.
- **Low outliers and dry gages: not explained.** Of eight dry eastern gages looked at, one (12512700) agrees once given
  the report's threshold. The other seven already have it and still differ by 12 to 32 percent. The report's
  software predates peakfq 8.1.0; whether that is the cause was not tested. Two of the seven, 14019100 and 13343450,
  are in the last group above, and are the only ones there off by more than 10 percent.

## Repeat it

```bash
flowfreq statewide WA --cache-dir peaks/ --through-year 2014 --out wa.csv
```

That runs all 741 catalog gages; the published values are `q_*` in `data/regression_study/wa_2016_5118_sites.csv`,
and `statewide.compare_with_published` pairs the two.
