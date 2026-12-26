# Verification receipt

Original repository pinned at 80b93da771b9a1901f6a7aa8f123ea20a3905bbf, verified source hour.csv SHA e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f. Protocol locked before running. All dependencies in original requirements.lock installed in isolated directory; one CPU thread.

Two runs of study.py using separate output directories completed; cmp verified byte-identical metrics.json and predictions.csv. Exact original validation/holdout baseline and HGB scores matched to two decimals.

- metrics.json SHA256 97f8e714c58569788c28029a467bb3d4026b7540f6c90035dcbad22546964e27
- predictions.csv SHA256 05f45c18c71974c5f8b921e66766043e900e127002c3c5565070456813ec2e75
- Seven tests passed, including independent full-row/metrics/uncertainty audit, timestamp gap handling, future-outcome perturbation invariance, inclusive-cutoff rejection, feature exclusions, point metrics and partial calendar blocks.
- 8,646 scored hours audited, 168 fold metric cells recalculated, 16 bootstrap interval endpoints independently recomputed.
