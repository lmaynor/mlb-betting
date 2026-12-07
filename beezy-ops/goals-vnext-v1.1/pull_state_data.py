"""OPS-91 data pull: per player-game goals by strength (from play-by-play
situationCode) and TOI by state (stats API timeonice report).
Declared UA. Caches into this folder. Outputs goals_state.csv, toi_state.csv."""
import csv, json, os, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache"); os.makedirs(CACHE, exist_ok=True)
WEB = "https://api-web.nhle.com/v1"; STATS = "https://api.nhle.com/stats/rest/en"
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
SEASON = "20262027"
s = requests.Session(); s.headers.update({"User-Agent": UA})

def get(url):
    last = None
    for a in range(4):
        try:
            r = s.get(url, timeout=30)
            if r.status_code == 404: return None
            r.raise_for_status(); return r.json()
        except (requests.RequestException, ValueError) as e:
            last = e; time.sleep(2 ** a)
    raise RuntimeError(url) from last

# ---- goals by strength from play-by-play
pg = {}
import pandas as pd
base = pd.read_csv(os.path.expanduser("~/workspace/beezy/goals-vnext-v1-2026-12-07/player_games.csv"))
game_ids = sorted(base["game_id"].unique())
goals_rows = {}
for n, gid in enumerate(game_ids):
    cf = os.path.join(CACHE, f"pbp_{gid}.json")
    if os.path.exists(cf): d = json.load(open(cf))
    else:
        d = get(f"{WEB}/gamecenter/{gid}/play-by-play")
        if d is None: continue
        json.dump(d, open(cf, "w")); time.sleep(0.15)
    home_id, away_id = d["homeTeam"]["id"], d["awayTeam"]["id"]
    for p in d.get("plays", []):
        if p.get("typeDescKey") != "goal": continue
        if p.get("periodDescriptor", {}).get("periodType") == "SO": continue
        det = p["details"]; sc = p.get("situationCode", "1551")
        owner = det.get("eventOwnerTeamId"); scorer = det.get("scoringPlayerId")
        if scorer is None: continue
        a_g, a_s, h_s, h_g = (int(ch) for ch in sc)
        if owner == home_id: my_s, op_s = h_s, a_s
        else: my_s, op_s = a_s, h_s
        if a_g == 0 or h_g == 0: strength = "ev"  # either goalie pulled: EV by NHL convention
        elif my_s > op_s: strength = "pp"
        elif my_s < op_s: strength = "sh"
        else: strength = "ev"
        key = (scorer, gid)
        r = goals_rows.setdefault(key, {"player_id": scorer, "game_id": gid,
                                        "ev_goals": 0, "pp_goals_pbp": 0, "sh_goals": 0})
        r[{"ev": "ev_goals", "pp": "pp_goals_pbp", "sh": "sh_goals"}[strength]] += 1
    if (n + 1) % 150 == 0: print(f"pbp {n+1}/{len(game_ids)}", flush=True)
with open(os.path.join(HERE, "goals_state.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["player_id", "game_id", "ev_goals", "pp_goals_pbp", "sh_goals"])
    w.writeheader(); w.writerows(goals_rows.values())
print("goals_state rows:", len(goals_rows), flush=True)

# ---- TOI by state from stats API timeonice report (ASC+DESC union, as OPS-88)
out = {}
for direction in ("ASC", "DESC"):
    start, total = 0, None
    while total is None or start < total:
        url = (f"{STATS}/skater/timeonice?isAggregate=false&isGame=true"
               f"&start={start}&limit=100&sort=%5B%7B%22property%22%3A%22gameId%22%2C%22direction%22%3A%22{direction}%22%7D%5D"
               f"&cayenneExp=seasonId={SEASON}%20and%20gameDate%3C%3D%272026-12-06%27")
        payload = get(url)
        if payload is None: break
        total = payload.get("total", 0)
        for r in payload.get("data", []):
            out[(r["playerId"], r["gameId"])] = {
                "player_id": r["playerId"], "game_id": r["gameId"],
                "ev_toi_sec": r.get("evTimeOnIce", 0), "pp_toi_sec2": r.get("ppTimeOnIce", 0),
                "sh_toi_sec": r.get("shTimeOnIce", 0), "ot_toi_sec": r.get("otTimeOnIce", 0)}
        start += 100; time.sleep(0.1)
    print(f"toi {direction} done, union {len(out)}", flush=True)
with open(os.path.join(HERE, "toi_state.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["player_id", "game_id", "ev_toi_sec", "pp_toi_sec2", "sh_toi_sec", "ot_toi_sec"])
    w.writeheader(); w.writerows(out.values())
print("toi_state rows:", len(out), flush=True)
