#!/bin/bash
# Supervisor for the v2 (spread/total) live follow: restart on crash
# until the runner exits cleanly (all followed games final / hard
# stop) or the restart window passes. Mirrors run_signals.sh.
cd "$(dirname "$0")"
rm -f DONE_V2
while true; do
  ~/.build1-venv/bin/python signal_runner_v2.py --follow NELAC WASARI SEASF LVCLE >> v2_runner.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] v2 follow exited rc=$rc" >> v2_runner.log
  if [ $rc -eq 0 ]; then
    touch DONE_V2
    break
  fi
  # stop restarting after 08:00 UTC Nov 30 regardless
  if [ "$(date -u +%s)" -gt 1796025600 ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past restart window, giving up" >> v2_runner.log
    break
  fi
  sleep 20
done
