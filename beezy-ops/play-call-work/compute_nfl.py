"""NFL run/pass tables from the local nflverse PBP mirror, seasons 2021-2025.
Output: nfl_tables.json (base-rate levels A-F + team tendency layers) and
nfl_provenance.json. Every rate carries its n; fallback levels are explicit."""
import json
import pandas as pd

SRC = "/home/hatch/workspace/nfl-gamelines-rerun-data/NFL/nflverse/pbp/pbp_{}.parquet"
frames = []
for s in range(2021, 2026):
    d = pd.read_parquet(SRC.format(s), columns=["season", "qtr", "down", "ydstogo",
                          "yardline_100", "score_differential", "play_type",
                          "posteam", "defteam", "game_seconds_remaining"])
    frames.append(d)
df = pd.concat(frames, ignore_index=True)
raw_rows = len(df)
df = df[df["play_type"].isin(["run", "pass"]) & df["down"].isin([1, 2, 3, 4])]
df = df.dropna(subset=["ydstogo", "yardline_100", "score_differential"])
df["down"] = df["down"].astype(int)
df["is_pass"] = (df["play_type"] == "pass").astype(int)

def dist_b(y):
    return "s" if y <= 2 else "m" if y <= 5 else "l" if y <= 9 else "xl"
def zone_b(yl):
    return "goal" if yl <= 10 else "rz" if yl <= 20 else "opp" if yl <= 40 \
        else "mid" if yl <= 59 else "own40" if yl <= 79 else "own20"
def score_b(sd):
    return "d9" if sd <= -9 else "d18" if sd <= -1 else "tie" if sd == 0 \
        else "u18" if sd <= 8 else "u9"
def period_b(q, gsr):
    if q <= 3: return "q13"
    return "q4l" if gsr <= 120 else "q4e"
def fam(down, sd):
    dg = "e" if down <= 2 else "l"
    sg = "d" if sd < 0 else "t" if sd == 0 else "u"
    return dg + sg

df["dist"] = df["ydstogo"].map(dist_b)
df["zone"] = df["yardline_100"].map(zone_b)
df["score"] = df["score_differential"].map(score_b)
df["period"] = [period_b(q, g) for q, g in zip(df["qtr"], df["game_seconds_remaining"])]
df["fam"] = [fam(d, s) for d, s in zip(df["down"], df["score_differential"])]

def agg(cols, prefix):
    g = df.groupby(cols)["is_pass"].agg(["mean", "size"])
    out = {}
    for key, row in g.iterrows():
        k = prefix + "|".join(str(x) for x in (key if isinstance(key, tuple) else (key,)))
        out[k] = [round(float(row["mean"]), 4), int(row["size"])]
    return out

tables = {
    "A": agg(["down", "dist", "zone", "score", "period"], ""),
    "B": agg(["down", "dist", "zone", "score"], ""),
    "C": agg(["down", "dist", "zone"], ""),
    "D": agg(["down", "dist"], ""),
    "E": agg(["down"], ""),
    "F": {"all": [round(float(df["is_pass"].mean()), 4), int(len(df))]},
}

# Team tendency: PROE (pass rate over expectation) per team-season-family, plus overall.
def team_layer(group_col):
    out = {}
    league = df.groupby(["season", "fam"])["is_pass"].mean()
    league_all = df.groupby(["season"])["is_pass"].mean()
    g = df.groupby([group_col, "season", "fam"])["is_pass"].agg(["mean", "size"])
    ga = df.groupby([group_col, "season"])["is_pass"].agg(["mean", "size"])
    for (team, season), row in ga.iterrows():
        out[f"{team}|{season}|ALL"] = [round(float(row["mean"] - league_all[season]) * 100, 2), int(row["size"])]
    for (team, season, f), row in g.iterrows():
        out[f"{team}|{season}|{f}"] = [round(float(row["mean"] - league[(season, f)]) * 100, 2), int(row["size"])]
    return out

data = {
    "levels": tables,
    "offense": team_layer("posteam"),
    "defense": team_layer("defteam"),
}
prov = {
    "source": "nflverse PBP mirror (local copy of GCS NFL/nflverse), pbp_2021..pbp_2025",
    "raw_pbp_rows_5_seasons": int(raw_rows),
    "run_pass_plays_used": int(len(df)),
    "per_season": {str(s): int(n) for s, n in df.groupby("season").size().items()},
    "league_pass_rate": round(float(df["is_pass"].mean()), 4),
    "bucket_counts": {k: len(v) for k, v in tables.items()},
    "thin_threshold_n": 150,
}
with open("/home/hatch/workspace/beezy/play-call-work/nfl_tables.json", "w") as f:
    json.dump(data, f)
with open("/home/hatch/workspace/beezy/play-call-work/nfl_provenance.json", "w") as f:
    json.dump(prov, f, indent=1)
import os
print(json.dumps(prov, indent=1))
print("json bytes:", os.path.getsize("/home/hatch/workspace/beezy/play-call-work/nfl_tables.json"))
