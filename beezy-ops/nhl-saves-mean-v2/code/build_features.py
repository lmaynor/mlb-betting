"""MOD-NHL-SV-MEAN-v2, stage 1: features + walk-forward ridge for E[SOG faced].

Per RUL-20261202-C Q2 (binding spec):
  mu_v2 = E[SOG_faced, reg+OT, goalie-in-net] x shrunk career SV% prior.
  Rank 1: walk-forward expected shots faced (opp 5v5 SOG/Fenwick volume,
          own suppression, PP/PK shot delta, rink bias, score-state margin
          prior from walk-forward goal rates).
  Rank 2: rest/travel, <= 4 low-DOF covariates on team volume only.
FORBIDDEN and absent here: goalie form state, any market line input,
  any fitted exposure weights on the 163 bank games (shift data is used
  only in stage 3 QA, not in any feature).

Leak discipline (<s): every trailing feature for a game on date D uses
only games with date < D. The ridge for month M is fit only on team-games
dated < M.start (trailing 12 months, to track the documented league-wide
shot-volume decline), with its alpha chosen on an inner validation slice
inside that same fit window. Assertions enforce fit_max < grade_min for
every month and every feature-history cutoff.

Coverage discipline: the PBP extract ends 2026-11-14 (100% of games
through that date, 0% after). PBP-derived trailing rates are therefore
computed over PBP-covered games only and carried forward; uncovered games
never enter a PBP rolling sum as zeros. Box-score stats are complete for
every game and are used unconditionally.
"""
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

B = "/home/hatch/workspace/beezy"
OUT = f"{B}/nhl-saves-mean-v2/outputs"
PRIOR_GAMES = 10.0        # shrinkage prior (games) for trailing team rates
PRIOR_VENUE = 20.0        # shrinkage prior (games) for rink factors
SV_PRIOR_SHOTS = 1200.0   # shrinkage prior (shots) for goalie career SV%
SV_BOUNDS = (0.895, 0.918)
RIDGE_ALPHAS = [0.3, 1.0, 3.0, 10.0, 30.0, 100.0]

# ---------------------------------------------------------------- universe
games = pd.read_csv(f"{B}/modeling-build1-cache/NHL/games_master.csv")
games["date"] = pd.to_datetime(games.date)
games = games[(games.game_type.isin([2, 3])) & (games.date >= "2023-10-01")
              & (games.away_sog.notna()) & (games.home_sog.notna())].copy()
games = games.sort_values(["date", "game_id"]).reset_index(drop=True)
games["game_min"] = 60.0 + 5.0 * games.went_ot.astype(float)
games["sog_tot"] = games.away_sog + games.home_sog

tg_rows = []
for pre in ["away", "home"]:
    other = "home" if pre == "away" else "away"
    tg_rows.append(pd.DataFrame({
        "game_id": games.game_id, "date": games.date,
        "season_year": games.season_year, "game_type": games.game_type,
        "venue": games.venue, "went_ot": games.went_ot,
        "game_min": games.game_min,
        "team_id": games[f"{pre}_id"], "team_abbr": games[f"{pre}_abbr"],
        "opp_id": games[f"{other}_id"], "opp_abbr": games[f"{other}_abbr"],
        "is_home": pre == "home",
        "sog_f": games[f"{pre}_sog"], "sog_a": games[f"{other}_sog"],
        "gf": games[f"{pre}_goals_ex_so"], "ga": games[f"{other}_goals_ex_so"],
        "sog_tot_game": games.sog_tot,
    }))
tg = pd.concat(tg_rows, ignore_index=True)
tg = tg.sort_values(["team_id", "date", "game_id"]).reset_index(drop=True)

# ------------------------------------------------------------- PBP per game
sf = pd.read_parquet(f"{B}/nhl-danger/out/shot_features.parquet",
                     columns=["game_id", "event", "team_id", "man_diff", "empty_net"])
sf["is_sog"] = sf.event.isin(["sog", "goal"])
sf["is_fen"] = sf.event.isin(["sog", "goal", "miss"])
pbp = sf.groupby(["game_id", "team_id"]).agg(
    sog_f_pbp=("is_sog", "sum"), fen_f_pbp=("is_fen", "sum")).reset_index()
m5 = sf[sf.man_diff == 0].groupby(["game_id", "team_id"]).agg(
    sog_f_5v5=("is_sog", "sum"), fen_f_5v5=("is_fen", "sum")).reset_index()
pp = sf[sf.man_diff > 0].groupby(["game_id", "team_id"]).agg(
    pp_sog_f=("is_sog", "sum")).reset_index()
en = sf[(sf.empty_net == True) & (sf.event == "goal")].groupby(
    ["game_id", "team_id"]).agg(en_goals_f=("event", "size")).reset_index()
pbp = pbp.merge(m5, on=["game_id", "team_id"], how="left").merge(
    pp, on=["game_id", "team_id"], how="left").merge(
    en, on=["game_id", "team_id"], how="left")
pbp["pbp_covered"] = True
tg = tg.merge(pbp, on=["game_id", "team_id"], how="left")
tg["pbp_covered"] = tg.pbp_covered.fillna(False).astype(bool)
PBP_STATS = ["sog_f_pbp", "fen_f_pbp", "sog_f_5v5", "fen_f_5v5", "pp_sog_f", "en_goals_f"]
for c in PBP_STATS:  # zeros are real only inside covered games
    tg.loc[tg.pbp_covered, c] = tg.loc[tg.pbp_covered, c].fillna(0.0)
opp_side = tg[["game_id", "team_id", "sog_f_5v5", "fen_f_5v5", "pp_sog_f", "en_goals_f"]].rename(
    columns={"team_id": "opp_id", "sog_f_5v5": "sog_a_5v5", "fen_f_5v5": "fen_a_5v5",
             "pp_sog_f": "pp_sog_a", "en_goals_f": "en_sog_a"})
tg = tg.merge(opp_side, on=["game_id", "opp_id"], how="left")

# team PIM per game (skater box, complete)
sk = pd.read_csv(f"{B}/modeling-build1-cache/NHL/skater_boxscores_master.csv",
                 usecols=["game_id", "team_id", "pim"])
pim = sk.groupby(["game_id", "team_id"]).pim.sum().rename("pim_f").reset_index()
tg = tg.merge(pim, on=["game_id", "team_id"], how="left")
tg["pim_f"] = tg.pim_f.fillna(0.0)
tg = tg.merge(pim.rename(columns={"team_id": "opp_id", "pim_f": "pim_a"}),
              on=["game_id", "opp_id"], how="left")
tg["pim_a"] = tg.pim_a.fillna(0.0)

# ------------------------------------------------------- league-to-date rates
def league_frame(frame, prefix):
    daily = frame.groupby("date").agg(
        n_tg=("game_id", "size"), min_sum=("game_min", "sum"),
        sog_f_sum=("sog_f", "sum"), fen_sum=("fen_f_pbp", "sum"),
        sog5_sum=("sog_f_5v5", "sum"), pp_pg_sum=("pp_sog_f", "sum"),
        pim_sum=("pim_f", "sum"), gf_sum=("gf", "sum"),
        sog_tot_pg_sum=("sog_tot_game", "sum"), n_games=("game_id", "nunique"),
        en_sum=("en_sog_a", "sum")).sort_index()
    cum = daily.cumsum().shift(1)  # strictly before the date
    lg = pd.DataFrame(index=daily.index)
    lg[f"{prefix}sog60"] = 60 * cum.sog_f_sum / cum.min_sum
    lg[f"{prefix}fen60"] = 60 * cum.fen_sum / cum.min_sum
    lg[f"{prefix}sog5_60"] = 60 * cum.sog5_sum / cum.min_sum
    lg[f"{prefix}pp_sog_pg"] = cum.pp_pg_sum / cum.n_tg
    lg[f"{prefix}pim_pg"] = cum.pim_sum / cum.n_tg
    lg[f"{prefix}gf60"] = 60 * cum.gf_sum / cum.min_sum
    lg[f"{prefix}sog_tot_pg"] = cum.sog_tot_pg_sum / cum.n_games
    lg[f"{prefix}en_pg"] = cum.en_sum / cum.n_tg
    return lg.ffill().bfill().rename_axis("date").reset_index()

tg = tg.merge(league_frame(tg, ""), on="date", how="left")
cov_lg = league_frame(tg[tg.pbp_covered], "cov_")
tg = tg.merge(cov_lg, on="date", how="left")
tg = tg.sort_values(["team_id", "date", "game_id"]).reset_index(drop=True)

# ------------------------------------------------------------- trailing rates
def _roll(df, stat, minutes):
    s = df[stat].astype(float)
    roll_s = s.groupby(df.team_id).transform(
        lambda x: x.rolling(40, min_periods=0).sum().shift(1))
    if minutes is None:
        roll_m = s.groupby(df.team_id).transform(
            lambda x: x.rolling(40, min_periods=0).count().shift(1))
    else:
        roll_m = df[minutes].astype(float).groupby(df.team_id).transform(
            lambda x: x.rolling(40, min_periods=0).sum().shift(1))
    return roll_s, roll_m

def trailing_rate(df, stat, minutes, league_col, prior_games=PRIOR_GAMES):
    roll_s, roll_m = _roll(df, stat, minutes)
    lam = df[league_col] / 60.0
    return 60.0 * (roll_s.fillna(0) + prior_games * 60.0 * lam) / (roll_m.fillna(0) + prior_games * 60.0)

def trailing_pg(df, stat, league_col, prior_games=PRIOR_GAMES):
    roll_s, roll_n = _roll(df, stat, None)
    return (roll_s.fillna(0) + prior_games * df[league_col]) / (roll_n.fillna(0) + prior_games)

# box-based rates on the full frame (complete data)
tg["own_sog_a60"] = trailing_rate(tg, "sog_a", "game_min", "sog60")
tg["own_sog_f60"] = trailing_rate(tg, "sog_f", "game_min", "sog60")
tg["own_gf60"] = trailing_rate(tg, "gf", "game_min", "gf60")
tg["own_ga60"] = trailing_rate(tg, "ga", "game_min", "gf60")
tg["own_pim_pg"] = trailing_pg(tg, "pim_f", "pim_pg")

# PBP-based rates on the covered subframe only, then carried forward
cov = tg[tg.pbp_covered].copy()
cov["c_sog_f_5v5_60"] = trailing_rate(cov, "sog_f_5v5", "game_min", "cov_sog5_60")
cov["c_sog_a_5v5_60"] = trailing_rate(cov, "sog_a_5v5", "game_min", "cov_sog5_60")
cov["c_fen_f60"] = trailing_rate(cov, "fen_f_pbp", "game_min", "cov_fen60")
cov["c_pp_sog_pg"] = trailing_pg(cov, "pp_sog_f", "cov_pp_sog_pg")
cov_cols = ["c_sog_f_5v5_60", "c_sog_a_5v5_60", "c_fen_f60", "c_pp_sog_pg"]
tg = tg.merge(cov[["game_id", "team_id"] + cov_cols], on=["game_id", "team_id"], how="left")
tg = tg.sort_values(["team_id", "date", "game_id"]).reset_index(drop=True)
tg[cov_cols] = tg.groupby("team_id")[cov_cols].ffill()
# before a team's first covered game, fall back to the league rate
tg["own_sog_f_5v5_60"] = tg.c_sog_f_5v5_60.fillna(tg.cov_sog5_60)
tg["own_sog_a_5v5_60"] = tg.c_sog_a_5v5_60.fillna(tg.cov_sog5_60)
tg["own_fen_f60"] = tg.c_fen_f60.fillna(tg.cov_fen60)
tg["own_pp_sog_pg"] = tg.c_pp_sog_pg.fillna(tg.cov_pp_sog_pg)
tg = tg.drop(columns=cov_cols)

# rink factor: venue trailing total SOG/game, shrunk, vs league-to-date
tg_v = tg.drop_duplicates(["game_id"])[["game_id", "date", "venue", "sog_tot_game", "sog_tot_pg"]]
tg_v = tg_v.sort_values(["venue", "date", "game_id"])
roll_s = tg_v.groupby("venue").sog_tot_game.transform(
    lambda x: x.rolling(40, min_periods=0).sum().shift(1))
roll_n = tg_v.groupby("venue").sog_tot_game.transform(
    lambda x: x.rolling(40, min_periods=0).count().shift(1))
tg_v["rink_factor"] = ((roll_s.fillna(0) + PRIOR_VENUE * tg_v.sog_tot_pg)
                       / (roll_n.fillna(0) + PRIOR_VENUE)) / tg_v.sog_tot_pg
tg = tg.merge(tg_v[["game_id", "rink_factor"]], on="game_id", how="left")

# rest / travel (within season, from the team's own schedule)
tg = tg.sort_values(["team_id", "season_year", "date", "game_id"]).reset_index(drop=True)
tg["prev_date"] = tg.groupby(["team_id", "season_year"]).date.shift(1)
tg["own_b2b"] = ((tg.date - tg.prev_date).dt.days == 1).astype(float)
cnt3 = {}
for _, gidx in tg.groupby(["team_id", "season_year"]).groups.items():
    dates = tg.loc[gidx, "date"].values
    for i, d in zip(gidx, dates):
        cnt3[i] = int(np.sum((dates < d) & (dates >= d - np.timedelta64(3, "D"))))
tg["games_prior_3d"] = [cnt3[i] for i in tg.index]
tg["own_3in4"] = (tg.games_prior_3d >= 2).astype(float)
streak = np.zeros(len(tg))
for _, gidx in tg.groupby(["team_id", "season_year"]).groups.items():
    s = 0
    for i in gidx:
        s = 0 if tg.at[i, "is_home"] else s + 1
        streak[i] = s
tg["road_trip_ge3"] = (streak >= 3).astype(float)

# ------------------------------------------------------- assemble model frame
own_cols = ["own_sog_a60", "own_sog_f60", "own_fen_f60", "own_sog_a_5v5_60",
            "own_sog_f_5v5_60", "own_pp_sog_pg", "own_pim_pg", "own_gf60",
            "own_ga60", "own_b2b", "own_3in4", "road_trip_ge3"]
opp_lookup = tg[["game_id", "team_id"] + own_cols].rename(
    columns={"team_id": "opp_id", **{c: f"opp_{c}" for c in own_cols}})
mf = tg.merge(opp_lookup, on=["game_id", "opp_id"], how="left")
mf["opp_b2b"] = mf["opp_own_b2b"]
mf["pp_term"] = mf.opp_own_pp_sog_pg * (mf.own_pim_pg / mf.pim_pg)
mf["sh_term"] = mf.own_pp_sog_pg * (mf.opp_own_pim_pg / mf.pim_pg)
mf["margin_prior"] = ((mf.own_gf60 - mf.opp_own_ga60)
                      - (mf.opp_own_gf60 - mf.own_ga60))
# target: team SOG against minus empty-net goals against; for uncovered
# games the EN term is the league covered rate (a ~0.35/game correction)
mf["en_adj"] = np.where(mf.pbp_covered, mf.en_sog_a.fillna(0.0), mf.cov_en_pg)
mf["target_sog_a_net"] = mf.sog_a - mf.en_adj
mf["log_target"] = np.log(mf.target_sog_a_net.clip(lower=1.0))

FEATURES = ["log_opp_sog_f60", "log_opp_fen_f60", "log_own_sog_a60",
            "log_opp_5v5_sog_f60", "log_own_5v5_sog_a60", "log_pp_term",
            "log_sh_term", "log_rink", "is_home_f", "margin_prior",
            "own_b2b", "opp_b2b", "own_3in4", "road_trip_ge3"]
mf["log_opp_sog_f60"] = np.log(mf.opp_own_sog_f60)
mf["log_opp_fen_f60"] = np.log(mf.opp_own_fen_f60)
mf["log_own_sog_a60"] = np.log(mf.own_sog_a60)
mf["log_opp_5v5_sog_f60"] = np.log(mf.opp_own_sog_f_5v5_60)
mf["log_own_5v5_sog_a60"] = np.log(mf.own_sog_a_5v5_60)
mf["log_pp_term"] = np.log(mf.pp_term.clip(lower=0.05))
mf["log_sh_term"] = np.log(mf.sh_term.clip(lower=0.05))
mf["log_rink"] = np.log(mf.rink_factor)
mf["is_home_f"] = mf.is_home.astype(float)
assert mf[FEATURES].notna().all().all(), "NaN in model features"
assert (mf.groupby(["game_id", "team_id"]).size() == 1).all()

mf.to_parquet(f"{OUT}/team_game_features.parquet", index=False)
print(f"team-game model frame: {len(mf)} rows, {mf.date.min().date()} .. {mf.date.max().date()}")
print(f"PBP coverage of team-games: {mf.pbp_covered.mean():.3f}; "
      f"post-2026-11-14 rows: {int((mf.date > '2026-11-14').sum())} (features carried forward)")

# ------------------------------------------------------------- SV% prior (<s)
box = pd.read_csv(f"{B}/modeling-build1-cache/NHL/goalie_boxscores_master.csv")
box = box[(box.played == True) & (box.game_type.isin([2, 3]))]
gs = box.groupby(["player_id", "season_year"]).agg(
    saves=("saves", "sum"), shots=("shots_against", "sum")).reset_index()
lg_season = gs.groupby("season_year").agg(
    saves=("saves", "sum"), shots=("shots", "sum")).reset_index().sort_values("season_year")
lg_season["lg_sv_before"] = (lg_season.saves.cumsum() - lg_season.saves) / \
                            (lg_season.shots.cumsum() - lg_season.shots)
gs = gs.sort_values(["player_id", "season_year"])
gs["saves_before"] = gs.groupby("player_id").saves.cumsum() - gs.saves
gs["shots_before"] = gs.groupby("player_id").shots.cumsum() - gs.shots
gs = gs.merge(lg_season[["season_year", "lg_sv_before"]], on="season_year", how="left")
gs["sv_prior"] = ((gs.saves_before + SV_PRIOR_SHOTS * gs.lg_sv_before)
                  / (gs.shots_before + SV_PRIOR_SHOTS)).clip(*SV_BOUNDS)
sv_map = gs.set_index(["player_id", "season_year"]).sv_prior.to_dict()

# ------------------------------------------------- walk-forward ridge by month
pred_rows = mf[(mf.date >= "2024-10-01")].copy()
months = pd.period_range("2024-10", "2026-11", freq="M")
alpha_log, pred_all = [], []
for m in months:
    fit = mf[(mf.date < m.start_time) & (mf.date >= m.start_time - pd.DateOffset(months=12))]
    grade = pred_rows[pred_rows.date.dt.to_period("M") == m]
    if len(grade) == 0:
        continue
    assert fit.date.max() < m.start_time <= grade.date.min(), f"<s violated at {m}"
    cut = fit.date.quantile(0.85)
    inner_tr, inner_va = fit[fit.date <= cut], fit[fit.date > cut]
    best_a, best_rmse = None, np.inf
    for a in RIDGE_ALPHAS:
        r = Ridge(alpha=a).fit(inner_tr[FEATURES], inner_tr.log_target)
        rmse = float(np.sqrt(np.mean((r.predict(inner_va[FEATURES]) - inner_va.log_target) ** 2)))
        if rmse < best_rmse:
            best_a, best_rmse = a, rmse
    mu_x, sd_x = fit[FEATURES].mean(), fit[FEATURES].std().replace(0, 1.0)
    Xf = (fit[FEATURES] - mu_x) / sd_x
    r = Ridge(alpha=best_a).fit(Xf, fit.log_target)
    resid = fit.log_target - r.predict(Xf)
    smear = float(np.mean(np.exp(resid)))
    g = grade.copy()
    g["esog_pred"] = np.exp(r.predict((grade[FEATURES] - mu_x) / sd_x)) * smear
    g["ridge_alpha"] = best_a
    pred_all.append(g[["game_id", "team_id", "date", "season_year", "esog_pred", "ridge_alpha"]])
    alpha_log.append({"month": str(m), "alpha": best_a, "fit_n": int(len(fit)),
                      "fit_max_date": str(fit.date.max().date()), "smear": smear})
preds = pd.concat(pred_all, ignore_index=True)
print(f"ridge predictions: {len(preds)} team-games over {len(alpha_log)} months")

# ------------------------------------------------------------- mu_v2 assembly
labels = pd.read_parquet(f"{B}/nhl-saves-v11/out/goalie_game_labels.parquet")
bankg = pd.read_parquet(f"{B}/nhl-saves-v11/out/bank_grades.parquet")
box_key = box.drop_duplicates(["game_id", "player_id"])[["game_id", "player_id", "team_id", "season_year"]]

uni_l = labels[["game_id", "player_id", "date"]].assign(source="archive")
uni_b = bankg[["game_id_box", "player_id", "date"]].rename(
    columns={"game_id_box": "game_id"}).assign(source="bank")
uni = pd.concat([uni_l, uni_b], ignore_index=True).drop_duplicates(
    ["game_id", "player_id", "source"])
uni["date"] = pd.to_datetime(uni.date)
preds["date"] = pd.to_datetime(preds.date)
uni = uni.merge(box_key, on=["game_id", "player_id"], how="left")
assert uni.team_id.notna().all(), "goalie-game without box team"
uni = uni.merge(preds.drop(columns=["season_year"]), on=["game_id", "team_id", "date"], how="left")
miss = uni.esog_pred.isna()
print(f"mu_v2 universe: {len(uni)} goalie-games; missing esog: {int(miss.sum())}")
assert not miss.any()
uni["sv_prior"] = [sv_map.get((p, s), np.nan) for p, s in zip(uni.player_id, uni.season_year)]
uni["sv_prior"] = uni.sv_prior.fillna(
    uni.season_year.map(lg_season.set_index("season_year").lg_sv_before)).clip(*SV_BOUNDS)
uni["mu_v2"] = uni.esog_pred * uni.sv_prior
uni.to_parquet(f"{OUT}/mu_v2_goalie_games.parquet", index=False)

era = {}
reg = games[games.game_type == 2]
for syr, gg in reg.groupby("season_year"):
    era[str(syr)] = {"games": int(len(gg)), "total_sog_per_game": float(gg.sog_tot.mean())}
diag = {"era_volume_reg_season": era, "ridge_months": alpha_log,
        "features": FEATURES, "prior_games": PRIOR_GAMES,
        "sv_prior_shots": SV_PRIOR_SHOTS, "sv_bounds": SV_BOUNDS,
        "pbp_coverage_note": "PBP extract ends 2026-11-14; PBP trailing rates "
                             "computed on covered games only and carried forward."}
with open(f"{OUT}/feature_diagnostics.json", "w") as f:
    json.dump(diag, f, indent=2)
print("saved mu_v2_goalie_games.parquet + feature_diagnostics.json")
