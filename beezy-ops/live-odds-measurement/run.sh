#!/bin/bash
# Supervisor for the live-odds measurement poller: restart on crash until the
# poller exits cleanly (writes DONE) or the hard stop passes.
cd "$(dirname "$0")"
rm -f DONE
while true; do
  python3 poller.py >> poller.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] poller exited rc=$rc" >> poller.log
  if [ $rc -eq 0 ]; then
    touch DONE
    break
  fi
  # stop restarting after 07:30 UTC Nov 30 regardless
  if [ "$(date -u +%s)" -gt 1796023800 ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past restart window, giving up" >> poller.log
    break
  fi
  sleep 20
done
