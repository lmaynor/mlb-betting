#!/usr/bin/env python3
"""NBA in-play LEAGUE-feed capture: cdn.nba.com liveData scoreboard +
per-game play-by-play.

Read-only public JSON polling. Capture only; no orders, no trading.
Third feed alongside the ESPN poller and the Kalshi book poller, so the
Stage 0 latency audit can compare ESPN vs the league's own feed against
Kalshi book moves. Writes JSONL under this directory:
  nba_league_live_events.jsonl - rows of kind:
      scoreboard  : per-game state snapshot whenever it changes
      status      : game state transition (pre -> in -> post)
      play        : one row per NEW action from the playbyplay endpoint,
                    stamped with the poller's UTC receive time (first-seen
                    latency is the point of this feed)
      feed_status : sparse feed health transitions (ok <-> blocked)

Source: https://cdn.nba.com/static/json/liveData/... with a normal
browser User-Agent (no email / "@").
Game IDs are discovered from the live scoreboard endpoint each cycle.

KNOWN LIMITATION (verified 2026-11-29 ~22:00Z): cdn.nba.com answers
HTTP 403 (Akamai "Access Denied") to every request from this VM's only
egress (the hatch egress proxy), via curl and python-requests, with bare
and full browser header sets; stats.nba.com times out through the same
egress. While blocked, this poller backs off to a 120s scoreboard retry,
logs a single feed_status transition, and resumes the normal 10s cadence
automatically if the feed ever answers. The supervisor keeps it alive
either way so the tape starts the moment access works.

Hard stop: 2026-11-30T08:00Z, or 15 min after every game is final.
"""
import json, os, re, sys, time, traceback
from datetime import datetime, timezone

import requests

OUT = os.path.dirname(os.path.abspath(__file__))
CDN = "https://cdn.nba.com/static/json/liveData"
SB_URL = f"{CDN}/scoreboard/todaysScoreboard_00.json"
PBP_URL = f"{CDN}/playbyplay/playbyplay_{{gid}}.json"
UA_L = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
        "Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.nba.com/games"}
HARD_STOP = datetime(2026, 11, 30, 8, 0, tzinfo=timezone.utc).timestamp()

L_CAD = 10.0          # scoreboard + playbyplay cadence while games live (s)
L_CAD_IDLE = 30.0     # cadence when nothing is in progress
BLOCKED_CAD = 120.0   # scoreboard retry cadence while the feed 403s
FINAL_GRACE_S = 900   # exit 15 min after all games final

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

f_ev = open(os.path.join(OUT, "nba_league_live_events.jsonl"), "a",
            buffering=1)

def log(msg):
    print(f"[{iso(now())}] {msg}", flush=True)

sess = requests.Session()

def get_json(url, timeout=20):
    r = sess.get(url, headers=UA_L, timeout=timeout)
    r.raise_for_status()
    return r.json()

def clock_seconds(clock):
    """liveData clock is an ISO-8601 duration like 'PT10M23.00S' (time
    remaining in the period). Return float seconds remaining, or None."""
    if not clock:
        return None
    m = re.match(r"PT(?:(\d+)M)?([\d.]+)S", clock)
    if not m:
        return None
    return int(m.group(1) or 0) * 60 + float(m.group(2))

# ---------------- state ----------------
games = {}          # league gameId -> meta dict
sb_state = {}       # league gameId -> last written scoreboard state tuple
seen_actions = set()  # (gid, actionNumber)
seeded = set()        # gids whose existing actions were seeded at first sight
feed_blocked = False  # current 403 state, for transition-only logging

def set_blocked(blocked, detail=""):
    global feed_blocked
    if blocked != feed_blocked:
        feed_blocked = blocked
        f_ev.write(json.dumps({
            "t": round(now(), 3), "ts": iso(now()), "kind": "feed_status",
            "state": "blocked" if blocked else "ok",
            "detail": detail}) + "\n")
        log(f"feed_status -> {'blocked' if blocked else 'ok'} {detail}")

def league_scoreboard():
    d = get_json(SB_URL)
    t_recv = now()
    set_blocked(False)
    sb = d.get("scoreboard") or {}
    for g in sb.get("games", []):
        gid = g.get("gameId")
        if not gid:
            continue
        home = g.get("homeTeam") or {}
        away = g.get("awayTeam") or {}
        ha = home.get("teamTricode"); aa = away.get("teamTricode")
        code = f"{aa}{ha}" if ha and aa else None
        # gameStatus: 1 = pre, 2 = in progress, 3 = final
        state = (g.get("gameStatus"), g.get("gameStatusText"),
                 g.get("period"), g.get("gameClock"),
                 home.get("score"), away.get("score"))
        games[gid] = {"gid": gid, "game_code": g.get("gameCode"),
                      "code": code, "home": ha, "away": aa,
                      "status": g.get("gameStatus"),
                      "tip_utc": g.get("gameTimeUTC")}
        if sb_state.get(gid) != state:
            prev = sb_state.get(gid)
            f_ev.write(json.dumps({
                "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid,
                "code": code, "kind": "scoreboard",
                "state": state[0], "detail": state[1],
                "period": state[2], "clock": state[3],
                "clock_sec": clock_seconds(state[3]),
                "hs": state[4], "as": state[5]}) + "\n")
            sb_state[gid] = state
            if prev is not None and prev[0] != state[0]:
                f_ev.write(json.dumps({
                    "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid,
                    "code": code, "kind": "status",
                    "from": prev[0], "to": state[0],
                    "detail": state[1]}) + "\n")

def league_playbyplay(gid):
    d = get_json(PBP_URL.format(gid=gid))
    t_recv = now()
    meta = games.get(gid, {})
    code = meta.get("code")
    actions = (d.get("game") or {}).get("actions") or []
    first = gid not in seeded
    for a in actions:
        num = a.get("actionNumber")
        if num is None:
            continue
        key = (gid, num)
        if key in seen_actions:
            continue
        seen_actions.add(key)
        if first:
            # Seeding pass after (re)start: the league feed carries no
            # per-action wallclock, so existing actions are marked seen
            # silently and the tape starts with actions first seen after
            # launch (same net effect as the ESPN poller's seeding).
            continue
        f_ev.write(json.dumps({
            "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid,
            "code": code, "kind": "play", "action_number": num,
            "period": a.get("period"), "clock": a.get("clock"),
            "clock_sec": clock_seconds(a.get("clock")),
            "action_type": a.get("actionType"),
            "sub_type": a.get("subType"),
            "descriptor": a.get("descriptor"),
            "text": a.get("description"),
            "team": a.get("teamTricode"), "team_id": a.get("teamId"),
            "player": a.get("playerName"), "person_id": a.get("personId"),
            "shot_result": a.get("shotResult"),
            "hs": a.get("scoreHome"), "as": a.get("scoreAway")}) + "\n")
    seeded.add(gid)

def all_final():
    return bool(games) and all(
        (sb_state.get(g) or (0,))[0] == 3 for g in games)

def main():
    log("nba league-live poller start")
    last_poll = 0.0
    last_hb = 0.0
    final_since = None
    while True:
        t = now()
        if t >= HARD_STOP:
            log("hard stop reached; exiting")
            break
        try:
            any_live = any((sb_state.get(g) or (0,))[0] == 2 for g in games)
            if feed_blocked:
                cad = BLOCKED_CAD
            else:
                cad = L_CAD if any_live else L_CAD_IDLE
            if t - last_poll >= cad:
                last_poll = t
                try:
                    league_scoreboard()
                except requests.HTTPError as e:
                    code = e.response.status_code if e.response is not None \
                        else None
                    if code == 403:
                        set_blocked(True, "cdn.nba.com HTTP 403")
                    else:
                        log(f"scoreboard error: {e}")
                except Exception as e:
                    log(f"scoreboard error: {e}")
                if not feed_blocked:
                    for gid in list(games):
                        if (sb_state.get(gid) or (0,))[0] == 2:
                            try:
                                league_playbyplay(gid)
                            except Exception as e:
                                log(f"playbyplay {gid} error: {e}")
            if t - last_hb >= 300:
                last_hb = t
                log(f"heartbeat: games={len(games)} "
                    f"actions_seen={len(seen_actions)} "
                    f"blocked={feed_blocked} final={all_final()}")
            if games and all_final():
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
    log("nba league-live poller exit")

if __name__ == "__main__":
    main()
