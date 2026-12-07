"""MOD-33 Fix 1: play-level EPA/success team ratings (PREREG-AMENDMENT Fix 1).

Two opponent-adjusted ridge systems on scrimmage plays (y = EPA; y =
success), maintained as decayed normal-equation accumulators in one
chronological pass, snapshotted before each game from plays strictly
before it. Combined into net-points-per-drive O / DefStr with the frozen
PPD and kappa constants, so the v1 outcome model and simulator consume
the same interface. The tov / rz / pace vectors are v1's, untouched.

Subcommands:
  tune   grid-search the shrinkage complex + gamma on the 2020
         validation fold (fit 2018-2019 + causal 2020), then the QB
         multiplier on 2020 qb_change games; writes hyperparams.json.
  build  production pass 2018-2025 with the frozen hyperparameters;
         writes game_strengths_v2.parquet + drive_features_v2.parquet.
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger("nfl.drive_sim_v2.ratings")
LANE = Path.home() / "workspace" / "beezy" / "nfl-drive-sim-v2"
V1DATA = Path.home() / "workspace" / "beezy" / "nfl-drive-sim" / "data"
DATA = LANE / "data"

GRID_HL = (30.0, 63.0, 120.0)
GRID_LAM = (200.0, 800.0, 3200.0)
GRID_GAMMA = (0.0, 0.5, 1.0)
GRID_KEEP = (0.55, 0.75)
GRID_QB = (0.25, 0.45, 0.65)


class PlayRatings:
    def __init__(self, teams: list[str], half_life: float, lam: float,
                 keep: float):
        self.teams = teams
        self.tidx = {t: i for i, t in enumerate(teams)}
        self.n = len(teams)
        self.dim = 2 * self.n + 1
        self.hl = half_life
        self.lam = lam
        self.keep = keep
        self.XtX_e = np.zeros((self.dim, self.dim))
        self.Xty_e = np.zeros(self.dim)
        self.XtX_s = np.zeros((self.dim, self.dim))
        self.Xty_s = np.zeros(self.dim)
        self.last_date: pd.Timestamp | None = None
        self.season: int | None = None

    def _decay_to(self, date: pd.Timestamp, season: int) -> None:
        if self.last_date is not None:
            days = min(max((date - self.last_date).days, 0), 21)
            f = 0.5 ** (days / self.hl)
            if f < 0.999:
                self.XtX_e *= f; self.Xty_e *= f
                self.XtX_s *= f; self.Xty_s *= f
        if self.season is not None and season != self.season:
            self.XtX_e *= self.keep; self.Xty_e *= self.keep
            self.XtX_s *= self.keep; self.Xty_s *= self.keep
        self.last_date = date
        self.season = season

    def update_game(self, gplays: pd.DataFrame) -> None:
        if gplays.empty:
            return
        agg = gplays.groupby(["posteam", "defteam"]).agg(
            c=("epa", "size"), se=("epa", "sum"), ss=("success", "sum")
        ).reset_index()
        n = self.n
        ii = np.array([self.tidx[t] for t in agg["posteam"]])
        jj = np.array([n + self.tidx[t] for t in agg["defteam"]])
        cc = np.full(len(agg), 2 * n)
        c = agg["c"].to_numpy(dtype=float)
        for XtX, sums in ((self.XtX_e, agg["se"].to_numpy()),
                          (self.XtX_s, agg["ss"].to_numpy())):
            for a, b, w in ((ii, ii, c), (jj, jj, c), (cc, cc, c),
                            (ii, jj, c), (jj, ii, c), (ii, cc, c),
                            (cc, ii, c), (jj, cc, c), (cc, jj, c)):
                np.add.at(XtX, (a, b), w)
            Xty = self.Xty_e if XtX is self.XtX_e else self.Xty_s
            for pos in (ii, jj, cc):
                np.add.at(Xty, pos, sums)

    def solve(self, XtX: np.ndarray, Xty: np.ndarray) -> np.ndarray:
        A = XtX.copy()
        idx = np.arange(2 * self.n)
        A[idx, idx] += self.lam
        A[2 * self.n, 2 * self.n] += 1.0
        return np.linalg.solve(A, Xty)

    def snapshot(self) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        te = self.solve(self.XtX_e, self.Xty_e)
        ts = self.solve(self.XtX_s, self.Xty_s)
        n = self.n
        return te[:n], te[n:2 * n], ts[:n], ts[n:2 * n]


def _load_all() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    plays = pd.read_parquet(DATA / "plays.parquet")
    plays["gameday"] = pd.to_datetime(plays["gameday"])
    games = pd.read_parquet(V1DATA / "games.parquet")
    games["gameday"] = pd.to_datetime(games["gameday"])
    games = games.sort_values(["gameday", "game_id"]).reset_index(drop=True)
    consts = json.loads((DATA / "constants.json").read_text())
    return plays, games, consts


def _pass(plays_by_game: dict, games: pd.DataFrame, teams: list[str],
          hl: float, lam: float, keep: float,
          snapshot_seasons: set[int] | None = None):
    """Chronological pass; yields (game_row, snapshot) per game (snapshot
    taken before the game is folded in)."""
    st = PlayRatings(teams, hl, lam, keep)
    for game in games.itertuples(index=False):
        st._decay_to(pd.Timestamp(game.gameday), int(game.season))
        if snapshot_seasons is None or int(game.season) in snapshot_seasons:
            yield game, st.snapshot()
        else:
            yield game, None
        st.update_game(plays_by_game.get(game.game_id,
                                         plays_by_game.get("__empty__")))


def tune() -> dict:
    plays, games, consts = _load_all()
    kappa = consts["kappa_epa_success_gap"]
    ppt = consts["ppt_plays_per_team_game_2020"]
    teams = sorted(set(games["home_team"]) | set(games["away_team"]))
    tidx = {t: i for i, t in enumerate(teams)}
    gs1 = pd.read_parquet(V1DATA / "game_strengths.parquet").set_index("game_id")
    gsub = games[games["season"] <= 2020]
    pbg = {gid: g for gid, g in
           plays[plays["season"] <= 2020].groupby("game_id")}
    pbg["__empty__"] = plays.iloc[0:0]
    results = []
    best = None
    for hl in GRID_HL:
        for lam in GRID_LAM:
            for keep in GRID_KEEP:
                # gamma does not change the pass (ratings are linear in it);
                # snapshot components once per (hl, lam, keep)
                rows = []
                for game, snap in _pass(pbg, gsub, teams, hl, lam, keep,
                                        snapshot_seasons={2020}):
                    if snap is None:
                        continue
                    Oe, Ae, Os, As = snap
                    h, a = tidx[game.home_team], tidx[game.away_team]
                    rows.append({
                        "game_id": game.game_id,
                        "off_h": Oe[h], "def_a": Ae[a],
                        "off_a": Oe[a], "def_h": Ae[h],
                        "soff_h": Os[h], "sdef_a": As[a],
                        "soff_a": Os[a], "sdef_h": As[h],
                        "margin": game.home_score - game.away_score,
                        "qb_h": bool(gs1.loc[game.game_id, "home_qb_change"]),
                        "qb_a": bool(gs1.loc[game.game_id, "away_qb_change"]),
                    })
                R = pd.DataFrame(rows)
                for gamma in GRID_GAMMA:
                    gk = gamma * kappa
                    edge_h = (R["off_h"] + R["def_a"]
                              + gk * (R["soff_h"] + R["sdef_a"]))
                    edge_a = (R["off_a"] + R["def_h"]
                              + gk * (R["soff_a"] + R["sdef_h"]))
                    x = (edge_h - edge_a) * ppt
                    X = np.column_stack([np.ones(len(R)), x])
                    beta, *_ = np.linalg.lstsq(X, R["margin"], rcond=None)
                    pred = X @ beta
                    rmse = float(np.sqrt(np.mean((pred - R["margin"]) ** 2)))
                    results.append({"half_life": hl, "lambda": lam,
                                    "keep": keep, "gamma": gamma,
                                    "hfa": float(beta[0]),
                                    "beta": float(beta[1]), "rmse": rmse})
                    if best is None or rmse < best["rmse"]:
                        best = {**results[-1], "_R": R, "_gk": gk,
                                "_beta": beta}
    # QB multiplier on the winning candidate
    R, gk, beta = best["_R"], best["_gk"], best["_beta"]
    off_h = R["off_h"] + gk * R["soff_h"]
    off_a = R["off_a"] + gk * R["soff_a"]
    def_a = R["def_a"] + gk * R["sdef_a"]
    def_h = R["def_h"] + gk * R["sdef_h"]
    qb_games = R[R["qb_h"] | R["qb_a"]]
    use_subset = len(qb_games) >= 25
    qb_rows = []
    for m in GRID_QB:
        eh = np.where(R["qb_h"], m * off_h, off_h) + def_a
        ea = np.where(R["qb_a"], m * off_a, off_a) + def_h
        pred = beta[0] + beta[1] * (eh - ea) * ppt
        err = pred - R["margin"]
        rmse_all = float(np.sqrt(np.mean(err ** 2)))
        rmse_qb = float(np.sqrt(np.mean(err[R["qb_h"] | R["qb_a"]] ** 2)))
        qb_rows.append({"qb_mult": m, "rmse_all": rmse_all,
                        "rmse_qb_subset": rmse_qb,
                        "n_qb_games": int(len(qb_games))})
    pick = min(qb_rows, key=lambda r: r["rmse_qb_subset"] if use_subset
               else r["rmse_all"])
    out = {"half_life_days": best["half_life"], "ridge_lambda": best["lambda"],
           "offseason_keep": best["keep"], "gamma": best["gamma"],
           "qb_mult": pick["qb_mult"], "tuning_rmse_2020": best["rmse"],
           "hfa_fit": best["hfa"], "beta_fit": best["beta"],
           "qb_tuning_on_subset": bool(use_subset),
           "grid_results": results, "qb_grid": qb_rows}
    (DATA / "hyperparams.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in
                      ("half_life_days", "ridge_lambda", "offseason_keep",
                       "gamma", "qb_mult", "tuning_rmse_2020")}, indent=2))
    return out


def build() -> None:
    plays, games, consts = _load_all()
    hp = json.loads((DATA / "hyperparams.json").read_text())
    ppd, kappa = consts["ppd_plays_per_drive"], consts["kappa_epa_success_gap"]
    gamma = hp["gamma"]
    teams = sorted(set(games["home_team"]) | set(games["away_team"]))
    tidx = {t: i for i, t in enumerate(teams)}
    pbg = {gid: g for gid, g in plays.groupby("game_id")}
    pbg["__empty__"] = plays.iloc[0:0]
    snaps = []
    for game, snap in _pass(pbg, games, teams, hp["half_life_days"],
                            hp["ridge_lambda"], hp["offseason_keep"]):
        Oe, Ae, Os, As = snap
        row = {"game_id": game.game_id}
        for side, t in (("home", game.home_team), ("away", game.away_team)):
            i = tidx[t]
            row[f"{side}_O"] = float(ppd * (Oe[i] + gamma * kappa * Os[i]))
            row[f"{side}_DefStr"] = float(-ppd * (Ae[i] + gamma * kappa * As[i]))
        snaps.append(row)
    S = pd.DataFrame(snaps).set_index("game_id")
    gs1 = pd.read_parquet(V1DATA / "game_strengths.parquet")
    gs2 = gs1.copy()
    for col in ("home_O", "away_O", "home_DefStr", "away_DefStr"):
        gs2[col] = S.loc[gs2["game_id"], col].to_numpy()
    gs2.to_parquet(DATA / "game_strengths_v2.parquet", index=False)
    # drive features: v1 frame with eff_diff recomputed from v2 snapshots
    feats = pd.read_parquet(V1DATA / "drive_features.parquet")
    gmap = games.set_index("game_id")[["home_team", "away_team"]]
    snap_idx = S
    poss_side = np.where(feats["posteam"].to_numpy()
                         == feats["game_id"].map(gmap["home_team"]).to_numpy(),
                         "home", "away")
    def_side = np.where(poss_side == "home", "away", "home")
    gid = feats["game_id"].to_numpy()
    o_vals = np.array([snap_idx.loc[g, f"{s}_O"]
                       for g, s in zip(gid, poss_side)])
    d_vals = np.array([snap_idx.loc[g, f"{s}_DefStr"]
                       for g, s in zip(gid, def_side)])
    feats["eff_diff"] = o_vals - d_vals
    feats.to_parquet(DATA / "drive_features_v2.parquet", index=False)
    print(f"game_strengths_v2 rows={len(gs2)} drive_features_v2 rows={len(feats)}")
    print("O range", float(S['home_O'].min()), float(S['home_O'].max()))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "tune":
        tune()
    elif cmd == "build":
        build()
    else:
        raise SystemExit(f"unknown subcommand {cmd}")
