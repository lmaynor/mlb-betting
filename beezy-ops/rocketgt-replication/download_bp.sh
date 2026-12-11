#!/bin/bash
# Download BettingPros NHL games/total daily parquets (2021-01 .. 2026-11) from our GCS library.
set -u
DEST=~/workspace/beezy/rocketgt-replication/bp_totals/full
mkdir -p "$DEST"
BUCKET="gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nhl_games/total"
for y in 2021 2022 2023 2024 2025 2026; do
  for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
    ~/google-cloud-sdk/bin/gcloud storage cp "$BUCKET/$y-$m-*.parquet" "$DEST/" >> ~/workspace/beezy/rocketgt-replication/bp_download.log 2>&1
    echo "done $y-$m : $(ls "$DEST" | wc -l) files" >> ~/workspace/beezy/rocketgt-replication/bp_download_progress.log
  done
done
echo "ALL DONE: $(ls "$DEST" | wc -l) files" >> ~/workspace/beezy/rocketgt-replication/bp_download_progress.log
