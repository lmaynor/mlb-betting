#!/bin/sh
# Read-only pull of the inputs for MOD-PER-v2 from GCS (no writes to the bucket).
# Usage: PERV2_DATA=/path/to/dir sh fetch_data.sh
set -e
B=gs://concrete-crow-445205-m4-mlb-data
D=${PERV2_DATA:?set PERV2_DATA}
mkdir -p "$D"
gcloud storage cp "$B/desktop-mirror/mod48-inputs/team_game.parquet" "$D/"
for y in 2023 2024 2025 2026 2027; do
  gcloud storage cp "$B/NBA/hoopr/pbp/play_by_play_$y.parquet" "$D/"
done
