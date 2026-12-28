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
- The USGS Pacific Northwest study, across the border, gives -0.07 (variance 0.18). The difference of 0.4 is not
  explained and is the first thing a real study would have to explain.
