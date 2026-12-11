#!/usr/bin/env python3
"""Work item 3 (capture half) — Forward capture poller through Dec 2, 2026.

Hard stop 2026-12-03T08:00:00Z (same as the Kalshi capture). Read-only public
catalog only, declared Beezy Research User-Agent, no credentials, no orders.

Per cycle (POLL_INTERVAL_SEC = 120.0, stamped on every banked row per N6):
  - In-scope Novig singles (21 base market types: 10 NBA prop families,
    NHL saves + SOG, 9 NFL prop families) with start in [T+5m, T+4.5h]:
    top-of-book (embedded catalog touch + qty), volume, open interest, fee
    object, voids field.
  - Trades: the public catalog's per-market trades endpoint (the repo client
    exposes no trades method, so a plain GET on the same public base) for any
    watched market whose volume rose since the last cycle.
  - Concurrent sharp sportsbook consensus (BettingPros), fair EXCLUDING Novig's
    own quote, repriced to each Novig strike; banked every refresh for
    +5m/+15m/+60m/close markouts.
  - NBA official injury exclusions (Out/Doubtful/Questionable, player-level).

Streaming note (N6): Novig's streaming API is signed-websocket (keys required);
this credential-free study polls REST at 120.0s and stamps the interval on
every snapshot and fill grade, the same stated limitation as the Kalshi study.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, "/home/hatch/workspace/beezy/novig-singles-study/scripts")
import common as cm

ET = ZoneInfo("America/New_York")
HARD_STOP_UTC = datetime(2026, 12, 3, 8, 0, 0, tzinfo=timezone.utc)
POLL_INTERVAL_SEC = 120.0
DATA_DIR = cm.DATA_DIR
DATA_DIR.mkdir(parents=True, exist_ok=True)
PUBLIC_BASE = "https://api.novig.com"


def fetch_market_trades(sess: requests.Session, market_id: str, limit_pages: int = 2) -> list[dict]:
    out, after = [], None
    for _ in range(limit_pages):
        params = {"limit": 100}
        if after:
            params["after"] = after
        r = sess.get(f"{PUBLIC_BASE}/v3/public/catalog/markets/{market_id}/trades",
                     params=params, timeout=15)
        if r.status_code != 200:
            return out
        page = r.json()
        out += page.get("items", [])
        after = page.get("next")
        if not after or not page.get("items"):
            break
    return out


def run_one_cycle(client, sess: requests.Session, state: dict) -> dict:
    now = datetime.now(timezone.utc)
    if now >= HARD_STOP_UTC:
        return {"status": "hard_stop", "ts_utc": now.isoformat()}
    now_ts = now.timestamp()
    dt_et = now.astimezone(ET).date().isoformat()

    # Refresh sharp + injuries every 4 minutes (banked for markout grading)
    if time.time() - state.get("last_sharp_ts", 0.0) >= 240.0 or "sharp_map" not in state:
        dates = [dt_et]
        if now.astimezone(ET).hour < 4:
            dates.append((now.astimezone(ET).date() - timedelta(days=1)).isoformat())
        merged = {}
        for d in reversed(dates):
            merged.update(cm.fetch_sharp_snapshot(d))
        state["sharp_map"] = merged
        excl, src = cm.fetch_nba_injury_exclusions(dt_et)
        if not excl and len(dates) > 1:
            excl, src = cm.fetch_nba_injury_exclusions(dates[1])
        state["excl_players"] = excl
        state["inj_src"] = src
        state["last_sharp_ts"] = time.time()
        if merged:
            cm.append_jsonl(DATA_DIR / f"sharp_{dt_et}.jsonl", list(merged.values()))

    sharp_map = state["sharp_map"]
    excl_players = state["excl_players"]
    mkt_state: dict[str, dict] = state.setdefault("markets", {})

    book_rows, trade_rows = [], []
    watched = set()
    for sysid, cfg in cm.SYSTEMS.items():
        try:
            mkts = client.list_markets(cfg["league"], marketType=cfg["mtype"])
        except Exception as e:
            print(f"[{now.isoformat()}] WARN list {sysid}: {e}", flush=True)
            continue
        for m in mkts:
            if m.get("status") != "OPEN":
                continue
            starts = (m.get("startsTs") or 0) / 1000.0
            mins_to_start = (starts - now_ts) / 60.0
            if not (5.0 <= mins_to_start <= 270.0):
                continue
            mid = m["marketId"]
            watched.add(mid)
            t = cm.touch_from_market(m)
            try:
                strike = float(m.get("strike")) if m.get("strike") is not None else None
            except (TypeError, ValueError):
                strike = None
            player = cm.parse_player(m.get("description", ""), m.get("strike"), cfg["mtype"])
            p_norm = cm.norm_name(player)
            fee = m.get("fee") or {}
            sh = sharp_map.get((cfg["bp_sport"], cfg["stat"], p_norm))
            p_sharp_k = None
            is_exact = False
            if sh and strike is not None:
                ln = sh["main_line"]
                is_exact = abs(strike - ln) < 0.1
                if abs(strike - ln) <= (5.1 if cfg["stat"] in ("points", "pra") else 2.1):
                    p_sharp_k = round(cm.reprice_prob(ln, sh["p_fair"], strike, cfg["stat"]), 5)
                elif is_exact:
                    p_sharp_k = sh["p_fair"]
            vol = int(m.get("volume") or 0)
            book_rows.append({
                "ts_utc": now.isoformat(),
                "poll_interval_sec": POLL_INTERVAL_SEC,
                "system": sysid, "league": cfg["league"], "mtype": cfg["mtype"], "stat": cfg["stat"],
                "market_id": mid, "event_id": m.get("eventId"),
                "player": player, "player_norm": p_norm, "strike": strike,
                "starts_ts": starts,
                "tipoff_utc": datetime.fromtimestamp(starts, timezone.utc).isoformat(),
                "mins_to_start": round(mins_to_start, 2),
                "volume": vol, "open_interest": int(m.get("openInterest") or 0),
                "voids": m.get("voids"),
                "fee_coefficient": fee.get("coefficient"),
                "fee_maker_credit": fee.get("makerCredit"),
                "fee_charged": fee.get("charged"),
                **t,
                "sharp_main_line": sh["main_line"] if sh else None,
                "sharp_p_main": sh["p_fair"] if sh else None,
                "sharp_p_strike": p_sharp_k,
                "sharp_n_books": sh["n_books"] if sh else 0,
                "is_exact_strike": is_exact,
                "injury_excluded": (p_norm in excl_players) if cfg["league"] == "NBA" else False,
            })

            # Trades: only when the market's volume rose since our last sighting
            prev = mkt_state.get(mid)
            if prev is not None and vol > prev["volume"]:
                try:
                    trades = fetch_market_trades(sess, mid)
                except Exception:
                    trades = []
                seen = prev["seen_trades"]
                for tr in trades:
                    tid = tr.get("tradeId")
                    if tid in seen:
                        continue
                    seen.add(tid)
                    oid = tr.get("outcomeId")
                    side = ("over" if oid == t["over_outcome_id"]
                            else "under" if oid == t["under_outcome_id"] else None)
                    try:
                        px = float(tr["price"])
                    except (TypeError, ValueError, KeyError):
                        continue
                    trade_rows.append({
                        "captured_at_utc": now.isoformat(),
                        "market_id": mid, "system": sysid,
                        "trade_id": tid, "outcome_id": oid, "side": side,
                        "price": px,
                        "implied_over_price": px if side == "over" else (round(1.0 - px, 4) if side == "under" else None),
                        "qty": tr.get("qty"),
                        "ts_ms": tr.get("ts"),
                        "ts_utc": datetime.fromtimestamp(tr["ts"] / 1000.0, timezone.utc).isoformat() if tr.get("ts") else None,
                    })
            if prev is None:
                mkt_state[mid] = {"volume": vol, "seen_trades": set(), "starts": starts}
            else:
                prev["volume"] = vol

    # Prune state for markets long past start
    for mid in [k for k, v in mkt_state.items() if v["starts"] < now_ts - 1800]:
        del mkt_state[mid]

    cm.append_jsonl(DATA_DIR / f"books_{dt_et}.jsonl", book_rows)
    cm.append_jsonl(DATA_DIR / f"trades_{dt_et}.jsonl", trade_rows)
    summary = {
        "status": "ok", "ts_utc": now.isoformat(), "dt_et": dt_et,
        "watched_markets": len(watched), "books_logged": len(book_rows),
        "rebounds_books": sum(1 for r in book_rows if r["system"] == "nba/props/rebounds"),
        "wide_5c_rebounds": sum(1 for r in book_rows
                                if r["system"] == "nba/props/rebounds" and (r.get("spread") or 0) >= 0.0499),
        "trades_logged": len(trade_rows),
        "sharp_players": len(sharp_map), "inj_excl_players": len(excl_players),
    }
    cm.append_jsonl(DATA_DIR / "poll_summaries.jsonl", [summary])
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()

    client = cm.make_client()
    sess = requests.Session()
    sess.headers["User-Agent"] = cm.USER_AGENT
    state: dict = {}
    if args.once:
        print(json.dumps(run_one_cycle(client, sess, state)), flush=True)
        return
    while True:
        t0 = time.time()
        try:
            s = run_one_cycle(client, sess, state)
            print(json.dumps(s), flush=True)
            if s.get("status") == "hard_stop":
                break
        except Exception as e:
            print(json.dumps({"status": "error", "ts_utc": datetime.now(timezone.utc).isoformat(),
                              "error": str(e)[:300]}), flush=True)
        time.sleep(max(5.0, POLL_INTERVAL_SEC - (time.time() - t0)))


if __name__ == "__main__":
    main()
