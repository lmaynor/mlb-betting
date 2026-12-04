"""Stage 1: settlements for the tape's NBA games on 2026-11-28 from the banked 2026-27 PBP.
Outputs settlements_nov28.json: per game_key: final home/away, per-player stats (pts/reb/ast/tpm/stl/pra).
Validation: sum of player points per team must equal the final score.
"""
import json, re
import pandas as pd

PBP = "/home/hatch/workspace/beezy/live-sniper-signals/nba/data/holdout/ramirobentes/pbp_regular_2027.parquet"
OUT = "/home/hatch/workspace/beezy/sgp-joint-study"

h = pd.read_parquet(PBP)
h["gd"] = pd.to_datetime(h.game_date).dt.date.astype(str)
g = h[h.gd == "2026-11-28"].copy()

def clean_name(x):
    if not isinstance(x, str):
        return None
    x = re.sub(r"^\d+\s+", "", x)
    return x.lower().replace("-", " ").replace(".", "").strip()

g["p1"] = g.player1_name.map(clean_name)
g["p2"] = g.player2_name.map(clean_name)

out = {}
for gid, grp in g.groupby("game_id"):
    home, away = grp.team_home.iloc[0], grp.team_away.iloc[0]
    fh = int(grp.hs.max()); fa = int(grp.vs.max())
    stats = {}
    def add(name, team, key, v=1):
        if not name:
            return
        stats.setdefault(name, {"team": team, "pts": 0, "reb": 0, "ast": 0, "tpm": 0, "stl": 0})
        stats[name][key] += v
    makes = grp[grp.msg_type == 1]
    for r in makes.itertuples():
        add(r.p1, r.team_abb, "pts", int(r.shot_pts))
        if r.shot_pts == 3:
            add(r.p1, r.team_abb, "tpm", 1)
        if r.p2:
            add(r.p2, r.team_abb, "ast", 1)
    fts = grp[(grp.msg_type == 3) & (~grp.description.str.contains("MISS", na=False))]
    for r in fts.itertuples():
        add(r.p1, r.team_abb, "pts", int(r.shot_pts))
    rebs = grp[grp.msg_type == 4]
    for r in rebs.itertuples():
        add(r.p1, r.team_abb, "reb", 1)
    # steals: turnover events (msg_type 5) whose description credits a steal to player2
    tos = grp[grp.msg_type == 5]
    n_stl_desc = 0
    for r in tos.itertuples():
        if r.p2:
            add(r.p2, r.team_abb, "stl", 1); n_stl_desc += 1
    for s in stats.values():
        s["pra"] = s["pts"] + s["reb"] + s["ast"]
    # validation: player points by team == final
    ph = sum(s["pts"] for s in stats.values() if s["team"] == home)
    pa = sum(s["pts"] for s in stats.values() if s["team"] == away)
    key = f"nba:2026-11-28:{away}@{home}"
    out[key] = {"final_home": fh, "final_away": fa, "home": home, "away": away,
                "players": stats, "pts_check_home": ph, "pts_check_away": pa,
                "stl_credited_rows": n_stl_desc}
    print(key, "final", fa, "@", fh, "| pts check", pa, ph, "| players", len(stats))

json.dump(out, open(f"{OUT}/settlements_nov28.json", "w"), indent=1)
print("games:", len(out))
