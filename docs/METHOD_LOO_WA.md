# Ungaged-site methods compared, Washington

2026-12-22. `python tools/build_loo_network.py --report` prints the full tables. Each of 508 gages is treated as
ungaged (502 are within their equation's range), estimated by four methods, and compared with its own at-site quantile (SIR 2016-5118, Table 8, line 1).

## Result

RMSE in log10 units, on the 84 gages that all four methods can estimate (0.10 is about 26 percent, 0.20 about
58 percent):

| AEP | Regression | Report's weighted transfer | Area ratio | Variance blend |
|---|---:|---:|---:|---:|
| 0.5 | 0.211 | 0.164 | 0.141 | 0.137 |
| 0.01 | 0.261 | 0.237 | 0.212 | 0.216 |
| 0.002 | 0.299 | 0.280 | 0.266 | 0.264 |

- **With a gage on the same stream, using it helps.** At the 1 and 0.2 percent AEPs the blend and the report's
  weighted transfer beat the regression in every region, and the area ratio does in all but region 1. Overall the
  area ratio does as well as the blend.
- **By region (1 percent AEP):** the blend is best in regions 1 and 3, the area ratio in region 4, and they tie in
  region 2. Regions 1 and 2 have 10 and 13 gages, too few to choose by.
- **Without one, the regression is the method to use.** Over all gages the area ratio, moved from the nearest gage in
  the HUC8 whatever its stream, is worse than the regression in regions 1, 2 and 3 at the three AEPs above, and in
  region 4 equal or slightly better.
- **The blend's 90 percent interval holds 82 percent of these gages,** so it is somewhat narrow here.

At the 1 percent AEP the at-site values' own sampling variance averages 0.017 on these gages, an RMSE of 0.13. That
part of every error above belongs to the observation, not the method.

## Limits

- The equations were fitted to 395 of the 502 gages, so the regression is not out of sample there. On the 107 they
  were not fitted to, its 1 percent AEP RMSE is 0.27, 0.27, 0.19 and 0.33 in regions 1 to 4. In region 4 it is high
  by 34 percent and its interval holds 71 percent of the gages; the cause was not looked into.
- "Same stream" comes from station names, so tributary-to-mainstem pairs are missing.
- Regulated and urban gages are left out by the catalog's class, which is "unknown" for most gages.

No default changes. Preferring one method over another is the owner's decision (`docs/DECISIONS.md`).
