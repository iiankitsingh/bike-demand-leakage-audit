# Calibrating uncertainty for hourly bike demand without looking ahead

**Retrospective chronological prediction-interval research** extending the earlier [rolling-origin forecast study](https://github.com/iiankitsingh/bike-demand-leakage-audit/tree/main/rolling-origin-extension). Good point forecasts are not enough for operational decisions: a capacity planner also needs a range of plausible demand. This study reuses exactly the published point forecasts and compares four residual-calibration policies using only historically available outcomes.

## Main finding

On the same 7,226 observed March–December 2012 forecast hours, the expanding-window calendar-plus-lags HGB model's 90% intervals improved from **84.00% actual coverage with a fixed Jan–Feb calibration to 89.75% with a trailing 28-day, four-hour-bin calibration**. Mean interval score fell from 472.57 to 375.87 rentals (20.46% improvement); mean width increased from 200.78 to 254.52 rentals. The hour-conditioned rolling policy also had better interval score and narrower mean width than the global rolling policy, with little measurable difference in pooled coverage. The result is a calibrated historical trade-off, not a guaranteed future accuracy level.

| HGB, nominal 90% | Observed coverage | Mean width | Mean interval score | Below / above misses |
|---|---:|---:|---:|---:|
| Fixed Jan–Feb | 84.00% | 200.78 | 472.57 | 431 / 725 |
| Expanding residuals | 88.56% | 247.76 | 447.55 | 310 / 517 |
| Rolling 28 days | 89.43% | 268.09 | 432.22 | 302 / 462 |
| Rolling 28 days × hour bin | **89.75%** | 254.52 | **375.87** | 329 / 412 |

Coverage is the fraction of counts lying within inclusive bounds. Interval score is width plus 2/alpha times the distance of any observation outside the bounds; lower is better and it penalizes both uninformatively wide ranges and missed observations. Width and score are in rental-count units.

![Coverage and interval-score evidence](results/interval-calibration.svg)

## Coverage is not uniform across time

The fixed January–February HGB calibration covered just 701/1,212 (57.84%) in the 16:00–19:00 bin, while covering 99.58% in the 00:00–03:00 bin. Time-of-day conditioning improved evening coverage to 89.03%, but required much wider ranges (mean evening width 469.70 versus 222.70 rentals). Midnight coverage fell to 90.10%, with a narrower range (64.54 versus 150.21 rentals). In aggregate, rolling conditioned intervals are near the nominal 90%, but non-working days remained undercovered (84.26%, compared with 92.31% on working days). Across the five historical folds the conditioned HGB coverage ranged 87.20–92.21%. Thus aggregate closeness to nominal does not imply conditional coverage, and averaging over working-day status hides a practical weakness.

### Second nominal level and alternative point forecast

| Point forecast | Nominal | Fixed coverage / score | Rolling hour-bin coverage / score |
|---|---:|---:|---:|
| HGB expanding | 90% | 84.00% / 472.57 | 89.75% / 375.87 |
| HGB expanding | 95% | 89.21% / 627.36 | 95.09% / 449.09 |
| Seasonal mean 24/168h | 90% | 83.63% / 498.27 | 90.30% / 426.10 |
| Seasonal mean 24/168h | 95% | 89.93% / 640.61 | 95.34% / 502.64 |

The seasonal point forecast remains a serious baseline: its conditioned intervals achieved slightly higher aggregate coverage, though their mean widths and interval scores were larger in this retrospective comparison. For HGB 90%, a 24-hour **calibration-outcome release** sensitivity achieved 89.23% coverage and 381.18 score with rolling hour-bin versus 83.64% coverage and 474.97 score fixed; we did not recompute point forecasts with delayed features and make no claim about a delayed-feature deployment.

### Paired descriptive uncertainty

Compare HGB 90% rolling-hour-bin minus fixed (negative score means better). The primary paired score difference was −96.71, with 7-day block 95% interval [−122.12, −72.66] and 14-day [−123.97, −69.93]. Coverage increased 5.74 percentage points (7-day [4.49, 7.01], 14-day [4.40, 7.00]); mean width grew 53.74 rentals (7-day [45.81, 61.58], 14-day [42.57, 63.88]). Relative to global rolling, hour-bin intervals reduced score by 56.36 and width by 13.57; the coverage increase was just 0.32 pp, and both block-bootstrap intervals crossed zero. All three predefined paired contrasts, three metrics and both block lengths are in `results/bootstrap.csv` (18 rows). These are descriptive conditional uncertainty summaries, not causal claims, independent hypothesis tests or guarantees. There are 45 seven-day blocks and 25 fourteen-day blocks; they resample matching observed rows within each historical fold and omit model-fitting variability, longer-range dependence and other years/sites.

## Source and method

- Previous frozen point forecast source: [rolling-origin study at pinned revision](https://github.com/iiankitsingh/bike-demand-leakage-audit/tree/3043ffdb432647883bc4044dd777067ffd0489e5/rolling-origin-extension), 8,646 matched hourly predictions. Jan–Feb (1,420) serves as initial calibration; remaining five folds (7,226) comprise evaluation. We do not retrain either point model, fill missing timestamps or consume contemporaneous actuals before decision time.
- Data: Hadi Fanaee-T (2013), *Bike Sharing*, UCI Machine Learning Repository, [DOI 10.24432/C5W894](https://doi.org/10.24432/C5W894), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0). The original [attribution](../data/ATTRIBUTION.md) remains unchanged. The existing derived forecast tables and this extension's derived interval records retain existing attribution; no new license terms are granted for original code.
- A finite-sample higher order statistic of past absolute residuals defines the interval radius. At estimate time t only calibration labels from timestamp <= t−1h (or <= t−24h for the calibration-delay sensitivity) are eligible. Fixed thresholds use only history available as of March 1; 28-day history uses actual wall-clock dates and eligible observed hours, not row offsets; four-hour bins use the query's known hour. No fitting/tuning after outcomes were evaluated. Nonnegative lower and upper bounds respect observed count support. Time dependence and seasonal drift violate exchangeability; there is **no formal conformal coverage guarantee** here. Existing point forecast availability assumptions are retained.
- Protocol and implementation were frozen before interval computation. The earlier point results were already public; this is retrospective exploratory analysis, not a new independent confirmatory or peer-reviewed paper. No forecasts for a new year, production readiness, causal effect, or novel method is claimed.

## Reproduction

Python 3.12, standard library only. Use an exact checkout of the source repository at `3043ffdb432647883bc4044dd777067ffd0489e5`; the extension can be run from its own folder with the path to that checkout. No extra dataset, paid API, or third-party model is needed.

```bash
sha256sum -c FROZEN.sha256
python -m unittest -v
python study.py generate --source /path/to/pinned-source --out fresh-results
python study.py summarize --source /path/to/pinned-source --out fresh-results
python audit.py --source /path/to/pinned-source --out fresh-results
python figure.py fresh-results/summary.csv
```

`results/intervals.csv.gz` contains 144,520 chronological calibrated interval rows including sample counts, order statistic, time bounds, forecast, actual, miss indicators, and interval score. `gzip -dc results/intervals.csv.gz > intervals.csv` restores the exact raw CSV; see `VALIDATION.txt`. `results/summary.csv` includes all 280 aggregates, including hour/working-day strata; `results/bootstrap.csv` contains the 18 predefined contrast/metric/length rows. Four unit tests passed; both complete computations were byte-identical. A separate standard-library auditor independently reconstructs eligible chronological calibration sets, exact quantile indices, all 144,520 intervals and outcomes, all 280 aggregate rows, and 36 bootstrap endpoints; it also checks every source timestamp and each seasonal mean forecast against exact wall-clock prior counts. See the audit log and artifact manifest. The data chart was generated from recorded results, not illustrative numbers.

Prepared with automated development assistance. The repository's original files, prior forecasts, and attribution are preserved.
