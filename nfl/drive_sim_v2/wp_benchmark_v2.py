"""MOD-33 secondary objective: 2025 drive-boundary WP benchmark with
monotonic smoothing (PREREG-AMENDMENT, secondary objective).

Raw WP rows are built for 2024 and 2025 drive starts (each with its own
fold model and the v2 strengths, 2,000 sims per state, v1 protocol).
The smoothing map is an isotonic regression of the outcome on raw WP
fitted on the 2024 rows only, then applied to 2025. Leg (a) bars
(log loss <= 0.5100, wobbles <= +-3.0pp) are graded on the smoothed
2025 surface; the raw v2 surface is reported alongside.

Per-game checkpointing: rows land in outputs/wp_rows_<model>_<season>
.parquet as games complete; reruns skip finished games.
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

from nfl.drive_sim.grade import seed_for
from nfl.drive_sim.model import FoldModel, select_C
from nfl.drive_sim.simulator import GameState, simulate_from_state
from nfl.drive_sim_v2.grade_v2 import game_params_v2

log = logging.getLogger("nfl.drive_sim_v2.wp")
LANE = Path.home() / "workspace" / "beezy" / "nfl-drive-sim-v2"
V1DATA = Path.home() / "workspace" / "beezy" / "nfl-drive-sim" / "data"
DATA = LANE / "data"
OUT = LANE / "outputs"
N_SIMS = 2_000


def build_rows(season: int, model_kind: str, C: float,
               qb_mult: float) -> pd.DataFrame:
    ck = OUT / f"wp_rows_{model_kind}_{season}.parquet"
    done: dict[str, pd.DataFrame] = {}
    if ck.exists():
        prev = pd.read_parquet(ck)
        done = {g: d for g, d in prev.groupby("game_id")}
    drives = pd.read_parquet(V1DATA / "drives.parquet")
    games = pd.read_parquet(V1DATA / "games.parquet").set_index("game_id")
    strengths = pd.read_parquet(DATA / "game_strengths_v2.parquet") \
        .set_index("game_id")
    feats = pd.read_parquet(DATA / "drive_features_v2.parquet")
    if model_kind == "resp":
        from nfl.drive_sim_v2.model_v2 import FoldModelV2 as FM
        from nfl.drive_sim_v2.simulator_v2 import simulate_from_state_v2 as sim_fn
    else:
        FM, sim_fn = FoldModel, simulate_from_state
    model = FM(drives[drives["season"] < season],
               feats[feats["season"] < season], C)
    ds = drives[drives["season"] == season].sort_values(
        ["gameday", "game_id", "fixed_drive"])
    h2_first = (ds[ds["half"] == 2].groupby("game_id").first()["posteam"])
    frames = list(done.values())
    for game_id, gd in ds.groupby("game_id", sort=False):
        if game_id in done:
            continue
        game = games.loc[game_id]
        snap = strengths.loc[game_id]
        params = game_params_v2(snap, game, qb_mult)
        home = game["home_team"]
        recv2_home = bool(h2_first.get(game_id, home) == home)
        y_home = 1.0 if game["home_score"] > game["away_score"] else (
            0.0 if game["home_score"] < game["away_score"] else 0.5)
        ot_h = ot_a = 0
        rows = []
        for d in gd.itertuples(index=False):
            st = GameState(
                half=int(d.half), clock_remaining_s=float(d.start_half_sec),
                score_diff=int(d.home_diff_start),
                total_points=int(d.score_home_start + d.score_away_start),
                possession_home=bool(d.is_home),
                start_yardline_100=float(d.start_yardline_100),
                timeouts_home=int(d.to_home_start),
                timeouts_away=int(d.to_away_start),
                receiving_2h_home=recv2_home,
                ot_state=0, ot_poss_home=ot_h, ot_poss_away=ot_a)
            rng = np.random.default_rng(seed_for(game_id) + int(d.fixed_drive))
            r = sim_fn(st, params, model, N_SIMS, rng)
            fm = r["margin"]
            wp = float((fm > 0).mean() + 0.5 * (fm == 0).mean())
            rows.append({"game_id": game_id,
                         "fixed_drive": int(d.fixed_drive),
                         "half": int(d.half), "wp": wp, "y": y_home})
            if d.half == 3:
                if d.is_home:
                    ot_h += 1
                else:
                    ot_a += 1
        frames.append(pd.DataFrame(rows))
        pd.concat(frames, ignore_index=True).to_parquet(ck, index=False)
        log.info("wp %s %s done", season, game_id)
    return pd.concat(frames, ignore_index=True)


def _grade(w: pd.DataFrame, col: str) -> dict:
    p = np.clip(w[col].to_numpy(), 0.001, 0.999)
    y = w["y"].to_numpy()
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    mid = w[(w[col] >= 0.25) & (w[col] <= 0.75)].copy()
    mid["bin"] = (mid[col] * 20).astype(int)
    wob = mid.groupby("bin").apply(
        lambda b: abs(b["y"].mean() - b[col].mean()), include_groups=False)
    # worst substantive bin (>= 30 states), reported alongside the raw max
    counts = mid.groupby("bin").size()
    sub = wob[counts >= 30]
    return {"log_loss": ll, "max_wobble_pp": float(wob.max() * 100),
            "worst_substantive_wobble_pp":
                float(sub.max() * 100) if len(sub) else None,
            "n_states": int(len(w))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["v1", "resp"], default="v1")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    hp = json.loads((DATA / "hyperparams.json").read_text())
    qb_mult = float(hp["qb_mult"])
    feats = pd.read_parquet(DATA / "drive_features_v2.parquet")
    C = select_C(feats)
    w24 = build_rows(2024, args.model, C, qb_mult)
    w25 = build_rows(2025, args.model, C, qb_mult)
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999)
    iso.fit(w24["wp"].to_numpy(), w24["y"].to_numpy())
    w25 = w25.copy()
    w25["wp_smooth"] = iso.predict(w25["wp"].to_numpy())
    res = {"model": args.model,
           "raw_2025": _grade(w25, "wp"),
           "smoothed_2025": _grade(w25, "wp_smooth"),
           "bar_ll": 0.5100, "bar_wobble_pp": 3.0}
    res["pass_smoothed"] = bool(
        res["smoothed_2025"]["log_loss"] <= 0.5100
        and res["smoothed_2025"]["max_wobble_pp"] <= 3.0)
    (OUT / f"wp_results_{args.model}.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
