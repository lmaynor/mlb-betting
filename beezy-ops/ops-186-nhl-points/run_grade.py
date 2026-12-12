"""OPS-186 locked grade pipeline. THE deferred grade is this one command:

    ~/workspace/.minutes-venv/bin/python run_grade.py

run from this package directory. It refuses to run below the preregistered
memory gate (config.MIN_MEM_AVAILABLE_MB) unless --force is passed by the
owner. Steps: build dev+holdout panels -> causal features -> fit NB on the
fit window -> dev calibration check -> predict dev/holdout -> grade the
frozen holdout ONCE against the PREREG bars -> write outputs/grade.json.
The fit/grade was NOT run in the Dec 10, 2026 build lane (owner-deferred).
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def _json_default(o):
    # Serializer-only fix (Dec 11, 2026 grading window): numpy scalars in
    # the computed result dict are not JSON serializable. This converts
    # them to native Python types at dump time; it changes no computed
    # value, no fit, and no grade logic.
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(f"Object of type {o.__class__.__name__} is not JSON serializable")


import config  # noqa: E402
import crosswalk  # noqa: E402
import features  # noqa: E402
import grade as grade_mod  # noqa: E402
import model  # noqa: E402
import panel as panel_mod  # noqa: E402

AUG_PANEL = os.path.expanduser(
    "~/workspace/beezy/mod-42-nhl-points/outputs/panel_points_dev_holdout.parquet")
AUG_XWALK = os.path.expanduser(
    "~/workspace/beezy/mod-42-nhl-points/outputs/crosswalk_bp_to_nhl.parquet")


def mem_available_mb():
    with open("/proc/meminfo") as fh:
        for line in fh:
            if line.startswith("MemAvailable"):
                return int(line.split()[1]) // 1024
    return 0


def main():
    if "--force" not in sys.argv and mem_available_mb() < config.MIN_MEM_AVAILABLE_MB:
        print(f"REFUSED: MemAvailable below {config.MIN_MEM_AVAILABLE_MB} MB gate "
              f"(preregistered). Re-run when memory clears, or owner passes --force.")
        return 2
    outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
    os.makedirs(outdir, exist_ok=True)

    skater = pd.read_csv(os.path.expanduser(config.SKATER_MASTER), low_memory=False)
    games = pd.read_csv(os.path.expanduser(config.GAMES_MASTER), low_memory=False)
    feat = features.build_player_features(skater)
    script = features.build_team_script(games, skater)
    feat = feat.merge(script, on=["game_id", "team_id"], how="left")

    panel_path = os.path.join(outdir, "panel_points_dev_holdout.parquet")
    if os.path.exists(AUG_PANEL):
        # Augmented panel: identical rows plus the stored shard_* columns
        # (Dec 10, 2026 shard directive). Preferred so the grade is sharded.
        panel = pd.read_parquet(AUG_PANEL)
    elif os.path.exists(panel_path):
        panel = pd.read_parquet(panel_path)
    else:
        panel = panel_mod.build_panel("2025-10-01", "2026-04-15",
                                      os.path.expanduser(config.BP_POINTS_DIR))
        panel.to_parquet(panel_path, index=False)

    # Crosswalk (Dec 11, 2026 fix): panel player_id is a BettingPros ID,
    # the feature frame is keyed on NHL skater-master IDs (zero overlap).
    # Map BP -> NHL via the evidence-built crosswalk; unmapped panel rows
    # (ambiguous/unmatched BP IDs, dropped never guessed) leave the grade.
    xwalk_path = os.path.join(outdir, "crosswalk_bp_to_nhl.parquet")
    if not os.path.exists(xwalk_path):
        xwalk_path = AUG_XWALK
    mapping = crosswalk.load_mapping(xwalk_path)
    n_panel_pre = len(panel)
    panel = panel[panel["player_id"].isin(mapping)].copy()
    panel["player_id"] = panel["player_id"].map(mapping).astype(int)
    xwalk_stats = {"panel_rows_pre_crosswalk": int(n_panel_pre),
                   "panel_rows_post_crosswalk": int(len(panel)),
                   "bp_ids_mapped": int(len(mapping))}

    d = feat.merge(panel, left_on=["player_id", "date"],
                   right_on=["player_id", "game_date"], how="inner")
    d = d[d["played"] & (d["actual_toi_sec"] > 0)]  # DNP void rule (Q6)
    d["y"] = (d["actual_points"] > d["line"]).astype(int)

    fit = d[(d["date"] >= str(config.FIT_START)) & (d["date"] <= str(config.FIT_END))]
    # NOTE: the panel covers dev+holdout only; the fit uses the full
    # pregame-pool population frame (all fit-window player-games) built
    # from feat directly — see build report §Data.
    pop = feat[(feat["date"] >= str(config.FIT_START)) & (feat["date"] <= str(config.FIT_END))]
    pop = pop[pop["played"]]
    X_fit = model.design_matrix(pop)
    beta, alpha = model.fit_nb(X_fit, pop["actual_points"].to_numpy(dtype=float))

    X = model.design_matrix(d)
    pmf, _mu = model.predict_pmf(X, beta, alpha)
    rp = model.rung_probs(pmf, rungs=tuple(sorted(set(d["line"]))))
    d["p_model"] = [rp[float(L)][i] for i, L in enumerate(d["line"])]
    naive_rate = model.naive_baseline(d)
    from scipy import stats as st
    d["p_naive"] = [1 - st.poisson.cdf(int(np.floor(L)), naive_rate[i])
                    for i, L in enumerate(d["line"])]
    pmf38 = model.mod38_arm(d, d["egf"])
    rp38 = model.rung_probs(pmf38, rungs=tuple(sorted(set(d["line"]))))
    d["p_mod38"] = [rp38[float(L)][i] for i, L in enumerate(d["line"])]

    hold = d[(d["date"] >= str(config.HOLDOUT_START)) & (d["date"] <= str(config.HOLDOUT_END))]
    result = grade_mod.grade_holdout(hold)
    result["crosswalk"] = xwalk_stats
    result["dev_lined_n"] = int(((d["date"] >= str(config.DEV_START)) & (d["date"] <= str(config.DEV_END))).sum())
    result["holdout_lined_n"] = int(len(hold))
    result["alpha"] = alpha
    with open(os.path.join(outdir, "grade.json"), "w") as fh:
        json.dump(result, fh, indent=2, default=_json_default)
    print(json.dumps(result, indent=2, default=_json_default))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
