#!/usr/bin/env bash
set -euo pipefail
cd /home/hatch/workspace/beezy/novig-singles-study
exec flock -n /home/hatch/workspace/beezy/novig-singles-study/data/forward_capture/.run.lock \
  /home/hatch/.build1-venv/bin/python -u /home/hatch/workspace/beezy/novig-singles-study/scripts/forward_capture.py \
  >> /home/hatch/workspace/beezy/novig-singles-study/data/forward_capture/capture.log 2>&1
