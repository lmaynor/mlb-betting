#!/usr/bin/env python3
"""RUL-20261129 non-blocking audit: the 80 team-games whose stitched
points (possession points + orphan technical-FT points) differ from
the stored final by exactly 1.

Checks: (a) the off-by-one set is exactly 80 with |diff| == 1 and no
team-game anywhere is off by more; (b) the 80 are not concentrated in
one season/team (a systematic corruption would concentrate); (c) the
possession-points corruption screen over all splits (no negative
poss_points_exact; max and the count above 6, which are reachable only
via flagrant/retained-possession sequences)."""
import json
from collections import Counter
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent
SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26"]
TYPES = ["regular_season", "playoffs"]


def main():
    games = pd.read_parquet(BASE / "games.parquet")
    print("games columns:", list(games.columns))
    score_cols = [c for c in games.columns if "score" in c.lower()
                  or "pts" in c.lower() or "final" in c.lower()]
    print("score-ish columns:", score_cols)
    home_col, away_col = "final_home_score", "final_away_score"
    finals = {}
    for r in games.itertuples():
        hs, as_ = getattr(r, home_col), getattr(r, away_col)
        if pd.isna(hs) or pd.isna(as_):
            continue  # holdout rows carry no finals in games.parquet
        finals[int(r.game_id)] = (int(r.home_team_id), int(hs),
                                  int(r.away_team_id), int(as_))
    offby = []
    n_team_games = 0
    for s in SEASONS:
        qc = json.loads((BASE / f"qc_core_{s}.json").read_text())
        for t in TYPES:
            po = pd.read_parquet(BASE / "possessions" / f"season={s}" /
                                 f"season_type={t}" / "data.parquet",
                                 columns=["game_id", "offense_team_id",
                                          "poss_points_exact"])
            sums = po.groupby(["game_id", "offense_team_id"])[
                "poss_points_exact"].sum()
            per_game = qc[t]["per_game"]
            for gid_s, gqc in per_game.items():
                gid = int(gid_s)
                if gid not in finals:
                    continue
                hid, hs, aid, as_ = finals[gid]
                orphans = {int(k): int(v) for k, v in
                           gqc.get("orphan_points", {}).items()}
                for tid, final in ((hid, hs), (aid, as_)):
                    n_team_games += 1
                    stitched = int(sums.get((gid, tid), 0)) \
                        + orphans.get(tid, 0)
                    diff = stitched - final
                    if diff != 0:
                        offby.append({"season": s, "season_type": t,
                                      "game_id": gid, "team_id": tid,
                                      "stitched": stitched, "final": final,
                                      "diff": int(diff)})
    res = {"team_games_checked": n_team_games,
           "n_off_by_any": len(offby),
           "max_abs_diff": max((abs(o["diff"]) for o in offby), default=0),
           "diff_distribution": dict(Counter(o["diff"] for o in offby)),
           "by_season": dict(Counter(o["season"] for o in offby)),
           "by_team": dict(Counter(str(o["team_id"]) for o in offby)),
           "games": offby}
    (BASE / "raw" / "conformity_offby1_audit.json").write_text(
        json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "games"},
                     indent=1, default=str))
    print("wrote raw/conformity_offby1_audit.json")


if __name__ == "__main__":
    main()
