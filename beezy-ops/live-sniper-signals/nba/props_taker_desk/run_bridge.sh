#!/usr/bin/env bash
# Supervisor for the same-day probability bridge (bridge.py --daemon).
# Same flock single-instance pattern as run_props_taker_desk.sh.
# Hard stop lives inside bridge.py (2026-12-02T06:00Z); this loop
# restarts the daemon on crash until the daemon writes bridge.done.
set -u
cd "$(dirname "$0")"
PY="${PY:-$HOME/.build1-venv/bin/python}"
LOCK=bridge/.supervisor.lock
DONE=bridge/bridge.done
mkdir -p bridge
exec 9>"$LOCK"
if ! flock -n 9; then
  echo "$(date -u +%FT%TZ) another bridge supervisor holds the lock; exiting" >&2
  exit 0
fi
echo "$(date -u +%FT%TZ) bridge supervisor start (pid $$)"
while [ ! -f "$DONE" ]; do
  "$PY" bridge.py --daemon >> bridge/daemon.out 2>&1
  rc=$?
  echo "$(date -u +%FT%TZ) bridge daemon exited rc=$rc"
  [ -f "$DONE" ] && break
  sleep 20
done
echo "$(date -u +%FT%TZ) bridge supervisor done"
