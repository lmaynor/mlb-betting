#!/bin/bash
# Supervisor for the NBA league-feed (cdn.nba.com liveData) capture poller:
# flock single-instance guard, restart on crash until the poller exits
# cleanly (writes NBA_LIVE_DONE) or the hard stop (2026-11-30T08:00Z)
# passes. Mirror of run_espn.sh.
cd "$(dirname "$0")"
exec 9>"$PWD/.nba_live.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_nba_live: another instance holds the lock; exiting" >> nba_live_poller.log
  exit 0
fi
rm -f NBA_LIVE_DONE
STOP_EPOCH=$(date -u -d "2026-11-30T08:00:00Z" +%s)
while true; do
  python3 nba_live_poller.py >> nba_live_poller.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] nba_live poller exited rc=$rc" >> nba_live_poller.log
  if [ $rc -eq 0 ]; then
    touch NBA_LIVE_DONE
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> nba_live_poller.log
    break
  fi
  sleep 15
done
