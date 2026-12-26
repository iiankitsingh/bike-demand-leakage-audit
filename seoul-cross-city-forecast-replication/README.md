# Do bike-demand forecasting results transfer to another city?

**Independent geographic/time replication on UCI Seoul Bike Sharing Demand (2017–2018).**

The [Washington DC bike-demand leakage audit](../README.md), [rolling-origin extension](../rolling-origin-extension/) and [point-forecast blend extension](../point-forecast-blend/) compared seasonal baselines, fixed gradient boosting hyperparameters and forecast combinations on historical data. This new study applies the predefined methods to Seoul, training locally on its own past data, rather than transferring a trained model between cities. It is an empirical historical replication, not a prospective deployment, causal finding or scientific novelty claim.

## Results

On 5,856 matched target hours (Apr–Nov 2018), the expanding calendar+lag histogram gradient boosting (HGB) estimator had 5.45% higher MAE than the seasonal mean, although pooled RMSE was slightly lower. Scheduled refitting reduced MAE relative to frozen HGB by 10.12%. Equal weighting of seasonal and expanding HGB reduced MAE relative to both, repeating the qualitative blend benefit on a different historical system.

| Method | MAE | RMSE | Bias (forecast−observed) |
|---|---:|---:|---:|
| Seasonal 24 h | 368.32 | 616.48 | +0.50 |
| Seasonal 168 h | 384.94 | 635.73 | +1.99 |
| Seasonal mean | 337.27 | 538.16 | +1.25 |
| Calendar HGB expanding | 396.42 | 548.02 | −117.36 |
| Calendar HGB frozen | 612.31 | 772.62 | −523.99 |
| Calendar+lags HGB expanding | 355.65 | 535.90 | −50.53 |
| Calendar+lags HGB frozen | 395.70 | 571.19 | −172.14 |
| Equal blend | **325.40** | **505.37** | −24.64 |

Errors are in hourly observed rentals, not percentages; error levels cannot be compared directly between different cities/fleet sizes.

| Historical fold | Eligible training hours | Seasonal MAE | Expanding lag HGB | Frozen lag HGB | Equal blend |
|---|---:|---:|---:|---:|---:|
| Apr–May | 2,736 | 387.11 | 419.26 | 419.26 | 393.00 |
| Jun–Jul | 4,200 | 294.43 | 378.01 | 409.38 | 303.08 |
| Aug–Sep | 5,664 | 335.71 | 300.88 | 383.90 | 307.96 |
| Oct–Nov | 7,128 | 331.84 | 324.45 | 370.28 | 297.58 |

Each fold contains 1,464 hours. The fixed equal blend did not win every fold.

### Secondary adaptive blend (May–November, 5,136 hours)

| Method | MAE | RMSE |
|---|---:|---:|
| Seasonal mean | 338.39 | 544.11 |
| Expanding lag HGB | 357.92 | 542.85 |
| Equal blend | 325.06 | **509.00** |
| Adaptive 28-day blend | **317.95** | 510.85 |

The adaptive rule uses only prior observed forecast errors, with April warm-up. It improves equal weighting by 7.11 rentals/h MAE but has 1.85 higher RMSE; October–November equal weighting has lower MAE. HGB weights 0,.25,.5,.75,1 selected on 673,2,032,878,918,635 test hours respectively. No hyperparameter/window tuning on outcomes.

### Conditional paired uncertainty

4,000 within-fold draws from nonoverlapping calendar blocks, 7- and 14-day sensitivities, including partial blocks. Differences summarize matched pooled historical errors; negative is lower error.

| MAE contrast | Point difference | 7-day block 95% interval | 14-day block 95% interval |
|---|---:|---:|---:|
| Expanding lag HGB − seasonal | +18.38 | [−1.07, +37.97] | [+1.91, +36.78] |
| Expanding lag HGB − frozen lag HGB | −40.06 | [−57.34, −23.60] | [−59.37, −21.23] |
| Equal − seasonal | −11.87 | [−21.70, −2.09] | [−19.78, −3.04] |
| Equal − expanding lag HGB | −30.24 | [−41.03, −19.78] | [−41.11, −20.31] |
| Adaptive − equal (May–Nov only) | −7.11 | [−14.72, +0.66] | [−11.85, −2.80] |

For the primary contrast block lengths disagree on inclusion of zero; both RMSE intervals cross zero. Equal weighting improves both errors against both components across both block lengths. Further adaptation's MAE improvement relative to equal is less robust, and its RMSE intervals cross zero. There are only 36 seven-day and 20 fourteen-day all-fold blocks; May–Nov has 32 and 18. Conditional summaries omit training variability, unmodeled dependence, geography and future uncertainty. Complete metrics in [results/metrics.json](results/metrics.json).

### Service-status strata

295 scored hours labeled non-functioning all recorded zero rentals; seasonal, expanding lag HGB, and equal-blend MAEs were respectively 920.04, 882.17, 901.10. For 5,561 functioning hours they were 306.36, 327.72, 294.87. No target-hour functioning status enters any forecast and there is no hindsight gating/exclusion in the primary result. Whether operational schedules were available before the original prediction times is not established.

## Method and reproducibility

[PROTOCOL.md](PROTOCOL.md) was fixed and checksum-frozen before model outcomes. [Official data](data/ATTRIBUTION.md): 8,760 unique, complete, consecutive recorded hourly labels Dec 1 2017–Nov 30 2018. No time conversion or interpolation; 168 initial hours lack required lags. Fixed HGB parameters imported from prior DC protocol: 150 iterations, 31 leaves, learning rate .08, L2=1, min samples leaf 20, seed 42, early stopping disabled. Calendar and actual previous 24/168-hour counts only; no contemporaneous weather, service state, or future outcomes. Holiday calendar labels assumed known. Models fit only on strictly pre-fold data and earlier observed counts in a fold can be used in later forecasts (immediate reporting assumption). Fixed-origin multi-day predictions or delayed reporting would require different evaluation. Target is observed rentals, not unconstrained demand. All results are local historical, not a direct cross-city transfer or a guarantee of future performance.

Linux x86_64 CPU; Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, scikit-learn 1.8.0, threadpoolctl 3.6.0, joblib 1.5.3. These differ from prior DC package versions. No external model, API or paid compute required. Source ZIP and raw CSV are included unchanged under CC BY 4.0.

```sh
(cd data && sha256sum -c SOURCES.sha256)
sha256sum -c FROZEN.sha256
python -m pip install -r requirements.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest -v test_study
python study.py data/SeoulBikeData.csv fresh-results
python audit.py data/SeoulBikeData.csv fresh-results
diff -r results fresh-results
sha256sum -c ARTIFACTS.sha256
```

Five unit tests passed. Independent audit reconstructed all 5,856 matched targets and both timestamp lags, checked four pre-fold training boundaries, verified every adaptive weight by brute-force prior-window error evaluation, recalculated fold/group metrics and 56 temporal-bootstrap endpoints. Second complete fit/predict/audit run reproduced CSV/JSON byte-for-byte. No peer-review, institutional affiliation, or causal/generalized model-ranking claim.

Data citation: Easwaramoorthy, S. (2020), Seoul Bike Sharing Demand, UCI ML Repository, [DOI 10.24432/C5F62R](https://doi.org/10.24432/C5F62R), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source references and hashes in [data/ATTRIBUTION.md](data/ATTRIBUTION.md). Existing project code license applies separately.
