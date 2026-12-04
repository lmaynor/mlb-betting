import json
import pandas as pd
frames = []
for s in range(2021, 2026):
    d = pd.read_parquet(f"/home/hatch/workspace/nfl-gamelines-rerun-data/NFL/nflverse/pbp/pbp_{s}.parquet",
                        columns=["season", "play_type", "down", "posteam"])
    frames.append(d)
df = pd.concat(frames)
df = df[df["play_type"].isin(["run", "pass"]) & df["down"].isin([1, 2, 3, 4])]
df["is_pass"] = (df["play_type"] == "pass").astype(int)
rates = {str(s): round(float(g["is_pass"].mean()), 4) for s, g in df.groupby("season")}
teams = sorted(df["posteam"].dropna().unique().tolist())
path = "/home/hatch/workspace/beezy/play-call-work/nfl_tables.json"
data = json.load(open(path))
data["season_league_pass"] = rates
data["teams"] = teams
json.dump(data, open(path, "w"))
print("season league pass:", rates)
print("teams:", len(teams))
