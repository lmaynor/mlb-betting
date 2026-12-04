#!/bin/bash
# Supervisor for the NBA live executor — MANUAL START ONLY.
#
# DELIBERATELY NOT registered for auto-relaunch in the fleet registry
# (~/workspace/beezy/fleet/registry.json): a watchdog must never
# relaunch a live-money executor unprompted. The registry's schema has
# no manual-only flag (every entry carries a launch command the
# watchdog executes), so the executor is excluded from the registry
# entirely and the exclusion is documented in README.md. A human
# starts this script, in the mode they intend, after arming (for live)
# through the two-key lock in config.py.
#
# flock single-instance guard; restarts the executor on crash until
# it exits cleanly (writes EXECUTOR_DONE) or $EXEC_HARD_STOP (epoch
# seconds) passes. Default mode is shadow; live mode additionally
# requires the arm — the executor itself refuses otherwise.
cd "$(dirname "$0")"
exec 9>"$PWD/.nba_executor_supervisor.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_executor: another instance holds the lock; exiting" >> nba_executor.log
  exit 0
fi
rm -f EXECUTOR_DONE
MODE="${NBA_EXEC_MODE:-shadow}"
GAMES_FILE="${NBA_EXEC_GAMES_FILE:?set NBA_EXEC_GAMES_FILE to the slate games json}"
while true; do
  ~/.build1-venv/bin/python nba_executor.py --games-file "$GAMES_FILE" --mode "$MODE" >> nba_executor.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] nba executor exited rc=$rc" >> nba_executor.log
  if [ $rc -eq 0 ]; then
    touch EXECUTOR_DONE
    break
  fi
  if [ -n "$EXEC_HARD_STOP" ] && [ "$(date +%s)" -gt "$EXEC_HARD_STOP" ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> nba_executor.log
    break
  fi
  if [ $rc -eq 2 ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: executor refused to start (not armed); not retrying" >> nba_executor.log
    break
  fi
  sleep 10
done
