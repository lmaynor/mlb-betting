#!/bin/bash
# Supervisor for the paper signal runner: restart on crash until the
# runner exits cleanly (all followed games final / hard stop) or the
# restart window passes. Mirrors the measurement poller's run.sh.
cd "$(dirname "$0")"
rm -f DONE_SIGNALS
while true; do
  ~/.build1-venv/bin/python signal_runner.py --follow BALHOU NELAC WASARI SEASF LVCLE >> runner.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] signal runner exited rc=$rc" >> runner.log
  if [ $rc -eq 0 ]; then
    touch DONE_SIGNALS
    break
  fi
  # stop restarting after 08:00 UTC Nov 30 regardless
  if [ "$(date -u +%s)" -gt 1796025600 ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past restart window, giving up" >> runner.log
    break
  fi
  sleep 20
done
