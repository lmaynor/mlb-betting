#!/usr/bin/env python3
"""Forward Capture Poller (Read-Only) through Dec 2, 2026 (hard stop 2026-12-03T08:00:00Z).

Captures synchronized pregame snapshots across in-scope Kalshi singles:
  - NBA: KXNBAREB (primary), KXNBAPTS, KXNBAAST, KXNBA3PT, KXNBABLK, KXNBASTL, KXNBAPRA
  - NHL: KXNHLSAVE
  - NFL: KXNFLRECYDS, KXNFLREC, KXNFLRSHYDS, KXNFLRSHATT, KXNFLPASSYDS, KXNFLPASSCOMP

Read-only public API only (https://api.elections.kalshi.com/trade-api/v2) with declared
Beezy Research User-Agent. No order endpoints, no auth credentials.
Note (N6): Unauthenticated wss://api.elections.kalshi.com/trade-api/ws/v2 returns HTTP 401
token_authentication_failure, so this poller uses a 90s REST poll + /markets/trades tape
and records poll_interval_sec=90.0 on every banked snapshot and fill grade.

Simultaneously banks live sharp sportsbook consensus (BettingPros /v3/offers zero-credit feed:
Novig, ProphetX, FanDuel, DraftKings, Caesars, etc.) and NBA official injury exclusions
(Questionable/Doubtful/Out/NOT_SUBMITTED per Amendment N3).
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from ev.bettingpros_live import fetch_bp_quotes
from mlb_core.odds.utils import american_to_implied_prob, devig_two_way
from modeling.build1.library_io import _gcs_bucket

sys.path.insert(0, "/home/hatch/workspace/beezy/kalshi-singles-study/scripts")
import retrospective_live_bbo as rlb

USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
API_BASE = "https://api.elections.kalshi.com/trade-api/v2"
ET = ZoneInfo("America/New_York")
HARD_STOP_UTC = datetime(2026, 12, 3, 8, 0, 0, tzinfo=timezone.utc)
POLL_INTERVAL_SEC = 90.0

DATA_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/data/forward_capture")
DATA_DIR.mkdir(parents=True, exist_ok=True)

SERIES_CONFIG = {
    "KXNBAREB": ("nba", "rebounds", "reb"),
    "KXNBAPTS": ("nba", "points", "pts"),
    "KXNBAAST": ("nba", "assists", "ast"),
    "KXNBA3PT": ("nba", "threes", "threes"),
    "KXNBABLK": ("nba", "blocks", "blk"),
    "KXNBASTL": ("nba", "steals", "stl"),
    "KXNBAPRA": ("nba", "points-assists-rebounds", "pra"),
    "KXNHLSAVE": ("nhl", "saves", "saves"),
    "KXNFLRECYDS": ("nfl", "rec_yds", "rec_yds"),
    "KXNFLREC": ("nfl", "receptions", "receptions"),
    "KXNFLRSHYDS": ("nfl", "rush_yds", "rush_yds"),
    "KXNFLRSHATT": ("nfl", "rush_attempts", "rush_att"),
    "KXNFLPASSYDS": ("nfl", "pass_yds", "pass_yds"),
    "KXNFLPASSCOMP": ("nfl", "pass_completions", "pass_cmp"),
}


class KalshiPublicPoller:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT})

    def get(self, path: str, params: dict | None = None) -> dict:
        delay = 1.5
        for attempt in range(5):
            r = self.s.get(f"{API_BASE}{path}", params=params, timeout=20)
            if r.status_code == 429 and attempt < 4:
                time.sleep(delay)
                delay *= 2
                continue
            r.raise_for_status()
            return r.json()
        return {}

    def list_open_markets(self, series: str) -> list[dict]:
        out, cursor = [], None
        for _ in range(5):
            p = {"series_ticker": series, "status": "open", "limit": 1000}
            if cursor:
                p["cursor"] = cursor
            d = self.get("/markets", params=p)
            batch = d.get("markets") or []
            out.extend(batch)
            cursor = d.get("cursor")
            if not cursor or not batch:
                break
        return out

    def get_orderbook(self, ticker: str, depth: int = 5) -> dict:
        return self.get(f"/markets/{ticker}/orderbook", params={"depth": depth})

    def get_recent_trades(self, min_ts: int, max_pages: int = 5) -> list[dict]:
        out, cursor = [], None
        for _ in range(max_pages):
            p = {"min_ts": min_ts, "limit": 1000}
            if cursor:
                p["cursor"] = cursor
            d = self.get("/markets/trades", params=p)
            batch = d.get("trades") or []
            out.extend(batch)
            cursor = d.get("cursor")
            if not cursor or not batch:
                break
        return out


def parse_tipoff_utc(mk: dict) -> datetime | None:
    """True tipoff/puckdrop: close_time - 48h (verified exact across NBA/NHL/NFL; never use occurrence_datetime)."""
    ct = mk.get("close_time")
    if ct:
        try:
            dt = datetime.fromisoformat(str(ct).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc) - timedelta(hours=48)
        except ValueError:
            pass
    exp = mk.get("expected_expiration_time")
    if exp:
        try:
            dt = datetime.fromisoformat(str(exp).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc) - timedelta(hours=3)
        except ValueError:
            pass
    return None


def _f(v):
    try:
        return float(v) if v is not None and v != "" else None
    except (TypeError, ValueError):
        return None


def parse_book(ob_payload: dict) -> dict:
    book = ob_payload.get("orderbook_fp") or ob_payload.get("orderbook") or {}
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
        "best_bid": best_bid,
        "best_ask": best_ask,
        "spread": spread,
        "bid_size_touch": bid_touch,
        "ask_size_touch": ask_touch,
        "bid_depth_3c": bid_3c,
        "ask_depth_3c": ask_3c,
        "two_sided": best_bid is not None and best_ask is not None and best_bid > 0.01 and best_ask < 0.99,
    }


def fetch_nba_injury_exclusions(dt_et: str) -> tuple[set[str], set[str], str | None]:
    """Return (excluded_players_norm, qd_teams, report_blob) from latest NBA official injury report in GCS."""
    try:
        b = _gcs_bucket()
        blobs = sorted(x.name for x in b.client.list_blobs(b, prefix=f"NBA/injuries/official/{dt_et}/"))
        if not blobs:
            return set(), set(), None
        latest = blobs[-1]
        df = pd.read_csv(io.BytesIO(b.blob(latest).download_as_bytes()))
        bad_status = {"Out", "Doubtful", "Questionable"}
        bad = df[df["status"].isin(bad_status)]
        excl_players = {rlb.norm_name(p) for p in bad["player"].dropna()}
        qd_teams = {str(t).strip().upper() for t in df[df["status"].isin({"Questionable", "Doubtful", "NOT_SUBMITTED"})]["team_code"].dropna()}
        return excl_players, qd_teams, latest
    except Exception:
        return set(), set(), None


def fetch_sharp_consensus_snapshot(dt_et: str) -> dict[tuple[str, str, str], dict]:
    """Fetch live BettingPros quotes and compute sharp consensus {(sport, stat, player_norm): {line, p_sharp, books, ts}}."""
    out: dict[tuple[str, str, str], dict] = {}
    ts_now = datetime.now(timezone.utc).isoformat()
    for sp, mkts in [("nba", ["reb", "pts", "ast", "threes", "blk", "stl", "pra"]), ("nhl", ["saves"]), ("nfl", ["rec_yds", "receptions", "rush_yds", "rush_att", "pass_yds", "pass_cmp"])]:
        try:
            qs = fetch_bp_quotes(sp, dt_et, markets=mkts, delay=0.15)
        except Exception:
            qs = []
        grouped: dict[tuple[str, str, float], list[tuple[str, float]]] = {}
        for q in qs:
            if q.over is None or q.under is None or q.alt:
                continue
            try:
                po = american_to_implied_prob(q.over)
                pu = american_to_implied_prob(q.under)
                fa, _ = devig_two_way(po, pu, method="shin")
                pn_clean = rlb.norm_name(q.player)
                grouped.setdefault((q.stat, pn_clean, float(q.point)), []).append((q.book, fa))
            except Exception:
                continue
        # Pick best consensus line per (stat, player_norm) with most books
        by_player: dict[tuple[str, str], list[tuple[float, list[tuple[str, float]]]]] = {}
        for (st, pn, ln), bk_list in grouped.items():
            by_player.setdefault((st, pn), []).append((ln, bk_list))
        for (st, pn), cands in by_player.items():
            ln, bk_list = max(cands, key=lambda x: len(x[1]))
            sharp_only = [p for bk, p in bk_list if bk in ("novig", "prophetx")]
            all_p = [p for _, p in bk_list]
            p_sharp = float(np.median(sharp_only)) if sharp_only else float(np.median(all_p))
            out[(sp, st, pn)] = {
                "sport": sp,
                "stat": st,
                "player_norm": pn,
                "main_line": ln,
                "p_sharp": round(p_sharp, 5),
                "n_sharp": len(sharp_only),
                "n_books": len(all_p),
                "ts_utc": ts_now,
            }
    return out


def append_jsonl(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")


def run_one_cycle(client: KalshiPublicPoller, state: dict) -> dict:
    now = datetime.now(timezone.utc)
    if now >= HARD_STOP_UTC:
        return {"status": "hard_stop", "ts_utc": now.isoformat()}
    dt_et = now.astimezone(ET).date().isoformat()

    # Refresh sharp sportsbook snapshot & injury exclusions every 4 minutes
    last_sharp = state.get("last_sharp_ts", 0.0)
    if time.time() - last_sharp >= 240.0 or "sharp_map" not in state:
        dt_dates = [dt_et]
        if now.astimezone(ET).hour < 4:
            dt_dates.append((now.astimezone(ET).date() - timedelta(days=1)).isoformat())
        merged_sharp = {}
        for d_s in reversed(dt_dates):
            merged_sharp.update(fetch_sharp_consensus_snapshot(d_s))
        state["sharp_map"] = merged_sharp
        excl_p, qd_t, inj_src = fetch_nba_injury_exclusions(dt_et)
        if not excl_p and len(dt_dates) > 1:
            excl_p, qd_t, inj_src = fetch_nba_injury_exclusions(dt_dates[1])
        state["excl_players"] = excl_p
        state["qd_teams"] = qd_t
        state["inj_src"] = inj_src
        state["last_sharp_ts"] = time.time()
        # Bank sharp snapshot for markout grading (+5m, +15m, +60m, close)
        if state["sharp_map"]:
            append_jsonl(DATA_DIR / f"sharp_{dt_et}.jsonl", list(state["sharp_map"].values()))

    sharp_map = state["sharp_map"]
    excl_players = state["excl_players"]
    qd_teams = state["qd_teams"]

    book_rows = []
    watched_tickers = set()

    for ser, (sp, stat, _bp_lab) in SERIES_CONFIG.items():
        try:
            mks = client.list_open_markets(ser)
        except Exception as e:
            print(f"[{now.isoformat()}] WARN list_open_markets {ser}: {e}", flush=True)
            continue

        # Select pregame markets in [T-4.5h, T-5m] (keep up to tip-5m for +5m/+15m markouts; quoter enforces T-4h..T-15m)
        in_win = []
        for m in mks:
            tip = parse_tipoff_utc(m)
            if tip is None:
                continue
            mins_to_tip = (tip - now).total_seconds() / 60.0
            if 5.0 <= mins_to_tip <= 270.0:
                in_win.append((m, tip, mins_to_tip))

        for m, tip, mins_to_tip in in_win:
            tk = m["ticker"]
            watched_tickers.add(tk)
            yb = _f(m.get("yes_bid_dollars"))
            ya = _f(m.get("yes_ask_dollars"))
            # Fetch full orderbook for KXNBAREB (all in-window), KXNHLSAVE, and wide/tight other series
            ob_parsed = None
            if ser in ("KXNBAREB", "KXNHLSAVE") or (yb is not None and ya is not None and (ya - yb) >= 0.045):
                try:
                    ob = client.get_orderbook(tk, depth=5)
                    ob_parsed = parse_book(ob)
                    time.sleep(0.05)
                except Exception:
                    ob_parsed = None

            if ob_parsed is None:
                ob_parsed = {
                    "best_bid": yb,
                    "best_ask": ya,
                    "spread": round(ya - yb, 4) if (yb is not None and ya is not None) else None,
                    "bid_size_touch": None,
                    "ask_size_touch": None,
                    "bid_depth_3c": None,
                    "ask_depth_3c": None,
                    "two_sided": yb is not None and ya is not None and yb > 0.01 and ya < 0.99,
                }

            title = str(m.get("title") or "")
            player_raw = title.split(":", 1)[0].strip() if ":" in title else ""
            p_norm = rlb.norm_name(player_raw)
            floor_strike = _f(m.get("floor_strike"))
            # Extract team code from ticker middle segment (<EVENT>-<TEAM><CODE>-<N>)
            parts = tk.split("-")
            team_code = parts[2][:3] if len(parts) >= 3 else ""

            sh_info = sharp_map.get((sp, stat, p_norm))
            p_sharp_k = None
            is_exact_strike = False
            if sh_info and floor_strike is not None:
                ln = sh_info["main_line"]
                is_exact_strike = abs(floor_strike - ln) < 0.1
                if stat in rlb.CONV_PARAMS and abs(floor_strike - ln) <= (5.1 if stat in ("points", "points-assists-rebounds") else 2.1):
                    p_sharp_k = round(rlb.reprice_prob(ln, sh_info["p_sharp"], floor_strike, stat), 5)
                elif is_exact_strike:
                    p_sharp_k = sh_info["p_sharp"]

            inj_excl = (p_norm in excl_players) or (team_code in qd_teams and sp == "nba")
            book_rows.append({
                "ts_utc": now.isoformat(),
                "poll_interval_sec": POLL_INTERVAL_SEC,
                "series": ser,
                "sport": sp,
                "stat": stat,
                "ticker": tk,
                "event_ticker": m.get("event_ticker"),
                "player": player_raw,
                "player_norm": p_norm,
                "team_code": team_code,
                "floor_strike": floor_strike,
                "tipoff_utc": tip.isoformat(),
                "mins_to_tip": round(mins_to_tip, 2),
                "volume": _f(m.get("volume_fp") or m.get("volume")),
                "open_interest": _f(m.get("open_interest_fp") or m.get("open_interest")),
                **ob_parsed,
                "sharp_main_line": sh_info["main_line"] if sh_info else None,
                "sharp_p_main": sh_info["p_sharp"] if sh_info else None,
                "sharp_p_strike": p_sharp_k,
                "sharp_n_books": sh_info["n_books"] if sh_info else 0,
                "is_exact_strike": is_exact_strike,
                "injury_excluded_own": p_norm in excl_players,
                "injury_excluded_team_qd": team_code in qd_teams and sp == "nba",
                "injury_excluded": inj_excl,
            })

    # Pull global recent trades since last poll and keep any matching our watched tickers (or in-scope prefixes)
    min_trade_ts = int(state.get("last_trade_ts", now.timestamp() - 120))
    trades_kept = []
    try:
        trades = client.get_recent_trades(min_ts=min_trade_ts, max_pages=6)
        prefixes = tuple(SERIES_CONFIG.keys())
        for tr in trades:
            tk = str(tr.get("ticker") or "")
            if tk in watched_tickers or tk.startswith(prefixes):
                trades_kept.append({
                    "captured_at_utc": now.isoformat(),
                    "trade_id": tr.get("trade_id"),
                    "ticker": tk,
                    "created_time": tr.get("created_time"),
                    "yes_price": _f(tr.get("yes_price_dollars")),
                    "no_price": _f(tr.get("no_price_dollars")),
                    "count": _f(tr.get("count_fp") or tr.get("count")),
                    "taker_side": tr.get("taker_side"),
                })
        state["last_trade_ts"] = int(now.timestamp()) - 5
    except Exception as e:
        print(f"[{now.isoformat()}] WARN trades: {e}", flush=True)

    append_jsonl(DATA_DIR / f"books_{dt_et}.jsonl", book_rows)
    append_jsonl(DATA_DIR / f"trades_{dt_et}.jsonl", trades_kept)
    summary = {
        "status": "ok",
        "ts_utc": now.isoformat(),
        "dt_et": dt_et,
        "watched_tickers": len(watched_tickers),
        "books_logged": len(book_rows),
        "kxnbareb_books": sum(1 for r in book_rows if r["series"] == "KXNBAREB"),
        "wide_5c_kxnbareb": sum(1 for r in book_rows if r["series"] == "KXNBAREB" and (r.get("spread") or 0) >= 0.0499),
        "trades_logged": len(trades_kept),
        "sharp_players": len(sharp_map),
        "inj_excl_players": len(excl_players),
    }
    append_jsonl(DATA_DIR / "poll_summaries.jsonl", [summary])
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="Run one capture cycle and exit")
    args = ap.parse_args()

    client = KalshiPublicPoller()
    state: dict = {}
    if args.once:
        s = run_one_cycle(client, state)
        print(json.dumps(s), flush=True)
        return

    while True:
        t0 = time.time()
        try:
            s = run_one_cycle(client, state)
            print(json.dumps(s), flush=True)
            if s.get("status") == "hard_stop":
                break
        except Exception as e:
            print(json.dumps({"status": "error", "ts_utc": datetime.now(timezone.utc).isoformat(), "error": str(e)}), flush=True)
        elapsed = time.time() - t0
        sleep_s = max(5.0, POLL_INTERVAL_SEC - elapsed)
        time.sleep(sleep_s)


if __name__ == "__main__":
    main()
