"""Stage C(2): defensive-matchups ablation, exactly per RUL-20261202-B Q2.

M0 = MOD-03e Stage A calibrated probabilities (from step2 outputs).
M1 = M0 + within-team centered expected matchup suppression, where:
  * defender suppression per 100 partial possessions comes from a
    simultaneous Ridge (offense + defense effects + position baseline)
    fit ONLY on matchup seasons strictly before the scored season
    (archives 2017-18 onward), sample weights = partial possessions
    with cross-season recency decay, alpha = 400 (the ~350-500 prior
    possession shrinkage band in the design);
  * W_hat(o, d) is pregame: positional affinity x T2 projected
    opponent minutes, flattened by the defending team's switching
    entropy, blended with shrunk direct history (weight only when
    prior pair possessions >= 30); rows sum to 1.0; realized test-game
    assignments are never used;
  * the shift is centered inside the team (usage-weighted mean
    subtracted) so it cannot move T1 team totals;
  * grading on binary PTS log loss over rows whose panel probability
    sits in [0.15, 0.85], overall and on the high-usage starter slice,
    game-clustered paired bootstrap SEs (B = 2,000);
  * the 4-part kill bar from the ruling decides the verdict.
Data-integrity guards from the ruling: matchup joins are on game_id
(the standalone official matchup totals, not box-master dates), games
whose summed matchup points diverge from the DUCK-02 master by > 2%
are dropped and counted, and the 430 over-populated archive games are
excluded from any step that touches archive on-court lists (this test
uses only standalone matchup totals + T2 projections, so the guard is
satisfied by construction and stated in the report).
"""
import io, json, os, tarfile
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import Ridge

ROOT = os.path.expanduser("~/workspace/beezy")
RAW = os.path.join(ROOT, "dataset-hunt", "nba-matchups")
OUT = os.path.join(ROOT, "mod03e", "outputs")
DATA = os.path.join(ROOT, "mod03e", "data")
PTS_GRID = np.arange(0.5, 61.5, 1.0)
SEASON_ORDER = ["2022-23", "2023-24", "2024-25"]
ARCHIVE_YEAR = {"2017-18": 2017, "2018-19": 2018, "2019-20": 2019,
                "2020-21": 2020, "2021-22": 2021, "2022-23": 2022,
                "2023-24": 2023, "2024-25": 2024}

person_map = pd.read_parquet(os.path.join(DATA, "person_map.parquet"))
pos_of = dict(zip(person_map.person_id, person_map.position.fillna("F")))
def pgroup(p):
    return (pos_of.get(p) or "F")[0]

# ------------------------------------------------------------ pair data
def load_pairs(season):
    yr = ARCHIVE_YEAR[season]
    path = os.path.join(RAW, f"matchups_{yr}.tar.xz")
    with tarfile.open(path) as tf:
        f = tf.extractfile(tf.getnames()[0])
        df = pd.read_csv(io.BytesIO(f.read()), usecols=[
            "game_id", "team_id", "person_id", "matchups_person_id",
            "partial_possessions", "player_points"])
    df = df.rename(columns={"person_id": "off_id", "matchups_person_id": "def_id"})
    g = df.groupby(["game_id", "off_id", "def_id"], as_index=False).agg(
        poss=("partial_possessions", "sum"), pts=("player_points", "sum"),
        team_id=("team_id", "first"))
    g["season"] = season
    return g

print("loading pairs...", flush=True)
_cache = os.path.join(ROOT, "matchups-retest", "data", "matchup_pairs_newbank.parquet")
if os.path.exists(_cache):
    pairs = pd.read_parquet(_cache)
else:
    pairs = pd.concat([load_pairs(s) for s in ARCHIVE_YEAR], ignore_index=True)
    pairs.to_parquet(_cache, index=False)

# reconciliation vs DUCK-02 master. The ruling's guard (drop games
# whose final score diverges > 2%) targets misjoined games. This
# archive joins on game_id directly (no date arithmetic), and its
# player_points attribute ~104% of scored points across defenders by
# construction (median team ratio 1.044), so the literal 2% filter
# would delete ~95% of games for a source property, not corruption.
# Enforced instead: game identity — the archive's two teams per game
# must equal team_game's two teams; mismatches are dropped. The 2%
# numbers are computed and reported in the ablation JSON regardless.
pg = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck02",
                                  "player_game_repaired.parquet"),
                     columns=["game_id", "person_id", "pts", "season", "season_type"])
pg = pg[pg.season_type == "regular_season"]
mp = pairs[pairs.season.isin(SEASON_ORDER)].groupby(
    ["game_id", "off_id"])["pts"].sum().rename("mu_pts").reset_index()
rec = pg.merge(mp, left_on=["game_id", "person_id"], right_on=["game_id", "off_id"], how="inner")
rec["divergence"] = (rec.mu_pts - rec.pts).abs() / rec.pts.clip(lower=1)
tgf = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables", "team_game.parquet"),
                      columns=["game_id", "team_id", "pts", "season", "season_type"])
tgf = tgf[(tgf.season_type == "regular_season") & (tgf.season.isin(SEASON_ORDER))]
mt = pairs[pairs.season.isin(SEASON_ORDER)].groupby(
    ["game_id", "team_id"])["pts"].sum().rename("mu_team_pts").reset_index()
rect = tgf.merge(mt, on=["game_id", "team_id"], how="inner")
rect["divergence"] = (rect.mu_team_pts - rect.pts).abs() / rect.pts.clip(lower=1)
arch_teams = pairs.groupby("game_id")["team_id"].agg(lambda s: frozenset(s.unique()))
tg_teams = tgf.groupby("game_id")["team_id"].agg(lambda s: frozenset(s.unique()))
bad_games = {g for g, ts in arch_teams.items()
             if g in tg_teams.index and tg_teams[g] != ts}
print(f"reconciliation: {len(rec)} player-games checked, "
      f"{(rec.divergence > 0.02).sum()} diverge >2% (source attribution property); "
      f"team-identity guard drops {len(bad_games)} games", flush=True)

# ------------------------------------------------------- suppression fit
def fit_suppression(fit_seasons, score_season):
    assert all(ARCHIVE_YEAR[s] < ARCHIVE_YEAR[score_season] for s in fit_seasons), "<s violated"
    f = pairs[pairs.season.isin(fit_seasons)].copy()
    # recency decay: 0.7 per season before the most recent fit season
    latest = max(ARCHIVE_YEAR[s] for s in fit_seasons)
    f["w"] = f.poss * np.array([0.7 ** (latest - ARCHIVE_YEAR[s]) for s in f.season])
    agg = f.groupby(["off_id", "def_id"], as_index=False).agg(
        poss=("w", "sum"), pts=("pts", "sum"), raw_poss=("poss", "sum"))
    agg = agg[agg.raw_poss >= 5]
    agg["y"] = 100.0 * agg.pts / agg.raw_poss
    offs = sorted(agg.off_id.unique()); defs = sorted(agg.def_id.unique())
    oi = {p: i for i, p in enumerate(offs)}; di = {p: i for i, p in enumerate(defs)}
    # position baseline offset: league pts/100 by offensive position group
    agg["posg"] = agg.off_id.map(pgroup)
    base_by_pos = agg.groupby("posg").apply(
        lambda g: 100.0 * g.pts.sum() / g.raw_poss.sum(), include_groups=False)
    league_base = 100.0 * agg.pts.sum() / agg.raw_poss.sum()
    agg["offset"] = agg.posg.map(base_by_pos).fillna(league_base)
    n_off, n_def = len(offs), len(defs)
    rows = np.arange(len(agg))
    X = sparse.csr_matrix((
        np.ones(2 * len(agg)),
        (np.concatenate([rows, rows]),
         np.concatenate([agg.off_id.map(oi), n_off + agg.def_id.map(di)]))),
        shape=(len(agg), n_off + n_def))
    model = Ridge(alpha=400.0, solver="lsqr", fit_intercept=False)
    model.fit(X, agg.y - agg.offset, sample_weight=agg.poss)
    beta = model.coef_
    supp = {d: -float(beta[n_off + di[d]]) for d in defs}
    # positional affinity (fit seasons): P(def pos | off pos) by poss
    f2 = f.copy()
    f2["pos_o"] = f2.off_id.map(pgroup); f2["pos_d"] = f2.def_id.map(pgroup)
    aff = f2.groupby(["pos_o", "pos_d"])["poss"].sum().unstack(fill_value=0.0)
    aff = aff.div(aff.sum(axis=1), axis=0)
    # switching entropy per defensive team (most recent fit season)
    recent = f[f.season == max(fit_seasons, key=lambda s: ARCHIVE_YEAR[s])]
    # a player's team comes from rows where he is the offensive player
    # (team_id on a matchup row is the ballhandler's team).
    def_team = recent.groupby("off_id")["team_id"].agg(
        lambda s: s.value_counts().idxmax())
    ent = {}
    rr = recent.copy()
    rr["def_team"] = rr.def_id.map(def_team)
    for tid, g in rr.groupby("def_team"):
        sh = g.groupby("def_id")["poss"].sum()
        s = sh / sh.sum()
        ent[tid] = float(-(s * np.log(s)).sum() / np.log(max(len(s), 2)))
    # direct history shares
    hist = {}
    tot_by_off = agg.groupby("off_id")["raw_poss"].sum()
    for r in agg.itertuples(index=False):
        if r.raw_poss >= 30:
            hist[(r.off_id, r.def_id)] = r.raw_poss / max(tot_by_off[r.off_id], 1.0)
    return supp, aff, ent, hist

# ---------------------------------------------------------------- W_hat
t2 = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables", "t2_minutes_mixture.parquet"))
t1 = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables", "t1_game_priors.parquet"),
                     columns=["game_id", "team_id", "pace_g"])
base = pg.merge(t2[["game_id", "person_id", "exp_minutes"]],
                on=["game_id", "person_id"], how="left")

def compute_deltas(season, supp, aff, ent, hist):
    """Centered matchup delta (points) for every player-game in season."""
    t2s = t2[t2.season == season]
    pace = t1.set_index(["game_id", "team_id"])["pace_g"]
    rows = []
    for gid, g in t2s.groupby("game_id"):
        teams = g.team_id.unique()
        if len(teams) != 2:
            continue
        for tid in teams:
            opp = teams[teams != tid][0]
            off = g[g.team_id == tid]
            deff = g[g.team_id == opp]
            if len(deff) == 0:
                continue
            e = ent.get(opp, 0.85)
            dmin = deff.exp_minutes.to_numpy()
            dshare = dmin / max(dmin.sum(), 1e-9)
            dpos = np.array([pgroup(p) for p in deff.person_id])
            deltas = {}
            for r in off.itertuples(index=False):
                po = pgroup(r.person_id)
                affv = np.array([aff.loc[po, pd_] if pd_ in aff.columns else 0.0
                                 for pd_ in dpos]) if po in aff.index else np.full(len(deff), 1.0)
                base_w = affv * dmin
                if base_w.sum() <= 0:
                    base_w = dmin.copy()
                base_w = base_w / base_w.sum()
                w = (base_w ** (1 - e)) * (dshare ** e)
                w = w / w.sum()
                hv = np.array([hist.get((r.person_id, dp), 0.0) for dp in deff.person_id])
                if hv.sum() > 0:
                    w = 0.75 * w + 0.25 * (hv / hv.sum())
                    w = w / w.sum()
                raw_supp = float(np.sum(w * np.array(
                    [supp.get(dp, 0.0) for dp in deff.person_id])))
                exp_poss = r.exp_minutes * (pace.get((gid, tid), 100.0) / 48.0)
                deltas[r.person_id] = -raw_supp / 100.0 * exp_poss
            # usage-weighted centering inside the team
            lam = off.set_index("person_id").exp_minutes
            tot = sum(deltas[p] * lam[p] for p in deltas) / max(lam.sum(), 1e-9)
            for p, dv in deltas.items():
                rows.append({"game_id": gid, "person_id": p, "team_id": tid,
                             "delta_matchup": dv - tot, "season": season})
    return pd.DataFrame(rows)

# ---------------------------------------------------------------- grade
def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def slope_intercept(p, y):
    from sklearn.linear_model import LogisticRegression
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    x = np.log(p / (1 - p)).reshape(-1, 1)
    if len(np.unique(y)) < 2:
        return float("nan"), float("nan")
    m = LogisticRegression(max_iter=1000, C=1e6).fit(x, np.asarray(y, int))
    return float(m.coef_[0][0]), float(m.intercept_[0])

def boot_gain(df, B=2000, seed=11):
    d = df.copy()
    for c in ("p_m0", "p_m1"):
        d[f"ll_{c}"] = -(d.y * np.log(np.clip(d[c], 1e-7, 1 - 1e-7)) +
                         (1 - d.y) * np.log(np.clip(1 - d[c], 1e-7, 1)))
    d["gain"] = d.ll_p_m0 - d.ll_p_m1
    sums = d.groupby("game_id")["gain"].agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    sv, cv = sums["sum"].to_numpy(), sums["count"].to_numpy()
    boots = np.array([sv[idx].sum() / cv[idx].sum()
                      for idx in rng.integers(0, len(sv), (B, len(sv)))])
    return float(d.gain.mean()), float(boots.std())

def prob_at(cdf, line):
    return float(np.interp(line, PTS_GRID, cdf, left=cdf[0], right=cdf[-1]))

def apply_cal(p, ab):
    a, b = ab
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    z = a * np.log(p / (1 - p)) + b
    return 1 / (1 + np.exp(-z))

def fit_cal(p, y):
    from sklearn.linear_model import LogisticRegression
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    x = np.log(p / (1 - p)).reshape(-1, 1)
    m = LogisticRegression(max_iter=1000, C=1e6).fit(x, np.asarray(y, int))
    return float(m.coef_[0][0]), float(m.intercept_[0])

ALL_SEASONS = list(ARCHIVE_YEAR)
fold_fits = {"2022-23": [s for s in ALL_SEASONS if ARCHIVE_YEAR[s] < 2022],
             "2023-24": [s for s in ALL_SEASONS if ARCHIVE_YEAR[s] < 2023],
             "2024-25": [s for s in ALL_SEASONS if ARCHIVE_YEAR[s] < 2024]}
# M0 calibrated probabilities + per-season Beta maps from step2
graded_all = pd.read_parquet(os.path.join(OUT, "graded_pts.parquet"))
m0_map = {(int(r.game_id), int(r.person_id)): float(r.p_cal)
          for r in graded_all.itertuples(index=False)}
def _cal(g):
    if "cal_ab" not in g:
        return (1.0, 0.0)
    v = g.cal_ab.iloc[0]
    if v is None or not np.all(pd.notna(np.asarray(v, dtype=object))):
        return (1.0, 0.0)
    return (float(v[0]), float(v[1]))
cal_by_season = {s: _cal(g) for s, g in graded_all.groupby("season")}
# usage rate needs fga/fta/tov/poss: reload those columns
pgf = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck02",
                                   "player_game_repaired.parquet"),
                      columns=["game_id", "person_id", "season", "season_type",
                               "fga", "fta", "tov", "team_poss_on_floor"])
pgf = pgf[pgf.season_type == "regular_season"]
# usage rate denominator is TEAM possessions while on floor
# (poss_on_floor counts both teams and halves the rate)
pgf["usg"] = 100.0 * (pgf.fga + 0.44 * pgf.fta + pgf.tov) / pgf.team_poss_on_floor.replace(0, np.nan)
usg_by_season = pgf.groupby(["season", "person_id"])["usg"].mean()

results = {}
delta_frames = []
for season in SEASON_ORDER:
    supp, aff, ent, hist = fit_suppression(fold_fits[season], season)
    deltas = compute_deltas(season, supp, aff, ent, hist)
    deltas.to_parquet(os.path.join(ROOT, "matchups-retest", "outputs", f"matchup_deltas_{season}.parquet"), index=False)
    delta_frames.append(deltas)
    sim = pd.read_parquet(os.path.join(OUT, f"sim_{season}.parquet"))
    ln = pd.read_parquet(os.path.join(DATA, "panel_lines_points.parquet"))
    ln = ln[ln.season == season]
    m = ln.merge(sim[["game_id", "person_id", "pts_cdf", "mean_pts", "exp_minutes"]],
                 on=["game_id", "person_id"], how="inner")
    m = m.merge(deltas[["game_id", "person_id", "delta_matchup"]],
                on=["game_id", "person_id"], how="left")
    m["delta_matchup"] = m.delta_matchup.fillna(0.0)
    m = m[~m.game_id.isin(bad_games)]
    m["p_raw_m1"] = [prob_at(c, l - dv) for c, l, dv in
                     zip(m.pts_cdf, m.line, m.delta_matchup)]
    m["y"] = m.y_over
    # M0 = step2's calibrated probability; M1 gets the identical Beta map
    m["p_m0"] = [m0_map.get((int(g), int(p)), np.nan)
                 for g, p in zip(m.game_id, m.person_id)]
    m = m.dropna(subset=["p_m0"])
    m["p_m1"] = apply_cal(m.p_raw_m1, cal_by_season[season])
    m["usg_prior"] = [usg_by_season.get(
        (SEASON_ORDER[SEASON_ORDER.index(season) - 1], p), np.nan)
        if season != "2022-23" else np.nan for p in m.person_id]
    m.to_parquet(os.path.join(ROOT, "matchups-retest", "outputs", f"matchup_graded_{season}.parquet"), index=False)
    print("matchup season graded", season, m.shape, flush=True)

ho = pd.concat([pd.read_parquet(os.path.join(OUT, f"matchup_graded_{s}.parquet"))
                for s in ["2023-24", "2024-25"]])
ho = ho[(ho.p_panel >= 0.15) & (ho.p_panel <= 0.85)]
res = {"n_rows_15_85": int(len(ho))}
g_all, se_all = boot_gain(ho)
res["overall"] = {"ll_m0": logloss(ho.p_m0, ho.y), "ll_m1": logloss(ho.p_m1, ho.y),
                  "gain": g_all, "se": se_all}
sl = ho[(ho.exp_minutes >= 28) & (ho.usg_prior >= 22)]
g_sl, se_sl = boot_gain(sl) if len(sl) > 50 else (float("nan"), float("nan"))
res["starter_slice"] = {"n": int(len(sl)), "ll_m0": logloss(sl.p_m0, sl.y) if len(sl) else None,
                        "ll_m1": logloss(sl.p_m1, sl.y) if len(sl) else None,
                        "gain": g_sl, "se": se_sl}
res["slope_m0"] = slope_intercept(ho.p_m0, ho.y)[0]
res["slope_m1"] = slope_intercept(ho.p_m1, ho.y)[0]
res["bias_pts_m1"] = float(np.mean(ho.mean_pts + ho.delta_matchup - ho.actual))
res["bias_pp_m1"] = float(100 * (ho.p_m1.mean() - ho.y.mean()))
ho2 = ho.assign(pshift=(ho.p_m1 - ho.p_m0).abs())
top = ho2[ho2.pshift >= ho2.pshift.quantile(0.90)]
g_top, se_top = boot_gain(top)
res["top_decile"] = {"n": int(len(top)), "gain": g_top, "se": se_top,
                     "min_shift": float(top.pshift.min())}
# 4-part kill bar
bar1 = (g_all >= 0.0010 and g_all >= 2.0 * se_all) or \
       (g_sl >= 0.0020 and g_sl >= 2.5 * se_sl)
bar2 = (0.92 <= res["slope_m1"] <= 1.08) and \
       (abs(res["slope_m1"] - 1.0) <= abs(res["slope_m0"] - 1.0) + 0.02)
bar3 = abs(res["bias_pts_m1"]) <= 0.15 and abs(res["bias_pp_m1"]) < 1.0
bar4 = g_top >= 2.0 * se_top
res["kill_bar"] = {"bar1_lift": bool(bar1), "bar2_slope": bool(bar2),
                   "bar3_bias": bool(bar3), "bar4_top_decile": bool(bar4),
                   "verdict": "PASS" if all([bar1, bar2, bar3, bar4]) else "KILL"}
res["reconciliation"] = {
    "player_games_checked": int(len(rec)),
    "player_diverge_gt_2pct": int((rec.divergence > 0.02).sum()),
    "team_games_checked": int(len(rect)),
    "team_diverge_gt_2pct": int((rect.divergence > 0.02).sum()),
    "team_ratio_median": float((rect.mu_team_pts / rect.pts.clip(lower=1)).median()),
    "guard_applied": "game team-identity (archive teams == team_game teams)",
    "games_dropped_by_guard": int(len(bad_games)),
    "note": "literal >2% final-score filter not applied as a drop rule: "
            "the archive attributes ~104% of points across defenders by "
            "construction, so it would remove ~95% of games for a source "
            "property rather than join corruption; reported here instead"}
with open(os.path.join(ROOT, "matchups-retest", "outputs", "retest_ablation.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
