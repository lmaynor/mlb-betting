"""OPS-92 Goals vNext v2: first-goal and last-goal scorer layer on v1 rates.

Structure (allocation model; no simulator, no market inputs):
  FIRST:  w_i = lam_i * (p1toi_rel_i)^a * (start_rel_i)^b, normalized in
          game. lam_i is the v1 GLM rate (imported from the OPS-88 code,
          refit per fold on the v1 protocol). p1toi_rel / start_rel are the
          player's trailing (pregame-knowable) period-1 TOI per game and
          start rate, relative to the game's skater average. a, b fit per
          fold on train games by categorical log-likelihood of the realized
          first scorer. A flagged variant adds a realized-starter multiplier
          (the announced-lineup proxy; graded on shift-covered games only).
  LAST:   mixture over three normalized components:
            R_i = lam share (ordinary last goal)
            E_i = (protect_frac_i * lam_i) share (empty-net goals;
                  protect_frac = trailing share of the team's final-3:00
                  TOI while leading by 1-2, from shifts + the PBP goal
                  timeline)
            O_i = (ot_frac_i * lam_i) share (OT winners; ot_frac = trailing
                  share of the team's OT TOI)
          P_last = (1 - pi_en - pi_ot) R + pi_en E + pi_ot O, with pi's fit
          per fold on train games over a grid.
Grading: walk-forward, v1's folds (cutoffs Nov 5 / Nov 19 / Dec 1, 2026);
one observation per game per market; Brier (multiclass) + log loss vs the
rate-share baseline; first goal also vs the banked market baseline on the
tape-covered subset (Nov 30, Dec 2-6 slates, OPS-90 snapshots).
"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = os.path.dirname(os.path.abspath(__file__))
BEEZY = os.path.expanduser("~/workspace/beezy")
EPS = 1e-9

spec = importlib.util.spec_from_file_location(
    "v1model", os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "model.py"))
v1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v1)

# ------------------------------------------------------------------ features

def trailing_deployment(pg, dep, toi_state, events):
    """Causal trailing deployment features for EVERY player-game in pg.

    Deployment is observed only for shift-covered games (317 of 473; the
    shiftcharts endpoint returned empty for three date blocks). Features for
    a game use the player's covered games strictly before it; uncovered games
    simply do not update the trailing sums. All ratios are shrunk toward
    league-typical priors so early-season rows stay sane.
    """
    d = dep.merge(toi_state[["player_id", "game_id", "sh_toi_sec"]],
                  on=["player_id", "game_id"], how="left")
    for col, new in (("late_toi_sec", "late_frac"), ("ot_toi_sec", "ot_frac"),
                     ("protect_toi_sec", "protect_frac"), ("chase_toi_sec", "chase_frac")):
        tot = d.groupby(["game_id", "team"])[col].transform("sum")
        d[new] = np.where(tot > 0, d[col] / tot, np.nan)
    en = events[events["empty_net"]].groupby(["game_id", "scorer_id"]).size()
    en = en.rename("en_goals").reset_index().rename(columns={"scorer_id": "player_id"})
    d = d.merge(en, on=["game_id", "player_id"], how="left")
    d["en_goals"] = d["en_goals"].fillna(0)
    obs = {(r.game_id, r.player_id): r for r in d.itertuples()}
    base = pg.sort_values(["game_date", "game_id", "player_id"]).copy()
    sums = {}  # pid -> dict of running sums over covered games
    rows = []
    for r in base.itertuples():
        s = sums.setdefault(r.player_id, {"gp": 0, "p1": 0.0, "toi": 0.0,
                                          "starts": 0.0, "late": 0.0, "ot": 0.0,
                                          "sh": 0.0, "en": 0.0, "prot": 0.0,
                                          "chase": 0.0})
        gp = s["gp"]
        rows.append({
            "player_id": r.player_id, "game_id": r.game_id,
            "p1_share_tr": (s["p1"] + 6 * 0.345 * 720) / (s["toi"] + 6 * 720) if gp else 0.345,
            "p1_toi_tr": (s["p1"] + 6 * 240) / (gp + 6),
            "start_rate_tr": (s["starts"] + 6 * (1 / 3)) / (gp + 6),
            "late_frac_tr": (s["late"] + 10 * (1 / 18)) / (gp + 10),
            "ot_frac_tr": (s["ot"] + 10 * (1 / 18)) / (gp + 10),
            "protect_frac_tr": (s["prot"] + 10 * (1 / 18)) / (gp + 10),
            "chase_frac_tr": (s["chase"] + 10 * (1 / 18)) / (gp + 10),
            "sh_share_tr": (s["sh"] + 6 * 0.06 * 720) / (s["toi"] + 6 * 720) if gp else 0.06,
            "en_rate_tr": s["en"] / (gp + 20),
        })
        o = obs.get((r.game_id, r.player_id))
        if o is not None:
            s["gp"] += 1
            s["p1"] += o.p1_toi_sec
            s["toi"] += o.toi_sec
            s["starts"] += o.starter
            s["late"] += 0.0 if pd.isna(o.late_frac) else o.late_frac
            s["ot"] += 0.0 if pd.isna(o.ot_frac) else o.ot_frac
            s["prot"] += 0.0 if pd.isna(o.protect_frac) else o.protect_frac
            s["chase"] += 0.0 if pd.isna(o.chase_frac) else o.chase_frac
            s["sh"] += 0.0 if pd.isna(o.sh_toi_sec) else o.sh_toi_sec
            s["en"] += o.en_goals
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ scoring

def cat_scores(prob_by_game, scorer_by_game):
    """prob_by_game: {game_id: (player_ids array, prob array)}."""
    lls, briers = [], []
    for gid, (pids, p) in prob_by_game.items():
        s = scorer_by_game[gid]
        j = int(np.where(pids == s)[0][0])
        ps = max(p[j], EPS)
        lls.append(-np.log(ps))
        briers.append(float((1 - ps) ** 2 + np.sum(p ** 2) - ps ** 2))
    return float(np.mean(lls)), float(np.mean(briers)), len(lls)


def game_frames(df):
    """Yield (game_id, subframe) for games in df."""
    for gid, g in df.groupby("game_id"):
        yield gid, g


# ------------------------------------------------------------------ first goal

def first_weights(g, a, b):
    lam = g["lam"].to_numpy(float)
    p1 = g["p1_toi_tr"].to_numpy(float)
    st = g["start_rate_tr"].to_numpy(float)
    p1_rel = p1 / max(p1.mean(), 1e-6)
    st_rel = st / max(st.mean(), 1e-6)
    return lam * np.power(np.clip(p1_rel, 0.2, 4), a) * np.power(np.clip(st_rel, 0.2, 4), b)


def fit_first(train_games, scorer):
    """train_games: list of (game_id, per-game frame) with lam + features."""
    def nll(ab):
        a, b = ab
        tot = 0.0
        for gid, g in train_games:
            w = first_weights(g, a, b)
            p = w / w.sum()
            j = int(np.where(g["player_id"].to_numpy() == scorer[gid])[0][0])
            tot -= np.log(max(p[j], EPS))
        return tot
    res = minimize(nll, x0=np.array([0.5, 0.5]), method="Nelder-Mead",
                   options={"maxiter": 200, "xatol": 0.01, "fatol": 0.01})
    return float(res.x[0]), float(res.x[1]), float(res.fun)


def alloc_probs(g, w):
    p = w / w.sum()
    return g["player_id"].to_numpy(), p


# ------------------------------------------------------------------ last goal

def last_components(g):
    lam = g["lam"].to_numpy(float)
    prot = np.nan_to_num(g["protect_frac_tr"].to_numpy(float), nan=1 / 18)
    otf = np.nan_to_num(g["ot_frac_tr"].to_numpy(float), nan=1 / 18)
    R = lam / lam.sum()
    ew = prot * lam
    E = ew / ew.sum() if ew.sum() > 0 else R
    ow = otf * lam
    O = ow / ow.sum() if ow.sum() > 0 else R
    return R, E, O


def fit_last(train_games, scorer):
    comps = []
    for gid, g in train_games:
        R, E, O = last_components(g)
        j = int(np.where(g["player_id"].to_numpy() == scorer[gid])[0][0])
        comps.append((R[j], E[j], O[j]))
    comps = np.array(comps)
    best = (None, None, np.inf)
    for pi_en in np.arange(0, 0.72, 0.02):
        for pi_ot in np.arange(0, 0.36, 0.02):
            if pi_en + pi_ot > 0.85:
                continue
            p = (1 - pi_en - pi_ot) * comps[:, 0] + pi_en * comps[:, 1] + pi_ot * comps[:, 2]
            ll = -np.sum(np.log(np.clip(p, EPS, None)))
            if ll < best[2]:
                best = (float(pi_en), float(pi_ot), float(ll))
    return best


# ------------------------------------------------------------------ main

def main():
    pg = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "player_games.csv"))
    gg = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "goalie_games.csv"))
    feats = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "features.csv"))
    dep = pd.read_csv(os.path.join(HERE, "deployment.csv"))
    toi_state = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v11-2026-12-07", "toi_state.csv"))
    events = pd.read_csv(os.path.join(HERE, "goal_events.csv"))
    games = pd.read_csv(os.path.join(HERE, "game_first_last.csv"))
    td = trailing_deployment(pg, dep, toi_state, events)
    df = feats.merge(td[["player_id", "game_id", "p1_share_tr", "p1_toi_tr", "start_rate_tr",
                         "late_frac_tr", "ot_frac_tr", "protect_frac_tr", "chase_frac_tr",
                         "sh_share_tr", "en_rate_tr"]],
                     on=["player_id", "game_id"], how="left")
    df = df.merge(dep[["player_id", "game_id", "starter"]].rename(
        columns={"starter": "starter_real"}), on=["player_id", "game_id"], how="left")
    for c in ["p1_share_tr", "start_rate_tr", "late_frac_tr", "ot_frac_tr", "sh_share_tr", "en_rate_tr"]:
        df[c] = df[c].fillna({"p1_share_tr": 0.345, "start_rate_tr": 1 / 3,
                              "late_frac_tr": 1 / 18, "ot_frac_tr": 1 / 18,
                              "sh_share_tr": 0.06, "en_rate_tr": 0.0}[c])
    df["p1_toi_tr"] = df["p1_toi_tr"].fillna(240.0)
    df["protect_frac_tr"] = df["protect_frac_tr"].fillna(1 / 18)
    df["chase_frac_tr"] = df["chase_frac_tr"].fillna(1 / 18)
    df.to_csv(os.path.join(HERE, "features_v2.csv"), index=False)
    # Grading targets: official (boxscore) scoring record. The PBP carries 2
    # goals credited to players absent from the boxscore (games 2026020010,
    # 2026020459; both would-be last goals). Books grade on official stats,
    # so first/last targets are the first/last PBP goals whose scorer is in
    # the boxscore candidate set.
    in_box = set(zip(pg["game_id"], pg["player_id"]))
    ev_sorted = events.sort_values(["game_id", "sort_order"])
    official = {}
    for gid, g in ev_sorted.groupby("game_id"):
        ok = [r for _, r in g.iterrows() if (gid, r["scorer_id"]) in in_box]
        if ok:
            official[gid] = (ok[0]["scorer_id"], ok[-1]["scorer_id"])
    gdates = games.merge(df[["game_id", "game_date"]].drop_duplicates(),
                         on="game_id", how="left")
    gdates = gdates[gdates["game_id"].isin(official)]
    first_scorer = {g: official[g][0] for g in gdates["game_id"]}
    last_scorer = {g: official[g][1] for g in gdates["game_id"]}
    date_of = dict(zip(gdates["game_id"], gdates["game_date"]))

    cutoffs = ["2026-11-05", "2026-11-19", "2026-12-01"]
    ends = ["2026-11-19", "2026-12-01", "2026-12-06"]
    results = {"folds": []}
    graded_rows = []
    for cut, end in zip(cutoffs, ends):
        train_pg = df[(df["game_date"] <= cut) & (df["gp_prior"] >= 3)]
        beta = v1.fit_poisson_glm(v1.design(train_pg), train_pg["goals"].to_numpy(float))
        df["lam"] = np.exp(np.clip(v1.design(df) @ beta, -6, 1.5))
        train_games = [(gid, g) for gid, g in game_frames(df[df["game_date"] <= cut])
                       if gid in first_scorer]
        test_ids = [gid for gid in first_scorer
                    if cut < date_of[gid] <= end]
        test_games = {gid: df[df["game_id"] == gid] for gid in test_ids}
        a, b, train_nll = fit_first(train_games, first_scorer)
        pi_en, pi_ot, last_nll = fit_last(train_games, last_scorer)
        # flagged secondary: realized-starter multiplier on first goal.
        # In live use the starter flag is the ANNOUNCED lineup (knowable
        # pregame); in grading we use the realized starters, the same class
        # of proxy v1 flagged for the actual starting goalie. Fit and grade
        # on shift-covered games only.
        cov_train = [(gid, g) for gid, g in train_games if g["starter_real"].notna().all()]
        c_star = 0.0
        if cov_train:
            def nll_c(c):
                tot = 0.0
                for gid, g in cov_train:
                    w = first_weights(g, a, b) * np.exp(c * g["starter_real"].to_numpy(float))
                    p = w / w.sum()
                    j = int(np.where(g["player_id"].to_numpy() == first_scorer[gid])[0][0])
                    tot -= np.log(max(p[j], EPS))
                return tot
            grid = np.arange(-0.5, 1.55, 0.05)
            c_star = float(grid[int(np.argmin([nll_c(c) for c in grid]))])
        fold = {"cutoff": cut, "grade_end": end, "n_train_games": len(train_games),
                "n_test_games": len(test_ids), "first_ab": [a, b],
                "last_pi": [pi_en, pi_ot], "first_c_starter": c_star,
                "n_train_games_covered": len(cov_train)}
        # model + baselines
        mp_f, bp_f, dp_f, sp_f = {}, {}, {}, {}
        mp_l, bp_l = {}, {}
        for gid, g in test_games.items():
            lam = g["lam"].to_numpy(float)
            bp_f[gid] = (g["player_id"].to_numpy(), lam / lam.sum())
            w = first_weights(g, a, b)
            mp_f[gid] = alloc_probs(g, w)
            if g["starter_real"].notna().all():
                ws = w * np.exp(c_star * g["starter_real"].to_numpy(float))
                sp_f[gid] = (g["player_id"].to_numpy(), ws / ws.sum())
            p1 = g["p1_share_tr"].to_numpy(float)
            dp_f[gid] = (g["player_id"].to_numpy(), p1 / p1.sum())
            R, E, O = last_components(g)
            bp_l[gid] = (g["player_id"].to_numpy(), R)
            mp_l[gid] = (g["player_id"].to_numpy(),
                         (1 - pi_en - pi_ot) * R + pi_en * E + pi_ot * O)
            for market, probs in (("first", mp_f[gid][1]), ("last", mp_l[gid][1])):
                gg_ = pd.DataFrame({"player_id": mp_f[gid][0], "p": probs})
                gg_["game_id"] = gid
                gg_["market"] = market
                gg_["p_rate_share"] = bp_f[gid][1] if market == "first" else bp_l[gid][1]
                graded_rows.append(gg_)
        for name, probs, scorer in (
                ("first_model", mp_f, first_scorer), ("first_rate_share", bp_f, first_scorer),
                ("first_p1_share", dp_f, first_scorer),
                ("first_starter_variant", sp_f, first_scorer),
                ("last_model", mp_l, last_scorer), ("last_rate_share", bp_l, last_scorer)):
            if probs:
                ll, br, n = cat_scores(probs, scorer)
                fold[name] = {"logloss": ll, "brier": br, "n": n}
        # per-game deltas for uncertainty on the headline comparisons
        def per_game(probs, scorer):
            out = {}
            for gid, (pids, p) in probs.items():
                j = int(np.where(pids == scorer[gid])[0][0])
                out[gid] = -np.log(max(p[j], EPS))
            return out
        df_ = per_game(mp_f, first_scorer); bf_ = per_game(bp_f, first_scorer)
        dl_ = per_game(mp_l, last_scorer); bl_ = per_game(bp_l, last_scorer)
        fold["delta_first"] = [float(df_[g] - bf_[g]) for g in df_]
        fold["delta_last"] = [float(dl_[g] - bl_[g]) for g in dl_]
        results["folds"].append(fold)
        print(f"fold {cut}: a={a:.2f} b={b:.2f} c*={c_star:.2f} pi_en={pi_en:.2f} pi_ot={pi_ot:.2f} "
              f"first LL model={fold['first_model']['logloss']:.4f} base={fold['first_rate_share']['logloss']:.4f} | "
              f"last LL model={fold['last_model']['logloss']:.4f} base={fold['last_rate_share']['logloss']:.4f}",
              flush=True)
    graded = pd.concat(graded_rows, ignore_index=True)
    graded.to_csv(os.path.join(HERE, "graded_v2.csv"), index=False)
    # pooled
    pooled = {}
    keys = ["first_model", "first_rate_share", "first_p1_share", "first_starter_variant",
            "last_model", "last_rate_share"]
    for k in keys:
        fs = [f for f in results["folds"] if k in f]
        if not fs:
            continue
        n = sum(f[k]["n"] for f in fs)
        pooled[k] = {
            "logloss": float(np.average([f[k]["logloss"] for f in fs],
                                        weights=[f[k]["n"] for f in fs])),
            "brier": float(np.average([f[k]["brier"] for f in fs],
                                      weights=[f[k]["n"] for f in fs])),
            "n": int(n)}
    results["pooled"] = pooled
    for mkt in ("first", "last"):
        d = np.array([x for f in results["folds"] for x in f[f"delta_{mkt}"]])
        results[f"delta_{mkt}_pooled"] = {
            "mean_ll_diff_model_minus_base": float(d.mean()),
            "se": float(d.std(ddof=1) / np.sqrt(len(d))),
            "n": int(len(d)),
            "share_games_model_better": float((d < 0).mean())}
    for f in results["folds"]:
        f.pop("delta_first", None)
        f.pop("delta_last", None)
    with open(os.path.join(HERE, "results_v2.json"), "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(pooled, indent=2))


if __name__ == "__main__":
    main()
