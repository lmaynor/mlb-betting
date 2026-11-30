#!/bin/bash
# BNK-13 continuous supervisor (Luc, Nov 23, 2026: run continuously at the
# same per-request pace). Loops run_chunk.sh back to back with a short pause.
# Per-request pace is unchanged: run_chunk.sh still caps at 150 requests /
# 80 units / 600s per chunk and runner.py still enforces >=0.85s spacing.
# Single instance via flock on .continuous.lock (separate from runner .lock).
# Stop: create STOP file in this directory, or kill this supervisor process.
# Exits on its own when state.json status is complete or blocked.
set -u
cd /home/hatch/workspace/beezy/bnk13-backfill || exit 1
exec 9>.continuous.lock
if ! flock -n 9; then
  echo "$(date -u +%FT%TZ) continuous supervisor already running, exiting" >> logs/continuous.log
  exit 0
fi
echo "$(date -u +%FT%TZ) continuous supervisor started pid=$$" >> logs/continuous.log
while true; do
  if [ -f STOP ]; then
    echo "$(date -u +%FT%TZ) STOP file present, supervisor exiting" >> logs/continuous.log
    exit 0
  fi
  status=$(python3 -c "import json; print(json.load(open('state.json')).get('status',''))" 2>/dev/null || echo unknown)
  if [ "$status" = "complete" ] || [ "$status" = "blocked" ]; then
    echo "$(date -u +%FT%TZ) state status=$status, supervisor exiting" >> logs/continuous.log
    exit 0
  fi
  ./run_chunk.sh
  sleep 5
done
