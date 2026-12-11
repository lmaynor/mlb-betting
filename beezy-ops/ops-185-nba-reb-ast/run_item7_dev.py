"""ITEM 7 dev-OOF evaluation of shared-latent-minutes v2 (MOD-47).

Dev window only (config.DEV_WINDOW). NO holdout rows are loaded into any
fit, calibration, or evaluation: the eval frame is filtered to the dev
window before anything else, and the panel likewise.

Scheme: 4 contiguous time folds over dev game dates. For each fold, the
NB marginal/direct parameters, the copula rho, and every arm's Beta
calibration are fit on the OTHER folds (training folds) and applied to
the held fold -- genuine dev OOF. Arms: v2 (shared discrete minutes),
direct NB, Gaussian copula (comparator), naive Poisson, market witness
(panel p_panel on lined rows).

Outputs outputs/item7_dev_oof.json, including the protocol's
dev_calibration_gate verdict for v2. The holdout is never unsealed here.
"""
import json
import os

import numpy as np
import pandas as pd

import config
import dependence_check
import fit
import grade
import grading_protocol as gp
import shared_minutes_v2 as v2

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "outputs", "item7_dev_oof.json")
N_FOLDS = 4


def main() -> None:
    eval_df = fit.build_eval_frame()
    lo, hi = config.DEV_WINDOW
    dev = eval_df[(eval_df["game_date"] >= lo) & (eval_df["game_date"] <= hi)].copy()
    import pregame_status
    dev = pregame_status.attach_pregame_status(
        dev, config.TEAM_GAME_PATH, config.TEAM_MAP_PATH, config.PERSON_MAP_PATH)
    dev, screen_report = dependence_check.pregame_status_screen(dev)
    dev = dev.reset_index(drop=True)
    print(f"dev rows after pre-game screen: {len(dev)} "
          f"(dropped {screen_report['n_rows_dropped']})", flush=True)

    panel = grade.load_panel(os.path.join(HERE, "outputs", "panel_ra_2526.parquet"))
    panel = panel[(panel["game_date"] >= lo) & (panel["game_date"] <= hi)].copy()
    idx = dev[["game_id", "person_id"]].copy()
    idx["_pos"] = np.arange(len(dev))
    lined = panel.merge(idx, on=["game_id", "person_id"], how="inner")
    print(f"dev lined rows: {len(lined)}", flush=True)

    dates = np.array(sorted(dev["game_date"].unique()))
    fold_of_date = {d: i for i, block in enumerate(np.array_split(dates, N_FOLDS))
                    for d in block}
    dev["_fold"] = dev["game_date"].map(fold_of_date)
    lined["_fold"] = lined["game_date"].map(fold_of_date)
    lined_pos_by_fold = {f: lined[lined["_fold"] == f]["_pos"].to_numpy(int)
                         for f in range(N_FOLDS)}

    arms = ("v2", "direct", "copula", "naive")
    oof = {a: {} for a in arms}          # pos -> calibrated p (lined rows)
    oof_raw = {a: {} for a in arms}
    pmf_store = {}                       # pos -> v2 pmf row (all dev rows)
    marg_store = {}
    fold_info = []

    for f in range(N_FOLDS):
        test_mask = (dev["_fold"] == f).to_numpy()
        train_mask = ~test_mask
        train_df = dev[train_mask]
        test_df = dev[test_mask]
        train_lined = lined[lined["_fold"] != f]
        test_lined = lined[lined["_fold"] == f]
        print(f"[fold {f}] train={train_mask.sum()} test={test_mask.sum()} "
              f"train_lined={len(train_lined)} test_lined={len(test_lined)}",
              flush=True)

        params = fit.fit_all_params(train_df, chunk_size=4000)
        rho = v2.fit_rho_copula(train_df)
        print(f"  params reb=({params['reb']['calib']:.3f},{params['reb']['r']:.1f}) "
              f"ast=({params['ast']['calib']:.3f},{params['ast']['r']:.1f}) "
              f"direct=({params['ra_direct']['calib']:.3f},{params['ra_direct']['r']:.1f}) "
              f"rho_copula={rho:.3f} (prior ref {v2.RHO_PRIOR_REFERENCE})", flush=True)

        def arm_pmfs(frame):
            out = v2.v2_pmfs(frame, params)
            res = {"v2": out["pmf_v2"], "direct": v2.direct_pmf(frame, params),
                   "naive": v2.naive_pmf(frame)}
            return res, out

        # --- test fold: all rows (dependence) ---
        test_pmfs, test_out = arm_pmfs(test_df)
        for pos, row in zip(np.where(test_mask)[0], test_pmfs["v2"]):
            pmf_store[int(pos)] = row
        for pos, rr, aa in zip(np.where(test_mask)[0],
                               test_out["pmf_reb_marg"], test_out["pmf_ast_marg"]):
            marg_store[int(pos)] = (rr, aa)
        # copula only on test lined rows
        test_pos_arr = np.where(test_mask)[0]
        pos_to_local = {int(p): i for i, p in enumerate(test_pos_arr)}
        tl_local = np.array([pos_to_local[int(p)] for p in test_lined["_pos"]])
        test_pmfs["copula"] = v2.copula_pmf(test_out["pmf_reb_marg"][tl_local],
                                            test_out["pmf_ast_marg"][tl_local], rho)

        # --- train lined rows: pmfs for Beta calibration fitting ---
        train_lined_df = dev.iloc[train_lined["_pos"].to_numpy(int)].reset_index(drop=True)
        tr_pmfs, tr_out = arm_pmfs(train_lined_df)
        tr_pmfs["copula"] = v2.copula_pmf(tr_out["pmf_reb_marg"],
                                          tr_out["pmf_ast_marg"], rho)
        tr_lines = train_lined["line"].to_numpy(float)
        tr_y = train_lined["y_over"].to_numpy(float)
        betas = {}
        for a in arms:
            p_tr = grade.prob_over_line(tr_pmfs[a].astype(np.float64), tr_lines)
            betas[a] = grade.fit_beta_calibration(p_tr, tr_y)

        te_lines = test_lined["line"].to_numpy(float)
        for a in arms:
            src = test_pmfs[a] if a != "copula" else test_pmfs["copula"]
            rows = src[tl_local] if a != "copula" else src
            p_raw = grade.prob_over_line(rows.astype(np.float64), te_lines)
            p_cal = grade.apply_beta_calibration(p_raw, betas[a])
            for pos, pr, pc in zip(test_lined["_pos"].to_numpy(int), p_raw, p_cal):
                oof_raw[a][int(pos)] = float(pr)
                oof[a][int(pos)] = float(pc)
        fold_info.append({"fold": f, "params": params, "rho_copula": rho,
                          "betas": betas,
                          "n_test": int(test_mask.sum()),
                          "n_test_lined": int(len(test_lined))})
        print(f"  fold {f} done", flush=True)

    # --- assemble OOF lined evaluation ---
    lined = lined.sort_values("_pos").reset_index(drop=True)
    y = lined["y_over"].to_numpy(float)
    gdates = lined["game_date"].to_numpy()
    res_arms = {}
    for a in arms:
        p_cal = np.array([oof[a][int(p)] for p in lined["_pos"]])
        p_raw = np.array([oof_raw[a][int(p)] for p in lined["_pos"]])
        m_cal = grade.calibration_metrics(p_cal, y)
        m_raw = grade.calibration_metrics(p_raw, y)
        res_arms[a] = {"logloss_cal": m_cal["ll"], "logloss_raw": m_raw["ll"],
                       "cal": m_cal, "raw": m_raw}
    p_mkt = lined["p_panel"].to_numpy(float)
    res_arms["market"] = {"logloss_cal": float(np.mean(grade.row_logloss(p_mkt, y))),
                          "cal": grade.calibration_metrics(p_mkt, y)}

    paired = {}
    for a in ("direct", "copula", "naive", "market"):
        p_a = (np.array([oof[a][int(p)] for p in lined["_pos"]]) if a != "market"
               else p_mkt)
        diff = grade.row_logloss(p_a, y) - grade.row_logloss(
            np.array([oof["v2"][int(p)] for p in lined["_pos"]]), y)
        paired[f"v2_vs_{a}"] = gp.clustered_paired_interval(diff, gdates, reps=1000, seed=185)

    # --- calibration gate on v2 OOF (protocol) ---
    pmf_oof = np.vstack([pmf_store[int(p)] for p in lined["_pos"]])
    p_v2_cal = np.array([oof["v2"][int(p)] for p in lined["_pos"]])
    gate = gp.dev_calibration_gate(p_v2_cal, y, dev_pmf=pmf_oof.astype(float))
    gate_raw = gp.dev_calibration_gate(
        np.array([oof_raw["v2"][int(p)] for p in lined["_pos"]]), y,
        dev_pmf=pmf_oof.astype(float))

    # --- dependence reproduction on dev population ---
    all_pos = np.arange(len(dev))
    pmf_all = np.vstack([pmf_store[int(p)] for p in all_pos])
    pmf_r = np.vstack([marg_store[int(p)][0] for p in all_pos])
    pmf_a = np.vstack([marg_store[int(p)][1] for p in all_pos])
    implied = v2.pmf_moments(pmf_r, pmf_a, pmf_all)
    dep_new = dependence_check.run_dependence_check(dev.drop(columns=["_fold"]))
    dep_old_cond = dependence_check.run_dependence_check(
        dev.drop(columns=["_fold"]),
        cond_cols=("realized_minutes", "t1_pace", "t1_pts"))

    payload = {
        "item": "ITEM 7 dev-OOF evaluation, shared-latent-minutes v2 (MOD-47)",
        "dev_window": list(config.DEV_WINDOW),
        "holdout_unsealed": False,
        "n_dev_rows": int(len(dev)),
        "n_dev_lined": int(len(lined)),
        "pregame_screen": screen_report,
        "folds": fold_info,
        "arms_dev_oof_lined": res_arms,
        "paired_v2_vs_arms_clustered_by_game_date": paired,
        "calibration_gate_v2_calibrated": gate.as_dict(),
        "calibration_gate_v2_raw": gate_raw.as_dict(),
        "dependence_reproduction": {
            "empirical_dev_new_pregame_conditioning": {
                "n": dep_new["n"], "raw_corr": dep_new["raw_corr"],
                "cond_corr": dep_new["cond_corr"],
                "variance_ratio_overall": dep_new["variance_ratio_overall"]},
            "empirical_dev_old_realized_conditioning_reference": {
                "n": dep_old_cond["n"], "raw_corr": dep_old_cond["raw_corr"],
                "cond_corr": dep_old_cond["cond_corr"],
                "variance_ratio_overall": dep_old_cond["variance_ratio_overall"]},
            "fit_window_reference_from_grade": {
                "raw_corr": 0.261, "cond_corr": 0.195, "variance_ratio": 0.954},
            "model_implied_dev_population": implied,
        },
        "verdicts": {
            "v2_beats_direct_on_dev_oof": bool(
                res_arms["v2"]["logloss_cal"] < res_arms["direct"]["logloss_cal"]),
            "gate_passed": bool(gate.passed),
            "next_step": ("gate passed, holdout unseal is the next step"
                          if gate.passed else
                          "gate failed on dev; dev numbers are the result, "
                          "holdout stays sealed"),
        },
    }
    with open(OUT, "w") as fh:
        json.dump(payload, fh, indent=2, default=str)
    print(json.dumps({"arms": {a: res_arms[a]["logloss_cal"] for a in res_arms},
                      "gate": gate.as_dict(), "implied": implied,
                      "verdicts": payload["verdicts"]}, indent=2, default=str))


if __name__ == "__main__":
    main()
