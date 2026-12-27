# Bike demand forecasting: when a seasonal baseline beats machine learning

## A time-aware evaluation and target leakage audit

Original applied-data-science portfolio study for Ankit Singh, prepared with automated development assistance. It compares small forecasting models and baselines on actual historical public data. This is a reproducible engineering experiment, not a claim of academic novelty, causal inference, production readiness or a published paper.

### The question

Can a modest tree-based estimator improve on a simple seasonal forecast of hourly bike rentals when future target information is prohibited? What happens to apparent accuracy if a predictor accidentally includes components of the outcome?

A useful forecast must be evaluated in time order. Its quality is relative to a legitimate baseline and to the information actually available at prediction time. An almost perfect metric is not convincing if the answer is already in the features.

### Data and provenance

The source is Hadi Fanaee-T (2013), *Bike Sharing*, UCI Machine Learning Repository, DOI [10.24432/C5W894](https://doi.org/10.24432/C5W894), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [official dataset page](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset) describes Capital Bikeshare hourly and daily demand in Washington, DC, 2011–2012. The original hourly CSV is included unmodified. Full source and license details are in [data/ATTRIBUTION.md](data/ATTRIBUTION.md).

The download and original hourly CSV were checked using SHA-256. The actual CSV has 17,379 rows (also stated in the source archive's readme; the catalog listing shows 17,389). There are 17,544 wall-clock hours in the recorded interval and **165 absent hourly timestamps**, despite zero missing cells. Missing rows are not interpreted as zero rentals. Dates and hours are used as recorded (timezone-unaware wall-clock labels); no timezone conversion or DST reconstruction is attempted. The hourly aggregate does not contain individual rider data.

Every one of the 17,379 rows satisfies the identity:

```text
cnt = casual + registered
```

The target is observed rentals, a proxy for demand; unconstrained demand, availability and unmet rental requests are not measured.

### Evaluation design

Forecast origin is immediately before the target hour. For a rolling one-hour prediction, previously observed rental counts are assumed available at their recorded hours, with no reporting delay. This is not a fixed-origin, multi-step forecast. In the test period, historical counts from earlier test hours may be used at later origins, but no target-hour or future counts enter valid features.

Three chronological splits were predefined:

| Period | Observed rows | Common eligible rows |
| --- | ---: | ---: |
| Training: Jan 2011–Aug 2012 | 14,491 | 14,129 |
| Validation: Sep–Oct 2012 | 1,428 | 1,404 |
| Final holdout: Nov–Dec 2012 | 1,460 | 1,417 |

The seasonal lags look up observations exactly 24 and 168 hours earlier by actual timestamp, not row offset. An observed target row is eligible only when both historical lags exist. No interpolation, forward-filling, zero-filling, or random split is used. All methods are scored on identical rows per split; the holdout coverage is 1,417/1,460 observed rows (97.05%), or 1,417/1,464 expected wall-clock hours. Missing-hour forecasting is outside this study.

The gradient boosting regressor uses a fixed configuration: 150 iterations, 31 max leaves, learning rate 0.08, L2 regularization 1.0, minimum leaf size 20, random state 42 and early stopping disabled. The training stage is evaluated on validation only; the final model is refit on 15,533 common training-plus-validation rows, then evaluated on untouched holdout outcomes. Hyperparameters were fixed in advance, no test-set tuning; no general claim of optimal parameters. The post-hoc table compares all predefined algorithms rather than declaring a preselected test winner.

| Method | Available information at forecast origin |
| --- | --- |
| 24-hour seasonal naïve | Recorded count exactly 24 hours ago |
| 168-hour seasonal naïve | Recorded count exactly seven days ago |
| Seasonal mean | Average of the two lagged counts |
| Calendar HGB | Derived hour, weekday, month, year, known holiday and working-day flags, cyclical hour encoding |
| Calendar + lags HGB | Calendar plus those two historical counts |
| Observed-weather oracle | Calendar, historical counts, actual target-hour weather |
| Leaky linear control | Target-hour casual and registered rental counts |

The first five are eligible for the stated rolling prediction assumption. The weather model is a retrospective oracle-like scenario, **not** an operational forecast, since target-hour weather observations are unavailable at forecast origin. No archived forecast weather is present. The deliberately contaminated linear regression is an **invalid** model, included only as an explanatory negative control. The test suite forbids target count, record index and target components in normal model feature lists. Valid models are clipped to nonnegative predictions.

### Executed results

MAE is mean absolute error; RMSE is root mean squared error. Both are in hourly rentals (lower is better). All cases use the identical evaluation subset; metrics are calculated on unrounded predictions.

| Method | Validation MAE | Validation RMSE | Holdout MAE | Holdout RMSE |
| --- | ---: | ---: | ---: | ---: |
| Seasonal 24h | 94.38 | 153.91 | 64.14 | 107.24 |
| Seasonal 168h | 62.42 | 109.30 | 72.54 | 118.51 |
| Seasonal mean | 67.45 | 109.29 | **56.30** | **88.10** |
| Calendar HGB | **52.68** | **81.47** | 93.16 | 147.61 |
| Calendar + lags HGB | 58.28 | 91.93 | 57.45 | 94.22 |
| Observed-weather oracle (ineligible) | 43.15 | 66.06 | 42.25 | 67.53 |
| Leaky linear control (invalid) | ≈0 | ≈0 | ≈0 | ≈0 |

**Finding 1: a simple baseline is a serious competitor.** Calendar-only HGB was the strongest eligible validation method, but on the final holdout its MAE was 93.16 and the seasonal mean achieved 56.30. Calendar plus historical lags came much closer (57.45 MAE, 94.22 RMSE) yet still did not beat the naïve combination. This is an important negative result: the tested gradient boosting strategy offered no overall holdout advantage on these metrics.

The monthly data show the relative ranking changes within holdout: calendar plus lags was slightly stronger than the seasonal mean in November (56.74 vs 61.16 MAE, n=679), whereas the mean was better in December (51.83 vs 58.10, n=738). Calendar-only HGB overpredicted on average by 85.08 rentals across the holdout. These are descriptive errors, not statistically significant claims about model ranking or explanations for the change.

**Finding 2: the seemingly perfect model is a data leak.** The deliberately invalid linear model learned coefficients approximately 1 and 1 for the contemporaneous customer-group counts, so its holdout MAE was about 1.55×10⁻¹³ and its RMSE about 2.01×10⁻¹³ (floating-point roundoff). We know why: both features are components of the answer measured after the outcome. This is not evidence of useful forecast accuracy. It is a concrete demonstration that a chronological train/test split alone cannot protect against target-derived feature leakage.

Actual target-hour weather reduced retrospective error (42.25 MAE), but that cannot be interpreted as the benefit of available weather forecasts in production. A real decision system would need archived forecasts or prospective evaluation, reporting delay analysis, and monitoring.

### Reproduce

Tested locally on Apple M1 (arm64, 8 GB RAM), Python 3.12.15, Darwin 27.2.0, NumPy 2.2.6, pandas 2.2.3, SciPy 1.15.3, scikit-learn 1.6.1. Exact dependencies are locked in `requirements.lock`. These are pinned compatible versions, not a claim of latest releases. The code and the original attributed hourly data run offline after dependency installation; it does not require external models or paid compute.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.lock
sh run.sh
```

For an independent source check, `python fetch_data.py` downloads only the original UCI archive and verifies both archive and CSV hashes before writing `data/hour.csv`. This fetch is optional because the CC BY 4.0 source CSV is bundled unchanged. A changed source archive is rejected instead of silently accepted. On Windows use equivalent activation and thread-limit environment syntax; the exact run was verified on the stated Mac configuration only.

`run.sh` caps common numerical thread pools at one, runs `study.py`, and executes the test suite. The tests establish source identity, model feature exclusions, split order, exact timestamp lag calculations with missing hours, prefix invariance to a perturbed future outcome, baseline agreement, metric correctness and deterministic held-out predictions. Tests also recompute metrics from saved predictions. Metrics and predictions regenerate in `results/`; CSV writing uses 12 significant digits while source metric JSON retains full precision. No performance or latency benchmarks are claimed.

For a **read-only, standard-library check of the original fixed-split saved report**, run `python3 verify_saved_results.py` from this checkout (no model fitting or optional ML dependencies). It independently reconstructs the exact source missing-hour list, split and common-lag coverage, verifies all timestamp targets and seasonal baselines, and recomputes all validation, pooled-holdout and both monthly metrics from the saved prediction CSVs. This also detects omitted monthly/coverage metadata that the original artifact test does not inspect. Exit 0 confirms saved-report consistency only, not fitted-model reproducibility; no data or results are rewritten. `--source` and `--out` can point at separate copies of the same pinned original source and original-format tables. Published CSV rounding is respected (12 significant digits; comparison tolerance 1e-10 relative / 1e-8 absolute); the two informational controls remain excluded from the deployable-method list. The separate extension reports are not checked by this tool.

### Evidence and limitations

- `results/metrics.json` has exact version metadata, row counts, source hashes, fixed parameters, full metric tables, month-level results, absent timestamp labels and fitted leak-control coefficients.
- `results/validation_predictions.csv` and `results/holdout_predictions.csv` contain timestamp-level actual rental counts and every model's predictions.
- `test_study.py` contains regression tests; `study.py` contains the complete calculation.
- The dataset is two historical years from one bike system. There is only one predefined validation period and one final two-month holdout. This study does not estimate uncertainty or statistical significance, compare all model families, test multiple years or locations, model unmet demand, build a future weather prediction service, or forecast multiple hours ahead. It does not establish causal effects or business ROI.
- The next rigorous experiment would use multiple rolling-origin evaluation windows, archived weather forecasts, tune models using training/validation windows only, and retain a final independent temporal test. Better demand models should outperform a strong simple baseline under the same information constraints before complexity is justified.

### Follow-up: asymmetric quantile prediction

[Signed-residual quantile decisions](asymmetric-demand-quantiles/README.md): 173,424 matched one-sided predictions under pinball loss, independently audited.

### Follow-up: adaptive interval feedback

[Adaptive prediction intervals under delayed feedback](adaptive-interval-feedback/README.md) tests 173,424 interval records over 7,226 observed hours. At nominal 90% with one-hour label release, group adaptation improved worst-group coverage from 71.09% to 87.76% and reduced interval score by 5.38%. Historical, exploratory; no guarantee.

### Follow-up: advance planning horizons

[24-, 48-, and 168-hour advance-planning audit](advance-planning-horizon-audit/README.md) compares 18 matched rule/horizon series on 8,389 historical target hours. Weekly means achieved MAE 54.77, 54.77 and 56.85 rentals respectively; paired block intervals do not establish a difference between 168h and 24h. Five independent tests passed and a Mac replay reproduced predictions and metrics exactly apart from interpreter metadata. Historical, exploratory, not a prospective deployment result.

### Follow-up: geographic replication in Seoul

[Seoul forecast replication](seoul-cross-city-forecast-replication/README.md) uses a different public city/year dataset (8,760 hours, 5,856 scored). The equal blend improved historical MAE versus seasonal and expanding HGB (325.40 versus 337.27 and 355.65). Five tests and a full Apple Silicon replay passed; all numerical result files reproduced byte-for-byte. The models are trained locally with fixed settings rather than transferring fitted models between cities. Prepared with automated development assistance; historical only.

### Cross-domain companion: whole-day interval coverage

[Beijing PM2.5 path interval audit](beijing-pm25-path-intervals/README.md) evaluates 3,216 complete historical station-days (77,184 hours) with all 24 forecast intervals fixed at midnight. Hourly pooled 90% calibration covered 90.09% of hours but 70.09% of whole days; day-max calibration covered 89.61% of whole days with wider intervals. Seven tests and a complete Mac replay matched exact counts and artifacts. Historical complete-case evaluation only, not a health or forecasting-deployment recommendation. Raw source is separately downloaded under its original CC BY 4.0 terms.

### Follow-up: equal-hour/day weighting and signed-error aggregation

[Day/hour weighting audit](day-hour-weighting-audit/README.md) uses the original 2,821 eligible archived predictions and five fixed methods. All-common hourly ranks remain unchanged with equal-day weights, but the holdout calendar+lags versus seasonal-mean gap narrows; signed daily error aggregation changes rankings through cancellation and is expressly not a day-ahead forecast. Six tests, independent exact timestamp/decimal audit and byte-identical replay; aggregate coverage and metrics only.

### Follow-up: daily-total versus hourly accuracy

[Common-origin daily planning audit](daily-total-planning-audit/README.md) compares 1,048 forecast-day records (25,152 hourly predictions) on 262 complete matched days. Changing from hourly to daily-total loss reverses the strict winner on 93 days at 24h lead and 81 days at 168h lead; six tests and independent exact audit. Historical complete-case comparison only.
