# New Brunswick regional regression, and a coverage table for Canada

Status: built on the owner's "then Sask, Quebec and border provinces, and finish up with
remaining provinces and territories" of 2026-12-28. Written with the build; the choices marked
**lead's choice** were not put to the owner first.

## Intent

Build each remaining jurisdiction's published regional equations where a current set exists,
and record plainly where none was found.

## New Brunswick

Source: Aucoin, Caissie, El-Jabi and Turkkan (2011), Can. Tech. Rep. Fish. Aquat. Sci. 2920,
Table 7: `QD_T = a * DA**b1` or `a * DA**b1 * MAP**b2`, one set for the province, for the 2-,
10-, 20-, 50- and 100-year floods and the mean annual flood, with a range of application.

- The floods are daily means and the output says so. The report gives no single
  peak-to-daily factor, so none is applied (**lead's choice**).
- No limits: the report prints R2 only.
- Precipitation given selects the two-predictor equations; left out, the area-only ones.
- Figure 4's caption prints the 100-year exponent as 0.842; Table 7 prints 0.824. The table's
  value is used: it is the one that refits.

Acceptance: the five area-only equations refit from the report's Table 1 (areas) and Table 6
(GEV parameters) to the printed three decimals of the exponent and 0.2 percent of the
coefficient. The two-predictor equations are transcribed and not independently checked: the
stations' precipitation is not tabulated.

## Coverage table

`regression.canada.coverage()`: thirteen rows, status `built`, `partial` or `none`, with the
module or library to use, what the equations estimate, the source and a note. **`none` means
none was found on the date in the table** (lead's choice of wording), not that none exists.
`partial` is a border basin covered by a binational USGS study already in the US library
(SIR 2019-5012 for the Lake of the Woods-Rainy River basin; SIR 2016-5024 for basins draining
to Alaska).

## Non-goals

- Old or academic equation sets where no current provincial one was found (the 1972 prairie
  plains report, Saskatchewan's 1974 and 1986 reports).
- Routing a Canadian site to the Minnesota or Alaska library automatically.
- New Brunswick's index-flood ratios (Table 8) and its envelope curves.

## Review focus

- Whether "none found" is searched hard enough for Saskatchewan and Nova Scotia.
- The unverified two-predictor New Brunswick equations.
