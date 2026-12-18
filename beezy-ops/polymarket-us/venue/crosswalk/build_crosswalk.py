#!/usr/bin/env python3
"""Build the Polymarket US <-> Kalshi game-event crosswalk.

Sources (both keyless):
  - Kalshi public API: game (moneyline) events for the four
    leagues' series, paginated in full, filtered to the requested
    ET dates locally. For each matched event, the spread and total
    series event tickers are probed directly (one GET each) to
    record whether Kalshi lists those markets for the game.
  - Polymarket US: the recorder's banked market-meta tape
    (~/workspace/polymarket-us/venue/recorder/
    polymarket_us_market_meta.jsonl) — the same discovery the
    recorder banks books from, so the crosswalk describes exactly
    the markets under record. Latest row per slug wins.

Matching is conservative (see match.py): league + both teams
(alias-normalized) + date must agree, and the date must agree on
three fields (Kalshi ticker, PMUS slug, PMUS gameStartTime in ET).
Ambiguity on either side blocks the match and is listed.

Outputs (this directory):
  pmus_kalshi_crosswalk.json — matches, unmatched, ambiguous,
    coverage.
  COVERAGE.md — the human summary.

Prices are never read here and never copied across venues.

Run: ~/workspace/polymarket-us/.venv/bin/python build_crosswalk.py
     [--dates 2026-11-30,2026-12-01]
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

os.environ["no_proxy"] = ",".join(
    p for p in os.environ.get("no_proxy", "").split(",")
    if p and "[" not in p)
os.environ["NO_PROXY"] = os.environ["no_proxy"]

import httpx  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from match import match_events  # noqa: E402

UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
META_TAPE = os.path.join(
    HERE, "..", "recorder", "polymarket_us_market_meta.jsonl")
ET = ZoneInfo("America/New_York")

SERIES = {  # league -> (game, spread, total) Kalshi series tickers
    "nba": ("KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL"),
    "nfl": ("KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"),
    "nhl": ("KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL"),
    "cbb": ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"),
}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
     "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
TICKER_RE = re.compile(r"^[A-Z]+-(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$")
SUBTITLE_RE = re.compile(r"^([A-Z0-9]+) (?:vs|at) ([A-Z0-9]+) \(")


def get_with_backoff(client, url, params=None):
    """Kalshi's public API rate-limits pagination bursts; retry
    429/5xx with exponential backoff instead of failing the build."""
    delay = 2.0
    for attempt in range(6):
        r = client.get(url, params=params)
        if r.status_code not in (429, 500, 502, 503, 504):
            return r
        if attempt == 5:
            r.raise_for_status()
        time.sleep(float(r.headers.get("Retry-After", delay)))
        delay *= 2
    return r


def kalshi_events(client, series):
    out, cursor = [], None
    while True:
        params = {"series_ticker": series, "limit": 200}
        if cursor:
            params["cursor"] = cursor
        r = get_with_backoff(client, f"{KALSHI}/events", params)
        r.raise_for_status()
        d = r.json()
        out.extend(d.get("events", []))
        cursor = d.get("cursor")
        if not cursor:
            return out
        time.sleep(0.5)


def parse_kalshi_event(e, league):
    """-> dict or None (unparseable: listed, never guessed)."""
    ticker = e.get("event_ticker", "")
    m = TICKER_RE.match(ticker)
    sm = SUBTITLE_RE.match(e.get("sub_title") or "")
    if not m or not sm:
        return None
    yy, mon, dd = int(m.group(1)), MONTHS[m.group(2)], int(m.group(3))
    date = f"20{yy:02d}-{mon:02d}-{dd:02d}"
    away, home = sm.group(1), sm.group(2)
    if m.group(4) != away + home:
        return None  # ticker and sub_title disagree: refuse
    return {"league": league, "date": date, "away": away,
            "home": home, "event_ticker": ticker,
            "sub_title": e.get("sub_title")}


def kalshi_series_event_exists(client, series, date, away, home):
    """Probe the derived spread/total event ticker directly."""
    yymmdd = (f"{int(date[2:4]):02d}"
              + ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL",
                 "AUG", "SEP", "OCT", "NOV", "DEC"][int(date[5:7]) - 1]
              + f"{int(date[8:10]):02d}")
    ticker = f"{series}-{yymmdd}{away}{home}"
    r = get_with_backoff(client, f"{KALSHI}/events/{ticker}")
    return ticker if r.status_code == 200 else None


def pmus_events_from_tape(path):
    """Latest meta row per slug -> one event dict per game that has
    a moneyline market, plus the count of game events without one."""
    latest = {}
    with open(path) as f:
        for line in f:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            latest[row["slug"]] = row
    events = {}
    no_ml = 0
    for row in latest.values():
        if row.get("kind") != "game":
            continue
        ev = events.setdefault(row["ev"], {
            "ev": row["ev"], "league": row["league"],
            "away": row["away"], "home": row["home"],
            "game_start": row["game_start"],
            "moneyline": None, "spreads": [], "totals": []})
        if row["market_type"] == "moneyline":
            ev["moneyline"] = row["slug"]
        elif row["market_type"] == "spreads":
            ev["spreads"].append(row["slug"])
        elif row["market_type"] == "totals":
            ev["totals"].append(row["slug"])
    out = []
    for ev in events.values():
        if ev["moneyline"] is None:
            no_ml += 1
            continue
        # slug date from the moneyline slug; ET date from start time
        slug_date = "-".join(ev["moneyline"].split("-")[4:7])
        start = datetime.fromisoformat(
            ev["game_start"].replace("Z", "+00:00"))
        et_date = start.astimezone(ET).date().isoformat()
        ev["slug_date"] = slug_date
        ev["et_date"] = et_date
        ev["date"] = slug_date
        out.append(ev)
    return out, no_ml


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dates", default=None,
                    help="comma-separated ET dates; default today "
                         "and tomorrow ET")
    args = ap.parse_args()
    if args.dates:
        dates = [d.strip() for d in args.dates.split(",")]
    else:
        today = datetime.now(ET).date()
        dates = [today.isoformat(),
                 (today + timedelta(days=1)).isoformat()]
    date_set = set(dates)

    client = httpx.Client(timeout=30, headers=UA)
    kalshi, kalshi_unparseable = [], []
    kalshi_listed_total = {}
    for league, (series, _, _) in SERIES.items():
        raw = kalshi_events(client, series)
        kalshi_listed_total[league] = len(raw)
        for e in raw:
            parsed = parse_kalshi_event(e, league)
            if parsed is None:
                kalshi_unparseable.append(e.get("event_ticker"))
            elif parsed["date"] in date_set:
                kalshi.append(parsed)

    pmus_all, pmus_no_ml = pmus_events_from_tape(META_TAPE)
    # the triple-date rule: slug date must equal the ET start date,
    # else the event is set aside as date-inconsistent, not matched
    pmus, pmus_date_inconsistent = [], []
    for ev in pmus_all:
        if ev["date"] not in date_set:
            continue
        if ev["slug_date"] != ev["et_date"]:
            pmus_date_inconsistent.append(ev)
        else:
            pmus.append(ev)

    matches, un_k, un_p, ambiguous = match_events(kalshi, pmus)

    for mt in matches:
        _, spread_series, total_series = SERIES[mt["league"]]
        k = mt["kalshi"]
        mt["kalshi_spread_event"] = kalshi_series_event_exists(
            client, spread_series, k["date"], k["away"], k["home"])
        mt["kalshi_total_event"] = kalshi_series_event_exists(
            client, total_series, k["date"], k["away"], k["home"])
        mt["pmus_spread_count"] = len(mt["pmus"]["spreads"])
        mt["pmus_total_count"] = len(mt["pmus"]["totals"])

    coverage = {}
    for league in SERIES:
        ks = [e for e in kalshi if e["league"] == league]
        ps = [e for e in pmus if e["league"] == league]
        ms = [m for m in matches if m["league"] == league]
        coverage[league] = {
            "kalshi_game_events_in_window": len(ks),
            "kalshi_matched": len(ms),
            "kalshi_coverage": (round(len(ms) / len(ks), 4)
                                if ks else None),
            "pmus_game_events_in_window": len(ps),
            "pmus_matched": len(ms),
        }
    result = {
        "built_ts": datetime.now(timezone.utc).isoformat(),
        "window_et_dates": dates,
        "note": ("Identity links only. A match links two different "
                 "venues' markets on the same game; prices are "
                 "never copied across venues."),
        "kalshi_events_listed_all_dates": kalshi_listed_total,
        "kalshi_unparseable_tickers": kalshi_unparseable,
        "pmus_game_events_without_moneyline": pmus_no_ml,
        "pmus_date_inconsistent": pmus_date_inconsistent,
        "coverage": coverage,
        "matches": matches,
        "unmatched_kalshi": un_k,
        "unmatched_pmus": un_p,
        "ambiguous": ambiguous,
    }
    out_path = os.path.join(HERE, "pmus_kalshi_crosswalk.json")
    with open(out_path, "w") as f:
        json.dump(result, f, indent=1)

    lines = ["# Polymarket US <-> Kalshi crosswalk coverage", "",
             f"Window (ET dates): {', '.join(dates)}",
             f"Built: {result['built_ts']}", ""]
    for league, c in coverage.items():
        lines.append(
            f"- {league.upper()}: {c['kalshi_matched']} of "
            f"{c['kalshi_game_events_in_window']} Kalshi game events "
            f"have a Polymarket US counterpart; "
            f"{c['pmus_matched']} of "
            f"{c['pmus_game_events_in_window']} PMUS game events "
            f"(with a moneyline) matched.")
    lines += ["",
              f"Ambiguous (blocked, listed in the JSON): "
              f"{len(ambiguous)}",
              f"PMUS game events without a moneyline market: "
              f"{pmus_no_ml}",
              f"PMUS date-inconsistent (slug vs ET start): "
              f"{len(pmus_date_inconsistent)}",
              f"Kalshi tickers unparseable: "
              f"{len(kalshi_unparseable)}", ""]
    with open(os.path.join(HERE, "COVERAGE.md"), "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
