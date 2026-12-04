#!/bin/bash
# Worker: download a given list of YYYY-MM month globs for BP NHL totals.
set -u
DEST=~/workspace/beezy/rocketgt-replication/bp_totals/full
mkdir -p "$DEST"
BUCKET="gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nhl_games/total"
W=$1; shift
for ym in "$@"; do
  ~/google-cloud-sdk/bin/gcloud storage cp "$BUCKET/$ym-*.parquet" "$DEST/" >> ~/workspace/beezy/rocketgt-replication/bp_dl_w$W.log 2>&1
  echo "w$W done $ym : $(ls "$DEST" | wc -l) files total" >> ~/workspace/beezy/rocketgt-replication/bp_download_progress.log
done
echo "w$W ALL DONE" >> ~/workspace/beezy/rocketgt-replication/bp_download_progress.log
