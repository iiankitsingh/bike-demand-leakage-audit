# How far in advance can historical bicycle-rental baselines estimate demand?

**Retrospective advance-planning extension of Bike Demand Leakage Audit**, prepared for Ankit Singh with automated development assistance. Nonparametric methods, historical public data, explicit forecast issue times. This is an exploratory engineering experiment, not a peer-reviewed study.

## Findings

A same-weekday baseline remains competitive even when forecasts are issued a full week ahead. Averaging two eligible weekly observations yielded MAE 54.77 observed rentals at 24 and 48 hours of lead time, and 56.85 at 168 hours. The descriptive paired MAE difference between the 168-hour and 24-hour versions is +2.08, with both block-bootstrap sensitivity ranges crossing zero. This cannot establish future equivalence or a robust degradation. On these matched targets, weekly means were the strongest of the pre-specified baselines at all leads, though no future winner is selected.

| Method | 24h MAE / RMSE | 48h MAE / RMSE | 168h MAE / RMSE |
|---|---:|---:|---:|
| Frozen weekday-hour climatology | 109.97 / 158.44 | 109.97 / 158.44 | 109.97 / 158.44 |
| Nearest daily lag | 112.54 / 171.27 | 123.90 / 185.11 | 86.26 / 138.26 |
| Mean of two daily lags | 112.65 / 166.42 | 118.69 / 173.61 | 94.12 / 143.62 |
| Nearest weekly lag | 60.73 / 104.13 | 60.73 / 104.13 | 62.85 / 107.11 |
| Mean of two weekly lags | 54.77 / 92.42 | 54.77 / 92.42 | 56.85 / 95.84 |
| Equal blend of the daily and weekly means | 72.44 / 108.35 | 75.27 / 111.69 | 66.28 / 102.94 |

The 24- and 48-hour versions of the weekly methods have identical predictions by construction: both may use the same lagged counts. The frozen climatology has the same forecasts at all leads because it was fit before the earliest issue time. It underpredicted 2012 rentals by 91.99 renters/hour on average. No cause is inferred here.

The daily-mean and mixed forecasts unexpectedly performed better at 168h than 24h in this sample. A lead-length comparison also changes which lags and weekday alignments the specific rule uses; more distant calendar-aligned observations can outperform more recent mismatched ones. This is **not** evidence that issuing forecasts earlier intrinsically improves accuracy. Restricting available inputs can only hurt or leave unchanged the best achievable expected error under the same decision problem; these are fixed, imperfect rules with different selections. No attempt is made to isolate causality or optimize lags. The daily/weekly blend is not automatically better than the weekly mean.

### Weekday and weekend differences

| Actual target class | n | Daily mean 24h / 168h | Weekly mean 24h / 168h | Blend 24h / 168h |
|---|---:|---:|---:|---:|
| Weekday | 5,903 | 95.50 / 83.66 | 51.18 / 53.31 | 63.71 / 60.22 |
| Weekend | 2,486 | 153.39 / 118.97 | 63.29 / 65.24 | 93.19 / 80.67 |

Weekly methods substantially reduced errors for both target classes. The weekly mean at 168h beat the 24h version only in January–February among the six two-month folds; its disadvantage was largest in November–December (76.29 versus 67.56 MAE). The mixed rule's 168h improvement did not extend to November–December.

### Descriptive paired uncertainty

| Fixed contrast (168h minus 24h MAE) | Difference | 7-day block interval | 14-day block interval |
|---|---:|---:|---:|
| Daily mean | −18.53 | [−22.81, −14.12] | [−22.42, −14.71] |
| Weekly mean | +2.08 | [−0.64, +4.54] | [−0.35, +4.54] |
| Blend | −6.16 | [−9.25, −2.98] | [−8.87, −3.39] |

Non-overlapping calendar blocks stratified by six two-month folds, 2,000 draws per block length, include partial final blocks; 54 seven-day blocks and 30 fourteen-day blocks. Percentile ranges are conditional descriptive summaries of historical errors, not confirmatory confidence claims. They omit long-range serial dependence, geographic/temporal transfer, forecast-model selection uncertainty, and future conditions.

## Timeline and provenance

[UCI Bike Sharing](https://doi.org/10.24432/C5W894), Fanaee-T, H. (2013), CC BY 4.0. The data file is the original unmodified hourly CSV from the existing public research repository at commit cc11b452efb8b15a1b7a24a933253d28247220e2 ([source](https://github.com/iiankitsingh/bike-demand-leakage-audit/blob/cc11b452efb8b15a1b7a24a933253d28247220e2/data/hour.csv)), SHA-256 e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f. Original source attribution and license retained in [data/ATTRIBUTION.md](data/ATTRIBUTION.md). Derived data retain that attribution; no new license terms are granted for original code.

The source has 17,379 rows, one recorded count per unique timezone-unaware wall-clock timestamp. There are 8,784 expected hours in 2012, 8,734 observed, and 8,389 common scored target hours across all leads and all methods (96.05% of observed, 95.50% of expected). Each scored target has every required lag; 345 observed targets were excluded when at least one necessary historical timestamp was absent. Missing observations are not zero-filled. No individual riders are represented.

For target timestamp t, the issue time is t−H. Only counts with timestamp strictly less than that issue are used; label at the issue boundary is excluded (conservative observation convention). H is the advance lead in hours. Known calendar fields (weekday and hour) derive from t. No target-hour weather, customer group counts, or observed target count features. The calendar means were frozen from 8,480 observations strictly earlier than 2011-12-25 00:00, the earliest possible issue. The historical lag forecasts have no fitted parameters.

| Lead | Daily lags (h before target) | Weekly lags |
|---|---:|---:|
| 24h | 48, 72 | 168, 336 |
| 48h | 72, 96 | 168, 336 |
| 168h | 192, 216 | 336, 504 |

Methods and cutoffs were frozen before running this extension; protocol SHA-256 81d376c9f94638d322608411cd54cb6356923e4597287aec8b8bc1b5b9541ac1. This benchmark was used in prior studies, so this analysis remains exploratory. Previous rolling one-hour forecasts and adaptive interval/point blend extensions have a different information set and are not directly ranked against these results.

## Reproduce

Python 3.12.16, Linux x86_64 CPU, standard library only.

```sh
sh run.sh
```

Five tests independently reconstruct common eligibility, all timestamps, all forecast formulas with exact rational means, strict origin cutoffs, pooled/fold/daytype metrics, and all 12 bootstrap endpoints. Boundary checks perturb all current/future labels, and replay predictions using only the visible prefix; predictions remain invariant. A valid past observation perturbation changes the appropriate forecast. Two full runs produce byte-identical forecast CSV and metrics JSON.

## Limits

Observed rentals are a demand proxy, not unconstrained demand. The data cover only one system and historical period. No weather forecasts, holiday or special-event model, production latency, deployment, ROI, causal interpretation, current-data or future performance claim. Assumed recorded timestamp availability is not a service-level guarantee. The comparison does not estimate the best possible model at each lead; it only evaluates the defined seasonal baselines.
