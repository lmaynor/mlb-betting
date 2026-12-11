"""OPS-188 locked grade pipeline. THE deferred grade is this one command:

    ~/workspace/.minutes-venv/bin/python run_grade.py

run from this package directory. It refuses to run below the
preregistered memory gate (config.MIN_MEM_AVAILABLE_MB) unless --force
is passed by the owner, and it refuses to claim a grade below the
Gate-1 accrual floor (150 settled lined player-games on the forward
BestBook tape). Steps: causal features (fit/dev windows per PREREG) ->
fit NB2 on the fit window -> causal production refit through
2026-11-29 -> predict the forward panel -> grade ONCE against the
PREREG bars with the full shard scorecard -> write outputs/grade.json
and outputs/graded_panel.parquet (all shard columns stored).
The fit/grade was NOT run in the Dec 10, 2026 build lane (owner-deferred).
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402
import features  # noqa: E402
import grade as grade_mod  # noqa: E402
import grading_protocol  # noqa: E402
import model  # noqa: E402
import panel as panel_mod  # noqa: E402


def mem_available_mb():
    with open("/proc/meminfo") as fh:
        for line in fh:
            if line.startswith("MemAvailable"):
                return int(line.split()[1]) // 1024
    return 0


def load_frames():
    skater = pd.read_csv(os.path.expanduser(config.SKATER_MASTER), low_memory=False)
    team = pd.read_csv(os.path.expanduser(config.TEAM_MASTER), low_memory=False)
    games = pd.read_csv(os.path.expanduser(config.GAMES_MASTER), low_memory=False)
    skater = skater[~skater["season_year"].isin(config.EXCLUDED_SEASONS)]
    return skater, team, games


def build_features(skater, team):
    feat = features.build_player_features(skater)
    env = features.build_team_pp_environment(team)
    feat = feat.merge(env[["game_id", "team_id", "team_ppg_ewm10", "team_ppg_ewm25",
                           "opp_ppga_ewm25", "opp_pim_ewm25"]],
                      on=["game_id", "team_id"], how="left")
    # prior-season nhl-advanced pp_share (completed seasons only)
    try:
        adv = pd.read_csv(os.path.expanduser(config.NHL_ADV_STRENGTH_TOI))
        prior = (adv.sort_values("season_start")
                 .groupby("player_id")
                 .apply(lambda g: g.assign(prior_pp_share=g["pp_share"].shift(1)),
                        include_groups=False).reset_index(drop=True))
        feat = feat.merge(prior[["player_id", "season_start", "prior_pp_share"]],
                          left_on=["player_id", "season_year"],
                          right_on=["player_id", "season_start"], how="left")
    except Exception:
        feat["prior_pp_share"] = np.nan
    feat = features.add_shard_columns(feat, team)
    return feat


def predict_all(feat, panel, beta, alpha_active):
    d = panel.merge(feat, on=["player_id", "game_id"], how="left",
                    suffixes=("", "_f"))
    X = model.design_matrix(d)
    # Explicit exclusion (MOD-44 dev fix, Dec 11, 2026): a panel row
    # whose design row is non-finite after the causal priors in
    # design_matrix (e.g. no feature row in the master) is unmodelable;
    # it is dropped here and counted in d.attrs, never patched over.
    keep = np.isfinite(X).all(axis=1)
    d.attrs["excluded_nonfinite_design_rows"] = int((~keep).sum())
    d = d[keep].reset_index(drop=True)
    X = X[keep]
    pmf, _mu = model.predict_pmf(X, beta, alpha_active)
    rp = model.rung_probs(pmf, rungs=tuple(sorted(set(d["line"]))))
    d["p_model_over"] = [rp[float(L)][i] for i, L in enumerate(d["line"])]
    d["p_model"] = np.where(d["side"] == "over", d["p_model_over"],
                            1 - d["p_model_over"])
    naive = model.naive_baseline(d)
    arm_a = model.two_stage_arm(d)
    arm_b = model.ops186_split_arm(d)
    for name, rate in (("p_naive", naive), ("p_arm_a", arm_a), ("p_arm_b", arm_b)):
        p_over = 1 - st.poisson.cdf(d["line"].apply(np.floor).to_numpy(), rate)
        d[name] = np.where(d["side"] == "over", p_over, 1 - p_over)
    return d


def main():
    if "--force" not in sys.argv and mem_available_mb() < config.MIN_MEM_AVAILABLE_MB:
        print(f"REFUSED: MemAvailable below {config.MIN_MEM_AVAILABLE_MB} MB gate "
              f"(preregistered). Re-run when memory clears, or owner passes --force.")
        return 2
    outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
    os.makedirs(outdir, exist_ok=True)
    skater, team, games = load_frames()
    feat = build_features(skater, team)

    panel_path = os.path.join(outdir, "panel_ppp_forward.parquet")
    if os.path.exists(panel_path):
        panel = pd.read_parquet(panel_path)
    else:
        panel, ledger = panel_mod.build_panel(skater=skater, games=games,
                                              team=team, feat=feat)
        panel.to_parquet(panel_path, index=False)
        with open(os.path.join(outdir, "panel_ledger.json"), "w") as fh:
            json.dump(ledger, fh, indent=2)
    settled = panel[~panel["void"]] if len(panel) else panel
    n_games = settled.groupby(["player_id", "game_id"]).ngroups if len(settled) else 0
    if n_games < config.GATE1_SETTLED_N and "--force" not in sys.argv:
        print(f"REFUSED: forward accrual below Gate 1 ({n_games} settled lined "
              f"player-games < {config.GATE1_SETTLED_N}). Lead only; no grade claimed.")
        return 3
    # ITEM 3 (Dec 11, 2026): the claim grade requires Gate 2 accrual
    # (>= 500 settled lined player-games). Between Gate 1 and Gate 2 the
    # grade stays locked in this lane; no --force was passed.
    if n_games < config.GATE2_SETTLED_N and "--force" not in sys.argv:
        blocked = {"grade_status": "LOCKED — accrual below Gate 2",
                   "settled_player_games": int(n_games),
                   "gate2_settled_n": config.GATE2_SETTLED_N,
                   "mem_available_mb": mem_available_mb(),
                   "mem_gate_mb": config.MIN_MEM_AVAILABLE_MB}
        with open(os.path.join(outdir, "grade.json"), "w") as fh:
            json.dump(blocked, fh, indent=2, default=str)
        print(f"REFUSED: forward accrual below Gate 2 ({n_games} settled lined "
              f"player-games < {config.GATE2_SETTLED_N}). Grade stays locked.")
        return 3

    # fit on the frozen fit window (population), PP-active mask for alpha
    pop = feat[(feat["date"] >= str(config.FIT_START))
               & (feat["date"] <= str(config.FIT_END)) & feat["played"]]
    pp_active = (pop["ppp_share_ewm25"].fillna(0) > 0.02).to_numpy()
    beta, _a_all, _a_act = model.fit_nb(model.design_matrix(pop),
                                        pop["actual_ppp"].to_numpy(dtype=float),
                                        pp_active)
    fit_dropped = model.fit_nb.last_dropped
    # --- Shared protocol gate (ITEM 4): dev-OOF calibration BEFORE any
    # holdout unseal. Dev predictions use ONLY the fit-window parameters
    # (beta / _a_act above) scored on the dev window; slope in
    # [0.85, 1.15], ECE <= 0.02, CDF unit tests green, or the holdout
    # stays sealed and the dev numbers are recorded instead.
    dev = feat[(feat["date"] >= str(config.DEV_START))
               & (feat["date"] <= str(config.DEV_END)) & feat["played"]]
    pmf_dev, _mu_dev = model.predict_pmf(model.design_matrix(dev), beta, _a_act)
    p_dev_all = 1.0 - pmf_dev[:, 0]
    y_dev_all = (dev["actual_ppp"].to_numpy(dtype=float) > 0.5).astype(float)
    # Explicit exclusion (MOD-44 dev fix, Dec 11, 2026): dev rows whose
    # outcome is not recorded in the master (power_play_points NaN,
    # 72 of 122,677 dev rows at the Dec 11 run) cannot be scored; they
    # are dropped from the gate by the recorded finite_fit_mask rule
    # and counted, not silently NaN-poisoning slope/ECE.
    dev_keep = model.finite_fit_mask(model.design_matrix(dev),
                                     dev["actual_ppp"].to_numpy(dtype=float))
    dev_excluded = int((~dev_keep).sum())
    p_dev = p_dev_all[dev_keep]
    y_dev = y_dev_all[dev_keep]
    pmf_dev = pmf_dev[dev_keep]
    gate = grading_protocol.dev_calibration_gate(p_dev, y_dev, pmf_dev)
    if not gate.passed:
        sealed = {"grade_status": "HOLDOUT SEALED — dev-OOF calibration gate failed",
                  "dev_calibration_gate": gate.as_dict(),
                  "fit_rows_dropped_nonfinite": int(fit_dropped),
                  "dev_rows_excluded_missing_outcome": dev_excluded,
                  "settled_player_games": int(n_games),
                  "mem_available_mb": mem_available_mb()}
        with open(os.path.join(outdir, "grade.json"), "w") as fh:
            json.dump(sealed, fh, indent=2, default=str)
        print("SEALED: " + json.dumps(sealed, indent=2, default=str))
        return 4
    print(f"DEV-OOF GATE PASSED: slope={gate.slope:.3f} ece={gate.ece:.4f} "
          f"cdf_ok={gate.cdf_ok} n_dev={gate.n_dev}")
    # causal production refit through DEV_END (2026-11-29), frozen for forward
    pop2 = feat[(feat["date"] <= str(config.DEV_END)) & feat["played"]]
    pp_active2 = (pop2["ppp_share_ewm25"].fillna(0) > 0.02).to_numpy()
    beta2, _aa, alpha_act2 = model.fit_nb(model.design_matrix(pop2),
                                          pop2["actual_ppp"].to_numpy(dtype=float),
                                          pp_active2)
    _ = beta  # fit-window params retained for the dev report; forward uses beta2
    refit_dropped = model.fit_nb.last_dropped
    d = predict_all(feat, panel, beta2, alpha_act2)
    result = grade_mod.grade_forward(d)
    result["dev_calibration_gate"] = gate.as_dict()
    result["fit_rows_dropped_nonfinite"] = int(fit_dropped)
    result["refit_rows_dropped_nonfinite"] = int(refit_dropped)
    result["dev_rows_excluded_missing_outcome"] = dev_excluded
    result["forward_rows_excluded_nonfinite_design"] = int(
        d.attrs.get("excluded_nonfinite_design_rows", 0))
    result["mem_available_mb_at_run"] = mem_available_mb()
    graded = result.pop("graded_panel", None)
    if graded is not None:
        graded.to_parquet(os.path.join(outdir, "graded_panel.parquet"), index=False)
    with open(os.path.join(outdir, "grade.json"), "w") as fh:
        json.dump(result, fh, indent=2, default=str)
    print(json.dumps(result, indent=2, default=str)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
