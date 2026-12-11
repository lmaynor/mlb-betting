#!/usr/bin/env python3
"""NBA in-play ESPN capture: scoreboard state + full play-by-play.

Read-only public API polling. Capture only; no orders, no trading.
Writes JSONL under this directory:
  nba_espn_events.jsonl - rows of kind:
      scoreboard : per-game state snapshot whenever it changes
      status     : game state transition (pre -> in -> post)
      play       : one row per NEW play from the summary endpoint,
                   with the poller's UTC receive time so plays can be
                   aligned to Kalshi book snapshots later

ESPN: scoreboard + per-game summary for dates=20261130 and
dates=20261201 (the Nov 30 and Dec 1 slates, 7 + 8 games), discovered
from the scoreboard each cycle. Appends to the same
nba_espn_events.jsonl with the same row schema as espn_poller.py.
User-Agent carries NO email / "@" (ESPN 403s those; house rule).

Hard stop: 2026-12-02T08:00Z, or 15 min after every game is final.
"""
import json, os, sys, time, traceback
from datetime import datetime, timezone

import requests

OUT = os.path.dirname(os.path.abspath(__file__))
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
UA_E = {"User-Agent": "beezy-research/0.1"}  # plain named UA, no "@"
ESPN_DATES = ["20261130", "20261201"]
HARD_STOP = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc).timestamp()

E_CAD = 12.0          # scoreboard + summary cadence while games live (s)
E_CAD_IDLE = 30.0     # cadence when nothing is in progress
FINAL_GRACE_S = 900   # exit 15 min after all games final

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

f_ev = open(os.path.join(OUT, "nba_espn_events.jsonl"), "a", buffering=1)

def log(msg):
    print(f"[{iso(now())}] {msg}", flush=True)

sess_e = requests.Session()

def get_json(url, params=None, timeout=20):
    r = sess_e.get(url, headers=UA_E, params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()

# ---------------- state ----------------
games = {}        # espn id -> meta dict
sb_state = {}     # espn id -> last written scoreboard state tuple
seen_plays = set()  # (gid, play_id)
seeded = set()      # gids whose existing plays were seeded at first sight

def espn_scoreboard(espn_date):
    d = get_json(f"{ESPN}/scoreboard", params={"dates": espn_date})
    t_recv = now()
    for ev in d.get("events", []):
        gid = ev["id"]
        comp = ev["competitions"][0]
        st = comp["status"]
        teams = {t["homeAway"]: t for t in comp["competitors"]}
        home, away = teams["home"], teams["away"]
        ha = home["team"]["abbreviation"]; aa = away["team"]["abbreviation"]
        code = f"{aa}{ha}"
        state = (st["type"]["state"], st["type"].get("detail"),
                 st.get("period"), st.get("displayClock"),
                 home.get("score"), away.get("score"))
        games[gid] = {"espn_id": gid, "name": ev.get("name"),
                      "short": ev.get("shortName"), "date": ev.get("date"),
                      "code": code, "home": ha, "away": aa}
        if sb_state.get(gid) != state:
            prev = sb_state.get(gid)
            f_ev.write(json.dumps({
                "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid,
                "code": code, "kind": "scoreboard",
                "state": state[0], "detail": state[1], "period": state[2],
                "clock": state[3], "hs": state[4], "as": state[5]}) + "\n")
            sb_state[gid] = state
            if prev is not None and prev[0] != state[0]:
                f_ev.write(json.dumps({
                    "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid,
                    "code": code, "kind": "status",
                    "from": prev[0], "to": state[0],
                    "detail": state[1]}) + "\n")

def espn_summary(gid):
    d = get_json(f"{ESPN}/summary", params={"event": gid})
    t_recv = now()
    meta = games.get(gid, {})
    code = meta.get("code")
    plays = d.get("plays") or []
    first = gid not in seeded
    for pl in plays:
        pid = pl.get("id")
        if not pid:
            continue
        key = (gid, pid)
        if key in seen_plays:
            continue
        seen_plays.add(key)
        if first:
            # Seeding pass after (re)start: only write plays whose ESPN
            # wallclock is within the last 180s (plausibly missed during
            # a restart gap); older plays are marked seen silently.
            # Downstream can dedupe on (gid, play_id) regardless.
            wc = pl.get("wallclock")
            recent = False
            if wc:
                try:
                    wts = datetime.fromisoformat(
                        wc.replace("Z", "+00:00")).timestamp()
                    recent = (t_recv - wts) <= 180
                except Exception:
                    recent = False
            if not recent:
                continue
        team = pl.get("team") or {}
        f_ev.write(json.dumps({
            "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid,
            "code": code, "kind": "play", "play_id": pid,
            "seq": pl.get("sequenceNumber"),
            "period": (pl.get("period") or {}).get("number"),
            "clock": (pl.get("clock") or {}).get("displayValue"),
            "type_id": (pl.get("type") or {}).get("id"),
            "type": (pl.get("type") or {}).get("text"),
            "text": pl.get("text"),
            "scoring": pl.get("scoringPlay"),
            "score_value": pl.get("scoreValue"),
            "shooting": pl.get("shootingPlay"),
            "hs": pl.get("homeScore"), "as": pl.get("awayScore"),
            "team_id": team.get("id"),
            "wallclock": pl.get("wallclock")}) + "\n")
    seeded.add(gid)

def all_final():
    return bool(games) and all(
        (sb_state.get(g) or ("",))[0] == "post" for g in games)

def main():
    log("espn poller v2 start (dates 20261130+20261201)")
    last_e = 0.0
    last_hb = 0.0
    final_since = None
    while True:
        t = now()
        if t >= HARD_STOP:
            log("hard stop reached; exiting")
            break
        try:
            any_live = any((sb_state.get(g) or ("",))[0] == "in" for g in games)
            cad = E_CAD if any_live else E_CAD_IDLE
            if t - last_e >= cad:
                last_e = t
                for _d in ESPN_DATES:
                    try:
                        espn_scoreboard(_d)
                    except Exception as e:
                        log(f"scoreboard {_d} error: {e}")
                for gid in list(games):
                    if (sb_state.get(gid) or ("",))[0] == "in":
                        try:
                            espn_summary(gid)
                        except Exception as e:
                            log(f"summary {gid} error: {e}")
            if t - last_hb >= 300:
                last_hb = t
                log(f"heartbeat: games={len(games)} plays_seen={len(seen_plays)} "
                    f"final={all_final()}")
            if all_final():
                if final_since is None:
                    final_since = t
                elif t - final_since >= FINAL_GRACE_S:
                    log("all games final for 15 min; exiting")
                    break
            else:
                final_since = None
        except Exception:
            log("cycle error:\n" + traceback.format_exc())
        time.sleep(2)
    log("espn poller exit")

if __name__ == "__main__":
    main()
