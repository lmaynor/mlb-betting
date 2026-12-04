"""MOD-TPS-v1 First Basket head.

Components (all fit on fit seasons only, <s asserted by construction):
  * Bradley-Terry jump-ball ratings from the DUCK-01 opening-tip log
    (both jumpers recorded, winner team known), ridge-shrunk.
  * Predicted jumper per team = starter with the most fit-fold opening
    -tip jump appearances (pregame-knowable: starters + role history).
  * Per-possession FG-make prob a_T per team (fit-fold FGM/poss, EB).
  * Within-team first-FG scorer shares s_i: EB posterior combining
    fit-fold first-basket counts with a prior = 0.5 * first-3-FGA
    share (PBP, first-3-possession usage proxy) + 0.5 * overall FGA
    share (DUCK-02), k = 25 pseudo-counts.
Chain: possessions alternate from the tip winner until a FG falls:
  P(T scores first FG) = a_T [q_T + (1-q_T)(1-a_O)] / (1-(1-a_T)(1-a_O))
  p_1B(i) = P(team_i first) * s_i.
First basket = first MADE FIELD GOAL of period 1 (free throws are not
a basket). Candidate set: the 10 starters (DUCK-02 started flag).
Walk-forward: components fit on 2022-23 -> temperature on 2023-24;
components refit on 2022-23+2023-24 -> graded on 2024-25 + 2025-26.
"""
import json, os
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar

ROOT = os.path.expanduser("~/workspace/beezy")
LANE = os.path.join(ROOT, "mod-tps-v1")
OUT = os.path.join(LANE, "outputs")
os.makedirs(OUT, exist_ok=True)

fb = pd.read_parquet(os.path.join(LANE, "data", "first_basket_raw.parquet"))
fb = fb[fb.mapped & fb.fb_found].copy()
tal = pd.read_parquet(os.path.join(LANE, "data", "first3_tallies.parquet"))
pg = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck02",
                                  "player_game_repaired.parquet"),
                     columns=["game_id", "season", "season_type", "person_id",
                              "player_name", "team_id", "started", "fga", "fgm"])
pg = pg[pg.season_type == "regular_season"]
tg = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables",
                                  "team_game.parquet"),
                     columns=["game_id", "team_id", "season", "poss", "in_quarantine"])
season_of = tg.drop_duplicates("game_id").set_index("game_id").season
fb["season"] = fb.game_id.map(season_of)
quar = set(tg[tg.in_quarantine].game_id)
fb = fb[~fb.game_id.isin(quar)]
tal = tal[~tal.game_id.isin(quar)]
tal["season"] = tal.game_id.map(season_of)

def surname(name):
    parts = str(name).replace(".", "").split()
    return parts[-1].lower() if parts else ""

pg["surname"] = pg.player_name.map(surname)
fb["surname"] = fb.fb_name.map(surname)
# resolve scorer to person_id: unique surname within (game, team)
key = pg.set_index(["game_id", "team_id", "surname"])
fb["person_id"] = np.nan
amb = 0
for i, r in fb.iterrows():
    try:
        m = key.loc[(r.game_id, r.fb_team_id, r.surname)]
    except KeyError:
        continue
    if isinstance(m, pd.DataFrame):
        if len(m) == 1:
            fb.loc[i, "person_id"] = m.person_id.iloc[0]
        else:
            amb += 1
    else:
        fb.loc[i, "person_id"] = m.person_id
fb = fb.dropna(subset=["person_id"])
fb["person_id"] = fb.person_id.astype(int)
starters = pg[pg.started].set_index(["game_id", "person_id"])
fb["scorer_started"] = [ (g, p) in starters.index
                         for g, p in zip(fb.game_id, fb.person_id)]
print("fb games resolved:", len(fb), "ambiguous dropped:", amb,
      "scorer was starter rate:", fb.scorer_started.mean())

jb = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck01",
                                  "jump_ball_log.parquet"))
# DUCK-01 recorded only one jumper id; both jumpers are in the raw
# description ("Jump Ball X vs. Y: Tip to Z", 98% parse rate). Resolve
# both by suffix-normalized surname within the game's DUCK-02 roster.
import re as _re
jb = jb[jb.is_opening_tip & jb.winner_team_id.notna()].copy()
jb["winner_team_id"] = jb.winner_team_id.astype(int)
_ext = jb.description.str.extract(
    _re.compile(r"Jump Ball (.+?) vs\. (.+?): Tip to (.+)$"))
jb["jx"], jb["jy"] = _ext[0], _ext[1]
jb = jb.dropna(subset=["jx", "jy"])

def surname2(name):
    toks = str(name).replace(".", "").lower().split()
    while toks and toks[-1] in ("jr", "sr", "ii", "iii", "iv", "v"):
        toks.pop()
    return toks[-1] if toks else ""

pg["surname2"] = pg.player_name.map(surname2)
key2 = {}
for (g, s), d in pg.groupby(["game_id", "surname2"]):
    if len(d) == 1:
        key2[(g, s)] = (int(d.person_id.iloc[0]), int(d.team_id.iloc[0]))
jb["ja"] = [key2.get((g, surname2(x))) for g, x in zip(jb.game_id, jb.jx)]
jb["jb_"] = [key2.get((g, surname2(x))) for g, x in zip(jb.game_id, jb.jy)]
jb = jb.dropna(subset=["ja", "jb_"])
jb["jumper1_id"] = [a[0] for a in jb.ja]
jb["jumper2_id"] = [a[0] for a in jb.jb_]
jb["t1"] = [a[1] for a in jb.ja]
jb["t2"] = [a[1] for a in jb.jb_]
jb["j1_won"] = (jb.winner_team_id == jb.t1).astype(int)
jb = jb[jb.t1 != jb.t2]
print("BT contests resolved:", len(jb), "of", 5243, "opening tips")

def fit_bt(fit_seasons, ridge=1.0):
    d = jb[jb.season.isin(fit_seasons)]
    players = sorted(set(d.jumper1_id) | set(d.jumper2_id))
    idx = {p: i for i, p in enumerate(players)}
    i1 = d.jumper1_id.map(idx).to_numpy(); i2 = d.jumper2_id.map(idx).to_numpy()
    y = d.j1_won.to_numpy(float)
    def nll(r):
        z = r[i1] - r[i2]
        return float(np.sum(np.logaddexp(0, z) - y * z) + ridge * np.sum(r ** 2))
    def grad(r):
        z = r[i1] - r[i2]
        s = 1 / (1 + np.exp(-z)) - y
        g = np.zeros_like(r)
        np.add.at(g, i1, s); np.add.at(g, i2, -s)
        return g + 2 * ridge * r
    res = minimize(nll, np.zeros(len(players)), jac=grad, method="L-BFGS-B")
    return {p: float(res.x[idx[p]]) for p in players}, len(d)

def fit_components(fit_seasons):
    bt, n_bt = fit_bt(fit_seasons)
    fpg = pg[pg.season.isin(fit_seasons)]
    # jump appearances (for predicted jumper)
    jd = jb[jb.season.isin(fit_seasons)]
    jumps = pd.concat([jd.jumper1_id, jd.jumper2_id]).value_counts().to_dict()
    # a_T: team FGM / poss
    tf = fpg.groupby("team_id").agg(fgm=("fgm", "sum"))
    tp = tg[tg.season.isin(fit_seasons)].groupby("team_id").poss.sum()
    a_lg = float(fpg.fgm.sum() / tp.sum())
    a_team = {t: float((tf.fgm.get(t, 0) + 200 * a_lg) / (tp.get(t, 1) + 200))
              for t in tp.index}
    # priors: overall FGA share + first-3-FGA share per (player, team)
    fga = fpg.groupby(["person_id", "team_id"]).fga.sum()
    fga_team = fpg.groupby("team_id").fga.sum()
    prior_fga = {(p, t): float(v / fga_team[t]) for (p, t), v in fga.items()}
    t3 = tal[tal.season.isin(fit_seasons)].copy()
    t3["surname"] = t3.name.map(surname)
    t3m = t3.merge(pg[["game_id", "team_id", "surname", "person_id"]],
                   on=["game_id", "team_id", "surname"], how="inner")
    c3 = t3m.groupby(["person_id", "team_id"]).size()
    c3_team = t3m.groupby("team_id").size()
    prior_3 = {(p, t): float(v / c3_team[t]) for (p, t), v in c3.items()}
    ffb = fb[fb.season.isin(fit_seasons)]
    fbc = ffb.groupby(["person_id", "fb_team_id"]).size().to_dict()
    return {"bt": bt, "jumps": jumps, "a_team": a_team, "a_lg": a_lg,
            "prior_fga": prior_fga, "prior_3": prior_3, "fb_counts": fbc,
            "n_bt_contests": n_bt}

def predict(df_games, comp):
    """df_games: fb rows (game_id, season). Returns per-starter probs."""
    out = []
    st = pg[pg.game_id.isin(df_games.game_id)]
    st = st[st.started]
    st_by_game = {g: d for g, d in st.groupby("game_id")}
    for r in df_games.itertuples():
        d = st_by_game.get(r.game_id)
        if d is None or len(d) != 10:
            continue
        teams = d.team_id.unique()
        if len(teams) != 2:
            continue
        jumpers, qs = {}, {}
        for t in teams:
            cand = d[d.team_id == t]
            j = max(cand.person_id, key=lambda p: comp["jumps"].get(p, 0))
            jumpers[t] = j
        tA, tB = teams
        rA = comp["bt"].get(jumpers[tA], 0.0); rB = comp["bt"].get(jumpers[tB], 0.0)
        qA = 1 / (1 + np.exp(-(rA - rB)))
        qs[tA], qs[tB] = qA, 1 - qA
        aA = comp["a_team"].get(tA, comp["a_lg"]); aB = comp["a_team"].get(tB, comp["a_lg"])
        den = 1 - (1 - aA) * (1 - aB)
        pfirst = {tA: aA * (qA + (1 - qA) * (1 - aB)) / den,
                  tB: aB * ((1 - qA) + qA * (1 - aA)) / den}
        for t in teams:
            cand = d[d.team_id == t]
            raw, base = [], []
            for p in cand.person_id:
                pri = 0.5 * comp["prior_3"].get((p, t), 0.0) + \
                      0.5 * comp["prior_fga"].get((p, t), 0.0)
                cnt = comp["fb_counts"].get((p, t), 0)
                raw.append(cnt + 25 * pri)
                base.append(pri)
            raw = np.array(raw); base = np.array(base)
            # add-half smoothing over the 5 starters (declared floor;
            # without it, starters with no fit-fold team history get
            # p = 0 and the multiclass LL is dominated by floor games)
            raw = raw + 0.5; base = base + 0.5
            s = raw / raw.sum(); sb = base / base.sum()
            for j, p in enumerate(cand.person_id):
                out.append({"game_id": r.game_id, "season": r.season,
                            "person_id": int(p), "team_id": int(t),
                            "p_1b_raw": float(pfirst[t] * s[j]),
                            "p_1b_base": float(0.5 * sb[j]),
                            "y": int(p == r.person_id),
                            "fb_mapped_starter": bool(r.scorer_started)})
    return pd.DataFrame(out)

def temp_fit(df, col):
    def nll(T):
        tot = 0.0
        for _, g in df.groupby("game_id"):
            lp = np.log(np.clip(g[col].to_numpy(), 1e-12, None)) / T
            lp -= lp.max(); e = np.exp(lp); p = e / e.sum()
            tot -= float(np.sum(g.y.to_numpy() * np.log(np.clip(p, 1e-12, None))))
        return tot / df.game_id.nunique()
    return float(minimize_scalar(nll, bounds=(0.2, 10.0), method="bounded").x)

def temp_apply(df, col, T, newcol):
    df[newcol] = np.nan
    for gid, idx in df.groupby("game_id").groups.items():
        lp = np.log(np.clip(df.loc[idx, col].to_numpy(), 1e-12, None)) / T
        lp -= lp.max(); e = np.exp(lp)
        df.loc[idx, newcol] = e / e.sum()
    return df

def grade(df, col):
    lls, brs, hit, ps, ys = [], [], 0, [], []
    for _, g in df.groupby("game_id"):
        p = g[col].to_numpy(); y = g.y.to_numpy(float)
        lls.append(-float(np.sum(y * np.log(np.clip(p, 1e-12, None)))))
        brs.append(float(np.sum((p - y) ** 2)))
        hit += int(y[np.argmax(p)] > 0)
        ps.append(p); ys.append(y)
    p_all = np.concatenate(ps); y_all = np.concatenate(ys)
    o = np.argsort(p_all); p_s, y_s = p_all[o], y_all[o]
    ece = float(np.mean([abs(p_s[b].mean() - y_s[b].mean()) * len(b) / len(p_s)
                         for b in np.array_split(np.arange(len(p_s)), 10) if len(b)]))
    return {"ll": float(np.mean(lls)), "brier": float(np.mean(brs)),
            "ece_pooled_ovr": ece, "argmax_hit": hit / len(lls),
            "per_game_ll": lls}

comp1 = fit_components(["2022-23"])
fold = fb[(fb.season == "2023-24") & fb.scorer_started]
pred_fold = predict(fold, comp1)
T1 = temp_fit(pred_fold, "p_1b_raw"); Tb = temp_fit(pred_fold, "p_1b_base")
print("1B temperatures:", T1, Tb, "bt contests fit1:", comp1["n_bt_contests"])

comp2 = fit_components(["2022-23", "2023-24"])
ho = fb[(fb.season.isin(["2024-25", "2025-26"])) & fb.scorer_started]
pred = predict(ho, comp2)
pred = temp_apply(pred, "p_1b_raw", T1, "p_1b")
pred = temp_apply(pred, "p_1b_base", Tb, "p_1b_base_t")
gm = grade(pred, "p_1b"); gb = grade(pred, "p_1b_base"); gbt = grade(pred, "p_1b_base_t")
rng = np.random.default_rng(7)
d = np.array(gm.pop("per_game_ll")) - np.array(gb.pop("per_game_ll"))
gbt.pop("per_game_ll")
boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
res = {"n_holdout_games": int(pred.game_id.nunique()),
       "temperature_model": T1, "temperature_baseline": Tb,
       "bt_contests_refit": comp2["n_bt_contests"],
       "model": gm, "baseline": gb, "baseline_tempfit": gbt,
       "paired_ll_model_minus_baseline": {
           "mean": float(d.mean()), "se": float(np.std(boots)),
           "p_diff_lt_0": float(np.mean(np.array(boots) < 0))}}
print(json.dumps(res, indent=1))
pred.to_parquet(os.path.join(OUT, "graded_rows_1b.parquet"), index=False)
with open(os.path.join(OUT, "first_basket_metrics.json"), "w") as fh:
    json.dump(res, fh, indent=1)
