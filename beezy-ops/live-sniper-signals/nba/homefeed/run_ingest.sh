#!/bin/bash
# Supervisor for the NBA home-feed cloud ingest: flock single-instance
# guard, restart on crash. Infrastructure (no hard stop): it idles
# harmlessly until the owner's home poller connects (Dec 1). Mirror of
# run_nba_live.sh, minus the hard stop. Stop it by killing this script
# and the server, or touch HOMEFEED_INGEST_DONE and kill the server.
cd "$(dirname "$0")"
exec 9>"$PWD/.homefeed_ingest.lock"
if ! flock -n 9; then
  echo "[$(date -u +%FT%TZ)] run_ingest: another instance holds the lock; exiting" >> homefeed_ingest.log
  exit 0
fi
rm -f HOMEFEED_INGEST_DONE
while true; do
  python3 ingest_server.py >> homefeed_ingest.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] ingest exited rc=$rc" >> homefeed_ingest.log
  if [ $rc -eq 0 ]; then
    touch HOMEFEED_INGEST_DONE
    break
  fi
  sleep 5
done
