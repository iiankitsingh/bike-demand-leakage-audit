# Whole-day versus hourly forecast-interval coverage: retrospective Beijing PM2.5 replication

Prepared for Ankit Singh with automated development assistance.

## Question and scope
An interval intended to cover an individual hour is not necessarily an interval intended to cover an entire 24-hour trajectory. This open-data study extends the time-series uncertainty work in the bike-demand leakage audit to an independent historical domain: 12 Beijing air-quality monitoring stations, March 2013–February 2017. All predictions are fixed at midnight, using only same-hour values one day and one week earlier. We evaluate only complete target paths with both complete lag paths. The center forecast is deliberately simple, not a claim about best-performing air-quality methods. The shape window is March 2013–December 2014, calibration is calendar 2015, evaluation is January 2016–February 2017.

## Main results (nominal 90%)
All 12 stations together provide 3,216 eligible station-days (77,184 target hours) out of 5,100 possible station-days. 1,884 (36.9%) are excluded because target or lag paths are incomplete. Across the complete original 420,768 timestamped rows, 8,739 PM2.5 values are missing. Station calibration sample sizes range from 200 to 278 days.

| Calibration method | All 24 hours covered | Hour coverage | Mean interval width (µg/m³) |
|---|---:|---:|---:|
| Pooled hourly absolute scores | 2,254 / 3,216 = 70.09% | 90.09% | 205.65 |
| Per-hour absolute scores | 2,271 / 3,216 = 70.62% | 90.35% | 207.66 |
| Day maximum absolute score | 2,882 / 3,216 = 89.61% | 97.58% | 302.28 |
| Day maximum hour-scaled score | 2,861 / 3,216 = 88.96% | 97.46% | 297.32 |
| Bonferroni per-hour scores | 3,209 / 3,216 = 99.78% | 99.96% | Unbounded at 11/12 sites |

The hour-scale variant reduces average width 1.64% but also loses 0.65 percentage points in whole-day coverage at the primary level. It is not unambiguously better. At 80% nominal, day-max covers 78.92%, scaled day-max 78.73%; at 95%, 93.94% and 94.06%. Per-station raw day-max coverage at 90% is 82.51–94.64%, and the scaled range is 79.82–93.87%. Bonferroni rank is not attainable with N < 239 at 90% over 24 hours; never silently replace infinity with the largest finite residual. At 95%, all 12 sites' Bonferroni thresholds are unbounded. See CSV records for full counts, interval scores and all levels.

This is retrospective complete-case analysis. PM2.5 missingness may depend on conditions and eligibility is an evaluation filter, not a prospective selection rule. Site/date outcomes are correlated; micro summaries are descriptive and not independent trials. No distribution-free guarantee is claimed for temporally dependent observations; exchangeability was not established. No health advice, pollution forecasting deployment claim, policy claim, or novelty claim is made. Station-hour scoring treats each eligible hour equally; it does not assign exposure or health weights.

## Reproduce
- Python 3.12.16, NumPy 2.3.5. No GPU.
- Data is the exact archived UCI files; obtain with `mkdir -p data && curl -fL 'https://archive.ics.uci.edu/static/public/501/beijing+multi+site+air+quality+data.zip' -o data/source.zip`; verify SHA256 below. The source file is downloaded separately and not redistributed here; only 12 public station CSVs in the nested PRSA archive are used.
- `python study.py`, `python -m unittest -v`, `python audit.py`, `sha256sum -c replay.sha256`.
- Independent audit reconstructs timestamps with Python datetime and Fraction, matches the independently serialized center digest, quantile widths, coverage counts and interval scores across 195 records. Means/widths use numerical tolerance. Full replay on Apple M1 with Python 3.12.15 and NumPy 2.3.5 passed all seven tests and exact output hashes.
- Protocol frozen before evaluation: SHA256 d0e6674c83b3587ab43f2e47032e29012a7472568e9b4bfcc95c34a3b8744979.
- Source SHA256 b04da438b2f331ac0ffd45aebdfec0d20d2367feb5f6948c4b1f7ce1191e33c4.
- `data_quality.csv` gives partition-specific excluded-day counts, total missing hours, and whole-period overlapping incomplete target/lag day counts (these do not sum to exclusions).
- `calibration.csv` contains effective widths and training-only scale; numeric inf indicates unbounded interval.
- No new code license is assigned; the dataset remains subject to its original CC BY 4.0 attribution terms.

## Source attribution
Chen, S. (2017). Beijing Multi-Site Air Quality [Dataset]. UCI Machine Learning Repository. DOI https://doi.org/10.24432/C5RK5G . Dataset page: https://archive.ics.uci.edu/dataset/501/beijing+multi+site+air+quality+data . License: Creative Commons Attribution 4.0 International, https://creativecommons.org/licenses/by/4.0/ . UCI credits Beijing Municipal Environmental Monitoring Center for air-quality data and China Meteorological Administration for nearest-station meteorological data; meteorological variables are not used in this analysis. Derived metrics and analysis as described, raw data unchanged.
