#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 study.py data/frozen_predictions.csv results
python3 audit.py data/frozen_predictions.csv results
python3 study.py data/frozen_predictions.csv replay
cmp results/metrics.json replay/metrics.json
cmp results/predictions.csv replay/predictions.csv
sha256sum results/metrics.json results/predictions.csv replay/metrics.json replay/predictions.csv
