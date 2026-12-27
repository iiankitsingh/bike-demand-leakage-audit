# When daily-total accuracy hides hourly errors: bicycle rental forecasts

A retrospective study of how evaluation granularity changes a forecast comparison, extending the existing advance-planning analysis. We predict **observed rentals**, not unconstrained demand, and fix every hourly forecast for a target day at the same issue time.

## Results

262 complete days in 2012 meet every prespecified source-day requirement (104 excluded out of 366, including days with missing target or fixed-lag observations). This yields 1,048 day-level forecast records and 25,152 hourly predictions. The weekly means have lower pooled error under both losses, but daily total scores obscure substantial hour-level error cancellation:

| Lead | Historical mean | Hourly MAE (rentals) | Mean sum hourly absolute errors (rentals/day) | Daily-total MAE (rentals/day) | Error retained after aggregation |
|---|---|---:|---:|---:|---:|
| 24h | Two daily lags | 119.09 | 2,858.13 | 1,028.24 | 35.98% |
| 24h | Two weekly lags | 53.89 | 1,293.41 | 925.52 | 71.56% |
| 168h | Two daily lags | 97.48 | 2,339.58 | 1,068.56 | 45.67% |
| 168h | Two weekly lags | 54.42 | 1,306.10 | 924.66 | 70.80% |

The error retention ratio is the sum of absolute daily-total errors divided by the sum of all absolute hourly errors; the difference is cancellation of positive and negative hourly errors, not necessarily increased forecasting accuracy.

At 24h, weekly means win on 226 days by summed hourly absolute error, but only 145 by daily-total absolute error. The strict winner reverses on 93 of 262 days (35.50%). At 168h, weekly means win 212 and 147 days respectively, reversing on 81 (30.92%). There are no ties in these comparisons. At 24h on weekends, the daily mean's daily-total MAE is 1,156.80 compared with 1,292.72 for the weekly mean; pooled and weekday results favor the weekly mean. The complete stratified results are saved, including unfavorable cases.

This illustrates that matching a daily total is not equivalent to matching a within-day profile. Select evaluation granularity to match the decision being studied, rather than treating cancellation as new predictive signal. These matched historical results do not establish prospective performance or a winner for other cities or time periods.

## Data and design

The source is the repository's original hourly UCI Bike Sharing dataset (H. Fanaee-T, 2013, [DOI 10.24432/C5W894](https://doi.org/10.24432/C5W894), CC BY 4.0), pinned parent ff8a736eb666561350c4ee1325b2b73302dd4015; see the original [attribution](../data/ATTRIBUTION.md). No new data are redistributed. 655 complete source days are available across the two years. All 24 target hours and every source day required by either lead or method must be present; no zero filling, substitutions, weather or future data. Complete-case selection may systematically exclude outages and is not a sample of all calendar days.

At lead 24h the whole day's forecasts are issued at midnight on the preceding day; at 168h at midnight seven days before. Only complete source days ending strictly before this timestamp are eligible. Fixed daily lags: 2/3 and 8/9 days respectively. Fixed weekly lags: 7/14 and 14/21 days respectively. The hourly prediction is the average of two source counts at that hour. The daily prediction is exactly the sum of these. All calculations use integer half-rental units internally, with exact fractions in the report; no separate fitted daily model is implied. Timestamps are timezone-unaware source labels, not a measured production data-release guarantee.

The [protocol](PROTOCOL.md) was frozen before calculations (SHA-256 in PROTOCOL.sha256). The independent verifier reads the original hourly table, reconstructs every issue-time eligibility decision and every hourly prediction using Fraction arithmetic, checks each saved day record, and recomputes 216 exact metrics and stratified winner counts. The six tests include strict cutoff invariance, corruption rejection and missing-day exclusion. Two full Linux Python 3.12 runs produced byte-identical results. There is no inference of statistical significance, prospective validation, novel model performance, or commercial benefit. This historical benchmark was used in prior work, so findings are exploratory.

## Reproduce

From this directory with Python 3.12 (standard library only):

```sh
python study.py --out /tmp/daily-total-audit.json
python audit.py /tmp/daily-total-audit.json
python -m unittest -v test_study.py
cmp /tmp/daily-total-audit.json results.json
```

The report SHA-256 is 7c3ce71bdc79dd800163d8b140bbc7ae3ae53e12fa531dc858ec96113edd7f36. Code and analysis prepared with automated development assistance; not peer reviewed.
