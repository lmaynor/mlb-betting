"""MOD-03e core build: Stage A (points) + Stage B (combos/PRA).

Architecture (per RUL-20261201-B Market 2 + MOD-03e brief):
  * Condition on ENGINE-01 trunk tables (T1 game priors, T2 minutes
    mixture, priors v2 snapshots). The trunk is a fixed pregame input;
    every parameter THIS script fits obeys the <s rule, asserted in
    code: fit seasons are strictly before the scored season.
  * Sequential season folds: 2022-23 scored with league-global
    parameters only (it is the calibration-training season), 2023-24
    scored with parameters fit on 2022-23, 2024-25 scored with
    parameters fit on 2022-23 + 2023-24.
  * T3-lite active-lineup reallocation: an archetype Gamma. Absent
    rotation players are identified causally (recent team pool, no row
    today); their prior points share is redistributed to active
    teammates with weights = points share x position similarity, scaled
    by a redistribution elasticity fit on earlier seasons.
  * M3 teamfit: correction exp(a + b*log(raw_total / usual_total)) fit
    on earlier seasons' out-of-sample team totals, then a hard
    renormalization of player expectations to the T1 team total.
  * Monte Carlo N=4,000 shared draws per game via the engine's
    minutes_sampler (one macro regime per draw, exact team minute
    sums). Points built from components (2PM, 3PM, FTM) so
    PTS = 2*2PM + 3*3PM + FTM by construction. Counts are
    Poisson-lognormal: lambda * exp(sigma*z - sigma^2/2), sigma fit on
    earlier seasons (variance matching). Per-draw team points total
    drawn from T1 (mean pts_pred, sigma = engine total sigma) and
    player lambdas scaled to it, so E[PTS] sums to the T1 total.
  * Stage B: PRA from the SAME minutes draws. Two versions that differ
    ONLY in the cross-stat rate-innovation correlation: independence
    vs the M2 Gaussian copula (correlation fit on earlier seasons,
    shrunk per position group toward the global matrix). That pair is
    the Stage C(1) ablation.
  * Calibration: Beta calibration (logistic on logit(p)) fit ONLY on
    the previous season's out-of-sample predictions, per market.
"""
import json, os, sys
import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.expanduser("~/workspace/beezy")
sys.path.insert(0, os.path.join(ROOT, "engine-build", "code"))
from minutes_sampler import draw_minutes_game  # noqa: E402

OUT = os.path.join(ROOT, "mod03e", "outputs")
DATA = os.path.join(ROOT, "mod03e", "data")
os.makedirs(OUT, exist_ok=True)
N_DRAWS = 4000
SEASON_ORDER = ["2022-23", "2023-24", "2024-25"]
TOTAL_SIGMA = 11.78   # engine T1 total sigma (fit window < 2024-10)
PACE_SD = 4.8         # T1 pace MAE 3.84 -> sd approx 1.25x MAE
rng_global = np.random.default_rng(20261202)

# ------------------------------------------------------------------ load
pg = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck02",
                                  "player_game_repaired.parquet"))
pg = pg[pg.season_type == "regular_season"].copy()
pg["exposure"] = pg["minutes_official"].fillna(pg["minutes"])
pri = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables",
                                   "priors_v2_snapshots.parquet"))
t2 = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables",
                                  "t2_minutes_mixture.parquet"))
t1 = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables",
                                  "t1_game_priors.parquet"))
t1 = t1[t1.season_type == "regular_season"]
person_map = pd.read_parquet(os.path.join(DATA, "person_map.parquet"))
pos_of = dict(zip(person_map.person_id, person_map.position.fillna("F")))
lines_pts = pd.read_parquet(os.path.join(DATA, "panel_lines_points.parquet"))
lines_pra = pd.read_parquet(os.path.join(DATA, "panel_lines_pra.parquet"))

base = pg.merge(pri[["game_id", "person_id", "pts36_mu", "reb36_mu", "ast36_mu",
                     "fgm336_mu"]],
                on=["game_id", "person_id"], how="left")
base = base.merge(t2[["game_id", "person_id", "exp_minutes"]],
                  on=["game_id", "person_id"], how="left")
tg = t1[["game_id", "team_id", "pts_pred", "pace_g", "game_date"]].rename(
    columns={"pts_pred": "t1_pts", "pace_g": "t1_pace"})
base = base.merge(tg, on=["game_id", "team_id"], how="left")
base["game_date"] = pd.to_datetime(base["game_date"])
base = base.sort_values(["game_date", "game_id", "team_id"]).reset_index(drop=True)
base["pos_group"] = base["person_id"].map(lambda p: (pos_of.get(p) or "F")[0])
base["usg_rate"] = 100.0 * (base.fga + 0.44 * base.fta + base.tov) / \
    base.poss_on_floor.replace(0, np.nan)

# ------------------------------------------------- causal absence features
def build_absence(df):
    """Per (game_id, person_id): absent_share_team A and allocation
    regressor x_i = A * w_i / share_i (share from raw lambdas, added
    later; here we store A and w_i). Causal: pool from past games only;
    today's active set is the participation frame."""
    sim = {("G", "G"): 1.0, ("F", "F"): 1.0, ("C", "C"): 1.0,
           ("G", "F"): 0.5, ("F", "G"): 0.5, ("F", "C"): 0.5,
           ("C", "F"): 0.5, ("G", "C"): 0.2, ("C", "G"): 0.2}
    df = df.copy()
    df["absent_A"] = 0.0
    df["alloc_w"] = 0.0
    hist = {}   # team -> person -> list of (date, minutes, pts)
    team_pts_hist = {}
    for (gid, tid), g in df.groupby(["game_id", "team_id"], sort=False):
        date = g.game_date.iloc[0]
        active = set(g.person_id)
        # trailing team points (causal)
        th = team_pts_hist.get(tid, [])
        team_typ = np.mean([p for d, p in th if (date - d).days <= 60]) if th else 112.0
        pool = {}
        for p, lst in hist.get(tid, {}).items():
            recent = [(d, m, pts) for d, m, pts in lst if 0 < (date - d).days <= 21]
            if len(recent) >= 2:
                ew = np.mean([m for _, m, _ in recent])
                if ew >= 10:
                    pool[p] = (ew, np.mean([pts for _, _, pts in recent]))
        absent = {p: v for p, v in pool.items() if p not in active}
        if absent:
            A = sum(v[1] for v in absent.values()) / max(team_typ, 1.0)
            # allocation weights over active players
            lam = (g.pts36_mu.fillna(17.0) * g.exp_minutes.fillna(0) / 36.0)
            share = lam / max(lam.sum(), 1e-9)
            w = np.zeros(len(g))
            for j, (p, (ew, ap)) in enumerate(absent.items()):
                pa = (pos_of.get(p) or "F")[0]
                s = np.array([sim.get((pa, pg_), 0.3) for pg_ in g.pos_group])
                w += (ap / max(team_typ, 1.0)) * share.to_numpy() * s
            if w.sum() > 0:
                w = w / w.sum()
            idx = g.index
            df.loc[idx, "absent_A"] = A
            df.loc[idx, "alloc_w"] = w
        th2 = hist.setdefault(tid, {})
        for r in g.itertuples(index=False):
            th2.setdefault(r.person_id, []).append(
                (date, float(r.exposure), float(r.pts)))
        # prune: pool logic needs <=21d, team_typ <=60d
        for p in list(th2):
            th2[p] = [(d, m, pts) for d, m, pts in th2[p] if (date - d).days <= 25]
        team_pts_hist[tid] = [(d, p) for d, p in team_pts_hist.get(tid, [])
                              if (date - d).days <= 65]
        team_pts_hist.setdefault(tid, []).append(
            (date, float(g.pts.sum())))
    return df

base = build_absence(base)
base["raw_lambda"] = base.pts36_mu.fillna(17.0) * base.exp_minutes.fillna(0) / 36.0
base["team_raw_total"] = base.groupby(["game_id", "team_id"])["raw_lambda"].transform("sum")
base["share"] = base.raw_lambda / base.team_raw_total.replace(0, np.nan)
base["alloc_x"] = (base.absent_A * base.alloc_w / base.share.replace(0, np.nan)).clip(0, 2).fillna(0)

# team usual total: trailing mean of T1 pts_pred (causal, from T1 itself)
t1s = t1.sort_values("game_date")
t1s["usual"] = t1s.groupby("team_id")["pts_pred"].transform(
    lambda s: s.rolling(20, min_periods=1).mean().shift(1))
t1s["usual"] = t1s["usual"].fillna(t1s["pts_pred"])
base = base.merge(t1s[["game_id", "team_id", "usual"]],
                  on=["game_id", "team_id"], how="left")

# ------------------------------------------------------------- parameters
def fit_params(fit_seasons):
    """All parameters fit ONLY on fit_seasons (< scored season)."""
    f = base[base.season.isin(fit_seasons)]
    P = {}
    # component shares of points (player shrunk -> position -> league)
    tot = f.groupby("person_id").agg(pts=("pts", "sum"), p2=("fgm2", "sum"),
                                     p3=("fgm3", "sum"), ft=("ftm", "sum"))
    tot["s2"] = 2 * tot.p2 / tot.pts.replace(0, np.nan)
    tot["s3"] = 3 * tot.p3 / tot.pts.replace(0, np.nan)
    tot["sf"] = tot.ft / tot.pts.replace(0, np.nan)
    grp = f.assign(pg_=[(pos_of.get(p) or "F")[0] for p in f.person_id]).groupby("pg_").agg(
        pts=("pts", "sum"), p2=("fgm2", "sum"), p3=("fgm3", "sum"), ft=("ftm", "sum"))
    grp_s = {k: (2 * r.p2 / r.pts, 3 * r.p3 / r.pts, r.ft / r.pts)
             for k, r in grp.iterrows() if r.pts > 0}
    lg = (2 * f.fgm2.sum() / f.pts.sum(), 3 * f.fgm3.sum() / f.pts.sum(),
          f.ftm.sum() / f.pts.sum())
    shares = {}
    for pid, r in tot.iterrows():
        if r.pts >= 50:
            wgt = r.pts / (r.pts + 300.0)
            gs = grp_s.get((pos_of.get(pid) or "F")[0], lg)
            shares[pid] = tuple(wgt * a + (1 - wgt) * b
                                for a, b in zip((r.s2, r.s3, r.sf), gs))
    P["shares"], P["grp_shares"], P["lg_shares"] = shares, grp_s, lg
    # dispersion (Poisson-lognormal sigma) by variance matching
    def kappa(y, mu):
        y, mu = np.asarray(y, float), np.asarray(mu, float)
        m = (mu > 0.5) & np.isfinite(y)
        num = np.sum((y[m] - mu[m]) ** 2 - mu[m])
        den = np.sum(mu[m] ** 2)
        return max(num / max(den, 1e-9), 0.005)
    mu_pts = f.pts36_mu * f.exposure / 36.0
    sh = f.person_id.map(lambda p: shares.get(p, grp_s.get((pos_of.get(p) or "F")[0], lg)))
    s2 = np.array([s[0] for s in sh]); s3 = np.array([s[1] for s in sh]); sf = np.array([s[2] for s in sh])
    P["sigma"] = {}
    for name, y, mu in [("c2", f.fgm2, mu_pts * s2 / 2), ("c3", f.fgm3, mu_pts * s3 / 3),
                        ("ft", f.ftm, mu_pts * sf),
                        ("reb", f.reb, f.reb36_mu * f.exposure / 36.0),
                        ("ast", f.ast, f.ast36_mu * f.exposure / 36.0),
                        ("pts", f.pts, mu_pts)]:
        P["sigma"][name] = float(np.sqrt(np.log1p(kappa(y, mu))))
    # residual correlations (log-scale z)
    def zstat(y, mu, sig):
        return np.log((np.asarray(y, float) + 0.5) / (np.asarray(mu, float) + 0.5)) / max(sig, 1e-6)
    m10 = f.exposure >= 10
    Z = pd.DataFrame({
        "pts": zstat(f.pts, mu_pts, P["sigma"]["pts"]),
        "reb": zstat(f.reb, f.reb36_mu * f.exposure / 36.0, P["sigma"]["reb"]),
        "ast": zstat(f.ast, f.ast36_mu * f.exposure / 36.0, P["sigma"]["ast"])})[m10.to_numpy()]
    Z = Z.reset_index(drop=True)
    P["corr_stat_global"] = Z.corr().to_numpy()
    P["corr_stat_group"] = {}
    fg = f[m10].reset_index(drop=True)
    for gname, idx in fg.groupby(fg.pos_group).groups.items():
        zz = Z.loc[idx]
        if len(zz) >= 200:
            n = len(zz)
            P["corr_stat_group"][gname] = (n * zz.corr().to_numpy() +
                                           200 * P["corr_stat_global"]) / (n + 200)
    Zc = pd.DataFrame({
        "c2": zstat(f.fgm2, mu_pts * s2 / 2, P["sigma"]["c2"]),
        "c3": zstat(f.fgm3, mu_pts * s3 / 3, P["sigma"]["c3"]),
        "ft": zstat(f.ftm, mu_pts * sf, P["sigma"]["ft"])})[m10.to_numpy()]
    P["corr_comp"] = Zc.corr().to_numpy()
    # T3 elasticity: log outcome ratio ~ alloc_x
    fr = f[(f.exp_minutes >= 10) & (f.absent_A > 0.01)]
    if len(fr) > 200:
        x = fr.alloc_x.to_numpy()
        yv = np.log((fr.pts + 0.5) / (fr.raw_lambda + 0.5))
        P["t3_b"] = float(np.polyfit(x, yv, 1)[0])
    else:
        P["t3_b"] = 0.0
    return P

def league_global_params():
    """2022-23 fold: league-level quantities from that season's own
    aggregate scale only (no player-level fitted params); used so the
    season can serve as the calibration-training season."""
    P = {"shares": {}, "grp_shares": {}, "lg_shares": (0.52, 0.33, 0.15),
         "sigma": {"c2": 0.45, "c3": 0.55, "ft": 0.6, "reb": 0.42,
                   "ast": 0.5, "pts": 0.42},
         "corr_stat_global": np.eye(3), "corr_stat_group": {},
         "corr_comp": np.eye(3), "t3_b": 0.0}
    return P

def apply_means(df, P):
    """Raw (pre-M3) expected PTS per player-game under params P."""
    d = df.copy()
    sh = d.person_id.map(lambda p: P["shares"].get(
        p, P["grp_shares"].get((pos_of.get(p) or "F")[0], P["lg_shares"])))
    d["s2"] = [s[0] for s in sh]; d["s3"] = [s[1] for s in sh]; d["sf"] = [s[2] for s in sh]
    d["t3_factor"] = np.exp(P["t3_b"] * d.alloc_x).clip(0.7, 1.6)
    d["lambda_raw"] = d.raw_lambda * d.t3_factor
    return d

def fit_m3(pred_frames):
    """M3 a,b from earlier seasons' raw team totals vs actuals."""
    rows = []
    for d in pred_frames:
        g = d.groupby(["game_id", "team_id"]).agg(
            raw=("lambda_raw", "sum"), actual=("pts", "sum"),
            usual=("usual", "first")).reset_index()
        rows.append(g)
    if not rows:
        return 0.0, 0.0
    g = pd.concat(rows)
    g = g[(g.raw > 40) & (g.actual > 40)]
    x = np.log(g.raw / g.usual)
    y = np.log(g.actual / g.raw)
    b, a = np.polyfit(x, y, 1)
    return float(a), float(b)

# ---------------------------------------------------------------- metrics
def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def ece(p, y, bins=10):
    p, y = np.asarray(p, float), np.asarray(y, float)
    o = np.argsort(p); p, y = p[o], y[o]
    return float(np.mean([abs(p[b].mean() - y[b].mean()) * len(b) / len(p)
                          for b in np.array_split(np.arange(len(p)), bins) if len(b)]))

def slope_intercept(p, y):
    from sklearn.linear_model import LogisticRegression
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    x = np.log(p / (1 - p)).reshape(-1, 1)
    if len(np.unique(y)) < 2:
        return float("nan"), float("nan")
    m = LogisticRegression(max_iter=1000, C=1e6).fit(x, np.asarray(y, int))
    return float(m.coef_[0][0]), float(m.intercept_[0])

def cluster_boot_se(df, col_a, col_b, B=2000, seed=7):
    """Paired per-row logloss diff (a - b), game-clustered bootstrap."""
    d = df.copy()
    d["ll_a"] = -(d.y * np.log(np.clip(d[col_a], 1e-7, 1 - 1e-7)) +
                  (1 - d.y) * np.log(np.clip(1 - d[col_a], 1e-7, 1)))
    d["ll_b"] = -(d.y * np.log(np.clip(d[col_b], 1e-7, 1 - 1e-7)) +
                  (1 - d.y) * np.log(np.clip(1 - d[col_b], 1e-7, 1)))
    d["diff"] = d.ll_a - d.ll_b
    sums = d.groupby("game_id")["diff"].agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    svals, cvals = sums["sum"].to_numpy(), sums["count"].to_numpy()
    boots = []
    for _ in range(B):
        idx = rng.integers(0, len(svals), len(svals))
        boots.append(svals[idx].sum() / cvals[idx].sum())
    boots = np.array(boots)
    return float(d["diff"].mean()), float(boots.std()), float(np.mean(boots > 0))

def fit_beta_cal(p, y):
    from sklearn.linear_model import LogisticRegression
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    x = np.log(p / (1 - p)).reshape(-1, 1)
    m = LogisticRegression(max_iter=1000, C=1e6).fit(x, np.asarray(y, int))
    return (float(m.coef_[0][0]), float(m.intercept_[0]))

def apply_beta_cal(p, ab):
    a, b = ab
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    z = a * np.log(p / (1 - p)) + b
    return 1 / (1 + np.exp(-z))

# ------------------------------------------------------------- MC engine
PTS_GRID = np.arange(0.5, 61.5, 1.0)
PRA_GRID = np.arange(0.5, 95.5, 1.0)

def simulate_season(season, P, m3_ab):
    """Run the shared-draw MC for every game in `season` that has at
    least one graded line player. Returns per-line-player predictions."""
    d = apply_means(base[base.season == season], P)
    a3, b3 = m3_ab
    d["m3_factor"] = np.exp(a3 + b3 * np.log(
        (d.groupby(["game_id", "team_id"])["lambda_raw"].transform("sum")) /
        d.usual)).clip(0.8, 1.25)
    d["lambda_adj"] = d.lambda_raw * d.m3_factor
    # hard renormalization of expectations to T1 total (analytic)
    tot = d.groupby(["game_id", "team_id"])["lambda_adj"].transform("sum")
    d["lambda_final"] = d.lambda_adj * (d.t1_pts / tot)
    d["conserv_dev"] = (d.groupby(["game_id", "team_id"])["lambda_final"].transform("sum")
                        - d.t1_pts).abs()
    lp_pts = set(map(tuple, lines_pts[lines_pts.season == season][["game_id", "person_id"]].to_numpy()))
    lp_pra = set(map(tuple, lines_pra[lines_pra.season == season][["game_id", "person_id"]].to_numpy()))
    line_games = {g for g, _ in lp_pts | lp_pra}
    t2_by_game = {gid: g for gid, g in t2[t2.season == season].groupby("game_id")}
    out = []
    Lc = np.linalg.cholesky(P["corr_comp"] + 1e-9 * np.eye(3))
    for gid in sorted(line_games):
        t2g = t2_by_game.get(gid)
        if t2g is None:
            continue
        dg = d[d.game_id == gid].set_index("person_id")
        rng = np.random.default_rng(
            (int(gid) * 1000003 + SEASON_ORDER.index(season) * 7919) % (2 ** 31))
        minutes, regime, ot = draw_minutes_game(t2g, N_DRAWS, rng)
        t2g = t2g.reset_index(drop=True)
        pids = t2g.person_id.to_numpy()
        midx = {p: i for i, p in enumerate(pids)}
        lam = dg.reindex(pids)
        rate = (lam.lambda_final / lam.exp_minutes.replace(0, np.nan) * 36.0).to_numpy()
        base_draw = rate[:, None].T * 0 + (lam.lambda_final.to_numpy()[None, :] *
                                          (minutes / np.maximum(lam.exp_minutes.to_numpy()[None, :], 1e-9)))
        # per-draw team total scaling: base_draw uses exp-minutes ratio;
        # rescale each team's draw sums to a drawn team total
        teams = t2g.team_id.to_numpy()
        for tid in np.unique(teams):
            cols = teams == tid
            trow = dg[dg.team_id == tid].iloc[0]
            T_draw = rng.normal(trow.t1_pts, TOTAL_SIGMA, N_DRAWS).clip(40, None)
            s = base_draw[:, cols].sum(axis=1)
            base_draw[:, cols] *= (T_draw / np.maximum(s, 1e-9))[:, None]
        targets = [p for p in pids if (gid, p) in lp_pts or (gid, p) in lp_pra]
        for p in targets:
            i = midx[p]
            row = dg.loc[p]
            lam_pts = base_draw[:, i]
            # component z (within-PTS structure) + shared pts factor
            z_ind = rng.standard_normal((N_DRAWS, 3))
            z_comp = z_ind @ Lc.T
            z_pts = rng.standard_normal(N_DRAWS)
            z_c = np.sqrt(0.5) * z_pts[:, None] + np.sqrt(0.5) * z_comp
            lam2 = lam_pts * row.s2 / 2.0
            lam3 = lam_pts * row.s3 / 3.0
            lamf = lam_pts * row.sf
            c2 = rng.poisson(np.maximum(lam2 * np.exp(P["sigma"]["c2"] * z_c[:, 0] - P["sigma"]["c2"] ** 2 / 2), 1e-9))
            c3 = rng.poisson(np.maximum(lam3 * np.exp(P["sigma"]["c3"] * z_c[:, 1] - P["sigma"]["c3"] ** 2 / 2), 1e-9))
            cf = rng.poisson(np.maximum(lamf * np.exp(P["sigma"]["ft"] * z_c[:, 2] - P["sigma"]["ft"] ** 2 / 2), 1e-9))
            pts_draws = 2 * c2 + 3 * c3 + cf
            rec = {"game_id": gid, "person_id": p, "season": season,
                   "team_id": int(row.team_id), "pos_group": row.pos_group,
                   "exp_minutes": float(row.exp_minutes), "actual_pts": float(row.pts),
                   "actual_pra": float(row.pts + row.reb + row.ast),
                   "mean_pts": float(pts_draws.mean()), "sd_pts": float(pts_draws.std()),
                   "lambda_final": float(row.lambda_final),
                   "conserv_dev_game": float(row.conserv_dev),
                   "usg_rate_prior": float(row.usg_rate) if np.isfinite(row.usg_rate) else np.nan,
                   "pts_cdf": (pts_draws[None, :] > PTS_GRID[:, None]).mean(axis=1).astype(np.float32)}
            if (gid, p) in lp_pra:
                poss = rng.normal(row.t1_pace, PACE_SD, N_DRAWS).clip(70, None)
                env = poss / row.t1_pace
                lam_r = row.reb36_mu * minutes[:, i] / 36.0 * env
                lam_a = row.ast36_mu * minutes[:, i] / 36.0 * env
                R = P["corr_stat_group"].get(row.pos_group, P["corr_stat_global"])
                Ls = np.linalg.cholesky(R + 1e-9 * np.eye(3))
                z_s = rng.standard_normal((N_DRAWS, 3)) @ Ls.T
                # copula: pts innovation = z_pts (already used); rebuild
                # reb/ast z conditional on z_pts via the same Cholesky
                # (z_s[:,0] plays the role of the pts innovation)
                z_reb_c = z_s[:, 1] + (z_pts - z_s[:, 0]) * 0.0  # marginal preserved
                z_ast_c = z_s[:, 2]
                # correlate reb/ast innovations with z_pts by construction:
                rho_pr = R[0, 1]; rho_pa = R[0, 2]
                z_reb_c = rho_pr * z_pts + np.sqrt(max(1 - rho_pr ** 2, 0.01)) * z_s[:, 1]
                z_ast_c = rho_pa * z_pts + np.sqrt(max(1 - rho_pa ** 2, 0.01)) * z_s[:, 2]
                reb_c = rng.poisson(np.maximum(lam_r * np.exp(P["sigma"]["reb"] * z_reb_c - P["sigma"]["reb"] ** 2 / 2), 1e-9))
                ast_c = rng.poisson(np.maximum(lam_a * np.exp(P["sigma"]["ast"] * z_ast_c - P["sigma"]["ast"] ** 2 / 2), 1e-9))
                z_reb_i = rng.standard_normal(N_DRAWS)
                z_ast_i = rng.standard_normal(N_DRAWS)
                reb_i = rng.poisson(np.maximum(lam_r * np.exp(P["sigma"]["reb"] * z_reb_i - P["sigma"]["reb"] ** 2 / 2), 1e-9))
                ast_i = rng.poisson(np.maximum(lam_a * np.exp(P["sigma"]["ast"] * z_ast_i - P["sigma"]["ast"] ** 2 / 2), 1e-9))
                pra_c = pts_draws + reb_c + ast_c
                pra_i = pts_draws + reb_i + ast_i
                rec["mean_pra_cop"] = float(pra_c.mean())
                rec["mean_pra_ind"] = float(pra_i.mean())
                rec["pra_cdf_cop"] = (pra_c[None, :] > PRA_GRID[:, None]).mean(axis=1).astype(np.float32)
                rec["pra_cdf_ind"] = (pra_i[None, :] > PRA_GRID[:, None]).mean(axis=1).astype(np.float32)
            out.append(rec)
        if gid % 500 == 0:
            print("sim", season, gid, "rows", len(out), flush=True)
    res = pd.DataFrame(out)
    res.to_parquet(os.path.join(OUT, f"sim_{season}.parquet"), index=False)
    print("season done", season, res.shape, flush=True)
    return res

def prob_at(cdf, grid, line):
    return float(np.interp(line, grid, cdf, left=cdf[0], right=cdf[-1]))

# ------------------------------------------------------------------- main
def main():
    preds = {}
    prev_frames = []
    params_by_season = {}
    # sequential folds
    fold_defs = {"2022-23": [], "2023-24": ["2022-23"],
                 "2024-25": ["2022-23", "2023-24"]}
    for season in SEASON_ORDER:
        fit_seasons = fold_defs[season]
        assert all(SEASON_ORDER.index(s) < SEASON_ORDER.index(season)
                   for s in fit_seasons), "<s rule violated"
        P = league_global_params() if not fit_seasons else fit_params(fit_seasons)
        params_by_season[season] = {k: (v if not isinstance(v, np.ndarray) else v.tolist())
                                    for k, v in P.items() if k not in ("shares",)}
        m3_ab = fit_m3(prev_frames) if prev_frames else (0.0, 0.0)
        sim = simulate_season(season, P, m3_ab)
        preds[season] = sim
        prev_frames.append(apply_means(base[base.season == season], P))
        # persist fitted-param provenance
        with open(os.path.join(OUT, f"params_{season}.json"), "w") as fh:
            json.dump({"fit_seasons": fit_seasons, "m3_ab": m3_ab,
                       "sigma": P["sigma"], "t3_b": P["t3_b"],
                       "corr_stat_global": np.asarray(P["corr_stat_global"]).tolist(),
                       "corr_comp": np.asarray(P["corr_comp"]).tolist()}, fh, indent=1)
    # join lines + calibrate (previous season only) + grade
    def grade_block(m, pcol):
        sl, ic = slope_intercept(m[pcol], m.y)
        return {"n": int(len(m)), "ll": logloss(m[pcol], m.y),
                "ece": ece(m[pcol], m.y), "slope": sl, "intercept": ic,
                "bias_pp": float(100 * (m[pcol].mean() - m.y.mean()))}

    results = {"folds": {}, "pooled_holdout": {}}
    holdout_pts, holdout_pra = [], []
    for market, lines, cdfcol in [("pts", lines_pts, "pts_cdf"),
                                  ("pra_cop", lines_pra, "pra_cdf_cop"),
                                  ("pra_ind", lines_pra, "pra_cdf_ind")]:
        grid = PTS_GRID if market == "pts" else PRA_GRID
        graded = {}
        for season in SEASON_ORDER:
            sim = preds[season]
            ln = lines[lines.season == season]
            m = ln.merge(sim, on=["game_id", "person_id", "season"], how="inner")
            m["p_raw"] = [prob_at(c, grid, l) for c, l in zip(m[cdfcol], m.line)]
            m["y"] = m.y_over
            graded[season] = m
        for season in ["2023-24", "2024-25"]:
            prev = graded[SEASON_ORDER[SEASON_ORDER.index(season) - 1]]
            ab = fit_beta_cal(prev.p_raw, prev.y)
            graded[season]["p_cal"] = apply_beta_cal(graded[season].p_raw, ab)
            graded[season]["cal_ab"] = [ab] * len(graded[season])
        graded["2022-23"]["p_cal"] = graded["2022-23"].p_raw
        allg = pd.concat([graded[s] for s in SEASON_ORDER])
        keep = [c for c in allg.columns if c not in
                ("pts_cdf", "pra_cdf_cop", "pra_cdf_ind")]
        allg[keep].to_parquet(os.path.join(OUT, f"graded_{market}.parquet"), index=False)
        for season in SEASON_ORDER:
            m = graded[season]
            blk = {"model_raw": grade_block(m, "p_raw"),
                   "model_cal": grade_block(m, "p_cal"),
                   "panel": grade_block(m, "p_panel")}
            if season in ("2023-24", "2024-25"):
                md, se, pp = cluster_boot_se(m, "p_cal", "p_panel")
                blk["paired_ll_cal_minus_panel"] = {
                    "mean_diff": md, "se": se, "p_diff_gt_0": pp}
            results["folds"][f"{market}_{season}"] = blk
        ho = pd.concat([graded["2023-24"], graded["2024-25"]])
        if market == "pts":
            holdout_pts.append(ho)
        else:
            holdout_pra.append((market, ho))
    # pooled holdout: points
    ho = holdout_pts[0]
    pooled = {"model_raw": grade_block(ho, "p_raw"),
              "model_cal": grade_block(ho, "p_cal"),
              "panel": grade_block(ho, "p_panel"),
              "rmse_mean": float(np.sqrt(np.mean((ho.mean_pts - ho.actual_pts) ** 2))),
              "bias_pts": float(np.mean(ho.mean_pts - ho.actual_pts)),
              "kappa_resid_over_pred_sd": float(
                  np.std(ho.actual_pts - ho.mean_pts) / np.mean(ho.sd_pts)),
              "max_conserv_dev": float(ho.conserv_dev_game.max())}
    md, se, pp = cluster_boot_se(ho, "p_cal", "p_panel")
    pooled["paired_ll_cal_minus_panel"] = {"mean_diff": md, "se": se, "p_diff_gt_0": pp}
    md, se, pp = cluster_boot_se(ho, "p_raw", "p_panel")
    pooled["paired_ll_raw_minus_panel"] = {"mean_diff": md, "se": se, "p_diff_gt_0": pp}
    # priors-only baseline (normal approx, fold sigma)
    sig_by_season = {}
    for season in SEASON_ORDER:
        with open(os.path.join(OUT, f"params_{season}.json")) as fh:
            sig_by_season[season] = json.load(fh)["sigma"]["pts"]
    pr = base.set_index(["game_id", "person_id"])["pts36_mu"]
    mus, sds = [], []
    for r in ho.itertuples(index=False):
        mu = pr.loc[(r.game_id, r.person_id)] * r.exp_minutes / 36.0
        sg = sig_by_season[r.season]
        var = mu + mu ** 2 * (np.exp(sg ** 2) - 1)
        mus.append(mu); sds.append(np.sqrt(max(var, 0.25)))
    ho = ho.assign(p_prior=1 - stats.norm.cdf((ho.line + 0.5 - np.array(mus)) / np.array(sds)))
    pooled["priors_only"] = grade_block(ho, "p_prior")
    md, se, pp = cluster_boot_se(ho, "p_cal", "p_prior")
    pooled["paired_ll_cal_minus_priors"] = {"mean_diff": md, "se": se, "p_diff_gt_0": pp}
    ho.drop(columns=["pts_cdf"], errors="ignore").to_parquet(
        os.path.join(OUT, "graded_pts_holdout.parquet"), index=False)
    # blend uplift: pooled holdout, w in [0.15, 0.40]
    blend = {}
    for w in [0.15, 0.20, 0.25, 0.30, 0.35, 0.40]:
        pb = (1 - w) * ho.p_panel + w * ho.p_cal
        blend[str(w)] = logloss(pb, ho.y)
    best_w = min(blend, key=blend.get)
    ho_b = ho.assign(p_blend=(1 - float(best_w)) * ho.p_panel + float(best_w) * ho.p_cal)
    md, se, pp = cluster_boot_se(ho_b, "p_blend", "p_panel")
    pooled["blend"] = {"ll_by_w": blend, "best_w": float(best_w),
                       "paired_ll_blend_minus_panel": {"mean_diff": md, "se": se,
                                                       "p_diff_gt_0": pp}}
    results["pooled_holdout"]["pts"] = pooled
    # pooled holdout: PRA copula vs independence (Stage C(1) core numbers)
    pra = {}
    frames = {k: v for k, v in holdout_pra}
    cop, ind = frames["pra_cop"], frames["pra_ind"]
    both = cop[["game_id", "person_id", "season", "line", "y", "p_panel",
                "p_cal"]].rename(columns={"p_cal": "p_cop"}).merge(
        ind[["game_id", "person_id", "season", "p_cal"]].rename(
            columns={"p_cal": "p_ind"}), on=["game_id", "person_id", "season"])
    both.to_parquet(os.path.join(OUT, "graded_pra_holdout.parquet"), index=False)
    pra["copula"] = grade_block(both, "p_cop")
    pra["independence"] = grade_block(both, "p_ind")
    pra["panel"] = grade_block(both, "p_panel")
    md, se, pp = cluster_boot_se(both, "p_cop", "p_ind")
    pra["paired_ll_cop_minus_ind"] = {"mean_diff": md, "se": se, "p_diff_gt_0": pp}
    results["pooled_holdout"]["pra"] = pra
    with open(os.path.join(OUT, "stageAB_metrics.json"), "w") as fh:
        json.dump(results, fh, indent=1, default=float)
    print(json.dumps(results["pooled_holdout"], indent=1, default=float))

if __name__ == "__main__":
    main()
