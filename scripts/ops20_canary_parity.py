#!/usr/bin/env python3
"""OPS-20 nightly canary: re-price a fixed 50-row slice of the banked
walk-forward table through the serving path's own probability transform and
fail on drift beyond tolerance (default 1e-6).

    python scripts/ops20_canary_parity.py --bank ~/workspace/ops20-wf-bank --family nhl_saves

Exit code 0 = parity holds, 1 = drift detected (or no slice available).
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPS-20 walk-forward bank canary parity check.")
    parser.add_argument("--bank", required=True, help="Bank root directory")
    parser.add_argument("--family", default="nhl_saves")
    parser.add_argument("--n", type=int, default=50)
    parser.add_argument("--tol", type=float, default=1e-6)
    args = parser.parse_args(argv)
    main_df, side_df, _ = WB.read_bank(args.bank, args.family)
    result = WB.canary_check(main_df, side_df, n=args.n, tol=args.tol)
    print(json.dumps(result, indent=1, default=str))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
