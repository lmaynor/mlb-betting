"""Merge NFL + MLB tables into the single JSON the app embeds, with a meta block."""
import json, os
W = "/home/hatch/workspace/beezy/play-call-work"
nfl = json.load(open(f"{W}/nfl_tables.json"))
nflp = json.load(open(f"{W}/nfl_provenance.json"))
mlb = json.load(open(f"{W}/mlb_tables.json"))
mlbp = json.load(open(f"{W}/mlb_provenance.json"))
app = {
    "meta": {
        "nfl_seasons": "2021-2025",
        "nfl_plays": nflp["run_pass_plays_used"],
        "nfl_thin_n": 150,
        "nfl_team_shrink_k": 400,
        "nfl_team_cap_pp": 8,
        "mlb_seasons": "2025-2026",
        "mlb_pitches": mlbp["rows_used"],
        "mlb_pitcher_shrink_k": 300,
        "mlb_pitcher_min_pitches_2026": 800,
    },
    "nfl": nfl,
    "mlb": mlb,
}
out = f"{W}/play_call_data.json"
with open(out, "w") as f:
    json.dump(app, f, separators=(",", ":"))
print("bytes:", os.path.getsize(out))
print("mlb pitchers:", len(mlb["pitchers"]), "transitions:", len(mlb["transitions"]))
