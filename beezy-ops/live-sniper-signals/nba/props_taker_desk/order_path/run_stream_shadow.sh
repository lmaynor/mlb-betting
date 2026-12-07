#!/bin/bash
# OPS-87 Trim 2 — launcher for the streaming executor feed supervisor
# (SHADOW ONLY: stream_supervisor.py's only executor entry point is
# prop_executor.run_dry against a RecordingClient; it submits nothing
# and refuses to start if the live arm is present). flock
# single-instance guard. Deliberately NO restart loop: this is a
# bounded shadow run that stops when parity is proven (the supervisor
# also self-limits via --max-runtime-s and the STOP file in its work
# dir). Not registered for watchdog relaunch.
cd "$(dirname "$0")"
exec 9>"$PWD/stream_shadow.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_stream_shadow: another instance holds the lock; exiting" >> stream_shadow.log
  exit 0
fi
exec ~/.build1-venv/bin/python stream_supervisor.py --mode tail "$@" >> stream_shadow.log 2>&1
