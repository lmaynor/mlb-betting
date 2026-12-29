#!/usr/bin/env python3
"""Equivalence check: consolidated p_ref vs standalone-scorer p_ref.

MOD-35 Q5 consolidation verification (C1). Compares the p_ref column the
consolidated scorer appends to a banked slate against the p_ref the standalone
sog_refinement2_model.py scorer produced on the SAME slate. This script does
not score anything and does not import either scorer: it only joins two
tables on the row key and reports differences. It reads local files only.

The check passes only if (a) both sides carry the same key set (no row in
one and not the other), (b) no NaN is present on one side and a number on the
other, and (c) the maximum absolute difference is <= atol. The default atol is
0.0 (exact): the registry attests the standalone scorer reloads and rescores
EXACT (max diff 0.0 on 15,515 rows), so the same code path on the same params
should reproduce bit-for-bit. Pass --atol to state a looser precision, and the
report must then quote that value.

CLI:
  check_p_ref_equivalence.py --consolidated A.parquet --standalone B.parquet
      [--col-a p_over_ref] [--col-b p_ref] [--keys game_id player_id line]
      [--atol 0.0]
Exit code 0 on pass, 1 on fail, 2 on usage or input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_KEYS = ("game_id", "player_id", "line")


def compare_p_ref(a: pd.DataFrame, b: pd.DataFrame, *,
                  col_a: str = "p_over_ref", col_b: str = "p_ref",
                  keys=DEFAULT_KEYS, atol: float = 0.0) -> dict:
    """Return a result dict; result["passes"] is the verdict."""
    keys = list(keys)
    for name, df, col in (("consolidated", a, col_a),
                          ("standalone", b, col_b)):
        missing = [c for c in keys + [col] if c not in df.columns]
        if missing:
            raise ValueError(f"{name} frame lacks columns {missing}")
        if df.duplicated(keys).any():
            n = int(df.duplicated(keys).sum())
            raise ValueError(f"{name} frame has {n} duplicate keys")
    left = a[keys + [col_a]].rename(columns={col_a: "_a"})
    right = b[keys + [col_b]].rename(columns={col_b: "_b"})
    m = left.merge(right, on=keys, how="outer", indicator=True)
    only_a = int((m["_merge"] == "left_only").sum())
    only_b = int((m["_merge"] == "right_only").sum())
    both = m[m["_merge"] == "both"]
    nan_a = both["_a"].isna()
    nan_b = both["_b"].isna()
    nan_mismatch = int((nan_a != nan_b).sum())
    comparable = both[~nan_a & ~nan_b]
    diff = (comparable["_a"].astype(float)
            - comparable["_b"].astype(float)).abs()
    max_abs = float(diff.max()) if len(diff) else float("nan")
    n_over = int((diff > atol).sum())
    passes = (only_a == 0 and only_b == 0 and nan_mismatch == 0
              and len(comparable) > 0 and n_over == 0)
    return {
        "passes": bool(passes),
        "atol": float(atol),
        "rows_consolidated": int(len(a)),
        "rows_standalone": int(len(b)),
        "rows_matched": int(len(both)),
        "rows_compared": int(len(comparable)),
        "only_in_consolidated": only_a,
        "only_in_standalone": only_b,
        "nan_mismatch": nan_mismatch,
        "max_abs_diff": max_abs,
        "rows_over_atol": n_over,
    }


def _read(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--consolidated", required=True, type=Path)
    ap.add_argument("--standalone", required=True, type=Path)
    ap.add_argument("--col-a", default="p_over_ref")
    ap.add_argument("--col-b", default="p_ref")
    ap.add_argument("--keys", nargs="+", default=list(DEFAULT_KEYS))
    ap.add_argument("--atol", type=float, default=0.0)
    args = ap.parse_args(argv)
    try:
        res = compare_p_ref(_read(args.consolidated), _read(args.standalone),
                            col_a=args.col_a, col_b=args.col_b,
                            keys=args.keys, atol=args.atol)
    except (ValueError, OSError) as e:
        print(f"input error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res, indent=1))
    return 0 if res["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
