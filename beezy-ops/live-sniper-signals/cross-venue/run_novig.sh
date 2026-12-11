#!/bin/bash
# Supervisor for the Novig in-play recorder: restart on crash until hard stop
# 2026-11-30T08:00:00Z (epoch 1796025600). Read-only public API; no keys.
cd "$(dirname "$0")"
while true; do
  ~/.build1-venv/bin/python novig_recorder.py >> novig_recorder.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] novig recorder exited rc=$rc" >> novig_recorder.log
  if [ "$(date -u +%s)" -gt 1796025600 ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> novig_recorder.log
    break
  fi
  sleep 10
done
