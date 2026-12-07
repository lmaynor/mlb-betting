#!/usr/bin/env python3
"""OPS-62 settlement guard: INV-08 (settlement completeness and
aging). RUL-20261206. Runs nightly after the OPS-59 capture.

  (a) missing_settlement_rows == 0: every VERIFIED desk fire whose
      slate date is at least 2 days before the run date must have a
      settlement-bank row keyed (date, ticker). Any miss is a
      0-strike PAGE (a bank that silently drops fires is worse than
      no bank).
  (b) aging on UNRESOLVED bank rows: unresolved > 48h past the
      settle window (slate date + 4 days) fails loud (Tier 1);
      rows crossing the 7-day freeze horizon in the last day
      (newly_frozen_7d) PAGE; unresolved older than 7 days as a
      share of the bank above 0.02 PAGEs.

Silent on a healthy pass.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrity_common import Guard  # noqa: E402

BEEZY = os.path.expanduser("~/workspace/beezy")
DESK_DIR = os.path.join(BEEZY, "live-sniper-signals", "nba",
                        "props_taker_desk")
DECISIONS = os.path.join(DESK_DIR, "shadow_decisions.jsonl")
BANK = os.path.join(BEEZY, "settlement-bank", "index.jsonl")


def load_bank(path: str) -> list[dict]:
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="ignore") as f:
            for ln in f:
                try:
                    rows.append(json.loads(ln))
                except Exception:
                    continue
    return rows


def verified_fires(path: str) -> list[tuple[str, str]]:
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", errors="ignore") as f:
        for ln in f:
            if '"VERIFIED"' not in ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if (r.get("verification") or {}).get("outcome") == "VERIFIED":
                out.append((r.get("date"), r.get("ticker")))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None,
                    help="run date YYYY-MM-DD (default: today UTC)")
    ap.add_argument("--now", type=float, default=None)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--decisions", default=DECISIONS)
    ap.add_argument("--bank", default=BANK)
    args = ap.parse_args()
    g = Guard("settlement_guard", args.state_dir, args.now, args.dry_run)
    from datetime import datetime, timezone
    run_date = (date.fromisoformat(args.date) if args.date else
                datetime.fromtimestamp(g.now, timezone.utc).date())

    bank_rows = load_bank(args.bank)
    bank_keys = {(r.get("date"), r.get("ticker")) for r in bank_rows}

    # (a) completeness
    cutoff = run_date - timedelta(days=2)
    missing = [(d, t) for (d, t) in verified_fires(args.decisions)
               if d and date.fromisoformat(d) <= cutoff
               and (d, t) not in bank_keys]
    if missing:
        g.trip("inv08_missing",
               f"INV-08 missing settlement rows: {len(missing)} "
               f"VERIFIED fires settled by {cutoff} absent from the "
               f"bank, e.g. {missing[:3]}", page=True)
    else:
        g.clean("inv08_missing")

    # (b) aging
    unres = [r for r in bank_rows if r.get("outcome") == "UNRESOLVED"]
    def age(r):
        try:
            return (run_date - date.fromisoformat(r["date"])).days
        except Exception:
            return 0
    gt48 = [r for r in unres if age(r) >= 4]
    if gt48:
        g.trip("inv08_unresolved_gt48h",
               f"INV-08 {len(gt48)} UNRESOLVED rows past the 48h "
               f"settle window, e.g. "
               f"{[(r.get('date'), r.get('ticker')) for r in gt48[:3]]}",
               page_after=99)  # Tier 1 only, never pages
    else:
        g.clean("inv08_unresolved_gt48h")
    newly = [r for r in unres if 7 < age(r) <= 8]
    if newly:
        g.trip("inv08_newly_frozen",
               f"INV-08 {len(newly)} rows crossed the 7-day freeze "
               f"horizon still UNRESOLVED, e.g. "
               f"{[(r.get('date'), r.get('ticker')) for r in newly[:3]]}",
               page=True)
    else:
        g.clean("inv08_newly_frozen")
    old = [r for r in unres if age(r) > 7]
    share = (len(old) / len(bank_rows)) if bank_rows else 0.0
    if share > 0.02:
        g.trip("inv08_unresolved_share",
               f"INV-08 unresolved-over-7d share {share:.3f} > 0.02 "
               f"({len(old)}/{len(bank_rows)} bank rows)", page=True)
    else:
        g.clean("inv08_unresolved_share")
    g.save()
    return 1 if g.trips else 0


if __name__ == "__main__":
    sys.exit(main())
