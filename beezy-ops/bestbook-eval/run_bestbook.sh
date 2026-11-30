#!/bin/bash
# Supervisor for the BestBook API WebSocket recorder. STANDING
# infrastructure (OPS-21 conversion, Nov 29 2026): flock single-instance
# guard, restart on crash, NO hard stop — the fleet watchdog owns
# liveness. A clean rc=0 exit (keyboard interrupt only, by design)
# still ends the loop and writes BESTBOOK_DONE.
# Mirror of the NBA poller supervisors (run_kalshi_fastml.sh).
#
# The API key is pulled from Secret Manager into the process environment
# at each (re)start. It is never written to disk or echoed to any log.
cd "$(dirname "$0")"
exec 9>"$PWD/.bestbook.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_bestbook: another instance holds the lock; exiting" >> bestbook_recorder.log
  exit 0
fi
rm -f BESTBOOK_DONE
GCLOUD="$HOME/google-cloud-sdk/bin/gcloud"
while true; do
  BESTBOOK_KEY="$("$GCLOUD" secrets versions access latest --secret=bestbook-api-key --project=concrete-crow-445205-m4 2>/dev/null)"
  if [ -z "$BESTBOOK_KEY" ]; then
    echo "[$(date -u +%FT%TZ)] run_bestbook: could not read secret; retrying in 60s" >> bestbook_recorder.log
    sleep 60
    continue
  fi
  BESTBOOK_KEY="$BESTBOOK_KEY" "$HOME/.build1-venv/bin/python" bestbook_recorder.py >> bestbook_recorder.log 2>&1
  rc=$?
  unset BESTBOOK_KEY
  echo "[$(date -u +%FT%TZ)] bestbook recorder exited rc=$rc" >> bestbook_recorder.log
  if [ $rc -eq 0 ]; then
    touch BESTBOOK_DONE
    break
  fi
  sleep 15
done
