#!/usr/bin/env python
"""RES-12 RUN 1: measured tetrachoric correlations vs code-table rho values.
Offline analysis only. Sources are banked game logs (GCS bucket mirrors downloaded
to ./data plus the local sports-leader exports). No code/table edits.
Method: tetrachoric correlation = Gaussian-copula rho solving
  Phi2(Phi^-1(p_a), Phi^-1(p_b); rho) = p_joint
for the pooled 2x2 exceedance table. Stat pairs use each player's own median as
threshold; milestone archetypes use their literal thresholds.
"""
import numpy as np, pandas as pd
from scipy.stats import norm, multivariate_normal
from scipy.optimize import brentq
import os, warnings
warnings.filterwarnings("ignore")
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUT = []

def tetra(a, b):
    a = np.asarray(a, dtype=bool); b = np.asarray(b, dtype=bool)
    n = len(a)
    if n < 30: return np.nan, n
    p_a, p_b, p11 = a.mean(), b.mean(), (a & b).mean()
    if p_a in (0,1) or p_b in (0,1): return np.nan, n
    lo, hi = max(0.0, p_a+p_b-1), min(p_a, p_b)
    if p11 <= lo+1e-9: return -0.99 if p11 < p_a*p_b else 0.0, n
    if p11 >= hi-1e-9: return 0.99, n
    if abs(p11 - p_a*p_b) < 1e-9: return 0.0, n
    za, zb = norm.ppf(p_a), norm.ppf(p_b)
    f = lambda r: multivariate_normal.cdf([za, zb], cov=[[1, r],[r, 1]]) - p11
    try: return float(brentq(f, -0.99, 0.99, xtol=1e-6)), n
    except Exception: return np.nan, n

def rec(pair, source, table_val, tet, n, pearson, thr):
    OUT.append(dict(pair=pair, table_source=source, table_value=table_val,
                    measured_tetrachoric=None if tet is None or (isinstance(tet,float) and np.isnan(tet)) else round(float(tet),3),
                    n=int(n), pearson_diagnostic=None if pearson is None or (isinstance(pearson,float) and np.isnan(pearson)) else round(float(pearson),3),
                    delta=None if tet is None or (isinstance(tet,float) and np.isnan(tet)) else round(float(tet)-table_val,3),
                    thresholds=thr))

def median_pair(df, pid, sa, sb, min_games):
    """Indicators: stat >= player's own median (players with >= min_games rows)."""
    g = df.groupby(pid)[sa].transform("count")
    df = df[g >= min_games].copy()
    if len(df)==0: return None, None, None, 0
    ma = df.groupby(pid)[sa].transform("median"); mb = df.groupby(pid)[sb].transform("median")
    return (df[sa] >= ma).values, (df[sb] >= mb).values, df, len(df)

# ---------------- NBA (hoopR mirror, seasons 2023-2026 files = 2022-23..2025-26) ----
nba = pd.concat([pd.read_parquet(f"{D}/player_box_{y}.parquet") for y in [2023,2024,2025,2026]], ignore_index=True)
nba["minutes"] = pd.to_numeric(nba["minutes"], errors="coerce")
for c in ["points","rebounds","assists","three_point_field_goals_made"]:
    nba[c] = pd.to_numeric(nba[c], errors="coerce")
nba = nba[(nba["did_not_play"]!=True) & (nba["minutes"]>=10)].dropna(subset=["points","rebounds","assists"])
print("NBA rows (min>=10):", len(nba), "games:", nba.game_id.nunique(), "dates:", nba.game_date.min(), nba.game_date.max())

# milestone literal thresholds
t,n = tetra(nba.rebounds>=10, nba.assists>=10)
rec("nba_reb_ast_10_10 (reb>=10 & ast>=10)","sgp_book_pricer.SGP_ARCHETYPES",0.22,t,n,nba[["rebounds","assists"]].corr().iloc[0,1],"literal 9.5 lines, min>=10")
t,n = tetra(nba.points>=10, nba.rebounds>=10)
rec("nba_dd_proxy component pts x reb (both >=10)","sgp_book_pricer.SGP_ARCHETYPES",0.18,t,n,nba[["points","rebounds"]].corr().iloc[0,1],"literal 9.5 lines, min>=10")
t,n = tetra(nba.points>=10, nba.assists>=10)
rec("nba_dd_proxy component pts x ast (both >=10)","sgp_book_pricer.SGP_ARCHETYPES",0.18,t,n,nba[["points","assists"]].corr().iloc[0,1],"literal 9.5 lines, min>=10")
# stat pairs at own-median thresholds
for pair, sa, sb, tv in [
    ("points x rebounds (NBA same-player)","points","rebounds",0.18),
    ("points x assists (NBA same-player)","points","assists",0.15),
    ("rebounds x assists (NBA same-player)","rebounds","assists",0.22),
    ("points x threes (NBA same-player)","points","three_point_field_goals_made",0.70)]:
    ia, ib, sub, n = median_pair(nba.copy(), "athlete_id", sa, sb, 20)
    t,_ = tetra(ia, ib)
    src = "kalshi_rfq_pricer.SGP_CORR_TABLE"
    rec(pair, src, tv, t, n, sub[[sa,sb]].corr().iloc[0,1], "own-median, >=20 games, min>=10")
# archetype aliases sharing the same measured pairs
for pair, tv, key in [("nba_pts_reb_vs_pr (= points x rebounds median)","sgp",0.15),
                      ("nba_pts_ast_vs_pa (= points x assists median)","sgp",0.18),
                      ("nba_reb_ast_vs_ra (= rebounds x assists median)","sgp",0.22)]:
    pass  # covered by rows above; deltas vs archetype values computed in memo from same measured values

# teammate stack: per team-game, playmaker = max-assists player, scorer = max-points other player
rows=[]
med = nba.groupby("athlete_id")[["assists","points"]].median().rename(columns={"assists":"med_ast","points":"med_pts"})
for (gid, tid), g in nba.groupby(["game_id","team_id"]):
    if len(g) < 5: continue
    pm = g.loc[g.assists.idxmax()]
    rest = g[g.athlete_id != pm.athlete_id]
    sc = rest.loc[rest.points.idxmax()]
    if pm.athlete_id not in med.index or sc.athlete_id not in med.index: continue
    rows.append((pm.assists >= med.loc[pm.athlete_id,"med_ast"], sc.points >= med.loc[sc.athlete_id,"med_pts"], pm.assists, sc.points))
tm = pd.DataFrame(rows, columns=["ia","ib","ast","pts"])
t,n = tetra(tm.ia.values, tm.ib.values)
rec("nba_teammate_ast_pts_stack (playmaker ast vs scorer pts, own medians)","sgp_book_pricer.SGP_ARCHETYPES",0.26,t,n,tm[["ast","pts"]].corr().iloc[0,1],"per team-game max-ast / max-pts(other), own-median")

# ---------------- NHL skaters (master, all seasons in file) ----
nhl = pd.read_csv(f"{D}/skater_boxscores_master.csv", low_memory=False)
nhl = nhl[(nhl.played==True) & (nhl.toi_sec>=300)]
print("NHL skater rows (TOI>=300s):", len(nhl), "seasons:", sorted(nhl.season_year.unique()), "games:", nhl.game_id.nunique())
# NHL goals/assists are zero-inflated (own median = 0 for most skaters -> median indicator degenerate),
# so use the prop-relevant literal event thresholds: goals>=1, assists>=1; SOG keeps own-median.
g15 = nhl.groupby("player_id")["goals"].transform("count"); s = nhl[g15>=15]
t,n = tetra(s.goals>=1, s.assists>=1)
rec("goals x assists (NHL same-player)","kalshi_rfq_pricer.SGP_CORR_TABLE",0.18,t,n,s[["goals","assists"]].corr().iloc[0,1],"literal >=1 / >=1 (own-median degenerate: median goals=0), >=15 games, TOI>=300s")
sogmed = s.groupby("player_id")["sog"].transform("median")
t,n = tetra(s.sog>=sogmed, s.goals>=1)
rec("sog x goals (NHL same-player)","kalshi_rfq_pricer.SGP_CORR_TABLE",0.35,t,n,s[["sog","goals"]].corr().iloc[0,1],"sog own-median, goals>=1 literal, >=15 games, TOI>=300s")
# linemate proxy: top-2 TOI skaters per team-game, both >=1 point
rows=[]
for (gid, tid), g in nhl.groupby(["game_id","team_id"]):
    top2 = g.nlargest(2, "toi_sec")
    if len(top2)==2: rows.append((top2.points.iloc[0]>=1, top2.points.iloc[1]>=1, top2.points.iloc[0], top2.points.iloc[1]))
lm = pd.DataFrame(rows, columns=["ia","ib","p1","p2"])
t,n = tetra(lm.ia.values, lm.ib.values)
rec("nhl_linemate_pts_stack PROXY (top-2 TOI teammates both >=1 pt)","sgp_book_pricer.SGP_ARCHETYPES",0.32,t,n,lm[["p1","p2"]].corr().iloc[0,1],"literal 0.5 pt lines; top-2 TOI as linemate proxy (no line-combination data in logs)")

# ---------------- NFL (nflverse player_stats 2022-2025, REG) ----
nfl = pd.concat([pd.read_parquet(f"{D}/player_stats_{y}.parquet") for y in [2022,2023,2024,2025]], ignore_index=True)
nfl = nfl[nfl.season_type=="REG"].copy()
nfl["any_td"] = (nfl.rushing_tds.fillna(0) + nfl.receiving_tds.fillna(0)) >= 1
print("NFL REG rows:", len(nfl), "games:", nfl.game_id.nunique())
# rec_yds x receptions, own median, targets>=1, >=8 games
sub = nfl[nfl.targets>=1].copy()
ia, ib, s2, n = median_pair(sub, "player_id", "receiving_yards", "receptions", 8)
t,_ = tetra(ia, ib)
rec("rec_yds x receptions (NFL same-player)","kalshi_rfq_pricer.SGP_CORR_TABLE",0.78,t,n,s2[["receiving_yards","receptions"]].corr().iloc[0,1],"own-median, targets>=1, >=8 games")
# rush_yds x anytime_td: carries>=1 population; yds leg own-median, TD leg literal >=1
sub = nfl[nfl.carries>=1].copy()
g = sub.groupby("player_id")["rushing_yards"].transform("count"); sub = sub[g>=8]
med = sub.groupby("player_id")["rushing_yards"].transform("median")
t,n = tetra((sub.rushing_yards>=med).values, sub.any_td.values)
rec("rush_yds x anytime_td (NFL same-player)","kalshi_rfq_pricer.SGP_CORR_TABLE",0.32,t,n,sub[["rushing_yards"]].assign(td=sub.any_td.astype(int)).corr().iloc[0,1],"yds own-median, TD>=1 literal, carries>=1, >=8 games")
# rec_yds x anytime_td
sub = nfl[nfl.targets>=1].copy()
g = sub.groupby("player_id")["receiving_yards"].transform("count"); sub = sub[g>=8]
med = sub.groupby("player_id")["receiving_yards"].transform("median")
t,n = tetra((sub.receiving_yards>=med).values, sub.any_td.values)
rec("rec_yds x anytime_td (NFL same-player)","kalshi_rfq_pricer.SGP_CORR_TABLE",0.32,t,n,sub[["receiving_yards"]].assign(td=sub.any_td.astype(int)).corr().iloc[0,1],"yds own-median, TD>=1 literal, targets>=1, >=8 games")
# QB-WR stack: per team-game QB (max pass yds) vs top WR/TE/RB receiver (max rec yds, non-QB), own medians
qbmed = nfl.groupby("player_id")["passing_yards"].median(); wrmed = nfl.groupby("player_id")["receiving_yards"].median()
rows=[]
for (gid, team), g in nfl.groupby(["game_id","team"]):
    q = g.loc[g.passing_yards.idxmax()]
    if q.passing_yards < 50: continue
    recs = g[g.player_id != q.player_id]
    w = recs.loc[recs.receiving_yards.idxmax()]
    if q.player_id not in qbmed.index or w.player_id not in wrmed.index: continue
    rows.append((q.passing_yards >= qbmed[q.player_id], w.receiving_yards >= wrmed[w.player_id], q.passing_yards, w.receiving_yards))
qw = pd.DataFrame(rows, columns=["ia","ib","py","ry"])
t,n = tetra(qw.ia.values, qw.ib.values)
rec("nfl_qb_wr_stack (QB pass yds vs top teammate rec yds, own medians)","sgp_book_pricer.SGP_ARCHETYPES",0.35,t,n,qw[["py","ry"]].corr().iloc[0,1],"per team-game max-pass QB / max-rec non-QB, own-median")

# ---------------- MLB ----
hits = pd.read_csv(f"{D}/batter_hits_features.csv", usecols=["batter","game_pk","season","batter_hits","pa_count"], low_memory=False)
tb = pd.read_csv(f"{D}/batter_tb_features.csv", usecols=["batter","game_pk","batter_total_bases"], low_memory=False)
bat = hits.merge(tb, on=["batter","game_pk"], how="inner")
bat = bat[(bat.pa_count>=3) & (bat.season>=2022)]
print("MLB batter-games (PA>=3, 2022+):", len(bat))
t,n = tetra(bat.batter_hits>=1, bat.batter_total_bases>=2)
rec("mlb_hit_tb_proxy literal (hit>=1 & TB>=2)","sgp_book_pricer.SGP_ARCHETYPES",0.72,t,n,bat[["batter_hits","batter_total_bases"]].corr().iloc[0,1],"literal archetype lines, PA>=3")
ia, ib, s2, n2 = median_pair(bat.copy(), "batter", "batter_hits", "batter_total_bases", 50)
t2,_ = tetra(ia, ib)
rec("hits x tb (MLB same-player, own-median)","kalshi_rfq_pricer.SGP_CORR_TABLE",0.72,t2,n2,s2[["batter_hits","batter_total_bases"]].corr().iloc[0,1],"own-median, >=50 games, PA>=3")
pit = pd.read_csv(f"{D}/pitcher_k_features.csv", usecols=["pitcher","game_pk","game_date","starter_ks","starter_outs"], low_memory=False)
pit["yr"] = pd.to_datetime(pit.game_date).dt.year
pit = pit[pit.yr>=2022].dropna(subset=["starter_ks","starter_outs"])
print("MLB pitcher starts (2022+):", len(pit))
t,n = tetra(pit.starter_ks>=6, pit.starter_outs>=18)
rec("mlb_qs_proxy literal (K>=6 & outs>=18)","sgp_book_pricer.SGP_ARCHETYPES",0.48,t,n,pit[["starter_ks","starter_outs"]].corr().iloc[0,1],"literal archetype lines, starts only")
ia, ib, s2, n2 = median_pair(pit.copy(), "pitcher", "starter_ks", "starter_outs", 20)
t2,_ = tetra(ia, ib)
rec("k_over x outs (MLB same-player, own-median)","kalshi_rfq_pricer.SGP_CORR_TABLE",0.48,t2,n2,s2[["starter_ks","starter_outs"]].corr().iloc[0,1],"own-median, >=20 starts")

res = pd.DataFrame(OUT)
res.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "run1_results.csv"), index=False)
print(res.to_string())
