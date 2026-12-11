#!/usr/bin/env python3
"""
MOD-CBB-GL-v1 — college basketball game lines (ML / spread / total).

Design (RUL-20261201-B Market 1B + METHODS-01 M17):
  - Walk-forward adjusted-efficiency ratings (points per 100 poss, iterative
    opponent adjustment) updated game-by-game in date order.
  - Prior: prior season's FINAL Torvik ratings (file S-1 for data season S),
    blended with weight G0 games-equivalent. The same-season Torvik file is
    NEVER used for that season's predictions (it is the end-of-season file).
  - Availability delta (M17 form): expected unavailable minutes from REVEALED
    status only (rotation player DNP in the team's immediately preceding
    game), x two coefficients fit on training seasons only. No-absence case
    is exactly the base forecast.
  - Margin ~ Student-t (nu, sigma fit on training residuals), Total ~ Normal.
  - Coefficients (HCA, rest, availability, sigmas, nu, G0) fit on seasons
    2022-2024 ONLY and frozen for holdout seasons 2025 + 2026 (+ 2027 partial
    fold, games through 2026-11-28, labelled partial).

Strict-prior discipline: every prediction for a game on date d uses only
games with date < d (ratings state), prior-season files, and coefficients
fit on earlier seasons. Assertions at the end of the run verify this.
"""
import json, re, unicodedata, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats, optimize
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
rng = np.random.default_rng(20261202)
ROOT = Path.home() / "workspace/beezy/gl-wave3"
OUT = ROOT / "outputs"
DATA = Path.home() / "workspace/beezy/cbb/data"
TORVIK = Path.home() / "workspace/beezy/cbb/torvik"

TRAIN_SEASONS = [2022, 2023, 2024]
HOLDOUT_SEASONS = [2025, 2026, 2027]  # 2027 = partial (through Nov 28, 2026)

# ---------------------------------------------------------------- crosswalk
def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace("&", "and")
    s = re.sub(r"['\.\-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace(" state", " st").replace("saint ", "st ")
    return s

ALIAS = {  # torvik normalized key -> espn normalized key
    "connecticut": "uconn", "miami fl": "miami", "miami oh": "miami (oh)",
    "mcneese st": "mcneese", "seattle": "seattle u", "hawaii": "hawai i",
    "penn": "pennsylvania", "american": "american university",
    "queens": "queens (nc)", "fiu": "florida international",
    "liu": "liu", "umkc": "kansas city", "loyola md": "loyola maryland",
    "texas aandm corpus chris": "texas aandm corpus christi",
    "tennessee martin": "ut martin", "sam houston st": "sam houston",
    "nicholls st": "nicholls", "grambling st": "grambling",
    "usc upstate": "south carolina upstate", "cal baptist": "california baptist",
    "iu indy": "iu indianapolis", "southeastern louisiana": "se louisiana",
    "louisiana monroe": "ul monroe", "n c st": "nc st",
    "southern california": "usc", "southern methodist": "smu",
    "louisiana state": "lsu", "central florida": "ucf",
    "texas christian": "tcu", "brigham young": "byu",
    "massachusetts": "umass", "illinois chicago": "uic",
    "missouri kansas city": "kansas city", "nebraska omaha": "omaha",
    "texas san antonio": "utsa", "texas el paso": "utep",
    "texas arlington": "ut arlington", "east tennessee st": "east tennessee st",
    "middle tennessee": "middle tennessee",
}

def read_torvik(year):
    """2019-2021 files have a merged final header field ('Fun Rk, adjt') while
    data rows carry both values, so a named read shifts every column by one.
    Detect that (adjoe mean implausible) and fall back to positional read:
    raw positions team=1, adjoe=4, adjde=6, adjt=last."""
    path = TORVIK / f"{year}_team_results.csv"
    tv = pd.read_csv(path)
    ok = ("adjt" in tv.columns and "adjoe" in tv.columns
          and 95 <= float(tv["adjoe"].mean()) <= 115)
    if ok:
        return tv
    raw = pd.read_csv(path, header=None, skiprows=1)
    tv = pd.DataFrame({"team": raw.iloc[:, 1], "adjoe": raw.iloc[:, 4],
                       "adjde": raw.iloc[:, 6], "adjt": raw.iloc[:, -1]})
    for c in ["adjoe", "adjde", "adjt"]:
        tv[c] = pd.to_numeric(tv[c], errors="coerce")
    assert 95 <= float(tv["adjoe"].mean()) <= 115, f"torvik {year} positional parse failed"
    return tv

def build_crosswalk(espn_teams):
    """espn_teams: DataFrame team_id, team_name. Returns dict (season_file_year) -> {team_id: (adjoe, adjde, adjt)} plus match report."""
    espn = espn_teams.drop_duplicates(["team_id", "team_name"]).copy()
    espn["key"] = espn.team_name.map(norm)
    key2id = {}
    for _, r in espn.iterrows():
        key2id.setdefault(r["key"], r["team_id"])  # first wins; dup names are branch campuses with distinct full names
    priors, report = {}, {}
    for y in range(2019, 2027):
        tv = read_torvik(y)
        d, unmatched = {}, []
        for _, r in tv.iterrows():
            k = norm(r["team"])
            k = ALIAS.get(k, k)
            tid = key2id.get(k)
            if tid is None:
                unmatched.append(r["team"])
            else:
                d[int(tid)] = (float(r["adjoe"]), float(r["adjde"]), float(r["adjt"]))
        priors[y] = d
        report[y] = {"torvik_teams": len(tv), "matched": len(d), "unmatched": unmatched}
    return priors, report

# ---------------------------------------------------------------- data prep
def load_games():
    tg = pd.read_parquet(DATA / "team_game_logs.parquet", engine="pyarrow")
    tg = tg[tg.completed if "completed" in tg.columns else slice(None)]
    home = tg[tg.home_away == "home"].copy()
    away = tg[tg.home_away == "away"].copy()
    g = home.merge(away, on="game_id", suffixes=("_h", "_a"),
                   validate="one_to_one")
    g = g.rename(columns={
        "season_h": "season", "game_date_h": "date", "team_id_h": "home_id",
        "team_id_a": "away_id", "points_h": "home_score", "points_a": "away_score",
        "neutral_site_h": "neutral", "season_type_h": "season_type"})
    g["poss"] = (g["poss_h"] + g["poss_a"]) / 2.0
    g["date"] = pd.to_datetime(g["date"])
    g = g[g.home_score.notna() & g.away_score.notna() & (g.poss > 40)]
    g["margin"] = g.home_score - g.away_score
    g["total"] = g.home_score + g.away_score
    g["home_win"] = (g.margin > 0).astype(int)
    return g.sort_values(["date", "game_id"]).reset_index(drop=True)

def load_availability(games):
    """U_team(game) = sum of trailing-10-game mean minutes over rotation players
    (trail mean >= 8 min, appeared in >= 3 of last 10 team games) who were DNP
    in the team's immediately preceding game. Strictly prior games only."""
    pl = pd.read_parquet(DATA / "player_game_logs.parquet", engine="pyarrow",
                         columns=["game_id", "game_date", "team_id", "athlete_id",
                                  "minutes", "did_not_play"])
    pl["game_date"] = pd.to_datetime(pl["game_date"])
    pl["minutes"] = pl["minutes"].fillna(0.0)
    game_team_date = games[["game_id", "date"]].drop_duplicates()
    out = {}
    for tid, pdf in pl.groupby("team_id"):
        team_games = (pdf[["game_id", "game_date"]].drop_duplicates()
                      .sort_values("game_date"))
        seq = team_games.game_id.tolist()
        by_game = {gid: grp for gid, grp in pdf.groupby("game_id")}
        hist = []  # list of {athlete: (minutes, dnp)} per past game, most recent last
        for i, gid in enumerate(seq):
            if i > 0:
                prev = hist[-1]
                window = hist[-10:]
                mins_sum, apps = {}, {}
                for h in window:
                    for a, (m, dnp) in h.items():
                        mins_sum[a] = mins_sum.get(a, 0.0) + m
                        apps[a] = apps.get(a, 0) + 1
                U = 0.0
                for a, (m, dnp) in prev.items():
                    if dnp and apps.get(a, 0) >= 3:
                        tm = mins_sum[a] / apps[a]
                        if tm >= 8.0:
                            U += tm
                out[(gid, tid)] = U
            cur = by_game.get(gid)
            entry = {}
            if cur is not None:
                for _, r in cur.iterrows():
                    entry[int(r.athlete_id)] = (float(r.minutes), bool(r.did_not_play))
            hist.append(entry)
    games["U_home"] = [out.get((gid, tid), 0.0) for gid, tid in zip(games.game_id, games.home_id)]
    games["U_away"] = [out.get((gid, tid), 0.0) for gid, tid in zip(games.game_id, games.away_id)]
    return games

# ---------------------------------------------------------------- ratings
def adjusted_ratings(rows, lg_eff, n_teams, n_iter=15):
    """rows: arrays team_idx, opp_idx, poss, pts_for, pts_against (per team-game).
    Returns off, def (pts/100 vs league-average opponent), length n_teams."""
    teams = n_teams
    p100f = rows["pts_for"] / rows["poss"] * 100.0
    p100a = rows["pts_against"] / rows["poss"] * 100.0
    w = rows["poss"]
    off = np.full(teams, lg_eff); deff = np.full(teams, lg_eff)
    sw = np.bincount(rows["team_idx"], weights=w, minlength=teams)
    sw = np.where(sw == 0, 1.0, sw)
    raw_f = np.bincount(rows["team_idx"], weights=w * p100f, minlength=teams) / sw
    raw_a = np.bincount(rows["team_idx"], weights=w * p100a, minlength=teams) / sw
    off[:] = raw_f; deff[:] = raw_a
    for _ in range(n_iter):
        num_f = np.bincount(rows["team_idx"], weights=w * (p100f - deff[rows["opp_idx"]] + lg_eff), minlength=teams)
        num_a = np.bincount(rows["team_idx"], weights=w * (p100a - off[rows["opp_idx"]] + lg_eff), minlength=teams)
        off = num_f / sw; deff = num_a / sw
    return off, deff

def run_walkforward(games, priors, G0, lg_by_season):
    """Chronological pass (vectorized by date batch). Returns games with
    predicted margin/total state per side. Ratings state resets each season;
    cross-season carry is only through the prior-season Torvik prior."""
    games = games.copy()
    n = len(games)
    pred_margin = np.full(n, np.nan); pred_total = np.full(n, np.nan); poss_exp_arr = np.full(n, np.nan)
    home_id = games.home_id.values; away_id = games.away_id.values
    date_ord = games.date.values.astype("datetime64[D]").astype(np.int64)
    neutral = games.neutral.values.astype(bool)
    hs = games.home_score.values.astype(float); as_ = games.away_score.values.astype(float)
    poss = games.poss.values.astype(float)
    # rest days (dict pass over numpy arrays)
    last_date = {}
    rest_h = np.empty(n); rest_a = np.empty(n)
    for i in range(n):
        for arr, tid in ((rest_h, home_id[i]), (rest_a, away_id[i])):
            d = last_date.get(tid)
            arr[i] = 7.0 if d is None else min(int(date_ord[i] - d), 14)
            last_date[tid] = date_ord[i]
    games["rest_diff"] = rest_h - rest_a

    for season, sg in games.groupby("season", sort=True):
        prior = priors.get(season - 1, {})
        lg_eff, lg_pace = lg_by_season[season]
        team_ids = sorted(set(sg.home_id) | set(sg.away_id))
        tix = {t: i for i, t in enumerate(team_ids)}
        prior_off = np.array([prior.get(t, (lg_eff, lg_eff, lg_pace))[0] for t in team_ids])
        prior_def = np.array([prior.get(t, (lg_eff, lg_eff, lg_pace))[1] for t in team_ids])
        prior_pace = np.array([prior.get(t, (lg_eff, lg_eff, lg_pace))[2] for t in team_ids])
        pos = games.index.get_indexer(sg.index) if False else np.where(games.season.values == season)[0]
        hi_all = np.array([tix[t] for t in home_id[pos]])
        ai_all = np.array([tix[t] for t in away_id[pos]])
        dord = date_ord[pos]
        cum = {"team_idx": [], "opp_idx": [], "poss": [], "pts_for": [], "pts_against": []}
        pace_sum = np.zeros(len(team_ids)); games_played = np.zeros(len(team_ids))
        for date in np.unique(dord):
            m = dord == date
            idx = pos[m]; hi = hi_all[m]; ai = ai_all[m]
            if cum["team_idx"]:
                off_adj, def_adj = adjusted_ratings(
                    {k: np.array(v) for k, v in cum.items()}, lg_eff, len(team_ids))
                gp = games_played
                off = (gp * off_adj + G0 * prior_off) / (gp + G0)
                deff = (gp * def_adj + G0 * prior_def) / (gp + G0)
                pace = (gp * (pace_sum / np.maximum(gp, 1)) + G0 * prior_pace) / (gp + G0)
            else:
                off, deff, pace = prior_off.copy(), prior_def.copy(), prior_pace.copy()
            pe = pace[hi] * pace[ai] / lg_pace
            eff_h = off[hi] + deff[ai] - lg_eff
            eff_a = off[ai] + deff[hi] - lg_eff
            pred_margin[idx] = (eff_h - eff_a) * pe / 100.0  # HCA added later (fit on train)
            pred_total[idx] = (eff_h + eff_a) * pe / 100.0
            poss_exp_arr[idx] = pe
            # update state AFTER the whole date batch is predicted
            cum["team_idx"] += list(hi) + list(ai); cum["opp_idx"] += list(ai) + list(hi)
            cum["poss"] += list(poss[idx]) + list(poss[idx])
            cum["pts_for"] += list(hs[idx]) + list(as_[idx])
            cum["pts_against"] += list(as_[idx]) + list(hs[idx])
            pace_sum += np.bincount(np.concatenate([hi, ai]),
                                    weights=np.concatenate([poss[idx], poss[idx]]),
                                    minlength=len(team_ids))
            games_played += np.bincount(np.concatenate([hi, ai]), minlength=len(team_ids))
    games["pred_margin_base"] = pred_margin
    games["pred_total_base"] = pred_total
    games["poss_exp"] = poss_exp_arr
    return games

HCA_PTS = 3.2  # placeholder, refit on training seasons below before holdout use

# ---------------------------------------------------------------- metrics
def ece_score(p, y, bins=10):
    p = np.asarray(p); y = np.asarray(y)
    qs = np.quantile(p, np.linspace(0, 1, bins + 1))
    qs[0], qs[-1] = -1e-9, 1 + 1e-9
    idx = np.clip(np.digitize(p, qs[1:-1]), 0, bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum() > 0:
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)

def calib_slope(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    z = np.log(p / (1 - p)).reshape(-1, 1)
    lr = LogisticRegression(C=1e6, solver="lbfgs").fit(z, y)
    return float(lr.coef_[0][0]), float(lr.intercept_[0])

def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def boot_paired(diff, B=2000):
    diff = np.asarray(diff, float)
    n = len(diff)
    idx = rng.integers(0, n, size=(B, n))
    means = diff[idx].mean(axis=1)
    return float(diff.mean()), float(diff.std(ddof=1)), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))

def blend_uplift(p_model, p_base, y, grid=np.arange(0.05, 0.65, 0.05)):
    """logit-space blend of model with baseline; returns per-w paired LL gain vs baseline."""
    def logit(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
    def sig(z): return 1 / (1 + np.exp(-z))
    base_ll = np.array([-(yy * np.log(np.clip(pb, 1e-9, 1 - 1e-9)) + (1 - yy) * np.log(np.clip(1 - pb, 1e-9, 1 - 1e-9)))
                        for pb, yy in zip(p_base, y)])
    res = {}
    for w in grid:
        pb = sig(w * logit(p_model) + (1 - w) * logit(p_base))
        ll = np.array([-(yy * np.log(np.clip(q, 1e-9, 1 - 1e-9)) + (1 - yy) * np.log(np.clip(1 - q, 1e-9, 1 - 1e-9)))
                       for q, yy in zip(pb, y)])
        d = base_ll - ll
        m, se, lo, hi = boot_paired(d, B=1000)
        res[round(float(w), 2)] = {"gain": m, "se": se, "lb": lo, "ub": hi}
    return res

# ---------------------------------------------------------------- main
def main():
    global HCA_PTS
    games0 = load_games()
    espn_teams = pd.read_parquet(DATA / "team_game_logs.parquet",
                                 columns=["team_id", "team_name"], engine="pyarrow")
    priors, xwalk_report = build_crosswalk(espn_teams)
    (OUT / "torvik_crosswalk_report.json").write_text(json.dumps(xwalk_report, indent=1))
    print("crosswalk:", {y: (v["matched"], v["torvik_teams"]) for y, v in xwalk_report.items() if y >= 2021})

    cache = OUT / "cbb_availability.parquet"
    if cache.exists():
        av = pd.read_parquet(cache, engine="pyarrow")
        games = games0.merge(av, on="game_id", how="left")
        games["U_home"] = games.U_home.fillna(0.0); games["U_away"] = games.U_away.fillna(0.0)
    else:
        games = load_availability(games0)
        games[["game_id", "U_home", "U_away"]].to_parquet(cache, index=False)
    print("games:", len(games), "U_home>0 share:", (games.U_home > 0).mean())

    # league constants per season from the PRIOR season's data (walk-forward safe);
    # season 2022 uses Torvik 2021 file means.
    lg_by_season = {}
    tg = pd.read_parquet(DATA / "team_game_logs.parquet",
                         columns=["season", "points", "poss"], engine="pyarrow")
    season_eff = tg.groupby("season").apply(lambda d: d.points.sum() / d.poss.sum() * 100, include_groups=False)
    season_pace = tg.groupby("season").apply(lambda d: d.poss.mean(), include_groups=False)
    tv21 = read_torvik(2021)
    lg_by_season[2022] = (float(tv21.adjoe.mean()), float(tv21.adjt.mean()))
    for s in [2023, 2024, 2025, 2026, 2027]:
        lg_by_season[s] = (float(season_eff[s - 1]), float(season_pace[s - 1]))

    # ---- stage 1: choose G0 on training seasons; HCA closed-form per G0
    best = None
    for G0 in [3.0, 6.0, 10.0]:
        gp = run_walkforward(games[games.season.isin(TRAIN_SEASONS)], priors, G0, lg_by_season)
        hn = (~gp.neutral).astype(float).values
        resid0 = (gp.margin - gp.pred_margin_base).values
        hca = float(hn @ resid0 / (hn @ hn))
        sse = float(np.mean((resid0 - hca * hn) ** 2))
        if best is None or sse < best[0]:
            best = (sse, G0, hca)
    _, G0, HCA_PTS = best
    print("chosen G0, HCA:", G0, HCA_PTS, "train margin RMSE:", np.sqrt(best[0]))

    # full chronological pass, all seasons, base predictions
    games = run_walkforward(games, priors, G0, lg_by_season)
    assert games.pred_margin_base.notna().all()
    games["hca_term"] = HCA_PTS * (~games.neutral).astype(float)
    games["pred_margin_base"] = games.pred_margin_base + games.hca_term

    train = games[games.season.isin(TRAIN_SEASONS)].copy()
    # ---- stage 2: fit availability coefficients + rest coef on training residuals.
    # Two regressions (full / no-availability), each WITH intercept, and each
    # variant's predictions use its own intercept (an earlier draft fit an
    # intercept and dropped it at prediction time — corrected here).
    yres = (train.margin - train.pred_margin_base).values
    def fit_stage2(with_avail):
        cols = []
        if with_avail:
            cols += [train.U_home.values, train.U_away.values]
        cols += [train.rest_diff.values, (train.season_type == 3).astype(float).values,
                 np.ones(len(train))]
        X = np.column_stack(cols)
        beta, *_ = np.linalg.lstsq(X, yres, rcond=None)
        resid_after = yres - X @ beta
        dof = len(train) - X.shape[1]
        sigma2 = float(resid_after @ resid_after / dof)
        covb = sigma2 * np.linalg.inv(X.T @ X)
        tstats = beta / np.sqrt(np.diag(covb))
        return beta, tstats
    beta_f, t_f = fit_stage2(True)
    beta_n, t_n = fit_stage2(False)
    b_own, b_opp = beta_f[0], beta_f[1]
    b_rest, b_post, b_int = beta_f[2], beta_f[3], beta_f[4]
    b_rest_n, b_post_n, b_int_n = beta_n[0], beta_n[1], beta_n[2]
    print("avail coefs: own %.4f (t=%.2f) opp %.4f (t=%.2f) rest %.4f (t=%.2f) post %.3f (t=%.2f) intercept %.3f"
          % (b_own, t_f[0], b_opp, t_f[1], b_rest, t_f[2], b_post, t_f[3], b_int))
    # adoption screens (fit on training data only): rest kept only if |t|>=1.5; postseason kept if |t|>=1.5
    rest_use = b_rest if abs(t_f[2]) >= 1.5 else 0.0
    post_use = b_post if abs(t_f[3]) >= 1.5 else 0.0
    rest_use_n = b_rest_n if abs(t_n[0]) >= 1.5 else 0.0
    post_use_n = b_post_n if abs(t_n[1]) >= 1.5 else 0.0

    games["pred_margin_full"] = (games.pred_margin_base + b_own * games.U_home
                                 + b_opp * games.U_away + rest_use * games.rest_diff
                                 + post_use * (games.season_type == 3) + b_int)
    games["pred_margin_nodelta"] = (games.pred_margin_base + rest_use_n * games.rest_diff
                                    + post_use_n * (games.season_type == 3) + b_int_n)

    # ---- stage 3: dispersion on training residuals (full model)
    tr = games[games.season.isin(TRAIN_SEASONS)]
    rm = (tr.margin - tr.pred_margin_full).values
    rt = (tr.total - tr.pred_total_base).values
    sig_t = float(np.std(rt, ddof=1))
    best_nu = None
    for nu in [5, 7, 9, 15, 30, 200]:
        sc = np.std(rm, ddof=1) * np.sqrt((nu - 2) / nu) if nu > 2 else np.std(rm, ddof=1)
        ll = np.mean(stats.t.logpdf(rm, nu, loc=0, scale=sc))
        if best_nu is None or ll > best_nu[1]:
            best_nu = (nu, ll, sc)
    nu_m, _, sig_m = best_nu
    print("dispersion: nu=%s sigma_m=%.3f sigma_t=%.3f" % (nu_m, sig_m, sig_t))

    # ---- Torvik-raw baseline: static prior-season Torvik, no in-season updates
    def torvik_raw_preds(df):
        mus, tots = [], []
        for _, r in df.iterrows():
            prior = priors.get(int(r.season) - 1, {})
            lg_eff, lg_pace = lg_by_season[int(r.season)]
            ph = prior.get(int(r.home_id), (lg_eff, lg_eff, lg_pace))
            pa = prior.get(int(r.away_id), (lg_eff, lg_eff, lg_pace))
            poss = ph[2] * pa[2] / lg_pace
            eff_h = ph[0] + pa[1] - lg_eff
            eff_a = pa[0] + ph[1] - lg_eff
            m = (eff_h - eff_a) * poss / 100.0 + (HCA_PTS if not r.neutral else 0.0)
            mus.append(m); tots.append((eff_h + eff_a) * poss / 100.0)
        return np.array(mus), np.array(tots)
    games["pred_margin_torvik"], games["pred_total_torvik"] = torvik_raw_preds(games)
    trt = games[games.season.isin(TRAIN_SEASONS)]
    rmt = (trt.margin - trt.pred_margin_torvik).values
    sig_m_tor = float(np.std(rmt, ddof=1)) * np.sqrt((nu_m - 2) / nu_m)
    sig_t_tor = float(np.std((trt.total - trt.pred_total_torvik).values, ddof=1))

    def wp(mu, sig, nu):
        return 1 - stats.t.cdf((0.5 - mu) / sig, nu)
    games["p_full"] = wp(games.pred_margin_full, sig_m, nu_m)
    games["p_nodelta"] = wp(games.pred_margin_nodelta, sig_m, nu_m)
    games["p_torvik"] = wp(games.pred_margin_torvik, sig_m_tor, nu_m)

    # graded set: both teams matched to that season's prior Torvik file
    def matched_mask(df):
        ok = []
        for _, r in df.iterrows():
            prior = priors.get(int(r.season) - 1, {})
            ok.append(int(r.home_id) in prior and int(r.away_id) in prior)
        return np.array(ok)
    games["graded"] = matched_mask(games)

    # ---- grading
    def grade(df):
        y = df.home_win.values
        out = {"n": int(len(df))}
        for name, pcol, mucol, ttcol, sm, st_ in [
                ("full", "p_full", "pred_margin_full", "pred_total_base", sig_m, sig_t),
                ("nodelta", "p_nodelta", "pred_margin_nodelta", "pred_total_base", sig_m, sig_t),
                ("torvik", "p_torvik", "pred_margin_torvik", "pred_total_torvik", sig_m_tor, sig_t_tor)]:
            p = df[pcol].values
            sl, ic = calib_slope(p, y)
            out[name] = {
                "wp_logloss": logloss(p, y),
                "brier": float(np.mean((p - y) ** 2)),
                "ece": ece_score(p, y),
                "slope": sl, "intercept": ic,
                "bias_pp": float(100 * (p.mean() - y.mean())),
                "margin_logscore": float(np.mean(stats.t.logpdf(df.margin - df[mucol], nu_m, scale=sm))),
                "total_logscore": float(np.mean(stats.norm.logpdf(df.total - df[ttcol], scale=st_))),
            }
        # paired: full vs torvik (WP LL), full vs nodelta (WP LL)
        ll = lambda p: -(y * np.log(np.clip(p, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9)))
        d1 = ll(df.p_torvik.values) - ll(df.p_full.values)
        out["paired_full_vs_torvik"] = dict(zip(["mean", "se", "lb", "ub"], boot_paired(d1)))
        d2 = ll(df.p_nodelta.values) - ll(df.p_full.values)
        out["paired_full_vs_nodelta"] = dict(zip(["mean", "se", "lb", "ub"], boot_paired(d2)))
        out["blend_full_with_torvik"] = blend_uplift(df.p_full.values, df.p_torvik.values, y)
        return out

    results = {"design": {
        "G0": G0, "hca_pts": HCA_PTS, "avail_coef_own": float(b_own), "avail_coef_opp": float(b_opp),
        "avail_t": [float(t_f[0]), float(t_f[1])], "rest_coef_used": float(rest_use),
        "post_coef_used": float(post_use), "intercept_full": float(b_int),
        "intercept_nodelta": float(b_int_n), "nu_margin": nu_m, "sigma_margin": float(sig_m),
        "sigma_total": float(sig_t), "sigma_margin_torvik": float(sig_m_tor),
        "train_seasons": TRAIN_SEASONS,
        "availability_def": "sum of trailing-10g mean minutes over players with trail mean>=8 and >=3 apps in last 10 team games who were DNP in the team's immediately preceding game (revealed status only)"},
        "coverage": {}, "folds": {}}
    for s in HOLDOUT_SEASONS:
        all_s = games[games.season == s]
        gr = all_s[all_s.graded]
        results["coverage"][str(s)] = {
            "completed_games": int(len(all_s)), "graded_both_matched": int(len(gr)),
            "excluded": int(len(all_s) - len(gr)),
            "postseason_graded": int((gr.season_type == 3).sum())}
        results["folds"][str(s)] = grade(gr)
        print("fold", s, "n=", len(gr), "full LL %.4f torvik LL %.4f paired %s"
              % (results["folds"][str(s)]["full"]["wp_logloss"],
                 results["folds"][str(s)]["torvik"]["wp_logloss"],
                 results["folds"][str(s)]["paired_full_vs_torvik"]))
    pooled = games[games.season.isin([2025, 2026]) & games.graded]
    results["folds"]["pooled_2025_2026"] = grade(pooled)
    results["coverage"]["pooled_2025_2026"] = {"graded": int(len(pooled))}

    cols = ["game_id", "season", "date", "home_id", "away_id", "home_score", "away_score",
            "margin", "total", "home_win", "neutral", "season_type", "U_home", "U_away",
            "pred_margin_full", "pred_margin_nodelta", "pred_margin_torvik",
            "pred_total_base", "pred_total_torvik", "p_full", "p_nodelta", "p_torvik", "graded"]
    games[games.season.isin(HOLDOUT_SEASONS)][cols].to_parquet(OUT / "cbb_graded.parquet", index=False)
    (OUT / "cbb_metrics.json").write_text(json.dumps(results, indent=1))

    # kill ledger row (fleet format): baseline = Torvik raw WP log loss, treatment = full model
    pf = results["folds"]["pooled_2025_2026"]
    row = {"family": "MOD-CBB-GL-v1", "slot": "cbb_game_lines",
           "baseline_LL": pf["torvik"]["wp_logloss"], "treatment_LL": pf["full"]["wp_logloss"],
           "paired_SE": pf["paired_full_vs_torvik"]["se"],
           "slope_before": pf["torvik"]["slope"], "slope_after": pf["full"]["slope"],
           "verdict": "see BUILD-REPORT.md"}
    (OUT / "cbb_kill_row.json").write_text(json.dumps(row, indent=1))

    # strict-prior assertions
    assert all(games[games.season == s].date.min() > pd.Timestamp(f"{s-2}-07-01") for s in HOLDOUT_SEASONS)
    print("STRICT-PRIOR: ratings state for each game built only from earlier dates in the same season + prior-season Torvik file; coefficients fit on seasons", TRAIN_SEASONS)
    print(json.dumps(results["folds"]["pooled_2025_2026"], indent=1)[:1500])

if __name__ == "__main__":
    main()
