#!/usr/bin/env python3
"""Quick quantitative check for remaining systems in scope:
  - NBA games (KXNBAGAME, KXNBASPREAD, KXNBATOTAL) in Kalshi/probe + witness.db
  - MOD-02 nonzero-c NBA families (rebounds, threes, points, pra, blocks) on Nov 22-23
  - NHL skater props (KXNHLPTS, KXNHLAST, KXNHLGOAL) vs Nov 25-26 BettingPros
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/beezy/kalshi-singles-study/scripts")
import retrospective_live_bbo as rlb

DATA_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/data")
OUT_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/outputs")


def main():
    out = {}

    # 1. Game lines in Kalshi/probe (Nov 22-23) vs witness.db
    probe = pd.read_parquet(DATA_DIR / "kalshi_probe_nov22_23.parquet")
    games_p = probe[probe["series"].isin(["KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL"]) & (probe["in_window"] == True)].copy()
    g_stats = {}
    for ser, g in games_p.groupby("series"):
        two_s = g["best_bid"].notna() & g["best_ask"].notna() & (g["best_bid"] > 0.01) & (g["best_ask"] < 0.99)
        spr = (g.loc[two_s, "best_ask"] - g.loc[two_s, "best_bid"]) * 100.0
        g_stats[ser] = {
            "n_snaps": int(len(g)),
            "n_tickers": int(g["ticker"].nunique()),
            "two_sided_pct": round(100.0 * float(two_s.mean()), 1),
            "median_spread_c": round(float(spr.median()), 2) if len(spr) else None,
            "pct_spread_ge_5c": round(100.0 * float((spr >= 5.0).mean()), 1) if len(spr) else 0.0,
            "median_ask_size_contracts": round(float(g["ask_size_contracts"].median()), 1),
        }
    out["nba_games_probe"] = g_stats

    # Witness feed DB summary
    wdb_p = Path("/home/hatch/workspace/beezy/witness-feed/witness.db")
    if wdb_p.exists():
        con = sqlite3.connect(f"file:{wdb_p}?mode=ro", uri=True)
        tbls = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        w_sum = {}
        for t in tbls:
            cnt = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            w_sum[t] = cnt
        if "witness_rows" in tbls:
            dfw = pd.read_sql("SELECT league, COUNT(*) n, MIN(game_date) dmin, MAX(game_date) dmax FROM witness_rows GROUP BY league", con)
            w_sum["by_league"] = dfw.to_dict(orient="records")
        con.close()
        out["witness_feed_db"] = w_sum

    # 2. MOD-02 Nov 2026 summary from Autopilot shadow_ledger (NBA_REB, NBA_THREES)
    sl = pd.read_parquet(DATA_DIR / "autopilot_shadow_ledger_nov.parquet")
    sl_sum = {}
    for (lg, st), grp in sl.groupby(["league", "stat"]):
        sl_sum[f"{lg}:{st}"] = {
            "n_rows": int(len(grp)),
            "date_min": str(grp["game_day"].min()),
            "date_max": str(grp["game_day"].max()),
            "mean_signal_price": round(float(grp["signal_price"].dropna().mean()), 4) if grp["signal_price"].notna().any() else None,
            "mean_closing_fair": round(float(grp["closing_fair_prob"].dropna().mean()), 4) if grp["closing_fair_prob"].notna().any() else None,
            "mean_novig_close": round(float(grp["novig_close_prob"].dropna().mean()), 4) if grp["novig_close_prob"].notna().any() else None,
        }
    out["autopilot_shadow_ledger_nov15_28"] = sl_sum

    # 3. Census summary of NHL skater props & NFL props spread distribution >= 5c
    cens = json.loads((OUT_DIR / "census_2026-11-28.json").read_text())
    c_summary = []
    for row in cens["series"]:
        os = row["open_summary"]
        c_summary.append({
            "system": row["system"],
            "series": row["series"],
            "fee_type": row["fee_type"],
            "open_markets": os.get("n_markets", 0),
            "open_events": os.get("n_events", 0),
            "two_sided_pct": os.get("two_sided_pct", 0.0),
            "med_spread_c": os.get("median_spread_c"),
            "p75_spread_c": os.get("p75_spread_c"),
            "open_vol": os.get("total_volume", 0.0),
            "settled_7d_markets": row.get("settled_7d_markets", 0),
            "settled_7d_vol": row.get("settled_7d_total_volume", 0.0),
        })
    out["census_compact"] = c_summary

    (OUT_DIR / "remaining_systems_summary.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({"nba_games_probe": g_stats, "witness": out.get("witness_feed_db"), "autopilot_sl": sl_sum}, indent=2))


if __name__ == "__main__":
    main()
