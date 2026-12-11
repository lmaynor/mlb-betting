#!/bin/bash
# Supervisor for the NBA ESPN capture poller v2 (Nov 30 + Dec 1 slates):
# flock single-instance guard, restart on crash until the poller exits
# cleanly (writes ESPN_V2_DONE) or the hard stop (2026-12-02T08:00Z)
# passes. Mirror of run_espn.sh.
cd "$(dirname "$0")"
exec 9>"$PWD/.espn_v2.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_espn_v2: another instance holds the lock; exiting" >> espn_poller_v2.log
  exit 0
fi
rm -f ESPN_V2_DONE
STOP_EPOCH=$(date -u -d "2026-12-02T08:00:00Z" +%s)
while true; do
  python3 espn_poller_v2.py >> espn_poller_v2.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] espn poller v2 exited rc=$rc" >> espn_poller_v2.log
  if [ $rc -eq 0 ]; then
    touch ESPN_V2_DONE
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> espn_poller_v2.log
    break
  fi
  sleep 15
done
