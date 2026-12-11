#!/bin/bash
# Supervisor for the NBA Kalshi book capture poller v2 (Nov 30 + Dec 1
# slates): flock single-instance guard, restart on crash until the
# poller exits cleanly (writes KALSHI_V2_DONE) or the hard stop
# (2026-12-02T08:00Z) passes. Mirror of run_kalshi.sh.
cd "$(dirname "$0")"
exec 9>"$PWD/.kalshi_v2.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_kalshi_v2: another instance holds the lock; exiting" >> kalshi_poller_v2.log
  exit 0
fi
rm -f KALSHI_V2_DONE
STOP_EPOCH=$(date -u -d "2026-12-02T08:00:00Z" +%s)
while true; do
  python3 kalshi_poller_v2.py >> kalshi_poller_v2.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] kalshi poller v2 exited rc=$rc" >> kalshi_poller_v2.log
  if [ $rc -eq 0 ]; then
    touch KALSHI_V2_DONE
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> kalshi_poller_v2.log
    break
  fi
  sleep 15
done
