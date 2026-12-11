#!/bin/bash
# Supervisor for the BestBook witness-tape flattener (OPS-21): flock
# single-instance guard, restart on crash, NO hard stop (standing
# infrastructure). Mirror of run_bestbook.sh.
#
# The API key is pulled from Secret Manager into the process
# environment at each (re)start (used only for the daily mapping
# refresh). It is never written to disk or echoed to any log.
cd "$(dirname "$0")"
exec 9>"$PWD/.bestbook_witness.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_bestbook_witness: another instance holds the lock; exiting" >> bestbook_witness.log
  exit 0
fi
GCLOUD="$HOME/google-cloud-sdk/bin/gcloud"
while true; do
  BESTBOOK_KEY="$("$GCLOUD" secrets versions access latest --secret=bestbook-api-key --project=concrete-crow-445205-m4 2>/dev/null)"
  if [ -z "$BESTBOOK_KEY" ]; then
    echo "[$(date -u +%FT%TZ)] run_bestbook_witness: could not read secret; retrying in 60s" >> bestbook_witness.log
    sleep 60
    continue
  fi
  BESTBOOK_KEY="$BESTBOOK_KEY" "$HOME/.build1-venv/bin/python" bestbook_witness.py >> bestbook_witness.log 2>&1
  rc=$?
  unset BESTBOOK_KEY
  echo "[$(date -u +%FT%TZ)] bestbook witness exited rc=$rc" >> bestbook_witness.log
  if [ $rc -eq 0 ]; then
    break
  fi
  sleep 15
done
