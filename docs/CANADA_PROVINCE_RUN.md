# A first province-wide run: British Columbia's reference network

Run 2026-12-28 with `flowfreq statewide BC --province --reference-network`. Peaks from Environment Canada's
GeoMet service (HYDAT), one station at a time; 81 seconds for 85 stations.

## Bulletin 17C at each station

| | |
|---|---|
| Reference Hydrometric Basin Network stations in BC | 85 |
| Fitted | 83 |
| Refused | 2 (seven and six peaks; fewer than 10) |
| Peaks per fitted station | 16 to 92, median 46 |
| Station skew (log10) | -0.54 to 2.52, median 0.15, mean 0.28 |

Each fit uses the station skew alone. HYDAT's annual peaks are by calendar year.

## The skew study tool on the same stations

`skew_study.station_table`, `peak_correlations` and `fit_from_table`, on the 74 stations with a pseudo record
length of 30 years or more.

| Model | Regional skew | Standard error of the constant | Model error variance | Variance of prediction |
|---|---|---|---|---|
| Stations independent | 0.35 | 0.07 | 0.16 | 0.17 |
| Correlation fitted to these peaks (1,300 pairs, 40 or more shared years) | 0.35 | 0.09 | 0.17 | 0.18 |
| Pacific Northwest correlation model (SIR 2016-5083) | 0.35 | 0.12 | 0.19 | 0.21 |

**This is a trial of the tool, not a regional skew for British Columbia.** flowfreq ships no skew it derived
(DECISIONS, 2026-12-28). Reasons this number should not be used as it stands:

- One constant over the whole province joins coastal rain floods and interior snowmelt floods.
- The reference network was chosen for climate monitoring, not for a skew study.
- No station was reviewed: no perception thresholds, no check of the low-outlier test's choices.
- The USGS Pacific Northwest study, across the border, gives -0.07 (variance 0.18). The next section looks at
  that difference of 0.4.

## The difference from the Pacific Northwest skew (investigated 2026-12-28)

**The tool is not the cause.** The same three functions on Washington's 67 reference gages with a pseudo record
length of 35 years or more give -0.05 (standard error 0.05). The published Pacific Northwest value is -0.07.

**The difference follows the flood season.** Stations are split by the share of their annual peaks that fall from
September to March (rain) and not April to August (snowmelt):

| Peaks from September to March | Washington: stations | skew | British Columbia: stations | skew |
|---|---|---|---|---|
| Half or more (rain floods) | 58 | -0.10 | 13 | 0.06 |
| 10 to 50 percent (both kinds) | 7 | 0.24 | 20 | 0.64 |
| Under 10 percent (snowmelt) | 2 | too few | 41 | 0.29 |
| All | 67 | -0.05 | 74 | 0.35 |

Washington's reference gages are nearly all rain-flood stations; British Columbia's are mostly snowmelt or mixed.
Where the two can be compared like with like (rain floods), they are 0.16 apart, inside two standard errors.
Stations with both kinds of flood have the highest skew on both sides of the border, which is what a mixed
population does to one fitted curve.

**Ruled out:**

- Data after the US study's cutoff: British Columbia through 2012 gives 0.40, not less.
- Latitude (0.33 south of 51 N, 0.36 north) and drainage area (no correlation with skew).
- Two extreme stations (skew over 1.5): without them, 0.30.

**Settled on 2026-12-29**, from the daily flows of the 74 stations (annual maximum daily mean, by calendar year
and by October-September water year):

| Regime | Stations | Instantaneous, calendar | Daily, calendar | Daily, water year |
|---|---|---|---|---|
| Rain | 11 | 0.01 | 0.19 | 0.03 |
| Mixed | 18 | 0.55 | 0.51 | 0.56 |
| Snowmelt | 45 | 0.28 | 0.09 | 0.11 |
| All | 74 | 0.31 | 0.21 | 0.21 |

Mean station skew. The regime is the share of water-year peaks from September to March (rain 70 percent or more,
snowmelt under 10), so the counts differ a little from the earlier split.

- **The calendar year is not the cause.** Over all stations water years change the mean by 0.00, and at mixed
  stations they raise it slightly (0.51 to 0.56). They matter at rain stations only, where they lower it by 0.16.
- **The snowmelt 0.29 comes from the instantaneous series, not the floods.** The same stations' daily peaks give
  0.09, which is near Washington. Seven of the eight highest drop: 08NE006 from 2.52 to 1.18, 08NH005 from 0.90
  to -0.58. HYDAT's instantaneous series is shorter and patchier than its daily one, so part of this is a
  different sample of years; which part is not separated here.
- **Mixed stations stay near 0.5 on every series.** That is the two-population effect, and it is what is left of
  the difference from the Pacific Northwest.

**The instantaneous-daily difference, split (2026-12-29).** Each station was fitted four ways: instantaneous
peaks, instantaneous and daily peaks over the years both series have, and all daily peaks. Mean station skew:

| Regime | Stations | Instantaneous | Daily, same years | Daily, all years | Same years (peaks differ) | Missing years |
|---|---|---|---|---|---|---|
| Snowmelt | 45 | 0.28 | 0.14 | 0.09 | +0.13 | +0.05 |
| Mixed | 18 | 0.55 | 0.51 | 0.51 | +0.04 | 0.00 |
| Rain | 11 | 0.01 | 0.16 | 0.19 | -0.12 | -0.03 |

- At snowmelt stations about 70 percent of the 0.18 is the peaks themselves, over the same years, and 30 percent
  is years the instantaneous series lacks (a median of 46 years against 58).
- The same-years part sits in a few stations: without the six largest it is 0.03, and the median is 0.05. At
  those stations a few instantaneous peaks are far above the day's mean (08NE006: up to 4.3 times, skew 2.52
  against 0.86; 08NC004: 1.55 against 0.75), where the usual ratio at snowmelt stations is 1.10.
- The missing-years part is also uneven: ten stations move by more than 0.3 (08NH005 by 1.10, with 15 more years
  of daily record).
- At rain stations the sign reverses: instantaneous peaks give a lower skew than daily ones.

So a BC study on instantaneous peaks would have to look at those few stations' largest peaks one by one before
using them. Whether those peaks are real (rain on snow, debris or ice surges) or recording artefacts is not
something the record shows.

`flowfreq.wsc.instantaneous_peak_ratios` lists such peaks. With a factor of 2 (a peak more than twice the station's
median ratio to its day's mean) it flags 18 of 3,910 peaks at 11 of the 83 reference stations with both series:
six at 08EE025, and the 1968 peak at 08NE006. No peak is below its own day's mean.

What this means for a real study: British Columbia cannot take one constant. A study would split by flood regime,
or fit the two populations apart with `flowfreq.mixed`, before any regional value is worth quoting.
