import pandas as pd

sc = pd.read_parquet("/home/hatch/workspace/beezy/play-call-work/statcast_master.parquet")
print("STATCAST rows", len(sc))
print("cols:", list(sc.columns))
if "game_year" in sc.columns:
    print(sc["game_year"].value_counts().sort_index().to_dict())
print(sc.head(2).to_dict("records"))
