#!/usr/bin/env python3
"""NBA Kalshi MONEYLINE-ONLY fast book capture.

Read-only public API polling. Capture only; no orders, no trading.

Why this lane exists: the full kalshi_poller cycles moneyline + spread
+ total targets, so each market's snapshot cadence is a median ~56s,
which blurs the Stage 0 audit's 3.0s staleness spec. This poller polls
ONLY the KXNBAGAME moneyline books of games in their live window, with
request starts paced ~0.3s apart through a shared pacer (a small
thread pool overlaps response latency), giving a full-cycle cadence of
<= ~10s for any realistic slate (26 live tickers -> ~8s). Rows are
written on book change plus a 10s heartbeat per ticker, so a stale
touch is provably still stale at most ~10s later.

Coverage: the Nov 29 (26NOV29), Nov 30 (26NOV30) and Dec 1 (26DEC01)
slates; game windows come from the ESPN scoreboards for 20261129,
20261130, 20261201, refreshed every 60s. Discovery (nested events,
KXNBAGAME only) every 5 min picks up each slate's events as Kalshi
lists them.

Writes: nba_kalshi_books_fastml.jsonl with the SAME snapshot schema as
nba_kalshi_books.jsonl: {t, ts, tk, ev, series, ob} where ob is the raw
orderbook_fp payload (full book, depth=0).

Rate discipline: on HTTP 429 the whole lane pauses 60s and the pace
doubles (0.3 -> 0.6 -> 1.2s cap) until 10 clean minutes pass; it slows
down rather than hammering. Steady polling at this pace alongside the
other lanes has been fine; the only 429s seen came from a parallel
probe burst at setup.

Hard stop: 2026-12-02T08:00Z, or 15 min after every game is final.
"""
import json, os, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

OUT = os.path.dirname(os.path.abspath(__file__))
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
UA_K = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
UA_E = {"User-Agent": "beezy-research/0.1"}  # plain named UA, no "@"
SLATES = [("20261129", "26NOV29"), ("20261130", "26NOV30"),
          ("20261201", "26DEC01")]
ESPN_DATES = [d for d, _ in SLATES]
DATE_TAGS = [t for _, t in SLATES]
SERIES = "KXNBAGAME"
HARD_STOP = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc).timestamp()

DISCOVER_CAD = 300.0
WINDOW_CAD = 60.0
PACE_BASE = 0.3        # spacing between request starts (s)
PACE_MAX = 1.2
HB_FAST = 10.0         # per-ticker heartbeat while targeted (s)
PRE_WINDOW_S = 600     # include games tipping within 10 min
MIN_CYCLE_S = 5.0      # floor on full-cycle duration
FINAL_GRACE_S = 900
WORKERS = 3

# ESPN abbreviation -> Kalshi event-code abbreviation
ALIAS = {"SA": "SAS", "NY": "NYK", "UTAH": "UTA", "GS": "GSW", "NO": "NOP",
         "WSH": "WAS"}

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

f_fast = open(os.path.join(OUT, "nba_kalshi_books_fastml.jsonl"), "a",
              buffering=1)
write_lock = threading.Lock()

def log(msg):
    print(f"[{iso(now())}] {msg}", flush=True)

# ---------------- rate control ----------------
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
backoff_until = 0.0      # lane-wide pause deadline after a 429
last_429 = 0.0
state_lock = threading.Lock()

def trigger_429():
    global backoff_until, last_429
    with state_lock:
        t = now()
        backoff_until = max(backoff_until, t + 60)
        if t - last_429 > 60:
            pacer.pace = min(PACE_MAX, pacer.pace * 2) if last_429 else PACE_BASE * 2
            log(f"429 backoff: pausing 60s, pace now {pacer.pace:.1f}s")
        last_429 = t

def maybe_reset_pace():
    with state_lock:
        if last_429 and now() - last_429 >= 600 and pacer.pace != PACE_BASE:
            pacer.pace = PACE_BASE
            log("10 clean minutes: pace restored to 0.3s")

# ---------------- http ----------------
_tls = threading.local()

def sess():
    if not hasattr(_tls, "s"):
        _tls.s = requests.Session()
    return _tls.s

def get_json(url, headers, params=None, timeout=20):
    r = sess().get(url, headers=headers, params=params, timeout=timeout)
    if r.status_code == 429:
        raise RuntimeError("HTTP 429 rate limited")
    r.raise_for_status()
    return r.json()

# ---------------- state ----------------
markets = {}      # tk -> {ev, series}
espn_games = {}   # kalshi code -> {state, tip_ts}
last_book = {}    # tk -> (state_str, last_write_ts)

def discover():
    try:
        d = get_json(f"{KALSHI}/events", UA_K,
                     params={"series_ticker": SERIES, "status": "open",
                             "with_nested_markets": "true", "limit": 200})
    except Exception as e:
        log(f"discover error: {e}")
        if "429" in str(e):
            trigger_429()
        return
    n = 0
    for ev in d.get("events", []):
        et = ev.get("event_ticker", "")
        if not any(tag in et for tag in DATE_TAGS):
            continue
        for m in ev.get("markets", []):
            markets[m["ticker"]] = {"ev": et, "series": SERIES}
            n += 1
    log(f"discover: {n} ML markets tracked for {DATE_TAGS}")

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
        code = f"{ALIAS.get(aa, aa)}{ALIAS.get(ha, ha)}"
        try:
            tip = datetime.fromisoformat(
                ev["date"].replace("Z", "+00:00")).timestamp()
        except Exception:
            tip = None
        espn_games[code] = {"state": st, "tip_ts": tip}

def live_targets():
    """ML tickers of games live now, or tipping within PRE_WINDOW_S."""
    t = now()
    codes = set()
    for code, g in espn_games.items():
        if g["state"] == "in":
            codes.add(code)
        elif g["state"] == "pre" and g["tip_ts"] \
                and 0 <= g["tip_ts"] - t <= PRE_WINDOW_S:
            codes.add(code)
    out = []
    for tk, m in markets.items():
        suffix = m["ev"]
        for tag in DATE_TAGS:
            if tag in suffix:
                suffix = suffix.split(tag, 1)[-1]
                break
        if suffix in codes:
            out.append(tk)
    return sorted(out)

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
    with write_lock:
        prev = last_book.get(tk)
        if prev is None or prev[0] != state or (t_recv - prev[1]) >= HB_FAST:
            f_fast.write(json.dumps({
                "t": round(t_recv, 3), "ts": iso(t_recv), "tk": tk,
                "ev": markets[tk]["ev"], "series": SERIES,
                "ob": ob}) + "\n")
            last_book[tk] = (state, t_recv)

def all_final():
    return bool(espn_games) and all(
        g["state"] == "post" for g in espn_games.values())

def main():
    log("kalshi fastml poller start (KXNBAGAME only, tags "
        + "+".join(DATE_TAGS) + ")")
    last_disc = last_win = last_hb = 0.0
    final_since = None
    last_cycle_s = None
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
                targets = live_targets()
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
                    log(f"heartbeat: markets={len(markets)} "
                        f"targets={len(targets)} "
                        f"cycle_s={last_cycle_s and round(last_cycle_s, 1)} "
                        f"pace={pacer.pace:.1f}s final={all_final()}")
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
    log("kalshi fastml poller exit")

if __name__ == "__main__":
    main()
