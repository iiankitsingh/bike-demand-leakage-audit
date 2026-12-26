# Quantile predictions for asymmetric historical bike-demand loss

A reproducible companion analysis of [time-aware bike demand forecasting](../README.md). Point forecast accuracy and symmetric uncertainty intervals do not directly quantify an asymmetric shortfall/excess objective. This experiment evaluates one-sided *signed-residual* quantile corrections on the already published point forecasts, without retraining. It is a retrospective analysis, not an estimate of actual bike availability, unmet demand, inventory costs, or business ROI.

## Design

Source: frozen 8,646 common rolling-origin forecasts from 2012 for historical UCI Bike Sharing hourly counts. Hadi Fanaee-T (2013), DOI [10.24432/C5W894](https://doi.org/10.24432/C5W894), CC BY 4.0; attribution and source files unchanged. January–February (1,420 observations) warm up history. March–December (7,226 observations) are scored. Existing seasonal-mean and calendar-plus-lags expanding HGB point forecasts have their original one-hour availability assumptions; the quantile correction sees a signed residual exclusively after its recorded observation time. Missing timestamps remain missing. No new models, weather forecasts or external data. See [frozen protocol](PROTOCOL.md).

Compare unadjusted point forecasts, fixed Jan–Feb empirical signed residual quantiles, trailing 28-day global quantiles, and trailing 28-day same-four-hour-bin residual quantiles. Evaluate q=0.5, 0.75 and 0.9. The pinball score penalizes forecast shortfall q and forecast excess 1−q per count unit; lower is better. At q=.9 this represents a hypothetical normalized 9:1 shortfall/excess loss, **not an observed economic cost**.

## Results

Pooled pinball loss (lower is better, in normalized hourly count units):

| Point forecast | Quantile | Raw point | Fixed global | Rolling global | Rolling hour-bin |
|---|---:|---:|---:|---:|---:|
| Calendar+lags HGB | .50 | 29.07 | 29.24 | 28.53 | 26.25 |
| Calendar+lags HGB | .75 | 32.32 | 27.06 | 25.77 | 21.80 |
| Calendar+lags HGB | .90 | 34.27 | 17.99 | 16.68 | 13.29 |
| Seasonal mean | .50 | 30.36 | 30.37 | 30.36 | 30.36 |
| Seasonal mean | .75 | 30.29 | 27.17 | 27.11 | 25.70 |
| Seasonal mean | .90 | 30.25 | 18.47 | 18.24 | 16.45 |

For the primary HGB q=.90 comparison, rolling hour-bin calibration reduces mean pinball loss from 17.991 to 13.293 (26.1%) versus fixed global. The observed fraction actual <= prediction increases from 87.89% to 89.94%. Mean hourly shortfall decreases from 9.470 to 4.655 and mean excess from 94.683 to 91.031. For the seasonal mean at q=.90, its rolling hour-bin score also decreases versus fixed global (18.466 to 16.453, about 10.9%). At q=.50 for the seasonal mean, the adjustment is essentially unchanged from the raw point comparator; the small difference is not practically informative.

These are descriptive matched historical errors. The series is temporally dependent; the previous point forecasts were already public and no independent prospective test or statistical significance is claimed. Related [symmetric interval calibration](../chronological-interval-calibration/README.md) examines a different score. Do not treat proximity to nominal q or a lower historical pinball score as a coverage guarantee or a decision to alter real business stock.

## Reproduce

Python 3.12+ standard library only:

```sh
python compare.py --source ../rolling-origin-extension/results/predictions.csv --out fresh-results
python audit.py ../rolling-origin-extension/results/predictions.csv fresh-results
python -m unittest -v
```

[Compressed raw predictions](results/predictions.csv.gz) (173,424 rows; deterministic gzip), [pooled and fold summaries](results/summary.csv) (144 rows). Full independent reference reconstructed every chronological calibration pool, offset, quantile, score and summary. Six unit controls include exact rational quantile ranking and future-outcome perturbation invariance. Second complete computation reproduced outputs byte-for-byte. Source attribution in [data/ATTRIBUTION.md](../data/ATTRIBUTION.md). No new code or data license grant; prepared with automated development assistance, not peer reviewed.
