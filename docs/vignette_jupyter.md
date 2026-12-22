# Vignette: Jupyter Notebook Analysis

This vignette walks through a complete Bulletin 17C flood frequency analysis in a Jupyter notebook, using Big Sandy River at Bruceton, TN (USGS 03606500) as the demonstration gage.

See [`examples/flood_frequency_analysis.ipynb`](../examples/flood_frequency_analysis.ipynb) for the runnable notebook.

## Setup

```bash
pip install -e ".[dev]"
pip install jupyter
jupyter notebook
# or: jupyter lab
```

---

## Cell 1 — Imports

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from flowfreq import USGSgage, Bulletin17C, Hydrograph

%matplotlib inline
plt.rcParams["figure.dpi"] = 120
```

---

## Cell 2 — Download Data

```python
SITE_NO = "03606500"   # Big Sandy River at Bruceton, TN

gage = USGSgage(SITE_NO)
gage.fetch_site_info()

print(f"Site:           {gage.site_name}")
print(f"Drainage area:  {gage.drainage_area} sq mi")

# Annual peak flows
peak_df = gage.download_peak_flow()
print(f"\nPeak flow record: {len(peak_df)} years")
print(peak_df.tail())

# Daily flow (for hydrograph plots)
daily_df = gage.download_daily_flow()
print(f"\nDaily flow record: {len(daily_df):,} days")
```

---

## Cell 3 — Hydrograph Plots

```python
fig1 = Hydrograph.plot_daily_timeseries(
    daily_df,
    site_name=gage.site_name,
    site_no=SITE_NO,
)

fig2 = Hydrograph.plot_summary_hydrograph(
    daily_df,
    site_name=gage.site_name,
    site_no=SITE_NO,
    percentiles=[10, 25, 50, 75, 90],
)

fig3, fdc_stats = Hydrograph.plot_flow_duration_curve(
    daily_df,
    site_name=gage.site_name,
    site_no=SITE_NO,
)
plt.show()
print(fdc_stats)
```

---

## Cell 4 — Run Bulletin 17C EMA

```python
from flowfreq.regional_skew import regional_skew_for

# Regional skew from a published study: Bulletin 17C has no national default.
# Tennessee is in Skew Region 2 of USGS SIR 2025-5110 (G = 0.048, MSE 0.16).
tn_skew = regional_skew_for("TN")
print(tn_skew.citation)
REGIONAL_SKEW     = tn_skew.skew
REGIONAL_SKEW_MSE = tn_skew.skew_mse

b17c = Bulletin17C(
    peak_flows=peak_df["peak_flow_cfs"].values,
    water_years=peak_df["water_year"].values.astype(int),
    regional_skew=REGIONAL_SKEW,
    regional_skew_mse=REGIONAL_SKEW_MSE,
)

results = b17c.run_analysis(method="ema")

print(f"Method:           {results.method.name}")
print(f"n peaks:          {results.n_peaks}")
print(f"EMA converged:    {results.ema_converged} ({results.ema_iterations} iterations)")
print(f"\nMean (log10 Q):   {results.mean_log:.4f}")
print(f"Std (log10 Q):    {results.std_log:.4f}")
print(f"Station skew:     {results.skew_station:.4f}")
print(f"Weighted skew:    {results.skew_weighted:.4f}")
print(f"Skew used:        {results.skew_used:.4f}")
print(f"\nLow outlier threshold: {results.low_outlier_threshold:,.0f} cfs")
print(f"Low outliers (MGBT):   {results.n_low_outliers}")
```

---

## Cell 5 — Frequency Table

```python
AEP = np.array([0.667, 0.50, 0.20, 0.10, 0.04, 0.02, 0.01, 0.005, 0.002])
RI  = [1.5, 2, 5, 10, 25, 50, 100, 200, 500]

q_df  = b17c.compute_quantiles(aep=AEP)
ci_df = b17c.compute_confidence_limits(aep=AEP, confidence=0.90)

freq_table = pd.DataFrame({
    "Return Interval (yr)": RI,
    "AEP (%)":              [f"{p*100:.1f}%" for p in AEP],
    "Flow (cfs)":           q_df["flow_cfs"].round(0).astype(int),
    "Lower 90% CI":         ci_df["lower_5pct"].round(0).astype(int),
    "Upper 90% CI":         ci_df["upper_5pct"].round(0).astype(int),
})
freq_table = freq_table.set_index("Return Interval (yr)")
print(freq_table.to_string())
```

Output for the 44 systematic peaks of 1930-1973 that ship with flowfreq
(`flowfreq.validation.benchmarks.load_case("big_sandy_03606500")["systematic_peaks"]`), with
the regional skew above. The record you download in Cell 2 is longer, so your numbers will
differ. Cell 4 then prints a station skew of -0.1874 and a weighted skew of -0.0822.
```
                     AEP (%)  Flow (cfs)  Lower 90% CI  Upper 90% CI
Return Interval (yr)
1.5                    66.7%        3790          3177          4457
2.0                    50.0%        4950          4205          5816
5.0                    20.0%        8257          6996         10000
10.0                   10.0%       10739          8963         13600
25.0                    4.0%       14161         11479         19363
50.0                    2.0%       16900         13323         24654
100.0                   1.0%       19787         15118         30894
200.0                   0.5%       22835         16865         38236
500.0                   0.2%       27128         19106         49943
```

These 44 peaks without the historic floods of 1897, 1919 and 1927 and their perception
threshold are not the record of the peakfq 8.1.0 reference fit, whose 1% flow is 22,959 cfs
(`flowfreq validate`).

---

## Cell 6 — Compare Skew Options

```python
from flowfreq.core import kfactor_array

skew_options = {
    "Station Skew":  results.skew_station,
    "Weighted Skew": results.skew_weighted,
    "Regional Skew": REGIONAL_SKEW,
}

rows = []
for label, skew_val in skew_options.items():
    K = kfactor_array(skew_val, AEP)
    flows = 10 ** (results.mean_log + K * results.std_log)
    rows.append(pd.Series(
        {ri: int(f) for ri, f in zip(RI, flows)},
        name=label,
    ))

comparison = pd.DataFrame(rows)
comparison.columns = [f"RI={ri}yr" for ri in RI]
print(comparison.to_string())
```

---

## Cell 7 — Frequency Curve Plot

```python
from flowfreq.freq_plot import plot_frequency_curve

# Single weighted skew curve (default)
fig = plot_frequency_curve(
    b17c,
    site_name=gage.site_name,
    site_no=SITE_NO,
)
plt.show()
```

```python
# Multi-skew overlay
skew_curves = {
    "Station Skew":  results.skew_station,
    "Weighted Skew": results.skew_weighted,
    "Regional Skew": REGIONAL_SKEW,
}
fig = plot_frequency_curve(
    b17c,
    site_name=gage.site_name,
    site_no=SITE_NO,
    skew_curves=skew_curves,
)
fig.savefig("frequency_curve_comparison.png", dpi=300, bbox_inches="tight")
plt.show()
```

---

## Cell 8 — Save Report

```python
# The report moved to flowfreq-report in flowfreq 0.35.0:
# pip install "flowfreq-report @ git+https://github.com/pinhead001/flowfreq-report"
from flowfreq_report import HydroReport
import os

output_dir = "./output"
os.makedirs(output_dir, exist_ok=True)

report = HydroReport(gage, b17c)
figures = report.generate_all_figures(output_dir)
report.save_report(os.path.join(output_dir, "flood_frequency_report.md"))

print("Saved files:")
for f in os.listdir(output_dir):
    print(f"  {f}")
```

---

## Cell 9 — Batch Analysis (multiple gages)

```python
from flowfreq.regional_skew import RegionalSkewUnavailable

# Each gage weighted with the published regional skew of its own state, where flowfreq
# has a verified one. New Mexico has none yet, and California's two regions are still
# pending, so those two are fitted with station skew only here, and say why.
GAGES = {"03606500": "TN", "09355500": "NM", "11066460": "CA"}

for site_no, state in GAGES.items():
    g = USGSgage(site_no)
    peak_df = g.download_peak_flow()
    try:
        skew = regional_skew_for(state)
        weighting = {"regional_skew": skew.skew, "regional_skew_mse": skew.skew_mse}
    except RegionalSkewUnavailable as exc:
        print(f"{site_no}: station skew only. {exc}")
        weighting = {}

    b = Bulletin17C(
        peak_flows=peak_df["peak_flow_cfs"].values,
        water_years=peak_df["water_year"].values.astype(int),
        **weighting,
    )
    r = b.run_analysis(method="ema")

    q1 = b.compute_quantiles(aep=np.array([0.01]))["flow_cfs"].values[0]
    print(f"{site_no}  n={r.n_peaks:3d}  skew used={r.skew_used:.3f}  Q1%={q1:>10,.0f} cfs")
```
