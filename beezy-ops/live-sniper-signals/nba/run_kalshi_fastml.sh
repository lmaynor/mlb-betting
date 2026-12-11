#!/bin/bash
# Supervisor for the NBA Kalshi moneyline-only FAST book poller
# (Nov 29 remaining + Nov 30 + Dec 1 slates): flock single-instance
# guard, restart on crash until the poller exits cleanly (writes
# FASTML_DONE) or the hard stop (2026-12-02T08:00Z) passes. Mirror of
# run_kalshi.sh.
cd "$(dirname "$0")"
exec 9>"$PWD/.kalshi_fastml.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_kalshi_fastml: another instance holds the lock; exiting" >> kalshi_fastml_poller.log
  exit 0
fi
rm -f FASTML_DONE
STOP_EPOCH=$(date -u -d "2026-12-02T08:00:00Z" +%s)
while true; do
  python3 kalshi_fastml_poller.py >> kalshi_fastml_poller.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] kalshi fastml poller exited rc=$rc" >> kalshi_fastml_poller.log
  if [ $rc -eq 0 ]; then
    touch FASTML_DONE
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> kalshi_fastml_poller.log
    break
  fi
  sleep 15
done
