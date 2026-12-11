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
import config  # noqa: E402
import features  # noqa: E402
import grade as grade_mod  # noqa: E402
import model  # noqa: E402
import panel as panel_mod  # noqa: E402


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
    if os.path.exists(panel_path):
        panel = pd.read_parquet(panel_path)
    else:
        panel = panel_mod.build_panel("2025-10-01", "2026-04-15",
                                      os.path.expanduser(config.BP_POINTS_DIR))
        panel.to_parquet(panel_path, index=False)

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
    result["dev_lined_n"] = int(((d["date"] >= str(config.DEV_START)) & (d["date"] <= str(config.DEV_END))).sum())
    result["holdout_lined_n"] = int(len(hold))
    result["alpha"] = alpha
    with open(os.path.join(outdir, "grade.json"), "w") as fh:
        json.dump(result, fh, indent=2)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
