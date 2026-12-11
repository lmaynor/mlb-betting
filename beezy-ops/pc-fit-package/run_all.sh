#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
fi

.venv/bin/python scripts/job1_blend_refit.py "$@"
.venv/bin/python scripts/job1b_shrink_fit.py "$@"
.venv/bin/python scripts/job2_mask_threshold_fit.py "$@"
