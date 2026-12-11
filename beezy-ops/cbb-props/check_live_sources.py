"""Live-source checks for CBB player props (BNK-21, Dec 2, 2026).

(a) BestBook: stream the live normalized tape
    (~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl) and
    count today's (2026-12-02) rows by league prefix; for CBB rows,
    report events, markets, and how many carry a player (props).
    Also grep-count 'cbb' in the NBA-path tape for completeness.
(b) Kalshi: walk the public series catalog
    (api.elections.kalshi.com/trade-api/v2/series) and list every
    series whose ticker/title/tags suggest NCAAB, flagging any that
    look like player props.

Writes live_source_check.json next to this script. Read-only.
"""
from __future__ import annotations

import json
import subprocess
from collections import Counter
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
TODAY = "2026-12-02"
OUT: dict = {}


def bestbook() -> None:
    tape = Path("/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl")
    leagues_today: Counter = Counter()
    leagues_all: Counter = Counter()
    cbb_markets: Counter = Counter()
    cbb_events: set = set()
    cbb_player_rows = 0
    cbb_rows_today = 0
    total = 0
    with open(tape) as f:
        for line in f:
            total += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            ev = d.get("bb_event") or ""
            league = ev.split(":")[0] if ev else "?"
            leagues_all[league] += 1
            ts = str(d.get("ts") or "")
            if ts[:10] != TODAY:
                continue
            leagues_today[league] += 1
            if league == "cbb":
                cbb_rows_today += 1
                cbb_events.add(ev)
                cbb_markets[d.get("market")] += 1
                if d.get("player"):
                    cbb_player_rows += 1
    OUT["bestbook_tape"] = {
        "path": str(tape), "rows_scanned": total,
        "leagues_all_rows": dict(leagues_all.most_common()),
        "leagues_today_2026_12_02": dict(leagues_today.most_common()),
        "cbb_rows_today": cbb_rows_today,
        "cbb_events_today": sorted(cbb_events),
        "cbb_markets_today": dict(cbb_markets.most_common()),
        "cbb_player_prop_rows_today": cbb_player_rows,
    }
    nba_tape = "/home/hatch/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl"
    r = subprocess.run(["grep", "-c", "cbb:", nba_tape], capture_output=True, text=True)
    OUT["bestbook_tape"]["nba_path_tape_cbb_lines"] = int(r.stdout.strip() or 0)
    print("[bestbook]", json.dumps(OUT["bestbook_tape"], indent=1)[:1200])


def kalshi() -> None:
    url = "https://api.elections.kalshi.com/trade-api/v2/series"
    series, cursor = [], None
    for _ in range(30):
        params = {"limit": 1000}
        if cursor:
            params["cursor"] = cursor
        r = requests.get(url, params=params, headers=UA, timeout=60)
        r.raise_for_status()
        body = r.json()
        series.extend(body.get("series", []))
        cursor = body.get("cursor")
        if not cursor:
            break
    OUT["kalshi_series_total"] = len(series)
    hits = []
    for s in series:
        blob = " ".join(str(s.get(k) or "") for k in ("ticker", "title", "category")).lower()
        tags = " ".join(s.get("tags") or []).lower()
        if "ncaa" in blob or "college basketball" in blob or "ncaa" in tags:
            hits.append({"ticker": s.get("ticker"), "title": s.get("title"),
                         "category": s.get("category"), "tags": s.get("tags"),
                         "frequency": s.get("frequency")})
    OUT["kalshi_ncaab_series"] = hits
    propish = [h for h in hits if any(w in (h["ticker"] or "").lower()
                                      for w in ("pts", "reb", "ast", "player", "prop"))]
    OUT["kalshi_ncaab_player_prop_series"] = propish
    print(f"[kalshi] {len(series)} series total; {len(hits)} NCAAB; {len(propish)} player-prop-like")
    for h in hits:
        print("   ", h["ticker"], "|", h["title"])


if __name__ == "__main__":
    bestbook()
    kalshi()
    (HERE / "live_source_check.json").write_text(json.dumps(OUT, indent=1, default=str))
    print("->", HERE / "live_source_check.json")
