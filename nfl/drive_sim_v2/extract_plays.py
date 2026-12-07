"""MOD-33 Fix 1, step 1: slim play-level table for the EPA/success ratings.

One row per scrimmage play (pass/run) with EPA, from the same repo mirror
and team aliases as the v1 drive extraction. Garbage filter mirrors v1:
exclude plays with wp outside [0.03, 0.97] or Q4 |score_differential| > 24.
Also computes the two frozen league constants of the preregistration
amendment (PPD and kappa on 2018-2020) into constants.json.

    GCS_BUCKET=... python -m nfl.drive_sim_v2.extract_plays
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from nfl.data.read import load
from nfl.drive_sim.extract import _alias

log = logging.getLogger("nfl.drive_sim_v2.extract_plays")
LANE = Path.home() / "workspace" / "beezy" / "nfl-drive-sim-v2"
V1DATA = Path.home() / "workspace" / "beezy" / "nfl-drive-sim" / "data"
SEASONS = list(range(2018, 2026))
COLS = ["game_id", "season", "play_id", "posteam", "defteam", "play_type",
        "epa", "wp", "score_differential", "qtr"]


def main() -> None:
    (LANE / "data").mkdir(parents=True, exist_ok=True)
    games = pd.read_parquet(V1DATA / "games.parquet")[
        ["game_id", "gameday", "season"]]
    frames = [load("pbp", seasons=[s], columns=COLS) for s in SEASONS]
    p = pd.concat(frames, ignore_index=True)
    p = p[p["game_id"].isin(set(games["game_id"]))]
    p = p[p["play_type"].isin(["pass", "run"]) & p["epa"].notna()
          & p["posteam"].notna() & p["defteam"].notna()].copy()
    garbage = ((p["wp"].notna() & ((p["wp"] < 0.03) | (p["wp"] > 0.97)))
               | ((p["qtr"] == 4) & (p["score_differential"].abs() > 24)))
    p = p[~garbage]
    p["posteam"] = p["posteam"].map(_alias)
    p["defteam"] = p["defteam"].map(_alias)
    p["success"] = (p["epa"] > 0).astype(float)
    p = p.merge(games, on=["game_id", "season"], how="left")
    p = p[["game_id", "season", "gameday", "play_id", "posteam", "defteam",
           "epa", "success"]].sort_values(
        ["gameday", "game_id", "play_id"]).reset_index(drop=True)
    p.to_parquet(LANE / "data" / "plays.parquet", index=False)
    # frozen league constants on 2018-2020 (preregistration amendment)
    burn = p[p["season"] <= 2020]
    drives = pd.read_parquet(V1DATA / "drives.parquet")
    n_drives = int((drives["season"] <= 2020).sum())
    ppd = float(len(burn) / n_drives)
    kappa = float(burn[burn["success"] == 1]["epa"].mean()
                  - burn[burn["success"] == 0]["epa"].mean())
    ppt = float(len(burn[burn["season"] == 2020]) / 2
                / burn[burn["season"] == 2020]["game_id"].nunique())
    consts = {"ppd_plays_per_drive": ppd, "kappa_epa_success_gap": kappa,
              "ppt_plays_per_team_game_2020": ppt,
              "n_plays": int(len(p)), "n_burnin_plays": int(len(burn))}
    (LANE / "data" / "constants.json").write_text(json.dumps(consts, indent=2))
    print(json.dumps(consts, indent=2))
    print("plays by season:", p.groupby("season").size().to_dict())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
