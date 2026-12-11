"""MOD-PER-v1: NBA sub-period lines (Q1 and 1H margins and totals).

Model: slice regressions of (margin, total) for Q1 and Q2 on T1 pre-game
priors (expected margin, expected total), plus shrunken team role
adjustments (home-role and away-role, fit window only), bivariate residual
distribution per slice (Normal vs Student-t chosen on fit-window
likelihood). 1H is Q1 + Q2 by construction (mean and covariance), so the
coherence constraint E[Margin_1H] = E[Margin_Q1] + E[Margin_Q2] holds
exactly. Calibration: 5-block out-of-fold Platt (logit) calibration for the
binary probability surfaces and an out-of-fold residual-sd scale for the
total distribution, both fit on the fit window only.

Baseline: proportional full-game scaling. Mean = prior mean / 4 (Q1) or
/ 2 (1H); covariance = full-game residual covariance (fit window) scaled
by possession count, i.e. variance divided by 4 or 2 (sd by sqrt), per
the ruling's own "scaled to 12-minute and 24-minute possession counts"
language; Normal family. A literal divide-the-distribution-by-4-or-2
baseline (variance / 16 or / 4) is also computed and reported as a
secondary, weaker baseline; bars are judged against the primary.

Grading (holdout >= 2024-10-01, fit < 2024-10-01, regular season only):
- margin slices: binary log loss of P(slice margin > 0), continuity
  corrected at +0.5.
- total slices: discrete log loss of P(slice total = realized integer)
  from the fitted marginal, identical discretization for model and
  baseline; plus a binary over surface at the floor of the baseline mean
  for ECE / slope.
Bars per slice and pooled: LL improvement >= 0.0040 nats, ECE < 0.025,
calibration slope in [0.90, 1.10].
"""
import json
import resource
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats, optimize

ROOT = Path.home() / "workspace/beezy/mod-per-v1"
PBP_DIR = Path.home() / "workspace/beezy/mod-tps-v1/data"
TABLES = Path.home() / "workspace/beezy/engine-build/tables"
CUTOFF = pd.Timestamp("2024-10-01")
EPS = 1e-12
rng = np.random.default_rng(20261202)


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- PBP slices
def derive_period_scores():
    cache = ROOT / "data/period_scores.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    frames = []
    for yr in (2023, 2024, 2025, 2026):
        p = PBP_DIR / f"play_by_play_{yr}.parquet"
        df = pd.read_parquet(p, columns=["game_id", "period_number",
                                         "away_score", "home_score",
                                         "game_date"])
        log(f"PBP {yr}: {len(df)} plays, {df.game_id.nunique()} games")
        g = df.groupby("game_id")
        out = pd.DataFrame({
            "game_date_pbp": g["game_date"].first(),
            "n_periods": g["period_number"].max(),
        })
        for per, name in ((1, "q1"), (2, "h1"), (3, "q3")):
            sub = df[df.period_number == per]
            m = sub.groupby("game_id").agg(**{f"{name}_home": ("home_score", "max"),
                                              f"{name}_away": ("away_score", "max")})
            out = out.join(m)
        fin = g.agg(final_home=("home_score", "max"), final_away=("away_score", "max"))
        out = out.join(fin).reset_index()
        frames.append(out)
        del df
    ps = pd.concat(frames, ignore_index=True).drop_duplicates("game_id")
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "data").mkdir(exist_ok=True)
    ps.to_parquet(cache)
    return ps


def build_frame():
    ps = derive_period_scores()
    tg = pd.read_parquet(TABLES / "team_game.parquet")
    home = tg[tg.is_home].copy()
    home = home.rename(columns={"pts": "tg_home_pts", "opp_pts": "tg_away_pts",
                                "team_id": "home_team_id_tg"})
    home = home[["game_id", "game_date", "season", "season_type",
                 "home_team_id_tg", "tg_home_pts", "tg_away_pts", "margin",
                 "game_total", "in_quarantine"]]
    away = tg[~tg.is_home][["game_id", "team_id"]].rename(
        columns={"team_id": "away_team_id"})
    df = home.merge(away, on="game_id")
    n0 = len(df)
    # PBP game_id is the ESPN id space (401...); team_game uses NBA ids.
    # Crosswalk: match on (game_date, final home pts, final away pts).
    ps = ps.rename(columns={"game_date_pbp": "game_date",
                            "game_id": "espn_game_id"})
    ps["game_date"] = pd.to_datetime(ps["game_date"]).dt.normalize()
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.normalize()
    cand = df.merge(ps, on="game_date", how="inner")
    cand = cand[(cand.final_home == cand.tg_home_pts) &
                (cand.final_away == cand.tg_away_pts)]
    n_match = cand.groupby("game_id").size()
    unique_ids = n_match[n_match == 1].index
    ambiguous = int((n_match > 1).sum())
    df = cand[cand.game_id.isin(unique_ids)].copy()
    agree = len(df) / n0
    log(f"games {n0}; uniquely matched on date+finals {len(df)} "
        f"({agree:.4f}); ambiguous {ambiguous}; "
        f"unmatched {n0 - len(n_match)}")
    # period-alignment cross-check: team_game q3_pts is cumulative through
    # Q3 from the NBA feed; compare with the PBP end-of-Q3 score.
    away_q3 = tg[~tg.is_home][["game_id", "q3_pts"]].rename(
        columns={"q3_pts": "tg_q3_away"})
    hq3 = tg[tg.is_home][["game_id", "q3_pts"]].rename(
        columns={"q3_pts": "tg_q3_home"})
    df = df.merge(hq3, on="game_id").merge(away_q3, on="game_id")
    df["q3_agree"] = (df.q3_home == df.tg_q3_home) & \
                     (df.q3_away == df.tg_q3_away)
    df["q3_absdiff"] = (df.q3_home - df.tg_q3_home).abs() + \
                       (df.q3_away - df.tg_q3_away).abs()
    log(f"end-of-Q3 exact agreement on matched games: "
        f"{df.q3_agree.mean():.4f}; within 2 pts: "
        f"{(df.q3_absdiff <= 2).mean():.4f}")
    q3_rate = float(df.q3_agree.mean())
    # Drop only large Q3 mismatches (>6 pts combined): likely wrong
    # date+finals matches or corrupt period attribution. Small mismatches
    # are period-boundary scoring noise between the ESPN and NBA feeds.
    df = df[(df.q3_absdiff <= 6) & df.q1_home.notna() &
            df.h1_home.notna()].copy()
    log(f"games after Q3-agreement/completeness filter: {len(df)}")

    pr = pd.read_parquet(TABLES / "t1_game_priors.parquet")
    ph = pr[pr.is_home][["game_id", "team_id", "opp_team_id", "pts_pred",
                         "opp_pts_pred", "margin_mean"]].rename(
        columns={"team_id": "home_team_id", "opp_team_id": "away_team_id_p"})
    df = df.merge(ph, on="game_id", how="inner")
    df = df[df.season_type == "regular_season"].copy()
    df["exp_margin"] = df.margin_mean
    df["exp_total"] = df.pts_pred + df.opp_pts_pred
    for s, hp, ap in (("q1", "q1_home", "q1_away"), ("q2", None, None),
                      ("h1", "h1_home", "h1_away")):
        if s == "q2":
            df["q2_home"] = df.h1_home - df.q1_home
            df["q2_away"] = df.h1_away - df.q1_away
            hp, ap = "q2_home", "q2_away"
        df[f"{s}_margin"] = df[hp] - df[ap]
        df[f"{s}_total"] = df[hp] + df[ap]
    df["split"] = np.where(df.game_date < CUTOFF, "fit", "holdout")
    log(f"fit games {int((df.split=='fit').sum())}, "
        f"holdout games {int((df.split=='holdout').sum())}")
    return df, agree, q3_rate


# ---------------------------------------------------------------- model fit
SHRINK_K = 40.0


def _ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def fit_slice(d, s):
    """Fit one slice (q1 or q2) on frame d. Returns params dict."""
    X = np.column_stack([np.ones(len(d)), d.exp_total.values])
    bt = _ols(X, d[f"{s}_total"].values)
    Xm = np.column_stack([np.ones(len(d)), d.exp_margin.values])
    bm = _ols(Xm, d[f"{s}_margin"].values)
    base_t = X @ bt
    base_m = Xm @ bm
    res_t = d[f"{s}_total"].values - base_t
    res_m = d[f"{s}_margin"].values - base_m

    def shrunk_adj(values, keys):
        ser = pd.Series(values).groupby(pd.Series(keys).values).agg(["sum", "count"])
        adj = ser["sum"] / (ser["count"] + SHRINK_K)
        return adj.to_dict()

    adj = {
        "t_home": shrunk_adj(res_t, d.home_team_id.values),
        "t_away": shrunk_adj(res_t, d.away_team_id.values),
        "m_home": shrunk_adj(res_m, d.home_team_id.values),
        "m_away": shrunk_adj(res_m, d.away_team_id.values),
    }
    return {"bt": bt, "bm": bm, "adj": adj}


def predict_slice(d, s, par):
    bt, bm, adj = par["bt"], par["bm"], par["adj"]
    mu_t = bt[0] + bt[1] * d.exp_total.values
    mu_m = bm[0] + bm[1] * d.exp_margin.values
    ah = d.home_team_id.map(adj["t_home"]).fillna(0).values
    aa = d.away_team_id.map(adj["t_away"]).fillna(0).values
    mu_t = mu_t + 0.5 * (ah + aa)
    mh = d.home_team_id.map(adj["m_home"]).fillna(0).values
    ma = d.away_team_id.map(adj["m_away"]).fillna(0).values
    mu_m = mu_m + 0.5 * (mh + ma)
    return mu_m, mu_t


def residual_cov(d, pars):
    """Residual covariance per slice and Q1-Q2 cross covariance."""
    res = {}
    for s in ("q1", "q2"):
        mu_m, mu_t = predict_slice(d, s, pars[s])
        res[s] = np.column_stack([d[f"{s}_margin"].values - mu_m,
                                  d[f"{s}_total"].values - mu_t])
    cov = {s: np.cov(res[s].T) for s in res}
    cross = np.cov(res["q1"][:, 0], res["q2"][:, 0])[0, 1], \
        np.cov(res["q1"][:, 1], res["q2"][:, 1])[0, 1], \
        np.cov(res["q1"][:, 0], res["q2"][:, 1])[0, 1], \
        np.cov(res["q1"][:, 1], res["q2"][:, 0])[0, 1]
    cross_mat = np.array([[cross[0], cross[2]], [cross[3], cross[1]]])
    cov["h1"] = cov["q1"] + cov["q2"] + cross_mat + cross_mat.T
    return cov, res


def choose_family(resid, cov):
    """Normal vs Student-t by fit-window log likelihood (marginal pair)."""
    z = resid @ np.linalg.inv(np.linalg.cholesky(cov)).T
    ll_n = float(np.sum(stats.multivariate_normal.logpdf(resid, cov=cov)))
    best = (ll_n, "normal", None)
    for dfree in (4, 5, 6, 8, 10, 14, 20, 30):
        scale = cov * (dfree - 2) / dfree
        ll_t = float(np.sum(stats.multivariate_t.logpdf(
            resid, df=dfree, shape=scale)))
        if ll_t > best[0]:
            best = (ll_t, "t", dfree)
    return best  # (ll, family, df)


class Dist:
    def __init__(self, cov, family, dfree):
        self.cov = cov
        self.family = family
        self.df = dfree
        if family == "t":
            self.scale = cov * (dfree - 2) / dfree
        else:
            self.scale = cov

    def cdf_m(self, x, mu_m, sd_scale=1.0):
        sd = np.sqrt(self.cov[0, 0]) * sd_scale
        if self.family == "t":
            return stats.t.cdf((x - mu_m) / (sd * np.sqrt((self.df - 2) / self.df)),
                               self.df)
        return stats.norm.cdf((x - mu_m) / sd)

    def cdf_t(self, x, mu_t, sd_scale=1.0):
        sd = np.sqrt(self.cov[1, 1]) * sd_scale
        if self.family == "t":
            return stats.t.cdf((x - mu_t) / (sd * np.sqrt((self.df - 2) / self.df)),
                               self.df)
        return stats.norm.cdf((x - mu_t) / sd)


def platt_fit(p, y):
    z = np.log(np.clip(p, 1e-9, 1 - 1e-9) / (1 - np.clip(p, 1e-9, 1 - 1e-9)))

    def nll(ab):
        a, b = ab
        q = 1 / (1 + np.exp(-(a + b * z)))
        q = np.clip(q, EPS, 1 - EPS)
        return -np.sum(y * np.log(q) + (1 - y) * np.log(1 - q))

    r = optimize.minimize(nll, [0.0, 1.0], method="Nelder-Mead")
    return r.x


def platt_apply(p, ab):
    z = np.log(np.clip(p, 1e-9, 1 - 1e-9) / (1 - np.clip(p, 1e-9, 1 - 1e-9)))
    return 1 / (1 + np.exp(-(ab[0] + ab[1] * z)))


def calib_slope(p, y):
    z = np.log(np.clip(p, 1e-9, 1 - 1e-9) / (1 - np.clip(p, 1e-9, 1 - 1e-9)))

    def nll(ab):
        a, b = ab
        q = np.clip(1 / (1 + np.exp(-(a + b * z))), EPS, 1 - EPS)
        return -np.sum(y * np.log(q) + (1 - y) * np.log(1 - q))

    r = optimize.minimize(nll, [0.0, 1.0], method="Nelder-Mead")
    return float(r.x[1]), float(r.x[0])


def ece(p, y, bins=10):
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -1e-9, 1 + 1e-9
    tot = 0.0
    for i in range(bins):
        m = (p > edges[i]) & (p <= edges[i + 1])
        if m.sum() > 0:
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)


def bin_ll(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# ---------------------------------------------------------------- main
def main():
    df, agree, q3_rate = build_frame()
    fit = df[df.split == "fit"].copy()
    hold = df[df.split == "holdout"].copy()
    assert fit.game_date.max() < CUTOFF <= hold.game_date.min(), "time split leak"

    # full-game residual dispersion (fit window) for the baseline
    res_fg = np.column_stack([fit.margin.values - fit.exp_margin.values,
                              fit.game_total.values - fit.exp_total.values])
    cov_fg = np.cov(res_fg.T)
    log(f"full-game residual cov: {cov_fg.tolist()}")

    # ---- OOF calibration on fit window (5 chronological blocks)
    fit_sorted = fit.sort_values("game_date").reset_index(drop=True)
    blocks = np.array_split(np.arange(len(fit_sorted)), 5)
    oof = {s: {"pm": [], "po": [], "ym": [], "yo": []}
           for s in ("q1", "h1")}
    sd_grid = np.round(np.arange(0.80, 1.251, 0.025), 3)
    oof_tot_nll = {s: np.zeros(len(sd_grid)) for s in ("q1", "h1")}
    for b in blocks:
        tr = fit_sorted.drop(index=b)
        te = fit_sorted.loc[b]
        pars = {s: fit_slice(tr, s) for s in ("q1", "q2")}
        covs, _ = residual_cov(tr, pars)
        fam = {}
        _, res_tr = residual_cov(tr, pars)
        for s in ("q1", "q2"):
            fam[s] = choose_family(res_tr[s], covs[s])
        dists = {}
        for s in ("q1", "q2"):
            dists[s] = Dist(covs[s], fam[s][1], fam[s][2])
        mu = {}
        for s in ("q1", "q2"):
            mu[s] = predict_slice(te, s, pars[s])
        mu["h1"] = (mu["q1"][0] + mu["q2"][0], mu["q1"][1] + mu["q2"][1])
        # 1H dist: use q1 family choice as approximation family, cov from covs['h1']
        dists["h1"] = Dist(covs["h1"], fam["q1"][1], fam["q1"][2])
        for s, div in (("q1", 4.0), ("h1", 2.0)):
            d = dists[s]
            pm = 1 - d.cdf_m(0.5, mu[s][0])
            line = np.floor(te.exp_total.values / div)
            po = 1 - d.cdf_t(line + 0.5, mu[s][1], 1.05)
            oof[s]["pm"].append(pm)
            oof[s]["ym"].append((te[f"{s}_margin"].values > 0).astype(float))
            oof[s]["po"].append(po)
            oof[s]["yo"].append((te[f"{s}_total"].values > line).astype(float))
    calib = {}
    for s in ("q1", "h1"):
        pm = np.concatenate(oof[s]["pm"])
        ym = np.concatenate(oof[s]["ym"])
        po = np.concatenate(oof[s]["po"])
        yo = np.concatenate(oof[s]["yo"])
        calib[s] = {"platt_margin": platt_fit(pm, ym).tolist(),
                    "platt_total_over": platt_fit(po, yo).tolist(),
                    "over_line_rule": "floor(prior expected total / divisor)"}
    log(f"OOF platt margin: { {k: v['platt_margin'] for k, v in calib.items()} }")
    log(f"OOF platt over: { {k: v['platt_total_over'] for k, v in calib.items()} }")

    # ---- final fit on full fit window
    pars = {s: fit_slice(fit, s) for s in ("q1", "q2")}
    covs, res_fit = residual_cov(fit, pars)
    fam = {s: choose_family(res_fit[s], covs[s]) for s in ("q1", "q2")}
    dists = {s: Dist(covs[s], fam[s][1], fam[s][2]) for s in ("q1", "q2")}
    dists["h1"] = Dist(covs["h1"], fam["q1"][1], fam["q1"][2])
    log(f"families: { {s: (fam[s][1], fam[s][2]) for s in fam} }")
    mu_fit = {s: predict_slice(fit, s, pars[s]) for s in ("q1", "q2")}

    # total sd scale: choose on fit-window in-sample discrete LL is optimistic;
    # use OOF-style split-half: fit on first half, scale on second half and
    # vice versa, average the chosen scales (documented in report).
    scales = {}
    halves = np.array_split(np.arange(len(fit_sorted)), 2)
    chosen = []
    for a, b in ((halves[0], halves[1]), (halves[1], halves[0])):
        tr = fit_sorted.loc[a]
        te = fit_sorted.loc[b]
        pp = {s: fit_slice(tr, s) for s in ("q1", "q2")}
        cc, rr = residual_cov(tr, pp)
        ff = {s: choose_family(rr[s], cc[s]) for s in ("q1", "q2")}
        dd = {s: Dist(cc[s], ff[s][1], ff[s][2]) for s in ("q1", "q2")}
        dd["h1"] = Dist(cc["h1"], ff["q1"][1], ff["q1"][2])
        mm = {s: predict_slice(te, s, pp[s]) for s in ("q1", "q2")}
        mm["h1"] = (mm["q1"][0] + mm["q2"][0], mm["q1"][1] + mm["q2"][1])
        row = {}
        for s in ("q1", "h1"):
            y = te[f"{s}_total"].values
            nlls = []
            for sc in sd_grid:
                p = dd[s].cdf_t(y + 0.5, mm[s][1], sc) - \
                    dd[s].cdf_t(y - 0.5, mm[s][1], sc)
                nlls.append(-np.sum(np.log(np.clip(p, EPS, 1))))
            row[s] = float(sd_grid[int(np.argmin(nlls))])
        chosen.append(row)
    for s in ("q1", "h1"):
        scales[s] = float(np.mean([c[s] for c in chosen]))
    log(f"total sd scales (split-half OOF): {scales}")

    # ---- holdout predictions
    mu_h = {s: predict_slice(hold, s, pars[s]) for s in ("q1", "q2")}
    mu_h["h1"] = (mu_h["q1"][0] + mu_h["q2"][0], mu_h["q1"][1] + mu_h["q2"][1])
    rows = []
    metrics = {}
    ll_diff_terms = {}
    for s, div in (("q1", 4.0), ("h1", 2.0)):
        d = dists[s]
        cov_b = cov_fg / div  # possession-count variance scaling (primary)
        sd_bm, sd_bt = np.sqrt(cov_b[0, 0]), np.sqrt(cov_b[1, 1])
        cov_lit = cov_fg / (div ** 2)  # literal divide-by-4/2 (secondary)
        sd_lm, sd_lt = np.sqrt(cov_lit[0, 0]), np.sqrt(cov_lit[1, 1])
        mu_m, mu_t = mu_h[s]
        bm_mu_m = hold.exp_margin.values / div
        bm_mu_t = hold.exp_total.values / div
        ymarg = hold[f"{s}_margin"].values
        ytot = hold[f"{s}_total"].values
        # model margin win prob (Platt calibrated)
        pm_raw = 1 - d.cdf_m(0.5, mu_m)
        pm = platt_apply(pm_raw, calib[s]["platt_margin"])
        pb = 1 - stats.norm.cdf((0.5 - bm_mu_m) / sd_bm)
        ym = (ymarg > 0).astype(float)
        ll_m_margin = bin_ll(pm, ym)
        ll_b_margin = bin_ll(pb, ym)
        # model total discrete LL (sd scaled)
        p_mod = np.clip(d.cdf_t(ytot + 0.5, mu_t, scales[s]) -
                        d.cdf_t(ytot - 0.5, mu_t, scales[s]), EPS, 1)
        p_bas = np.clip(stats.norm.cdf((ytot + 0.5 - bm_mu_t) / sd_bt) -
                        stats.norm.cdf((ytot - 0.5 - bm_mu_t) / sd_bt), EPS, 1)
        ll_m_tot = float(-np.mean(np.log(p_mod)))
        ll_b_tot = float(-np.mean(np.log(p_bas)))
        pb_lit = 1 - stats.norm.cdf((0.5 - bm_mu_m) / sd_lm)
        p_bas_lit = np.clip(stats.norm.cdf((ytot + 0.5 - bm_mu_t) / sd_lt) -
                            stats.norm.cdf((ytot - 0.5 - bm_mu_t) / sd_lt),
                            EPS, 1)
        ll_b_margin_lit = bin_ll(pb_lit, ym)
        ll_b_tot_lit = float(-np.mean(np.log(p_bas_lit)))
        slope_raw, _ = calib_slope(pm_raw, ym)
        # total over surface at floor(baseline mean)
        line = np.floor(bm_mu_t)
        po_raw = 1 - d.cdf_t(line + 0.5, mu_t, scales[s])
        po = platt_apply(po_raw, calib[s]["platt_total_over"])
        po_b = 1 - stats.norm.cdf((line + 0.5 - bm_mu_t) / sd_bt)
        yo = (ytot > line).astype(float)
        slope_m, _ = calib_slope(pm, ym)
        slope_t, _ = calib_slope(po, yo)
        metrics[s] = {
            "n": int(len(hold)),
            "margin": {
                "model_LL": ll_m_margin, "baseline_LL": ll_b_margin,
                "improvement": ll_b_margin - ll_m_margin,
                "literal_baseline_LL": ll_b_margin_lit,
                "ECE": ece(pm, ym), "slope": slope_m,
                "slope_before_calibration": slope_raw,
                "bias": float(np.mean(pm - ym)),
                "baseline_ECE": ece(pb, ym),
            },
            "total": {
                "model_LL": ll_m_tot, "baseline_LL": ll_b_tot,
                "improvement": ll_b_tot - ll_m_tot,
                "literal_baseline_LL": ll_b_tot_lit,
                "ECE_over": ece(po, yo), "slope_over": slope_t,
                "bias_over": float(np.mean(po - yo)),
                "mean_err": float(np.mean(mu_t - ytot)),
                "baseline_mean_err": float(np.mean(bm_mu_t - ytot)),
            },
        }
        ll_diff_terms[f"{s}_margin"] = \
            (-(ym * np.log(np.clip(pb, EPS, 1 - EPS)) +
               (1 - ym) * np.log(np.clip(1 - pb, EPS, 1 - EPS)))) - \
            (-(ym * np.log(np.clip(pm, EPS, 1 - EPS)) +
               (1 - ym) * np.log(np.clip(1 - pm, EPS, 1 - EPS))))
        ll_diff_terms[f"{s}_total"] = (-np.log(p_bas)) - (-np.log(p_mod))
        for i, gid in enumerate(hold.game_id.values):
            rows.append({
                "game_id": int(gid), "slice": s,
                "slice_margin": float(ymarg[i]), "slice_total": float(ytot[i]),
                "model_mu_margin": float(mu_m[i]), "model_mu_total": float(mu_t[i]),
                "baseline_mu_margin": float(bm_mu_m[i]),
                "baseline_mu_total": float(bm_mu_t[i]),
                "model_p_margin_win": float(pm[i]),
                "baseline_p_margin_win": float(pb[i]),
                "model_p_total_exact": float(p_mod[i]),
                "baseline_p_total_exact": float(p_bas[i]),
                "model_p_over": float(po[i]), "baseline_p_over": float(po_b[i]),
                "over_line": float(line[i]),
            })
    graded = pd.DataFrame(rows)
    graded.to_parquet(ROOT / "outputs/graded_rows.parquet")

    # pooled LL: mean of the four slice scores (margin binary + total discrete)
    pooled = {}
    for kind in ("model", "baseline"):
        vals = []
        for s in ("q1", "h1"):
            vals.append(metrics[s]["margin"][f"{kind}_LL"])
            vals.append(metrics[s]["total"][f"{kind}_LL"])
        pooled[kind] = float(np.mean(vals))
    pooled["improvement"] = pooled["baseline"] - pooled["model"]

    # paired bootstrap (one row per game; resample games)
    n = len(hold)
    diffs = np.column_stack([ll_diff_terms[k] for k in
                             ("q1_margin", "q1_total", "h1_margin", "h1_total")])
    pooled_diff = diffs.mean(axis=1)
    boots = []
    for _ in range(2000):
        idx = rng.integers(0, n, n)
        boots.append(pooled_diff[idx].mean())
    boots = np.array(boots)
    boot = {"pooled_diff_mean": float(pooled_diff.mean()),
            "pooled_SE": float(boots.std()),
            "pooled_CI95": [float(np.quantile(boots, 0.025)),
                            float(np.quantile(boots, 0.975))]}
    per_slice_boot = {}
    for j, k in enumerate(("q1_margin", "q1_total", "h1_margin", "h1_total")):
        b = np.array([diffs[rng.integers(0, n, n), j].mean() for _ in range(500)])
        per_slice_boot[k] = {"diff": float(diffs[:, j].mean()),
                             "SE": float(b.std())}
    log(f"pooled improvement {pooled['improvement']:.4f} boot {boot}")

    def bar_slice(s):
        m = metrics[s]
        return {
            "margin_LL_pass": m["margin"]["improvement"] >= 0.0040,
            "total_LL_pass": m["total"]["improvement"] >= 0.0040,
            "margin_ECE_pass": m["margin"]["ECE"] < 0.025,
            "total_ECE_pass": m["total"]["ECE_over"] < 0.025,
            "margin_slope_pass": 0.90 <= m["margin"]["slope"] <= 1.10,
            "total_slope_pass": 0.90 <= m["total"]["slope_over"] <= 1.10,
        }

    bars = {s: bar_slice(s) for s in ("q1", "h1")}
    bars["pooled_LL_pass"] = pooled["improvement"] >= 0.0040
    all_pass = all(all(v.values()) for v in bars.values() if isinstance(v, dict)) \
        and bars["pooled_LL_pass"]
    any_ll = any(metrics[s][k]["improvement"] >= 0.0040
                 for s in ("q1", "h1") for k in ("margin", "total"))
    verdict = "PASS" if all_pass else ("PARTIAL" if any_ll else "KILL")

    fitted = {
        "slice_regressions": {
            s: {"total_beta_intercept_slope": pars[s]["bt"].tolist(),
                "margin_beta_intercept_slope": pars[s]["bm"].tolist(),
                "family": [fam[s][1], fam[s][2]],
                "cov": covs[s].tolist()}
            for s in ("q1", "q2")},
        "h1_cov": covs["h1"].tolist(),
        "full_game_residual_cov": cov_fg.tolist(),
        "calibration": calib, "total_sd_scales": scales,
        "team_adj_counts": {s: {k: len(v) for k, v in pars[s]["adj"].items()}
                            for s in pars},
        "shrink_K": SHRINK_K,
        "coherence": "1H mean and covariance built as Q1+Q2 sums; "
                     "E[Margin_1H] = E[Margin_Q1] + E[Margin_Q2] exactly.",
    }
    (ROOT / "outputs/fitted_params.json").write_text(json.dumps(fitted, indent=1))

    out = {
        "lane": "MOD-PER-v1 (MOD-13) NBA sub-period lines",
        "scope": "NBA only, regular season, Q1 and 1H margins and totals",
        "fit_window": f"games before {CUTOFF.date()}: {int((df.split=='fit').sum())}",
        "holdout": f"games on/after {CUTOFF.date()}: {int((df.split=='holdout').sum())}",
        "pbp_team_game_final_agreement_rate": agree,
        "pbp_team_game_q3_agreement_rate": q3_rate,
        "metrics_by_slice": metrics, "pooled_LL": pooled,
        "bootstrap": boot, "per_slice_bootstrap": per_slice_boot,
        "bars": bars, "verdict": verdict,
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
    }
    (ROOT / "outputs/metrics.json").write_text(json.dumps(out, indent=1))

    ledger = [{
        "slot": "MOD-PER-v1 pooled (Q1 margin, Q1 total, 1H margin, 1H total)",
        "baseline_LL": pooled["baseline"], "treatment_LL": pooled["model"],
        "paired_SE": boot["pooled_SE"],
        "slope_before": float(np.mean(
            [metrics[s]["margin"]["slope_before_calibration"]
             for s in ("q1", "h1")])),
        "slope_after": float(np.mean([metrics[s]["margin"]["slope"]
                                       for s in ("q1", "h1")])),
        "verdict": verdict,
        "baseline": "proportional full-game scaling (prior mean / 4 or / 2 and fit-window "
                    "full-game residual covariance divided by 4 or 2, possession-count variance scaling)",
        "improvement_nats": pooled["improvement"],
        "per_slice": {f"{s}_{k}": {
            "baseline_LL": metrics[s][k]["baseline_LL"],
            "treatment_LL": metrics[s][k]["model_LL"],
            "improvement": metrics[s][k]["improvement"]}
            for s in ("q1", "h1") for k in ("margin", "total")},
    }]
    (ROOT / "outputs/kill_ledger_row.json").write_text(json.dumps(ledger, indent=1))
    log(f"VERDICT {verdict}; pooled model {pooled['model']:.4f} "
        f"baseline {pooled['baseline']:.4f}")
    log(f"peak RSS MB {out['peak_rss_mb']:.0f}")


if __name__ == "__main__":
    main()
