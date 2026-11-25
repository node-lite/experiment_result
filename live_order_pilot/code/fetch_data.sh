#!/bin/bash
# Fetch the SWE-smith JS/TS task corpora used by this pilot.
set -euo pipefail
mkdir -p data/smith_js data/smith_ts
curl -L --retry 3 -o data/smith_js/train.parquet \
  https://huggingface.co/datasets/SWE-bench/SWE-smith-js/resolve/main/data/train-00000-of-00001.parquet
curl -L --retry 3 -o data/smith_ts/train.parquet \
  https://huggingface.co/datasets/SWE-bench/SWE-smith-ts/resolve/main/data/train-00000-of-00001.parquet
python3 filter_profiles.py
