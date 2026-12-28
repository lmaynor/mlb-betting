#!/usr/bin/env python3
"""OPS-62 mapping guard: the per-slate leg of INV-03 (match floor +
canonical dialect + atomic keep-previous). RUL-20261206.

Reads the gated builder's status artifact
(bestbook_mapping_build_status.json, written by build_mapping in
bestbook_query.py) and independently re-scans the live mapping for
dialect leakage. A refused build (gate kept the previous mapping),
a sub-floor match rate, or any non-canonical stamped code is a
0-strike PAGE: consumers are running on an artifact this build
already judged. Silent on a healthy pass.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrity_common import Guard  # noqa: E402

BEEZY = os.path.expanduser("~/workspace/beezy")
EVAL_DIR = os.path.join(BEEZY, "bestbook-eval")
FLOOR = 0.85


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", type=float, default=None)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--eval-dir", default=EVAL_DIR)
    args = ap.parse_args()
    g = Guard("mapping_guard", args.state_dir, args.now, args.dry_run)
    eval_dir = args.eval_dir
    status_path = os.path.join(eval_dir,
                               "bestbook_mapping_build_status.json")
    mapping_path = os.path.join(eval_dir, "bestbook_mapping.json")

    status = None
    if os.path.exists(status_path):
        try:
            status = json.load(open(status_path))
        except Exception:
            status = None
    if status is None:
        g.trip("inv03_no_status",
               "INV-03 no gated mapping build status recorded yet "
               f"({status_path}); the match-floor gate has not run "
               f"since OPS-62 landed", page_after=3)
    else:
        built = status.get("built_utc")
        try:
            age_h = (g.now - datetime.fromisoformat(built).timestamp()) / 3600
        except Exception:
            age_h = None
        if age_h is not None and age_h > 26:
            g.trip("inv03_status_stale",
                   f"INV-03 last gated mapping build is {age_h:.1f}h "
                   f"old; the builder may be down", page_after=2)
        else:
            g.clean("inv03_status_stale")
        if status.get("gate") != "pass" or not status.get("passed"):
            g.trip("inv03_kept_previous",
                   f"INV-03 mapping build REFUSED, previous mapping "
                   f"kept: reason={status.get('reason')} "
                   f"match_rate={status.get('match_rate')} "
                   f"(priced={status.get('priced_nba_events')}, "
                   f"matched={status.get('matched_nba_events')})",
                   page=True)
        elif (status.get("match_rate") is not None
              and status["match_rate"] < FLOOR):
            g.trip("inv03_floor",
                   f"INV-03 match rate {status['match_rate']} below "
                   f"floor {FLOOR} on a passed build (gate "
                   f"inconsistent)", page=True)
        else:
            g.clean("inv03_kept_previous")
            g.clean("inv03_floor")

    # Independent dialect re-scan of the live artifact.
    sys.path.insert(0, eval_dir)
    try:
        import bestbook_query as bq
        mapping = json.load(open(mapping_path))
        violations = []
        for ev_id, e in (mapping.get("by_bb_event") or {}).items():
            if bq._entry_dialect_violation(e) is not None:
                violations.append(ev_id)
        if violations:
            g.trip("inv03_dialect",
                   f"INV-03 canonical dialect violations in the live "
                   f"mapping: {len(violations)} events, e.g. "
                   f"{violations[:3]}", page=True)
        else:
            g.clean("inv03_dialect")
    except FileNotFoundError:
        g.trip("inv03_dialect", f"INV-03 live mapping missing: "
               f"{mapping_path}", page=True)
    except Exception as exc:
        g.trip("inv03_dialect", f"INV-03 dialect scan failed: {exc}",
               page_after=2)
    g.save()
    return 1 if g.trips else 0


if __name__ == "__main__":
    sys.exit(main())
