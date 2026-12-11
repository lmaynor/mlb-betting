#!/usr/bin/env python3
"""
live_executor.py -- Kalshi LIVE execution bridge for the live NFL sniper.

Tails the paper signal layer's signals.jsonl and, ONLY when armed (see below),
turns EVENT-class paper signals for the followed games into real taker orders
on Luc's own Kalshi account (moneyline singles, shard read per-market).

Owner authorization (Luc, Nov 29, 2026): live trade the afternoon
games, EVENT class only, protect profit. Funding updated by the owner
the same day: the full $300.3163 sits on shard 0 (singles); NELAC is
excluded because a manual position there is babysat separately.

ARMING -- all three must hold before a real order can leave this process:
  1. the flag file  live/LIVE_ENABLED  exists, AND
  2. the environment variable KALSHI_PROD_QUOTES_ARMED=1 is set (the repo
     client's own production gate; this process never sets it itself), AND
  3. no live/STOP file (STOP blocks new entries; exits still run).
With LIVE_ENABLED absent the executor runs in DRY-RUN: it parses signals,
applies every rule, tracks simulated positions and logs WOULD_BUY /
WOULD_SELL intents to live_trades.jsonl. No client is constructed and no
credential is touched in dry-run.

Signal semantics (from signal_runner.py): every signal is written as a
mirror PAIR of lines (same ts_utc) -- one per team ticker (BUY_YES on one,
BUY_NO on the other, same price). This executor trades ONE leg of the pair
(prefers the BUY_YES line) and treats the pair as a single view. SELL lines
exit the live position opened from the matching BUY pair.

Rules enforced in code (see CONFIG; RUL-20261129 numbers scaled to the
$300 pool now funded on shard 0):
  * $300 pool, $120 reserve unencumbered, $180 max concurrent open cost.
  * Tiered trade size incl. fee: $45 standard, $75 when the net edge
    (gross gap minus round-trip taker fees) is >= 6c. Per-game hard
    ceiling $105 (open cost + realized losses in that game). Profits are
    BANKED: realized gains never raise any cap.
  * Entry floor: gross gap must cover round-trip taker fees + 2.5c,
    computed on the model fair AND, when the signal carries one, on the
    anchored fair (pre_event_mid + state-only WP delta; Neon FLAG 2).
    An entry with no anchored fair is blocked in Q1 (the uncalibrated
    preview's weight is material early; see perturbation memo).
  * Entry price bounds 15c-88c; spread <= 3c at entry (live book read);
    entries are IOC limits capped at signal ask + 1c.
  * One live position per game, HARD. Max 4 round trips per game.
  * EVENT class only; backfill lines never trade; followed games only
    (WASARI / SEASF; NELAC excluded today, manual position babysat
    separately).
  * No entry in the final 5:00 of regulation (or OT, or when the game
    clock state is missing/stale): fail closed on entries, never on exits.
  * No stale signals: a BUY older than MAX_SIGNAL_AGE_S at processing time
    is skipped (protects restarts from acting on a dead price).
  * Fresh pairs only: the tail starts at end-of-file on first start and the
    byte offset is persisted, so a BUY is only ever seen when the paper
    layer opens it; a SELL for a game with no live position is ignored.
  * Live position stops (book polled ~3s while a position is open):
    120-second time stop (IOC at bid - 1c) and an adverse stop (bid at or
    below entry - 8c on 2 consecutive checks, IOC at bid - 2c). Paper
    SELL signals still mirror as the convergence exit.
  * Kills, marked to market while positions are open: session total P&L
    at/below the session floor flattens everything and halts the day
    (floor: -$60, ratcheting to $0 at +$45 realized and to 50% of peak
    realized at +$90 realized); per-game total P&L at/below -$36 flattens
    and bans that game.
  * Canary staging (ruling Stage B): the first live EVENT trade is
    3 contracts; full tiers unlock only after it closes and reconciles.

Keys: production Kalshi keys come from the environment
(KALSHI_PROD_KEY_ID + KALSHI_PROD_PRIVATE_KEY_PATH, the quoter pattern) or,
failing that, from GCP Secret Manager (kalshi-prod-api-key-id /
kalshi-prod-private-key) fetched in-memory. Key material is never logged,
printed, or written to any file.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# --------------------------------------------------------------------------
# CONFIG -- every risk number lives here so a ruling can change it in one
# place. Amounts in dollars. (Owner structure, Nov 29, 2026; a Neon
# risk-structure ruling may adjust these values.)
# --------------------------------------------------------------------------
CONFIG = {
    # Pool: $300.3163 funded on shard 0 (owner moved it all to singles,
    # Nov 29). Ruling fractions applied to the $300 pool
    # (RUL-20261129-live-sniper-first-live-session).
    "POOL_CAP_USD": 300.0,           # HARD bankroll for the session
    "RESERVE_USD": 120.0,            # HARD: stays unencumbered at all times
    "MAX_CONCURRENT_OPEN_USD": 120.0,  # HARD: total open entry cost at once (tightened by parent Nov 29 3:29 PM at owner's profit-protection direction: first live day, edge unproven at live fills)
    "PER_TRADE_STANDARD_USD": 45.0,  # HARD: single entry cost incl. fee
    "PER_TRADE_TIER2_USD": 45.0,     # HARD: when net edge >= TIER2_NET_EDGE_C (tier-2 size disabled for day 1 by parent Nov 29 3:29 PM; same as standard until live fills prove the edge)
    "TIER2_NET_EDGE_C": 6.0,         # net edge (gap - round-trip fees), cents
    "PER_GAME_CEILING_USD": 60.0,   # HARD: per-game open cost + game losses (tightened Nov 29 3:29 PM, see MAX_CONCURRENT note)
    "SESSION_KILL_USD": -40.0,       # total P&L (realized+unrealized) floor (tightened from -60 Nov 29 3:29 PM, see MAX_CONCURRENT note)
    "PER_GAME_KILL_USD": -36.0,      # per-game total P&L floor: flatten + ban
    "RATCHET_T1_USD": 45.0,          # realized >= this -> session floor $0
    "RATCHET_T2_USD": 90.0,          # realized >= this -> floor = 50% of peak
    "ENTRY_FLOOR_EXTRA_C": 2.5,      # entry needs gap >= round-trip fees + this
    "PRICE_MIN": 0.15,               # ruling price bounds for entries
    "PRICE_MAX": 0.88,
    "MAX_SPREAD_C": 3.0,             # entry spread cap (live book check)
    "IOC_CAP_C": 1.0,                # entry limit = signal ask + this, IOC
    "TIME_STOP_S": 120.0,            # flatten a live position after this long
    "ADVERSE_STOP_C": 8.0,           # bid <= entry - this, 2 checks -> flatten
    "MAX_ROUND_TRIPS_PER_GAME": 4,   # ruling entry-frequency cap
    "CANARY_CONTRACTS": 3,           # first live EVENT trade size (Stage B)
    "PROFITS_BANKED": True,          # realized profits never raise the caps
    "ENTRY_CUTOFF_SEC": 300.0,       # no entries inside final 5:00 of regulation
    "MAX_SIGNAL_AGE_S": 30.0,        # skip BUYs older than this when processed
    "STATE_FRESH_S": 150.0,          # scoreboard state older than this = no entry
    "FEE_MULTIPLIER": 1.0,           # KXNFLGAME taker fee multiplier (series read at startup in live mode if available)
    "EXCHANGE_INDEX_FALLBACK": 0,    # used only if a market read gives no shard
    # NELAC EXCLUDED today: a manual live position (63 LAC YES) is being
    # babysat separately; the executor must never touch that game.
    "FOLLOW_GAMES": ["WASARI", "SEASF"],
    "SIGNAL_CLASS": "EVENT",
}

LIVE_DIR = os.path.dirname(os.path.abspath(__file__))
SIGNALS_PATH = os.path.join(LIVE_DIR, "..", "signals.jsonl")
RUNNER_STATE_PATH = os.path.join(LIVE_DIR, "..", "runner_state.json")
DEFAULT_STATE_PATH = os.path.join(LIVE_DIR, "live_state.json")
DEFAULT_TRADES_PATH = os.path.join(LIVE_DIR, "live_trades.jsonl")
ENABLED_PATH = os.path.join(LIVE_DIR, "LIVE_ENABLED")
STOP_PATH = os.path.join(LIVE_DIR, "STOP")
REPO_PATH = "/home/hatch/workspace/mlb-betting-combined"
GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
GCP_PROJECT = "concrete-crow-445205-m4"
CT = ZoneInfo("America/Chicago")


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def iso_now() -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    return now.isoformat(), now.astimezone(CT).isoformat()


def taker_fee(price: float, contracts: float, multiplier: float = 1.0) -> float:
    """Kalshi taker fee, mirroring mlb.execution.kalshi.fees.taker_fee."""
    if contracts <= 0 or price <= 0.0 or price >= 1.0 or multiplier <= 0:
        return 0.0
    raw = multiplier * 0.07 * contracts * price * (1.0 - price)
    return round(math.ceil(raw / 0.0001 - 1e-9) * 0.0001, 4) + 0.0


def parse_ts(ts_utc: str) -> float:
    return datetime.fromisoformat(ts_utc.replace("Z", "+00:00")).timestamp()


def parse_clock_secs(clock) -> float | None:
    """Scoreboard clock 'M:SS' -> seconds remaining in the quarter."""
    try:
        m, s = str(clock).split(":")
        return int(m) * 60 + int(s)
    except Exception:
        return None


# --------------------------------------------------------------------------
# executor
# --------------------------------------------------------------------------
class Executor:
    def __init__(self, args):
        self.games = args.games
        self.state_path = args.state_file
        self.trades_path = args.trades_log
        self.include_backfill = args.include_backfill
        self.ignore_age = args.ignore_age
        self.no_clock_check = args.no_clock_check
        self.live = os.path.exists(ENABLED_PATH) and not args.force_dry
        self.client = None
        self.fee_multiplier = CONFIG["FEE_MULTIPLIER"]
        self.pending: dict[str, dict] = {}   # pair_key -> {"lines": [...], "first_seen": t}
        self._adverse_counts: dict[str, int] = {}  # game -> consecutive adverse checks
        self.state = self._load_state(args.from_start)
        if self.live:
            self._build_client()

    # ---- state ------------------------------------------------------------
    def _load_state(self, from_start: bool) -> dict:
        if os.path.exists(self.state_path) and not from_start:
            with open(self.state_path) as f:
                st = json.load(f)
            st.setdefault("positions", {})
            st.setdefault("processed", [])
            st.setdefault("realized_pnl", 0.0)
            st.setdefault("per_game_pnl", {})
            st.setdefault("halted", False)
            st.setdefault("round_trips", {})     # game -> closed round trips
            st.setdefault("banned_games", [])    # per-game kill: flattened+banned
            st.setdefault("canary_done", False)  # Stage B canary closed clean
            st.setdefault("peak_realized", 0.0)  # for the profit ratchet
            return st
        offset = 0 if from_start else (
            os.path.getsize(SIGNALS_PATH) if os.path.exists(SIGNALS_PATH) else 0)
        return {
            "signals_offset": offset,
            "processed": [],
            "positions": {},          # game -> position dict
            "realized_pnl": 0.0,
            "per_game_pnl": {},       # game -> realized pnl (signed)
            "halted": False,
            "round_trips": {},
            "banned_games": [],
            "canary_done": False,
            "peak_realized": 0.0,
            "first_start_utc": iso_now()[0],
        }

    def _save_state(self):
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.state, f)
        os.replace(tmp, self.state_path)

    # ---- logging ----------------------------------------------------------
    def log(self, kind: str, **fields):
        ts_utc, ts_ct = iso_now()
        rec = {"ts_utc": ts_utc, "ts_ct": ts_ct, "kind": kind,
               "mode": "LIVE" if self.live else "DRY"}
        rec.update(fields)
        with open(self.trades_path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)

    # ---- client (live only) ----------------------------------------------
    def _fetch_secret(self, name: str) -> bytes:
        r = subprocess.run([GCLOUD, "secrets", "versions", "access", "latest",
                            "--secret", name, "--project", GCP_PROJECT],
                           capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(f"secret fetch failed for {name}")
        return r.stdout

    def _build_client(self):
        if os.environ.get("KALSHI_PROD_QUOTES_ARMED") != "1":
            raise SystemExit(
                "LIVE_ENABLED is present but KALSHI_PROD_QUOTES_ARMED=1 is "
                "not set; refusing to construct a production client.")
        sys.path.insert(0, REPO_PATH)
        from mlb.execution.kalshi.client import KalshiClient, PROD_QUOTES_ENV
        key_id = os.environ.get("KALSHI_PROD_KEY_ID")
        pem = None
        pem_path = os.environ.get("KALSHI_PROD_PRIVATE_KEY_PATH")
        if key_id and pem_path:
            with open(pem_path, "rb") as f:
                pem = f.read()
        else:
            key_id = self._fetch_secret("kalshi-prod-api-key-id").decode().strip()
            pem = self._fetch_secret("kalshi-prod-private-key")
        if len(key_id) != 36:
            raise SystemExit(f"production key id length {len(key_id)} != 36; refusing")
        self.client = KalshiClient(PROD_QUOTES_ENV, key_id, pem)
        try:
            series = self.client.get_series("KXNFLGAME")
            mult = series.get("fee_multiplier")
            if mult:
                self.fee_multiplier = float(mult)
        except Exception as e:  # fee multiplier is an accounting refinement only
            self.log("WARN", msg=f"series fee_multiplier read failed: {e!r}")

    # ---- risk accounting ---------------------------------------------------
    def _open_cost(self) -> float:
        return sum(p["entry_cost"] for p in self.state["positions"].values())

    def _pool_headroom(self) -> float:
        realized = self.state["realized_pnl"]
        losses = max(0.0, -realized) if CONFIG["PROFITS_BANKED"] else -realized
        by_concurrent = CONFIG["MAX_CONCURRENT_OPEN_USD"] - self._open_cost()
        by_reserve = (CONFIG["POOL_CAP_USD"] - CONFIG["RESERVE_USD"]
                      - self._open_cost() - losses)
        return min(by_concurrent, by_reserve)

    def _game_headroom(self, game: str) -> float:
        open_cost = sum(p["entry_cost"] for p in self.state["positions"].values()
                        if p["game"] == game)
        gpnl = self.state["per_game_pnl"].get(game, 0.0)
        losses = max(0.0, -gpnl) if CONFIG["PROFITS_BANKED"] else -gpnl
        return CONFIG["PER_GAME_CEILING_USD"] - open_cost - losses

    def _size(self, game: str, price: float,
              tier_budget: float) -> tuple[int, float, float]:
        """(count, cost_incl_fee, allowed_budget) under all HARD caps."""
        allowed = min(tier_budget,
                      self._pool_headroom(), self._game_headroom(game))
        if allowed <= 0:
            return 0, 0.0, allowed
        count = int(allowed // price)
        while count > 0 and count * price + taker_fee(
                price, count, self.fee_multiplier) > allowed:
            count -= 1
        if count < 1:
            one = price + taker_fee(price, 1, self.fee_multiplier)
            if one <= allowed:
                count = 1
        if count < 1:
            return 0, 0.0, allowed
        cost = count * price + taker_fee(price, count, self.fee_multiplier)
        return count, round(cost, 4), allowed

    # ---- game clock ---------------------------------------------------------
    def _runner_games(self) -> dict:
        try:
            with open(RUNNER_STATE_PATH) as f:
                return json.load(f).get("games", {})
        except Exception:
            return {}

    def _entry_clock_block(self, game: str) -> str | None:
        """None if entries are allowed, else the block reason."""
        if self.no_clock_check:
            return None
        g = self._runner_games().get(game)
        if not g:
            return "no_runner_state_for_game"
        if g.get("final"):
            return "game_final"
        sb = g.get("sb") or {}
        if sb.get("state") != "in":
            return f"scoreboard_state={sb.get('state')}"
        if time.time() - float(sb.get("t", 0)) > CONFIG["STATE_FRESH_S"]:
            return "scoreboard_stale"
        qtr = sb.get("qtr")
        if qtr is None or int(qtr) >= 5:
            return "overtime_or_unknown_quarter"
        if int(qtr) == 4:
            secs = parse_clock_secs(sb.get("clock"))
            if secs is None:
                return "clock_unparseable"
            if secs <= CONFIG["ENTRY_CUTOFF_SEC"]:
                return f"late_game_cutoff ({secs:.0f}s left)"
        return None

    # ---- signal intake ------------------------------------------------------
    @staticmethod
    def _pair_key(line: dict) -> str:
        fam = "SELL" if line["action"] == "SELL" else "BUY"
        return f"{line['game']}|{line['ts_utc']}|{line['class']}|{fam}"

    def feed_line(self, line: dict):
        key = self._pair_key(line)
        if key in self.state["processed"]:
            return
        slot = self.pending.setdefault(key, {"lines": [], "first_seen": time.time()})
        if line not in slot["lines"]:
            slot["lines"].append(line)

    def flush_pending(self, force: bool = False):
        now = time.time()
        for key in list(self.pending):
            slot = self.pending[key]
            complete = len(slot["lines"]) >= 2
            if complete or force or now - slot["first_seen"] > 1.5:
                del self.pending[key]
                self.state["processed"].append(key)
                if len(self.state["processed"]) > 500:
                    self.state["processed"] = self.state["processed"][-500:]
                self._process_pair(key, slot["lines"])
                self._save_state()

    def _process_pair(self, key: str, lines: list[dict]):
        head = lines[0]
        game, cls = head["game"], head["class"]
        fam = "SELL" if head["action"] == "SELL" else "BUY"
        base = {"game": game, "signal_ts": head["ts_utc"], "pair_key": key}
        if game not in self.games:
            self.log("SKIP", reason="game_not_followed", **base)
            return
        if cls != CONFIG["SIGNAL_CLASS"]:
            self.log("SKIP", reason=f"class_{cls}", **base)
            return
        if head.get("backfill") and not self.include_backfill:
            self.log("SKIP", reason="backfill", **base)
            return
        if fam == "BUY":
            buy = next((l for l in lines if l["action"] == "BUY_YES"),
                       lines[0])
            self._handle_buy(buy, base)
        else:
            self._handle_sell(lines, base)

    # ---- buys ---------------------------------------------------------------
    def _game_quarter(self, game: str):
        g = self._runner_games().get(game) or {}
        sb = g.get("sb") or {}
        q = sb.get("qtr")
        return int(q) if q is not None else None

    def _handle_buy(self, line: dict, base: dict):
        game = line["game"]
        price = float(line["price"])
        ticker = line["market_ticker"]
        side = "YES" if line["action"] == "BUY_YES" else "NO"
        info = {**base, "ticker": ticker, "side": side, "price": price,
                "fair": line.get("fair"), "gap_c": line.get("gap_c"),
                "anchored_fair": line.get("anchored_fair"),
                "event": line.get("event"), "event_text": line.get("event_text")}
        if game in self.state["positions"]:
            self.log("SKIP", reason="live_position_already_open", **info)
            return
        if self.state["halted"]:
            self.log("SKIP", reason="session_kill_halted", **info)
            return
        if game in self.state["banned_games"]:
            self.log("SKIP", reason="game_killed_and_banned", **info)
            return
        if self.state["round_trips"].get(game, 0) \
                >= CONFIG["MAX_ROUND_TRIPS_PER_GAME"]:
            self.log("SKIP", reason="round_trip_cap_reached", **info)
            return
        if self.live and os.path.exists(STOP_PATH):
            self.log("SKIP", reason="stop_file_present", **info)
            return
        if not self.ignore_age:
            age = time.time() - parse_ts(line["ts_utc"])
            if age > CONFIG["MAX_SIGNAL_AGE_S"]:
                self.log("SKIP", reason=f"stale_signal ({age:.0f}s old)", **info)
                return
        block = self._entry_clock_block(game)
        if block:
            self.log("SKIP", reason=f"entry_blocked: {block}", **info)
            return
        # -- ruling price bounds -------------------------------------------
        if not (CONFIG["PRICE_MIN"] <= price <= CONFIG["PRICE_MAX"]):
            self.log("SKIP",
                     reason=f"price_out_of_bounds ({price:.2f} not in "
                            f"[{CONFIG['PRICE_MIN']:.2f}, "
                            f"{CONFIG['PRICE_MAX']:.2f}])", **info)
            return
        # -- entry floor: gap must cover round-trip fees + 2.5c ------------
        gap_c = line.get("gap_c")
        fair_side = line.get("fair")
        if gap_c is None or fair_side is None:
            self.log("SKIP", reason="signal_missing_gap_or_fair", **info)
            return
        gap_c = float(gap_c)
        fee_in = taker_fee(price, 1, self.fee_multiplier)
        fee_out = taker_fee(float(fair_side), 1, self.fee_multiplier)
        floor_c = (fee_in + fee_out) * 100.0 + CONFIG["ENTRY_FLOOR_EXTRA_C"]
        if gap_c < floor_c:
            self.log("SKIP",
                     reason=f"entry_floor_model (gap {gap_c:.2f}c < floor "
                            f"{floor_c:.2f}c = round-trip fees + "
                            f"{CONFIG['ENTRY_FLOOR_EXTRA_C']}c)", **info)
            return
        effective_gap_c = gap_c
        # -- anchored gate (Neon FLAG 2) ------------------------------------
        af_raw = line.get("anchored_fair")
        if af_raw is not None:
            af_side = float(af_raw) if side == "YES" else 1.0 - float(af_raw)
            anchored_gap_c = (af_side - price) * 100.0
            fee_out_a = taker_fee(af_side, 1, self.fee_multiplier)
            floor_a = (fee_in + fee_out_a) * 100.0 \
                + CONFIG["ENTRY_FLOOR_EXTRA_C"]
            info["anchored_gap_c"] = round(anchored_gap_c, 2)
            if anchored_gap_c < floor_a:
                self.log("SKIP",
                         reason=f"anchored_gate (anchored gap "
                                f"{anchored_gap_c:.2f}c < floor "
                                f"{floor_a:.2f}c)", **info)
                return
            effective_gap_c = min(gap_c, anchored_gap_c)
        else:
            # No anchored fair on the record: the uncalibrated preview
            # sets the model fair's level, and its weight is material
            # early (perturbation memo). Fail closed in Q1 and whenever
            # the quarter cannot be determined.
            qtr = self._game_quarter(game)
            if qtr is None or qtr == 1:
                self.log("SKIP",
                         reason=f"unanchored_entry_blocked (qtr={qtr})",
                         **info)
                return
            info["anchored_note"] = f"no anchored fair; allowed qtr={qtr}"
        # -- live spread check ----------------------------------------------
        if self.live:
            try:
                book = self.client.get_orderbook(ticker)
                b_ask = book.best_ask(side.lower())
                b_bid = book.best_bid(side.lower())
            except Exception as e:
                self.log("SKIP", reason=f"book_read_failed: {e!r}", **info)
                return
            if b_ask is None or b_bid is None \
                    or (b_ask - b_bid) * 100.0 > CONFIG["MAX_SPREAD_C"]:
                self.log("SKIP",
                         reason=f"spread_too_wide (bid {b_bid}, ask {b_ask})",
                         **info)
                return
        # -- sizing: canary first, then edge tiers ---------------------------
        net_edge_c = effective_gap_c - (fee_in + fee_out) * 100.0
        info["net_edge_c"] = round(net_edge_c, 2)
        canary = not self.state["canary_done"]
        info["canary"] = canary
        if canary:
            count = CONFIG["CANARY_CONTRACTS"]
            cost = round(count * price
                         + taker_fee(price, count, self.fee_multiplier), 4)
            allowed = min(self._pool_headroom(), self._game_headroom(game))
            if cost > allowed:
                self.log("SKIP",
                         reason=f"canary_exceeds_budget (cost ${cost:.2f} > "
                                f"allowed ${allowed:.2f})", **info)
                return
        else:
            tier = CONFIG["PER_TRADE_TIER2_USD"] \
                if net_edge_c >= CONFIG["TIER2_NET_EDGE_C"] \
                else CONFIG["PER_TRADE_STANDARD_USD"]
            info["tier_budget"] = tier
            count, cost, allowed = self._size(game, price, tier)
            if count < 1:
                self.log("SKIP",
                         reason=f"insufficient_budget (allowed ${allowed:.2f})",
                         **info)
                return
        self.log("INTENT_BUY", count=count, est_cost=cost, **info)
        if not self.live:
            fee = taker_fee(price, count, self.fee_multiplier)
            self.state["positions"][game] = {
                "game": game, "ticker": ticker, "side": side, "count": count,
                "entry_price": price, "entry_cost": round(cost, 4),
                "entry_fee": fee, "simulated": True,
                "signal_ts": line["ts_utc"], "entry_epoch": time.time(),
                "canary": canary,
            }
            self.log("WOULD_BUY", count=count, est_cost=cost,
                     assumed_fill_price=price, **info)
            return
        self._place_entry(line, info, count, cost)

    def _order_book_side_price(self, side: str, action: str, price: float):
        """Map a contract-side trade to Kalshi's YES-book (book_side, yes_price).
        action: 'buy' or 'sell' of the contract named by `side`."""
        if side == "YES":
            return ("bid", price) if action == "buy" else ("ask", price)
        # NO contract at price p == YES at 1-p, opposite book side
        return ("ask", round(1.0 - price, 4)) if action == "buy" \
            else ("bid", round(1.0 - price, 4))

    def _place_entry(self, line: dict, info: dict, count: int, est_cost: float):
        game, ticker, side = line["game"], line["market_ticker"], info["side"]
        # IOC limit capped at signal ask + IOC_CAP_C (ruling): never a
        # resting buy; if the book ran away, the order dies unfilled.
        price = min(0.99, round(float(line["price"])
                                + CONFIG["IOC_CAP_C"] / 100.0, 4))
        book_side, yes_price = self._order_book_side_price(side, "buy", price)
        try:
            market = self.client.get_market(ticker)
            shard = int(market.get("exchange_index",
                                   CONFIG["EXCHANGE_INDEX_FALLBACK"]))
        except Exception as e:
            self.log("ERROR", stage="get_market", error=repr(e), **info)
            return
        coid = f"snp-{game}-{int(time.time() * 1000)}-B"
        try:
            resp = self.client.create_order(
                ticker=ticker, client_order_id=coid, book_side=book_side,
                count=float(count), price=yes_price,
                time_in_force="immediate_or_cancel", exchange_index=shard)
        except Exception as e:
            self.log("ERROR", stage="create_order", error=repr(e), **info)
            return
        self.log("ORDER_RESPONSE", stage="entry", client_order_id=coid,
                 response=resp, **info)
        filled, avg_px, order_id = self._confirm_fills(resp, ticker, side)
        if filled <= 0:
            self.log("NO_FILL", stage="entry", client_order_id=coid, **info)
            return
        fee = taker_fee(avg_px, filled, self.fee_multiplier)
        cost = round(filled * avg_px + fee, 4)
        self.state["positions"][game] = {
            "game": game, "ticker": ticker, "side": side, "count": filled,
            "entry_price": avg_px, "entry_cost": cost, "entry_fee": fee,
            "order_id": order_id, "client_order_id": coid,
            "signal_ts": line["ts_utc"], "simulated": False,
            "entry_epoch": time.time(), "canary": bool(info.get("canary")),
        }
        self.log("POSITION_OPEN", count=filled, entry_price=avg_px, cost=cost,
                 order_id=order_id, **info)

    def _confirm_fills(self, resp: dict, ticker: str, side: str):
        """Read-after-write lag is ~1s on Kalshi: wait, then read fills."""
        order = resp.get("order") if isinstance(resp.get("order"), dict) else resp
        order_id = order.get("order_id") or resp.get("order_id")
        time.sleep(1.3)
        fills = []
        try:
            fills = self.client.get_fills(ticker=ticker, order_id=order_id) \
                if order_id else self.client.get_fills(ticker=ticker)
        except Exception as e:
            self.log("ERROR", stage="get_fills", error=repr(e), ticker=ticker)
        filled, px_sum = 0.0, 0.0
        for fl in fills:
            n = float(fl.get("count_fp") or fl.get("count") or 0)
            if n <= 0:
                continue
            px = None
            if side == "YES":
                px = fl.get("yes_price_dollars") or fl.get("yes_price")
            else:
                px = fl.get("no_price_dollars") or fl.get("no_price")
            px = float(px) if px is not None else None
            if px is None:
                continue
            filled += n
            px_sum += n * px
        if filled > 0:
            self.log("FILL", ticker=ticker, filled=filled,
                     avg_price=round(px_sum / filled, 4), order_id=order_id)
            return int(filled), round(px_sum / filled, 4), order_id
        return 0, 0.0, order_id

    # ---- sells ----------------------------------------------------------------
    def _handle_sell(self, lines: list[dict], base: dict):
        game = lines[0]["game"]
        pos = self.state["positions"].get(game)
        if pos is None:
            self.log("SKIP", reason="sell_without_live_position",
                     game=game, signal_ts=base["signal_ts"])
            return
        line = next((l for l in lines
                     if l["market_ticker"] == pos["ticker"]), lines[0])
        price = float(line["price"])
        info = {**base, "ticker": pos["ticker"], "side": pos["side"],
                "price": price, "exit_reason": line.get("exit_reason"),
                "paper_pnl_c": line.get("pnl_c")}
        self.log("INTENT_SELL", count=pos["count"],
                 entry_price=pos["entry_price"], **info)
        if not self.live:
            proceeds = pos["count"] * price
            fee = taker_fee(price, pos["count"], self.fee_multiplier)
            pnl = round(proceeds - fee - pos["entry_cost"], 4)
            self._close_position(game, pnl, exit_price=price)
            self.log("WOULD_SELL", count=pos["count"], assumed_fill_price=price,
                     realized_pnl=pnl, **info)
            return
        self._place_exit(pos, price, info)

    def _place_exit(self, pos: dict, price: float, info: dict,
                    limit_price: float | None = None):
        game, ticker, side = pos["game"], pos["ticker"], pos["side"]
        sell_at = limit_price if limit_price is not None else price
        book_side, yes_price = self._order_book_side_price(
            side, "sell", sell_at)
        try:
            market = self.client.get_market(ticker)
            shard = int(market.get("exchange_index",
                                   CONFIG["EXCHANGE_INDEX_FALLBACK"]))
        except Exception as e:
            self.log("ERROR", stage="get_market_exit", error=repr(e), **info)
            return
        coid = f"snp-{game}-{int(time.time() * 1000)}-S"
        try:
            resp = self.client.create_order(
                ticker=ticker, client_order_id=coid, book_side=book_side,
                count=float(pos["count"]), price=yes_price,
                time_in_force="immediate_or_cancel", exchange_index=shard)
        except Exception as e:
            self.log("ERROR", stage="create_order_exit", error=repr(e), **info)
            return
        self.log("ORDER_RESPONSE", stage="exit", client_order_id=coid,
                 response=resp, **info)
        filled, avg_px, order_id = self._confirm_fills(resp, ticker, side)
        if filled <= 0:
            self.log("EXIT_UNFILLED", client_order_id=coid,
                     msg="position left open; settlement reconcile is the backstop",
                     **info)
            return
        exit_px = avg_px if avg_px > 0 else price
        fee = taker_fee(exit_px, filled, self.fee_multiplier)
        proceeds = filled * exit_px
        alloc_cost = pos["entry_cost"] * (filled / pos["count"])
        pnl = round(proceeds - fee - alloc_cost, 4)
        if filled >= pos["count"]:
            self._close_position(game, pnl, exit_price=exit_px)
        else:
            pos["count"] -= filled
            pos["entry_cost"] = round(pos["entry_cost"] - alloc_cost, 4)
            self.state["realized_pnl"] = round(
                self.state["realized_pnl"] + pnl, 4)
            self.state["per_game_pnl"][game] = round(
                self.state["per_game_pnl"].get(game, 0.0) + pnl, 4)
            self.log("POSITION_REDUCED", remaining=pos["count"],
                     realized_pnl=pnl, **info)
        self.log("EXIT_FILL", filled=filled, exit_price=exit_px,
                 realized_pnl=pnl, order_id=order_id, **info)
        self._check_kill()

    def _close_position(self, game: str, pnl: float, exit_price: float):
        pos = self.state["positions"].pop(game, None)
        self.state["realized_pnl"] = round(self.state["realized_pnl"] + pnl, 4)
        self.state["per_game_pnl"][game] = round(
            self.state["per_game_pnl"].get(game, 0.0) + pnl, 4)
        self.state["round_trips"][game] = \
            self.state["round_trips"].get(game, 0) + 1
        self.state["peak_realized"] = max(self.state["peak_realized"],
                                          self.state["realized_pnl"])
        self.log("POSITION_CLOSED", game=game, realized_pnl=pnl,
                 exit_price=exit_price,
                 session_realized=self.state["realized_pnl"])
        if pos is not None and pos.get("canary") \
                and not self.state["canary_done"]:
            # Stage B: the canary closed and its P&L reconciled into the
            # session ledger above; full tiers unlock from here.
            self.state["canary_done"] = True
            self.log("CANARY_COMPLETE",
                     msg="first live EVENT trade closed and reconciled; "
                         "full sizing tiers unlocked", game=game)
        self._check_kill()

    def _session_floor(self) -> float:
        """Ratcheting session stop (ruling Q4): -$60 base; at +$45
        realized the floor rises to breakeven; at +$90 realized it
        trails at 50% of peak realized."""
        realized = self.state["realized_pnl"]
        if realized >= CONFIG["RATCHET_T2_USD"]:
            return 0.5 * max(self.state["peak_realized"], realized)
        if realized >= CONFIG["RATCHET_T1_USD"]:
            return 0.0
        return CONFIG["SESSION_KILL_USD"]

    def _check_kill(self):
        floor = self._session_floor()
        if not self.state["halted"] \
                and self.state["realized_pnl"] <= floor:
            self.state["halted"] = True
            self.log("SESSION_KILL",
                     msg=f"realized P&L {self.state['realized_pnl']:.2f} <= "
                         f"session floor {floor:.2f}; entries halted")

    # ---- live position monitor: stops + mark-to-market kills ------------------
    def _held_bid(self, pos: dict):
        """Current best bid for the held contract side, or None."""
        try:
            book = self.client.get_orderbook(pos["ticker"])
        except Exception as e:
            self.log("ERROR", stage="monitor_book", error=repr(e),
                     game=pos["game"], ticker=pos["ticker"])
            return None
        return book.best_bid(pos["side"].lower())

    def _stop_exit(self, pos: dict, bid: float, offset_c: float, reason: str):
        limit = max(0.01, round(bid - offset_c / 100.0, 4))
        info = {"game": pos["game"], "ticker": pos["ticker"],
                "side": pos["side"], "price": bid, "exit_reason": reason,
                "signal_ts": pos.get("signal_ts")}
        self.log("STOP_EXIT", count=pos["count"], bid=bid, limit=limit,
                 entry_price=pos["entry_price"], **info)
        self._place_exit(pos, bid, info, limit_price=limit)

    def _monitor_positions(self):
        """Runs only in live mode while positions are open (~3s cadence
        from the main loop). Marks every position to its current bid,
        enforces the session/per-game kills by flattening, then the
        120s time stop and the -8c adverse stop."""
        if not self.live or not self.state["positions"]:
            return
        marks = {}   # game -> (bid, unrealized)
        for game, pos in list(self.state["positions"].items()):
            bid = self._held_bid(pos)
            if bid is None:
                continue
            unreal = round(pos["count"] * (bid - pos["entry_price"])
                           - taker_fee(bid, pos["count"],
                                       self.fee_multiplier), 4)
            marks[game] = (bid, unreal)
        if not marks:
            return
        # session kill on total P&L vs the ratcheting floor
        total = self.state["realized_pnl"] + sum(u for _, u in marks.values())
        floor = self._session_floor()
        if total <= floor:
            self.state["halted"] = True
            self.log("SESSION_KILL_MTM",
                     msg=f"total P&L {total:.2f} <= session floor "
                         f"{floor:.2f}; flattening all, day over")
            for game, pos in list(self.state["positions"].items()):
                if game in marks:
                    self._stop_exit(pos, marks[game][0], 1.0,
                                    "session_kill_flatten")
            return
        # per-game kill: flatten + ban
        for game, (bid, unreal) in marks.items():
            game_total = self.state["per_game_pnl"].get(game, 0.0) + unreal
            if game_total <= CONFIG["PER_GAME_KILL_USD"]:
                if game not in self.state["banned_games"]:
                    self.state["banned_games"].append(game)
                self.log("GAME_KILL_MTM",
                         msg=f"{game} total P&L {game_total:.2f} <= "
                             f"{CONFIG['PER_GAME_KILL_USD']:.0f}; "
                             f"flattening and banning the game", game=game)
                self._stop_exit(self.state["positions"][game], bid, 1.0,
                                "per_game_kill_flatten")
        # stops on whatever is still open
        now = time.time()
        for game, pos in list(self.state["positions"].items()):
            if game not in marks or game not in self.state["positions"]:
                continue
            bid, _ = marks[game]
            entry_epoch = pos.get("entry_epoch") or now
            if now - entry_epoch > CONFIG["TIME_STOP_S"]:
                self._stop_exit(pos, bid, 1.0, "time_stop_120s")
                continue
            adverse = bid <= pos["entry_price"] \
                - CONFIG["ADVERSE_STOP_C"] / 100.0
            self._adverse_counts[game] = \
                self._adverse_counts.get(game, 0) + 1 if adverse else 0
            if self._adverse_counts[game] >= 2:
                self._adverse_counts[game] = 0
                self._stop_exit(pos, bid, 2.0, "adverse_stop_-8c")

    # ---- settlement reconcile (live backstop) ---------------------------------
    def reconcile(self):
        if not self.live or not self.state["positions"]:
            return
        games = self._runner_games()
        for game, pos in list(self.state["positions"].items()):
            g = games.get(game) or {}
            sb = g.get("sb") or {}
            if not (g.get("final") or sb.get("state") == "post"):
                continue
            try:
                venue_pos = [p for p in self.client.market_positions()
                             if p.get("ticker") == pos["ticker"]
                             and abs(float(p.get("position_fp") or 0)) > 0]
            except Exception as e:
                self.log("ERROR", stage="reconcile_positions", error=repr(e),
                         game=game)
                continue
            if venue_pos:
                continue  # not settled at the venue yet
            tickers = g.get("tickers", {}).get(pos["ticker"], {})
            is_home = tickers.get("is_home")
            hs, as_ = sb.get("hs"), sb.get("as")
            if is_home is None or hs is None or as_ is None:
                self.log("ERROR", stage="reconcile_winner_unknown", game=game)
                continue
            home_won = int(hs) > int(as_)
            # YES on the home ticker wins iff home won; YES on the away
            # ticker wins iff away won; NO flips the side's outcome.
            won = (home_won == (pos["side"] == "YES")) if is_home \
                else (home_won != (pos["side"] == "YES"))
            proceeds = pos["count"] * (1.0 if won else 0.0)
            pnl = round(proceeds - pos["entry_cost"], 4)
            self._close_position(game, pnl, exit_price=1.0 if won else 0.0)
            self.log("RECONCILE_SETTLED", game=game, won=won,
                     realized_pnl=pnl)

    # ---- main loop --------------------------------------------------------------
    def run(self, once: bool = False):
        self.log("STARTUP", config=CONFIG, games=self.games,
                 live_enabled_file=os.path.exists(ENABLED_PATH),
                 stop_file=os.path.exists(STOP_PATH),
                 resumed_offset=self.state["signals_offset"],
                 open_positions=list(self.state["positions"].keys()),
                 session_realized=self.state["realized_pnl"])
        last_reconcile = 0.0
        last_monitor = 0.0
        while True:
            try:
                size = os.path.getsize(SIGNALS_PATH)
            except OSError:
                size = 0
            offset = self.state["signals_offset"]
            if size < offset:  # file rotated/truncated
                offset = 0
            if size > offset:
                with open(SIGNALS_PATH) as f:
                    f.seek(offset)
                    chunk = f.read()
                    self.state["signals_offset"] = f.tell()
                for raw in chunk.splitlines():
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        self.feed_line(json.loads(raw))
                    except Exception as e:
                        self.log("ERROR", stage="parse_line", error=repr(e))
                self._save_state()
            self.flush_pending()
            if time.time() - last_monitor > 3:
                last_monitor = time.time()
                self._monitor_positions()
            if time.time() - last_reconcile > 30:
                last_reconcile = time.time()
                self.reconcile()
            if once:
                self.flush_pending(force=True)
                break
            time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--games", nargs="+", default=CONFIG["FOLLOW_GAMES"])
    ap.add_argument("--state-file", default=DEFAULT_STATE_PATH)
    ap.add_argument("--trades-log", default=DEFAULT_TRADES_PATH)
    ap.add_argument("--from-start", action="store_true",
                    help="start the tail at byte 0 (parse tests)")
    ap.add_argument("--include-backfill", action="store_true",
                    help="process backfill=true lines (parse tests only)")
    ap.add_argument("--ignore-age", action="store_true",
                    help="skip the stale-signal check (parse tests)")
    ap.add_argument("--no-clock-check", action="store_true",
                    help="skip the game-clock entry block (parse tests: "
                         "historical clock state is not recoverable)")
    ap.add_argument("--force-dry", action="store_true",
                    help="never trade even if LIVE_ENABLED exists")
    ap.add_argument("--once", action="store_true",
                    help="process available lines and exit")
    args = ap.parse_args()
    Executor(args).run(once=args.once)


if __name__ == "__main__":
    main()
