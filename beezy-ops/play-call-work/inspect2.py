import pandas as pd
sc = pd.read_parquet("/home/hatch/workspace/beezy/play-call-work/statcast_master.parquet")
sc["game_date"] = pd.to_datetime(sc["game_date"])
print("date range:", sc["game_date"].min(), sc["game_date"].max())
print("rows by year:", sc["game_date"].dt.year.value_counts().sort_index().to_dict())
print("type dist:", sc["type"].value_counts(dropna=False).to_dict())
print("description top:", sc["description"].value_counts().head(12).to_dict())
print("pitch_type dist:", sc["pitch_type"].value_counts(dropna=False).head(20).to_dict())
print("rows 2025:", (sc["game_date"].dt.year == 2025).sum(), "rows 2026:", (sc["game_date"].dt.year == 2026).sum())
sub = sc[sc["game_date"].dt.year == 2025]
print("2025 type dist:", sub["type"].value_counts(dropna=False).to_dict())
print("2025 unique games:", sub["game_pk"].nunique())
