#!/bin/bash
# Supervisor for the Kalshi NBA prop singles TAKER desk (SHADOW ONLY —
# no orders, no credentials; public GET endpoints only). flock
# single-instance guard, restart on crash until the desk exits cleanly
# (writes props_taker_desk.done) or the hard stop (2026-12-16T08:00Z,
# after the Dec 15 live-props gate) passes. Capture-class process:
# registered in the beezy fleet registry for watchdog relaunch.
cd "$(dirname "$0")"
exec 9>"$PWD/.props_taker_desk.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_props_taker_desk: another instance holds the lock; exiting" >> props_taker_desk.log
  exit 0
fi
rm -f props_taker_desk.done
STOP_EPOCH=$(date -u -d "2026-12-16T08:00:00Z" +%s)
while true; do
  ~/.build1-venv/bin/python desk.py >> props_taker_desk.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] props taker desk exited rc=$rc" >> props_taker_desk.log
  if [ $rc -eq 0 ]; then
    touch props_taker_desk.done
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> props_taker_desk.log
    break
  fi
  sleep 15
done
