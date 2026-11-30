#!/usr/bin/env python3
"""NBA in-play Kalshi book capture: game moneyline + near-the-money
spread/total order books for the 26NOV30 and 26DEC01 events (the
Nov 30 and Dec 1 slates). Appends to the same nba_kalshi_books.jsonl
and nba_kalshi_market_meta.jsonl with the same schemas as
kalshi_poller.py.

Read-only public API polling. Capture only; no orders, no trading.
Writes JSONL under this directory:
  nba_kalshi_books.jsonl       - full order book snapshots per market:
                                 {t, ts, tk, ev, series, ob} where ob is
                                 the raw orderbook_fp payload
                                 (yes_dollars / no_dollars rung lists of
                                 [price, size]); written on change plus
                                 a heartbeat (30s live / 120s pregame)
  nba_kalshi_market_meta.jsonl - one row per discovered market

Series: KXNBAGAME, KXNBASPREAD, and the first totals series from
TOTALS_CANDIDATES that returns tonight's events (KXNBATOTAL returned
zero open events at setup time 2026-11-29T21:45Z; if none of the
candidates has tonight's events, totals are skipped and the gap is
logged once).

Book targets: moneyline markets of games in their live window (tipped,
not final, or within 30 min pre-tip), plus per event the spread/total
markets nearest the money (central strike by yes mid, and strikes
within +/-6.5 pts for spreads, +/-9 pts for totals, max 9 per series).
Game state/tip times come from the ESPN NBA scoreboard (polled 1/min
for windowing only). Book cadence ~18s, requests paced ~0.3s apart:
this egress IP is shared with other Kalshi lanes and has a burst
limit, so the poller stays deliberately gentle; on HTTP 429 it logs
and backs off 60s.

Hard stop: 2026-12-02T08:00Z, or 15 min after every game is final.
"""
import json, os, sys, time, traceback
from datetime import datetime, timezone

import requests

OUT = os.path.dirname(os.path.abspath(__file__))
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
UA_K = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
UA_E = {"User-Agent": "beezy-research/0.1"}  # plain named UA, no "@"
DATE_TAGS = ["26NOV30", "26DEC01"]
ESPN_DATES = ["20261130", "20261201"]
SERIES_FIXED = ["KXNBAGAME", "KXNBASPREAD"]
TOTALS_CANDIDATES = ["KXNBATOTAL", "KXNBATOTALS"]
HARD_STOP = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc).timestamp()

BOOK_CAD = 18.0        # book cycle cadence for live-window games (s)
BOOK_CAD_PRE = 60.0    # book cycle cadence for pregame-only periods
DISCOVER_CAD = 300.0   # market (re)discovery cadence
PACE_S = 0.3           # spacing between orderbook requests
HB_LIVE = 30.0
HB_PRE = 120.0
FINAL_GRACE_S = 900

# ESPN abbreviation -> Kalshi event-code abbreviation
ALIAS = {"SA": "SAS", "NY": "NYK", "UTAH": "UTA", "GS": "GSW", "NO": "NOP",
         "WSH": "WAS"}

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

f_book = open(os.path.join(OUT, "nba_kalshi_books.jsonl"), "a", buffering=1)
f_meta = open(os.path.join(OUT, "nba_kalshi_market_meta.jsonl"), "a", buffering=1)

def log(msg):
    print(f"[{iso(now())}] {msg}", flush=True)

sess_k = requests.Session()
sess_e = requests.Session()

def get_json(sess, url, headers, params=None, timeout=20):
    r = sess.get(url, headers=headers, params=params, timeout=timeout)
    if r.status_code == 429:
        raise RuntimeError("HTTP 429 rate limited")
    r.raise_for_status()
    return r.json()

# ---------------- state ----------------
markets = {}      # tk -> {ev, series, floor_strike, cap_strike, mid}
meta_written = set()
last_book = {}    # tk -> (state_str, last_write_ts)
espn_games = {}   # kalshi code -> {state, tip_ts}
totals_series = None
totals_gap_logged = False

def discover():
    """(Re)discover tonight's markets from nested events."""
    global totals_series, totals_gap_logged
    series_list = list(SERIES_FIXED)
    if totals_series:
        series_list.append(totals_series)
    else:
        series_list.extend(TOTALS_CANDIDATES)
    found_totals = False
    for s in series_list:
        try:
            d = get_json(sess_k, f"{KALSHI}/events", UA_K,
                         params={"series_ticker": s, "status": "open",
                                 "with_nested_markets": "true", "limit": 200})
        except Exception as e:
            log(f"discover {s} error: {e}")
            if "429" in str(e):
                time.sleep(60)
            continue
        for ev in d.get("events", []):
            et = ev.get("event_ticker", "")
            if not any(tag in et for tag in DATE_TAGS):
                continue
            if s in TOTALS_CANDIDATES:
                found_totals = True
                if not totals_series:
                    totals_series = s
                    log(f"totals series resolved: {s}")
            for m in ev.get("markets", []):
                tk = m["ticker"]
                yb, ya = m.get("yes_bid_dollars"), m.get("yes_ask_dollars")
                mid = None
                try:
                    if yb is not None and ya is not None:
                        mid = (float(yb) + float(ya)) / 2.0
                    elif m.get("last_price_dollars") is not None:
                        mid = float(m["last_price_dollars"])
                except (TypeError, ValueError):
                    mid = None
                markets[tk] = {"ev": et, "series": s,
                               "floor_strike": m.get("floor_strike"),
                               "cap_strike": m.get("cap_strike"),
                               "mid": mid}
                if tk not in meta_written:
                    meta_written.add(tk)
                    f_meta.write(json.dumps({
                        "tk": tk, "ev": et, "series": s,
                        "floor_strike": m.get("floor_strike"),
                        "cap_strike": m.get("cap_strike"),
                        "subtitle": m.get("yes_sub_title") or m.get("subtitle"),
                        "title": m.get("title"),
                        "status": m.get("status")}) + "\n")
    if not totals_series and not found_totals and not totals_gap_logged:
        totals_gap_logged = True
        log("GAP: no totals series candidate returned tonight's events; "
            "capturing moneyline + spread only")

def espn_windows():
    """Refresh game states/tip times from the ESPN scoreboard."""
    events = []
    for espn_date in ESPN_DATES:
        d = get_json(sess_e, f"{ESPN}/scoreboard", UA_E,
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

def live_window_events():
    """Kalshi event tickers in their book-capture window: tipped off and
    not final, or tipping within 30 min."""
    out = set()
    t = now()
    for code, g in espn_games.items():
        if g["state"] == "in":
            out.add(code)
        elif g["state"] == "pre" and g["tip_ts"] and g["tip_ts"] - t <= 1800:
            out.add(code)
    res = set()
    for tk, m in markets.items():
        suffix = m["ev"]
        for tag in DATE_TAGS:
            if tag in suffix:
                suffix = suffix.split(tag, 1)[-1]
                break
        if suffix in out:
            res.add(m["ev"])
    return res

def book_targets(live_evs):
    """ML markets of live-window events + near-the-money spread/total."""
    targets = []
    by_ev_series = {}
    for tk, m in markets.items():
        if m["ev"] not in live_evs:
            continue
        if m["series"] == "KXNBAGAME":
            targets.append(tk)
        else:
            by_ev_series.setdefault((m["ev"], m["series"]), []).append(tk)
    for (ev, s), tks in by_ev_series.items():
        window = 6.5 if s == "KXNBASPREAD" else 9.0
        with_mid = [tk for tk in tks if markets[tk]["mid"] is not None]
        pool = with_mid or tks
        central = min(pool, key=lambda tk: abs(
            (markets[tk]["mid"] if markets[tk]["mid"] is not None else 0.5)
            - 0.5))
        cs = markets[central]["floor_strike"]
        chosen = [central]
        if cs is not None:
            for tk in tks:
                fs = markets[tk]["floor_strike"]
                if fs is not None and tk != central \
                        and abs(float(fs) - float(cs)) <= window:
                    chosen.append(tk)
        targets.extend(chosen[:9])
    return targets

def book_cycle(live_evs):
    targets = book_targets(live_evs)
    any_live = any(g["state"] == "in" for g in espn_games.values())
    hb = HB_LIVE if any_live else HB_PRE
    for tk in targets:
        try:
            # depth=0 requests the full book (all rungs, both sides)
            d = get_json(sess_k, f"{KALSHI}/markets/{tk}/orderbook", UA_K,
                         params={"depth": 0})
        except Exception as e:
            log(f"book {tk} error: {e}")
            if "429" in str(e):
                time.sleep(60)
            continue
        t_recv = now()
        ob = d.get("orderbook_fp") or d.get("orderbook") or {}
        state = json.dumps(ob, sort_keys=True)
        prev = last_book.get(tk)
        if prev is None or prev[0] != state or (t_recv - prev[1]) >= hb:
            f_book.write(json.dumps({
                "t": round(t_recv, 3), "ts": iso(t_recv), "tk": tk,
                "ev": markets[tk]["ev"], "series": markets[tk]["series"],
                "ob": ob}) + "\n")
            last_book[tk] = (state, t_recv)
        time.sleep(PACE_S)
    return len(targets)

def all_final():
    return bool(espn_games) and all(
        g["state"] == "post" for g in espn_games.values())

def main():
    log("kalshi poller v2 start (tags 26NOV30+26DEC01)")
    last_disc = last_book_t = last_win = last_hb = 0.0
    final_since = None
    while True:
        t = now()
        if t >= HARD_STOP:
            log("hard stop reached; exiting")
            break
        try:
            if t - last_win >= 60:
                last_win = t
                try:
                    espn_windows()
                except Exception as e:
                    log(f"espn window error: {e}")
            if t - last_disc >= DISCOVER_CAD:
                last_disc = t
                discover()
            live_evs = live_window_events()
            any_live = any(g["state"] == "in" for g in espn_games.values())
            cad = BOOK_CAD if (live_evs or any_live) else BOOK_CAD_PRE
            if t - last_book_t >= cad:
                last_book_t = t
                n = book_cycle(live_evs)
                if t - last_hb >= 300:
                    last_hb = t
                    log(f"heartbeat: markets={len(markets)} "
                        f"live_events={len(live_evs)} targets={n} "
                        f"totals_series={totals_series} final={all_final()}")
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
    log("kalshi poller exit")

if __name__ == "__main__":
    main()
