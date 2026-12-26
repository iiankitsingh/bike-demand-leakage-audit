# Adaptive prediction intervals under delayed feedback

A reproducible applied forecasting study extending the historical UCI Bike Sharing [chronological interval calibration](../chronological-interval-calibration) and [rolling-origin forecasting](../rolling-origin-extension) studies. The hypothesis was fixed before computing new results: feedback-driven interval thresholds might reduce uneven coverage between working and non-working days and hours without making intervals needlessly wide.

## Main finding

On **7,226 matched observed March–December 2012 hours**, adapting the interval threshold within twelve workday × four-hour groups increased the worst-group coverage of the nominal 90% calendar-plus-lags forecast from **71.09% to 87.76%**, while keeping aggregate coverage near nominal and improving mean interval score by **5.38%** (lower is better).

| HGB, nominal 90%, outcomes released after one hour | Coverage | Worst-group coverage | Mean absolute group coverage error | Mean width | Interval score |
|---|---:|---:|---:|---:|---:|
| Fixed rolling hour-bin | 89.75% | 71.09% | 5.53 pp | 254.52 | 375.87 |
| Global feedback | 89.94% | 72.40% | 5.28 pp | 253.45 | 359.64 |
| Grouped feedback | 90.09% | 87.76% | 1.03 pp | 245.32 | 355.65 |

All policies use the same rolling residual pools; only feedback state differs. The weakest group for all three HGB policies is non-working days from 12:00–15:00 (384 observed hours). Improvement in the weakest group is descriptive, not a postulated future guarantee.

![Coverage by hour and working-day status](results/coverage.svg)

### Delayed feedback and sensitivity

| Point forecast and nominal level | Release delay | Fixed coverage / score | Grouped coverage / score | Fixed → grouped worst-group coverage |
|---|---:|---:|---:|---:|
| HGB 90% | 1h | 89.75% / 375.87 | 90.09% / 355.65 | 71.09% → 87.76% |
| HGB 90% | 24h | 89.23% / 381.18 | 89.95% / 366.30 | 67.97% → 86.98% |
| HGB 95% | 1h | 95.09% / 449.09 | 95.11% / 432.60 | 87.76% → 93.23% |
| HGB 95% | 24h | 94.66% / 457.62 | 94.78% / 456.26 | 85.94% → 90.89% |
| Seasonal mean 90% | 1h | 90.30% / 426.10 | 90.23% / 415.99 | 77.86% → 89.32% |
| Seasonal mean 90% | 24h | 89.84% / 430.61 | 90.13% / 428.51 | 77.86% → 88.80% |
| Seasonal mean 95% | 1h | 95.34% / 502.64 | 95.16% / 488.19 | 89.32% → 94.01% |
| Seasonal mean 95% | 24h | 94.88% / 514.86 | 95.00% / 514.68 | 87.24% → 92.97% |

The delayed setting tests calibration-outcome release only: the frozen point forecasts retain the original lag-feature availability assumptions. Global adaptation has a lower interval score than grouped adaptation for some sensitivity arms (e.g. seasonal mean, nominal 95%, 1 hour). Thus grouped adaptation is not uniformly superior. At HGB 90%/1h, paired grouped-minus-fixed deltas were coverage +0.35 pp, width −9.20 rentals, score −20.21. Descriptive 7-day block-bootstrap 95% intervals were [−0.18,+0.83] pp, [−12.76,−5.86] rentals and [−26.86,−13.84] score; 14-day sensitivity [−0.11,+0.81] pp, [−12.91,−5.09] and [−25.43,−15.47]. These do not establish an aggregate coverage gain with certainty; group-level imbalance is the strongest observed difference.

## Method and reproducibility

- Frozen source: existing 8,646 historical rolling-origin forecasts in this repository (predictions SHA256 and original UCI CSV SHA256 in [PROTOCOL.md](PROTOCOL.md)). The first 1,420 Jan–Feb observations initialize the residual history only. The previous research already evaluated these historical outcomes; this is an exploratory retrospective study, not independent confirmatory evidence.
- Each interval uses a trailing 28-day pool of absolute errors conditioned on four-hour bin. Outcomes are available only after the specified one-hour or 24-hour delay. The finite-sample order statistic is constrained to the observed pool. Adaptive variants use fixed gain 0.01, updating the nominal tail probability by target-minus-miss once the corresponding observation is released, clipped to [0.01,0.30]. The grouped update uses separate states for the 12 calendar-defined groups. No new fit, tuning, or outcome-derived feature is introduced.
- Coverage uses inclusive bounds; interval score penalizes misses as well as width in rental units. Group absolute error averages the twelve absolute deviations from nominal coverage with equal group weight. Paired block resampling retains shared observation rows; blocks are within folds. The interval endpoints use empirical nearest order statistics. No exchangeability, theoretical conformal guarantee, method novelty, deployment promise, or causal claim is made.
- Data: Hadi Fanaee-T (2013), *Bike Sharing*, UCI Machine Learning Repository, [DOI 10.24432/C5W894](https://doi.org/10.24432/C5W894), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0); [original attribution](../data/ATTRIBUTION.md). Source and earlier work unchanged; no new licensing grant for original code.

Run from this folder using Python 3.12, standard library only:

```sh
sha256sum -c FROZEN.sha256
python -m unittest -v
python study.py --source .. --out fresh-results
python audit.py --source .. --out fresh-results
python figure.py fresh-results/summary.csv fresh-results/coverage.svg
```

The experiment generates 24 policy/model/level/delay arms × 7,226 observations = **173,424 interval records**, 432 aggregate rows and six bootstrap interval rows. Five tests passed; a separate auditor checked every interval, feedback release, rank, state, bound and score against the frozen observations plus all aggregate rows. Two full runs reproduced result files byte for byte. The generated chart visualizes the recorded results only. Original research project prepared with automated development assistance.
