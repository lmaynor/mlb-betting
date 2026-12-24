#!/bin/sh
# READ-ONLY pulls from GCS (gsutil cp / ls only). Usage: fetch_inputs.sh <scratch_dir>
# Then: python concat_an.py <scratch_dir>   (writes <scratch_dir>/an_{assists,threes,points,rebounds}.parquet)
set -e
S="$1"; B=gs://concrete-crow-445205-m4-mlb-data/Odds
for m in assists threes points rebounds; do
  mkdir -p "$S/an/$m"
  gsutil -q -m cp "$B/actionnetwork_ncaab/$m/*.parquet" "$S/an/$m/"
done
mkdir -p "$S/bp/pts"
gsutil -q -m cp "$B/bettingpros_ncaab/points/2024-*.parquet" "$B/bettingpros_ncaab/points/2025-*.parquet" "$B/bettingpros_ncaab/points/2026-*.parquet" "$S/bp/pts/"
for m in assists blocks steals threes; do
  mkdir -p "$S/bp/$m"
  gsutil -q -m cp "$B/bettingpros_ncaab/$m/*.parquet" "$S/bp/$m/"
done
