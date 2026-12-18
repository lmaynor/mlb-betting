"""scripts/prophetx_paper_grader.py -- CLI wrapper for MAK-04 ProphetX paper settlement grader.

Paper only. No venue client, no orders, nothing live. Reads simulated fills
from `<clock_home>/fills_ledger.jsonl` and writes normalized settlement rows to
`<clock_home>/settlements.jsonl`.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mlb.execution.prophetx.paper_grader import (  # noqa: E402
    DEFAULT_CLOCK_HOME,
    DEFAULT_MAPPING_PATH,
    DEFAULT_NBA_DATA_DIR,
    grade_paper_clock,
)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Grade simulated ProphetX paper-clock fills into settlements.jsonl.",
    )
    ap.add_argument("--clock-home", default=str(DEFAULT_CLOCK_HOME))
    ap.add_argument("--mapping", default=str(DEFAULT_MAPPING_PATH))
    ap.add_argument("--nba-data-dir", default=str(DEFAULT_NBA_DATA_DIR))
    ap.add_argument("--dry-run", action="store_true", help="Grade and print; write nothing.")
    ap.add_argument("--now", type=float, default=None, help="Epoch float override for current time.")
    args = ap.parse_args(argv)

    try:
        summary = grade_paper_clock(
            clock_home=Path(args.clock_home),
            mapping_path=Path(args.mapping),
            nba_data_dir=Path(args.nba_data_dir),
            dry_run=args.dry_run,
            now=args.now,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"prophetx_paper_grader error: {exc}", file=sys.stderr)
        return 1

    print(summary["line"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
