"""ENGINE-01 stage 2: T1 game-engine downstream tables + M6 + M16.

Walk-forward (strictly prior dates only) team ratings from the DUCK-02
team-game table: EWM offensive/defensive PPP and pace, shrunk to the
expanding league mean. Emits per team-game: predicted pace, team totals,
margin mean, margin sigma (global vs M16 per-game head), blowout hazard
P(|Q3 margin| >= 18), OT probability, and the macro-regime weights and
regime totals T2 consumes.

M6: the EWM halflife (games) is chosen on [2023-10-01, 2024-01-16) by
team-points log score and confirmed once on the disjoint later window
[2024-01-16, 2024-05-01); if it does not beat equal weights there, equal
weights are used. The reported holdout (>= 2024-10-01) is never touched
by the choice.
M16: a per-game sigma head (OLS on log squared margin residuals, fit
window only) vs the global-sigma baseline, same mean model.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy.stats import norm

import common as C

C.verify_receipts()
tg = pd.read_parquet(f"{C.TABLES}/team_game.parquet")
tg["game_date"] = pd.to_datetime(tg["game_date"])
games = (tg.sort_values(["game_date", "game_id"])
         .drop_duplicates("game_id")
         [["game_id", "game_date", "season", "season_type", "in_quarantine"]])
home = tg[tg["is_home"]].set_index("game_id")
away = tg[~tg["is_home"]].set_index("game_id")
G = games.set_index("game_id").copy()
G["home_id"] = home["team_id"]
G["away_id"] = away["team_id"]
G["h_pts"], G["a_pts"] = home["pts"], away["pts"]
G["h_poss"], G["a_poss"] = home["poss"], away["poss"]
G["h_q3m"] = home["q3_margin"]
G["n_periods"] = home["n_periods"]
G = G.reset_index()
print("games:", len(G))

K_SHRINK = 6.0
SIGMA_PTS_SELECT = 12.0  # common sigma for the M6 selection metric only


def run_walkforward(halflife):
    """Predict every game with strictly-prior-date information."""
    rho = 0.5 ** (1.0 / halflife) if np.isfinite(halflife) else 1.0
    st = {}  # team -> dict(W, off, def, pace, m1, m2, last_date)
    lg = {"n": 0, "off": 0.0, "def_": 0.0, "pace": 0.0}
    out = []
    for date, day in G.groupby("game_date", sort=True):
        preds = []
        for g in day.itertuples(index=False):
            row = {"game_id": g.game_id, "game_date": date}
            est = {}
            for side, tid in (("h", g.home_id), ("a", g.away_id)):
                s = st.get(tid)
                if s is None or s["W"] <= 0:
                    est[side] = None
                else:
                    W = s["W"]
                    rel = W / (W + K_SHRINK)
                    lg_off = lg["off"] / lg["n"]
                    lg_def = lg["def_"] / lg["n"]
                    lg_pace = lg["pace"] / lg["n"]
                    est[side] = {
                        "off": lg_off + rel * (s["off"] / W - lg_off),
                        "def": lg_def + rel * (s["def"] / W - lg_def),
                        "pace": lg_pace + rel * (s["pace"] / W - lg_pace),
                        "vol": np.sqrt(max(s["m2"] / W - (s["m1"] / W) ** 2, 25.0)),
                        "rel": rel, "last_date": s["last_date"]}
            if lg["n"] == 0:
                row.update({"pace_g": np.nan, "pts_h": np.nan, "pts_a": np.nan,
                            "vol_h": np.nan, "vol_a": np.nan, "asof": None})
            else:
                lg_off = lg["off"] / lg["n"]
                lg_def = lg["def_"] / lg["n"]
                lg_pace = lg["pace"] / lg["n"]
                eh = est["h"] or {"off": lg_off, "def": lg_def,
                                  "pace": lg_pace, "vol": 13.5, "rel": 0.0,
                                  "last_date": None}
                ea = est["a"] or {"off": lg_off, "def": lg_def,
                                  "pace": lg_pace, "vol": 13.5, "rel": 0.0,
                                  "last_date": None}
                pace_g = 0.5 * (eh["pace"] + ea["pace"])
                raw_h = eh["off"] * ea["def"] / lg_off
                raw_a = ea["off"] * eh["def"] / lg_off
                w_h = np.sqrt(eh["rel"] * ea["rel"])
                w_a = w_h
                ppp_h = lg_off + w_h * (raw_h - lg_off)
                ppp_a = lg_off + w_a * (raw_a - lg_off)
                row.update({"pace_g": pace_g,
                            "pts_h": pace_g * ppp_h, "pts_a": pace_g * ppp_a,
                            "vol_h": eh["vol"], "vol_a": ea["vol"],
                            "asof": max([d for d in (eh["last_date"],
                                                     ea["last_date"])
                                         if d is not None], default=None)})
            row.update({"real_h": g.h_pts, "real_a": g.a_pts,
                        "real_pace": 0.5 * (g.h_poss + g.a_poss),
                        "q3m": g.h_q3m, "n_periods": g.n_periods,
                        "season": g.season, "season_type": g.season_type,
                        "in_quarantine": g.in_quarantine,
                        "home_id": g.home_id, "away_id": g.away_id})
            preds.append(row)
        out.extend(preds)
        # update states with this date's games (after predicting all of them)
        for g in day.itertuples(index=False):
            lg["n"] += 2
            lg["off"] += g.h_pts / g.h_poss + g.a_pts / g.a_poss
            lg["def_"] += g.a_pts / g.a_poss + g.h_pts / g.h_poss
            lg["pace"] += g.h_poss + g.a_poss
            for tid, off_p, def_p, poss, mgn in (
                    (g.home_id, g.h_pts / g.h_poss, g.a_pts / g.a_poss,
                     g.h_poss, g.h_pts - g.a_pts),
                    (g.away_id, g.a_pts / g.a_poss, g.h_pts / g.h_poss,
                     g.a_poss, g.a_pts - g.h_pts)):
                s = st.setdefault(tid, {"W": 0.0, "off": 0.0, "def": 0.0,
                                        "pace": 0.0, "m1": 0.0, "m2": 0.0,
                                        "last_date": None})
                s["W"] = s["W"] * rho + 1.0
                s["off"] = s["off"] * rho + off_p
                s["def"] = s["def"] * rho + def_p
                s["pace"] = s["pace"] * rho + poss
                s["m1"] = s["m1"] * rho + mgn
                s["m2"] = s["m2"] * rho + mgn * mgn
                s["last_date"] = date
    return pd.DataFrame(out)


# --------------------------------------------------------------------- M6
cands = [10.0, 25.0, 60.0, np.inf]
scores = {}
preds_by_h = {}
for h in cands:
    p = run_walkforward(h)
    preds_by_h[h] = p
    for name, lo, hi in (("choose", "2023-10-01", "2024-01-16"),
                         ("confirm", "2024-01-16", "2024-05-01")):
        w = p[(p["game_date"] >= lo) & (p["game_date"] < hi)].dropna(
            subset=["pts_h"])
        ll = 0.5 * (C.normal_logscore(w["real_h"], w["pts_h"], SIGMA_PTS_SELECT)
                    + C.normal_logscore(w["real_a"], w["pts_a"], SIGMA_PTS_SELECT))
        scores.setdefault(name, {})[str(h)] = {"logscore": ll, "n": int(len(w))}
    print(f"H={h}: choose {scores['choose'][str(h)]['logscore']:.4f} "
          f"confirm {scores['confirm'][str(h)]['logscore']:.4f}")
chosen = max(cands, key=lambda h: scores["choose"][str(h)]["logscore"])
if scores["confirm"][str(chosen)]["logscore"] <= scores["confirm"]["inf"]["logscore"]:
    chosen_final = np.inf
    m6_note = (f"chosen H={chosen} did NOT beat equal weights on the confirm "
               "window; equal weights used (M6 protocol)")
else:
    chosen_final = chosen
    m6_note = f"chosen H={chosen} confirmed on the disjoint later window"
print("M6:", m6_note)
P = preds_by_h[chosen_final].copy()

# ------------------------------------------------- fit-window second stage
fw = P[P["game_date"] < C.FIT_CUTOFF].dropna(subset=["pts_h"]).copy()
fw["margin_mean_raw"] = fw["pts_h"] - fw["pts_a"]
hca = float(np.mean((fw["real_h"] - fw["real_a"]) - fw["margin_mean_raw"]))
fw["margin_mean"] = fw["margin_mean_raw"] + hca
fw["resid"] = (fw["real_h"] - fw["real_a"]) - fw["margin_mean"]
sigma_global = float(fw["resid"].std())
sigma_tot = float(np.concatenate([fw["real_h"] - fw["pts_h"],
                                  fw["real_a"] - fw["pts_a"]]).std())
sigma_pace = float((fw["real_pace"] - fw["pace_g"]).std())
print(f"HCA {hca:.3f}  sigma_margin {sigma_global:.3f}  sigma_tot {sigma_tot:.3f}")

# M16 head: OLS on log(resid^2)
X = np.column_stack([np.ones(len(fw)), np.abs(fw["margin_mean"]),
                     fw["pace_g"], fw["pts_h"] + fw["pts_a"],
                     fw["vol_h"], fw["vol_a"]])
y = np.log(fw["resid"] ** 2 + 1.0)
beta, *_ = np.linalg.lstsq(X, y, rcond=None)
head_resid = y - X @ beta
smear = float(np.exp(np.var(head_resid) / 2.0))
print("M16 beta:", np.round(beta, 4), "smear:", round(smear, 3))

ot_fw = fw[fw["n_periods"] >= 5]
p_2ot = float(np.mean(ot_fw["n_periods"] >= 6)) if len(ot_fw) else 0.15
base_ot = norm.cdf((0.5 - fw["margin_mean"]) / sigma_global) \
    - norm.cdf((-0.5 - fw["margin_mean"]) / sigma_global)
c_ot = float(np.mean(fw["n_periods"] >= 5) / np.mean(base_ot))
print(f"p_2ot|ot {p_2ot:.3f}  c_ot {c_ot:.3f}  fit OT rate {np.mean(fw['n_periods']>=5):.4f}")

# Blowout hazard mapping: realized Q3 margin regressed on predicted final
# margin over the fit window (the naive 0.75 / sqrt(0.75) independent-
# increments scaling is kept as a graded comparator, not shipped).
Xq = np.column_stack([np.ones(len(fw)), fw["margin_mean"]])
bq, *_ = np.linalg.lstsq(Xq, fw["q3m"].to_numpy(), rcond=None)
s_q3 = float(np.std(fw["q3m"].to_numpy() - Xq @ bq))
print(f"Q3 mapping: a={bq[0]:.3f} b={bq[1]:.3f} sd={s_q3:.3f}")


def apply_second_stage(p):
    p = p.copy()
    # No-history games (opening night): fall back to fit-window base
    # rates / league means. This is the model's defined prior behavior,
    # flagged downstream via reject_reason, not a silent fill (M13(4)).
    base_p_ot = float(np.mean(fw["n_periods"] >= 5))
    base_p_blow = float(np.mean(np.abs(fw["q3m"]) >= 18))
    lg_pts = float(np.mean(np.concatenate([fw["real_h"], fw["real_a"]])))
    lg_pace = float(np.mean(fw["pace_g"]))
    nah = p["pts_h"].isna()
    p["no_history"] = nah
    p.loc[nah, "pts_h"] = lg_pts
    p.loc[nah, "pts_a"] = lg_pts
    p.loc[nah, "pace_g"] = lg_pace
    p.loc[nah, "vol_h"] = 13.5
    p.loc[nah, "vol_a"] = 13.5
    p["margin_mean"] = p["pts_h"] - p["pts_a"] + hca
    Xp = np.column_stack([np.ones(len(p)), np.abs(p["margin_mean"]),
                          p["pace_g"], p["pts_h"] + p["pts_a"],
                          p["vol_h"], p["vol_a"]])
    p["sigma_head"] = np.clip(np.exp(0.5 * (Xp @ beta)) * np.sqrt(smear),
                              6.0, 20.0)
    p["sigma_global"] = sigma_global
    base = norm.cdf((0.5 - p["margin_mean"]) / p["sigma_head"]) \
        - norm.cdf((-0.5 - p["margin_mean"]) / p["sigma_head"])
    p["p_ot"] = np.clip(c_ot * base, 0.005, 0.30)
    p.loc[nah, "p_ot"] = base_p_ot
    mean_q3 = bq[0] + bq[1] * p["margin_mean"]
    p["p_blowout"] = (1 - norm.cdf((18 - mean_q3) / s_q3)) \
        + norm.cdf((-18 - mean_q3) / s_q3)
    p.loc[nah, "p_blowout"] = base_p_blow
    mean_q3n = 0.75 * p["margin_mean"]
    sd_q3n = p["sigma_head"] * np.sqrt(0.75)
    p["p_blowout_naive"] = (1 - norm.cdf((18 - mean_q3n) / sd_q3n)) \
        + norm.cdf((-18 - mean_q3n) / sd_q3n)
    p["w_ot"] = p["p_ot"]
    p["w_blowout"] = p["p_blowout"] * (1 - p["p_ot"])
    p["w_competitive"] = 1 - p["w_ot"] - p["w_blowout"]
    p["ot_regime_total"] = 240.0 + 25.0 * (1.0 + p_2ot)
    return p


P = apply_second_stage(P)

# ------------------------------------------------------------------ grades
ho = P[P["game_date"] >= C.FIT_CUTOFF].dropna(subset=["pts_h"]).copy()
ho["real_margin"] = ho["real_h"] - ho["real_a"]
res = {"halflife_candidates": scores, "chosen_halflife": str(chosen_final),
       "m6_note": m6_note, "hca": hca, "sigma_global": sigma_global,
       "sigma_tot": sigma_tot, "n_holdout_games": int(len(ho))}
res["margin_logscore_global"] = C.normal_logscore(
    ho["real_margin"], ho["margin_mean"], ho["sigma_global"])
res["margin_logscore_head"] = C.normal_logscore(
    ho["real_margin"], ho["margin_mean"], ho["sigma_head"])
res["margin_mae"] = float(np.mean(np.abs(ho["real_margin"] - ho["margin_mean"])))
hca_only = float(fw["real_h"] - fw["real_a"]).mean() if False else \
    float(np.mean(fw["real_h"] - fw["real_a"]))
p_tip_head = norm.cdf(ho["margin_mean"] / ho["sigma_head"])
p_tip_base = norm.cdf(hca_only / sigma_global + np.zeros(len(ho)))
y_home = (ho["real_margin"] > 0).astype(int)
res["tip_wp_logloss_head"] = C.bernoulli_logloss(p_tip_head, y_home)
res["tip_wp_slope_head"], res["tip_wp_intercept_head"] = \
    C.calib_slope_intercept(p_tip_head, y_home)
res["tip_wp_ece_head"] = C.ece_equal_mass(p_tip_head, y_home)
res["tip_wp_logloss_hca_baseline"] = C.bernoulli_logloss(p_tip_base, y_home)
res["team_total_logscore"] = 0.5 * (
    C.normal_logscore(ho["real_h"], ho["pts_h"], sigma_tot)
    + C.normal_logscore(ho["real_a"], ho["pts_a"], sigma_tot))
res["team_total_mae"] = float(0.5 * (np.mean(np.abs(ho["real_h"] - ho["pts_h"]))
                                    + np.mean(np.abs(ho["real_a"] - ho["pts_a"]))))
res["pace_logscore"] = C.normal_logscore(ho["real_pace"], ho["pace_g"], sigma_pace)
res["pace_mae"] = float(np.mean(np.abs(ho["real_pace"] - ho["pace_g"])))
for label, d in (("all", ho), ("excl_quarantine", ho[~ho["in_quarantine"]])):
    yb = (np.abs(d["q3m"]) >= 18).astype(int)
    res[f"blowout_{label}"] = {
        "logloss": C.bernoulli_logloss(d["p_blowout"], yb),
        "logloss_naive_scaling": C.bernoulli_logloss(d["p_blowout_naive"], yb),
        "logloss_base_rate": C.bernoulli_logloss(
            np.full(len(d), float(np.mean(np.abs(fw["q3m"]) >= 18))), yb),
        "brier": C.brier(d["p_blowout"], yb),
        "ece": C.ece_equal_mass(d["p_blowout"], yb),
        "slope": C.calib_slope_intercept(d["p_blowout"], yb)[0],
        "base_rate": float(yb.mean()), "n": int(len(d))}
    yo = (d["n_periods"] >= 5).astype(int)
    res[f"ot_{label}"] = {
        "logloss": C.bernoulli_logloss(d["p_ot"], yo),
        "logloss_base_rate": C.bernoulli_logloss(
            np.full(len(d), float(np.mean(fw["n_periods"] >= 5))), yo),
        "base_rate": float(yo.mean()), "n": int(len(d))}
print("metrics dump redirected in extension copy")
print(res)

# ------------------------------------------------------------------- emit
rows = []
for side, tcol, ocol in (("h", "home_id", "away_id"), ("a", "away_id", "home_id")):
    d = P[["game_id", "game_date", "season", "season_type", "in_quarantine",
           "pace_g", "sigma_global", "sigma_head", "p_blowout", "p_ot",
           "w_competitive", "w_blowout", "w_ot", "ot_regime_total",
           "asof"]].copy()
    d["team_id"] = P[tcol]
    d["opp_team_id"] = P[ocol]
    d["is_home"] = side == "h"
    d["pts_pred"] = P["pts_h"] if side == "h" else P["pts_a"]
    d["opp_pts_pred"] = P["pts_a"] if side == "h" else P["pts_h"]
    d["margin_mean"] = P["margin_mean"] if side == "h" else -P["margin_mean"]
    d["p_2ot_given_ot"] = p_2ot
    d["asof_date"] = pd.to_datetime(P["asof"])
    d["reject_reason"] = np.where(
        P["no_history"], "NO_PRIOR_LEAGUE_HISTORY", None)
    rows.append(d.drop(columns=["asof"]))
T1 = pd.concat(rows, ignore_index=True)
T1.to_parquet(f"{C.TABLES}/t1_game_priors.parquet", index=False)
print("t1 rows:", len(T1), "NaN pts_pred:", int(T1['pts_pred'].isna().sum()))
print("stage2 done")

import json as _j
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 't1_params.json'), 'w').write(_j.dumps({'hca': hca, 'sigma_global': sigma_global, 'sigma_tot': sigma_tot, 'sigma_pace': sigma_pace, 'p_2ot': p_2ot, 'c_ot': c_ot, 'chosen_halflife': str(chosen_final)}, indent=1))
