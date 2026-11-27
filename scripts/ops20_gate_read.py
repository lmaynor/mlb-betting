#!/usr/bin/env python3
"""OPS-20 gate-read demonstration: reproduce a known NHL saves grading figure
from the banked walk-forward table as a pure lookup (no source files read).

Default window = the Nov 24, 2026 probability-gap memo's population
(paper-track settled days Nov 2-23): n 305, model log-loss 0.69551, market
log-loss 0.69219, blend c 0.909 (t 1.55), bias -7.1pp.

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

EXPECTED = {"n": 305, "logloss_model": 0.69551, "logloss_market": 0.69219,
            "blend_c": 0.909, "blend_t": 1.55, "bias_model_pp": -7.1}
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
