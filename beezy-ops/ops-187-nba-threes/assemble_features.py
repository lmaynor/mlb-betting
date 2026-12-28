"""Lane data assembly for OPS-187 / MOD-43 (the step panel_build.py names):
hoopR box scores -> outputs/features.parquet via features.build_features.

The output stays in ESPN athlete-ID space; fit_grade._load applies the
BP->ESPN crosswalk (crosswalk.py) at merge time. Team possession inputs
are summed from the player rows of each game; opponent equivalents come
from the opposing team's sums. Column-pruned reads, one file at a time.
"""
import glob
import os
from pathlib import Path

import pandas as pd

import config
import features

OUT = Path(__file__).parent / "outputs"

COLS = ["game_id", "game_date", "athlete_id", "team_id", "opponent_team_id",
        "minutes", "three_point_field_goals_made",
        "three_point_field_goals_attempted", "field_goals_attempted",
        "free_throws_attempted", "offensive_rebounds", "turnovers",
        "starter", "did_not_play"]


def load_box():
    frames = []
    for f in sorted(glob.glob(os.path.join(
            os.path.expanduser(config.BOX_DIR), "*.parquet"))):
        frames.append(pd.read_parquet(f, columns=COLS))
    box = pd.concat(frames, ignore_index=True)
    box = box.dropna(subset=["athlete_id"])
    box = box.drop_duplicates(["game_id", "athlete_id"])
    box["athlete_id"] = box["athlete_id"].astype(int)
    box["minutes"] = pd.to_numeric(box["minutes"], errors="coerce").fillna(0.0)
    for c in ["three_point_field_goals_made", "three_point_field_goals_attempted",
              "field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "turnovers"]:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0)
    return box


def main():
    box = load_box()
    team = (box.groupby(["game_id", "team_id"])
               .agg(team_fga=("field_goals_attempted", "sum"),
                    team_fta=("free_throws_attempted", "sum"),
                    team_oreb=("offensive_rebounds", "sum"),
                    team_tov=("turnovers", "sum"),
                    opp_fg3a=("three_point_field_goals_attempted", "sum"),
                    opp_fga=("field_goals_attempted", "sum"),
                    opp_fg3=("three_point_field_goals_made", "sum"))
               .reset_index())
    box = box.merge(team, on=["game_id", "team_id"], how="left")
    opp = team.rename(columns={"team_id": "opponent_team_id",
                               "opp_fg3a": "_ofg3a", "opp_fga": "_ofga",
                               "opp_fg3": "_ofg3", "team_fta": "_ofta",
                               "team_oreb": "_ooreb", "team_tov": "_otov"})[
        ["game_id", "opponent_team_id", "_ofg3a", "_ofga", "_ofg3",
         "_ofta", "_ooreb", "_otov"]]
    box = box.merge(opp, on=["game_id", "opponent_team_id"], how="left")
    box = box.rename(columns={
        "three_point_field_goals_attempted": "fg3a",
        "three_point_field_goals_made": "fg3",
        "field_goals_attempted": "fga", "free_throws_attempted": "fta",
        "turnovers": "tov", "_ofg3a": "opp_fg3a", "_ofga": "opp_fga",
        "_ofg3": "opp_fg3", "_ofta": "opp_fta", "_ooreb": "opp_oreb",
        "_otov": "opp_tov"})
    keep = ["game_id", "game_date", "athlete_id", "team_id",
            "opponent_team_id", "minutes", "fg3a", "fg3",
            "fga", "fta", "tov", "starter", "did_not_play", "team_fga",
            "team_fta", "team_oreb", "team_tov", "opp_fg3a", "opp_fga",
            "opp_fg3", "opp_fta", "opp_oreb", "opp_tov"]
    feats = features.build_features(box[keep])
    OUT.mkdir(exist_ok=True)
    feats.to_parquet(OUT / "features.parquet", index=False)
    print(f"features rows={len(feats)} athletes={feats['athlete_id'].nunique()} "
          f"-> {OUT / 'features.parquet'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
