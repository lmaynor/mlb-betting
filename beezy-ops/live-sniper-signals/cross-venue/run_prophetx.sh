#!/bin/bash
# Supervisor for the ProphetX in-play recorder: restart on crash until hard
# stop 2026-11-30T08:00:00Z (epoch 1796025600). Credentials are fetched from
# Secret Manager into this process's environment only; never written to disk.
# The recorder's client runs in production-readonly mode (no order routes).
cd "$(dirname "$0")"
export PROPHETX_ACCESS_KEY="$(~/google-cloud-sdk/bin/gcloud secrets versions access latest --secret=prophetx-access-key --project=concrete-crow-445205-m4 2>/dev/null)"
export PROPHETX_SECRET_KEY="$(~/google-cloud-sdk/bin/gcloud secrets versions access latest --secret=prophetx-secret-key --project=concrete-crow-445205-m4 2>/dev/null)"
if [ -z "$PROPHETX_ACCESS_KEY" ] || [ -z "$PROPHETX_SECRET_KEY" ]; then
  echo "[$(date -u +%FT%TZ)] supervisor: FAILED to load ProphetX secrets" >> prophetx_recorder.log
  exit 1
fi
while true; do
  ~/.build1-venv/bin/python prophetx_recorder.py >> prophetx_recorder.log 2>&1
  rc=$?
  echo "[$(date -u +%FT%TZ)] prophetx recorder exited rc=$rc" >> prophetx_recorder.log
  if [ "$(date -u +%s)" -gt 1796025600 ]; then
    echo "[$(date -u +%FT%TZ)] supervisor: past hard stop, giving up" >> prophetx_recorder.log
    break
  fi
  sleep 10
done
