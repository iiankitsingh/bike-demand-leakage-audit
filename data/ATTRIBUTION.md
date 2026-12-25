# Data attribution and license

`hour.csv` is the unmodified hourly CSV from the following dataset:

Fanaee-T, H. (2013). *Bike Sharing* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5W894.

- Official landing page: https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset
- Official archive: https://archive.ics.uci.edu/static/public/275/bike%2Bsharing%2Bdataset.zip
- License stated by the source: [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). The source permits sharing and adaptation with appropriate attribution.
- Archive SHA-256: `b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401`
- Original hour.csv SHA-256: `e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f`

No modifications were made to the bundled hourly CSV. The analysis derives time features, lags, subsets and predictions in separate outputs. The original source archive also contains daily data and a descriptive readme, neither of which is redistributed here. The dataset contains aggregated hourly rental counts and weather/calendar fields, not individual rider records.

The derived prediction tables retain timestamps and rental counts from the source, and are attributed to the dataset under its existing license. This attribution concerns the dataset and derived data only; it does not introduce separate licensing terms for this project's original code.
