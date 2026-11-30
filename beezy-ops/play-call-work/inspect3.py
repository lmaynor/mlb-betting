import pandas as pd
sc = pd.read_parquet("/home/hatch/workspace/beezy/play-call-work/statcast_master.parquet",
                     columns=["game_pk","at_bat_number","game_date","description","balls","strikes"])
g = sc.groupby(["game_pk","at_bat_number"]).size()
print("rows per PA: mean", g.mean(), "max", g.max(), "share ==1:", (g==1).mean())
print("PAs:", len(g), "rows:", len(sc))
