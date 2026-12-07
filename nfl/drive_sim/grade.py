"""Day 4: 5-fold walk-forward grading + 2025 drive-boundary WP benchmark.

Grades MOD-NFL-DRIVE-v1 against every bar in
~/workspace/beezy/nfl-drive-sim/PREREG.md (bars from RUL-20261203-C).
Writes outputs/game_rows.parquet, outputs/results.json, and a kill-ledger
row. The executable-line leg is a forward gate by preregistration (no
timestamped tape exists for 2021-2025) and is reported as NOT RUN here.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

from nfl.drive_sim.model import FoldModel, select_C
from nfl.drive_sim.simulator import GameParams, GameState, TeamParams, simulate_from_state

log = logging.getLogger("nfl.drive_sim.grade")
LANE = Path.home() / "workspace" / "beezy" / "nfl-drive-sim"
DATA = LANE / "data"
OUT = LANE / "outputs"
FOLDS = [2021, 2022, 2023, 2024, 2025]
N_SIMS = 20_000
ALT_RUNGS = [2.5, 3.0, 3.5, 6.5, 7.0, 7.5]


def seed_for(game_id: str) -> int:
    return int(hashlib.md5(game_id.encode()).hexdigest()[:8], 16)


def game_params(snap: pd.Series, game: pd.Series) -> GameParams:
    def tp(side: str) -> TeamParams:
        O = float(snap[f"{side}_O"])
        if bool(snap[f"{side}_qb_change"]):
            O *= 0.25  # ruled QB-discontinuity regression (75% toward mean)
        return TeamParams(O=O, DefStr=float(snap[f"{side}_DefStr"]),
                          tov_off=float(snap[f"{side}_tov_off"]),
                          tov_forced=float(snap[f"{side}_tov_forced"]),
                          rz=float(snap[f"{side}_rz"]),
                          rz_allowed=float(snap[f"{side}_rz_allowed"]),
                          pace=float(snap[f"{side}_pace"]))
    return GameParams(home=tp("home"), away=tp("away"),
                      is_dome=str(game["roof"]).lower() in ("dome", "closed"),
                      season=int(game["season"]))


def simulate_game(game, snap, model) -> dict:
    params = game_params(snap, game)
    rng = np.random.default_rng(seed_for(game["game_id"]))
    parts = []
    zone_counts = None
    for recv_home in (True, False):
        st = GameState(half=1, clock_remaining_s=1800.0, score_diff=0,
                       total_points=0, possession_home=recv_home,
                       start_yardline_100=None, receiving_2h_home=not recv_home)
        r = simulate_from_state(st, params, model, N_SIMS // 2, rng, trace=True)
        parts.append(r)
        zone_counts = r["zone_counts"] if zone_counts is None \
            else zone_counts + r["zone_counts"]
    m = np.concatenate([p["margin"] for p in parts])
    t = np.concatenate([p["total"] for p in parts])
    return {"margin": m, "total": t, "parts": parts, "zone_counts": zone_counts}


def ece_slope_bias(p: np.ndarray, y: np.ndarray) -> dict:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    order = np.argsort(p)
    bins = np.array_split(order, 10)
    ece = float(sum(abs(y[b].mean() - p[b].mean()) * len(b) for b in bins) / len(y))
    logit = np.log(p / (1 - p))

    def nll(ab):
        z = ab[0] + ab[1] * logit
        return float(np.sum(np.logaddexp(0, z) - y * z))

    fit = minimize(nll, x0=np.array([0.0, 1.0]), method="BFGS")
    return {"ece": ece, "slope": float(fit.x[1]),
            "bias_pp": float((p.mean() - y.mean()) * 100)}


def devig_ml(home_ml: float, away_ml: float) -> float:
    def imp(ml):
        return 100 / (ml + 100) if ml > 0 else -ml / (-ml + 100)
    ph, pa = imp(home_ml), imp(away_ml)
    return ph / (ph + pa)


def normal_cover(mu: float, sigma: float, threshold: float) -> float:
    """P(X > threshold) for X~N(mu,sigma), continuity-corrected on integers,
    conditioned on not landing exactly on an integer threshold (push)."""
    if float(threshold).is_integer():
        p_over = 1 - norm.cdf((threshold + 0.5 - mu) / sigma)
        p_under = norm.cdf((threshold - 0.5 - mu) / sigma)
        return p_over / (p_over + p_under)
    return float(1 - norm.cdf((threshold - mu) / sigma))


def ll_of(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return y * np.log(p) + (1 - y) * np.log(1 - p)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    drives = pd.read_parquet(DATA / "drives.parquet")
    games = pd.read_parquet(DATA / "games.parquet")
    strengths = pd.read_parquet(DATA / "game_strengths.parquet").set_index("game_id")
    feats = pd.read_parquet(DATA / "drive_features.parquet")
    games["margin"] = games["home_score"] - games["away_score"]
    games["total_actual"] = games["home_score"] + games["away_score"]
    C = select_C(feats)
    log.info("selected C=%s", C)

    rows = []
    zone_tot = np.zeros((4, 9), dtype=np.int64)
    fold_models: dict[int, FoldModel] = {}
    for s in FOLDS:
        model = FoldModel(drives[drives["season"] < s],
                          feats[feats["season"] < s], C)
        fold_models[s] = model
        tr = games[games["season"] < s]
        sig_m = float((tr["margin"] + tr["spread_line"]).std())
        sig_t = float((tr["total_actual"] - tr["total_line"]).std())
        season_games = games[games["season"] == s].sort_values("gameday")
        for game in season_games.itertuples(index=False):
            g = pd.Series(game._asdict())
            snap = strengths.loc[g["game_id"]]
            sim = simulate_game(g, snap, model)
            m, t = sim["margin"], sim["total"]
            zone_tot += sim["zone_counts"]
            spread, tline = float(g["spread_line"]), float(g["total_line"])
            hist = np.bincount((np.clip(m, -60, 60) + 60).astype(int),
                               minlength=121)[:121] / len(m)
            row = {
                "game_id": g["game_id"], "season": s,
                "margin_actual": float(g["margin"]), "total_actual": float(g["total_actual"]),
                "spread_line": spread, "total_line": tline,
                "e_margin": float(m.mean()), "sd_margin": float(m.std()),
                "e_total": float(t.mean()), "sd_total": float(t.std()),
                "p_win": float((m > 0).mean()), "p_tie": float((m == 0).mean()),
                "p_cover": float((m > -spread).mean()),
                "p_push_spread": float((m == -spread).mean()) if float(-spread).is_integer() else 0.0,
                "p_over": float((t > tline).mean()),
                "p_push_total": float((t == tline).mean()) if float(tline).is_integer() else 0.0,
                "p_abs3": float((np.abs(m) == 3).mean()),
                "p_abs7": float((np.abs(m) == 7).mean()),
                "p_abs2": float((np.abs(m) == 2).mean()),
                "p_ot": float(np.mean(np.concatenate([p["went_ot"] for p in sim["parts"]]))),
                "mean_drives": float(np.mean(np.concatenate([p["n_drives"] for p in sim["parts"]]))),
                "pts_f2_h1": float(np.mean(np.concatenate([p["pts_f2_h1"] for p in sim["parts"]]))),
                "pts_f2_h2": float(np.mean(np.concatenate([p["pts_f2_h2"] for p in sim["parts"]]))),
                "sig_m": sig_m, "sig_t": sig_t,
                "p_close_ml": devig_ml(float(g["home_moneyline"]), float(g["away_moneyline"])),
            }
            for q in (10, 25, 75, 90):
                row[f"m_q{q}"] = float(np.percentile(m, q))
                row[f"t_q{q}"] = float(np.percentile(t, q))
            for k in range(121):
                row[f"mh_{k - 60}"] = float(hist[k])
            rows.append(row)
        # checkpoint after each fold so a long run can resume/lose at most
        # one fold (rows + zone totals are the only state grade_all needs)
        pd.DataFrame(rows).to_parquet(OUT / "game_rows.parquet", index=False)
        np.save(OUT / "zone_tot.npy", zone_tot)
        log.info("fold %d done (%d games)", s, len(season_games))
    gr = pd.DataFrame(rows)
    gr.to_parquet(OUT / "game_rows.parquet", index=False)
    results = grade_all(gr, games, drives, zone_tot)
    results.update(actual_final2(games))
    results["selected_C"] = C
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=float))
    print(json.dumps(results, indent=2, default=float))


def actual_final2(games: pd.DataFrame) -> dict:
    """Actual points scored in the final 2:00 of each half, per game, from
    play-level score increments (cached after the first pull)."""
    cache = DATA / "actual_f2.parquet"
    if cache.exists():
        f2 = pd.read_parquet(cache)
    else:
        from nfl.data.read import load
        cols = ["game_id", "play_id", "game_half", "half_seconds_remaining",
                "total_home_score", "total_away_score"]
        frames = [load("pbp", seasons=[s], columns=cols) for s in FOLDS]
        p = pd.concat(frames, ignore_index=True).sort_values(["game_id", "play_id"])
        p["tot"] = p["total_home_score"] + p["total_away_score"]
        p["inc"] = p.groupby("game_id")["tot"].diff().fillna(0)
        late = p[p["half_seconds_remaining"] <= 120]
        f2 = late.groupby(["game_id", "game_half"])["inc"].sum().unstack(fill_value=0)
        f2 = f2.rename(columns={"Half1": "f2_h1", "Half2": "f2_h2"}).reset_index()
        f2.to_parquet(cache, index=False)
    g = games[games["season"].isin(FOLDS)][["game_id"]].merge(f2, on="game_id", how="left")
    return {"actual_pts_f2_h1": float(g["f2_h1"].mean()),
            "actual_pts_f2_h2": float(g["f2_h2"].mean())}


def grade_all(gr: pd.DataFrame, games: pd.DataFrame, drives: pd.DataFrame,
              zone_tot: np.ndarray) -> dict:
    R: dict = {}
    act = games[games["season"].isin(FOLDS)]
    # --- accuracy ---
    R["margin_rmse"] = float(np.sqrt(np.mean((gr["e_margin"] - gr["margin_actual"]) ** 2)))
    R["total_rmse"] = float(np.sqrt(np.mean((gr["e_total"] - gr["total_actual"]) ** 2)))
    R["sd_etotal_ratio"] = float(gr["e_total"].std() / act["total_line"].std())
    # --- PIT coverage ---
    for name, col, qs in (("margin", "margin_actual", (25, 75)), ("margin80", "margin_actual", (10, 90)),
                          ("total", "total_actual", (25, 75)), ("total80", "total_actual", (10, 90))):
        pre = "m" if name.startswith("margin") else "t"
        lo = gr[f"{pre}_q{qs[0]}"]
        hi = gr[f"{pre}_q{qs[1]}"]
        R[f"pit_{name}"] = float(((gr[col] >= lo) & (gr[col] <= hi)).mean())
    # --- market calibration + blend ---
    markets = {}
    # ML: condition on non-tie
    ml = gr[gr["margin_actual"] != 0].copy()
    ml["y"] = (ml["margin_actual"] > 0).astype(float)
    ml["p_sim"] = ml["p_win"] / (1 - ml["p_tie"])
    ml["p_close"] = ml["p_close_ml"]
    # spread: condition on non-push
    sp = gr.copy()
    sp["y"] = (sp["margin_actual"] > -sp["spread_line"]).astype(float)
    push = (sp["margin_actual"] == -sp["spread_line"])
    sp = sp[~push]
    sp["p_sim"] = sp["p_cover"] / (1 - sp["p_push_spread"])
    sp["p_close"] = [normal_cover(-r.spread_line, r.sig_m, -r.spread_line)
                     for r in sp.itertuples()]
    # total
    to = gr.copy()
    to["y"] = (to["total_actual"] > to["total_line"]).astype(float)
    push_t = to["total_actual"] == to["total_line"]
    to = to[~push_t]
    to["p_sim"] = to["p_over"] / (1 - to["p_push_total"])
    to["p_close"] = [normal_cover(r.total_line, r.sig_t, r.total_line)
                     for r in to.itertuples()]
    rng = np.random.default_rng(20261203)
    for name, df in (("ml", ml), ("spread", sp), ("total", to)):
        cal = ece_slope_bias(df["p_sim"].to_numpy(), df["y"].to_numpy())
        ll_close = ll_of(df["p_close"].to_numpy(), df["y"].to_numpy())
        ws = np.arange(0.0, 0.401, 0.01)
        lls = []
        for w in ws:
            pb = w * df["p_sim"].to_numpy() + (1 - w) * df["p_close"].to_numpy()
            lls.append(ll_of(pb, df["y"].to_numpy()).mean())
        w_star = float(ws[int(np.argmax(lls))])
        pb = w_star * df["p_sim"].to_numpy() + (1 - w_star) * df["p_close"].to_numpy()
        ll_blend = ll_of(pb, df["y"].to_numpy())
        diff = ll_blend - ll_close
        boots = []
        n = len(df)
        for _ in range(2000):
            ii = rng.integers(0, n, n)
            boots.append(diff[ii].mean())
        blend_cal = ece_slope_bias(pb, df["y"].to_numpy())
        markets[name] = {
            **cal, "w_star": w_star,
            "ll_close": float(ll_close.mean()), "ll_blend": float(ll_blend.mean()),
            "uplift_lb95": float(np.percentile(boots, 2.5)),
            "blend_slope": blend_cal["slope"],
        }
    R["markets"] = markets
    # --- alt-rung key-number check (paired LL, sim vs normal-converted close) ---
    alt = {}
    for r in ALT_RUNGS:
        for side, ev in (("home", 1), ("away", -1)):
            thr = r * ev
            y = (gr["margin_actual"] * ev > r).astype(float)
            push_m = (gr["margin_actual"] * ev == r)
            keep = ~push_m
            p_sim = np.array([sum(gr.iloc[i][f"mh_{k}"] for k in range(-60, 61)
                                  if k * ev > r) for i in range(len(gr))])
            p_sim = p_sim / np.maximum(1 - np.array(
                [gr.iloc[i][f"mh_{int(r) * ev}"] if float(r).is_integer() else 0.0
                 for i in range(len(gr))]), 1e-9)
            p_norm = np.array([normal_cover(-gr.iloc[i]["spread_line"],
                                            gr.iloc[i]["sig_m"], thr)
                               for i in range(len(gr))])
            d = ll_of(p_sim[keep], y[keep]) - ll_of(p_norm[keep], y[keep])
            alt[f"{side}_{r}"] = float(d.mean())
    R["alt_rung_ll_diff"] = alt
    R["alt_rung_any_uplift"] = bool(any(v > 0 for v in alt.values()))
    # --- shape test ---
    R["sim_p_abs3"] = float(gr["p_abs3"].mean())
    R["sim_p_abs7"] = float(gr["p_abs7"].mean())
    R["sim_p_abs2"] = float(gr["p_abs2"].mean())
    R["actual_p_abs3"] = float((act["margin"].abs() == 3).mean())
    R["actual_p_abs7"] = float((act["margin"].abs() == 7).mean())
    R["shape_ratio_3_over_2"] = float(gr["p_abs3"].mean() / max(gr["p_abs2"].mean(), 1e-9))
    for k in (1, 2, 4, 5, 8):
        R[f"sim_p_abs{k}"] = float(gr[f"mh_{k}"].mean() + gr[f"mh_{-k}"].mean())
        R[f"actual_p_abs{k}"] = float((act["margin"].abs() == k).mean())
    # --- audits ---
    R["sim_drives_per_game"] = float(gr["mean_drives"].mean())
    R["actual_drives_per_game"] = float(
        len(drives[drives["season"].isin(FOLDS)]) / len(act))
    ot_games = drives[drives["season"].isin(FOLDS)].groupby("game_id")["half"].max()
    R["actual_ot_rate"] = float((ot_games == 3).mean())
    R["sim_ot_rate"] = float(gr["p_ot"].mean())
    R["sim_pts_f2_h1"] = float(gr["pts_f2_h1"].mean())
    R["sim_pts_f2_h2"] = float(gr["pts_f2_h2"].mean())
    # zone shares: sim traced vs actual drives
    from nfl.drive_sim.simulator import TRACE_OUTCOMES
    zc = zone_tot / np.maximum(zone_tot.sum(axis=1, keepdims=True), 1)
    dv = drives[drives["season"].isin(FOLDS)].copy()
    dv["zone"] = np.clip(np.digitize(dv["start_yardline_100"], [25, 50, 75]), 0, 3)
    zone_audit = {}
    for z in range(4):
        sub = dv[dv["zone"] == z]
        entry = {}
        for o in ("FG_GOOD", "FG_MISS", "PUNT", "DOWNS_FAIL"):
            entry[f"sim_{o}"] = float(zc[z, TRACE_OUTCOMES.index(o if o != "FG_GOOD" else "FG_GOOD")])
            entry[f"act_{o}"] = float((sub["outcome"] == o).mean())
        entry["sim_fg_all"] = entry["sim_FG_GOOD"] + entry["sim_FG_MISS"]
        entry["act_fg_all"] = entry["act_FG_GOOD"] + entry["act_FG_MISS"]
        zone_audit[f"zone{z}"] = entry
    R["zone_audit"] = zone_audit
    return R


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
