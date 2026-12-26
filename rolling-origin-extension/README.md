# Does scheduled retraining beat seasonal bike-demand forecasts?

**Retrospective rolling-origin extension of the Bike Demand Leakage Audit**

This reproducible portfolio research experiment extends the original [study](https://github.com/iiankitsingh/bike-demand-leakage-audit/tree/80b93da771b9a1901f6a7aa8f123ea20a3905bbf) without modifying its original data, code or results. It was prepared for Ankit Singh with automated development assistance. This is an empirical engineering study, not a claim of academic novelty, causal inference, production readiness, or a peer-reviewed publication.

## Main result

Across six two-month forecast windows in 2012 (8,646 matched observed hours), scheduled expanding-window retraining reduced the tested calendar-plus-lags model's pooled MAE from **70.49** to **55.87** rentals compared with freezing its model at 2011 year-end. The refitted model performed somewhat better than the simple seasonal mean baseline overall (58.06 MAE), but **not consistently**: it won four of six folds, and its paired 7-day and 14-day block-bootstrap MAE intervals both crossed zero. A seasonal mean is therefore still a serious benchmark, not an obsolete model.

## Design and data

The fixed [protocol](PROTOCOL.md) was written and hashed before extension outcomes were computed. Protocol SHA-256: `1b48d9d723c3e7be0d040842007f6a305428427d728822b23b16d9e9c207bc29`. The original study had already inspected September–December 2012, so this is **retrospective**, not preregistered independent confirmatory evaluation. The protocol fixes methods, folds and uncertainty contrasts without tuning to the extension's results.

- Source: Hadi Fanaee-T (2013), *Bike Sharing*, UCI Machine Learning Repository, [DOI 10.24432/C5W894](https://doi.org/10.24432/C5W894), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0). Reuse the repository's unchanged `../data/hour.csv`; see [attribution](../data/ATTRIBUTION.md). Original data SHA-256: `e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f`.
- Source contains 17,379 observed rows among 17,544 wall-clock timestamps (165 absent); in calendar 2012, 8,734 observed hours among 8,784 expected (50 absent). Another 88 observed hours did not have both exact required lags, leaving 8,646 paired targets (98.99% of observed, 98.43% of expected).
- Frozen settings: original calendar and lag features, original HGB parameters, no hyperparameter search. The calendar features are hour, weekday, month, year, holiday, working-day and cyclical hour encodings. Lags are actual rental counts 24 and 168 hours before the target wall-clock timestamp. The calendar and lagged models never consume contemporaneous weather, count, casual or registered rentals as features.
- Expanding models are fit only at each two-month boundary using all eligible, strictly earlier observations; no fitting happens within a fold. Frozen models fit once at the beginning of 2012. All methods with lag inputs may use previously observed earlier counts within a fold, under an explicit assumption of zero reporting delay.
- Predictions are rolling one-hour predictions, not multi-step predictions from a fixed origin. Missing rows are not zero-filled or interpolated. Timestamps remain as recorded, without DST reconstruction.
- Target is hourly observed rentals, not latent demand or unmet requests.

## Coverage and fold results

MAE/RMSE in hourly rentals (lower is better). All methods use the same row subset. Counts come from independently reconstructed wall-clock dictionary lookups.

| Fold | Expected / observed / scored hours | Expanding fit rows | Seasonal mean MAE / RMSE | Calendar+lags expanding MAE / RMSE | Calendar+lags frozen MAE / RMSE | Expanding minus seasonal MAE |
|---|---:|---:|---:|---:|---:|---:|
| Jan–Feb | 1440 / 1433 / 1420 | 8,304 | 44.50 / 72.30 | 44.31 / 69.45 | 44.31 / 69.45 | -0.19 |
| Mar–Apr | 1464 / 1461 / 1453 | 9,724 | 63.42 / 107.20 | 73.43 / 116.13 | 71.06 / 109.51 | +10.01 |
| May–Jun | 1464 / 1464 / 1464 | 11,177 | 59.56 / 96.27 | 53.96 / 86.32 | 70.96 / 106.14 | -5.59 |
| Jul–Aug | 1488 / 1488 / 1488 | 12,641 | 57.12 / 91.84 | 47.88 / 74.76 | 79.10 / 118.20 | -9.25 |
| Sep–Oct | 1464 / 1428 / 1404 | 14,129 | 67.45 / 109.29 | 58.28 / 91.93 | 100.53 / 151.97 | -9.17 |
| Nov–Dec | 1464 / 1460 / 1417 | 15,533 | 56.30 / 88.10 | 57.45 / 94.22 | 56.83 / 86.60 | +1.15 |

Pooled metrics (not a simple mean of fold RMSE):

| Predefined method | MAE | RMSE | Mean error (forecast minus observed) |
|---|---:|---:|---:|
| Seasonal 24-hour | 76.67 | 128.30 | -0.15 |
| Seasonal 168-hour | 60.37 | 103.20 | -0.66 |
| Seasonal mean | 58.06 | 94.99 | -0.41 |
| Calendar HGB expanding | 68.44 | 107.80 | -20.22 |
| Calendar + lags HGB expanding | **55.87** | **90.05** | -14.67 |
| Calendar HGB frozen | 102.12 | 143.84 | -93.18 |
| Calendar + lags HGB frozen | 70.49 | 109.99 | -46.10 |

The expanding calendar-plus-lags model's pooled MAE reduction relative to the seasonal mean was 3.77%; pooled RMSE reduction was 5.20%. The refitted model's pooled MAE was 20.73% lower than the frozen counterpart. Calendar-only expanding performed worse overall than either seasonal-mean or expanding calendar-plus-lags models. The previously published September–October and November–December method scores reproduce to the original reported precision. Note that November–December refitting did not outperform freezing (57.45 vs 56.83 MAE), and the seasonal mean had lower MAE than both; frozen RMSE (86.60) was slightly better than seasonal mean there (88.10).

## Paired temporal uncertainty

Percentile bootstrap intervals, 4,000 replicates per block length, within-fold resampling of nonoverlapping calendar blocks. Blocks include the partial final block, preserve matched rows, and maintain local serial dependence; pooled metrics use resampled row counts. The reported contrasts are model-minus-reference errors, so negative denotes lower error.

| Fixed contrast | Point difference | 7-day block 95% interval | 14-day block 95% interval |
|---|---:|---:|---:|
| Expanding calendar+lags – seasonal mean: MAE | -2.19 | [-5.21, +0.97] | [-5.18, +0.57] |
| Expanding calendar+lags – seasonal mean: RMSE | -4.94 | [-10.28, +0.49] | [-9.80, -0.53] |
| Expanding calendar+lags – frozen calendar+lags: MAE | -14.61 | [-18.16, -10.63] | [-18.40, -10.83] |
| Expanding calendar+lags – frozen calendar+lags: RMSE | -19.94 | [-25.61, -13.73] | [-26.14, -13.94] |

There were 54 seven-day blocks (9 per fold) and 30 fourteen-day blocks (5 per fold). The two MAE sensitivity intervals for the primary contrast cross zero, while the two RMSE intervals differ as to whether zero is included. These are **conditional descriptive uncertainty summaries**, not definitive hypothesis tests. They omit training-set variability, unmodeled long-range dependence, changing conditions, and out-of-site variability. Partial incomplete blocks, fold-boundary effects, small numbers of long blocks and a single historical year limit generalization. The secondary contrast's consistently negative intervals are supportive evidence of refitting in this specific historical evaluation, not a guaranteed gain in future operations.

## Reproduction and verification

Tested on Linux x86_64 cloud CPU, Python 3.12.16, NumPy 2.2.6, pandas 2.2.3, SciPy 1.15.3, scikit-learn 1.6.1; same package pins as the original `../requirements.lock`. Run from this folder after installing that file in a virtual environment:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r ../requirements.lock
sh run.sh
```

The study requires no external data download (uses original attributed file), services, models, credentials or paid compute. Numerical thread pools are capped at one. `results/metrics.json` contains full precision per-fold and pooled statistics and bootstrap data; `results/predictions.csv` contains exact timestamp-paired predictions saved with 17 significant digits; `results/audit.json` records independent verification. A standard-library datetime/dictionary oracle audited all 8,646 rows, reconstructed coverage and expanding training boundaries, verified baseline predictions, recalculated all reported fold and pooled metrics with `math.fsum`, and independently reconstructed 16 bootstrap percentile endpoints using the fixed random draws. Seven unit tests passed; full second run regenerated byte-identical metrics/predictions using the stated environment. See [SHA256SUMS](SHA256SUMS) for artifact hashes.

The source dataset and derived prediction tables retain the existing CC BY 4.0 attribution. No new license terms are granted for this extension's original code.
