#!/usr/bin/env python3
"""
MOD-NHL-GL-v1 — NHL game lines (moneyline / total / puckline), Dixon-Coles
done right (METHODS-01 M4) + walk-forward xG form features (M10).

M4 pieces:
  (1) DC Poisson GLM fit on REGULATION scores only (periods 1-3); the OT
      decider goal is never in the training target.
  (2) After the standard tau low-score adjustment, tied cells (x,x) are
      multiplied by k * WeibullDensity(x); (k_w, l_w) fit to the empirical
      tied-score distribution and k fit so total diagonal mass matches the
      empirical regulation tie rate. Off-diagonal renormalized to fill.
  (3) Back-to-back log-rate shifts (own attack down, opponent attack up),
      fit inside the GLM.
Settlement mapping (explicit): regulation matrix -> P(tie at x) splits into
OT-decided (fitted q(total goals), shrunk) with home win prob r(lambda share,
fitted gamma), else shootout with fitted home rate s_so. ML settles incl.
OT/SO. Totals settle incl. the OT goal, excl. shootout: final total =
regulation total + 1 iff OT-decided. Puckline -1.5 cover = P(reg margin>=2).

M10: trailing xG form features from the banked PBP extract. Every shot's
xg_ours comes from a model trained on 2023-24 only (pre-dates all games it
scores here). ERA RULE: tip-in xG in 2024-25 and 2025-26 is relabeled by an
expanding walk-forward factor (tip goals / tip xG on strictly earlier games
of the era, shrunk toward the 2023-24 measured factor).

Walk-forward: monthly refits; a game is predicted only by the checkpoint
fit on games strictly before its date. Market grading vs the HF closing
file's fair (devigged) probabilities on 2025-26 (1,394 games).
"""
import json, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats, optimize
from sklearn.linear_model import LogisticRegression
import warnings
warnings.filterwarnings("ignore")

rng = np.random.default_rng(20261202)
ROOT = Path.home() / "workspace/beezy/gl-wave3"
OUT = ROOT / "outputs"
NHLROOT = Path.home() / "workspace/beezy/res07-work/data/nhlroot/NHL"
MAXG = 13  # score matrix truncation per side

# ------------------------------------------------------------------ data
def load_games():
    gm = pd.read_csv(NHLROOT / "games_master.csv")
    gm = gm[gm.state.isin(["OFF", "FINAL"])].copy()  # NHL API: OFF = completed/final
    gm["date"] = pd.to_datetime(gm["date"])
    gm["reg_h"] = gm.home_p1 + gm.home_p2 + gm.home_p3
    gm["reg_a"] = gm.away_p1 + gm.away_p2 + gm.away_p3
    gm["exso_h"] = gm.home_goals_ex_so
    gm["exso_a"] = gm.away_goals_ex_so
    gm["tied_reg"] = gm.reg_h == gm.reg_a
    gm["ot_decided"] = gm.went_ot & ~gm.went_so
    gm["home_win_final"] = (gm.home_score > gm.away_score).astype(int)
    gm["home_win_ot"] = np.where(gm.ot_decided, (gm.home_ot > gm.away_ot).astype(int), np.nan)
    gm["home_win_so"] = np.where(gm.went_so, gm.home_win_final, np.nan)
    # back-to-back: team played (type 2 or 3) the previous calendar day
    played = gm[gm.game_type.isin([2, 3])][["date", "home_id", "away_id"]]
    days = {}
    for d, h, a in zip(played.date, played.home_id, played.away_id):
        days.setdefault(h, set()).add(d); days.setdefault(a, set()).add(d)
    one = pd.Timedelta(days=1)
    gm["b2b_h"] = [ (r.date - one) in days.get(r.home_id, set()) for r in gm.itertuples() ]
    gm["b2b_a"] = [ (r.date - one) in days.get(r.away_id, set()) for r in gm.itertuples() ]
    return gm

TEAMS = None  # set in main: sorted team ids in fit pool

def dc_fit(games, half_life_days, ref_date, target="reg", use_tau=True):
    """Weighted Poisson DC MLE. Returns dict of params (team-indexed)."""
    T = len(TEAMS); tidx = {t: i for i, t in enumerate(TEAMS)}
    h = games.home_id.map(tidx).values; a = games.away_id.map(tidx).values
    ok = ~(pd.isna(h) | pd.isna(a))
    if not ok.all():  # teams outside TEAMS cannot be rated; drop those games
        games = games[ok]; h = games.home_id.map(tidx).values; a = games.away_id.map(tidx).values
    h = h.astype(int); a = a.astype(int)
    if target == "reg":
        gh, ga = games.reg_h.values, games.reg_a.values
    else:
        gh, ga = games.exso_h.values, games.exso_a.values
    age = (ref_date - games.date).dt.days.values.astype(float)
    w = 0.5 ** (age / half_life_days) if np.isfinite(half_life_days) else np.ones(len(games))
    bh, ba = games.b2b_h.values.astype(float), games.b2b_a.values.astype(float)
    from scipy.special import gammaln
    lgf_h = gammaln(gh + 1); lgf_a = gammaln(ga + 1)

    def unpack(p):
        mu, home = p[0], p[1]
        att = p[2:2 + T] - p[2:2 + T].mean()
        dff = p[2 + T:2 + 2 * T] - p[2 + T:2 + 2 * T].mean()
        rho = p[2 + 2 * T] if use_tau else 0.0
        b_att, b_con = p[3 + 2 * T], p[4 + 2 * T]
        return mu, home, att, dff, rho, b_att, b_con

    def nll(p):
        mu, home, att, dff, rho, b_att, b_con = unpack(p)
        lh = np.exp(mu + home + att[h] - dff[a] + b_att * bh + b_con * ba)
        la = np.exp(mu + att[a] - dff[h] + b_att * ba + b_con * bh)
        ll = w * (gh * np.log(lh) - lh - lgf_h + ga * np.log(la) - la - lgf_a)
        if use_tau:
            tau = np.ones(len(games))
            m00 = (gh == 0) & (ga == 0); m10 = (gh == 1) & (ga == 0)
            m01 = (gh == 0) & (ga == 1); m11 = (gh == 1) & (ga == 1)
            tau[m00] = 1 - lh[m00] * la[m00] * rho
            tau[m10] = 1 + la[m10] * rho
            tau[m01] = 1 + lh[m01] * rho
            tau[m11] = 1 - rho
            ll = ll + w * np.log(np.clip(tau, 0.05, None))
        return -ll.sum()

    p0 = np.zeros(5 + 2 * T); p0[0] = np.log(3.0)
    bounds = [(None, None)] * (5 + 2 * T)
    if use_tau:
        bounds[2 + 2 * T] = (-0.05, 0.30)
    res = optimize.minimize(nll, p0, method="L-BFGS-B", bounds=bounds,
                            options={"maxiter": 500})
    mu, home, att, dff, rho, b_att, b_con = unpack(res.x)
    return {"mu": mu, "home": home, "att": att, "def": dff, "rho": rho,
            "b_att": b_att, "b_con": b_con, "tidx": tidx, "nll": float(res.fun)}

def game_lambdas(fit, home_id, away_id, b2b_h=False, b2b_a=False):
    i, j = fit["tidx"][home_id], fit["tidx"][away_id]
    lh = np.exp(fit["mu"] + fit["home"] + fit["att"][i] - fit["def"][j]
                + fit["b_att"] * b2b_h + fit["b_con"] * b2b_a)
    la = np.exp(fit["mu"] + fit["att"][j] - fit["def"][i]
                + fit["b_att"] * b2b_a + fit["b_con"] * b2b_h)
    return lh, la

def base_matrix(fit, lh, la):
    x = np.arange(MAXG)
    P = np.outer(stats.poisson.pmf(x, lh), stats.poisson.pmf(x, la))
    rho = fit["rho"]
    if rho != 0.0:
        P[0, 0] *= max(1 - lh * la * rho, 0.05)
        P[1, 0] *= max(1 + la * rho, 0.05)
        P[0, 1] *= max(1 + lh * rho, 0.05)
        P[1, 1] *= max(1 - rho, 0.05)
    return P / P.sum()

# ------------------------------------------------------- weibull + mapping
def weibull_shares(k, l, xmax=9):
    x = np.arange(xmax + 1)
    cdf = 1 - np.exp(-((x + 1) / l) ** k)
    cdf_lo = 1 - np.exp(-(x / l) ** k)
    s = cdf - cdf_lo
    return s / s.sum()

def fit_weibull_boost(train_games, matrices, weights):
    """Fit (k_w, l_w) to empirical tied-score shares; fit k so the weighted
    mean diagonal mass after boosting+renorm matches the empirical tie rate."""
    tied = train_games.tied_reg.values
    xs = train_games.reg_h.values[tied]
    w = weights[tied]
    xmax = 9
    emp = np.array([w[xs == x].sum() for x in range(xmax + 1)])
    emp = emp / emp.sum()
    def sse(kl):
        return float(((weibull_shares(kl[0], kl[1], xmax) - emp) ** 2).sum())
    res = optimize.minimize(sse, [1.2, 2.5], method="Nelder-Mead")
    kw, lw = float(res.x[0]), float(res.x[1])
    wsh = weibull_shares(kw, lw, xmax)
    T_target = float(np.average(tied, weights=weights))
    diag_vec = np.array([[P[x, x] for x in range(min(MAXG, xmax + 1))] for P in matrices])
    diag0 = np.array([np.trace(P) for P in matrices])
    dot = diag_vec @ wsh / max(np.mean(wsh), 1e-12)
    def mean_diag(k):
        newd = k * dot
        return float(np.average(newd / (newd + (1 - diag0)), weights=weights))
    lo, hi = 0.01, 200.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if mean_diag(mid) < T_target: lo = mid
        else: hi = mid
    k = (lo + hi) / 2
    return {"kw": kw, "lw": lw, "k": float(k), "tie_target": T_target, "emp_shares": emp.tolist()}

def apply_weibull(P, wb):
    wsh = weibull_shares(wb["kw"], wb["lw"], 9)
    Q = P.copy()
    scale = wb["k"] / max(np.mean(wsh), 1e-12)
    for x in range(min(MAXG, 10)):
        Q[x, x] = P[x, x] * wsh[x] * scale
    return Q / Q.sum()

def fit_mapping(train_games, lam_pairs):
    """q(total) shrunk OT-decide rates; gamma for OT home-win; s_so home SO rate."""
    tg = train_games[train_games.tied_reg].copy()
    overall_q = float(tg.ot_decided.mean())
    bins = [0, 2, 4, 6, 8, 10, 99]
    q = {}
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (tg.reg_h * 2 >= lo) & (tg.reg_h * 2 < hi)
        n = int(m.sum())
        q[(lo, hi)] = float((tg.ot_decided[m].sum() + 25 * overall_q) / (n + 25)) if n else overall_q
    ot = train_games[train_games.ot_decided].copy()
    shares, ys = [], []
    lam_map = {gid: lp for gid, lp in lam_pairs}
    for r in ot.itertuples():
        if r.game_id in lam_map:
            lh, la = lam_map[r.game_id]
            shares.append(lh / (lh + la)); ys.append(r.home_win_ot)
    shares, ys = np.array(shares), np.array(ys)
    def nll_g(g):
        r = np.clip(0.5 + g * (shares - 0.5), 1e-4, 1 - 1e-4)
        return -np.sum(ys * np.log(r) + (1 - ys) * np.log(1 - r))
    gres = optimize.minimize_scalar(nll_g, bounds=(-1, 2), method="bounded")
    so = train_games[train_games.went_so]
    s_so = float((so.home_win_so.sum() + 50 * 0.5) / (len(so) + 50)) if len(so) else 0.5
    return {"q": {f"{lo}-{hi}": v for (lo, hi), v in q.items()}, "q_overall": overall_q,
            "gamma": float(gres.x), "s_so": s_so}

def q_of(mapping, total_goals):
    for key, v in mapping["q"].items():
        lo, hi = key.split("-"); lo, hi = int(lo), int(hi)
        if lo <= total_goals < hi: return v
    return mapping["q_overall"]

def settle(P, lh, la, mapping):
    """Regulation matrix -> ML / total / reg-WDL / puckline probabilities."""
    idx = np.arange(MAXG)
    H, A = np.meshgrid(idx, idx, indexing="ij")
    p_hw = float(P[H > A].sum()); p_aw = float(P[H < A].sum())
    diag = np.array([P[x, x] for x in range(MAXG)])
    share = lh / (lh + la)
    r_ot = float(np.clip(0.5 + mapping["gamma"] * (share - 0.5), 0.05, 0.95))
    home_from_tie, ot_mass = 0.0, 0.0
    tot = np.zeros(2 * MAXG + 2)
    for h in range(MAXG):
        for a in range(MAXG):
            if h == a: continue
            tot[h + a] += P[h, a]
    for x in range(MAXG):
        m = diag[x]
        if m == 0: continue
        q = q_of(mapping, 2 * x)
        otm = m * q; som = m - otm
        home_from_tie += otm * r_ot + som * mapping["s_so"]
        ot_mass += otm
        tot[2 * x + 1] += otm
        tot[2 * x] += som
    p_ml = p_hw + home_from_tie
    p_tie = float(diag.sum())
    cover = float(P[(H - A) >= 2].sum())
    return {"p_ml_home": p_ml, "p_reg_home": p_hw, "p_reg_tie": p_tie,
            "p_reg_away": p_aw, "tot_dist": tot, "p_cover_home": cover}

def p_over(tot_dist, line):
    t = np.arange(len(tot_dist))
    over = float(tot_dist[t > line].sum()); under = float(tot_dist[t < line].sum())
    push = float(tot_dist[t == line].sum()) if float(line).is_integer() else 0.0
    return over, under, push

# ---------------------------------------------------------------- metrics
def ece_score(p, y, bins=10):
    p = np.asarray(p); y = np.asarray(y)
    qs = np.quantile(p, np.linspace(0, 1, bins + 1)); qs[0], qs[-1] = -1e-9, 1 + 1e-9
    idx = np.clip(np.digitize(p, qs[1:-1]), 0, bins - 1)
    return float(sum(idx.mean() * 0 + (idx == b).mean() * abs(p[idx == b].mean() - y[idx == b].mean())
                     for b in range(bins) if (idx == b).sum() > 0))

def calib_slope(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    z = np.log(p / (1 - p)).reshape(-1, 1)
    lr = LogisticRegression(C=1e6, solver="lbfgs").fit(z, y)
    return float(lr.coef_[0][0]), float(lr.intercept_[0])

def ll_bin(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def boot_paired(diff, B=2000):
    diff = np.asarray(diff, float); n = len(diff)
    idx = rng.integers(0, n, size=(B, n))
    means = diff[idx].mean(axis=1)
    return {"mean": float(diff.mean()), "se": float(diff.std(ddof=1)),
            "lb": float(np.quantile(means, 0.025)), "ub": float(np.quantile(means, 0.975))}

# ---------------------------------------------------------------- xG form
def build_form_features(games):
    """Trailing xG form features from shot_features with era relabeling."""
    sf = pd.read_parquet(Path.home() / "workspace/beezy/nhl-danger/out/shot_features.parquet",
                         engine="pyarrow")
    sf = sf[sf.xg_ours.notna() & (sf.period <= 3) & (~sf.empty_net)].copy()
    dates = games.set_index("game_id")["date"]
    sf["date"] = sf.game_id.map(dates)
    sf = sf[sf.date.notna()].sort_values("date")
    # 2023-24 (season==2023) tip factor as era prior
    tip23 = sf[(sf.season == 2023) & (sf.shot_type == "tip-in")]
    f_prior = float(tip23.is_goal.sum() / tip23.xg_ours.sum())
    sf["xg_rel"] = sf.xg_ours.copy()
    factors = {}
    for season in [2024, 2025]:
        ss = sf[sf.season == season]
        G = X = 0.0
        for date, dg in ss.groupby("date"):
            tip = dg[dg.shot_type == "tip-in"]
            f = (G + 2000 * f_prior) / (X + 2000) if X > 0 else f_prior
            if len(tip):
                sf.loc[tip.index, "xg_rel"] = tip.xg_ours * f
            G += float(tip.is_goal.sum()); X += float(tip.xg_ours.sum())
        factors[season] = {"full_season_tip_goals": float(ss[ss.shot_type == 'tip-in'].is_goal.sum()),
                           "full_season_tip_xg": float(ss[ss.shot_type == 'tip-in'].xg_ours.sum())}
        factors[season]["full_season_factor"] = (factors[season]["full_season_tip_goals"]
                                                 / max(factors[season]["full_season_tip_xg"], 1e-9))
    agg = sf.groupby(["game_id", "team_id"]).agg(
        xgf=("xg_rel", "sum"), att=("xg_rel", "size")).reset_index()
    agg5 = sf[sf.man_diff == 0].groupby(["game_id", "team_id"]).agg(xgf5=("xg_rel", "sum")).reset_index()
    agg = agg.merge(agg5, on=["game_id", "team_id"], how="left").fillna({"xgf5": 0.0})
    gm = games.set_index("game_id")
    rows = {}
    for r in agg.itertuples():
        g = gm.loc[r.game_id]
        opp = g.away_id if r.team_id == g.home_id else g.home_id
        rows[(r.game_id, r.team_id)] = (r.xgf, r.xgf5, opp)
    # opponent xg against
    tg = {}
    for (gid, tid), (xgf, xgf5, opp) in rows.items():
        ox = rows.get((gid, opp), (0.0, 0.0, tid))
        tg[(gid, tid)] = {"xgf": xgf, "xga": ox[0], "xgf5": xgf5, "xga5": ox[1]}
    # trailing last-10 features per team, strictly prior games
    hist = {}
    feats = {}
    games_sorted = games.sort_values("date")
    for r in games_sorted.itertuples():
        for tid in (r.home_id, r.away_id):
            h = hist.get(tid, [])
            if len(h) >= 5:
                net = np.mean([x[0] - x[1] for x in h[-10:]])
                share = np.mean([x[2] / max(x[2] + x[3], 1e-9) for x in h[-10:]])
                vol = np.mean([x[0] for x in h[-10:]])
                feats[(r.game_id, tid)] = (net, share, vol)
            else:
                feats[(r.game_id, tid)] = (0.0, 0.5, np.nan)
        for tid, opp in ((r.home_id, r.away_id), (r.away_id, r.home_id)):
            v = tg.get((r.game_id, tid))
            if v: hist.setdefault(tid, []).append((v["xgf"], v["xga"], v["xgf5"], v["xga5"]))
    lg_vol = np.nanmean([v[2] for v in feats.values() if not np.isnan(v[2])])
    F = {}
    for r in games_sorted.itertuples():
        fh = feats[(r.game_id, r.home_id)]; fa = feats[(r.game_id, r.away_id)]
        vh = fh[2] if not np.isnan(fh[2]) else lg_vol
        va = fa[2] if not np.isnan(fa[2]) else lg_vol
        F[r.game_id] = {"F_net": fh[0] - fa[0], "F_share": fh[1] - fa[1],
                        "F_vol": (vh + va) - 2 * lg_vol}
    return F, {"tip_factor_2023_prior": f_prior, "era_factors": factors, "league_trail_xgf": float(lg_vol)}

# ---------------------------------------------------------------- main
def predict_window(fit, wb, mapping, games_df, variant, thetas=None, form=None):
    out = []
    for r in games_df.itertuples():
        lh, la = game_lambdas(fit, r.home_id, r.away_id, r.b2b_h, r.b2b_a)
        if variant == "final":
            P = base_matrix({**fit, "rho": 0.0}, lh, la)
            idx = np.arange(MAXG); H, A = np.meshgrid(idx, idx, indexing="ij")
            p_hw = float(P[H > A].sum()); p_tie = float(np.trace(P)); p_aw = float(P[H < A].sum())
            p_ml = p_hw + p_tie * mapping["s_so"]
            tot = np.zeros(2 * MAXG + 2)
            for h in range(MAXG):
                for a in range(MAXG):
                    tot[h + a] += P[h, a]
            cover = float(P[(H - A) >= 2].sum())
            out.append({"game_id": r.game_id, "p_ml_home": p_ml, "p_reg_home": p_hw,
                        "p_reg_tie": p_tie, "p_reg_away": p_aw, "tot_dist": tot,
                        "p_cover_home": cover, "lh": lh, "la": la})
            continue
        if thetas is not None and form is not None:
            f = form.get(r.game_id, {"F_net": 0.0, "F_share": 0.0, "F_vol": 0.0})
            adj_h = thetas[0] * f["F_net"] + thetas[1] * f["F_share"] + thetas[2] * f["F_vol"]
            adj_a = -thetas[0] * f["F_net"] - thetas[1] * f["F_share"] + thetas[2] * f["F_vol"]
            lh, la = lh * np.exp(adj_h), la * np.exp(adj_a)
        P = base_matrix(fit, lh, la)
        if variant in ("weibull", "xg"):
            P = apply_weibull(P, wb)
        s = settle(P, lh, la, mapping)
        s.update({"game_id": r.game_id, "lh": lh, "la": la})
        out.append(s)
    return out

def main():
    global TEAMS
    games = load_games()
    pool = games[(games.game_type == 2) & (games.season_year >= 2022)].copy()
    TEAMS = sorted(set(pool.home_id) | set(pool.away_id))
    print("teams:", len(TEAMS), "pool games:", len(pool))
    train0 = pool[pool.date < "2024-10-01"]
    valid = pool[(pool.date >= "2024-10-01") & (pool.season_year == 2024)]

    # ---- half-life selection on 2024-25 (static fit, mapped probs)
    hl_results = {}
    for hl in [120.0, 240.0, 480.0, np.inf]:
        fit = dc_fit(train0, hl, pd.Timestamp("2024-10-01"))
        lam_pairs = [(r.game_id, game_lambdas(fit, r.home_id, r.away_id, r.b2b_h, r.b2b_a)) for r in train0.itertuples()]
        mapping = fit_mapping(train0, lam_pairs)
        mats = [base_matrix(fit, *game_lambdas(fit, r.home_id, r.away_id, r.b2b_h, r.b2b_a)) for r in train0.itertuples()]
        wb = fit_weibull_boost(train0, mats, np.ones(len(train0)))
        preds = predict_window(fit, wb, mapping, valid, "weibull")
        ll_ml, ll_wdl = [], []
        vmap = valid.set_index("game_id")
        for p in preds:
            r = vmap.loc[p["game_id"]]
            ll_ml.append(ll_bin(p["p_ml_home"], r.home_win_final))
            probs = np.array([p["p_reg_home"], p["p_reg_tie"], p["p_reg_away"]])
            y = 0 if r.reg_h > r.reg_a else (1 if r.reg_h == r.reg_a else 2)
            ll_wdl.append(-np.log(np.clip(probs[y], 1e-9, 1)))
        hl_results[str(hl)] = {"ml_ll": float(np.mean(ll_ml)), "wdl_ll": float(np.mean(ll_wdl)),
                               "score": float(np.mean(ll_ml) + np.mean(ll_wdl))}
        print("HL", hl, hl_results[str(hl)])
    HL = float(min(hl_results, key=lambda k: hl_results[k]["score"])) if min(hl_results, key=lambda k: hl_results[k]["score"]) != "inf" else np.inf
    print("chosen half-life:", HL)

    # ---- xG form features + theta fit on 2024-25 monthly refits
    form, form_info = build_form_features(pool)
    print("form info:", form_info)
    checkpoints_2425 = pd.date_range("2024-10-01", "2025-04-01", freq="MS")
    preds_2425 = {}  # game_id -> settle dict (variant weibull, thetas=0)
    fits_2425 = {}
    for cp in checkpoints_2425:
        tr = pool[pool.date < cp]
        fit = dc_fit(tr, HL, cp)
        lam_pairs = [(r.game_id, game_lambdas(fit, r.home_id, r.away_id, r.b2b_h, r.b2b_a)) for r in tr.itertuples()]
        mapping = fit_mapping(tr, lam_pairs)
        mats = [base_matrix(fit, *game_lambdas(fit, r.home_id, r.away_id, r.b2b_h, r.b2b_a)) for r in tr.itertuples()]
        age = (cp - tr.date).dt.days.values.astype(float)
        wts = 0.5 ** (age / HL) if np.isfinite(HL) else np.ones(len(tr))
        wb = fit_weibull_boost(tr, mats, wts)
        nxt = checkpoints_2425[checkpoints_2425 > cp]
        end = nxt[0] if len(nxt) else pd.Timestamp("2025-05-01")
        win = valid[(valid.date >= cp) & (valid.date < end)]
        for p in predict_window(fit, wb, mapping, win, "weibull"):
            preds_2425[p["game_id"]] = (p, fit, wb, mapping)
        fits_2425[str(cp.date())] = (fit, wb, mapping)
    vmap = valid.set_index("game_id")
    def theta_objective(th):
        tot_ll = 0.0; n = 0
        for gid, (p0, fit, wb, mapping) in preds_2425.items():
            r = vmap.loc[gid]
            lh, la = p0["lh"], p0["la"]
            f = form.get(gid, {"F_net": 0.0, "F_share": 0.0, "F_vol": 0.0})
            lh2 = lh * np.exp(th[0] * f["F_net"] + th[1] * f["F_share"] + th[2] * f["F_vol"])
            la2 = la * np.exp(-th[0] * f["F_net"] - th[1] * f["F_share"] + th[2] * f["F_vol"])
            P = apply_weibull(base_matrix(fit, lh2, la2), wb)
            s = settle(P, lh2, la2, mapping)
            tot_ll += ll_bin(s["p_ml_home"], r.home_win_final)
            probs = np.array([s["p_reg_home"], s["p_reg_tie"], s["p_reg_away"]])
            y = 0 if r.reg_h > r.reg_a else (1 if r.reg_h == r.reg_a else 2)
            tot_ll += -np.log(np.clip(probs[y], 1e-9, 1))
            n += 1
        return tot_ll / max(n, 1)
    base_obj = theta_objective(np.zeros(3))
    tres = optimize.minimize(theta_objective, np.zeros(3), method="Nelder-Mead",
                             options={"maxiter": 200, "xatol": 1e-3, "fatol": 1e-5})
    thetas = tres.x if tres.fun < base_obj else np.zeros(3)
    print("thetas:", thetas, "obj gain vs 0:", base_obj - tres.fun)
    form_info["thetas"] = thetas.tolist()
    form_info["theta_obj_gain_2425"] = float(base_obj - tres.fun)

    # ---- grading window 2025-26: monthly refits, all variants
    hf = pd.read_csv(Path.home() / "workspace/beezy/nhl-closing-odds/nhl_2025_26_closing_odds.csv")
    def unacc(s):
        return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    if "game_id" in hf.columns:
        hf = hf.drop(columns=["game_id"])  # avoid collision with games_master id
    hf["home_team_n"] = hf.home_team.map(unacc); hf["away_team_n"] = hf.away_team.map(unacc)
    g25 = games[(games.season_year == 2025) & (games.game_type.isin([2, 3]))].copy()
    g25["home_name_n"] = g25.home_name.map(unacc); g25["away_name_n"] = g25.away_name.map(unacc)
    g25["date_s"] = g25.date.dt.strftime("%Y-%m-%d")
    joined = hf.merge(g25, left_on=["date_et", "home_team_n", "away_team_n"],
                      right_on=["date_s", "home_name_n", "away_name_n"], how="left", indicator=True)
    print("HF join rate:", (joined._merge == "both").mean(), "of", len(joined))
    test = g25[g25.game_id.isin(joined[joined._merge == "both"].game_id)].copy()
    test = test.sort_values("date")
    hf_by_gid = joined[joined._merge == "both"].set_index("game_id")

    # goals-engine baseline rates
    eng = pd.read_parquet(Path.home() / "workspace/beezy/res07-work/out/nhl_trained/pred_goals_xg_exp.parquet", engine="pyarrow")
    sk = pd.read_csv(NHLROOT / "skater_boxscores_master.csv", usecols=["game_id", "player_id", "team_id"])
    eng = eng.merge(sk, on=["game_id", "player_id"], how="inner")
    eng_team = eng.groupby(["game_id", "team_id"])["mu"].sum().rename("mu_team").reset_index()
    eng_map = {(r.game_id, r.team_id): r.mu_team for r in eng_team.itertuples()}
    tr_pool = pool[pool.date < "2025-10-01"]
    s_reg = float(tr_pool.reg_h.sum() + tr_pool.reg_a.sum()) / float(tr_pool.exso_h.sum() + tr_pool.exso_a.sum())
    form_info["engine_reg_share"] = s_reg

    checkpoints = pd.date_range("2025-10-01", "2026-06-01", freq="MS")
    variants = ["final", "const", "weibull", "xg", "engine"]
    rows = []
    fit_log = {}
    for cp in checkpoints:
        tr = games[(games.date < cp) & (games.season_year >= 2022) & (games.game_type.isin([2, 3]))]
        fit = dc_fit(tr, HL, cp)
        fitF = dc_fit(tr, HL, cp, target="final", use_tau=False)
        lam_pairs = [(r.game_id, game_lambdas(fit, r.home_id, r.away_id, r.b2b_h, r.b2b_a)) for r in tr.itertuples()]
        mapping = fit_mapping(tr, lam_pairs)
        mats = [base_matrix(fit, *game_lambdas(fit, r.home_id, r.away_id, r.b2b_h, r.b2b_a)) for r in tr.itertuples()]
        age = (cp - tr.date).dt.days.values.astype(float)
        wts = 0.5 ** (age / HL) if np.isfinite(HL) else np.ones(len(tr))
        wb = fit_weibull_boost(tr, mats, wts)
        nxt = checkpoints[checkpoints > cp]
        end = nxt[0] if len(nxt) else pd.Timestamp("2026-07-01")
        win = test[(test.date >= cp) & (test.date < end)]
        if not len(win): continue
        pred = {}
        pred["final"] = predict_window(fitF, wb, mapping, win, "final")
        pred["const"] = predict_window(fit, wb, mapping, win, "const")
        pred["weibull"] = predict_window(fit, wb, mapping, win, "weibull")
        pred["xg"] = predict_window(fit, wb, mapping, win, "xg", thetas=thetas, form=form)
        # engine baseline through the same mapping
        eng_rows = []
        for r in win.itertuples():
            mh = eng_map.get((r.game_id, r.home_id)); ma = eng_map.get((r.game_id, r.away_id))
            if mh is None or ma is None: continue
            lh, la = mh * s_reg, ma * s_reg
            P = base_matrix({**fit, "rho": 0.0}, lh, la)
            s = settle(P, lh, la, mapping)
            s.update({"game_id": r.game_id, "lh": lh, "la": la})
            eng_rows.append(s)
        pred["engine"] = eng_rows
        by_var = {v: {p["game_id"]: p for p in ps} for v, ps in pred.items()}
        for r in win.itertuples():
            hfr = hf_by_gid.loc[r.game_id]
            rec = {"game_id": r.game_id, "date": r.date, "season_type": hfr.season_type,
                   "home_win": int(r.home_win_final), "reg_h": int(r.reg_h), "reg_a": int(r.reg_a),
                   "final_total_exso": int(r.exso_h + r.exso_a),
                   "mkt_p_ml": float(hfr.close_home_win_prob), "mkt_line": float(hfr.close_total),
                   "mkt_p_over": float(hfr.close_over_prob), "mkt_p_cover": float(hfr.close_home_cover_prob),
                   "spread_home": float(hfr.close_spread_home)}
            for v in variants:
                p = by_var[v].get(r.game_id)
                if p is None:
                    rec[f"{v}_p_ml"] = np.nan; rec[f"{v}_p_over"] = np.nan
                    rec[f"{v}_p_reg_home"] = np.nan; rec[f"{v}_p_reg_tie"] = np.nan
                    rec[f"{v}_p_reg_away"] = np.nan; rec[f"{v}_p_cover"] = np.nan
                    continue
                over, under, push = p_over(p["tot_dist"], hfr.close_total)
                rec[f"{v}_p_ml"] = p["p_ml_home"]
                rec[f"{v}_p_over"] = over / max(over + under, 1e-12)
                rec[f"{v}_push"] = push
                rec[f"{v}_p_reg_home"] = p["p_reg_home"]; rec[f"{v}_p_reg_tie"] = p["p_reg_tie"]
                rec[f"{v}_p_reg_away"] = p["p_reg_away"]; rec[f"{v}_p_cover"] = p["p_cover_home"]
            rows.append(rec)
        fit_log[str(cp.date())] = {"n_train": int(len(tr)), "rho": fit["rho"],
                                   "b_att": fit["b_att"], "b_con": fit["b_con"],
                                   "weibull_k": wb["k"], "kw": wb["kw"], "lw": wb["lw"],
                                   "tie_target": wb["tie_target"], "gamma": mapping["gamma"],
                                   "s_so": mapping["s_so"], "q_overall": mapping["q_overall"]}
        print("checkpoint", cp.date(), "train", len(tr), "window games", len(win))
    G = pd.DataFrame(rows)
    G.to_parquet(OUT / "nhl_graded.parquet", index=False)

    # ---- grading
    def grade_block(df, label):
        y = df.home_win.values
        res = {"label": label, "n": int(len(df))}
        mkt_ll = ll_bin(df.mkt_p_ml.values, y)
        res["market"] = {"ml_ll": float(mkt_ll.mean()), "ece": ece_score(df.mkt_p_ml.values, y),
                         "slope": calib_slope(df.mkt_p_ml.values, y)[0],
                         "bias_pp": float(100 * (df.mkt_p_ml.mean() - y.mean()))}
        over_y = (df.final_total_exso > df.mkt_line).astype(float).values
        push_m = (df.final_total_exso == df.mkt_line).values
        res["market"]["total_ll_push_excl"] = float(ll_bin(df.mkt_p_over.values[~push_m], over_y[~push_m]).mean())
        res["n_push"] = int(push_m.sum())
        for v in variants:
            sub = df[df[f"{v}_p_ml"].notna()]
            yy = sub.home_win.values
            ll = ll_bin(sub[f"{v}_p_ml"].values, yy)
            entry = {"n": int(len(sub)), "ml_ll": float(ll.mean()),
                     "ece": ece_score(sub[f"{v}_p_ml"].values, yy),
                     "slope": calib_slope(sub[f"{v}_p_ml"].values, yy)[0],
                     "bias_pp": float(100 * (sub[f"{v}_p_ml"].mean() - yy.mean())),
                     "paired_ml_vs_market": boot_paired(mkt_ll[df[f"{v}_p_ml"].notna().values] - ll),
                     }
            oy = (sub.final_total_exso > sub.mkt_line).astype(float).values
            pm = (sub.final_total_exso == sub.mkt_line).values
            if (~pm).sum() > 0:
                entry["total_ll"] = float(ll_bin(sub[f"{v}_p_over"].values[~pm], oy[~pm]).mean())
                mkt_t = ll_bin(sub.mkt_p_over.values[~pm], oy[~pm])
                entry["paired_total_vs_market"] = boot_paired(mkt_t - ll_bin(sub[f"{v}_p_over"].values[~pm], oy[~pm]))
            probs = np.column_stack([sub[f"{v}_p_reg_home"], sub[f"{v}_p_reg_tie"], sub[f"{v}_p_reg_away"]])
            yv = np.where(sub.reg_h > sub.reg_a, 0, np.where(sub.reg_h == sub.reg_a, 1, 2))
            entry["reg_wdl_ll"] = float(-np.log(np.clip(probs[np.arange(len(sub)), yv], 1e-9, 1)).mean())
            entry["cover_ll"] = float(ll_bin(sub[f"{v}_p_cover"].values,
                                             (sub.reg_h - sub.reg_a >= 2).astype(float).values).mean()) if v != "engine" else None
            res[v] = entry
        # blend uplift of full model (xg) with market, logit space
        sub = df[df.xg_p_ml.notna()]
        yy = sub.home_win.values
        def logit(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
        def sig(z): return 1 / (1 + np.exp(-z))
        bl = {}
        for w in np.arange(0.05, 0.65, 0.05):
            pb = sig(w * logit(sub.xg_p_ml.values) + (1 - w) * logit(sub.mkt_p_ml.values))
            bl[round(float(w), 2)] = boot_paired(ll_bin(sub.mkt_p_ml.values, yy) - ll_bin(pb, yy), B=1000)
        res["blend_xg_with_market"] = bl
        return res

    results = {"half_life_validation": hl_results, "chosen_half_life_days": HL,
               "form": form_info, "fit_log": fit_log,
               "hf_join": {"hf_games": int(len(hf)), "joined": int((joined._merge == 'both').sum())},
               "blocks": {}}
    results["blocks"]["all"] = grade_block(G, "all")
    results["blocks"]["regular"] = grade_block(G[G.season_type == "regular"], "regular")
    results["blocks"]["postseason"] = grade_block(G[G.season_type == "postseason"], "postseason")
    G["month"] = pd.to_datetime(G.date).dt.strftime("%Y-%m")
    results["blocks"]["by_month"] = {m: grade_block(g, m) for m, g in G.groupby("month")}
    (OUT / "nhl_metrics.json").write_text(json.dumps(results, indent=1, default=str))

    a = results["blocks"]["all"]
    row = {"family": "MOD-NHL-GL-v1", "slot": "nhl_game_lines",
           "baseline_LL": a["market"]["ml_ll"], "treatment_LL": a["xg"]["ml_ll"],
           "paired_SE": a["xg"]["paired_ml_vs_market"]["se"],
           "slope_before": a["market"]["slope"], "slope_after": a["xg"]["slope"],
           "verdict": "see BUILD-REPORT.md"}
    (OUT / "nhl_kill_row.json").write_text(json.dumps(row, indent=1))
    print(json.dumps(a, indent=1, default=str)[:2500])
    print("STRICT-PRIOR: every graded game predicted by a checkpoint fit on games with date < checkpoint <= game date; xG trailing windows strictly prior games; era factor expanding on strictly prior games.")

if __name__ == "__main__":
    main()
