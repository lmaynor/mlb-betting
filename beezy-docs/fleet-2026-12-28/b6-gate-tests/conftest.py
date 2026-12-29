"""B6 gate-proofing tests: shared path setup.

These tests are NEW FILES that import the LIVE code read-only. They never modify it.
Point B6_LIVE_DIR at a checkout of
  origin/beezy-ops/ops-223-mak02-nearfair-participation-live   (tip 7dad7311)
e.g.  git worktree add --detach /tmp/b6live origin/beezy-ops/ops-223-mak02-nearfair-participation-live
and run:  B6_LIVE_DIR=/tmp/b6live python -m pytest <this dir> -p no:cacheprovider

Optional real-evidence inputs (read-only copies from GCS, never committed):
  B6_DATA_DIR/kalshi_props.json   <- gs://concrete-crow-445205-m4-mlb-data/OwnBettor/mapping/kalshi_props.json
  B6_DATA_DIR/probe/**/*.jsonl    <- gs://concrete-crow-445205-m4-mlb-data/Kalshi/probe/
Tests that need them skip (visibly) when absent.
"""
import os
import sys

LIVE = os.environ.get("B6_LIVE_DIR")
if not LIVE:
    raise RuntimeError("set B6_LIVE_DIR to a checkout of the live code branch (see conftest docstring)")
PKG = os.path.join(LIVE, "beezy-ops", "mak02-participation")
TESTS = os.path.join(PKG, "tests")
for p in (TESTS, PKG, LIVE):
    if p not in sys.path:
        sys.path.insert(0, p)

DATA_DIR = os.environ.get("B6_DATA_DIR")
