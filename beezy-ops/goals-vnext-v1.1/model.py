"""OPS-91 Goals vNext v1.1 hillclimb harness.

Reproduces OPS-88 v1's walk-forward protocol exactly (same folds, same train
filter, same Poisson GLM, plain Poisson count layer per OPS-89), then grades
five candidate rate-layer changes one at a time on top of the running
champion. Adoption rule: pooled anytime log loss improves AND 2+ / 3+ log
loss do not degrade vs the champion.

Candidates:
  a state-split rates (EV/PP/SH goals-per-minute x expected state TOI)
  b exponential-decay form (half-life fit inside each training fold)
  c goalie recent form (last-10-starts save %) alongside season rate
  d team context (team GF rate + shot rate, last-20 team games)
  e home/away split player rates (shrunk)
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import poisson

HERE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.expanduser("~/workspace/beezy/goals-vnext-v1-2026-12-07")
EPS = 1e-7
CUTOFFS = ["2026-11-05", "2026-11-19", "2026-12-01"]
ENDS = ["2026-11-19", "2026-12-01", "2026-12-06"]

# ------------------------------------------------------------------ features

def build_features(pg, gg, gs, ts):
    """v1's build_features, extended with the OPS-91 candidate features.
    gs: goals by strength per player-game (ev/pp/sh). ts: TOI by state."""
    pg = pg.sort_values(["game_date", "game_id", "player_id"]).reset_index(drop=True)
    pg = pg.merge(gs, on=["player_id", "game_id"], how="left")
    for c in ("ev_goals", "pp_goals_pbp", "sh_goals"):
        pg[c] = pg[c].fillna(0.0)
    pg = pg.merge(ts, on=["player_id", "game_id"], how="left")
    # state TOI: fold OT into EV; fill missing rows by splitting non-PP time
    pg["ev_toi_sec"] = pg["ev_toi_sec"] + pg["ot_toi_sec"].fillna(0)
    missing = pg["ev_toi_sec"].isna()
    pg.loc[missing, "sh_toi_sec"] = (pg.loc[missing, "toi_sec"] - pg.loc[missing, "pp_toi_sec"]) * 0.08
    pg.loc[missing, "ev_toi_sec"] = (pg.loc[missing, "toi_sec"] - pg.loc[missing, "pp_toi_sec"]) * 0.92
    pg["sh_toi_sec"] = pg["sh_toi_sec"].fillna(0.0)
    # ---- v1 block (verbatim logic) ----
    game_team_goals = (pg.groupby(["game_id", "game_date", "team"])["goals"]
                         .sum().rename("team_goals").reset_index())
    ga = game_team_goals.merge(game_team_goals, on=["game_id", "game_date"],
                               suffixes=("", "_opp"))
    ga = ga[ga["team"] != ga["team_opp"]][["game_id", "game_date", "team", "team_goals_opp"]]
    ga = ga.rename(columns={"team_goals_opp": "goals_against"})
    tm = ga.sort_values(["team", "game_date"]).copy()
    tm["ga_prior"] = tm.groupby("team")["goals_against"].cumsum() - tm["goals_against"]
    tm["gp_prior"] = tm.groupby("team").cumcount()
    pg = pg.merge(tm[["game_id", "team", "ga_prior", "gp_prior"]],
                  on=["game_id", "team"], how="left", suffixes=("", "_tm"))
    daily = pg.groupby("game_date").agg(g=("goals", "sum"), n=("goals", "size")).reset_index()
    daily["lg_rate"] = (daily["g"].cumsum() - daily["g"]) / (daily["n"].cumsum() - daily["n"])
    daily["lg_rate"] = daily["lg_rate"].fillna(0.16)
    pg = pg.merge(daily[["game_date", "lg_rate"]], on="game_date", how="left")
    team_daily = ga.groupby("game_date")["goals_against"].mean().rename("lg_ga").reset_index()
    team_daily["lg_ga"] = team_daily["lg_ga"].expanding().mean()
    pg = pg.merge(team_daily, on="game_date", how="left")
    pg["lg_ga"] = pg["lg_ga"].fillna(3.1)
    gst = gg[gg["starter"] == 1].sort_values(["game_date", "game_id"]).copy()
    gst["sv_prior_num"] = gst.groupby("goalie_id")["saves"].cumsum() - gst["saves"]
    gst["sv_prior_den"] = gst.groupby("goalie_id")["shots_against"].cumsum() - gst["shots_against"]
    gst["sv_shrunk"] = (gst["sv_prior_num"] + 0.900 * 300) / (gst["sv_prior_den"] + 300)
    # (c) goalie last-10-starts form, causal
    def goalie_form(grp):
        grp = grp.sort_values(["game_date", "game_id"])
        sv = grp["saves"].to_numpy(float); sa = grp["shots_against"].to_numpy(float)
        out = np.empty(len(grp))
        for i in range(len(grp)):
            lo = max(0, i - 10)
            out[i] = (sv[lo:i].sum() + 0.900 * 150) / (sa[lo:i].sum() + 150) if i else 0.900
        grp["sv_form10"] = out
        return grp
    gst = gst.groupby("goalie_id", group_keys=False).apply(goalie_form)
    pg = pg.merge(gst[["game_id", "team", "sv_shrunk", "sv_form10"]].rename(
        columns={"team": "opponent", "sv_shrunk": "opp_goalie_sv",
                 "sv_form10": "opp_goalie_sv_form10"}),
        on=["game_id", "opponent"], how="left")
    pg["opp_goalie_sv"] = pg["opp_goalie_sv"].fillna(0.900)
    pg["opp_goalie_sv_form10"] = pg["opp_goalie_sv_form10"].fillna(0.900)
    # (d) team context: causal last-20 team GF rate and SF rate (shrunk)
    tgf = (pg.groupby(["game_id", "game_date", "team"])
             .agg(gf=("goals", "sum"), sf=("sog", "sum")).reset_index()
             .sort_values(["team", "game_date"]))
    def team_roll(grp):
        gf = grp["gf"].to_numpy(float); sf = grp["sf"].to_numpy(float)
        n = len(grp); og = np.empty(n); osf = np.empty(n)
        for i in range(n):
            lo = max(0, i - 20)
            og[i] = (gf[lo:i].sum() + 10 * 3.05) / ((i - lo) + 10)
            osf[i] = (sf[lo:i].sum() + 10 * 30.0) / ((i - lo) + 10)
        grp["team_gf20"] = og; grp["team_sf20"] = osf
        return grp
    tgf = tgf.groupby("team", group_keys=False).apply(team_roll)
    pg = pg.merge(tgf[["game_id", "team", "team_gf20", "team_sf20"]],
                  on=["game_id", "team"], how="left")
    # causal league state rates (goals per minute), by date
    sd = pg.groupby("game_date").agg(
        ev_g=("ev_goals", "sum"), ev_m=("ev_toi_sec", "sum"),
        pp_g=("pp_goals_pbp", "sum"), pp_m=("pp_toi_sec", "sum"),
        sh_g=("sh_goals", "sum"), sh_m=("sh_toi_sec", "sum")).reset_index()
    for s_ in ("ev", "pp", "sh"):
        num = sd[f"{s_}_g"].cumsum() - sd[f"{s_}_g"]
        den = sd[f"{s_}_m"].cumsum() - sd[f"{s_}_m"]
        sd[f"lg_{s_}_gpm"] = (num / den.replace(0, np.nan)).fillna(
            {"ev": 0.0038, "pp": 0.011, "sh": 0.0011}[s_])
    pg = pg.merge(sd[["game_date", "lg_ev_gpm", "lg_pp_gpm", "lg_sh_gpm"]],
                  on="game_date", how="left")
    # ---- per-player causal rolling features (v1 + candidates) ----
    pg["pp_share"] = np.where(pg["toi_sec"] > 0, pg["pp_toi_sec"] / pg["toi_sec"], 0.0)
    out = []
    for pid, grp in pg.groupby("player_id", sort=False):
        grp = grp.sort_values(["game_date", "game_id"])
        g = grp["goals"].to_numpy(float)
        toi = grp["toi_sec"].to_numpy(float)
        pps = grp["pp_share"].to_numpy(float)
        home = grp["home"].to_numpy(float)
        n = len(grp)
        gp_prior = np.arange(n)
        g_prior = np.concatenate([[0.0], np.cumsum(g)[:-1]])
        lg = grp["lg_rate"].to_numpy(float)
        base = (g_prior + 12 * lg) / (gp_prior + 12)
        def roll(vals, w, prior):
            res = np.empty(n)
            for i in range(n):
                lo = max(0, i - w)
                res[i] = prior[i] if i == lo else vals[lo:i].mean()
            return res
        g10 = np.array([g[max(0, i - 10):i].sum() for i in range(n)])
        n10 = np.array([min(i, 10) for i in range(n)], float)
        g20 = np.array([g[max(0, i - 20):i].sum() for i in range(n)])
        n20 = np.array([min(i, 20) for i in range(n)], float)
        form10 = (g10 + 8 * base) / (n10 + 8)
        form20 = (g20 + 12 * base) / (n20 + 12)
        toi10 = roll(toi, 10, np.full(n, 720.0))
        pps10 = roll(pps, 10, np.full(n, 0.06))
        # (b) decayed form at several half-lives (goals-weighted, shrunk to base)
        dec = {}
        for H in (3, 5, 8, 12, 20, 35, 60):
            fd = np.empty(n)
            for i in range(n):
                if i == 0:
                    fd[i] = base[i]; continue
                age = np.arange(i, 0, -1)  # most recent prior game has age 1
                w = 0.5 ** (age / H)
                fd[i] = (np.dot(w, g[:i]) + 8 * base[i]) / (w.sum() + 8)
            dec[H] = fd
        # (e) home/away split rates, shrunk to base
        gh = np.where(home == 1, g, 0.0); ga_ = np.where(home == 0, g, 0.0)
        nh = np.concatenate([[0.0], np.cumsum(home)[:-1]])
        na = np.concatenate([[0.0], np.cumsum(1 - home)[:-1]])
        ghp = np.concatenate([[0.0], np.cumsum(gh)[:-1]])
        gap = np.concatenate([[0.0], np.cumsum(ga_)[:-1]])
        rate_h = (ghp + 12 * base) / (nh + 12)
        rate_a = (gap + 12 * base) / (na + 12)
        venue_rate = np.where(home == 1, rate_h, rate_a)
        # (a) state-split rates: shrunk goals-per-minute by state, season + form20
        lam_state = np.empty(n)
        for s_, gcol, mcol, K_s, K_f in (
                ("ev", "ev_goals", "ev_toi_sec", 4000.0, 2000.0),
                ("pp", "pp_goals_pbp", "pp_toi_sec", 800.0, 400.0),
                ("sh", "sh_goals", "sh_toi_sec", 800.0, 400.0)):
            sg = grp[gcol].to_numpy(float); sm = grp[mcol].to_numpy(float)
            lgpm = grp[f"lg_{s_}_gpm"].to_numpy(float)
            Gp = np.concatenate([[0.0], np.cumsum(sg)[:-1]])
            Mp = np.concatenate([[0.0], np.cumsum(sm)[:-1]])
            gpm_season = (Gp + K_s * lgpm) / (Mp + K_s)
            G20 = np.array([sg[max(0, i - 20):i].sum() for i in range(n)])
            M20 = np.array([sm[max(0, i - 20):i].sum() for i in range(n)])
            gpm_form = (G20 + K_f * lgpm) / (M20 + K_f)
            gpm = 0.5 * gpm_season + 0.5 * gpm_form
            exp_toi = roll(sm, 10, np.full(n, {"ev": 780.0, "pp": 60.0, "sh": 60.0}[s_]))
            lam_state += gpm * exp_toi
        grp = grp.assign(gp_prior=gp_prior, base=base, form10=form10, form20=form20,
                         toi10=toi10, pp_share10=pps10, venue_rate=venue_rate,
                         lam_state=lam_state,
                         **{f"form_dec{H}": dec[H] for H in dec})
        out.append(grp)
    pg = pd.concat(out, ignore_index=True)
    pg["opp_ga_rate"] = (pg["ga_prior"] + 10 * pg["lg_ga"]) / (pg["gp_prior"] + 10)
    return pg

# ------------------------------------------------------------------ design

BASE_FEATS = ["intercept", "log_base", "log_form10", "log_form20", "log_toi10",
              "pp_share10", "log_opp_ga", "goalie_diff_x20", "home"]

def design(df, cfg):
    cols, names = [np.ones(len(df))], ["intercept"]
    cols.append(np.log(df["base"].clip(0.01, 1.5))); names.append("log_base")
    if cfg.get("b_decay"):
        H = cfg["b_decay"]
        cols.append(np.log(df[f"form_dec{H}"].clip(0.01, 1.5))); names.append(f"log_form_dec{H}")
    else:
        cols.append(np.log(df["form10"].clip(0.01, 1.5))); names.append("log_form10")
        cols.append(np.log(df["form20"].clip(0.01, 1.5))); names.append("log_form20")
    cols.append(np.log((df["toi10"] / 900.0).clip(0.15, 2.5))); names.append("log_toi10")
    cols.append(df["pp_share10"].clip(0, 0.6)); names.append("pp_share10")
    cols.append(np.log((df["opp_ga_rate"] / df["lg_ga"]).clip(0.6, 1.6))); names.append("log_opp_ga")
    cols.append((0.900 - df["opp_goalie_sv"]) * 20.0); names.append("goalie_diff_x20")
    cols.append(df["home"].astype(float)); names.append("home")
    if cfg.get("a_state"):
        cols.append(np.log(df["lam_state"].clip(0.005, 1.5))); names.append("log_lam_state")
    if cfg.get("c_goalie_form"):
        cols.append((0.900 - df["opp_goalie_sv_form10"]) * 20.0); names.append("goalie_form_x20")
    if cfg.get("d_team"):
        cols.append(np.log((df["team_gf20"] / 3.05).clip(0.6, 1.6))); names.append("log_team_gf20")
        cols.append(np.log((df["team_sf20"] / 30.0).clip(0.6, 1.6))); names.append("log_team_sf20")
    if cfg.get("e_venue"):
        cols.append(np.log((df["venue_rate"] / df["base"]).clip(0.4, 2.5))); names.append("log_venue_split")
    return np.column_stack(cols), names

# ------------------------------------------------------------------ fitting / scoring

def fit_poisson_glm(X, y, ridge=0.5, iters=60):
    beta = np.zeros(X.shape[1]); beta[0] = np.log(max(y.mean(), 0.02))
    pen = np.eye(X.shape[1]) * ridge; pen[0, 0] = 0.0
    for _ in range(iters):
        eta = np.clip(X @ beta, -6, 1.5); mu = np.exp(eta)
        XtW = X.T * mu
        H = XtW @ X + pen
        grad = X.T @ (y - mu) - pen @ beta
        try: step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError: step = np.linalg.lstsq(H, grad, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8: break
    return beta

def brier(p, y): return float(np.mean((p - y) ** 2))
def logloss(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def count_cat_ll(lam, goals):
    y = goals.to_numpy(int)
    P = np.column_stack([poisson.pmf(k, lam) for k in range(3)] + [1 - poisson.cdf(2, lam)])
    idx = np.minimum(y, 3)
    return float(-np.mean(np.log(np.clip(P[np.arange(len(y)), idx], EPS, None))))

def grade_fold(df, cfg, cut, end, pick_decay=False):
    train = df[(df["game_date"] <= cut) & (df["gp_prior"] >= 3)]
    test = df[(df["game_date"] > cut) & (df["game_date"] <= end)]
    cfg = dict(cfg)
    if pick_decay and cfg.get("b_decay") == "fit":
        # choose half-life by inner walk-forward inside the training fold only
        dates = np.sort(train["game_date"].unique())
        split = dates[int(len(dates) * 0.65)]
        itr = train[train["game_date"] <= split]; ite = train[train["game_date"] > split]
        best_H, best_ll = None, np.inf
        for H in (3, 5, 8, 12, 20, 35, 60):
            c2 = dict(cfg); c2["b_decay"] = H
            X, _ = design(itr, c2)
            b = fit_poisson_glm(X, itr["goals"].to_numpy(float))
            lam = np.exp(np.clip(design(ite, c2)[0] @ b, -6, 1.5))
            ll = count_cat_ll(lam, ite["goals"])
            if ll < best_ll: best_ll, best_H = ll, H
        cfg["b_decay"] = best_H
    Xtr, names = design(train, cfg); ytr = train["goals"].to_numpy(float)
    beta = fit_poisson_glm(Xtr, ytr)
    lam = np.exp(np.clip(design(test, cfg)[0] @ beta, -6, 1.5))
    y = test["goals"].to_numpy(float)
    pa = 1 - poisson.pmf(0, lam); p2 = 1 - poisson.cdf(1, lam); p3 = 1 - poisson.cdf(2, lam)
    return {"cutoff": cut, "n": int(len(test)), "cfg": cfg,
            "beta": {n_: float(b_) for n_, b_ in zip(names, beta)},
            "anytime": {"logloss": logloss(pa, (y >= 1).astype(float)), "brier": brier(pa, (y >= 1).astype(float))},
            "2plus": {"logloss": logloss(p2, (y >= 2).astype(float)), "brier": brier(p2, (y >= 2).astype(float))},
            "3plus": {"logloss": logloss(p3, (y >= 3).astype(float)), "brier": brier(p3, (y >= 3).astype(float))},
            "count_cat_logloss": count_cat_ll(lam, test["goals"])}

def run_protocol(df, cfg, label):
    folds = [grade_fold(df, cfg, c, e, pick_decay=True) for c, e in zip(CUTOFFS, ENDS)]
    pooled = {"n": sum(f["n"] for f in folds)}
    for mkt in ("anytime", "2plus", "3plus"):
        for met in ("logloss", "brier"):
            pooled[mkt] = pooled.get(mkt, {})
            pooled[mkt][met] = float(np.average([f[mkt][met] for f in folds],
                                                weights=[f["n"] for f in folds]))
    pooled["count_cat_logloss"] = float(np.average(
        [f["count_cat_logloss"] for f in folds], weights=[f["n"] for f in folds]))
    print(f"{label}: n={pooled['n']} anyLL={pooled['anytime']['logloss']:.4f} "
          f"2+LL={pooled['2plus']['logloss']:.4f} 3+LL={pooled['3plus']['logloss']:.4f} "
          f"countLL={pooled['count_cat_logloss']:.4f}", flush=True)
    return {"label": label, "cfg": {k: v for k, v in cfg.items()}, "pooled": pooled,
            "folds": [{k: v for k, v in f.items() if k != "cfg"} | {"cfg": f["cfg"]} for f in folds]}

def naive_scores(df):
    folds = []
    for cut, end in zip(CUTOFFS, ENDS):
        test = df[(df["game_date"] > cut) & (df["game_date"] <= end)]
        lam0 = test["base"].to_numpy(float); y = test["goals"].to_numpy(float)
        pa = 1 - poisson.pmf(0, lam0); p2 = 1 - poisson.cdf(1, lam0); p3 = 1 - poisson.cdf(2, lam0)
        folds.append({"n": int(len(test)),
                      "anytime": {"logloss": logloss(pa, (y >= 1).astype(float)), "brier": brier(pa, (y >= 1).astype(float))},
                      "2plus": {"logloss": logloss(p2, (y >= 2).astype(float)), "brier": brier(p2, (y >= 2).astype(float))},
                      "3plus": {"logloss": logloss(p3, (y >= 3).astype(float)), "brier": brier(p3, (y >= 3).astype(float))},
                      "count_cat_logloss": count_cat_ll(lam0, test["goals"])})
    pooled = {"n": sum(f["n"] for f in folds)}
    for mkt in ("anytime", "2plus", "3plus"):
        for met in ("logloss", "brier"):
            pooled.setdefault(mkt, {})[met] = float(np.average(
                [f[mkt][met] for f in folds], weights=[f["n"] for f in folds]))
    pooled["count_cat_logloss"] = float(np.average(
        [f["count_cat_logloss"] for f in folds], weights=[f["n"] for f in folds]))
    return pooled

# ------------------------------------------------------------------ main

def main():
    pg = pd.read_csv(os.path.join(V1, "player_games.csv"))
    gg = pd.read_csv(os.path.join(V1, "goalie_games.csv"))
    gs = pd.read_csv(os.path.join(HERE, "goals_state.csv"))
    ts = pd.read_csv(os.path.join(HERE, "toi_state.csv"))
    df = build_features(pg, gg, gs, ts)
    df.to_csv(os.path.join(HERE, "features_v11.csv"), index=False)
    results = {"naive": naive_scores(df)}
    print("naive:", json.dumps(results["naive"]), flush=True)
    champion_cfg = {}
    champ = run_protocol(df, champion_cfg, "v1 baseline (champion)")
    results["v1"] = champ
    steps = []
    for key, label, patch in (
            ("a_state", "a: state-split rates", {"a_state": True}),
            ("b_decay", "b: decay form", {"b_decay": "fit"}),
            ("c_goalie_form", "c: goalie form", {"c_goalie_form": True}),
            ("d_team", "d: team context", {"d_team": True}),
            ("e_venue", "e: home/away split", {"e_venue": True})):
        cfg = dict(champion_cfg); cfg.update(patch)
        r = run_protocol(df, cfg, f"candidate {label} on champion {sorted(champion_cfg)}")
        p, cp = r["pooled"], champ["pooled"]
        adopt = (p["anytime"]["logloss"] < cp["anytime"]["logloss"]
                 and p["2plus"]["logloss"] <= cp["2plus"]["logloss"] + 1e-12
                 and p["3plus"]["logloss"] <= cp["3plus"]["logloss"] + 1e-12)
        steps.append({"candidate": label, "adopted": bool(adopt),
                      "d_any": p["anytime"]["logloss"] - cp["anytime"]["logloss"],
                      "d_2p": p["2plus"]["logloss"] - cp["2plus"]["logloss"],
                      "d_3p": p["3plus"]["logloss"] - cp["3plus"]["logloss"],
                      "result": r})
        print(f"  -> {'ADOPTED' if adopt else 'rejected'}", flush=True)
        if adopt:
            champion_cfg = cfg; champ = r
    results["steps"] = steps
    results["champion_cfg"] = champion_cfg
    results["champion"] = champ
    with open(os.path.join(HERE, "hillclimb_results.json"), "w") as f:
        json.dump(results, f, indent=2)
    print("FINAL champion cfg:", champion_cfg)
    print("FINAL pooled:", json.dumps(champ["pooled"]))

if __name__ == "__main__":
    main()
