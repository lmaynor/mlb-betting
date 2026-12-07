"""2025 drive-boundary WP benchmark (RUL-20261203-C sec. 4C, preregistered).

Calls simulate_from_state at every 2025 regular-season drive start with the
2025 fold model (fit on seasons < 2025) and the game's causal pregame
strengths. Scores home win probability against the actual result.
Bar: log loss <= 0.5100 with mid-decile wobbles <= +-3.0pp.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from nfl.drive_sim.grade import game_params, seed_for
from nfl.drive_sim.model import FoldModel, select_C
from nfl.drive_sim.simulator import GameState, simulate_from_state

log = logging.getLogger("nfl.drive_sim.wp")
LANE = Path.home() / "workspace" / "beezy" / "nfl-drive-sim"
DATA = LANE / "data"
OUT = LANE / "outputs"
N_SIMS = 2_000


def main() -> None:
    drives = pd.read_parquet(DATA / "drives.parquet")
    games = pd.read_parquet(DATA / "games.parquet").set_index("game_id")
    strengths = pd.read_parquet(DATA / "game_strengths.parquet").set_index("game_id")
    feats = pd.read_parquet(DATA / "drive_features.parquet")
    C = select_C(feats)
    model = FoldModel(drives[drives["season"] < 2025],
                      feats[feats["season"] < 2025], C)
    d25 = drives[drives["season"] == 2025].sort_values(
        ["gameday", "game_id", "fixed_drive"])
    # H2 opening receiver per game (posteam of the first half-2 drive)
    h2_first = (d25[d25["half"] == 2].groupby("game_id").first()["posteam"])
    rows = []
    for game_id, gd in d25.groupby("game_id", sort=False):
        game = games.loc[game_id]
        snap = strengths.loc[game_id]
        params = game_params(snap, game)
        home = game["home_team"]
        recv2_home = bool(h2_first.get(game_id, home) == home)
        y_home = 1.0 if game["home_score"] > game["away_score"] else (
            0.0 if game["home_score"] < game["away_score"] else 0.5)
        ot_h = ot_a = 0
        for d in gd.itertuples(index=False):
            if d.half == 3:
                ot_state = 0
            else:
                ot_state = 0
            st = GameState(
                half=int(d.half), clock_remaining_s=float(d.start_half_sec),
                score_diff=int(d.home_diff_start),
                total_points=int(d.score_home_start + d.score_away_start),
                possession_home=bool(d.is_home),
                start_yardline_100=float(d.start_yardline_100),
                timeouts_home=int(d.to_home_start),
                timeouts_away=int(d.to_away_start),
                receiving_2h_home=recv2_home,
                ot_state=ot_state, ot_poss_home=ot_h, ot_poss_away=ot_a)
            rng = np.random.default_rng(seed_for(game_id) + int(d.fixed_drive))
            r = simulate_from_state(st, params, model, N_SIMS, rng)
            fm = r["margin"]
            wp = float((fm > 0).mean() + 0.5 * (fm == 0).mean())
            rows.append({"game_id": game_id, "fixed_drive": int(d.fixed_drive),
                         "half": int(d.half), "wp": wp, "y": y_home})
            if d.half == 3:
                if d.is_home:
                    ot_h += 1
                else:
                    ot_a += 1
        log.info("wp %s done (%d states)", game_id, len(gd))
    w = pd.DataFrame(rows)
    w.to_parquet(OUT / "wp_rows.parquet", index=False)
    p = np.clip(w["wp"].to_numpy(), 0.001, 0.999)
    y = w["y"].to_numpy()
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    mid = w[(w["wp"] >= 0.25) & (w["wp"] <= 0.75)].copy()
    mid["bin"] = (mid["wp"] * 20).astype(int)
    wob = mid.groupby("bin").apply(
        lambda b: abs(b["y"].mean() - b["wp"].mean()), include_groups=False)
    res = {"wp_log_loss": ll, "n_states": int(len(w)),
           "mid_decile_max_wobble_pp": float(wob.max() * 100),
           "bar_ll": 0.5100, "bar_wobble_pp": 3.0,
           "pass": bool(ll <= 0.5100 and wob.max() * 100 <= 3.0)}
    (OUT / "wp_results.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
