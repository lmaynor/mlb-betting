import pandas as pd
df = pd.read_parquet("/home/hatch/workspace/nfl-gamelines-rerun-data/NFL/nflverse/pbp/pbp_2025.parquet")
print("rows", len(df))
need = ["season","qtr","down","ydstogo","yardline_100","score_differential","play_type",
        "posteam","defteam","game_seconds_remaining","quarter_seconds_remaining","wp"]
print({c: (c in df.columns) for c in need})
print(df["play_type"].value_counts(dropna=False).head(15).to_dict())
sub = df[df["play_type"].isin(["run","pass"])]
print("run/pass rows", len(sub), "downs:", sorted(sub["down"].dropna().unique()))
print(sub[["down","ydstogo","yardline_100","score_differential"]].describe().to_dict())
