#!/usr/bin/env python3
"""Build the NHL totals open/close game table for the rocketgt opener replication.

Sources (all ours):
- BettingPros library NHL games/total daily parquets (bp_totals/full/): per-book rows
  with is_open flags. The opener is a SINGLE book per event (book varies by event);
  the close is the BettingPros Consensus row plus the per-book closing panel.
- modeling-build1-cache/NHL/games_master.csv: official final scores (regular season).
- nhl-closing-odds/nhl_2025_26_closing_odds.csv (HF file): cross-check of open/close totals.

Output: games.parquet + build_summary.json in this folder.
"""
import glob
import json

import numpy as np
import pandas as pd

BASE = "/home/hatch/workspace/beezy/rocketgt-replication"

# BettingPros abbreviation -> NHL API abbreviation (games_master)
ALIAS = {
    "SJ": "SJS", "TB": "TBL", "LA": "LAK", "NJ": "NJD", "CLB": "CBJ",
    "MON": "MTL", "WAS": "WSH", "UTAH": "UTA", "ARZ": "ARI", "CLM": "CBJ",
    "SJS": "SJS", "TBL": "TBL", "LAK": "LAK", "NJD": "NJD", "CBJ": "CBJ",
    "MTL": "MTL", "WSH": "WSH", "UTA": "UTA", "ARI": "ARI",
}


def alias(a):
    return ALIAS.get(a, a)


def main():
    files = sorted(glob.glob(f"{BASE}/bp_totals/full/*.parquet"))
    print(f"{len(files)} daily files")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    print("raw rows", len(df), "events", df.event_id.nunique())
    df = df[df.season_type == "REG"].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date.astype(str)

    ev = df.groupby("event_id")
    meta = ev.agg(date=("date", "first"), scheduled=("scheduled", "first"),
                  home=("home", "first"), away=("away", "first")).reset_index()

    # --- opener: earliest open quote per event/side (a few events carry more than one) ---
    op = df[df.is_open].copy().sort_values("updated")
    n_open_multi = int((op.groupby(["event_id", "side"]).size() > 1).sum())
    print(f"event/side pairs with multiple open rows: {n_open_multi}")
    op = op.drop_duplicates(["event_id", "side"], keep="first")
    op_p = op.pivot_table(index="event_id", columns="side", values="line")
    op_o = op.pivot_table(index="event_id", columns="side", values="odds")
    op_b = op[op.side == "over"].set_index("event_id")["book"]
    opens = pd.DataFrame({
        "open_line": op_p["over"],
        "open_line_under_row": op_p["under"],
        "open_over_odds": op_o["over"],
        "open_under_odds": op_o["under"],
        "open_book": op_b,
    })

    # --- close: Consensus row (last quote if duplicated) ---
    cc = df[(~df.is_open) & (df.book == "Consensus")].copy().sort_values("updated")
    cc = cc.drop_duplicates(["event_id", "side"], keep="last")
    cc_p = cc.pivot_table(index="event_id", columns="side", values="line")
    cc_o = cc.pivot_table(index="event_id", columns="side", values="odds")
    closes = pd.DataFrame({
        "close_line": cc_p["over"],
        "close_line_under_row": cc_p["under"],
        "close_over_odds": cc_o["over"],
        "close_under_odds": cc_o["under"],
    })

    # --- closing panel features: n books, dispersion, from main-line book rows ---
    panel = df[(~df.is_open) & (df.is_main) & (df.book != "Consensus") & (df.side == "over")]
    pf = panel.groupby("event_id").agg(n_books=("book", "nunique"),
                                       disp=("line", "std")).reset_index().set_index("event_id")
    pf["disp"] = pf["disp"].fillna(0.0)

    g = meta.set_index("event_id").join(opens).join(closes).join(pf).reset_index()
    n0 = len(g)
    g = g.dropna(subset=["open_line", "close_line", "open_over_odds", "open_under_odds",
                         "close_over_odds", "close_under_odds"])
    print(f"events with full open+close pairs: {len(g)} of {n0}")

    # --- join official scores from games_master ---
    gm = pd.read_csv("/home/hatch/workspace/beezy/modeling-build1-cache/NHL/games_master.csv")
    # completed games in this bank are state 'OFF' (some 'FINAL'); scores present is the test
    gm = gm[(gm.game_type == 2) & gm.home_score.notna() & gm.away_score.notna()].copy()
    gm["key"] = gm["date"] + "|" + gm["away_abbr"] + "@" + gm["home_abbr"]
    gm = gm.drop_duplicates("key").set_index("key")
    g["key"] = g["date"] + "|" + g["away"].map(alias) + "@" + g["home"].map(alias)
    j = g.join(gm[["game_id", "season_year", "home_score", "away_score",
                   "home_goals_ex_so", "away_goals_ex_so", "went_ot", "went_so",
                   "start_utc"]], on="key")
    matched = j.game_id.notna().sum()
    print(f"score join: {matched} of {len(j)} ({matched/len(j):.1%})")
    unmatched = j[j.game_id.isna()]
    if len(unmatched):
        print("unmatched sample (date, away, home):")
        print(unmatched[["date", "away", "home"]].head(20).to_string())
    j = j.dropna(subset=["game_id"]).copy()
    j["game_id"] = j["game_id"].astype(int)
    j["season"] = j["season_year"].astype(int).map(lambda y: f"{y}-{str(y+1)[2:]}")
    j["total_goals"] = j.home_score + j.away_score
    j["total_goals_ex_so"] = j.home_goals_ex_so + j.away_goals_ex_so
    j = j.sort_values(["date", "scheduled", "event_id"]).reset_index(drop=True)
    j.to_parquet(f"{BASE}/games.parquet")

    # --- HF cross-check on 2025-26 ---
    hf = pd.read_csv("/home/hatch/workspace/beezy/nhl-closing-odds/nhl_2025_26_closing_odds.csv")
    gm_names = gm.reset_index()[["date", "away_abbr", "home_abbr", "away_name", "home_name"]]
    jj = j.merge(gm_names, left_on=["date", "away", "home"], right_on=["date", "away_abbr", "home_abbr"], how="left")
    m = jj.merge(hf, left_on=["date", "away_name", "home_name"],
                 right_on=["date_et", "away_team", "home_team"], how="inner")
    hf_check = {}
    if len(m):
        hf_check = {
            "n_overlap": int(len(m)),
            "open_mae_vs_hf": float((m.open_line - m.open_total).abs().mean()),
            "close_mae_vs_hf": float((m.close_line - m.close_total).abs().mean()),
            "open_exact_share": float((m.open_line == m.open_total).mean()),
            "close_exact_share": float((m.close_line == m.close_total).mean()),
        }
    print("HF check:", hf_check)

    summary = {
        "bp_events_total": int(n0),
        "bp_events_full_pairs": int(len(g)),
        "score_joined": int(len(j)),
        "score_join_rate": float(matched / len(g)),
        "seasons": {s: int(n) for s, n in j.groupby("season").size().items()},
        "open_books": {b: int(n) for b, n in j.groupby("open_book").size().items()},
        "hf_check": hf_check,
    }
    with open(f"{BASE}/build_summary.json", "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
