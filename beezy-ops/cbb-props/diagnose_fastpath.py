"""Diagnose the 984 extra fast-path consensus rows + manifest-span and
zero-row verification against the local mirror (BNK-21 QA)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BEEZY = Path("/home/hatch/workspace/beezy")
sys.path.insert(0, str(BEEZY / "backtest-frame"))
sys.path.insert(0, str(HERE))
import extract_bp as X  # noqa: E402
import extract_cbb_props as E  # noqa: E402
from finish_rebounds_fast import prop_consensus_fast  # noqa: E402

# ---- manifest-span + zero-row verification from the mirror
for mkt, manifest_rows, manifest_zero in [("points", 676_137, 195), ("rebounds", 516_117, 320)]:
    df = E.load_series(mkt)
    span = df[df["date"].astype(str) <= "2026-11-26"]
    dates_with_rows = df["date"].nunique()
    print(f"{mkt}: total rows {len(df)}; rows on manifest span (<=2026-11-26) {len(span)} "
          f"(manifest {manifest_rows}, match={len(span) == manifest_rows}); "
          f"dates with rows {dates_with_rows}; files {E.COVERAGE.get(f'{mkt}_mirror_files')}; "
          f"zero-row files measured {937 - dates_with_rows} (manifest says {manifest_zero} of 932); "
          f"date range {df['date'].min()}..{df['date'].max()}")

# ---- anti-join: fast rows not in shipped points frame
df = E.load_series("points")
fast = []
for snap, sub in [("close", X.close_rows(df)), ("open", df[df["is_open"] == True].copy())]:  # noqa: E712
    if snap == "open":
        sub = sub.drop_duplicates(subset=["event_id", "player_id", "line", "book_id", "side", "is_open"])
    cc = prop_consensus_fast(sub, ["event_id", "player_id"])
    cc["snapshot"] = snap
    fast.append(cc)
fast = pd.concat(fast, ignore_index=True)
shipped = pd.read_parquet(HERE / "cbb_prices_points.parquet")
key = ["event_id", "player_id", "line", "snapshot"]
extra = fast.merge(shipped[key].drop_duplicates(), on=key, how="left", indicator=True)
extra = extra[extra["_merge"] == "left_only"]
print(f"fast rows {len(fast)}, shipped {len(shipped)}, extra fast rows {len(extra)}")
print("extra by snapshot:", extra["snapshot"].value_counts().to_dict())
print("extra line describe:", extra["line"].describe().to_dict())
print("extra n_books:", extra["n_books"].value_counts().to_dict())
print(extra.head(8).to_string())

# where do the extra groups come from in the raw? inspect one extra group
if len(extra):
    e0 = extra.iloc[0]
    raw_grp = df[(df["event_id"] == e0["event_id"]) & (df["player_id"] == e0["player_id"]) &
                 (df["line"] == e0["line"]) & (df["is_open"] == (e0["snapshot"] == "open"))]
    print("raw rows for first extra group:")
    print(raw_grp[["book", "book_kind", "side", "line", "odds", "is_open"]].to_string())

# ---- rebounds frame sanity
reb = pd.read_parquet(HERE / "cbb_prices_rebounds.parquet")
print("rebounds cons rows:", len(reb), "| NaN line:", int(reb["line"].isna().sum()),
      "| NaN cons_p:", int(reb["cons_p_over"].isna().sum()))
cl = reb[reb["snapshot"] == "close"]
print("rebounds close: mean cons_p_over", float(cl["cons_p_over"].mean()),
      "| mean realized (joined pg)", float(cl.drop_duplicates(["event_id", "player_id"])["realized"].mean()))
pts = pd.read_parquet(HERE / "cbb_prices_points.parquet")
clp = pts[pts["snapshot"] == "close"]
print("points close: mean cons_p_over", float(clp["cons_p_over"].mean()),
      "| mean realized (joined pg)", float(clp.drop_duplicates(["event_id", "player_id"])["realized"].mean()))
