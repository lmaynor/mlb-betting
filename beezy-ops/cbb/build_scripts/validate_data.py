"""CBB Phase 1 validation: coverage, score agreement, possession sanity.

Writes data/validation.json and prints a summary table.
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
RAW = os.path.join(HERE, "..", "raw")
SEASONS = [2022, 2023, 2024, 2025, 2026, 2027]


def main():
    games = pd.read_parquet(os.path.join(DATA, "games.parquet"))
    logs = pd.read_parquet(os.path.join(DATA, "team_game_logs.parquet"))
    report = {"seasons": {}}
    for s in SEASONS:
        g = games[(games["season"] == s) & (games["completed"])]
        lg = logs[logs["season"] == s]
        # PBP final scores from raw
        pbp_path = os.path.join(RAW, f"play_by_play_{s}.parquet")
        pbp_games = 0
        score_agree = None
        if os.path.exists(pbp_path):
            pbp = pd.read_parquet(pbp_path, columns=[
                "game_id", "sequence_number", "away_score", "home_score"])
            last = pbp.sort_values("sequence_number").groupby("game_id").tail(1)
            pbp_games = int(last["game_id"].nunique())
            m = last.merge(g[["game_id", "home_score", "away_score"]],
                           on="game_id", suffixes=("_pbp", "_sched"))
            both = m.dropna(subset=["home_score_sched", "away_score_sched"])
            score_agree = float(((both["home_score_pbp"] == both["home_score_sched"]) &
                                 (both["away_score_pbp"] == both["away_score_sched"])).mean())
        # team box vs schedule score agreement
        box = lg.pivot_table(index="game_id", columns="home_away", values="points", aggfunc="first")
        bm = box.merge(g[["game_id", "home_score", "away_score"]], on="game_id")
        box_agree = float(((bm["home"] == bm["home_score"]) & (bm["away"] == bm["away_score"])).mean())
        lp = lg.dropna(subset=["poss_pbp"])
        poss_diff = (lp["poss_pbp"] - lp["poss_formula"]).abs()
        pts_diff = (lp["pts_pbp"] - lp["points"]).abs()
        report["seasons"][str(s)] = {
            "schedule_completed_games": int(len(g)),
            "schedule_flag_pbp": int(g["has_pbp_flag"].sum()),
            "pbp_games": pbp_games,
            "pbp_coverage_pct": round(100 * pbp_games / max(len(g), 1), 2),
            "team_box_games": int(lg["game_id"].nunique()),
            "pbp_vs_schedule_final_score_agree_pct": None if score_agree is None else round(100 * score_agree, 2),
            "box_vs_schedule_final_score_agree_pct": round(100 * box_agree, 2),
            "team_games_with_pbp_poss": int(len(lp)),
            "poss_pbp_mean": round(float(lp["poss_pbp"].mean()), 2),
            "poss_pbp_p01": float(lp["poss_pbp"].quantile(0.01)),
            "poss_pbp_p99": float(lp["poss_pbp"].quantile(0.99)),
            "poss_outside_50_95_pct": round(100 * float(((lp["poss_pbp"] < 50) | (lp["poss_pbp"] > 95)).mean()), 2),
            "abs_poss_diff_pbp_vs_formula_median": float(poss_diff.median()),
            "abs_poss_diff_pbp_vs_formula_p90": float(poss_diff.quantile(0.9)),
            "pbp_points_vs_box_points_exact_pct": round(100 * float((pts_diff == 0).mean()), 2),
            "teams_in_logs": int(lg["team_id"].nunique()),
        }
        print(s, report["seasons"][str(s)], flush=True)
    # possession outcome mix overall
    outs = {}
    for s in SEASONS:
        d = os.path.join(DATA, "possessions", f"season={s}", "data.parquet")
        if os.path.exists(d):
            pf = pd.read_parquet(d, columns=["outcome"])
            for k, v in pf["outcome"].value_counts().items():
                outs[k] = outs.get(k, 0) + int(v)
    total = sum(outs.values())
    report["possession_outcomes"] = {k: {"n": v, "pct": round(100 * v / total, 2)}
                                     for k, v in sorted(outs.items(), key=lambda x: -x[1])}
    report["possessions_total"] = total
    with open(os.path.join(DATA, "validation.json"), "w") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(report["possession_outcomes"], indent=1))
    print("DONE")


if __name__ == "__main__":
    main()
