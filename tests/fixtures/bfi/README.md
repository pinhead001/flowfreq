# Three USGS gages with published baseflow indexes

`<site>_daily.csv.gz`: daily mean flow (cfs) from the USGS Water Data API, retrieved 2026-11-23, over the period of record
used by USGS Open-File Report 03-146 (Wolock, 2003), whose `BFI_AVE` (the mean of the annual indexes of the BFI program
of Wahl and Wahl, 1995, one of the USGS and one of the Bureau of Reclamation, 5-day blocks and a factor of 0.9) is the expected value in `tests/test_regime.py`:

| Site | Days | BFI_AVE |
|---|---|---|
| 04131500 | 9,953 | 0.544 |
| 12065500 | 9,137 | 0.525 |
| 13077700 | 11,049 | 0.660 |

The number of days and the mean flow agree with the report's, except that 13077700 lacks the report's last day. They are
three of 23 gages compared on 2026-11-23 (19 complete, four short by one to ten days): the mean annual index was above the published one by 0.016 on average with `ih_smoothed_minima`, and below
it by 0.001 with `ih_smoothed_minima_log` (largest differences 0.061 and 0.033). These three were picked for short
records and a difference between the two methods. They include 04131500, where the logarithms do worst of the 23 (0.033
low, against 0.015 high with straight lines). That is the phase of the 5-day blocks: the program restarts them each
October 1 and ours run on from the first date. Restarted, the index is 0.543 (2026-11-24, from the program's source,
version 4.15, ported and not compiled); `ih_smoothed_minima_log_wy`, which restarts them and caps baseflow at streamflow,
gives 0.541. On the 23 gages it is 0.0005 high on average, 0.023 off at most, and within 0.005 at 17 (14 without the restart).

That the program restarts the blocks each water year is from its source (BFI415.FOR, April 2007, version 4.15, read
2026-11-24 and again on 2026-12-07 for the review of #434): subroutine GETMINS takes one year's daily flows and the number
of days in that year, and says "IF THERE IS A FRACTION OF AN N-DAY PERIOD LEFT AT THE END OF A YEAR IT IS LUMPED IN WITH
THE LAST N-DAY PERIOD"; its arrays of block minima are dimensioned "(0:1+366/N)", one year's worth; and turning points
are tested across consecutive water years. The documentation of USGS DVstats' `bfi` (Lorenz) says instead that the
program "uses the continuous record for constructing the N-day periods"; the source does not bear that out.
