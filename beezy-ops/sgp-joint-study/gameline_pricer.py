"""Stage B: fundamental (margin,total) joint from the training layer.
Pregame means from rolling-10 team form (ortg/drtg/pace, prior games only);
joint = empirical residual pairs (actual - expected) resampled -- co-occurrence, never
independent marginals. Validates calibration on the training era, then emits Nov 28/29 2026 mus.
Outputs: gameline_model.json (residual pool summary + per-game mus for tape games).
Also saves residual_pairs.npy for the repricer.
"""
import json
import numpy as np
import pandas as pd

DATA = "/home/hatch/workspace/beezy/live-sniper-signals/nba/data"
OUT = "/home/hatch/workspace/beezy/sgp-joint-study"
rng = np.random.default_rng(20261129)

tgs = pd.read_parquet(f"{DATA}/team_game_stats.parquet")
tgs = tgs.sort_values(["team_id", "game_date"]).reset_index(drop=True)

def add_roll(df):
    df = df.copy()
    for col, name in [("ortg", "ortg10"), ("drtg", "drtg10"), ("possessions", "pace10")]:
        df[name] = (df.groupby("team_id")[col]
                      .transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean()))
    df["prior_n"] = df.groupby("team_id").cumcount()
    return df

tgs = add_roll(tgs)

# one row per game with both teams' roll form
home = tgs[tgs.game_id.duplicated(keep=False)]
games = {}
for gid, grp in tgs.groupby("game_id"):
    if len(grp) != 2:
        continue
    games[gid] = grp
meta = pd.read_parquet(f"{DATA}/games.parquet",
                       columns=["game_id", "home_team_id", "away_team_id", "home_tricode",
                                "away_tricode", "final_home_score", "final_away_score", "game_date"])
meta = meta.set_index("game_id")

def mus_for(hrow, arow):
    pace = np.nanmean([hrow.pace10, arow.pace10])
    mu_h = pace * (hrow.ortg10 + arow.drtg10) / 200.0
    mu_a = pace * (arow.ortg10 + hrow.drtg10) / 200.0
    return mu_h, mu_a

resid = []
calib = []  # (p_home_win, home_won, mu_margin, mu_total, margin, total)
for gid, grp in games.items():
    if gid not in meta.index:
        continue
    m = meta.loc[gid]
    if pd.isna(m.final_home_score):
        continue
    hrow = grp[grp.team_id == m.home_team_id]
    arow = grp[grp.team_id == m.away_team_id]
    if len(hrow) != 1 or len(arow) != 1:
        continue
    hrow, arow = hrow.iloc[0], arow.iloc[0]
    if min(hrow.prior_n, arow.prior_n) < 5 or np.isnan(hrow.ortg10) or np.isnan(arow.ortg10):
        continue
    mu_h, mu_a = mus_for(hrow, arow)
    margin = m.final_home_score - m.final_away_score
    total = m.final_home_score + m.final_away_score
    resid.append((margin - (mu_h - mu_a), total - (mu_h + mu_a)))
    calib.append((mu_h - mu_a, mu_h + mu_a, margin, total))
resid = np.array(resid)
np.save(f"{OUT}/residual_pairs.npy", resid)
print("residual games:", len(resid))
print("margin resid: mean %.2f std %.2f | total resid: mean %.2f std %.2f" %
      (resid[:, 0].mean(), resid[:, 0].std(), resid[:, 1].mean(), resid[:, 1].std()))
print("residual corr(margin,total) = %.3f" % np.corrcoef(resid[:, 0], resid[:, 1])[0, 1])

# calibration: bootstrap P(home win) and P(over mu_total) on training games
cal = pd.DataFrame(calib, columns=["mu_margin", "mu_total", "margin", "total"])
idx = rng.choice(len(cal), size=min(900, len(cal)), replace=False)
sub = cal.iloc[idx]
draws = resid[rng.integers(0, len(resid), size=(4000, len(sub)))]
marg_sim = sub.mu_margin.values[None, :] + draws[:, :, 0]
tot_sim = sub.mu_total.values[None, :] + draws[:, :, 1]
p_win = (marg_sim > 0).mean(axis=0)
p_over = (tot_sim > sub.mu_total.values[None, :]).mean(axis=0)
won = (sub.margin.values > 0).astype(float)
over = (sub.total.values > sub.mu_total.values).astype(float)
def cal_table(p, y, label):
    bins = np.quantile(p, np.linspace(0, 1, 9))
    rows = []
    for i in range(8):
        m_ = (p >= bins[i]) & (p <= bins[i + 1] if i == 7 else p < bins[i + 1])
        if m_.sum() > 20:
            rows.append((round(float(p[m_].mean()), 3), round(float(y[m_].mean()), 3), int(m_.sum())))
    print(label, rows)
cal_table(p_win, won, "P(home win) pred vs realized:")
cal_table(p_over, over, "P(over own mu_total) pred vs realized:")
print("Brier P(win): %.4f (coin 0.25)" % np.mean((p_win - won) ** 2))

# ---- 2026-27 team game log from PBP (through Nov 28) for tape-game mus
pbp = pd.read_parquet(f"{DATA}/holdout/ramirobentes/pbp_regular_2027.parquet")
pbp["gd"] = pd.to_datetime(pbp.game_date).dt.date.astype(str)
rows27 = []
for gid, grp in pbp.groupby("game_id"):
    home, away = grp.team_home.iloc[0], grp.team_away.iloc[0]
    fh, fa = int(grp.hs.max()), int(grp.vs.max())
    # possessions via the standard estimator FGA + 0.44*FTA - ORB + TOV per team;
    # ORB identified sequentially (rebounding team == team of the most recent missed shot)
    est = {}
    for team in (home, away):
        t = grp[grp.team_abb == team]
        fga = int(t.msg_type.isin([1, 2]).sum())
        fta = int((t.msg_type == 3).sum())
        tov = int((t.msg_type == 5).sum())
        est[team] = {"fga": fga, "fta": fta, "tov": tov, "orb": 0}
    last_miss_team = None
    for r in grp.sort_values("order").itertuples():
        if r.msg_type == 2 or (r.msg_type == 3 and isinstance(r.description, str) and "MISS" in r.description):
            last_miss_team = r.team_abb
        elif r.msg_type == 4 and last_miss_team is not None:
            if r.team_abb == last_miss_team:
                est[r.team_abb]["orb"] += 1
            last_miss_team = None
    poss = {t: e["fga"] + 0.44 * e["fta"] - e["orb"] + e["tov"] for t, e in est.items()}
    rows27.append({"game_date": grp.gd.iloc[0], "tricode": home, "opp": away,
                   "pts": fh, "opp_pts": fa, "poss": poss[home]})
    rows27.append({"game_date": grp.gd.iloc[0], "tricode": away, "opp": home,
                   "pts": fa, "opp_pts": fh, "poss": poss[away]})
log27 = pd.DataFrame(rows27)
log27["ortg"] = log27.pts / log27.poss * 100
log27["drtg"] = log27.opp_pts / log27.poss * 100
log27 = log27.sort_values(["tricode", "game_date"])
for col, name in [("ortg", "ortg10"), ("drtg", "drtg10"), ("poss", "pace10")]:
    log27[name] = (log27.groupby("tricode")[col]
                        .transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean()))
log27["prior_n"] = log27.groupby("tricode").cumcount()
print("2026-27 log rows:", len(log27), "poss sanity:", log27.poss.describe()[["min", "mean", "max"]].round(1).to_dict())

def mu_for_game(date, home, away, upto_inclusive=False):
    """roll form from games strictly before `date` (or <= date if upto_inclusive)."""
    src = log27[log27.game_date <= date] if upto_inclusive else log27[log27.game_date < date]
    out = {}
    for tri in (home, away):
        t = src[src.tricode == tri]
        if len(t) < 5:
            return None
        last = t.iloc[-1]
        # recompute rolling on the fly from last 10 played games
        last10 = t.tail(10)
        out[tri] = {"ortg10": last10.ortg.mean(), "drtg10": last10.drtg.mean(),
                    "pace10": last10.poss.mean(), "n_prior": len(t)}
    pace = np.mean([out[home]["pace10"], out[away]["pace10"]])
    mu_h = pace * (out[home]["ortg10"] + out[away]["drtg10"]) / 200.0
    mu_a = pace * (out[away]["ortg10"] + out[home]["drtg10"]) / 200.0
    return {"mu_home": float(mu_h), "mu_away": float(mu_a),
            "mu_margin": float(mu_h - mu_a), "mu_total": float(mu_h + mu_a),
            "form": {k: {"n_prior": v["n_prior"]} for k, v in out.items()}}

tape_games = [("2026-11-28", "WAS", "ORL"), ("2026-11-28", "CHA", "BKN"),
              ("2026-11-28", "CHI", "IND"), ("2026-11-28", "MIL", "OKC"),
              ("2026-11-28", "HOU", "PHI"),
              ("2026-11-29", "NYK", "ATL"), ("2026-11-29", "SAS", "BOS"),
              ("2026-11-29", "TOR", "DEN"), ("2026-11-29", "GSW", "LAC"),
              ("2026-11-29", "MEM", "LAL"), ("2026-11-29", "CLE", "MIA"),
              ("2026-11-29", "SAC", "MIN"), ("2026-11-29", "POR", "NOP"),
              ("2026-11-29", "DET", "ORL"), ("2026-11-29", "UTA", "PHX")]
mus = {}
for date, home, away in tape_games:
    key = f"nba:{date}:{away}@{home}"
    m = mu_for_game(date, home, away)
    mus[key] = m
    print(key, None if m is None else (round(m["mu_margin"], 1), round(m["mu_total"], 1)))
json.dump({"resid_n": int(len(resid)),
           "resid_margin_std": float(resid[:, 0].std()),
           "resid_total_std": float(resid[:, 1].std()),
           "resid_corr": float(np.corrcoef(resid[:, 0], resid[:, 1])[0, 1]),
           "mus": mus}, open(f"{OUT}/gameline_model.json", "w"), indent=1)
print("saved gameline_model.json")
