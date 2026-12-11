"""Download the 5 banked hoopR season box-score parquets and concatenate them into one
local frame for the runner's --boxscores input. Prints shape/columns/season coverage."""
import json
from pathlib import Path

import pandas as pd
from google.cloud import storage

OUT = Path("/home/hatch/workspace/beezy/rotowire-fix-evidence/boxscores")
client = storage.Client(project="concrete-crow-445205-m4")
bucket = client.bucket("concrete-crow-445205-m4-mlb-data")

frames = []
info = {}
for season in (2022, 2023, 2024, 2025, 2026):
    blob = bucket.blob(f"NBA/hoopr/player_boxscores/player_box_{season}.parquet")
    dest = OUT / f"season_{season}.parquet"
    blob.download_to_filename(str(dest))
    df = pd.read_parquet(dest)
    frames.append(df)
    info[season] = {"rows": len(df), "bytes": dest.stat().st_size}
    print(season, len(df), "rows;", dest.stat().st_size, "bytes")

all_df = pd.concat(frames, ignore_index=True)
combined = OUT / "player_boxscores_2022_2026.parquet"
all_df.to_parquet(combined)
print("combined:", len(all_df), "rows ->", combined)
print("columns:", list(all_df.columns))
print("game_date span:", all_df["game_date"].min(), "->", all_df["game_date"].max())
print("distinct athletes:", all_df["athlete_display_name"].nunique())
(OUT / "boxscores_info.json").write_text(json.dumps(
    {"per_season": info, "combined_rows": len(all_df), "columns": list(all_df.columns)}, indent=1))
