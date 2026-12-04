#!/bin/bash
# Supervisor for the ParlayAPI PBP capture (BAL@HOU worked test).
# Fetches the API key from GCP Secret Manager into the environment at
# launch (never written to disk), restarts the capture on drops, and
# stops when the capture exits 0 or the hard stop passes.
cd "$(dirname "$0")"
export PYTHONPATH="/home/hatch/workspace/mlb-betting-live-sniper"
export PARLAY_API_KEY="$(~/google-cloud-sdk/bin/gcloud secrets versions access latest --secret=parlay-api-key --project=concrete-crow-445205-m4 2>/dev/null | tr -d '\n')"
if [ -z "$PARLAY_API_KEY" ]; then
  echo "[$(date -u +%FT%TZ)] parlay supervisor: key fetch failed" >> parlay.log
  exit 1
fi
while true; do
  ~/.build1-venv/bin/python -m nfl.live_sniper.parlay_capture >> parlay.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] parlay capture exited rc=$rc" >> parlay.log
  if [ $rc -eq 0 ] || [ $rc -eq 2 ]; then
    break
  fi
  # hard stop: 01:30 UTC Nov 30 (7:30 PM CT), matches the measurement window
  if [ "$(date -u +%s)" -gt 1796027400 ]; then
    echo "[$(date -u +%FT%TZ)] parlay supervisor: past hard stop" >> parlay.log
    break
  fi
  sleep 15
done
