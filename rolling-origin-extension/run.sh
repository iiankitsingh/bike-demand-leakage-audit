#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export BIKE_DATA="${BIKE_DATA:-../data/hour.csv}"
export BIKE_RESULTS="${BIKE_RESULTS:-results}"
python study.py --data "$BIKE_DATA" --output "$BIKE_RESULTS"
python audit.py --data "$BIKE_DATA" --output "$BIKE_RESULTS" > "$BIKE_RESULTS/audit.json"
python -m unittest -v test_study.py
