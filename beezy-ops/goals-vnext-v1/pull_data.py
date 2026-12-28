"""OPS-88 pull: 2026-27 NHL regular-season player-game + goalie-game data.

Sources (official NHL APIs, keyless, declared UA):
- api-web.nhle.com/v1 schedule/{date} walk + gamecenter/{id}/boxscore
  (skater goals/TOI/PP goals, goalie starter/saves/shots-against).
- api.nhle.com/stats/rest/en/skater/timeonice, isGame=true (per-game PP TOI).

Scope: regular season (gameType 2), final (gameState OFF), 2026-10-01..2026-12-06.
Cache seeded from the OPS-87 lane's boxscore cache (read-only copy, Dec 7).
Outputs: player_games.csv, goalie_games.csv in this folder.
"""
import csv
import json
import os
import sys
import time

import requests

WEB = "https://api-web.nhle.com/v1"
STATS = "https://api.nhle.com/stats/rest/en"
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
START_DATE, END_DATE = "2026-10-01", "2026-12-06"
SEASON = "20262027"
DELAY = 0.2

os.makedirs(CACHE, exist_ok=True)
session = requests.Session()
session.headers.update({"User-Agent": UA})


def get(url):
    last = None
    for attempt in range(4):
        try:
            resp = session.get(url, timeout=30)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            last = exc
            time.sleep(2 ** attempt)
    raise RuntimeError(f"GET failed after retries: {url}") from last


def toi_sec(s):
    if not s:
        return 0
    parts = s.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def collect_game_ids():
    ids = {}
    date, seen = START_DATE, set()
    while date and date <= END_DATE and date not in seen:
        seen.add(date)
        cache_f = os.path.join(CACHE, f"schedule_{date}.json")
        if os.path.exists(cache_f):
            payload = json.load(open(cache_f))
        else:
            payload = get(f"{WEB}/schedule/{date}")
            if payload is None:
                break
            json.dump(payload, open(cache_f, "w"))
            time.sleep(DELAY)
        for day in payload.get("gameWeek", []):
            if day["date"] > END_DATE:
                continue
            for g in day.get("games", []):
                if g.get("gameType") == 2 and g.get("gameState") == "OFF":
                    ids[g["id"]] = day["date"]
        date = payload.get("nextStartDate")
    return ids


def pull_boxscores(game_ids):
    players, goalies = [], []
    for n, (gid, gdate) in enumerate(sorted(game_ids.items(), key=lambda kv: (kv[1], kv[0]))):
        cache_f = os.path.join(CACHE, f"boxscore_{gid}.json")
        if os.path.exists(cache_f):
            box = json.load(open(cache_f))
        else:
            box = get(f"{WEB}/gamecenter/{gid}/boxscore")
            if box is None:
                continue
            json.dump(box, open(cache_f, "w"))
            time.sleep(DELAY)
        stats = box.get("playerByGameStats", {})
        abbr = {s: box.get(s, {}).get("abbrev", "") for s in ("awayTeam", "homeTeam")}
        for side, opp in (("awayTeam", "homeTeam"), ("homeTeam", "awayTeam")):
            ts = stats.get(side, {})
            for group in ("forwards", "defense"):
                for p in ts.get(group, []):
                    players.append({
                        "player_id": p["playerId"],
                        "player_name": p.get("name", {}).get("default", ""),
                        "position": p.get("position", ""),
                        "team": abbr[side], "opponent": abbr[opp],
                        "home": 1 if side == "homeTeam" else 0,
                        "game_id": gid, "game_date": gdate,
                        "goals": p.get("goals", 0), "sog": p.get("sog", 0),
                        "pp_goals": p.get("powerPlayGoals", 0),
                        "toi_sec": toi_sec(p.get("toi", "")),
                    })
            for g in ts.get("goalies", []):
                goalies.append({
                    "goalie_id": g["playerId"],
                    "goalie_name": g.get("name", {}).get("default", ""),
                    "team": abbr[side], "opponent": abbr[opp],
                    "game_id": gid, "game_date": gdate,
                    "starter": 1 if g.get("starter") else 0,
                    "saves": g.get("saves", 0), "shots_against": g.get("shotsAgainst", 0),
                    "goals_against": g.get("goalsAgainst", 0),
                    "toi_sec": toi_sec(g.get("toi", "")),
                })
        if (n + 1) % 100 == 0:
            print(f"  box {n+1}/{len(game_ids)}", flush=True)
    return players, goalies


def pull_pp_toi():
    """Per player-game PP TOI (seconds) from the stats API timeonice report.
    The API caps any single query at 10,000 rows, so page ASC and DESC and
    merge (the union covers the full ~17k player-games)."""
    out = {}
    for direction in ("ASC", "DESC"):
        start, total = 0, None
        while total is None or start < total:
            url = (f"{STATS}/skater/timeonice?isAggregate=false&isGame=true"
                   f"&start={start}&limit=100&sort=%5B%7B%22property%22%3A%22gameId%22%2C%22direction%22%3A%22{direction}%22%7D%5D"
                   f"&cayenneExp=seasonId={SEASON}%20and%20gameDate%3C%3D%272026-12-06%27")
            payload = get(url)
            if payload is None:
                break
            total = payload.get("total", 0)
            for r in payload.get("data", []):
                out[(r["playerId"], r["gameId"])] = r.get("ppTimeOnIce", 0)
            start += 100
            time.sleep(0.1)
        print(f"  pp_toi {direction} pass done, union rows: {len(out)}", flush=True)
    return out


def main():
    game_ids = collect_game_ids()
    print(f"games in scope: {len(game_ids)}", flush=True)
    players, goalies = pull_boxscores(game_ids)
    pp = pull_pp_toi()
    for r in players:
        r["pp_toi_sec"] = pp.get((r["player_id"], r["game_id"]), 0)
    players.sort(key=lambda r: (r["player_id"], r["game_date"], r["game_id"]))
    goalies.sort(key=lambda r: (r["goalie_id"], r["game_date"], r["game_id"]))
    with open(os.path.join(HERE, "player_games.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(players[0].keys()))
        w.writeheader(); w.writerows(players)
    with open(os.path.join(HERE, "goalie_games.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(goalies[0].keys()))
        w.writeheader(); w.writerows(goalies)
    print(f"wrote {len(players)} player-games, {len(goalies)} goalie-games", flush=True)


if __name__ == "__main__":
    main()
