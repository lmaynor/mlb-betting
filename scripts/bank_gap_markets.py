#!/usr/bin/env python3
"""scripts/bank_gap_markets.py -- guarded production runner for ParlayAPI gap-market capture
(OPS-106): the markets BestBook does not carry and ParlayAPI does -- NBA player_minutes;
NHL player_hits + player_penalty_minutes; NFL player_last_td,
player_rush_tds, player_reception_tds. See nba.odds.gap_capture.

DISABLED BY DEFAULT, same two-gate pattern as scripts/bank_first_scorer.py:
  Without BOTH --execute AND the environment variable GAP_CAPTURE_ENABLED=1 this script
  constructs NO ParlayAPI client, makes ZERO API calls and ZERO storage writes: it prints the
  plan and exits 0. Provisioning (deploy/setup_gap_capture_banking.sh) follows merge; the
  owner's Dec 7, 2026 direction enables every wired market, so the provisioning script sets
  GAP_CAPTURE_ENABLED=1 in the job env.

Usage (plan only -- safe anywhere):
    python3 scripts/bank_gap_markets.py --sport basketball_nba
    python3 scripts/bank_gap_markets.py --sport americanfootball_nfl --snapshot T-30

Trigger (deliberate -- BOTH gates):
    GAP_CAPTURE_ENABLED=1 python3 scripts/bank_gap_markets.py --execute --sport basketball_nba
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # runnable as `python scripts/...` from a checkout

from nba.config import (GAP_CAPTURE_MARKETS, GAP_CAPTURE_OU_MIN_PLAYERS, GAP_CAPTURE_PREFIX,
                        GAP_CAPTURE_WINNER_MIN_OUTCOMES)

log = logging.getLogger("bank_gap_markets")
ENABLE_ENV = "GAP_CAPTURE_ENABLED"
SPORTS = tuple(GAP_CAPTURE_MARKETS)
SNAPSHOTS = ("T-120", "T-30", "T-5")
WORST_CASE = {
    "basketball_nba": "1 per (event x market) per snapshot; NBA ~33/night (1 market)",
    "icehockey_nhl": "1 per (event x market) per snapshot; NHL ~60/night (2 markets)",
    "americanfootball_nfl": "1 per (event x market) per snapshot; NFL ~144/week (3 markets)",
}


def build_plan(sport: str, snapshot: str | None = None) -> dict:
    specs = GAP_CAPTURE_MARKETS[sport]
    return {
        "sport": sport, "markets": [s["key"] for s in specs],
        "shapes": {s["key"]: s["shape"] for s in specs},
        "snapshot": snapshot or "auto (per-event window)",
        "snapshots": list(SNAPSHOTS),
        "completeness_gate": (f"winner >= {GAP_CAPTURE_WINNER_MIN_OUTCOMES} listed outcomes per book; "
                              f"ou >= {GAP_CAPTURE_OU_MIN_PLAYERS} two-sided player lines per book"),
        "target_prefix": f"{GAP_CAPTURE_PREFIX}/{sport}/",
        "worst_case_credits": WORST_CASE[sport],
    }


def format_plan(plan: dict) -> str:
    return "\n".join([
        f"sport: {plan['sport']}",
        f"markets: {', '.join(plan['markets'])}",
        f"snapshot: {plan['snapshot']} (windows T-120 / T-30 / T-5)",
        f"completeness gate: {plan['completeness_gate']}",
        f"target prefix: {plan['target_prefix']}",
        f"worst-case credits: {plan['worst_case_credits']}",
    ])


def execution_allowed(execute_flag: bool, environ) -> tuple:
    """(allowed, reason). BOTH gates are required; the reason names the missing gate."""
    if not execute_flag:
        return False, "no --execute flag"
    if environ.get(ENABLE_ENV) != "1":
        return False, f"{ENABLE_ENV} is not set to 1"
    return True, f"both gates present (--execute and {ENABLE_ENV}=1)"


def main(argv=None, environ=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sport", choices=SPORTS, default="basketball_nba")
    ap.add_argument("--snapshot", choices=SNAPSHOTS, default=None,
                    help="restrict to one snapshot window; default auto-selects per event")
    ap.add_argument("--max-credits", type=int, default=0, help="per-run credit cap (ledger guard)")
    ap.add_argument("--execute", action="store_true",
                    help=f"actually call ParlayAPI + bank. Also requires env {ENABLE_ENV}=1; without both, plan only")
    a = ap.parse_args(argv)
    environ = os.environ if environ is None else environ
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    plan = build_plan(a.sport, a.snapshot)
    print(format_plan(plan))
    allowed, reason = execution_allowed(a.execute, environ)
    if not allowed:
        print(f"mode: PLAN ONLY ({reason}); zero API calls, zero writes. "
              f"To execute: {ENABLE_ENV}=1 python3 scripts/bank_gap_markets.py --execute --sport {a.sport}")
        return 0
    print("mode: EXECUTE (both gates present)")
    from nba.odds.gap_capture import accumulate_gap
    result = accumulate_gap(a.sport, snapshot=a.snapshot, max_credits=a.max_credits)
    print(json.dumps(result, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
