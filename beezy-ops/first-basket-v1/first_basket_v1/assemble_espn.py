"""OPS-102: ESPN-summary backfill assembler for games after the hoopR mirror end
(Nov 10, 2026). Transforms each game's ESPN summary payload into hoopR-shaped
play/box frames and reuses assemble.py / assemble2.py process_game verbatim, so
the emitted tables are schema- and semantics-identical to the mirror path.

ESPN access rule: plain named UA, never an email-bearing UA (site.api.espn.com
403s those). Payloads are cached under data/espn_cache/ so reruns are offline.
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import requests

_ARGS = sys.argv[1:]
sys.argv = [sys.argv[0]]  # assemble_hoopr parses argv at import; shield it
import assemble_hoopr as A1  # noqa: E402
import assemble2_hoopr as A2  # noqa: E402

ET = ZoneInfo("America/New_York")
UA = "bayesratings-models/0.1 Beezy Research"
SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary"
SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
CACHE = "data/espn_cache"
ABBR = {"UTA": "UTAH"}
POSMAP = {"Point Guard": "PG", "Shooting Guard": "SG", "Small Forward": "SF",
          "Power Forward": "PF", "Center": "C", "Guard": "G", "Forward": "F",
          "Guard-Forward": "SF", "Forward-Guard": "SF", "Forward-Center": "PF",
          "Center-Forward": "PF"}

SESSION = requests.Session()


def get_json(url, params, cache_key=None, tries=4):
    if cache_key:
        path = os.path.join(CACHE, cache_key)
        if os.path.exists(path):
            return json.load(open(path))
    last = None
    for i in range(tries):
        try:
            r = SESSION.get(url, params=params, headers={"User-Agent": UA}, timeout=60)
            r.raise_for_status()
            data = r.json()
            if cache_key:
                os.makedirs(CACHE, exist_ok=True)
                json.dump(data, open(os.path.join(CACHE, cache_key), "w"))
            return data
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 + 3 * i)
    raise last


def scoreboard_ids(date_yyyymmdd):
    data = get_json(SCOREBOARD, {"dates": date_yyyymmdd},
                    cache_key=f"sb_{date_yyyymmdd}.json")
    out = []
    for e in data.get("events", []) or []:
        state = ((e.get("status") or {}).get("type") or {}).get("state")
        if state == "post":
            out.append(str(e.get("id")))
    return out


def summary_frames(summary):
    """ESPN summary payload -> (pbp_frame, box_frame, meta) in hoopR shapes."""
    header = summary.get("header") or {}
    comps = (header.get("competitions") or [{}])[0]
    teams = {}
    home_ab = away_ab = home_id = None
    for c in comps.get("competitors", []) or []:
        t = c.get("team") or {}
        ab = ABBR.get(t.get("abbreviation"), t.get("abbreviation"))
        teams[str(t.get("id"))] = ab
        if c.get("homeAway") == "home":
            home_ab, home_id = ab, str(t.get("id"))
        elif c.get("homeAway") == "away":
            away_ab = ab
    season = (header.get("season") or {}).get("year")
    season_type = (header.get("season") or {}).get("type")
    commence = comps.get("date") or ""
    try:
        dt = datetime.fromisoformat(str(commence).replace("Z", "+00:00"))
        game_date = dt.astimezone(ET).date().isoformat()
    except ValueError:
        game_date = str(commence)[:10]

    box_rows = []
    names = {}
    for group in (summary.get("boxscore") or {}).get("players", []) or []:
        team_ab = teams.get(str((group.get("team") or {}).get("id")))
        for stats in group.get("statistics", []) or []:
            stat_names = stats.get("names", [])
            for entry in stats.get("athletes", []) or []:
                ath = entry.get("athlete") or {}
                nm = ath.get("displayName")
                if ath.get("id") is not None:
                    names[str(ath["id"])] = nm
                vals = dict(zip(stat_names, entry.get("stats", [])))

                def made_att(k):
                    v = str(vals.get(k, "0-0"))
                    a, _, b = v.partition("-")
                    try:
                        return int(a), int(b)
                    except ValueError:
                        return 0, 0

                fgm, fga = made_att("FG")
                ftm, fta = made_att("FT")
                minutes = vals.get("MIN", "0")
                try:
                    minutes = float(str(minutes).split(":")[0]) + \
                        (float(str(minutes).split(":")[1]) / 60.0 if ":" in str(minutes) else 0.0)
                except (ValueError, IndexError):
                    minutes = 0.0

                def num(k):
                    try:
                        return float(vals.get(k, 0))
                    except (TypeError, ValueError):
                        return 0.0

                box_rows.append({
                    "athlete_display_name": nm, "team_abbreviation": team_ab,
                    "athlete_position_abbreviation": POSMAP.get(
                        (ath.get("position") or {}).get("name"), ""),
                    "starter": bool(entry.get("starter")),
                    "did_not_play": bool(entry.get("didNotPlay")),
                    "minutes": minutes, "field_goals_made": fgm,
                    "field_goals_attempted": fga, "free_throws_made": ftm,
                    "free_throws_attempted": fta,
                    "offensive_rebounds": num("OREB"), "turnovers": num("TO"),
                    "points": num("PTS"),
                })
    box = pd.DataFrame(box_rows)

    plays = sorted(summary.get("plays", []) or [],
                   key=lambda p: int(p.get("sequenceNumber") or 0))
    rows = []
    for p in plays:
        clock = str((p.get("clock") or {}).get("displayValue", "0:00"))
        m = re.match(r"(\d+):(\d+(?:\.\d+)?)", clock)
        cm, cs = (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)
        parts = p.get("participants") or []
        anames = []
        for k in range(3):
            if k < len(parts):
                anames.append(names.get(str((parts[k].get("athlete") or {}).get("id"))))
            else:
                anames.append(None)
        rows.append({
            "sequence_number": int(p.get("sequenceNumber") or 0),
            "type_text": (p.get("type") or {}).get("text", ""),
            "text": p.get("text", ""),
            "period_number": (p.get("period") or {}).get("number"),
            "scoring_play": bool(p.get("scoringPlay")),
            "shooting_play": bool(p.get("shootingPlay")),
            "score_value": p.get("scoreValue") or 0,
            "team_id": str((p.get("team") or {}).get("id", "")),
            "home_team_id": home_id, "home_team_abbrev": home_ab,
            "away_team_abbrev": away_ab,
            "athlete_name_1": anames[0], "athlete_name_2": anames[1],
            "athlete_name_3": anames[2],
            "clock_minutes": cm, "clock_seconds": cs,
        })
    pbp = pd.DataFrame(rows)
    meta = {"game_id": str(header.get("id")), "season": season,
            "season_type": season_type, "game_date": game_date,
            "home_team": home_ab, "away_team": away_ab}
    return pbp, box, meta


def derive_game(summary):
    pbp, box, meta = summary_frames(summary)
    if pbp.empty or box.empty:
        return None
    tip, early, poss, first3 = A1.process_game(pbp, box)
    stint_rows, poss_rows, shot_rows = A2.process_game(pbp, box)
    out = {"meta": meta, "tip": tip, "early": early, "poss": poss,
           "first3": first3, "stints": stint_rows, "earlyposs": poss_rows,
           "earlyshot": shot_rows, "box": box}
    return out


def main(d0=None, d1=None):
    if d0 is None:
        d0 = _ARGS[0] if len(_ARGS) > 0 else "2026-11-11"
    if d1 is None:
        d1 = _ARGS[1] if len(_ARGS) > 1 else "2026-12-06"
    cur = datetime.strptime(d0, "%Y-%m-%d").date()
    end = datetime.strptime(d1, "%Y-%m-%d").date()
    ids = []
    while cur <= end:
        ids.extend(scoreboard_ids(cur.strftime("%Y%m%d")))
        cur += timedelta(days=1)
    print(f"{len(ids)} final games {d0}..{d1}", flush=True)
    games, tips, early, poss, pgame, stints, eposs, eshot = [], [], [], [], [], [], [], []
    ok = 0
    for gid in ids:
        try:
            summary = get_json(SUMMARY, {"event": gid}, cache_key=f"{gid}.json")
            d = derive_game(summary)
        except Exception as exc:  # noqa: BLE001
            print(f"{gid}: FAILED {exc}", flush=True)
            continue
        if d is None:
            print(f"{gid}: no derivation", flush=True)
            continue
        ok += 1
        m = d["meta"]
        games.append(m)
        if d["tip"]:
            tips.append({"game_id": m["game_id"], **d["tip"]})
        for team, evs in d["early"].items():
            for k, (player, kind) in enumerate(evs, 1):
                early.append({"game_id": m["game_id"], "team": team, "seq": k,
                              "player": player, "kind": kind})
        import numpy as np
        for team, pv in d["poss"].items():
            poss.append({"game_id": m["game_id"], "team": team, **pv,
                         "first3_scored": sum(d["first3"][team]),
                         "first_poss_scored": d["first3"][team][0] if d["first3"][team] else np.nan})
        b = d["box"].copy()
        pgame.append(pd.DataFrame({
            "game_id": m["game_id"], "season": m["season"],
            "season_type": m["season_type"], "game_date": m["game_date"],
            "team": b["team_abbreviation"], "athlete_id": None,
            "player": b["athlete_display_name"], "starter": b["starter"],
            "minutes": b["minutes"], "fga": b["field_goals_attempted"],
            "fgm": b["field_goals_made"], "fta": b["free_throws_attempted"],
            "ftm": b["free_throws_made"], "oreb": b["offensive_rebounds"],
            "tov": b["turnovers"], "pts": b["points"],
            "pos": b["athlete_position_abbreviation"], "dnp": b["did_not_play"],
        }))
        for r in d["stints"]:
            stints.append({"game_id": m["game_id"], **r})
        for r in d["earlyposs"]:
            eposs.append({"game_id": m["game_id"], **r})
        for r in d["earlyshot"]:
            eshot.append({"game_id": m["game_id"], **r})
    os.makedirs("data/espn", exist_ok=True)
    pd.DataFrame(games).to_parquet("data/espn/games.parquet", index=False)
    pd.DataFrame(tips).to_parquet("data/espn/tips.parquet", index=False)
    pd.DataFrame(early).to_parquet("data/espn/early.parquet", index=False)
    pd.DataFrame(poss).to_parquet("data/espn/poss.parquet", index=False)
    pd.concat(pgame, ignore_index=True).to_parquet("data/espn/pgame.parquet", index=False)
    pd.DataFrame(stints).to_parquet("data/espn/stints.parquet", index=False)
    pd.DataFrame(eposs).to_parquet("data/espn/earlyposs.parquet", index=False)
    pd.DataFrame(eshot).to_parquet("data/espn/earlyshot.parquet", index=False)
    print(f"derived {ok}/{len(ids)} games")


if __name__ == "__main__":
    main()
