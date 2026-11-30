#!/bin/bash
# BNK-13 backfill drip: one bounded chunk per invocation (driven by cron).
# Pace: <=150 BettingPros requests per chunk, one chunk per 30 min cron tick,
# >=0.85s between requests enforced inside runner.py. Adjust pace ONLY here
# (BNK13_MAX_REQUESTS) or in the cron interval.
cd /home/hatch/workspace/beezy/bnk13-backfill || exit 1
export GCS_BUCKET=concrete-crow-445205-m4-mlb-data
export GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4
export GOOGLE_APPLICATION_CREDENTIALS=/home/hatch/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json
export PYTHONPATH=/home/hatch/workspace/mlb-betting-fixes
export BNK13_MAX_REQUESTS=150
export BNK13_MAX_UNITS=80
export BNK13_MAX_SECONDS=600
mkdir -p logs
/home/hatch/workspace/.minutes-venv/bin/python runner.py >> logs/chunks.log 2>&1
echo "chunk exit=$? at $(date -u +%FT%TZ)" >> logs/chunks.log
