#!/usr/bin/env python3
"""Live-odds lag measurement poller: Kalshi NFL game markets + ESPN events.

Read-only public API polling. Writes JSONL snapshots under this directory:
  kalshi_snapshots.jsonl  - top-of-book per market (on change + heartbeat)
  kalshi_books.jsonl      - full top-5 book for ML markets of live games
  espn_scoreboard.jsonl   - per-game score/clock/status + DraftKings odds (on change)
  espn_events.jsonl       - scoring plays / turnovers / status changes as observed
  cycles.jsonl            - per-cycle timing (latency floor evidence)

Kalshi series: KXNFLGAME, KXNFLSPREAD, KXNFLTOTAL for events dated 26NOV29.
ESPN: scoreboard + per-game summary for 20261129.
"""
import json, os, sys, time, traceback
from datetime import datetime, timezone

import requests

OUT = os.path.dirname(os.path.abspath(__file__))
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/nfl"
UA_K = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
UA_E = {"User-Agent": "Beezy Research (beezy.fyi)"}  # no email for ESPN per house rule
SERIES = ["KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"]
DATE_TAG = "26NOV29"
ESPN_DATE = "20261129"
HARD_STOP = datetime(2026, 11, 30, 7, 0, tzinfo=timezone.utc).timestamp()

K_CAD_LIVE = 10.0     # kalshi markets cadence while any game live (s)
E_CAD_LIVE = 15.0     # espn cadence while any game live
BOOK_CAD = 15.0       # ML orderbooks cadence
K_CAD_IDLE = 60.0
E_CAD_IDLE = 60.0
HB_LIVE = 30.0        # heartbeat for markets of live games
HB_IDLE = 120.0       # heartbeat otherwise

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

def writer(name):
    return open(os.path.join(OUT, name), "a", buffering=1)

f_snap = writer("kalshi_snapshots.jsonl")
f_book = writer("kalshi_books.jsonl")
f_sb = writer("espn_scoreboard.jsonl")
f_ev = writer("espn_events.jsonl")
f_cy = writer("cycles.jsonl")

def log(msg):
    line = f"[{iso(now())}] {msg}"
    print(line, flush=True)

sess_k = requests.Session()
sess_e = requests.Session()

def get_json(sess, url, headers, params=None, timeout=20):
    t0 = now()
    r = sess.get(url, headers=headers, params=params, timeout=timeout)
    dur = now() - t0
    r.raise_for_status()
    return r.json(), dur

# ---------------- Kalshi ----------------
last_snap = {}   # ticker -> (state_tuple, last_write_ts)
market_meta = {} # ticker -> (event_ticker, series)
last_book = {}   # ticker -> (state_str, last_write_ts)

def kalshi_cycle(live_events):
    """One poll of all three series' nested events. Returns request durations."""
    durs = []
    t_cycle = now()
    for s in SERIES:
        try:
            d, dur = get_json(sess_k, f"{KALSHI}/events", UA_K,
                              params={"series_ticker": s, "status": "open",
                                      "with_nested_markets": "true", "limit": 200})
            durs.append(round(dur, 3))
        except Exception as e:
            log(f"kalshi {s} error: {e}")
            continue
        t_recv = now()
        for ev in d.get("events", []):
            et = ev.get("event_ticker", "")
            if DATE_TAG not in et:
                continue
            for m in ev.get("markets", []):
                tk = m["ticker"]
                market_meta[tk] = (et, s)
                state = (m.get("yes_bid_dollars"), m.get("yes_ask_dollars"),
                         m.get("no_bid_dollars"), m.get("no_ask_dollars"),
                         m.get("yes_bid_size_fp"), m.get("yes_ask_size_fp"),
                         m.get("no_bid_size_fp"), m.get("no_ask_size_fp"),
                         m.get("last_price_dollars"), m.get("status"))
                prev = last_snap.get(tk)
                hb = HB_LIVE if et in live_events else HB_IDLE
                if prev is None or prev[0] != state or (t_recv - prev[1]) >= hb:
                    row = {"t": round(t_recv, 3), "ts": iso(t_recv), "tk": tk,
                           "ev": et, "series": s,
                           "yb": state[0], "ya": state[1], "nb": state[2], "na": state[3],
                           "ybs": state[4], "yas": state[5], "nbs": state[6], "nas": state[7],
                           "last": state[8], "status": state[9],
                           "hb": 1 if (prev is not None and prev[0] == state) else 0}
                    f_snap.write(json.dumps(row) + "\n")
                    last_snap[tk] = (state, t_recv)
    return durs

def book_cycle(live_events):
    """Full orderbook (top 5 levels) for ML markets of live games."""
    targets = [tk for tk, (et, s) in market_meta.items()
               if s == "KXNFLGAME" and et in live_events]
    for tk in targets:
        try:
            d, _ = get_json(sess_k, f"{KALSHI}/markets/{tk}/orderbook", UA_K,
                            params={"depth": 5})
        except Exception as e:
            log(f"book {tk} error: {e}")
            continue
        t_recv = now()
        ob = d.get("orderbook_fp") or d.get("orderbook") or {}
        state = json.dumps(ob, sort_keys=True)
        prev = last_book.get(tk)
        if prev is None or prev[0] != state or (t_recv - prev[1]) >= 60:
            f_book.write(json.dumps({"t": round(t_recv, 3), "ts": iso(t_recv),
                                     "tk": tk, "ob": ob}) + "\n")
            last_book[tk] = (state, t_recv)

# ---------------- ESPN ----------------
games = {}        # espn id -> dict(meta + last state)
seen_plays = set()  # (game_id, play_id)
seen_scores = set() # (game_id, play_id) scoring plays
inj_seen = {}       # game_id -> json string of injuries blob
sb_state = {}       # game_id -> state tuple written

# Kalshi event code <-> ESPN game mapping, filled from scoreboard + kalshi titles
ALIAS = {"WSH": "WAS", "JAX": "JAC"}

def trim_odds(o):
    """Drop link/tracking blobs from ESPN odds objects (huge, useless)."""
    if isinstance(o, dict):
        return {k: trim_odds(v) for k, v in o.items() if k not in ("link", "tracking")}
    if isinstance(o, list):
        return [trim_odds(v) for v in o]
    return o

def espn_scoreboard():
    d, dur = get_json(sess_e, f"{ESPN}/scoreboard", UA_E, params={"dates": ESPN_DATE})
    t_recv = now()
    for ev in d.get("events", []):
        gid = ev["id"]
        comp = ev["competitions"][0]
        st = comp["status"]
        teams = {t["homeAway"]: t for t in comp["competitors"]}
        home, away = teams["home"], teams["away"]
        ha = home["team"]["abbreviation"]; aa = away["team"]["abbreviation"]
        code = f"{ALIAS.get(aa, aa)}{ALIAS.get(ha, ha)}"
        odds = (comp.get("odds") or [{}])[0]
        o_ml = trim_odds(odds.get("moneyline"))
        o_sp = trim_odds(odds.get("pointSpread"))
        o_to = trim_odds(odds.get("total"))
        state = (st["type"]["state"], st["type"].get("detail"), st.get("period"),
                 st.get("displayClock"), home.get("score"), away.get("score"),
                 odds.get("details"), odds.get("overUnder"),
                 json.dumps(o_ml, sort_keys=True),
                 json.dumps(o_sp, sort_keys=True),
                 json.dumps(o_to, sort_keys=True))
        meta = games.setdefault(gid, {})
        meta.update({"espn_id": gid, "name": ev.get("name"), "short": ev.get("shortName"),
                     "date": ev.get("date"), "code": code,
                     "kalshi_event_game": f"KXNFLGAME-{DATE_TAG}{code}",
                     "home": ha, "away": aa})
        if sb_state.get(gid) != state:
            row = {"t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid, "code": code,
                   "state": state[0], "detail": state[1], "qtr": state[2],
                   "clock": state[3], "hs": state[4], "as": state[5],
                   "dk_details": state[6], "dk_ou": state[7],
                   "dk_ml": o_ml, "dk_spread": o_sp,
                   "dk_total": o_to,
                   "dk_provider": (odds.get("provider") or {}).get("name")}
            f_sb.write(json.dumps(row) + "\n")
            prev = sb_state.get(gid)
            sb_state[gid] = state
            if prev is not None and prev[0] != state[0]:
                f_ev.write(json.dumps({"t": round(t_recv, 3), "ts": iso(t_recv),
                                       "gid": gid, "code": code, "kind": "status",
                                       "from": prev[0], "to": state[0],
                                       "detail": state[1]}) + "\n")
    return dur

TURNOVER_HINTS = ("intercept", "fumble")

def espn_summary(gid):
    d, dur = get_json(sess_e, f"{ESPN}/summary", UA_E, params={"event": gid})
    t_recv = now()
    meta = games.get(gid, {})
    code = meta.get("code")
    for sp in d.get("scoringPlays", []) or []:
        pid = sp.get("id")
        key = (gid, pid)
        if pid and key not in seen_scores:
            seen_scores.add(key)
            f_ev.write(json.dumps({
                "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid, "code": code,
                "kind": "scoring", "play_id": pid,
                "qtr": (sp.get("period") or {}).get("number"),
                "clock": (sp.get("clock") or {}).get("displayValue"),
                "type": (sp.get("type") or {}).get("text"),
                "scoring_type": (sp.get("scoringType") or {}).get("displayName"),
                "text": sp.get("text"), "hs": sp.get("homeScore"),
                "as": sp.get("awayScore"),
                "team": (sp.get("team") or {}).get("abbreviation")}) + "\n")
    drives = (d.get("drives") or {}).get("previous", []) or []
    for drv in drives:
        for pl in drv.get("plays", []) or []:
            pid = pl.get("id")
            if not pid:
                continue
            key = (gid, pid)
            if key in seen_plays:
                continue
            seen_plays.add(key)
            txt = (pl.get("text") or "")
            typ = (pl.get("type") or {}).get("text") or ""
            low = (txt + " " + typ).lower()
            if any(h in low for h in TURNOVER_HINTS) and not pl.get("scoringPlay"):
                f_ev.write(json.dumps({
                    "t": round(t_recv, 3), "ts": iso(t_recv), "gid": gid, "code": code,
                    "kind": "turnover_candidate", "play_id": pid,
                    "qtr": (pl.get("period") or {}).get("number"),
                    "clock": (pl.get("clock") or {}).get("displayValue"),
                    "type": typ, "text": txt}) + "\n")
    inj = d.get("injuries")
    if inj:
        s = json.dumps(inj, sort_keys=True)
        if inj_seen.get(gid) not in (None, s):
            f_ev.write(json.dumps({"t": round(t_recv, 3), "ts": iso(t_recv),
                                   "gid": gid, "code": code, "kind": "injury_blob_change",
                                   "injuries": inj}) + "\n")
        inj_seen[gid] = s
    return dur

def live_kalshi_events():
    """Kalshi event tickers (game series form) whose ESPN game is in-progress,
    or kicks off within 15 min, or finished within 30 min."""
    out = set()
    t = now()
    for gid, meta in games.items():
        st = sb_state.get(gid)
        state = st[0] if st else None
        try:
            ko = datetime.fromisoformat(meta["date"].replace("Z", "+00:00")).timestamp()
        except Exception:
            ko = None
        if state == "in":
            out.add(meta["kalshi_event_game"])
        elif state == "pre" and ko and ko - t <= 900:
            out.add(meta["kalshi_event_game"])
        elif state == "post" and ko and t - ko <= 4 * 3600:
            out.add(meta["kalshi_event_game"])
    # translate game-series event ticker to the per-series forms used in snapshots
    res = set()
    for ge in out:
        suffix = ge.split(DATE_TAG, 1)[1]
        for s in SERIES:
            res.add(f"{s}-{DATE_TAG}{suffix}")
    return res

def all_final():
    return bool(games) and all((sb_state.get(g) or ("",))[0] == "post" for g in games)

def main():
    log("poller start")
    last_k = last_e = last_b = 0.0
    last_min_log = 0.0
    final_since = None
    while True:
        t = now()
        if t >= HARD_STOP:
            log("hard stop reached; exiting")
            break
        live = live_kalshi_events()
        any_live = any((sb_state.get(g) or ("",))[0] == "in" for g in games)
        k_cad = K_CAD_LIVE if (live or any_live) else K_CAD_IDLE
        e_cad = E_CAD_LIVE if (live or any_live) else E_CAD_IDLE
        try:
            if t - last_e >= e_cad:
                last_e = t
                espn_scoreboard()
                live = live_kalshi_events()
                for gid, meta in list(games.items()):
                    st = (sb_state.get(gid) or ("",))[0]
                    if st == "in":
                        try:
                            espn_summary(gid)
                        except Exception as e:
                            log(f"summary {gid} error: {e}")
            if t - last_k >= k_cad:
                last_k = t
                durs = kalshi_cycle(live)
                if durs:
                    f_cy.write(json.dumps({"t": round(t, 3), "ts": iso(t),
                                           "kalshi_req_durs": durs,
                                           "n_markets": len(last_snap)}) + "\n")
            if live and t - last_b >= BOOK_CAD:
                last_b = t
                book_cycle(live)
            if t - last_min_log >= 300:
                last_min_log = t
                log(f"heartbeat: games={len(games)} markets={len(last_snap)} "
                    f"live={sorted(live)[:3]}... final={all_final()}")
            if all_final():
                if final_since is None:
                    final_since = t
                elif t - final_since >= 1800:
                    log("all games final for 30 min; exiting")
                    break
            else:
                final_since = None
        except Exception:
            log("cycle error:\n" + traceback.format_exc())
        time.sleep(2)
    log("poller exit")

if __name__ == "__main__":
    main()
