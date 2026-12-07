"""MOD-33 grading harness (PREREG-AMENDMENT: Fixes 1-3, bars unchanged).

Two modes:
  measure  folds graded on RAW simulator output (identity calibration).
           Used for the Fix 1 measurement step (2021-2024).
  full     folds graded through the Fix 2 calibration layer, fitted
           sequentially on prior folds only (2020 calibration pass first).

Usage:
  python -m nfl.drive_sim_v2.grade_v2 --mode measure --folds 2021,2022,2023,2024
  python -m nfl.drive_sim_v2.grade_v2 --mode full --folds 2020,2021,2022,2023,2024,2025

Raw per-fold simulation rows are checkpointed under outputs/ so a
reboot loses at most one fold; reruns skip checkpointed folds unless
--fresh is passed. --model resp selects the Fix 3 model/simulator
(response-possession endgame state) once built.
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from nfl.drive_sim.grade import devig_ml, grade_all, seed_for
from nfl.drive_sim.model import FoldModel, select_C
from nfl.drive_sim.simulator import GameParams, GameState, TeamParams, \
    simulate_from_state
from nfl.drive_sim_v2.calibration import Platt, apply_pmf, fit_delta_T

log = logging.getLogger("nfl.drive_sim_v2.grade")
LANE = Path.home() / "workspace" / "beezy" / "nfl-drive-sim-v2"
V1LANE = Path.home() / "workspace" / "beezy" / "nfl-drive-sim"
DATA = LANE / "data"
V1DATA = V1LANE / "data"
OUT = LANE / "outputs"
N_SIMS = 20_000
M_SUPPORT = np.arange(-60, 61)
T_SUPPORT = np.arange(0, 121)


def game_params_v2(snap: pd.Series, game: pd.Series,
                   qb_mult: float) -> GameParams:
    def tp(side: str) -> TeamParams:
        O = float(snap[f"{side}_O"])
        if bool(snap[f"{side}_qb_change"]):
            O *= qb_mult
        return TeamParams(O=O, DefStr=float(snap[f"{side}_DefStr"]),
                          tov_off=float(snap[f"{side}_tov_off"]),
                          tov_forced=float(snap[f"{side}_tov_forced"]),
                          rz=float(snap[f"{side}_rz"]),
                          rz_allowed=float(snap[f"{side}_rz_allowed"]),
                          pace=float(snap[f"{side}_pace"]))
    return GameParams(home=tp("home"), away=tp("away"),
                      is_dome=str(game["roof"]).lower() in ("dome", "closed"),
                      season=int(game["season"]))


def simulate_fold(s: int, model_kind: str, qb_mult: float,
                  C: float) -> tuple[pd.DataFrame, np.ndarray]:
    drives = pd.read_parquet(V1DATA / "drives.parquet")
    games = pd.read_parquet(V1DATA / "games.parquet")
    strengths = pd.read_parquet(DATA / "game_strengths_v2.parquet") \
        .set_index("game_id")
    feats = pd.read_parquet(DATA / "drive_features_v2.parquet")
    if model_kind == "resp":
        from nfl.drive_sim_v2.model_v2 import FoldModelV2 as FM
        from nfl.drive_sim_v2.simulator_v2 import simulate_from_state_v2 as sim_fn
    else:
        FM, sim_fn = FoldModel, simulate_from_state
    model = FM(drives[drives["season"] < s], feats[feats["season"] < s], C)
    tr = games[games["season"] < s]
    sig_m = float((tr["home_score"] - tr["away_score"]
                   + tr["spread_line"]).std())
    sig_t = float((tr["home_score"] + tr["away_score"]
                   - tr["total_line"]).std())
    rows = []
    zone_tot = np.zeros((4, 9), dtype=np.int64)
    season_games = games[games["season"] == s].sort_values("gameday")
    for game in season_games.itertuples(index=False):
        g = pd.Series(game._asdict())
        snap = strengths.loc[g["game_id"]]
        params = game_params_v2(snap, g, qb_mult)
        rng = np.random.default_rng(seed_for(g["game_id"]))
        parts, zone_counts = [], None
        for recv_home in (True, False):
            st = GameState(half=1, clock_remaining_s=1800.0, score_diff=0,
                           total_points=0, possession_home=recv_home,
                           start_yardline_100=None,
                           receiving_2h_home=not recv_home)
            r = sim_fn(st, params, model, N_SIMS // 2, rng, trace=True)
            parts.append(r)
            zone_counts = r["zone_counts"] if zone_counts is None \
                else zone_counts + r["zone_counts"]
        zone_tot += zone_counts
        m = np.concatenate([p["margin"] for p in parts])
        t = np.concatenate([p["total"] for p in parts])
        mh = np.bincount((np.clip(m, -60, 60) + 60).astype(int),
                         minlength=121)[:121] / len(m)
        th = np.bincount(np.clip(t, 0, 120).astype(int),
                         minlength=121)[:121] / len(t)
        row = {
            "game_id": g["game_id"], "season": s,
            "margin_actual": float(g["home_score"] - g["away_score"]),
            "total_actual": float(g["home_score"] + g["away_score"]),
            "spread_line": float(g["spread_line"]),
            "total_line": float(g["total_line"]),
            "sig_m": sig_m, "sig_t": sig_t,
            "p_close_ml": devig_ml(float(g["home_moneyline"]),
                                   float(g["away_moneyline"])),
            "p_ot": float(np.mean(np.concatenate(
                [p["went_ot"] for p in parts]))),
            "mean_drives": float(np.mean(np.concatenate(
                [p["n_drives"] for p in parts]))),
            "pts_f2_h1": float(np.mean(np.concatenate(
                [p["pts_f2_h1"] for p in parts]))),
            "pts_f2_h2": float(np.mean(np.concatenate(
                [p["pts_f2_h2"] for p in parts]))),
        }
        for k in range(121):
            row[f"mh_{k - 60}"] = float(mh[k])
            row[f"th_{k}"] = float(th[k])
        rows.append(row)
    return pd.DataFrame(rows), zone_tot


def _cond_probs(mh: np.ndarray, th: np.ndarray, spread: float,
                tline: float) -> dict:
    """Conditioned market probabilities from PMFs (v1 conditioning)."""
    p_tie = float(mh[M_SUPPORT == 0][0])
    p_win = float(mh[M_SUPPORT > 0].sum())
    p_cover_raw = float(mh[M_SUPPORT > -spread].sum())
    p_push_s = float(mh[M_SUPPORT == -spread][0]) \
        if float(-spread).is_integer() and -60 <= -spread <= 60 else 0.0
    p_over_raw = float(th[T_SUPPORT > tline].sum())
    p_push_t = float(th[T_SUPPORT == tline][0]) \
        if float(tline).is_integer() and 0 <= tline <= 120 else 0.0
    return {
        "p_tie": p_tie, "p_push_spread": p_push_s, "p_push_total": p_push_t,
        "ml_c": p_win / max(1 - p_tie, 1e-9),
        "sp_c": p_cover_raw / max(1 - p_push_s, 1e-9),
        "to_c": p_over_raw / max(1 - p_push_t, 1e-9),
        "p_win_raw": p_win, "p_cover_raw": p_cover_raw,
        "p_over_raw": p_over_raw,
    }


def _finalize_row(raw: pd.Series, mh: np.ndarray, th: np.ndarray,
                  platt: dict | None) -> dict:
    """Build a v1-grade_all-compatible row from (possibly calibrated)
    PMFs; Platt applied to conditioned probs, then un-conditioned."""
    cp = _cond_probs(mh, th, raw["spread_line"], raw["total_line"])
    ml_c, sp_c, to_c = cp["ml_c"], cp["sp_c"], cp["to_c"]
    if platt is not None:
        ml_c = float(platt["ml"].apply(np.array([ml_c]))[0])
        sp_c = float(platt["spread"].apply(np.array([sp_c]))[0])
        to_c = float(platt["total"].apply(np.array([to_c]))[0])
    e_m = float((mh * M_SUPPORT).sum())
    e_t = float((th * T_SUPPORT).sum())
    sd_m = float(np.sqrt((mh * (M_SUPPORT - e_m) ** 2).sum()))
    sd_t = float(np.sqrt((th * (T_SUPPORT - e_t) ** 2).sum()))

    def q(support, pmf, pct):
        c = np.cumsum(pmf)
        return float(support[min(np.searchsorted(c, pct / 100), len(support) - 1)])
    row = dict(raw)
    for k in range(121):
        row[f"mh_{k - 60}"] = float(mh[k])
    row.update({
        "e_margin": e_m, "sd_margin": sd_m, "e_total": e_t, "sd_total": sd_t,
        "p_win": ml_c * (1 - cp["p_tie"]), "p_tie": cp["p_tie"],
        "p_cover": sp_c * (1 - cp["p_push_spread"]),
        "p_push_spread": cp["p_push_spread"],
        "p_over": to_c * (1 - cp["p_push_total"]),
        "p_push_total": cp["p_push_total"],
        "p_abs3": float(mh[M_SUPPORT == 3][0] + mh[M_SUPPORT == -3][0]),
        "p_abs7": float(mh[M_SUPPORT == 7][0] + mh[M_SUPPORT == -7][0]),
        "p_abs2": float(mh[M_SUPPORT == 2][0] + mh[M_SUPPORT == -2][0]),
    })
    for pct in (10, 25, 75, 90):
        row[f"m_q{pct}"] = q(M_SUPPORT, mh, pct)
        row[f"t_q{pct}"] = q(T_SUPPORT, th, pct)
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["measure", "full"], required=True)
    ap.add_argument("--folds", default="2021,2022,2023,2024,2025")
    ap.add_argument("--model", choices=["v1", "resp"], default="v1")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--calib", choices=["shift", "noshift", "platt",
                                          "plattsm"],
                    default="shift",
                    help="full mode only: 'noshift' = hillclimb attempt 3b, "
                         "temperature + Platt with the integer mean shift "
                         "forced to 0; 'platt' = attempt 3c, Platt only, "
                         "PMF left exactly raw; 'plattsm' = attempt 3d, "
                         "Platt on ML+spread only, totals raw "
                         "(PREREG-AMENDMENT notes)")
    args = ap.parse_args()
    folds = [int(x) for x in args.folds.split(",")]
    OUT.mkdir(parents=True, exist_ok=True)
    hp = json.loads((DATA / "hyperparams.json").read_text())
    qb_mult = float(hp["qb_mult"])
    feats = pd.read_parquet(DATA / "drive_features_v2.parquet")
    C = select_C(feats)
    log.info("selected C=%s qb_mult=%s", C, qb_mult)
    tag = f"{args.model}_{args.mode}"
    if args.mode == "full" and args.calib != "shift":
        tag += f"_{args.calib}"

    raw_by_fold: dict[int, pd.DataFrame] = {}
    zone_scored = np.zeros((4, 9), dtype=np.int64)
    for s in folds:
        ck = OUT / f"raw_{args.model}_fold{s}.parquet"
        zk = OUT / f"zone_{args.model}_fold{s}.npy"
        if ck.exists() and not args.fresh:
            raw_by_fold[s] = pd.read_parquet(ck)
            zt = np.load(zk)
            log.info("fold %d from checkpoint", s)
        else:
            df, zt = simulate_fold(s, args.model, qb_mult, C)
            df.to_parquet(ck, index=False)
            np.save(zk, zt)
            raw_by_fold[s] = df
            log.info("fold %d simulated (%d games)", s, len(df))
        if s >= 2021:
            zone_scored += zt

    # ---- assemble graded rows (sequential calibration in full mode) ----
    graded_rows: list[dict] = []
    calib_log: dict[str, dict] = {}
    fit_mh: list[np.ndarray] = []
    fit_th: list[np.ndarray] = []
    fit_ma: list[float] = []
    fit_ta: list[float] = []
    fit_market: dict[str, tuple[list, list]] = {
        "ml": ([], []), "spread": ([], []), "total": ([], [])}
    for s in sorted(folds):
        raw = raw_by_fold[s]
        mh_raw = raw[[f"mh_{k - 60}" for k in range(121)]].to_numpy()
        th_raw = raw[[f"th_{k}" for k in range(121)]].to_numpy()
        if args.mode == "full" and fit_mh:
            dm, Tm = fit_delta_T(np.array(fit_mh), M_SUPPORT,
                                 np.array(fit_ma))
            dt, Tt = fit_delta_T(np.array(fit_th), T_SUPPORT,
                                 np.array(fit_ta))
            if args.calib == "noshift":
                dm, dt = 0, 0
            elif args.calib in ("platt", "plattsm"):
                dm, dt, Tm, Tt = 0, 0, 1.0, 1.0
            platt = {}
            for mk in ("ml", "spread", "total"):
                ps, ys = fit_market[mk]
                platt[mk] = Platt().fit(np.array(ps), np.array(ys))
            if args.calib == "plattsm":
                platt["total"] = Platt()  # unfitted = identity pass-through
            calib_log[str(s)] = {"delta_m": dm, "T_m": Tm,
                                 "delta_t": dt, "T_t": Tt,
                                 "n_fit_games": len(fit_mh)}
        else:
            dm, Tm, dt, Tt, platt = 0, 1.0, 0, 1.0, None
            if args.mode == "full":
                calib_log[str(s)] = {"delta_m": 0, "T_m": 1.0, "delta_t": 0,
                                     "T_t": 1.0, "n_fit_games": 0,
                                     "note": "calibration base fold"}
        fold_rows = []
        for i, (_, r) in enumerate(raw.iterrows()):
            mh = apply_pmf(mh_raw[i], dm, Tm)
            th = apply_pmf(th_raw[i], dt, Tt)
            fold_rows.append(_finalize_row(r, mh, th, platt))
            # accumulate fitting state from this fold's transformed PMFs
            cp = _cond_probs(mh, th, r["spread_line"], r["total_line"])
            if r["margin_actual"] != 0:
                fit_market["ml"][0].append(cp["ml_c"])
                fit_market["ml"][1].append(
                    1.0 if r["margin_actual"] > 0 else 0.0)
            if r["margin_actual"] != -r["spread_line"]:
                fit_market["spread"][0].append(cp["sp_c"])
                fit_market["spread"][1].append(
                    1.0 if r["margin_actual"] > -r["spread_line"] else 0.0)
            if r["total_actual"] != r["total_line"]:
                fit_market["total"][0].append(cp["to_c"])
                fit_market["total"][1].append(
                    1.0 if r["total_actual"] > r["total_line"] else 0.0)
        graded_rows.extend(fold_rows)
        fit_mh.extend(list(mh_raw))
        fit_th.extend(list(th_raw))
        fit_ma.extend(raw["margin_actual"].tolist())
        fit_ta.extend(raw["total_actual"].tolist())

    gr = pd.DataFrame(graded_rows)
    scored = gr[gr["season"] >= 2021].copy()
    games = pd.read_parquet(V1DATA / "games.parquet")
    games["margin"] = games["home_score"] - games["away_score"]
    games["total_actual"] = games["home_score"] + games["away_score"]
    drives = pd.read_parquet(V1DATA / "drives.parquet")
    results = grade_all(scored, games, drives, zone_scored)
    v1res = json.loads((V1LANE / "outputs" / "results.json").read_text())
    results["actual_pts_f2_h1"] = v1res["actual_pts_f2_h1"]
    results["actual_pts_f2_h2"] = v1res["actual_pts_f2_h2"]
    results["selected_C"] = C
    results["qb_mult"] = qb_mult
    results["calibration"] = calib_log
    results["per_fold"] = per_fold_metrics(scored, games, drives)
    results["v1_reference"] = {
        k: v1res[k] for k in ("margin_rmse", "total_rmse", "sim_p_abs3",
                              "sim_ot_rate", "actual_ot_rate",
                              "sim_pts_f2_h1", "sim_pts_f2_h2",
                              "actual_pts_f2_h1", "actual_pts_f2_h2")}
    out_name = f"results_{tag}.json"
    (OUT / out_name).write_text(json.dumps(results, indent=2, default=float))
    scored.to_parquet(OUT / f"game_rows_{tag}.parquet", index=False)
    print(json.dumps({k: results[k] for k in
                      ("margin_rmse", "total_rmse", "sim_p_abs3",
                       "sim_ot_rate")}, indent=2))
    print("per-fold:", json.dumps(results["per_fold"], indent=2, default=float))


def per_fold_metrics(gr: pd.DataFrame, games: pd.DataFrame,
                     drives: pd.DataFrame) -> dict:
    out = {}
    ot = drives.groupby("game_id")["half"].max()
    for s, sub in gr.groupby("season"):
        gact = games[games["season"] == s]
        out[str(int(s))] = {
            "n": int(len(sub)),
            "margin_rmse": float(np.sqrt(np.mean(
                (sub["e_margin"] - sub["margin_actual"]) ** 2))),
            "total_rmse": float(np.sqrt(np.mean(
                (sub["e_total"] - sub["total_actual"]) ** 2))),
            "sim_p_abs3": float(sub["p_abs3"].mean()),
            "actual_p_abs3": float((gact["margin"].abs() == 3).mean()),
            "sim_ot_rate": float(sub["p_ot"].mean()),
            "actual_ot_rate": float(
                (ot.loc[gact["game_id"]] == 3).mean()),
        }
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
