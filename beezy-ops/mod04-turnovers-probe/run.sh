#!/bin/bash
# MOD-04 turnovers probe daily runner. Idempotent: safe to re-run.
# Window guard: only probes 2026-11-25 .. 2026-12-03 (covers the 7 game
# days Nov 25, 27, 28, 29, 30, Dec 1, Dec 2 plus the Dec 3 read morning).
set -u
cd "$(dirname "$0")"
TODAY=$(TZ=America/Chicago date +%F)
if [[ "$TODAY" < "2026-11-25" || "$TODAY" > "2026-12-03" ]]; then
  echo "$(date -u +%FT%TZ) outside probe window ($TODAY); skipping" >> probe.log
  exit 0
fi
export GOOGLE_APPLICATION_CREDENTIALS="$HOME/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"
export GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4
"$HOME/workspace/.minutes-venv/bin/python" probe.py --date "$TODAY" >> probe.log 2>&1
echo "$(date -u +%FT%TZ) run for $TODAY exit=$?" >> probe.log
