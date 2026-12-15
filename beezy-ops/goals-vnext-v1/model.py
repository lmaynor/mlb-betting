"""OPS-88 Goals vNext v1: per-player goal probabilities (anytime / 2+ / 3+).

Bottom-up rate layer (no market inputs anywhere):
  per-player per-game goal rate from season baseline, last-10 / last-20 form
  (shrunk), TOI role, PP-TOI share, opponent goals-against rate, opposing
  starting goalie's shrunk save %, home flag. Weights fit by Poisson GLM
  (IRLS, ridge) on training rows only, per walk-forward fold.

Count layer: DISPERSION_MODE config switch with three settings:
  "poisson"           plain Poisson (DEFAULT, per OPS-89's null-calibrated
                      measurement: realized goal counts are consistent with
                      plain per-player Poisson at both the 2+ and 3+ rungs;
                      SPENCER's ~1.29 3+ ratio is NOT imported)
  "nb"                negative binomial, dispersion r fit on train
  "rung_escalating"   Poisson with a fitted escalation factor on the 3+ tail
The switch stays in place; OPS-89 landed as this config setting, not a rebuild.

Grading: walk-forward, 3 folds; Brier + log loss per market vs a naive
season-rate Poisson baseline; calibration by decile (anytime); count-category
log loss (0 / 1 / 2 / 3+) as the dispersion-device comparison.

Outputs: results.json, slate_2026-12-07.csv (final fit, Dec 7 slate).
"""
import json
import os
import sys

import numpy as np
import pandas as pd
import requests
from scipy.special import gammaln

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
DISPERSION_MODE = "poisson"  # config switch: "poisson" | "nb" | "rung_escalating"
# Default set to plain Poisson per OPS-89 (Dec 7, 2026): null-calibrated
# measurement of realized counts found no dispersion at the 2+ or 3+ rung.
EPS = 1e-7

# ---------------------------------------------------------------- features

def build_features(pg, gg):
    pg = pg.sort_values(["game_date", "game_id", "player_id"]).reset_index(drop=True)
    # team goals against per game (from skater goals scored by the opponent)
    game_team_goals = (pg.groupby(["game_id", "game_date", "team"])["goals"]
                         .sum().rename("team_goals").reset_index())
    ga = game_team_goals.merge(
        game_team_goals, on=["game_id", "game_date"], suffixes=("", "_opp"))
    ga = ga[ga["team"] != ga["team_opp"]][["game_id", "game_date", "team", "team_goals_opp"]]
    ga = ga.rename(columns={"team_goals_opp": "goals_against"})
    tm = ga.sort_values(["team", "game_date"]).copy()
    tm["ga_prior"] = tm.groupby("team")["goals_against"].cumsum() - tm["goals_against"]
    tm["gp_prior"] = tm.groupby("team").cumcount()
    pg = pg.merge(tm[["game_id", "team", "ga_prior", "gp_prior"]],
                  on=["game_id", "team"], how="left", suffixes=("", "_tm"))
    # running league rates (causal, by date)
    daily = pg.groupby("game_date").agg(g=("goals", "sum"), n=("goals", "size")).reset_index()
    daily["lg_rate"] = (daily["g"].cumsum() - daily["g"]) / (daily["n"].cumsum() - daily["n"])
    daily["lg_rate"] = daily["lg_rate"].fillna(0.16)
    pg = pg.merge(daily[["game_date", "lg_rate"]], on="game_date", how="left")
    team_daily = ga.groupby("game_date")["goals_against"].mean().rename("lg_ga").reset_index()
    team_daily["lg_ga"] = team_daily["lg_ga"].expanding().mean()
    pg = pg.merge(team_daily, on="game_date", how="left")
    pg["lg_ga"] = pg["lg_ga"].fillna(3.1)
    # opposing starting goalie's shrunk prior save %
    gst = gg[gg["starter"] == 1].sort_values(["game_date", "game_id"]).copy()
    gst["sv_prior_num"] = gst.groupby("goalie_id")["saves"].cumsum() - gst["saves"]
    gst["sv_prior_den"] = gst.groupby("goalie_id")["shots_against"].cumsum() - gst["shots_against"]
    gst["sv_shrunk"] = (gst["sv_prior_num"] + 0.900 * 300) / (gst["sv_prior_den"] + 300)
    pg = pg.merge(gst[["game_id", "team", "sv_shrunk"]].rename(
        columns={"team": "opponent", "sv_shrunk": "opp_goalie_sv"}),
        on=["game_id", "opponent"], how="left")
    pg["opp_goalie_sv"] = pg["opp_goalie_sv"].fillna(0.900)
    # per-player causal rolling features
    pg["pp_share"] = np.where(pg["toi_sec"] > 0, pg["pp_toi_sec"] / pg["toi_sec"], 0.0)
    out = []
    for pid, grp in pg.groupby("player_id", sort=False):
        grp = grp.sort_values(["game_date", "game_id"])
        g = grp["goals"].to_numpy(float)
        toi = grp["toi_sec"].to_numpy(float)
        pps = grp["pp_share"].to_numpy(float)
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
        toi_all = np.array([toi[:i].mean() if i else 720.0 for i in range(n)])
        pps10 = roll(pps, 10, np.full(n, 0.06))
        grp = grp.assign(gp_prior=gp_prior, base=base, form10=form10, form20=form20,
                         toi10=toi10, toi_all=toi_all, pp_share10=pps10)
        out.append(grp)
    pg = pd.concat(out, ignore_index=True)
    pg["opp_ga_rate"] = (pg["ga_prior"] + 10 * pg["lg_ga"]) / (pg["gp_prior"] + 10)
    return pg


def design(df):
    X = np.column_stack([
        np.ones(len(df)),
        np.log(df["base"].clip(0.01, 1.5)),
        np.log(df["form10"].clip(0.01, 1.5)),
        np.log(df["form20"].clip(0.01, 1.5)),
        np.log((df["toi10"] / 900.0).clip(0.15, 2.5)),
        df["pp_share10"].clip(0, 0.6),
        np.log((df["opp_ga_rate"] / df["lg_ga"]).clip(0.6, 1.6)),
        (0.900 - df["opp_goalie_sv"]) * 20.0,
        df["home"].astype(float),
    ])
    return X


FEATS = ["intercept", "log_base", "log_form10", "log_form20", "log_toi10",
         "pp_share10", "log_opp_ga", "goalie_diff_x20", "home"]

# ---------------------------------------------------------------- fitting

def fit_poisson_glm(X, y, ridge=0.5, iters=60):
    beta = np.zeros(X.shape[1])
    beta[0] = np.log(max(y.mean(), 0.02))
    pen = np.eye(X.shape[1]) * ridge
    pen[0, 0] = 0.0
    for _ in range(iters):
        eta = np.clip(X @ beta, -6, 1.5)
        mu = np.exp(eta)
        W = mu
        XtW = X.T * W
        H = XtW @ X + pen
        grad = X.T @ (y - mu) - pen @ beta
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def nb_loglik(r, lam, y):
    p = r / (r + lam)
    return np.sum(gammaln(y + r) - gammaln(r) - gammaln(y + 1)
                  + r * np.log(p) + y * np.log(1 - p))


def fit_nb_r(lam, y):
    grid = np.exp(np.linspace(np.log(0.5), np.log(200), 120))
    vals = [nb_loglik(r, lam, y) for r in grid]
    return float(grid[int(np.argmax(vals))])


def fit_escalation(lam, y):
    """Escalation factor e on the Poisson 3+ tail, fit by 3+ log loss."""
    from scipy.stats import poisson
    tail = 1 - poisson.cdf(2, lam)
    y3 = (y >= 3).astype(float)
    best_e, best_ll = 1.0, np.inf
    for e in np.linspace(0.5, 3.0, 51):
        Z = 1 - tail + e * tail
        p3 = np.clip(e * tail / Z, EPS, 1 - EPS)
        ll = -np.mean(y3 * np.log(p3) + (1 - y3) * np.log(1 - p3))
        if ll < best_ll:
            best_ll, best_e = ll, float(e)
    return best_e


def count_probs(lam, mode, nb_r=None, esc=1.0):
    from scipy.stats import nbinom, poisson
    lam = np.asarray(lam, float)
    if mode == "nb":
        p = nb_r / (nb_r + lam)
        pmf = np.column_stack([nbinom.pmf(k, nb_r, p) for k in range(3)])
        tail = 1 - pmf.sum(axis=1)
    elif mode == "rung_escalating":
        pmf = np.column_stack([poisson.pmf(k, lam) for k in range(3)])
        tail = 1 - pmf.sum(axis=1)
        Z = 1 - tail + esc * tail
        pmf = pmf / Z[:, None]
        tail = esc * tail / Z
    else:
        pmf = np.column_stack([poisson.pmf(k, lam) for k in range(3)])
        tail = 1 - pmf.sum(axis=1)
    p_any = 1 - pmf[:, 0]
    p_2p = pmf[:, 2] + tail
    return p_any, p_2p, tail, pmf, tail

# ---------------------------------------------------------------- scoring

def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def score_block(pred_any, pred_2p, pred_3p, goals):
    y = goals.to_numpy(float)
    return {
        "n": int(len(y)),
        "anytime": {"brier": brier(pred_any, (y >= 1).astype(float)),
                    "logloss": logloss(pred_any, (y >= 1).astype(float))},
        "2plus": {"brier": brier(pred_2p, (y >= 2).astype(float)),
                  "logloss": logloss(pred_2p, (y >= 2).astype(float))},
        "3plus": {"brier": brier(pred_3p, (y >= 3).astype(float)),
                  "logloss": logloss(pred_3p, (y >= 3).astype(float))},
    }


def count_cat_logloss(pmf, tail, goals):
    y = goals.to_numpy(int)
    P = np.column_stack([pmf, tail])
    idx = np.minimum(y, 3)
    return float(-np.mean(np.log(np.clip(P[np.arange(len(y)), idx], EPS, None))))

# ---------------------------------------------------------------- main

def main():
    pg = pd.read_csv(os.path.join(HERE, "player_games.csv"))
    gg = pd.read_csv(os.path.join(HERE, "goalie_games.csv"))
    df = build_features(pg, gg)
    df.to_csv(os.path.join(HERE, "features.csv"), index=False)
    results = {"dispersion_default": DISPERSION_MODE, "folds": []}
    cutoffs = ["2026-11-05", "2026-11-19", "2026-12-01"]
    ends = ["2026-11-19", "2026-12-01", "2026-12-06"]
    graded = []
    for cut, end in zip(cutoffs, ends):
        train = df[(df["game_date"] <= cut) & (df["gp_prior"] >= 3)]
        test = df[(df["game_date"] > cut) & (df["game_date"] <= end)]
        Xtr, ytr = design(train), train["goals"].to_numpy(float)
        beta = fit_poisson_glm(Xtr, ytr)
        lam_tr = np.exp(np.clip(Xtr @ beta, -6, 1.5))
        nb_r = fit_nb_r(lam_tr, ytr)
        esc = fit_escalation(lam_tr, ytr)
        lam = np.exp(np.clip(design(test) @ beta, -6, 1.5))
        fold = {"cutoff": cut, "grade_end": end, "train_n": int(len(train)),
                "test_n": int(len(test)), "nb_r": nb_r, "escalation": esc,
                "beta": {f: float(b) for f, b in zip(FEATS, beta)}}
        for mode in ("poisson", "nb", "rung_escalating"):
            pa, p2, p3, pmf, tail = count_probs(lam, mode, nb_r, esc)
            fold[mode] = score_block(pa, p2, p3, test["goals"])
            fold[mode]["count_cat_logloss"] = count_cat_logloss(pmf, tail, test["goals"])
        # naive baseline: shrunk season rate, Poisson
        from scipy.stats import poisson
        lam0 = test["base"].to_numpy(float)
        pa0 = 1 - poisson.pmf(0, lam0)
        p20 = 1 - poisson.cdf(1, lam0)
        p30 = 1 - poisson.cdf(2, lam0)
        fold["naive_poisson"] = score_block(pa0, p20, p30, test["goals"])
        fold["naive_poisson"]["count_cat_logloss"] = count_cat_logloss(
            np.column_stack([poisson.pmf(k, lam0) for k in range(3)]), p30, test["goals"])
        results["folds"].append(fold)
        t = test[["player_id", "player_name", "team", "opponent", "game_date",
                  "game_id", "goals"]].copy()
        pa, p2, p3, _, _ = count_probs(lam, DISPERSION_MODE, nb_r, esc)
        t["lam"] = lam; t["p_any"] = pa; t["p_2p"] = p2; t["p_3p"] = p3
        t["lam_naive"] = lam0
        graded.append(t)
        print(f"fold {cut}: nb_r={nb_r:.1f} esc={esc:.2f} "
              f"any LL model={fold[DISPERSION_MODE]['anytime']['logloss']:.4f} "
              f"naive={fold['naive_poisson']['anytime']['logloss']:.4f}", flush=True)
    graded = pd.concat(graded, ignore_index=True)
    graded.to_csv(os.path.join(HERE, "graded_walkforward.csv"), index=False)
    # pooled scores + calibration (anytime, default mode)
    pooled = {}
    for mode in ("poisson", "nb", "rung_escalating", "naive_poisson"):
        agg = {"n": sum(f[mode]["n"] for f in results["folds"])}
        for mkt in ("anytime", "2plus", "3plus"):
            agg[mkt] = {
                "brier": float(np.average([f[mode][mkt]["brier"] for f in results["folds"]],
                                          weights=[f[mode]["n"] for f in results["folds"]])),
                "logloss": float(np.average([f[mode][mkt]["logloss"] for f in results["folds"]],
                                            weights=[f[mode]["n"] for f in results["folds"]])),
            }
        agg["count_cat_logloss"] = float(np.average(
            [f[mode]["count_cat_logloss"] for f in results["folds"]],
            weights=[f[mode]["n"] for f in results["folds"]]))
        pooled[mode] = agg
    results["pooled"] = pooled
    y_any = (graded["goals"] >= 1).astype(float)
    graded = graded.assign(decile=pd.qcut(graded["p_any"], 10, labels=False, duplicates="drop"))
    cal = graded.groupby("decile").apply(
        lambda d: {"n": int(len(d)), "mean_p": float(d["p_any"].mean()),
                   "realized": float((d["goals"] >= 1).mean())}).to_dict()
    results["calibration_anytime"] = {str(k): v for k, v in cal.items()}
    results["graded_rows"] = int(len(graded))
    # ---------------- SPENCER overlap (curiosity check only) -------------
    sp_path = os.path.expanduser("~/workspace/beezy/spencer-bet-history-2026-12-07.csv")
    overlap = {"note": "curiosity check only; his 42 inverted bets, tiny overlap"}
    if os.path.exists(sp_path):
        sp = pd.read_csv(sp_path)
        sp = sp[sp["market"].str.contains("Goal", na=False)]
        rows = []
        for _, r in sp.iterrows():
            mkt = r["market"]
            if "First" in mkt or "Last" in mkt:
                continue
            odds = float(r["odds_american"])
            b = odds / 100.0 if odds > 0 else 100.0 / abs(odds)
            fstar = (float(r["stake_u"]) / 100.0) / 0.25
            p_his = (fstar * b + 1) / (b + 1)
            last = str(r["player"]).split(".")[-1].strip().lower()
            cand = graded[graded["player_name"].str.lower().str.endswith(last)
                          & (graded["game_date"] == str(r["date"]))]
            if len(cand) != 1:
                continue
            c = cand.iloc[0]
            key = "p_any" if "Anytime" in mkt else ("p_2p" if "2+" in mkt else "p_3p")
            thr = 1 if "Anytime" in mkt else (2 if "2+" in mkt else 3)
            y = float(c["goals"] >= thr)
            rows.append({"player": r["player"], "date": r["date"], "market": mkt,
                         "p_his": p_his, "p_ours": float(c[key]), "y": y})
        if rows:
            od = pd.DataFrame(rows)
            od.to_csv(os.path.join(HERE, "spencer_overlap.csv"), index=False)
            overlap["n"] = int(len(od))
            overlap["his_brier"] = brier(od["p_his"].to_numpy(), od["y"].to_numpy())
            overlap["ours_brier"] = brier(od["p_ours"].to_numpy(), od["y"].to_numpy())
            overlap["his_logloss"] = logloss(od["p_his"].to_numpy(), od["y"].to_numpy())
            overlap["ours_logloss"] = logloss(od["p_ours"].to_numpy(), od["y"].to_numpy())
    results["spencer_overlap"] = overlap
    # ---------------- final fit + Dec 7 slate ----------------------------
    train = df[df["gp_prior"] >= 3]
    beta = fit_poisson_glm(design(train), train["goals"].to_numpy(float))
    lam_tr = np.exp(np.clip(design(train) @ beta, -6, 1.5))
    nb_r = fit_nb_r(lam_tr, train["goals"].to_numpy(float))
    esc = fit_escalation(lam_tr, train["goals"].to_numpy(float))
    results["final_fit"] = {"beta": {f: float(b) for f, b in zip(FEATS, beta)},
                            "nb_r": nb_r, "escalation": esc,
                            "train_n": int(len(train))}
    slate = price_slate(df, beta, nb_r, esc)
    slate.to_csv(os.path.join(HERE, "slate_2026-12-07.csv"), index=False)
    results["slate_rows"] = int(len(slate))
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(pooled, indent=2))
    print("slate rows:", len(slate))


def price_slate(df, beta, nb_r, esc):
    """Price the Dec 7, 2026 slate: each team's skaters from its most recent
    game, features as of Dec 7 (all data through Dec 6)."""
    s = requests.Session(); s.headers.update({"User-Agent": UA})
    sched = s.get("https://api-web.nhle.com/v1/schedule/2026-12-07", timeout=30).json()
    games = []
    for day in sched.get("gameWeek", []):
        if day["date"] == "2026-12-07":
            games = day.get("games", [])
    last_game = df.sort_values("game_date").groupby(["team", "player_id"]).tail(1)
    gg = pd.read_csv(os.path.join(HERE, "goalie_games.csv"))
    gst = gg[gg["starter"] == 1].sort_values("game_date")
    last_starter = gst.groupby("team").tail(1).set_index("team")["goalie_id"].to_dict()
    goalie_sv = {}
    for gid_, grp in gg.groupby("goalie_id"):
        goalie_sv[gid_] = (grp["saves"].sum() + 0.900 * 300) / (grp["shots_against"].sum() + 300)
    rows = []
    for g in games:
        for side, opp_side in (("awayTeam", "homeTeam"), ("homeTeam", "awayTeam")):
            team = g[side]["abbrev"]; opp = g[opp_side]["abbrev"]
            opp_sv = goalie_sv.get(last_starter.get(opp), 0.900)
            pool = last_game[last_game["team"] == team]
            for _, r in pool.iterrows():
                hist = df[(df["player_id"] == r["player_id"]) & (df["game_date"] <= "2026-12-06")]
                feat = slate_features(hist, team, opp, side == "homeTeam", df)
                feat["opp_goalie_sv"] = opp_sv
                rows.append(feat)
    sdf = pd.DataFrame(rows)
    lam = np.exp(np.clip(design(sdf) @ beta, -6, 1.5))
    pa, p2, p3, _, _ = count_probs(lam, DISPERSION_MODE, nb_r, esc)
    sdf["lambda"] = lam; sdf["p_anytime"] = pa; sdf["p_2plus"] = p2; sdf["p_3plus"] = p3
    cols = ["player_name", "team", "opponent", "home", "base", "form10", "form20",
            "toi10", "pp_share10", "opp_ga_rate", "opp_goalie_sv",
            "lambda", "p_anytime", "p_2plus", "p_3plus"]
    return sdf[cols].sort_values("p_anytime", ascending=False)


def slate_features(hist, team, opp, home, df):
    """Recompute causal features for a hypothetical next game vs opp."""
    h = hist.sort_values(["game_date", "game_id"])
    g = h["goals"].to_numpy(float)
    lg_last = float(df[df["game_date"] <= "2026-12-06"]["lg_rate"].iloc[-1]) if len(df) else 0.16
    gp = len(h)
    base = (g.sum() + 12 * lg_last) / (gp + 12) if gp else lg_last
    g10 = g[-10:].sum(); n10 = min(gp, 10)
    g20 = g[-20:].sum(); n20 = min(gp, 20)
    form10 = (g10 + 8 * base) / (n10 + 8)
    form20 = (g20 + 12 * base) / (n20 + 12)
    toi10 = float(h["toi_sec"].tail(10).mean()) if gp else 720.0
    pps10 = float(h["pp_share"].tail(10).mean()) if gp else 0.06
    # opponent team GA rate: goals scored against opp, from df rows vs opp
    lg_ga = float(df["lg_ga"].iloc[-1])
    against = df[df["opponent"] == opp].groupby("game_id")["goals"].sum()
    ga_rate = (against.sum() + 10 * lg_ga) / (len(against) + 10) if len(against) else lg_ga
    return {"player_name": h["player_name"].iloc[-1] if gp else "",
            "team": team, "opponent": opp, "home": int(home),
            "base": base, "form10": form10, "form20": form20,
            "toi10": toi10, "pp_share10": pps10, "opp_ga_rate": ga_rate,
            "lg_ga": lg_ga, "opp_goalie_sv": 0.900}


if __name__ == "__main__":
    main()
