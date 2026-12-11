#!/usr/bin/env bash
# run_shard_a.sh -- supervisor loop for the LOCAL Action Network backfill
# shard A (2026-27: 2026-10-19 .. 2026-11-15). BNK-11.
#
# Restart-on-exit: the runner is idempotent and resumes from its bucket
# checkpoint (Odds/actionnetwork_nba/checkpoints/a.json) plus the banked
# partition listing, so a crash loses at most the in-flight date. The loop
# exits only when the checkpoint reports a terminal status ("complete" or
# "stopped: ...") or after 40 restarts. Launch detached:
#   setsid nohup ~/workspace/beezy/an-backfill/run_shard_a.sh \
#     >> ~/workspace/beezy/an-backfill/shard_a.supervisor.log 2>&1 &
# Progress: tail ~/workspace/beezy/an-backfill/shard_a.jsonl, or read the
# bucket checkpoint:
#   gcloud storage cat gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_nba/checkpoints/a.json
set -u
cd ~/workspace/mlb-betting-bnk11
export ACTION_NETWORK_BANK_ENABLED=1
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
export GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4
export GOOGLE_APPLICATION_CREDENTIALS=$HOME/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json
PY=~/workspace/.pra-venv/bin/python
CKPT=gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_nba/checkpoints/a.json

for i in $(seq 1 40); do
  echo "[supervisor] attempt $i $(date -u +%FT%TZ)"
  $PY scripts/bank_action_network.py --execute --shard a --site local \
    --start 20261019 --end 20261115 \
    --log ~/workspace/beezy/an-backfill/shard_a.jsonl
  rc=$?
  echo "[supervisor] runner exited rc=$rc $(date -u +%FT%TZ)"
  status=$(gcloud storage cat "$CKPT" 2>/dev/null | $PY -c 'import json,sys; print(json.load(sys.stdin).get("status",""))' 2>/dev/null || echo "")
  echo "[supervisor] checkpoint status: $status"
  case "$status" in
    complete|stopped:*) echo "[supervisor] terminal status reached; exiting loop"; break ;;
  esac
  sleep 20
done
echo "[supervisor] done $(date -u +%FT%TZ)"
