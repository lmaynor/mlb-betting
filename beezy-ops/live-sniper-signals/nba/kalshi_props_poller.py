#!/usr/bin/env python3
"""NBA in-play Kalshi PLAYER-PROP book capture (Stage 0 prop tape).

Read-only public API polling. Capture only; no orders, no trading.

Why this lane exists: Neon ruling RUL-20261129-nba-live-props-design
section (b) requires an in-game liquidity tape for Kalshi NBA player
props (openness, spread, touch depth, event staleness) ahead of the
Dec 15 prop Go/Kill gate. This poller piggybacks the Stage 0 capture
for the Nov 30 (26NOV30) and Dec 1 (26DEC01) slates; it does not touch
the game-line lanes or their files.

Scope per game (in its live window, ESPN state == "in"):
  - Families: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBAPRA
    (the singles study's prop series, minus BLK/STL which the ruling
    excludes from live v1).
  - Players: top 4 starters per team. Starters come from the ESPN
    summary boxscore (starter flags, refreshed until posted); ranking
    among a team's players with prop markets is starters first, then
    by number of families listed, then by highest points strike
    (prominence proxy). Until starters post, the same prominence
    ranking alone selects the 4.
  - Tickers: ONE per selected player x family: the strike whose yes
    mid is closest to 0.50 at discovery time (the at-the-money strike,
    where staleness and depth metrics matter). Re-selected every
    discovery cycle (5 min) so the tracked strike migrates with the
    market. Full book (depth=0) per snapshot.

Writes: nba_kalshi_prop_books.jsonl, same snapshot style as
nba_kalshi_books.jsonl plus prop context:
  {t, ts, tk, ev, series, game, team, player, floor_strike, ob}
and nba_kalshi_prop_meta.jsonl, one row per discovered prop market:
  {t, ts, tk, ev, series, game, team, player, floor_strike, title,
   status}

Rate discipline (mirrors kalshi_fastml_poller): request starts paced
through a shared pacer (base 0.25s) with a 4-thread pool; on HTTP 429
the lane pauses 60s and doubles its pace (cap 1.2s) until 10 clean
minutes pass. Rows are written on book change plus a 15s heartbeat
per ticker. Worst case load: 2-3 games live at once x <=40 tickers
= 80-120 tickers, a ~20-30s cycle at base pace; one game live is
<=40 tickers, ~10s.

Discovery note: at build time (2026-11-29T22:40Z) Kalshi listed NO
prop events for 26NOV30/26DEC01 yet (only tonight's 26NOV29 slate);
the singles study's pregame window implies props list hours before
tip. Discovery re-checks every 5 min and capture starts automatically
when a slate's games tip.

Hard stop: 2026-12-02T08:00Z, or 15 min after every game is final.
"""
import json, os, re, threading, time, traceback, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

OUT = os.path.dirname(os.path.abspath(__file__))
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
UA_K = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
UA_E = {"User-Agent": "beezy-research/0.1"}  # plain named UA, no "@"
DATE_TAGS = ["26NOV30", "26DEC01"]
ESPN_DATES = ["20261130", "20261201"]
SERIES_LIST = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA"]
HARD_STOP = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc).timestamp()

DISCOVER_CAD = 300.0
WINDOW_CAD = 60.0
STARTER_CAD = 600.0
PACE_BASE = 0.25       # spacing between request starts (s)
PACE_MAX = 1.2
HB_PROP = 15.0         # per-ticker heartbeat while targeted (s)
MIN_CYCLE_S = 5.0
FINAL_GRACE_S = 900
WORKERS = 4
TOP_N = 4              # starters per team
MAX_TARGETS = 200      # safety valve across simultaneous games

# ESPN abbreviation -> Kalshi event-code abbreviation
ALIAS = {"SA": "SAS", "NY": "NYK", "UTAH": "UTA", "GS": "GSW", "NO": "NOP",
         "WSH": "WAS"}

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

f_book = open(os.path.join(OUT, "nba_kalshi_prop_books.jsonl"), "a",
              buffering=1)
f_meta = open(os.path.join(OUT, "nba_kalshi_prop_meta.jsonl"), "a",
              buffering=1)
write_lock = threading.Lock()

def log(msg):
    print(f"[{iso(now())}] {msg}", flush=True)

# ---------------- rate control (mirror of kalshi_fastml_poller) ----
class Pacer:
    """Global request-start pacer shared by all worker threads."""
    def __init__(self):
        self.pace = PACE_BASE
        self.next_t = 0.0
        self.lock = threading.Lock()

    def wait(self):
        with self.lock:
            t = now()
            start = max(t, self.next_t)
            self.next_t = start + self.pace
            delay = start - t
        if delay > 0:
            time.sleep(delay)

pacer = Pacer()
backoff_until = 0.0
last_429 = 0.0
state_lock = threading.Lock()

def trigger_429():
    global backoff_until, last_429
    with state_lock:
        t = now()
        backoff_until = max(backoff_until, t + 60)
        if t - last_429 > 60:
            pacer.pace = min(PACE_MAX, pacer.pace * 2) if last_429 \
                else PACE_BASE * 2
            log(f"429 backoff: pausing 60s, pace now {pacer.pace:.2f}s")
        last_429 = t

def maybe_reset_pace():
    with state_lock:
        if last_429 and now() - last_429 >= 600 and pacer.pace != PACE_BASE:
            pacer.pace = PACE_BASE
            log("10 clean minutes: pace restored to 0.25s")

# ---------------- http ----------------
_tls = threading.local()

def sess():
    if not hasattr(_tls, "s"):
        _tls.s = requests.Session()
    return _tls.s

def get_json(url, headers, params=None, timeout=25):
    r = sess().get(url, headers=headers, params=params, timeout=timeout)
    if r.status_code == 429:
        raise RuntimeError("HTTP 429 rate limited")
    r.raise_for_status()
    return r.json()

# ---------------- state ----------------
prop_markets = {}   # tk -> {ev, series, game, team, player, pkey,
                    #         floor_strike, mid}
meta_written = set()
espn_games = {}     # kalshi code -> {gid, state, tip_ts, teams:{kalshi
                    #                  code -> espn abbr}}
starters = {}       # kalshi code -> {team kalshi code -> set(pkey)}
starters_try = {}   # kalshi code -> last summary fetch ts
last_book = {}      # tk -> (state_str, last_write_ts)

def norm_name(name):
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace(".", " ").replace("'", "")
    toks = [t for t in re.split(r"\s+", s) if t and t not in
            ("jr", "sr", "ii", "iii", "iv")]
    return " ".join(toks)

def game_code_of(ev_ticker, series):
    part = ev_ticker.split("-", 1)[1] if "-" in ev_ticker else ""
    for tag in DATE_TAGS:
        if part.startswith(tag):
            return part[len(tag):]
    return None

def discover():
    """(Re)discover prop markets for the two slates, all 5 series.
    Requests are sequential and paced (5 calls per cycle)."""
    found = 0
    for s in SERIES_LIST:
        pacer.wait()
        try:
            d = get_json(f"{KALSHI}/events", UA_K,
                         params={"series_ticker": s, "status": "open",
                                 "with_nested_markets": "true",
                                 "limit": 200})
        except Exception as e:
            log(f"discover {s} error: {e}")
            if "429" in str(e):
                trigger_429()
            continue
        for ev in d.get("events", []):
            et = ev.get("event_ticker", "")
            if not any(tag in et for tag in DATE_TAGS):
                continue
            game = game_code_of(et, s)
            if not game or len(game) != 6:
                continue
            for m in ev.get("markets", []):
                tk = m["ticker"]
                parts = tk.split("-")
                if len(parts) < 4:
                    continue
                team = parts[2][:3]
                if team not in (game[:3], game[3:]):
                    continue
                title = m.get("title") or ""
                player = title.split(":", 1)[0].strip() if ":" in title \
                    else (m.get("yes_sub_title") or "")
                yb, ya = m.get("yes_bid_dollars"), m.get("yes_ask_dollars")
                mid = None
                try:
                    if yb is not None and ya is not None:
                        mid = (float(yb) + float(ya)) / 2.0
                    elif m.get("last_price_dollars") is not None:
                        mid = float(m["last_price_dollars"])
                except (TypeError, ValueError):
                    mid = None
                prop_markets[tk] = {
                    "ev": et, "series": s, "game": game, "team": team,
                    "player": player, "pkey": norm_name(player),
                    "floor_strike": m.get("floor_strike"), "mid": mid}
                found += 1
                if tk not in meta_written:
                    meta_written.add(tk)
                    with write_lock:
                        f_meta.write(json.dumps({
                            "t": round(now(), 3), "ts": iso(now()),
                            "tk": tk, "ev": et, "series": s, "game": game,
                            "team": team, "player": player,
                            "floor_strike": m.get("floor_strike"),
                            "cap_strike": m.get("cap_strike"),
                            "title": title,
                            "status": m.get("status")}) + "\n")
        time.sleep(1.0)
    log(f"discover: {found} prop markets tracked "
        f"({len(prop_markets)} total) for {DATE_TAGS}")

def espn_windows():
    events = []
    for espn_date in ESPN_DATES:
        d = get_json(f"{ESPN}/scoreboard", UA_E,
                     params={"dates": espn_date})
        events.extend(d.get("events", []))
    for ev in events:
        comp = ev["competitions"][0]
        st = comp["status"]["type"]["state"]
        teams = {t["homeAway"]: t for t in comp["competitors"]}
        aa = teams["away"]["team"]["abbreviation"]
        ha = teams["home"]["team"]["abbreviation"]
        ka, kh = ALIAS.get(aa, aa), ALIAS.get(ha, ha)
        code = f"{ka}{kh}"
        try:
            tip = datetime.fromisoformat(
                ev["date"].replace("Z", "+00:00")).timestamp()
        except Exception:
            tip = None
        espn_games[code] = {"gid": ev.get("id"), "state": st,
                            "tip_ts": tip,
                            "teams": {ka: aa, kh: ha}}

def refresh_starters():
    """Fetch ESPN summary boxscores for live games whose starters are
    not yet known for both teams; cache normalized starter name sets."""
    for code, g in list(espn_games.items()):
        if g["state"] != "in" or not g.get("gid"):
            continue
        have = starters.get(code, {})
        if len(have) >= 2 and all(len(v) >= 4 for v in have.values()):
            continue
        if now() - starters_try.get(code, 0) < STARTER_CAD:
            continue
        starters_try[code] = now()
        try:
            d = get_json(f"{ESPN}/summary", UA_E,
                         params={"event": g["gid"]})
        except Exception as e:
            log(f"summary {code} error: {e}")
            continue
        out = {}
        for tentry in d.get("boxscore", {}).get("players", []):
            abbr = tentry.get("team", {}).get("abbreviation")
            kteam = ALIAS.get(abbr, abbr)
            names = set()
            stats = tentry.get("statistics") or []
            if stats:
                for p in stats[0].get("athletes", []):
                    if p.get("starter"):
                        nm = p.get("athlete", {}).get("displayName")
                        if nm:
                            names.add(norm_name(nm))
            if names:
                out[kteam] = names
        if out:
            starters[code] = out
            log(f"starters {code}: " +
                "; ".join(f"{t}={len(v)}" for t, v in out.items()))

def select_targets():
    """Central-strike ticker per (selected player, family) for games
    in their live window."""
    by_game = {}
    for tk, m in prop_markets.items():
        by_game.setdefault(m["game"], []).append((tk, m))
    targets = []
    for game, rows in by_game.items():
        g = espn_games.get(game)
        if not g or g["state"] != "in":
            continue
        # players per team: pkey -> {families, pts_top, name}
        per_team = {}
        fam_map = {}   # (pkey, series) -> [(tk, m)]
        for tk, m in rows:
            info = per_team.setdefault(m["team"], {}).setdefault(
                m["pkey"], {"fams": set(), "pts_top": -1.0,
                            "name": m["player"]})
            info["fams"].add(m["series"])
            if m["series"] == "KXNBAPTS" and \
                    m["floor_strike"] is not None:
                info["pts_top"] = max(info["pts_top"],
                                      float(m["floor_strike"]))
            fam_map.setdefault((m["pkey"], m["series"]), []).append((tk, m))
        for team, players in per_team.items():
            st = starters.get(game, {}).get(team, set())
            def rank(item):
                pkey, info = item
                return (0 if pkey in st else 1,
                        -len(info["fams"]), -info["pts_top"], pkey)
            chosen = [pk for pk, _ in
                      sorted(players.items(), key=rank)[:TOP_N]]
            for pk in chosen:
                for s in SERIES_LIST:
                    cands = fam_map.get((pk, s))
                    if not cands:
                        continue
                    def dist(item):
                        tk, m = item
                        mid = m["mid"]
                        return abs(mid - 0.5) if mid is not None else 0.99
                    targets.append(min(cands, key=dist)[0])
    targets = sorted(set(targets))
    if len(targets) > MAX_TARGETS:
        log(f"targets capped: {len(targets)} -> {MAX_TARGETS}")
        targets = targets[:MAX_TARGETS]
    return targets

def fetch_one(tk):
    wait = backoff_until - now()
    if wait > 0:
        time.sleep(min(wait, 65))
    pacer.wait()
    try:
        d = get_json(f"{KALSHI}/markets/{tk}/orderbook", UA_K,
                     params={"depth": 0})
    except Exception as e:
        if "429" in str(e):
            trigger_429()
        else:
            log(f"book {tk} error: {e}")
        return
    t_recv = now()
    ob = d.get("orderbook_fp") or d.get("orderbook") or {}
    state = json.dumps(ob, sort_keys=True)
    m = prop_markets[tk]
    with write_lock:
        prev = last_book.get(tk)
        if prev is None or prev[0] != state or \
                (t_recv - prev[1]) >= HB_PROP:
            f_book.write(json.dumps({
                "t": round(t_recv, 3), "ts": iso(t_recv), "tk": tk,
                "ev": m["ev"], "series": m["series"], "game": m["game"],
                "team": m["team"], "player": m["player"],
                "floor_strike": m["floor_strike"], "ob": ob}) + "\n")
            last_book[tk] = (state, t_recv)

def all_final():
    return bool(espn_games) and all(
        g["state"] == "post" for g in espn_games.values())

def main():
    log("kalshi props poller start (series " + "+".join(SERIES_LIST) +
        ", tags " + "+".join(DATE_TAGS) + ")")
    last_disc = last_win = last_hb = 0.0
    final_since = None
    last_cycle_s = None
    n_targets = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        while True:
            t = now()
            if t >= HARD_STOP:
                log("hard stop reached; exiting")
                break
            try:
                maybe_reset_pace()
                if t - last_win >= WINDOW_CAD:
                    last_win = t
                    try:
                        espn_windows()
                    except Exception as e:
                        log(f"espn window error: {e}")
                if t - last_disc >= DISCOVER_CAD:
                    last_disc = t
                    discover()
                    refresh_starters()
                targets = select_targets()
                n_targets = len(targets)
                if targets:
                    t0 = now()
                    list(pool.map(fetch_one, targets))
                    last_cycle_s = now() - t0
                    if last_cycle_s < MIN_CYCLE_S:
                        time.sleep(MIN_CYCLE_S - last_cycle_s)
                else:
                    time.sleep(5)
                if t - last_hb >= 300:
                    last_hb = t
                    log(f"heartbeat: prop_markets={len(prop_markets)} "
                        f"targets={n_targets} "
                        f"cycle_s={last_cycle_s and round(last_cycle_s, 1)} "
                        f"pace={pacer.pace:.2f}s final={all_final()}")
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
    log("kalshi props poller exit")

if __name__ == "__main__":
    main()
