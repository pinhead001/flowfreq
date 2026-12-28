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

**Not settled:**

- Why snowmelt stations come out at 0.29. Washington has only two to compare. The median there is 0.09, so the
  mean is pulled by a tail of high station skews (eight stations at 1.0 or more).
- Whether HYDAT's calendar-year peaks matter at mixed stations, where one water year can hold two calendar-year
  peaks from the same winter.

What this means for a real study: British Columbia cannot take one constant. A study would split by flood regime,
or fit the two populations apart with `flowfreq.mixed`, before any regional value is worth quoting.
