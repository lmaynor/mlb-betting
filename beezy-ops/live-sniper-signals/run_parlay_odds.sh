#!/bin/bash
# Supervisor for the ParlayAPI ODDS capture (LVCLE SNF, Nov 29 2026).
# Mirrors live-odds-measurement/parlay_run.sh exactly: the API key is
# fetched from GCP Secret Manager into the environment at launch and
# is never written to disk. Restarts the capture on failure until it
# exits 0 (game over / hard stop) or the restart window passes.
cd "$(dirname "$0")"
export PARLAY_API_KEY=$(~/google-cloud-sdk/bin/gcloud secrets versions access latest --secret=parlay-api-key)
if [ -z "$PARLAY_API_KEY" ]; then
  echo "[$(date -u +%FT%TZ)] parlay odds supervisor: key fetch failed" >> parlay_odds.log
  exit 1
fi
while true; do
  ~/.build1-venv/bin/python parlay_odds_capture.py >> parlay_odds.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] parlay odds capture exited rc=$rc" >> parlay_odds.log
  if [ $rc -eq 0 ] || [ $rc -eq 2 ]; then
    break
  fi
  # stop restarting after 05:40 UTC Nov 30 regardless
  if [ "$(date -u +%s)" -gt 1796017200 ]; then
    echo "[$(date -u +%FT%TZ)] parlay odds supervisor: past hard stop" >> parlay_odds.log
    break
  fi
  sleep 20
done
