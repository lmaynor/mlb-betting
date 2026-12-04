"""MLB next-pitch tables from the full pitch-level Statcast pull (2025+2026).
Output: mlb_tables.json + mlb_provenance.json. Class map (Savant families):
fastball FF/FT/SI/FC/FA, breaking SL/ST/CU/KC/SV/CS, offspeed CH/FS/FO/KN/EP/SC.
balls/strikes in Statcast are the count BEFORE the pitch."""
import glob, json, os
import pandas as pd

FILES = sorted(glob.glob("/home/hatch/workspace/beezy/play-call-work/savant_raw/*.parquet"))
df = pd.concat([pd.read_parquet(f) for f in FILES], ignore_index=True)
raw_rows = len(df)
df = df[df["game_year"].isin([2025, 2026])].copy()
FB = {"FF", "FT", "SI", "FC", "FA"}
BR = {"SL", "ST", "CU", "KC", "SV", "CS"}
OFF = {"CH", "FS", "FO", "KN", "EP", "SC"}
def pclass(pt):
    return "fb" if pt in FB else "br" if pt in BR else "off" if pt in OFF else None
df["pclass"] = df["pitch_type"].map(pclass)
df["count"] = df["balls"].astype(str) + "-" + df["strikes"].astype(str)
df["inzone"] = df["zone"].between(1, 9).where(df["zone"].notna())
COUNTS = [f"{b}-{s}" for b in range(4) for s in range(3)]

def dist_block(sub):
    sub = sub[sub["pclass"].notna()]
    n = len(sub)
    if n == 0:
        return None
    vc = sub["pclass"].value_counts(normalize=True)
    z = sub[sub["inzone"].notna()]
    fb = sub[(sub["pclass"] == "fb") & sub["release_speed"].notna()]
    return {
        "fb": round(float(vc.get("fb", 0)), 4), "br": round(float(vc.get("br", 0)), 4),
        "off": round(float(vc.get("off", 0)), 4), "n": int(n),
        "iz": round(float(z["inzone"].mean()), 4) if len(z) else None,
        "fbv": round(float(fb["release_speed"].mean()), 2) if len(fb) else None,
        "fbv25": round(float(fb["release_speed"].quantile(0.25)), 2) if len(fb) else None,
        "fbv75": round(float(fb["release_speed"].quantile(0.75)), 2) if len(fb) else None,
    }

league = {}
for c in COUNTS:
    league[c] = dist_block(df[df["count"] == c])
by_stand = {}
for c in COUNTS:
    for st in ["L", "R"]:
        b = dist_block(df[(df["count"] == c) & (df["stand"] == st)])
        if b: by_stand[f"{c}|{st}"] = b

# Transitions: sort each at-bat by pitch_number; class of pitch t given count
# before pitch t and class of pitch t-1 in the same at-bat.
d = df.sort_values(["game_pk", "at_bat_number", "pitch_number"])
d["prev_class"] = d.groupby(["game_pk", "at_bat_number"])["pclass"].shift(1)
tr = d[d["prev_class"].notna() & d["pclass"].notna()]
trans = {}
for (c, pc), sub in tr.groupby(["count", "prev_class"]):
    vc = sub["pclass"].value_counts(normalize=True)
    z = sub[sub["inzone"].notna()]
    trans[f"{c}|{pc}"] = {
        "fb": round(float(vc.get("fb", 0)), 4), "br": round(float(vc.get("br", 0)), 4),
        "off": round(float(vc.get("off", 0)), 4), "n": int(len(sub)),
        "iz": round(float(z["inzone"].mean()), 4) if len(z) else None}

# Pitcher layer: 2026, pitchers with >= 800 pitches that season.
d26 = df[df["game_year"] == 2026]
counts26 = d26.groupby("pitcher").size()
qual = counts26[counts26 >= 800].index
names = d26.drop_duplicates("pitcher").set_index("pitcher")["player_name"].to_dict()
pitchers = {}
for pid in qual:
    sub = d26[d26["pitcher"] == pid]
    cells = {}
    for c in COUNTS:
        b = dist_block(sub[sub["count"] == c])
        if b: cells[c] = b
    pitchers[str(pid)] = {"name": names.get(pid), "n": int(counts26[pid]), "counts": cells}

data = {"league": league, "by_stand": by_stand, "transitions": trans, "pitchers": pitchers}
prov = {
    "source": "Baseball Savant statcast_search CSV (full pitch-level), regular season 2025 + 2026, pulled 2026-11-12; bucket master Statcast/statcast_master.parquet is a terminal-pitch-per-PA extract (1 row per PA) and was NOT used",
    "chunk_files": len(FILES), "raw_rows_pulled": int(raw_rows),
    "rows_used": int(len(df)),
    "per_year": {str(y): int(n) for y, n in df.groupby("game_year").size().items()},
    "classed_share": round(float(df["pclass"].notna().mean()), 4),
    "pitchers_qualified_2026_gte800": len(pitchers),
    "transition_rows": int(len(tr)),
}
with open("/home/hatch/workspace/beezy/play-call-work/mlb_tables.json", "w") as f:
    json.dump(data, f)
with open("/home/hatch/workspace/beezy/play-call-work/mlb_provenance.json", "w") as f:
    json.dump(prov, f, indent=1)
print(json.dumps(prov, indent=1))
print("json bytes:", os.path.getsize("/home/hatch/workspace/beezy/play-call-work/mlb_tables.json"))
