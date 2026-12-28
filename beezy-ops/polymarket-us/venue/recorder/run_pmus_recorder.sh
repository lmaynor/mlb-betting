#!/usr/bin/env bash
# Polymarket US recorder supervisor (OPS-27, Nov 30, 2026).
# Keyless public market data only; this launcher can never trade:
# the recorder has no key access and no order code. flock
# single-instance guard, mirroring the sibling lanes. The recorder
# itself enforces the 2026-12-16T08:00:00Z hard stop.
set -u
cd "$(dirname "$0")"
exec 9>"$PWD/.recorder.lock"
flock -n 9 || exit 0
exec /home/hatch/workspace/polymarket-us/.venv/bin/python polymarket_us_recorder.py >> polymarket_us_recorder.out 2>&1
