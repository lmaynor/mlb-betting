#!/bin/bash
# run-quoter.sh — ExecStart wrapper for kalshi-quoter.service.
# Reads the key ID fetched into tmpfs by kalshi-quoter-secrets.service,
# length-checks it (36 chars; the value is never logged), exports the same
# env contract as the dev-VM fill-test runner, and execs the quoter from
# the release the /opt/kalshi-quoter/current symlink points at.
set -eu

KEY_ID="$(cat /run/kalshi-quoter/key_id)"
if [ "${#KEY_ID}" -ne 36 ]; then
  echo "run-quoter: key id length check failed (got ${#KEY_ID}, expected 36); refusing to start" >&2
  exit 1
fi
export KALSHI_PROD_KEY_ID="$KEY_ID"
export KALSHI_PROD_PRIVATE_KEY_PATH=/run/kalshi-quoter/kalshi-prod-private-key.pem
export KALSHI_PROD_QUOTES_ARMED=1
export KALSHI_RFQ_FILL_TEST_ENABLE=1
export KALSHI_RFQ_LIVE=1
export GCS_BUCKET=concrete-crow-445205-m4-mlb-data
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
export GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4

cd /opt/kalshi-quoter/current
exec /opt/kalshi-quoter/current/.venv/bin/python scripts/kalshi_rfq_fill_test.py live \
  --sizing-mode caps_only_test \
  --quote-ttl-sec 300 \
  --tier-a-per-quote-cap 125 \
  --aggregate-cap 271 \
  --db /var/lib/kalshi-quoter/fill_test_ledger.sqlite \
  --decision-log /var/log/kalshi-quoter/fill_test_decisions.jsonl \
  --decision-log-prefix Kalshi/rfq_fill_test/decisions \
  --espn-base-url https://site.web.api.espn.com
