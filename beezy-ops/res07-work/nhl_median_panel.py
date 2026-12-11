"""RES-07: median-book price panel for NHL BettingPros stats.

Mirrors mlb_core.odds.bettingpros_loader.consensus_from_long exactly through the
modal-line selection (same quote filters, dedup, modal line, >=3 two-sided books),
then additionally aggregates the MEDIAN decimal price per side across the two-sided
books at that line. Output key: (game_date, player_norm, line) -> med_over_dec,
med_under_dec, n_books. game_date is derived exactly as the loader does
(ET date of `scheduled`, fallback the file `date`).
"""
from __future__ import annotations

import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-main")
from mlb_core.odds import bettingpros_loader as L  # noqa: E402
from mlb_core.odds.utils import american_to_decimal  # noqa: E402

BP_DIR = "/home/hatch/workspace/beezy/res07-work/data/nhlroot/bp"
OUT_DIR = "/home/hatch/workspace/beezy/res07-work/out"


def median_panel(slug: str) -> pd.DataFrame:
    files = sorted(glob.glob(os.path.join(BP_DIR, slug, "*.parquet")))
    ld = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    d = L.filter_reference_quotes(ld)
    d = d.assign(stat=slug)  # one market per file set; the loader derives stat from `market` the same way
    d = d.assign(player_norm=d["player"].astype(str).map(L.norm_name))
    d = d[d["player_norm"] != ""]
    pid = pd.to_numeric(d["player_id"], errors="coerce")
    d = d.assign(pkey=np.where(pid.notna(), pid.astype("Int64").astype(str), "n:" + d["player_norm"]))
    d = d.assign(event_key=d["event_id"].astype(str))
    gkey = ["event_key", "pkey", "stat"]
    qkey = gkey + ["line", "book_id", "side_n"]
    d = d.sort_values("ts_updated", kind="mergesort", na_position="first").drop_duplicates(qkey, keep="last")
    wide = d.pivot_table(index=gkey + ["line", "book_id"], columns="side_n", values="odds", aggfunc="last")
    for s in ("over", "under"):
        if s not in wide.columns:
            wide[s] = np.nan
    wide = wide.dropna(subset=["over", "under"]).reset_index()
    wide["fair_over"] = L._fair_over(wide["over"], wide["under"])
    wide["dec_over"] = wide["over"].map(american_to_decimal)
    wide["dec_under"] = wide["under"].map(american_to_decimal)
    per_line = wide.groupby(gkey + ["line"], sort=False).agg(
        n_books=("book_id", "nunique"), med_p=("fair_over", "median")).reset_index()
    per_line["dist_half"] = (per_line["med_p"] - 0.5).abs()
    per_line = per_line.sort_values(gkey + ["n_books", "dist_half", "line"],
                                    ascending=[True] * 3 + [False, True, True], kind="mergesort")
    modal = per_line.drop_duplicates(gkey, keep="first")
    modal = modal[modal["n_books"] >= 3]
    w = wide.merge(modal[gkey + ["line"]], on=gkey + ["line"], how="inner")
    grp = w.groupby(gkey, sort=False)
    out = grp.agg(line=("line", "first"), n_books=("book_id", "nunique"),
                  med_over_dec=("dec_over", "median"), med_under_dec=("dec_under", "median")).reset_index()
    # descriptors: game_date + player_norm from the quotes behind the chosen line (loader's recipe)
    at_line = d.merge(out[gkey + ["line"]], on=gkey + ["line"], how="inner")
    desc = at_line.sort_values("ts_updated", kind="mergesort").drop_duplicates(gkey, keep="last")[
        gkey + ["player_norm", "player", "scheduled", "date"]]
    out = out.merge(desc, on=gkey, how="left")
    sched = L._utc(out["scheduled"])
    et = sched.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    out["game_date"] = et.where(sched.notna(), out["date"].astype(str).str[:10])
    return out[["game_date", "player_norm", "player", "line", "med_over_dec", "med_under_dec", "n_books"]]


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    for slug in ("saves", "goals", "assists", "points", "shots"):
        p = median_panel(slug)
        p.to_parquet(os.path.join(OUT_DIR, f"nhl_median_{slug}.parquet"), index=False)
        print(slug, len(p), "props with median prices")
