"""Stage 2 for NHL-XG-01: lift tests (from saved aggregates) + witness/era analysis.

Part A: lift tests for goals and saves engines on RES-07 graded rows.
Part B: refit per-shot models to (a) rebuild shot_features.parquet with xg_ours
        (same seed/data as stage 1 -> deterministic), (b) compute 2026-27 AUC /
        goals-to-predicted vs the hockey_hacks witness bar, (c) tip-in era grades.
Writes each result file as soon as it is computed.
"""
import sys
sys.path.insert(0, "/home/hatch/workspace/beezy/nhl-danger/code")
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import log_loss, roc_auc_score
from build_nhl_danger import load_pbp, design, grade, lift_tests, NHLROOT, OUT, RNG

def main():
    print("== Part A: lift tests", flush=True)
    pg = pd.read_parquet(f"{OUT}/player_game_danger.parquet")
    tg = pd.read_parquet(f"{OUT}/team_game_danger.parquet")
    gg = pd.read_parquet(f"{OUT}/goalie_game_danger.parquet")
    # lift_tests merges on date as datetime internally for pred frames; aggregates
    # carry date as string -> normalize to datetime for asof-free equality joins
    for d in (pg, tg, gg):
        d["date"] = pd.to_datetime(d["date"])
    lift = lift_tests(pg, tg, gg)
    pd.Series(lift["goals"]).to_csv(f"{OUT}/lift_goals.csv")
    print("GOALS LIFT:", lift["goals"], flush=True)
    pd.Series(lift["saves"]).to_csv(f"{OUT}/lift_saves.csv")
    print("SAVES LIFT:", lift["saves"], flush=True)

    print("== Part B: witness + era analysis", flush=True)
    df = load_pbp()
    u = df[df.unblocked & df.x.notna() & df.dist_ft.notna()].copy().reset_index(drop=True)
    Xall = design(u)
    y = u.is_goal.values
    s_tr = u.season.isin([2023, 2024]).values
    s_25 = (u.season == 2025).values
    s_26 = (u.season == 2026).values
    s_23 = (u.season == 2023).values

    gbm = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, random_state=RNG)
    gbm.fit(Xall[s_tr], y[s_tr])
    rows = []
    for lbl, m_ in [("2025", s_25), ("2026p", s_26)]:
        p = gbm.predict_proba(Xall[m_])[:, 1]
        rows.append({"model": "full_gbm", "slice": lbl, "n": int(m_.sum()),
                     "logloss": float(log_loss(y[m_], np.clip(p, 1e-9, 1 - 1e-9), labels=[0, 1])),
                     "auc": float(roc_auc_score(y[m_], p)),
                     "goals_to_pred": float(y[m_].sum() / p.sum())})
        # era split: tip-in rows vs the rest, same holdout
        tip = (u.shot_type.values[m_] == "tip-in")
        for nm, mm in [("tip-in", tip), ("non-tip", ~tip)]:
            if mm.sum() > 100:
                rows.append({"model": f"full_gbm_{nm}", "slice": lbl, "n": int(mm.sum()),
                             "logloss": float(log_loss(y[m_][mm], np.clip(p[mm], 1e-9, 1 - 1e-9), labels=[0, 1])),
                             "auc": float(roc_auc_score(y[m_][mm], p[mm])),
                             "goals_to_pred": float(y[m_][mm].sum() / p[mm].sum())})
    # 2023-only feature model (the one behind the aggregates / shot_features)
    xg23 = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, random_state=RNG)
    xg23.fit(Xall[s_23], y[s_23])
    p26 = xg23.predict_proba(Xall[s_26])[:, 1]
    rows.append({"model": "xg23_feature_model", "slice": "2026p", "n": int(s_26.sum()),
                 "logloss": float(log_loss(y[s_26], np.clip(p26, 1e-9, 1 - 1e-9), labels=[0, 1])),
                 "auc": float(roc_auc_score(y[s_26], p26)),
                 "goals_to_pred": float(y[s_26].sum() / p26.sum())})
    w = pd.DataFrame(rows)
    w.to_csv(f"{OUT}/witness_era.csv", index=False)
    print(w.to_string(), flush=True)

    df["xg_ours"] = np.nan
    mask = (df.unblocked & df.x.notna() & df.dist_ft.notna()).values
    df.loc[mask, "xg_ours"] = xg23.predict_proba(Xall)[:, 1]
    keep = ["game_id", "season", "event_id", "period", "time_sec", "event", "team_id",
            "is_home", "shooter_id", "goalie_id", "x", "y", "dist_ft", "angle_deg",
            "shot_type", "rebound", "high_danger", "xg_ours", "is_goal", "empty_net",
            "man_diff"]
    df[keep].to_parquet(f"{OUT}/shot_features.parquet", index=False)
    print("shot_features written:", df[keep].shape, flush=True)

if __name__ == "__main__":
    main()
