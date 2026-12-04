"""RES-15 forward-accrual + book-integrity check for the RES-10 survivor families.

Reads the Action Network daily-banking partitions for 2026-11-15..17 already
downloaded under ./data/{league}/{market}/{date}.parquet (from
gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_{league}/...).
Mirrors RES-10's integrity checks: two-sided implied sums per book and
book line vs consensus line. Book ids: 15 consensus, 30 open, 68 DraftKings,
69 FanDuel, 75 BetMGM, 79 bet365, 123 Caesars.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).parent
DATA = BASE / "data"
DATES = ["2026-11-15", "2026-11-16", "2026-11-17", "2026-11-18"]
NBA_MARKETS = ["points", "rebounds", "assists", "threes"]
NHL_MARKETS = ["saves", "shots_on_goal", "anytime_goal_scorer", "assists", "points",
               "shots_on_goal_milestone_3plus", "shots_on_goal_milestone_4plus",
               "shots_on_goal_milestone_5plus"]
REAL_BOOKS = [68, 69, 75, 79, 123]


def implied(odds: float) -> float:
    return (-odds) / (-odds + 100.0) if odds < 0 else 100.0 / (odds + 100.0)


def load(league: str, market: str) -> pd.DataFrame:
    frames = []
    for d in DATES:
        p = DATA / league / market / f"{d}.parquet"
        if p.exists():
            df = pd.read_parquet(p)
            df["file_date"] = d
            frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


summary_rows = []
nba_frames = {}

for league, markets in (("nba", NBA_MARKETS), ("nhl", NHL_MARKETS)):
    for market in markets:
        df = load(league, market)
        if df.empty:
            summary_rows.append(dict(league=league, market=market, date="ALL",
                                     rows=0, player_games=0, betmgm_rows=0,
                                     betmgm_two_sided_pairs=0))
            continue
        if league == "nba":
            nba_frames[market] = df
        for d, g in df.groupby("file_date"):
            mgm = g[g.book_id == 75]
            pairs = 0
            if league == "nba" and not mgm.empty:
                piv = (mgm[mgm.side.isin(["over", "under"])]
                       .groupby(["event_id", "player_id", "line"]).side.nunique())
                pairs = int((piv == 2).sum())
            summary_rows.append(dict(
                league=league, market=market, date=d, rows=int(len(g)),
                player_games=int(g.groupby(["event_id", "player_id"]).ngroups),
                betmgm_rows=int(len(mgm)), betmgm_two_sided_pairs=pairs))

summary = pd.DataFrame(summary_rows)
summary.to_csv(BASE / "forward_summary.csv", index=False)

# ---- NBA integrity, pooled over the forward slice, per stat ----
integrity = {}
for stat, df in nba_frames.items():
    core = df[(~df.is_alt_market) & (df.line_status == "normal")
              & (df.side.isin(["over", "under"]))].copy()
    core["imp"] = core.odds.map(implied)
    # two-sided implied sums per book
    sums = {}
    piv = (core[core.book_id.isin(REAL_BOOKS)]
           .pivot_table(index=["file_date", "event_id", "player_id", "book_id", "line"],
                        columns="side", values="imp", aggfunc="first")
           .dropna(subset=["over", "under"]))
    if not piv.empty:
        piv["s"] = piv.over + piv.under
        for bid, g in piv.groupby(level=3):
            if len(g) >= 30:
                sums[int(bid)] = dict(n_pairs=int(len(g)),
                                      median_implied_sum=float(g.s.median()))
    # line diffs vs consensus (book 15): one line per player-game (over row)
    overs = core[core.side == "over"]
    line_by_book = (overs.pivot_table(index=["file_date", "event_id", "player_id"],
                                      columns="book_id", values="line", aggfunc="first"))
    diffs = {}
    if 15 in line_by_book.columns:
        for bid, name in ((75, "betmgm"), (68, "draftkings"), (69, "fanduel")):
            if bid in line_by_book.columns:
                dd = (line_by_book[bid] - line_by_book[15]).dropna()
                if len(dd) >= 10:
                    diffs[name] = dict(n=int(len(dd)),
                                       median_signed_diff=float(dd.median()),
                                       share_line_equals_consensus=float((dd == 0).mean()))
    integrity[stat] = dict(two_sided_implied_sums=sums, line_diffs_vs_consensus=diffs,
                           n_player_games=int(core.groupby(["file_date", "event_id", "player_id"]).ngroups))

(BASE / "forward_integrity.json").write_text(json.dumps(integrity, indent=1))
print(summary.to_string())
print(json.dumps(integrity, indent=1))
