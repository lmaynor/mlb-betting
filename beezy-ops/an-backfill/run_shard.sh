#!/usr/bin/env bash
# run_shard.sh -- generic supervisor loop for Action Network backfill shards (BNK-11).
#
# Usage: run_shard.sh <shard> <start YYYYMMDD> <end YYYYMMDD> <logfile> [extra runner args...]
#
# Restart-on-exit: the runner is idempotent and resumes from its bucket
# checkpoint plus the banked-partition listing, so a crash loses at most the
# in-flight date. The loop exits only when the checkpoint reports a terminal
# status ("complete" or "stopped: ...") or after 40 restarts.
# Launch detached:
#   setsid nohup ~/workspace/beezy/an-backfill/run_shard.sh proving 20261109 20261116 \
#     ~/workspace/beezy/an-backfill/proving.jsonl \
#     >> ~/workspace/beezy/an-backfill/proving.supervisor.log 2>&1 &
# Progress: tail the shard's JSONL log, or read its bucket checkpoint:
#   gcloud storage cat gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_<league>/checkpoints/<shard>.json
set -u
SHARD="$1"; START="$2"; END="$3"; LOGFILE="$4"; shift 4
cd ~/workspace/mlb-betting-bnk11
export ACTION_NETWORK_BANK_ENABLED=1
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
export GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4
export GOOGLE_APPLICATION_CREDENTIALS=$HOME/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json
PY=~/workspace/.pra-venv/bin/python

ckpt_status() {
  $PY - "$SHARD" "$@" <<'PYEOF'
import json, os, sys
sys.path.insert(0, os.getcwd())
from mlb_core import storage
shard = sys.argv[1]
league = "nba"
args = sys.argv[2:]
if "--league" in args:
    league = args[args.index("--league") + 1]
try:
    ck = json.loads(storage.read_bytes(f"Odds/actionnetwork_{league}/checkpoints/{shard}.json"))
    print(ck.get("status", ""))
except Exception:
    print("")
PYEOF
}

for i in $(seq 1 40); do
  echo "[supervisor:$SHARD] attempt $i $(date -u +%FT%TZ)"
  $PY scripts/bank_action_network.py --execute --shard "$SHARD" --site local \
    --start "$START" --end "$END" --log "$LOGFILE" "$@"
  rc=$?
  echo "[supervisor:$SHARD] runner exited rc=$rc $(date -u +%FT%TZ)"
  status=$(ckpt_status "$@")
  echo "[supervisor:$SHARD] checkpoint status: $status"
  case "$status" in
    complete|stopped:*) echo "[supervisor:$SHARD] terminal status reached; exiting loop"; break ;;
  esac
  sleep 20
done
echo "[supervisor:$SHARD] done $(date -u +%FT%TZ)"
