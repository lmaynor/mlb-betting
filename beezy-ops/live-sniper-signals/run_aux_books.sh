#!/bin/bash
# Supervisor for the auxiliary spread/total books poller: restart on
# crash until the poller exits cleanly (LVCLE final / hard stop) or the
# restart window passes. Mirrors the measurement poller's run.sh.
cd "$(dirname "$0")"
rm -f DONE_AUX_BOOKS
while true; do
  ~/.build1-venv/bin/python aux_books_poller.py >> aux_books.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] aux books poller exited rc=$rc" >> aux_books.log
  if [ $rc -eq 0 ]; then
    touch DONE_AUX_BOOKS
    break
  fi
  # stop restarting after 08:00 UTC Nov 30 regardless
  if [ "$(date -u +%s)" -gt 1796025600 ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past restart window, giving up" >> aux_books.log
    break
  fi
  sleep 20
done
