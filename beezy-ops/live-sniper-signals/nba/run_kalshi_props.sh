#!/bin/bash
# Supervisor for the NBA Kalshi player-prop book capture poller
# (Nov 30 + Dec 1 slates, Stage 0 prop tape): flock single-instance
# guard, restart on crash until the poller exits cleanly (writes
# KALSHI_PROPS_DONE) or the hard stop (2026-12-02T08:00Z) passes.
# Mirror of run_kalshi_v2.sh.
cd "$(dirname "$0")"
exec 9>"$PWD/.kalshi_props.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_kalshi_props: another instance holds the lock; exiting" >> kalshi_props_poller.log
  exit 0
fi
rm -f KALSHI_PROPS_DONE
STOP_EPOCH=$(date -u -d "2026-12-02T08:00:00Z" +%s)
while true; do
  python3 kalshi_props_poller.py >> kalshi_props_poller.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] kalshi props poller exited rc=$rc" >> kalshi_props_poller.log
  if [ $rc -eq 0 ]; then
    touch KALSHI_PROPS_DONE
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> kalshi_props_poller.log
    break
  fi
  sleep 15
done
