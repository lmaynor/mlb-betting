#!/bin/bash
# Supervisor for the Kalshi staleness screener (OPS-22): flock
# single-instance guard, restart on crash, NO hard stop — standing
# measurement infrastructure; the fleet watchdog owns liveness.
# The screener's own config kill_date (screener_config.json, empty =
# none) is the owner's stop field: when reached, the screener exits
# rc=0 and this loop ends. Mirror of run_bestbook_witness.sh; no API
# key is needed (the screener reads only local tapes).
cd "$(dirname "$0")"
exec 9>"$PWD/.screener.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_screener: another instance holds the lock; exiting" >> screener.log
  exit 0
fi
while true; do
  "$HOME/.build1-venv/bin/python" screener.py >> screener.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] screener exited rc=$rc" >> screener.log
  if [ $rc -eq 0 ]; then
    break
  fi
  sleep 15
done
