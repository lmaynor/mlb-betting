"""NBA-05 forward panel: OddsAccum raw Odds API snapshots -> long two-sided quote table (trio stats).
Output: work_fwd/quotes_long.parquet (event_id, commence, home, away, ts, book, player, stat, line, over_am, under_am)."""
import json, glob, os, re
import pandas as pd

B = "/home/hatch/workspace/beezy/nba05-work"
MKT = {"player_points": "points", "player_rebounds": "rebounds",
       "player_threes": "threes", "player_threes_made": "threes"}

rows = []
files = sorted(glob.glob(f"{B}/accum_raw/*/props_*.json"))
for f in files:
    day = os.path.basename(os.path.dirname(f))
    hhmm = re.search(r"props_(\d{4})\.json", os.path.basename(f)).group(1)
    ts = pd.Timestamp(f"{day} {hhmm[:2]}:{hhmm[2:]}", tz="UTC")
    try:
        data = json.load(open(f))
    except Exception:
        print("BAD JSON", f); continue
    for ev in data:
        eid, comm = ev.get("id"), ev.get("commence_time")
        home, away = ev.get("home_team"), ev.get("away_team")
        for bk in ev.get("bookmakers", []):
            book = bk["key"]
            for m in bk.get("markets", []):
                stat = MKT.get(m["key"])
                if stat is None:
                    continue
                per = {}
                for o in m.get("outcomes", []):
                    player = o.get("description")
                    if player is None or o.get("point") is None:
                        continue
                    side = o["name"].split()[0].lower()
                    per.setdefault((player, float(o["point"])), {})[side] = int(o["price"])
                for (player, line), sides in per.items():
                    if "over" in sides and "under" in sides:
                        rows.append((eid, comm, home, away, ts, book, player, stat, line,
                                     sides["over"], sides["under"]))
q = pd.DataFrame(rows, columns=["event_id", "commence", "home", "away", "ts", "book",
                                "player", "stat", "line", "over_am", "under_am"])
q["commence"] = pd.to_datetime(q["commence"], utc=True)
q = q.drop_duplicates()
q.to_parquet(f"{B}/work_fwd/quotes_long.parquet", index=False)
print("long rows:", len(q), "| events:", q.event_id.nunique(), "| snapshots:", q.ts.nunique())
print("books:", q.book.value_counts().to_dict())
