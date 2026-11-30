#!/usr/bin/env python3
"""Step 1: Full Census of Kalshi single sports markets mapped to our systems.

Read-only public API calls only with declared Beezy Research User-Agent.
Enumerates:
  - Series metadata (fee_type, fee_multiplier, settlement_sources, status)
  - Currently open / active markets & events (tonight's Nov 28 slate + upcoming)
  - Recently settled markets (last ~7 days, Nov 21-28) for activity/volume/rules
  - Live orderbook depth (best bid/ask, spread, touch size, 3c depth, OI, volume)
  - Settlement rules text (rules_primary, rules_secondary, strike_type, floor_strike)
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
API_BASE = "https://api.elections.kalshi.com/trade-api/v2"
OUT_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Complete list of Kalshi series mapped to our systems (and control / non-existent checks)
SERIES_TO_PROBE = [
    # NBA props (10 sweep-tested + MOD-02 + double-double)
    ("nba/props/rebounds", "KXNBAREB"),
    ("nba/props/rebounds[prot]", "KXNBAREBPROT"),
    ("nba/props/points", "KXNBAPTS"),
    ("nba/props/points[prot]", "KXNBAPTSPROT"),
    ("nba/props/assists", "KXNBAAST"),
    ("nba/props/assists[prot]", "KXNBAASTPROT"),
    ("nba/props/threes", "KXNBA3PT"),
    ("nba/props/threes[prot]", "KXNBA3PTPROT"),
    ("nba/props/blocks", "KXNBABLK"),
    ("nba/props/steals", "KXNBASTL"),
    ("nba/props/points-assists", "KXNBAPA"),
    ("nba/props/points-rebounds", "KXNBAPR"),
    ("nba/props/rebounds-assists", "KXNBARA"),
    ("nba/props/points-assists-rebounds", "KXNBAPRA"),
    ("nba/props/double-double", "KXNBA2D"),
    # NBA games (sweep + bayesratings)
    ("nba/games/moneyline", "KXNBAGAME"),
    ("nba/games/spread", "KXNBASPREAD"),
    ("nba/games/total", "KXNBATOTAL"),
    ("nba/games/team-total-points", "KXNBATEAMTOTAL"),
    ("nba/games/first-half-over-under", "KXNBA1HTOTAL"),
    ("nba/games/q1-over-under", "KXNBA1QTOTAL"),
    # NHL saves (OPS-20 Lane 2) & skater props & games
    ("nhl/props/saves", "KXNHLSAVE"),
    ("nhl/props/saves[twin]", "KXNHLSAVES"),
    ("nhl/props/goals", "KXNHLGOAL"),
    ("nhl/props/points", "KXNHLPTS"),
    ("nhl/props/assists", "KXNHLAST"),
    ("nhl/games/moneyline", "KXNHLGAME"),
    ("nhl/games/total", "KXNHLTOTAL"),
    ("nhl/games/team-total-goals", "KXNHLTEAMTOTAL"),
    # NFL props (sweep) & games
    ("nfl/props/passing-yards", "KXNFLPASSYDS"),
    ("nfl/props/passing-attempts", "KXNFLPASSATT"),
    ("nfl/props/passing-completions", "KXNFLPASSCOMP"),
    ("nfl/props/passing-touchdowns", "KXNFLPASSTDS"),
    ("nfl/props/interceptions", "KXNFLPASSINT"),
    ("nfl/props/receiving-yards", "KXNFLRECYDS"),
    ("nfl/props/receptions", "KXNFLREC"),
    ("nfl/props/rushing-attempts", "KXNFLRSHATT"),
    ("nfl/props/rushing-yards", "KXNFLRSHYDS"),
    ("nfl/props/rushing-receiving-yards", "KXNFLRRYDS"),
    ("nfl/props/anytime-td", "KXNFLANYTD"),
    ("nfl/props/td", "KXNFLTD"),
    ("nfl/games/moneyline", "KXNFLGAME"),
    ("nfl/games/spread", "KXNFLSPREAD"),
    ("nfl/games/total", "KXNFLTOTAL"),
    ("nfl/games/team-total-points", "KXNFLTEAMTOTAL"),
    ("nfl/games/first-half-over-under", "KXNFL1HTOTAL"),
    ("nfl/games/q1-over-under", "KXNFL1QTOTAL"),
    # College / WNBA
    ("ncaab/games/moneyline", "KXNCAABGAME"),
    ("ncaaf/games/moneyline", "KXNCAAFGAME"),
    ("ncaaf/games/spread", "KXNCAAFSPREAD"),
    ("ncaaf/games/total", "KXNCAAFTOTAL"),
    ("wnba/games/moneyline", "KXWNBAGAME"),
]


class Client:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT})

    def get(self, path: str, params: dict | None = None) -> dict:
        delay = 1.0
        for attempt in range(5):
            r = self.s.get(f"{API_BASE}{path}", params=params, timeout=20)
            if r.status_code == 429 and attempt < 4:
                time.sleep(delay)
                delay *= 2
                continue
            if r.status_code == 404:
                return {}
            r.raise_for_status()
            return r.json()
        return {}

    def get_markets(self, series_ticker: str, status: str, max_pages: int = 10, min_close_ts: int | None = None) -> list[dict]:
        out, cursor = [], None
        for _ in range(max_pages):
            params = {"series_ticker": series_ticker, "status": status, "limit": 1000}
            if cursor:
                params["cursor"] = cursor
            if min_close_ts is not None:
                params["min_close_ts"] = min_close_ts
            data = self.get("/markets", params=params)
            batch = data.get("markets") or []
            out.extend(batch)
            cursor = data.get("cursor")
            if not cursor or not batch:
                break
            time.sleep(0.08)
        return out


def _f(val):
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def parse_orderbook_depth(payload: dict) -> dict:
    book = payload.get("orderbook_fp") or payload.get("orderbook") or {}
    def norm(lvls):
        res = []
        for x in lvls or []:
            try:
                p, q = float(x[0]), float(x[1])
                if p > 1.0:
                    p /= 100.0
                res.append((round(p, 4), q))
            except Exception:
                pass
        return res
    yes_l = norm(book.get("yes_dollars") or book.get("yes"))
    no_l = norm(book.get("no_dollars") or book.get("no"))
    best_bid = max((p for p, _ in yes_l), default=None)
    bid_touch = sum(q for p, q in yes_l if p == best_bid) if best_bid is not None else 0.0
    bid_3c = sum(q for p, q in yes_l if best_bid is not None and p >= best_bid - 0.03)
    best_no = max((p for p, _ in no_l), default=None)
    best_ask = round(1.0 - best_no, 4) if best_no is not None else None
    ask_touch = sum(q for p, q in no_l if p == best_no) if best_no is not None else 0.0
    ask_3c = sum(q for p, q in no_l if best_no is not None and p >= best_no - 0.03)
    spread = round(best_ask - best_bid, 4) if (best_ask is not None and best_bid is not None) else None
    return {
        "best_bid": best_bid, "best_ask": best_ask, "spread": spread,
        "bid_touch": bid_touch, "ask_touch": ask_touch,
        "bid_3c": bid_3c, "ask_3c": ask_3c,
        "two_sided": best_bid is not None and best_ask is not None,
    }


def summarize_markets(mks: list[dict], client: Client, sample_books: int = 12) -> dict:
    if not mks:
        return {"n_markets": 0, "n_events": 0}
    events = {m.get("event_ticker") for m in mks}
    vols = [_f(m.get("volume_fp") or m.get("volume")) or 0.0 for m in mks]
    ois = [_f(m.get("open_interest_fp") or m.get("open_interest")) or 0.0 for m in mks]
    bids = [_f(m.get("yes_bid_dollars")) for m in mks]
    asks = [_f(m.get("yes_ask_dollars")) for m in mks]
    spreads = [
        round(a - b, 4) for b, a in zip(bids, asks)
        if b is not None and a is not None and b > 0 and a < 1.0
    ]
    two_sided = sum(1 for b, a in zip(bids, asks) if b is not None and a is not None and b > 0 and a < 1.0)
    strike_types = sorted({str(m.get("strike_type")) for m in mks})
    statuses = {}
    for m in mks:
        st = m.get("status")
        statuses[st] = statuses.get(st, 0) + 1

    # Sample orderbooks for active markets (prioritize highest volume / tightest non-empty book)
    ranked = sorted(
        [m for m in mks if _f(m.get("yes_bid_dollars")) is not None or _f(m.get("yes_ask_dollars")) is not None],
        key=lambda m: (_f(m.get("volume_fp") or m.get("volume")) or 0.0, -((_f(m.get("yes_ask_dollars")) or 1.0) - (_f(m.get("yes_bid_dollars")) or 0.0))),
        reverse=True,
    )
    book_samples = []
    for m in ranked[:sample_books]:
        try:
            ob = client.get(f"/markets/{m['ticker']}/orderbook", params={"depth": 10})
            parsed = parse_orderbook_depth(ob)
            parsed["ticker"] = m["ticker"]
            parsed["title"] = m.get("title")
            parsed["floor_strike"] = m.get("floor_strike")
            parsed["volume"] = _f(m.get("volume_fp") or m.get("volume"))
            parsed["open_interest"] = _f(m.get("open_interest_fp") or m.get("open_interest"))
            book_samples.append(parsed)
            time.sleep(0.06)
        except Exception as e:
            book_samples.append({"ticker": m["ticker"], "error": str(e)})

    sample_mk = mks[0]
    def pct(arr, q):
        if not arr:
            return None
        s = sorted(arr)
        idx = int(round((len(s) - 1) * q))
        return s[idx]

    return {
        "n_markets": len(mks),
        "n_events": len(events),
        "statuses": statuses,
        "strike_types": strike_types,
        "two_sided_quoted": two_sided,
        "two_sided_pct": round(100.0 * two_sided / len(mks), 1),
        "median_spread_c": round(100 * pct(spreads, 0.5), 2) if spreads else None,
        "p25_spread_c": round(100 * pct(spreads, 0.25), 2) if spreads else None,
        "p75_spread_c": round(100 * pct(spreads, 0.75), 2) if spreads else None,
        "total_volume": round(sum(vols), 1),
        "median_volume": round(pct(vols, 0.5) or 0.0, 1),
        "max_volume": round(max(vols), 1),
        "total_oi": round(sum(ois), 1),
        "median_oi": round(pct(ois, 0.5) or 0.0, 1),
        "rules_primary_sample": sample_mk.get("rules_primary"),
        "rules_secondary_sample": sample_mk.get("rules_secondary"),
        "sample_ticker": sample_mk.get("ticker"),
        "sample_title": sample_mk.get("title"),
        "sample_floor_strike": sample_mk.get("floor_strike"),
        "book_samples": book_samples,
    }


def main():
    now = datetime.now(timezone.utc)
    min_close_ts = int((now - timedelta(days=7)).timestamp())
    c = Client()
    results = []
    for sys_name, series in SERIES_TO_PROBE:
        s_meta = c.get(f"/series/{series}").get("series") or {}
        open_mks = c.get_markets(series, "open", max_pages=5)
        settled_mks = c.get_markets(series, "settled", max_pages=3, min_close_ts=min_close_ts)
        open_sum = summarize_markets(open_mks, c, sample_books=8)
        settled_vols = [_f(m.get("volume_fp") or m.get("volume")) or 0.0 for m in settled_mks]
        settled_events = {m.get("event_ticker") for m in settled_mks}
        row = {
            "system": sys_name,
            "series": series,
            "series_exists": bool(s_meta),
            "title": s_meta.get("title"),
            "fee_type": s_meta.get("fee_type"),
            "fee_multiplier": s_meta.get("fee_multiplier"),
            "settlement_sources": s_meta.get("settlement_sources"),
            "open_summary": open_sum,
            "settled_7d_markets": len(settled_mks),
            "settled_7d_events": len(settled_events),
            "settled_7d_total_volume": round(sum(settled_vols), 1),
            "settled_7d_median_volume": round(sorted(settled_vols)[len(settled_vols)//2], 1) if settled_vols else 0.0,
            "settled_rules_primary_sample": settled_mks[0].get("rules_primary") if settled_mks else None,
            "settled_rules_secondary_sample": settled_mks[0].get("rules_secondary") if settled_mks else None,
        }
        results.append(row)
        print(
            f"{sys_name:34s} | {series:16s} | fee={str(row['fee_type']):26s} | "
            f"open={open_sum['n_markets']:4d} ({open_sum['n_events']:2d} ev, {open_sum.get('two_sided_pct',0):5.1f}% 2s, med_spr={open_sum.get('median_spread_c')}c, vol={open_sum.get('total_volume',0):8.0f}) | "
            f"7d_set={len(settled_mks):4d} ({len(settled_events):2d} ev, vol={row['settled_7d_total_volume']:8.0f})"
        )
        time.sleep(0.05)

    out_path = OUT_DIR / "census_2026-11-28.json"
    with open(out_path, "w") as f:
        json.dump({"captured_at_utc": now.isoformat(), "series": results}, f, indent=2)
    print(f"\nSaved full census to {out_path}")


if __name__ == "__main__":
    main()
