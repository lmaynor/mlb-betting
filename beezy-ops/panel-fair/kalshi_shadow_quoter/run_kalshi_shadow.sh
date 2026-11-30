#!/bin/bash
# Supervisor for the Kalshi SHADOW quoter (panel-fair, RUL-20261129).
#
# PAPER ONLY -- READ THIS BEFORE RESTARTING ANYTHING BY HAND:
# quoter.py computes and logs paper quotes and simulated fills. It
# constructs NO order-capable client, holds NO credentials, and
# cannot submit anything to any venue; its inputs are local banked
# files (BestBook stream bank, our Kalshi book tapes, the ESPN
# events bank), all read-only. This supervisor exists so the paper
# shadow survives crashes during the Nov 30 slate; it is NOT a
# trading process and must never be treated as one. It is
# deliberately NOT registered in the beezy fleet registry.
#
# flock single-instance guard; restart on crash; the quoter exits
# rc=0 when every tracked event is finished (or at QUOTER_END_EPOCH,
# default start + 30h), and this loop then ends.
cd "$(dirname "$0")"
exec 9>"$PWD/.kalshi_shadow.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_kalshi_shadow: another instance holds the lock; exiting" >> logs/quoter.log
  exit 0
fi
mkdir -p logs
while true; do
  "$HOME/.build1-venv/bin/python" quoter.py >> logs/quoter.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] kalshi shadow quoter exited rc=$rc" >> logs/quoter.log
  if [ $rc -eq 0 ]; then
    break
  fi
  sleep 15
done
