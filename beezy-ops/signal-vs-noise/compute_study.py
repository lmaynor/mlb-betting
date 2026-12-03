"""Signal vs Noise study: beezy replication of the BasketballPredict method.

Data: duck02 player_game_repaired.parquet ONLY.
Population: players with 1,000+ regular-season minutes in BOTH 2024-25 and 2025-26.
Minutes: minutes_official where present, else corrected possession-clock minutes.
Assists: ast_official where present, else reconstructed ast.
Game order within a season: game_id sequence (regular-season ids run in schedule order).
"""
import json
import numpy as np
import pandas as pd

SRC = "/home/hatch/workspace/beezy/refit-program/duck02/player_game_repaired.parquet"
OUT = "/home/hatch/workspace/beezy/signal-vs-noise"

df = pd.read_parquet(SRC)
df = df[df["season_type"] == "regular_season"].copy()
df["min_used"] = df["minutes_official"].fillna(df["minutes"])
df["ast_used"] = df["ast_official"].fillna(df["ast"])
df = df[df["season"].isin(["2024-25", "2025-26"])].copy()
df = df.sort_values(["person_id", "season", "game_id"])

played = df[df["min_used"] > 0].copy()


def season_agg(g):
    """g: one player's played games in one season, sorted by game_id."""
    mins = g["min_used"].sum()
    pts = g["pts"].sum()
    fga = g["fga"].sum()
    fta = g["fta"].sum()
    ftm = g["ftm"].sum()
    fga3 = g["fga3"].sum()
    fgm3 = g["fgm3"].sum()
    fgm = g["fgm"].sum()
    ast = g["ast_used"].sum()
    tov = g["tov"].sum()
    reb = g["reb"].sum()
    gp = len(g)
    home = g[g["is_home"]]
    road = g[~g["is_home"]]
    h_min, r_min = home["min_used"].sum(), road["min_used"].sum()
    h_ppm = home["pts"].sum() / h_min if h_min > 0 else np.nan
    r_ppm = road["pts"].sum() / r_min if r_min > 0 else np.nan
    split = (h_ppm - r_ppm) if (h_min >= 300 and r_min >= 300) else np.nan
    last5 = g.tail(5)["pts"].mean()
    final_game_pts = g.tail(1)["pts"].iloc[0]
    poss_used = fga + 0.44 * fta + tov
    return pd.Series({
        "player_name": g["player_name"].iloc[0],
        "gp": gp, "minutes": mins, "pts": pts, "fga": fga, "fta": fta,
        "ftm": ftm, "fga3": fga3, "fgm3": fgm3, "fgm": fgm, "ast": ast,
        "tov": tov, "reb": reb, "starts": int(g["started"].sum()),
        "home_minutes": h_min, "road_minutes": r_min,
        "home_pts": home["pts"].sum(), "road_pts": road["pts"].sum(),
        "ppm": pts / mins,
        "ppg": pts / gp,
        "poss_used_per_min": poss_used / mins,
        "fga_per_min": fga / mins,
        "fta_per_min": fta / mins,
        "pts_last5_ppg": last5,
        "mpg": mins / gp,
        "ast_per_min": ast / mins,
        "start_rate": g["started"].sum() / gp,
        "ft_pct": (ftm / fta) if fta >= 50 else np.nan,
        "fga3_per_min": fga3 / mins,
        "ts_pct": pts / (2.0 * (fga + 0.44 * fta)),
        "fg3_pct": (fgm3 / fga3) if fga3 >= 100 else np.nan,
        "fg_pct": fgm / fga,
        "fg3a_rate": fga3 / fga,
        "pts_final_game": final_game_pts,
        "home_road_split": split,
        "reb_per_min": reb / mins,
        "reb_per_game": reb / gp,
        "ast_per_game": ast / gp,
        "ast_tov": (ast / tov) if tov > 0 else np.nan,
    })


agg = played.groupby(["person_id", "season"]).apply(season_agg, include_groups=False)
agg = agg.reset_index()

min_by_season = agg.pivot(index="person_id", columns="season", values="minutes")
qualified = min_by_season[(min_by_season["2024-25"] >= 1000) & (min_by_season["2025-26"] >= 1000)].index
print(f"Qualified players (1,000+ min both seasons): {len(qualified)}")

q = agg[agg["person_id"].isin(qualified)].copy()
q.to_csv(f"{OUT}/player_season_aggregates.csv", index=False)

s25 = q[q["season"] == "2024-25"].set_index("person_id")
s26 = q[q["season"] == "2025-26"].set_index("person_id")
joined = s25.join(s26, lsuffix="_25", rsuffix="_26", how="inner")
print(f"Joined rows: {len(joined)}")

BASE_BATTERY = [
    "ppm", "ppg", "poss_used_per_min", "fga_per_min", "fta_per_min",
    "pts_last5_ppg", "mpg", "ast_per_min", "start_rate", "ft_pct",
    "fga3_per_min", "ts_pct", "fg3_pct", "fg_pct", "fg3a_rate",
    "pts_final_game", "home_road_split",
]
TARGETS = {
    "points_per_minute": ("ppm", BASE_BATTERY),
    "rebounds_per_minute": ("ppm".replace("ppm", "reb_per_min"), BASE_BATTERY + ["reb_per_min", "reb_per_game"]),
    "assists_per_minute": ("ast_per_min", BASE_BATTERY + ["ast_per_game", "ast_tov"]),
}


def pearson(x, y):
    m = x.notna() & y.notna()
    n = int(m.sum())
    if n < 3:
        return None, n
    return float(np.corrcoef(x[m], y[m])[0, 1]), n


def spearman(x, y):
    m = x.notna() & y.notna()
    n = int(m.sum())
    if n < 3:
        return None, n
    xr = x[m].rank()
    yr = y[m].rank()
    return float(np.corrcoef(xr, yr)[0, 1]), n


results = {}
spearman_primary = {}
for tname, (tcol, battery) in TARGETS.items():
    results[tname] = {}
    for stat in battery:
        pred, n_pred = pearson(joined[f"{stat}_25"], joined[f"{tcol}_26"])
        rep, n_rep = pearson(joined[f"{stat}_25"], joined[f"{stat}_26"])
        results[tname][stat] = {
            "predicts": pred, "repeats": rep,
            "n": n_pred, "n_repeats": n_rep,
        }
        if tname == "points_per_minute":
            sp, _ = spearman(joined[f"{stat}_25"], joined[f"{tcol}_26"])
            sr, _ = spearman(joined[f"{stat}_25"], joined[f"{stat}_26"])
            spearman_primary[stat] = {"predicts_spearman": sp, "repeats_spearman": sr}

with open(f"{OUT}/values.json", "w") as f:
    json.dump({"qualified_players": int(len(qualified)), "targets": results,
               "spearman_primary_target": spearman_primary}, f, indent=2)

# Independent verification: pandas .corr vs the numpy path above, headline rows
checks = []
for stat, tcol in [("ppm", "ppm"), ("fg_pct", "ppm"), ("home_road_split", "ppm"),
                   ("reb_per_min", "reb_per_min"), ("ast_per_min", "ast_per_min")]:
    a = joined[f"{stat}_25"]
    b = joined[f"{tcol}_26"]
    pandas_r = a.corr(b)
    numpy_r, n = pearson(a, b)
    checks.append((stat, tcol, pandas_r, numpy_r, n, abs(pandas_r - numpy_r)))
    print(f"CHECK {stat} -> {tcol}: pandas={pandas_r:.10f} numpy={numpy_r:.10f} n={n} diff={abs(pandas_r-numpy_r):.2e}")
assert all(c[5] < 1e-9 for c in checks), "verification mismatch"
print("All verification checks passed (pandas vs manual numpy, diff < 1e-9).")

for tname in TARGETS:
    print(f"\n== Target: {tname} ==")
    rows = sorted(results[tname].items(), key=lambda kv: -(kv[1]["predicts"] or -9))
    for stat, v in rows:
        print(f"{stat:22s} predicts={v['predicts']:+.2f} (n={v['n']})  repeats={v['repeats']:+.2f} (n={v['n_repeats']})")
