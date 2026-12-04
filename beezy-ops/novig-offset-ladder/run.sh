#!/usr/bin/env bash
# MAK-01 Novig offset ladder PAPER runner launcher.
# flock-guarded single instance, same pattern as the forward captures.
# Paper credentials come from ~/.novig/paper.env (mode 600, outside the workspace);
# no live credential is read anywhere in this build.
set -u
cd "$(dirname "$0")"
exec 9>"$PWD/ladder.lock"
if ! flock -n 9; then
  echo "$(date -u +%FT%TZ) another ladder runner holds the lock; exiting" >> logs/runner.log
  exit 0
fi
set -a
# shellcheck disable=SC1091
. "$HOME/.novig/paper.env"
set +a
export GOOGLE_APPLICATION_CREDENTIALS="$HOME/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"
export GOOGLE_CLOUD_PROJECT="concrete-crow-445205-m4"
export MLB_GCS_BUCKET="concrete-crow-445205-m4-mlb-data"
mkdir -p logs
echo "$(date -u +%FT%TZ) ladder runner starting (pid $$)" >> logs/runner.log
# Absolute script path: the watchdog cron finds the runner with
# pgrep -f "novig-offset-ladder/runner.py", which only matches when the process
# command line carries the full path (a bare "runner.py" argv is invisible to it).
exec "$HOME/workspace/.pra-venv/bin/python" "$PWD/runner.py" >> logs/runner.log 2>&1
