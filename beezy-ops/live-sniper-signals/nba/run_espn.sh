#!/bin/bash
# Supervisor for the NBA ESPN capture poller: flock single-instance guard,
# restart on crash until the poller exits cleanly (writes ESPN_DONE) or the
# hard stop (2026-11-30T08:00Z) passes. Mirror of the NFL measurement run.sh.
cd "$(dirname "$0")"
exec 9>"$PWD/.espn.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_espn: another instance holds the lock; exiting" >> espn_poller.log
  exit 0
fi
rm -f ESPN_DONE
STOP_EPOCH=$(date -u -d "2026-11-30T08:00:00Z" +%s)
while true; do
  python3 espn_poller.py >> espn_poller.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] espn poller exited rc=$rc" >> espn_poller.log
  if [ $rc -eq 0 ]; then
    touch ESPN_DONE
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> espn_poller.log
    break
  fi
  sleep 15
done
