# Combining seasonal and machine-learning bicycle forecasts without future outcomes

A retrospective, reproducible point-forecast extension prepared for Ankit Singh with automated development assistance.

## Result

On 7,226 common observed target hours in March–December 2012, the fixed equal blend and the pre-specified adaptive blend both reduced pooled absolute error compared with either component forecast. The primary 28-day rule had MAE 54.77 rentals, relative to 60.73 for the seasonal mean and 58.14 for expanding HGB. Fixed equal weighting already achieved 55.28. The extra gain from adaptation was modest (0.51 rentals MAE). The 7-day sensitivity rule had the lowest pooled MAE, but **was not the primary rule** and cannot be selected as a validated future winner.

| Method | MAE | RMSE | Bias (forecast−actual) |
|---|---:|---:|---:|
| Seasonal mean | 60.73 | 98.83 | +0.29 |
| Expanding HGB | 58.14 | 93.57 | −13.00 |
| Equal blend | 55.28 | 88.49 | −6.35 |
| Adaptive 28 days (primary) | 54.77 | 88.24 | −6.27 |
| Adaptive 7 days | 54.10 | 87.47 | −6.25 |
| Adaptive 56 days | 54.74 | 88.23 | −5.73 |

| 2012 fold | Seasonal | Expanding HGB | Equal | Adaptive 28 | Adaptive 7 | Adaptive 56 |
|---|---:|---:|---:|---:|---:|---:|
| Mar–Apr | 63.42 | 73.43 | 62.75 | 61.69 | 60.61 | 61.66 |
| May–Jun | 59.56 | 53.96 | 52.94 | 53.27 | 53.24 | 53.93 |
| Jul–Aug | 57.12 | 47.88 | 49.28 | 48.18 | 48.12 | 47.59 |
| Sep–Oct | 67.45 | 58.28 | 58.29 | 57.90 | 57.31 | 57.34 |
| Nov–Dec | 56.30 | 57.45 | 53.37 | 53.05 | 51.38 | 53.41 |

Primary adaptation lost to HGB in Jul–Aug and did not consistently improve on equal weighting. During scoring it selected the HGB weights 0, .25, .5, .75 and 1 for 7, 1,197, 792, 4,712 and 518 observations respectively, with 48 consecutive-observation weight changes. No fallback was needed; its smallest trailing sample had 573 observations. It beat HGB in absolute error on 3,712 hours, tied on 518, and lost on 2,996 hours.

### Conditional uncertainty, not independent confirmation

| MAE contrast | Point | 7-day block 95% interval | 14-day block 95% interval |
|---|---:|---:|---:|
| Equal – seasonal | −5.44 | [−7.16, −3.64] | [−7.28, −3.76] |
| Equal – expanding | −2.86 | [−4.90, −0.90] | [−4.99, −0.78] |
| Adaptive 28 – seasonal | −5.96 | [−8.09, −3.78] | [−8.13, −3.97] |
| Adaptive 28 – expanding | −3.37 | [−5.33, −1.60] | [−5.61, −1.21] |

Paired within-fold calendar-block bootstrap (2,000 draws each, 45 seven-day blocks or 25 fourteen-day blocks) retains local serial dependence, matched forecasts and varying row counts. Results summarize conditional historical errors only: model training variability, adaptation history variability under alternative scenarios, long-range dependence and geographic transfer are not covered. The narrower sample chosen for this extension explains why component metrics differ from the 8,646-row rolling-origin analysis.

## Data and evaluation

Frozen input: [rolling-origin-extension/results/predictions.csv](https://github.com/iiankitsingh/bike-demand-leakage-audit/blob/cc11b452efb8b15a1b7a24a933253d28247220e2/rolling-origin-extension/results/predictions.csv), commit cc11b452efb8b15a1b7a24a933253d28247220e2, Git blob 3203625d5db3bf29ddbe60e1eece77c1c758d387, SHA-256 05f45c18c71974c5f8b921e66766043e900e127002c3c5565070456813ec2e75. The supplied frozen derived table contains 8,646 chronological observed targets, of which 1,420 in Jan–Feb are warm-up, and 7,226 in Mar–Dec are scored by all methods. Original hourly data not redistributed here; frozen predictions are archived unchanged. Source: Fanaee-T, H. (2013), *Bike Sharing*, UCI ML Repository, DOI [10.24432/C5W894](https://doi.org/10.24432/C5W894). Data and derived predictions retain existing [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) attribution; see [original source attribution](data/ATTRIBUTION.md).

Each target-hour forecast is a convex blend of the same two frozen model forecasts. Weight candidates are 0, .25, .5, .75 and 1 on HGB; the algorithm minimizes past-window MAE, ties toward .5 then the lower weight. Only recorded observations in the 28-calendar-day window strictly before a target enter its choice, and there is no fit on that current target. Hourly counts assumed available immediately after their recorded hour before subsequent origins; actual reporting delay was not measured. Absent observations are not imputed. The study is measured observed rentals, not latent or unmet demand. See [protocol](PROTOCOL.md), hashed before blend outcomes (faead48dcb943a98e69e7c17c3914657d92f00e10bce5b6322c416f20910314a).

This is a retrospective portfolio experiment on an already studied benchmark. No novelty, prospective or academic publication claim, business payoff, or production-readiness claim. The original model training procedure is prior work; this extension verifies blend logic on its frozen output, not the source model fit. No additional dataset, services or model-training compute required.

## Reproduce

Python 3.12.16, Linux x86_64 cloud CPU; standard library only.

```sh
sh run.sh
```

The run writes forecast-level predictions and metrics, verifies source Git blob, independently recomputes all 21,678 scored adaptive choices, audits pooled and fold metrics and all 16 bootstrap endpoints, ensures prefix invariance under current/future-label perturbation, tests exact calendar cutoffs, and repeats the full run to compare byte-for-byte output. No separate license terms are granted for original code.
