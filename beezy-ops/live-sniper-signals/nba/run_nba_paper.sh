#!/bin/bash
# Supervisor for the PAPER-ONLY NBA live desk (Nov 29 slate remainder):
# flock single-instance guard, restart on crash until the desk exits
# cleanly (writes PAPER_DONE) or the hard stop (2026-11-30T05:40Z)
# passes. Mirror of run_kalshi_fastml.sh. Paper only: no orders.
cd "$(dirname "$0")"
exec 9>"$PWD/.nba_paper.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_nba_paper: another instance holds the lock; exiting" >> nba_paper_desk.log
  exit 0
fi
rm -f PAPER_DONE
STOP_EPOCH=$(date -u -d "2026-11-30T05:40:00Z" +%s)
while true; do
  python3 nba_paper_desk.py >> nba_paper_desk.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] nba paper desk exited rc=$rc" >> nba_paper_desk.log
  if [ $rc -eq 0 ]; then
    touch PAPER_DONE
    break
  fi
  if [ "$(date -u +%s)" -gt "$STOP_EPOCH" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> nba_paper_desk.log
    break
  fi
  sleep 10
done
