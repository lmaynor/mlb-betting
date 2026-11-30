"""Chunked full pitch-level Statcast pull, 2025 + 2026 regular seasons, from
Baseball Savant's public CSV endpoint (the same source the repo loader uses).
The endpoint silently truncates at 25,000 rows, so chunks are 2 days and any
chunk returning exactly 25,000 rows is re-pulled day by day. Resumable."""
import io, time, sys
from datetime import date, timedelta
from pathlib import Path
import requests
import pandas as pd

OUT = Path("/home/hatch/workspace/beezy/play-call-work/savant_raw")
OUT.mkdir(parents=True, exist_ok=True)
URL = ("https://baseballsavant.mlb.com/statcast_search/csv?all=true"
       "&hfPT=&hfAB=&hfBBT=&hfPR=&hfZ=&stadium=&hfBBL=&hfNewZones="
       "&hfGT=R%7C&hfSea=&hfSit=&player_type=pitcher"
       "&hfOuts=&opponent=&pitcher_throws=&batter_stands=&hfSA="
       "&game_date_gt={gt}&game_date_lt={lt}"
       "&team=&position=&hfRO=&home_road=&hfFlag=&metric_1="
       "&min_pitches=0&min_results=0"
       "&group_by=name&sort_col=pitches&sort_order=desc&min_abs=0&type=details")
KEEP = ["game_date", "game_pk", "game_year", "pitcher", "player_name", "batter",
        "stand", "p_throws", "inning", "inning_topbot", "at_bat_number",
        "pitch_number", "pitch_type", "release_speed", "zone", "type",
        "description", "balls", "strikes", "outs_when_up", "on_1b", "on_2b",
        "on_3b", "events", "home_team", "away_team"]
HEADERS = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
SEASONS = [(date(2025, 3, 27), date(2025, 10, 2)), (date(2026, 3, 26), date(2026, 9, 28))]
CAP = 25000

def fetch(gt, lt):
    url = URL.format(gt=gt.isoformat(), lt=lt.isoformat())
    for attempt in range(4):
        try:
            r = requests.get(url, headers=HEADERS, timeout=600)
            r.raise_for_status()
            return pd.read_csv(io.BytesIO(r.content), low_memory=False)
        except Exception as e:
            print("retry", gt, attempt, repr(e)[:120], flush=True)
            time.sleep(10 * (attempt + 1))
    print("FAILED", gt, lt, flush=True)
    sys.exit(1)

def pull(gt, lt):
    name = f"sc_{gt.isoformat()}_{lt.isoformat()}.parquet"
    path = OUT / name
    if path.exists():
        print("skip", name, flush=True)
        return
    df = fetch(gt, lt)
    if len(df) >= CAP and gt < lt:
        print("CAP HIT, splitting", name, len(df), flush=True)
        d = gt
        while d <= lt:
            pull(d, d)
            d += timedelta(days=1)
        return
    if len(df) >= CAP:
        print("SINGLE DAY AT CAP, data loss risk", name, flush=True)
        sys.exit(1)
    cols = [c for c in KEEP if c in df.columns]
    df[cols].to_parquet(path, index=False)
    print("ok", name, len(df), flush=True)
    time.sleep(1)

for start, end in SEASONS:
    d = start
    while d <= end:
        pull(d, min(d + timedelta(days=1), end))
        d += timedelta(days=2)
print("ALL DONE")
