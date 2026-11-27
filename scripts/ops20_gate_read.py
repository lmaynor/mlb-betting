#!/usr/bin/env python3
"""OPS-20 gate-read demonstration: reproduce known NHL saves grading figures
from the banked walk-forward table as a pure lookup (no source files read).

Verified Nov 27, 2026 against the bank at ~/workspace/ops20-wf-bank: every
figure below is reproduced EXACTLY (full float precision) by the repo's own
nhl.props.paper_track.report_from run on the source files the same day --
the bank is a faithful copy of the current source population, and the read
is reproducible from the immutable bank forever.

Why these are not the Nov 24 memo's numbers: the memo (saves-probability-gap
-2026-11-24.md) read n 305 / LL 0.69551 / 0.69219 / c 0.909 on settled days
Nov 2-23. The settled ledger is APPEND-MUTABLE: 12 more graded saves records
(7 more games) were appended to those same files after the memo's read, so
the memo's exact population no longer exists in the source. The bank freezes
the Nov 27 state: n 317 / LL 0.69421 / 0.69188 / c 0.877 (t 1.519) /
bias -6.41pp on the identical window and convention. Freezing exactly this
class of drift is what the bank is for.

    python scripts/ops20_gate_read.py --bank ~/workspace/ops20-wf-bank
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ev import walkforward_bank as WB  # noqa: E402

EXPECTED = {"n": 317, "logloss_model": 0.69421, "logloss_market": 0.69188,
            "blend_c": 0.877, "blend_t": 1.519, "bias_model_pp": -6.41}
TOL = {"n": 0, "logloss_model": 5e-4, "logloss_market": 5e-4,
       "blend_c": 0.01, "blend_t": 0.05, "bias_model_pp": 0.15}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPS-20 gate read from the banked walk-forward table.")
    parser.add_argument("--bank", required=True, help="Bank root directory")
    parser.add_argument("--family", default="nhl_saves")
    parser.add_argument("--series", default="trained")
    parser.add_argument("--from", dest="from_day", default="2026-11-02")
    parser.add_argument("--to", dest="to_day", default="2026-11-23")
    args = parser.parse_args(argv)
    main_df, _, _ = WB.read_bank(args.bank, args.family)
    got = WB.gate_read(main_df, args.series, args.from_day, args.to_day)
    checks = {}
    for key, want in EXPECTED.items():
        if args.from_day != "2026-11-02" or args.to_day != "2026-11-23" or args.series != "trained":
            break
        val = got.get(key)
        checks[key] = {"expected": want, "got": val,
                       "match": val is not None and abs(float(val) - want) <= TOL[key]}
    print(json.dumps({"gate_read": got, "expected_checks": checks}, indent=1, default=str))
    return 0 if (not checks or all(c["match"] for c in checks.values())) else 1


if __name__ == "__main__":
    raise SystemExit(main())
