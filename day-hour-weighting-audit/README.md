# Hourly versus daily weighting of fixed historical bike prediction errors

The original [bike-demand audit](../README.md) compares pooled hourly errors on chronological validation and holdout data. This retrospective extension asks whether a different finite evaluation weighting (equal recorded days rather than equal eligible observed hours) changes method ranking, and how aggregating signed hourly errors obscures hourly absolute misses by cancellation. It uses the exact original saved predictions, not retrained or new predictions. Original hourly predictions were rolling one-hour predictions with access to earlier same-day observations when lags were available. Summing these errors is therefore **not a day-ahead forecast** or evidence about one.

## Coverage and two different error estimands

Only original observed rows with both exact 24-hour and 168-hour recorded lags enter every method. The periods each have 61 expected wall-clock days, with no DST reconstruction, interpolation or treating absent labels as zero rentals. A complete-common day has all 24 eligible recorded hours; a partial-common day has 1–23; a day with none is excluded from scores and still counted in coverage. Some incomplete common days have all source target labels observed, but absent historical lag values. Both mechanisms are distinguished.

| Original split | Observed hours | Common eligible hours | Complete observed days | Complete common days | Partial common days | Zero common days |
|---|---:|---:|---:|---:|---:|---:|
| Validation | 1,428 | 1,404 | 59 | 58 | 2 | 1 |
| Holdout | 1,460 | 1,417 | 57 | 49 | 12 | 0 |

For signed saved hourly residual `e=prediction−actual`, day d has `n_d` common hours, `a_d=sum |e|`, and `s_d=sum e`. Hour-micro MAE is `sum a_d/sum n_d`; equal-day hourly MAE averages `a_d/n_d` equally over scored days. A separate equal-day normalized signed aggregation is the average of `|s_d|/n_d`. Opposite signed hourly errors can cancel in the latter, so it addresses a different retrospective arithmetic summary, not better hourly accuracy. On complete-common days only, we also report the mean absolute daily signed sum `|s_d|` (rentals/day). On partial or mixed-coverage cohorts we do not interpret sums as full-day totals. The pooled cancellation fraction is `1−sum |s_d|/sum a_d`; we also compute the equal-day normalized analogue. Zero denominator means undefined, not perfect cancellation.

## Results (all common-hours/day cohorts)

All five eligible original methods, both fixed original evaluation splits. The observed-weather oracle and deliberately leaky control remain excluded. Errors in rentals per common hour; signed aggregation is a normalized retrospective sum, not a new prediction. Lower is better within each fixed metric.

| Split | Method | Hour-micro MAE | Equal-day MAE | Equal-day normalized signed aggregation | Pooled cancellation |
|---|---|---:|---:|---:|---:|
| Validation | 24h seasonal | 94.38 | 95.54 | 42.79 | 57% |
| Validation | 168h weekly | 62.42 | 62.17 | 40.84 | 35% |
| Validation | Seasonal mean | 67.45 | 67.01 | 35.22 | 48% |
| Validation | Calendar HGB | 52.68 | 52.11 | 41.56 | 21% |
| Validation | Calendar + lags HGB | 58.28 | 57.29 | 39.86 | 31% |
| Holdout | 24h seasonal | 64.14 | 63.93 | 34.12 | 48% |
| Holdout | 168h weekly | 72.54 | 72.95 | 59.44 | 19% |
| Holdout | Seasonal mean | 56.30 | 56.65 | 39.34 | 32% |
| Holdout | Calendar HGB | 93.16 | 92.10 | 88.11 | 4% |
| Holdout | Calendar + lags HGB | 57.45 | 56.91 | 44.31 | 22% |

The all-common hourly micro and macro rankings are **unchanged** in both periods; equal-day weighting is not a new winner. The matched holdout calendar+lag minus seasonal-mean hourly MAE difference nevertheless shrinks from +1.147 rentals under equal hours to +0.266 under equal days, and +0.115 on the 49 complete-common days (all days then contain exactly 24 hours). This is a difference in the weighting/population being summarized, not proof of superiority, a reason to choose a model, or evidence of causal influence of missingness.

Retrospective signed aggregation changes the question and the rankings. For validation, calendar-only HGB has the best hourly MAE, but seasonal mean has the lowest all-common normalized absolute signed aggregation (35.22 versus 41.56). For holdout, seasonal mean has lowest hourly MAE, but 24-hour seasonal has lowest all-common normalized signed aggregation (34.12 versus 39.34). This does not make 24-hour seasonal a better hourly model or day-ahead estimator: cancellation can hide large opposite-direction errors. On complete holdout days the seasonal mean has lowest normalized signed aggregation as well; the cohort restriction and weighting are both material. The complete-day and partial-day strata are all reported. Partial validation comprises only **2 days/12 hours** and partial holdout **12 days/241 hours**; these tiny and selected strata do not support comparative generalization.

All original predictions are retained unchanged, all cohorts matched across methods, and ranks use strict fewer-than comparisons on exact rational metrics, ties share the best rank. This descriptive finite archive uses dependent historical observations from one system and two short periods: no independent-trial intervals, tests, operational claims, causal inference, live usefulness, business ROI or extrapolation. Recorded rentals are not unconstrained demand, availability or unmet requests.

## Reproduce and verify

The existing original data source is Hadi Fanaee-T (2013), *Bike Sharing*, [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset), DOI [10.24432/C5W894](https://doi.org/10.24432/C5W894), CC BY 4.0; see [parent attribution](../data/ATTRIBUTION.md). This analysis requires the exact original four referenced data/prediction/metrics hashes (see [fixed protocol](PROTOCOL.md)). Archived CSVs use 12 significant digits; we treat their decimal strings exactly, not model internals. No new datasets, fitting or guesses for excluded hours. No new source rights or original source records are included in this extension.

From this extension directory in the parent checkout preserving baseline `becfb3eca52e5e37d6e67a3d4d780542ae5de922`:

```sh
python3 -m unittest -v
python3 study.py --out fresh-results
python3 audit.py --out fresh-results
diff -qr results fresh-results
```

Standard-library Python 3, tested Linux Python 3.12.16. Independent audit uses separately reconstructed integer ordinal-hour keys and exact Decimal/Fraction arithmetic with direct inverse-day-size row weighting instead of original grouped mean calculation. It verifies all 17,379 original observed rows and 165 absent wall-clock labels, 2,821 original common timestamps and targets, 8,463 seasonal baseline values, 30 aggregate metric/rank rows and ten original eligible-method pooled MAEs at original saved-CSV tolerance. Six mathematical controls passed; two complete runs produced byte-identical aggregate files. The parent original frozen records and results remain unchanged.

Only [aggregate metrics](results/metrics.csv) (30 exact rational rows across all-common, complete-common and partial-common cohorts) and [coverage totals/fingerprints](results/coverage.json) are distributed. The extension does not emit timestamp-level or individual day rows, raw rental values or new predictions. Original code/source terms unchanged, no new license grant. Prepared with automated development assistance; no peer review, new forecasting model or external endorsement claimed.
