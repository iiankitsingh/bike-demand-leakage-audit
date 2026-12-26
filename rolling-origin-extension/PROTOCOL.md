# Fixed retrospective protocol (written before computing extension results)

## Question
Does a fixed expanding-window gradient boosting configuration consistently beat a simple two-lag seasonal mean across six non-overlapping 2012 windows? Is scheduled two-month refitting more useful than a model frozen at the end of 2011? No claims of novelty, production readiness, causal effects, or out-of-site generalization.

## Fixed source and timestamp convention
Use the existing repository's unchanged UCI hour.csv (Hadi Fanaee-T, 2013, DOI 10.24432/C5W894; CC BY 4.0; see ../data/ATTRIBUTION.md), SHA256 e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f, pinned original study commit 80b93da771b9a1901f6a7aa8f123ea20a3905bbf. Calendar timestamps are timezone-unaware original wall-clock dates/hours. No DST reconstruction, missing-hour interpolation, zero-fill or row-offset lags. Only observed rows with both exact past 24-hour and 168-hour counts are eligible, even for calendar-only forecasts; identical targets for every method.

## Fixed folds and methods
Train warm-up data Jan-Dec 2011. Evaluation folds (start inclusive, end exclusive):
1. 2012-01-01 to 2012-03-01
2. 2012-03-01 to 2012-05-01
3. 2012-05-01 to 2012-07-01
4. 2012-07-01 to 2012-09-01
5. 2012-09-01 to 2012-11-01
6. 2012-11-01 to 2013-01-01

At each fold start fit calendar HGB and calendar+lags HGB on ALL eligible prior observations, strictly before fold start. No fitting during the fold. For frozen controls, train once before Jan 1 2012 and never refit. At every target hour, both expanding and frozen HGB with lags and seasonal baselines receive earlier observed counts immediately, including earlier fold observations; no target-hour actuals or current weather. This is rolling one-hour prediction with assumed instant count availability and scheduled batch refits, not online fitting or fixed-origin multi-step forecasting. Use original study calendar features and fixed HGB parameters: 150 iterations, 31 max leaves, LR .08, L2 1, min leaf 20, random state 42, early stopping off. Clip model predictions nonnegative. Baselines: exact lag24, lag168, their arithmetic mean. Calendar features: hour, weekday0, month, year, holiday, workingday, sin/cos hour. No other features or tuning, no model selection from outcomes. Weather and contemporaneous target components explicitly prohibited.

Prior study already reported Sep-Oct and Nov-Dec 2012 outcomes under a related design. All six folds are retrospective; none is claimed to be an untouched confirmatory test. The protocol prevents tuning to *this extension's* fold results, not prior knowledge. The warm-up interval excludes 2012 and refit comparisons use the same data as each origin permits.

## Metrics and uncertainty
Report n, MAE, RMSE, mean error and fold coverage (expected wall-clock, observed, common, missing either lag), per fold and pooled over paired target hours. Primary contrast: calendar+lags HGB expanding vs seasonal mean; report paired model-minus-baseline MAE and RMSE differences by fold and pooled. Secondary: frozen vs expanding calendar+lags HGB; other methods descriptive.

Seven-day nonoverlapping wall-clock blocks anchored at each fold's start (last incomplete block retained) and 14-day sensitivity blocks. Within each fold resample its blocks with replacement, same number sampled as original, retain paired rows and sum absolute/squared errors and n, then calculate pooled model-minus-baseline (or expanding-minus-frozen) MAE/RMSE from sums. 4000 replicates per block length, RNG seeds 20261226 + block days. Percentile 2.5/97.5 endpoints are descriptive conditional uncertainty intervals, not tests of model superiority; serial/seasonal dependencies beyond block size, unequal partial blocks, nonindependent expanding training sets and one historical site/year are limitations. No iid hour bootstrap or treating folds as independent repetitions.

## Validation and reproducibility
Use original pinned dependencies where available, one numerical thread, exact input SHA, independent standard-library dictionary timestamp lookup and reference seasonal oracle, test strict train cutoff, forbidden features and future perturbation, verify output rows and metric rebuild with separate implementation, deterministic second full run and SHA checks. CSV predictions preserve full float round-trip precision. Code/results go in only a new folder; original files untouched. No new license grants.
