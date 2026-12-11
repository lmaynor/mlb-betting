#!/usr/bin/env python3
"""Extend team_game_stats + pretip_fundamentals with the 2026-27
holdout games after build_holdout.py has run.

Holdout team-game stats are computed with the same aggregates() as
the core set (orphan points from qc_holdout.json). Fundamentals are
then recomputed over the union: a holdout game's priors come strictly
from games before its tipoff (the 2025-26 tail plus earlier 2026-27
games), never from its own outcomes. The holdout remains flagged
split='holdout' everywhere; no model was fit on it in this build.
"""
import json
from pathlib import Path

import pandas as pd

import build_games_fundamentals as bf

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")


def main():
    games = pd.read_parquet(BASE / "games.parquet")
    stats = pd.read_parquet(BASE / "team_game_stats.parquet")
    if (stats["game_id"] >= 400000000).any():
        print("holdout stats already present; recomputing fundamentals only")
    else:
        ev = pd.read_parquet(BASE / "events" / "season=2026-27" /
                             "season_type=regular_season" / "data.parquet")
        poss = pd.read_parquet(BASE / "possessions" / "season=2026-27" /
                               "season_type=regular_season" / "data.parquet")
        qc = json.loads((BASE / "qc_holdout.json").read_text())
        orphans = {int(g): v["orphan_points"]
                   for g, v in qc["per_game_qc"].items()}
        hstats = bf.aggregates(ev, poss, orphans, games)
        hstats = hstats.merge(games[["game_id", "game_date"]],
                              on="game_id", how="left")
        stats = pd.concat([stats, hstats], ignore_index=True)
        stats.to_parquet(BASE / "team_game_stats.parquet", index=False)
        print(f"holdout team-game rows added: {len(hstats)}")
    fund = bf.fundamentals(stats, games)
    fund.to_parquet(BASE / "pretip_fundamentals.parquet", index=False)
    h = fund[fund["season"] == "2026-27"]
    print(f"fundamentals rows total={len(fund)}, holdout rows={len(h)}, "
          f"holdout games={h['game_id'].nunique()}")


if __name__ == "__main__":
    main()
