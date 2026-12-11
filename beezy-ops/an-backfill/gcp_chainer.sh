#!/usr/bin/env bash
# gcp_chainer.sh -- BNK-11 overnight GCP execution chainer.
#
# Each Cloud Run execution banks for AN_TIME_BUDGET_S (3300s) then exits
# cleanly; a shard is done only when its BUCKET CHECKPOINT says "complete".
# This loop sweeps every ~10 minutes: for each job whose checkpoint is not
# complete and which has no active execution, it fires the next execution.
# It never touches a job with a running execution, and it stops entirely
# when every checkpoint reads complete (or after 200 sweeps).
#
# Detached:  setsid nohup gcp_chainer.sh >> gcp_chainer.log 2>&1 &
# State:     checkpoints in gs://concrete-crow-445205-m4-mlb-data/
#            Odds/actionnetwork_{league}/checkpoints/{shard}.json
# Kill:      pkill -f '[g]cp_chainer.sh'
#
# Nov 16, 2026 fix (see an-backfill-chainer-fix-2026-11-16.md):
# execution_active keyed on "completionTimestamp", a field the executions
# list value projection NEVER populates, so every job with >= 1 execution
# read "active" forever and the backfill stalled from ~09:45Z. It now keys
# on status.completionTime with tab-aware parsing; a FAILED list call
# counts as active (no spurious fires during proxy outages), and fire
# failures log the gcloud error instead of discarding it. Football jobs
# (nfl x5, ncaaf x2) are EXCLUDED two ways: they are absent from JOBS
# below, AND the sweep loop hard-skips league nfl|ncaaf, so no future
# relaunch or JOBS edit can resurrect them. Their banked panels are void
# (RES-09 finding, coordinator-confirmed Nov 16 -- the AN endpoint
# replicated the harvest-week slate under every historical date). Do not
# lift either exclusion without coordinator direction.
set -uo pipefail
export PATH=$HOME/google-cloud-sdk/bin:$PATH
export GOOGLE_APPLICATION_CREDENTIALS=$HOME/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json
export GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
PY=$HOME/workspace/.pra-venv/bin/python
WT=$HOME/workspace/mlb-betting-bnk11
REGION=us-central1
PROJECT=concrete-crow-445205-m4

# job:league pairs
JOBS=(
  an-backfill-b1:nba an-backfill-b2:nba an-backfill-b3:nba an-backfill-b4:nba
  an-backfill-c1:nba an-backfill-c2:nba an-backfill-c3:nba an-backfill-c4:nba
  an-backfill-nhl-b1:nhl an-backfill-nhl-b2:nhl an-backfill-nhl-c1:nhl an-backfill-nhl-c2:nhl
  an-backfill-ncaab-26:ncaab an-backfill-ncaab-25a:ncaab an-backfill-ncaab-25b:ncaab an-backfill-ncaab-24a:ncaab an-backfill-ncaab-24b:ncaab
  an-backfill-mlb-26:mlb an-backfill-mlb-25:mlb an-backfill-mlb-24:mlb
  an-backfill-wnba-26:wnba an-backfill-wnba-25:wnba
  an-backfill-epl-26:epl an-backfill-mls-26:mls an-backfill-laliga-26:laliga
  an-backfill-bundesliga-26:bundesliga an-backfill-seriea-26:seriea an-backfill-ligue1-26:ligue1
  an-backfill-ncaaw-25:ncaaw
)

ckpt_status() { # league shard -> status string (or "missing")
  (cd "$WT" && $PY - "$1" "$2" <<'EOF' 2>/dev/null) || echo "missing"
import sys, json
sys.path.insert(0, '.')
from mlb_core import storage
from scripts.bank_action_network import _cache_storage_client
_cache_storage_client(storage)
league, shard = sys.argv[1], sys.argv[2]
try:
    ck = json.loads(storage.read_bytes(f"Odds/actionnetwork_{league}/checkpoints/{shard}.json"))
    print(ck.get("status", "unknown"))
except Exception:
    print("missing")
EOF
}

execution_active() { # job -> 0 if the newest execution exists and has not completed
  local line name ts
  if ! line=$(timeout 90 gcloud run jobs executions list --job="$1" --region=$REGION \
    --project=$PROJECT --limit=1 --format='value(name,status.completionTime)' 2>/dev/null); then
    echo "[chainer] $1 execution-list FAILED; assuming active this sweep" >&2
    return 0 # list call failed (e.g. proxy outage): do not fire blind
  fi
  [ -z "$line" ] && return 1 # no executions yet: not active, caller should fire
  name="${line%%$'\t'*}"
  case "$line" in
    *$'\t'*) ts="${line##*$'\t'}" ;;
    *) ts="" ;;
  esac
  [ -z "$ts" ] # empty status.completionTime on the newest execution: still running
}

for sweep in $(seq 1 200); do
  remaining=0
  for pair in "${JOBS[@]}"; do
    job="${pair%%:*}"; league="${pair##*:}"; shard="${job#an-backfill-}"
    case "$league" in
      nfl|ncaaf)
        # Structural exclusion (Nov 16, 2026): football panels are void
        # (replicated slates). Even if a football pair is ever re-added to
        # JOBS, this guard keeps the chainer from re-executing it.
        echo "[chainer] $job EXCLUDED (void football panel; never re-executed)"
        continue
        ;;
    esac
    status=$(ckpt_status "$league" "$shard")
    case "$status" in
      complete) echo "[chainer] $job complete ($(date -u +%FT%TZ))" ;;
      *)
        remaining=$((remaining + 1))
        if execution_active "$job"; then
          echo "[chainer] $job active (status=$status) sweep $sweep"
        else
          echo "[chainer] $job re-executing (status=$status) sweep $sweep $(date -u +%FT%TZ)"
          if out=$(timeout 180 gcloud run jobs execute "$job" --region=$REGION --project=$PROJECT 2>&1 >/dev/null); then
            echo "[chainer] $job fired"
          else
            echo "[chainer] $job FIRE FAILED: $out"
          fi
        fi
        ;;
    esac
  done
  echo "[chainer] sweep $sweep done; $remaining job(s) incomplete $(date -u +%FT%TZ)"
  [ "$remaining" -eq 0 ] && { echo "[chainer] ALL COMPLETE"; break; }
  sleep 600
done
