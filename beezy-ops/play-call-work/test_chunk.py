import requests, io, sys
import pandas as pd
URL = ("https://baseballsavant.mlb.com/statcast_search/csv?all=true"
       "&hfPT=&hfAB=&hfBBT=&hfPR=&hfZ=&stadium=&hfBBL=&hfNewZones="
       "&hfGT=R%7C&hfSea=&hfSit=&player_type=pitcher"
       "&hfOuts=&opponent=&pitcher_throws=&batter_stands=&hfSA="
       "&game_date_gt={gt}&game_date_lt={lt}"
       "&team=&position=&hfRO=&home_road=&hfFlag=&metric_1="
       "&min_pitches=0&min_results=0"
       "&group_by=name&sort_col=pitches&sort_order=desc&min_abs=0&type=details")
url = URL.format(gt="2025-04-01", lt="2025-04-03")
r = requests.get(url, headers={"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}, timeout=300)
print("status", r.status_code, "bytes", len(r.content))
df = pd.read_csv(io.BytesIO(r.content), low_memory=False)
print("rows", len(df))
print("has pitch_number:", "pitch_number" in df.columns)
print([c for c in df.columns][:50])
print(df[["game_date","pitch_type","balls","strikes"]].head(3).to_dict("records"))
