#!/usr/bin/env bash
set -euo pipefail
cd /home/hatch/workspace/beezy/kalshi-singles-study
exec flock -n /home/hatch/workspace/beezy/kalshi-singles-study/data/forward_capture/.run.lock \
  /home/hatch/.build1-venv/bin/python -u /home/hatch/workspace/beezy/kalshi-singles-study/scripts/forward_capture.py \
  >> /home/hatch/workspace/beezy/kalshi-singles-study/data/forward_capture/capture.log 2>&1
