"""Stage C+D: (1) the owner's pair -- big-man points + point-guard assists, measured joint vs
independence from PBP co-occurrence; (2) latent correlation classes for prop-SGP legs
(hit indicators at each player's own median line; phi -> tetrachoric rho = sin(pi/2 * phi),
exact for median splits of a bivariate normal latent).
Outputs pair_proof.json and corr_classes.json.
"""
import json
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/beezy/sgp-joint-study"
pg = pd.read_parquet(f"{OUT}/player_games.parquet")
ap = pd.read_parquet(f"{OUT}/assist_pairs.parquet")
# possessions lineup coverage is partial: restrict minutes-based conditioning to
# team-games whose summed player minutes are in the sane band (a real game is 240-265)
_tgm = pg.groupby(["game_id", "team"]).minutes.sum().rename("team_min").reset_index()
_tgm["sane"] = _tgm.team_min.between(180, 300)
pg = pg.merge(_tgm[["game_id", "team", "sane"]], on=["game_id", "team"], how="left")
print("sane team-games share: %.3f" % pg.drop_duplicates(["game_id", "team"]).sane.mean())
pg.loc[~pg.sane, "minutes"] = np.nan
priors = pd.read_parquet(
    "/home/hatch/workspace/beezy/live-sniper-signals/nba/data/player_impact_priors.parquet")
name_map = {}
if "person_id" in priors.columns and "player_name" in priors.columns:
    name_map = dict(zip(priors.person_id, priors.player_name))
def nm(pid):
    return name_map.get(int(pid), str(pid))

# ---------- Stage C: role identification per team-season
agg = (pg.groupby(["season", "team", "person_id"])
         .agg(games=("game_id", "nunique"), pts=("pts", "mean"), ast=("ast", "mean"),
              reb=("reb", "mean"), tpm=("tpm", "mean"), minutes=("minutes", "mean"),
              med_minutes=("minutes", "median"))
         .reset_index())
agg = agg[(agg.games >= 30) & (agg.minutes >= 15)]
agg["reb_per_min"] = agg.reb / agg.minutes
agg["ast_per_min"] = agg.ast / agg.minutes
agg["tp_share"] = (agg.tpm * 3) / agg.pts.clip(lower=1)

pair_defs = []
for (season, team), grp in agg.groupby(["season", "team"]):
    guards = grp[grp.ast_per_min >= 0.16].sort_values("ast", ascending=False)
    bigs = grp[(grp.reb_per_min >= 0.20) & (grp.tp_share <= 0.45)].sort_values("pts", ascending=False)
    if len(guards) == 0 or len(bigs) == 0:
        continue
    g = guards.iloc[0]
    b = bigs.iloc[0]
    if g.person_id == b.person_id:
        if len(bigs) > 1:
            b = bigs.iloc[1]
        else:
            continue
    pair_defs.append({"season": season, "team": team, "pg_id": int(g.person_id),
                      "big_id": int(b.person_id), "pg_med_min": float(g.med_minutes),
                      "big_med_min": float(b.med_minutes)})
print("team-season pairs identified:", len(pair_defs))

def joint_stats(d, q):
    lb = d.big_pts.quantile(q); la = d.pg_ast.quantile(q)
    line_b = np.floor(lb - 0.5) + 0.5
    line_a = np.floor(la - 0.5) + 0.5
    ob = (d.big_pts > line_b).astype(float)
    oa = (d.pg_ast > line_a).astype(float)
    joint = float((ob * oa).mean()); m1 = float(ob.mean()); m2 = float(oa.mean())
    return {"line_big": float(line_b), "line_pg": float(line_a), "marg_big": round(m1, 4),
            "marg_pg": round(m2, 4), "joint": round(joint, 4), "indep": round(m1 * m2, 4),
            "gap_pp": round((joint - m1 * m2) * 100, 2)}

results = []
for p in pair_defs:
    sub = pg[(pg.season == p["season"]) & (pg.team == p["team"]) &
             (pg.person_id.isin([p["pg_id"], p["big_id"]]))]
    wide = sub.pivot_table(index="game_id", columns="person_id",
                           values=["pts", "ast", "minutes"], aggfunc="first")
    try:
        d = pd.DataFrame({"big_pts": wide["pts"][p["big_id"]], "pg_ast": wide["ast"][p["pg_id"]],
                          "big_min": wide["minutes"][p["big_id"]],
                          "pg_min": wide["minutes"][p["pg_id"]]}).dropna()
    except KeyError:
        continue
    d = d[(d.big_min >= 0.8 * p["big_med_min"]) & (d.pg_min >= 0.8 * p["pg_med_min"])]
    if len(d) < 30:
        continue
    season_games = pg[(pg.season == p["season"]) & (pg.team == p["team"])].game_id.unique()
    apg = ap[(ap.game_id.isin(season_games)) & (ap.scorer_id == p["big_id"])]
    tot = apg.ast_fg.sum()
    from_pg = apg[apg.assister_id == p["pg_id"]].ast_fg.sum()
    # big's total made FGs and assisted FGs this season-team (for the finisher split):
    results.append({**p, "pg_name": nm(p["pg_id"]), "big_name": nm(p["big_id"]),
                    "n_games": int(len(d)),
                    "big_pts_med": float(d.big_pts.median()), "pg_ast_med": float(d.pg_ast.median()),
                    "count_corr": round(float(np.corrcoef(d.big_pts, d.pg_ast)[0, 1]), 3),
                    "pg_share_of_big_ast_fg": round(float(from_pg / tot), 3) if tot else None,
                    "median_lines": joint_stats(d, 0.5), "pct40_lines": joint_stats(d, 0.4)})
res = pd.DataFrame(results)
print(res[["season", "team", "pg_name", "big_name", "n_games", "count_corr",
           "pg_share_of_big_ast_fg"]].to_string())

def gap_block(df, key):
    gaps = df[key].apply(lambda x: x["gap_pp"]).values
    joints = df[key].apply(lambda x: x["joint"]).values
    indeps = df[key].apply(lambda x: x["indep"]).values
    return {"n_pairs": int(len(df)), "mean_gap_pp": round(float(np.mean(gaps)), 2),
            "median_gap_pp": round(float(np.median(gaps)), 2),
            "share_positive": round(float(np.mean(gaps > 0)), 2),
            "mean_joint": round(float(np.mean(joints)), 4),
            "mean_indep": round(float(np.mean(indeps)), 4)}

summary = {"n_pairs": int(len(res)), "median_lines": gap_block(res, "median_lines"),
           "pct40_lines": gap_block(res, "pct40_lines"),
           "mean_count_corr": round(float(res.count_corr.mean()), 3),
           "mean_pg_share_of_big_ast_fg": round(float(res.pg_share_of_big_ast_fg.mean()), 3),
           "pairs": results}
med_share = res.pg_share_of_big_ast_fg.median()
for label, sub in [("pg_share_high", res[res.pg_share_of_big_ast_fg >= med_share]),
                   ("pg_share_low", res[res.pg_share_of_big_ast_fg < med_share])]:
    if len(sub):
        summary[label] = {"n": int(len(sub)), "median_lines": gap_block(sub, "median_lines"),
                          "mean_count_corr": round(float(sub.count_corr.mean()), 3),
                          "mean_share": round(float(sub.pg_share_of_big_ast_fg.mean()), 3)}
json.dump(summary, open(f"{OUT}/pair_proof.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in summary.items() if k != "pairs"}, indent=1))

# ---------- Stage D: latent correlation classes (vectorized self-merge)
pgx = pg[pg.minutes >= 15].copy()
med = (pgx.groupby(["season", "person_id"])[["pts", "ast", "reb", "tpm"]]
          .median().rename(columns={c: f"{c}_med" for c in ["pts", "ast", "reb", "tpm"]}))
pgx = pgx.join(med, on=["season", "person_id"])
for c in ["pts", "ast", "reb", "tpm"]:
    pgx[f"ov_{c}"] = (pgx[c] > pgx[f"{c}_med"]).astype(float)

classes = {}
def record(cls, x, y):
    x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
    if len(x) < 200:
        return
    phi = np.corrcoef(x, y)[0, 1]
    if np.isnan(phi):
        return
    rho = float(np.sin(np.pi / 2 * phi))
    classes[cls] = {"phi": round(float(phi), 4), "rho": round(rho, 4), "n": int(len(x))}

# same player, cross stat
for s1, s2 in [("pts", "ast"), ("pts", "reb"), ("ast", "reb"), ("pts", "tpm"), ("ast", "tpm"), ("reb", "tpm")]:
    record(f"same_player_{s1}_{s2}", pgx[f"ov_{s1}"], pgx[f"ov_{s2}"])

base = pgx[["game_id", "team", "person_id", "ov_pts", "ov_ast", "ov_reb", "ov_tpm"]]
pairs = base.merge(base, on="game_id", suffixes=("_a", "_b"))
pairs = pairs[pairs.person_id_a < pairs.person_id_b]
same_team = pairs[pairs.team_a == pairs.team_b]
opp = pairs[pairs.team_a != pairs.team_b]
for s in ["pts", "ast", "reb", "tpm"]:
    record(f"same_team_same_{s}", same_team[f"ov_{s}_a"], same_team[f"ov_{s}_b"])
    record(f"opp_same_{s}", opp[f"ov_{s}_a"], opp[f"ov_{s}_b"])
for s1, s2 in [("pts", "ast"), ("pts", "reb"), ("ast", "reb"), ("pts", "tpm"), ("ast", "tpm")]:
    record(f"same_team_{s1}_{s2}", same_team[f"ov_{s1}_a"], same_team[f"ov_{s2}_b"])
    record(f"opp_{s1}_{s2}", opp[f"ov_{s1}_a"], opp[f"ov_{s2}_b"])
json.dump(classes, open(f"{OUT}/corr_classes.json", "w"), indent=1)
print(json.dumps(classes, indent=1))
