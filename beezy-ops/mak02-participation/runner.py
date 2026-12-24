"""
mak02-participation/runner.py -- live runner for the frozen mak02_nearfair_participation_v1 Engine.

Arranges `sys.path` itself (this package dir for flat modules, repo root for `mlb.*`),
verifies the frozen manifest before startup, loads Kalshi credentials in memory only,
runs `KalshiRFQStream` in a daemon thread feeding a queue, and invokes every Engine
method on the main thread only.

Without `--arm`, the runner operates in observation mode: the Engine is constructed
unarmed, decisions are journaled, and the venue transport is never called (for
`--env production` without `--arm`, `RFQReadOnlyClient` is used so no write method
even exists on the client).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import queue
import signal
import sys
import threading
import time
import urllib.request
from typing import Callable

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                         # noqa: E402
import manifest                                                  # noqa: E402
from consensus_tape import DEFAULT_TAPE_PATH, TapeConsensus      # noqa: E402
from engine import ENABLE_ENV_FLAG, Engine                       # noqa: E402
from journal import (                                            # noqa: E402
    Journal, Q_ACCEPTED, Q_ACKED, Q_CANCELLED, Q_CANCEL_PENDING,
    Q_CONFIRMED, Q_DECLINED, Q_EXECUTED, Q_EXPIRED, Q_SEND_UNCERTAIN,
    Q_SENT, QUOTE_RESERVED_STATES,
)
from kalshi_transport import KalshiRFQTransport                  # noqa: E402
from mlb.execution.kalshi.client import (                        # noqa: E402
    KalshiAPIError, PROD_QUOTES_ARM_ENV, PROD_QUOTES_ENV,
    PROD_READONLY_ENV, load_private_key,
)
from mlb.execution.kalshi.espn_tipoff import EspnGameStatePoller  # noqa: E402
from mlb.execution.kalshi.rfq_client import (                    # noqa: E402
    KalshiRFQStream, RFQClient, RFQProdQuoteClient, RFQReadOnlyClient,
)
from risk import RiskConfig                                      # noqa: E402
from secrets_loader import load_kalshi_credentials               # noqa: E402

DEFAULT_JOURNAL_PATH = os.path.expanduser("~/workspace/beezy/mak02-participation/journal.sqlite3")
TAPE_POLL_INTERVAL_S = 0.25
ESPN_POLL_INTERVAL_S = 15.0
ENGINE_TICK_INTERVAL_S = 0.10
FAIR_SWEEP_INTERVAL_S = 0.25
REST_RECONCILE_INTERVAL_S = 5.0
COUNTER_LOG_INTERVAL_S = 60.0
ESPN_HEADERS = {
    "User-Agent": "Beezy Research (beezy.fyi)",
    "Accept": "application/json",
}
ESPN_TIMEOUT_S = 15.0


def fetch_espn_json(url: str) -> dict:
    """Fetch ESPN scoreboard JSON using a UA without an email address (ESPN 403s email UAs)."""
    req = urllib.request.Request(url, headers=ESPN_HEADERS)
    with urllib.request.urlopen(req, timeout=ESPN_TIMEOUT_S) as resp:
        return json.loads(resp.read().decode("utf-8"))

_RESTING_STATES = (Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)
_RESOLVABLE_STATES = QUOTE_RESERVED_STATES + (Q_EXECUTED, Q_CANCELLED, Q_EXPIRED, Q_DECLINED)
_FEE_KEYS = ("fee_actual", "fee_dollars", "fee_cost", "fee")
_QTY_KEYS = (
    "contracts_accepted_fp", "executed_contracts_fp",
    "contracts_fp", "contracts", "count_fp", "count",
)
_RFQ_CACHE_LIMIT = 4096


class RateLimitStop(RuntimeError):
    """Raised on any Kalshi HTTP 429; the runner hard-stops without retrying."""


class JsonLineLogger:
    """Append JSON lines to stdout and an optional log file (never logs credentials)."""

    def __init__(self, log_path: str | None = None, stream=None):
        self._stream = sys.stdout if stream is None else stream
        self._fh = None
        if log_path:
            os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
            self._fh = open(log_path, "a", encoding="utf-8")

    def log(self, level: str, event: str, **fields) -> None:
        rec = {
            "ts": round(time.time(), 4),
            "level": level,
            "event": event,
        }
        rec.update(fields)
        line = json.dumps(rec, sort_keys=True, default=str)
        self._stream.write(line + "\n")
        self._stream.flush()
        if self._fh is not None:
            self._fh.write(line + "\n")
            self._fh.flush()

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None


def _float_or_none(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_default(value, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def bb_event_to_game_key(bb_event: str) -> str | None:
    """Convert BestBook event id `'nba:2026-12-23-CHI-MIA'` to `'nba:2026-12-23:CHI@MIA'`."""
    if not bb_event or ":" not in bb_event:
        return None
    sport, rest = bb_event.split(":", 1)
    parts = rest.split("-")
    if len(parts) != 5:
        return None
    yyyy, mm, dd, away, home = parts
    if not (len(yyyy) == 4 and len(mm) == 2 and len(dd) == 2 and away and home):
        return None
    return f"{sport.lower()}:{yyyy}-{mm}-{dd}:{away.upper()}@{home.upper()}"


def map_espn_status(raw_state: str | None) -> str:
    """Map ESPN scoreboard `status.type.state` to the frozen candidate's status string."""
    s = str(raw_state or "").strip().lower()
    if s == "pre":
        return "pregame"
    return s or "unknown"


def parse_rfq_msg(msg: dict) -> dict | None:
    """Parse a Kalshi `rfq_created` WS message / REST RFQ object."""
    if not isinstance(msg, dict):
        return None
    rfq_id = str(msg.get("id") or msg.get("rfq_id") or "").strip()
    if not rfq_id:
        return None
    raw_legs = msg.get("mve_selected_legs") or msg.get("legs") or []
    legs: list[dict] = []
    for item in raw_legs:
        if not isinstance(item, dict):
            continue
        legs.append({
            "event_ticker": str(item.get("event_ticker") or ""),
            "market_ticker": str(item.get("market_ticker") or item.get("ticker") or ""),
            "side": str(item.get("side") or "").lower(),
        })
    contracts = _float_or_none(msg.get("contracts_fp", msg.get("contracts")))
    target_cost = _float_or_none(msg.get("target_cost_dollars"))
    allowed_leg_misses = _int_default(msg.get("allowed_leg_misses"), 0)
    return {
        "rfq_id": rfq_id,
        "market_ticker": str(msg.get("market_ticker") or ""),
        "legs": legs,
        "contracts": contracts,
        "target_cost_dollars": target_cost,
        "allowed_leg_misses": allowed_leg_misses,
    }


def extract_execution_fields(
    msg: dict,
    quote_row: dict,
    accepted_side_hint: str | None = None,
) -> tuple[str, str, float, float, float | None]:
    """Extract `(venue_execution_id, side, price, quantity, fee_actual)` from `quote_executed`.

    `fee_actual` is taken ONLY from an explicit fee field present in `msg`; if absent,
    returns `None` (never invented or estimated — the frozen Engine treats an unreported
    fee as a kill condition by design).
    """
    venue_execution_id = str(
        msg.get("order_id") or msg.get("execution_id") or msg.get("trade_id") or ""
    )
    side = str(
        msg.get("accepted_side") or msg.get("side") or accepted_side_hint or quote_row.get("side") or ""
    ).lower()

    price: float | None = None
    if side == "no":
        price = _float_or_none(msg.get("no_bid_dollars"))
    elif side == "yes":
        price = _float_or_none(msg.get("yes_bid_dollars"))
    if price is None:
        price = _float_or_none(msg.get("price_dollars"))
    if price is None:
        price = _float_or_none(msg.get("price"))
    if price is None:
        price = float(quote_row["price"])

    quantity: float | None = None
    for key in _QTY_KEYS:
        if key in msg and msg.get(key) is not None:
            quantity = _float_or_none(msg.get(key))
            if quantity is not None:
                break
    if quantity is None:
        quantity = float(quote_row["quantity"])

    fee_actual: float | None = None
    for key in _FEE_KEYS:
        if key in msg and msg.get(key) is not None:
            fee_actual = _float_or_none(msg.get(key))
            break

    return venue_execution_id, side, price, quantity, fee_actual


class ParticipationRunner:
    """Testable event-handling core for the frozen mak02_nearfair_participation_v1 Engine."""

    def __init__(
        self,
        *,
        engine: Engine,
        journal: Journal,
        tape: TapeConsensus,
        espn_state: Callable[[], object],
        client=None,
        transport: KalshiRFQTransport | None = None,
        rfq_cache: dict[str, dict] | None = None,
        cfg: cand.CandidateConfig | None = None,
        log_fn: Callable[..., None] | None = None,
        clock: Callable[[], float] = time.time,
    ):
        self.engine = engine
        self.journal = journal
        self.tape = tape
        self._espn_state = espn_state
        self.client = client
        self.transport = transport
        self.rfq_cache: dict[str, dict] = {} if rfq_cache is None else rfq_cache
        self.cfg = cfg or engine.cfg
        self._log = log_fn if log_fn is not None else (lambda *a, **kw: None)
        self._clock = clock

        # In-memory hot caches for the 3 s confirm window (no disk I/O on quote_accepted).
        self._rfq_leg_specs: dict[str, list[tuple[str, str, str]]] = {}
        self._accepted_side: dict[str, str] = {}
        self._last_fair_pushed: dict[str, float] = {}

        self.counters: dict[str, int] = {
            "rfqs_seen": 0,
            "skipped_non_nba": 0,
            "skipped_unmapped": 0,
            "skipped_no_espn": 0,
            "skipped_stale": 0,
            "quotes_sent": 0,
            "executions": 0,
        }

    def _check_429(self) -> None:
        if self.transport is not None and self.transport.last_429 is not None:
            exc = self.transport.last_429
            self._log("error", "kalshi_429", error_type=type(exc).__name__, detail=str(exc)[:200])
            raise RateLimitStop(f"Kalshi HTTP 429 hard stop: {exc}")

    def _cache_rfq(self, parsed: dict) -> None:
        rfq_id = parsed["rfq_id"]
        if len(self.rfq_cache) >= _RFQ_CACHE_LIMIT and rfq_id not in self.rfq_cache:
            oldest = next(iter(self.rfq_cache))
            self.rfq_cache.pop(oldest, None)
            self._rfq_leg_specs.pop(oldest, None)
        self.rfq_cache[rfq_id] = parsed

    def _resolve_quote_by_venue_id(self, venue_quote_id: str) -> dict | None:
        if not venue_quote_id:
            return None
        for q in self.journal.quotes_in(_RESOLVABLE_STATES):
            if q.get("venue_quote_id") == venue_quote_id:
                return q
        return None

    def _leg_specs_for_rfq(self, rfq_id: str) -> list[tuple[str, str, str]]:
        specs = self._rfq_leg_specs.get(rfq_id)
        if specs is not None:
            return specs
        dec = self.journal.decision_for_rfq(rfq_id)
        if dec and dec.get("legs"):
            specs = [
                (str(l.get("ticker") or ""), str(l.get("side") or "").lower(), str(l.get("game_key") or ""))
                for l in dec["legs"]
            ]
            self._rfq_leg_specs[rfq_id] = specs
            return specs
        return []

    def _basket_state_for_rfq(self, rfq_id: str, now: float) -> tuple[float | None, bool, bool]:
        specs = self._leg_specs_for_rfq(rfq_id)
        if not specs:
            return None, False, False
        snap = self._espn_state()
        stubs: list[cand.LegInput] = []
        inputs_fresh = True
        game_ok = snap is not None
        for ticker, side, game_key in specs:
            tape_res = self.tape.leg(ticker)
            if tape_res is None:
                return None, False, False
            p_cons_yes, source_ts, _bb_event = tape_res
            if now - source_ts > self.cfg.max_leg_input_age_sec + 1e-9:
                inputs_fresh = False
            if game_ok:
                gs = snap.games.get(game_key) if snap is not None else None
                if gs is None or str(gs.state).lower() != "pre":
                    game_ok = False
            stubs.append(cand.LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=p_cons_yes,
                source_ts=source_ts,
                game_start_ts=0.0,
            ))
        fair_now = cand.consensus_no_fair(stubs)
        return fair_now, inputs_fresh, game_ok

    def handle_event(self, typ: str, msg: dict, received_ts: float | None = None):
        if typ == "rfq_created":
            return self.on_rfq_created(msg, received_ts=received_ts)
        if typ == "quote_accepted":
            return self.on_quote_accepted(msg, received_ts=received_ts)
        if typ == "quote_executed":
            return self.on_quote_executed(msg, received_ts=received_ts)
        if typ == "rfq_deleted":
            return self.on_rfq_deleted(msg, received_ts=received_ts)
        return None

    def on_rfq_created(self, msg: dict, received_ts: float | None = None) -> cand.Decision | None:
        self.counters["rfqs_seen"] += 1
        parsed = parse_rfq_msg(msg)
        if parsed is None:
            return None
        rfq_id = parsed["rfq_id"]
        self._cache_rfq(parsed)

        raw_legs = parsed["legs"]
        if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
            self.counters["skipped_non_nba"] += 1
            self._log("debug", "rfq_skipped", rfq_id=rfq_id, action="SKIP", reason="NON_NBA")
            return None

        snap = self._espn_state()
        leg_inputs: list[cand.LegInput] = []
        leg_specs: list[tuple[str, str, str]] = []
        for raw_leg in raw_legs:
            ticker = raw_leg["market_ticker"]
            side = raw_leg["side"]
            tape_res = self.tape.leg(ticker)
            if tape_res is None:
                self.counters["skipped_unmapped"] += 1
                self._log("debug", "rfq_skipped", rfq_id=rfq_id, action="SKIP", reason="UNMAPPED_LEG", ticker=ticker)
                return None
            p_cons_yes, source_ts, bb_event = tape_res
            game_key = bb_event_to_game_key(bb_event)
            if not game_key:
                self.counters["skipped_unmapped"] += 1
                self._log("debug", "rfq_skipped", rfq_id=rfq_id, action="SKIP", reason="BAD_GAME_KEY", bb_event=bb_event)
                return None
            gs = snap.games.get(game_key) if snap is not None else None
            if gs is None:
                self.counters["skipped_no_espn"] += 1
                self._log("debug", "rfq_skipped", rfq_id=rfq_id, action="SKIP", reason="NO_ESPN_STATE", game_key=game_key)
                return None
            leg_inputs.append(cand.LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=p_cons_yes,
                source_ts=source_ts,
                game_start_ts=gs.start_ts,
                game_status=map_espn_status(gs.state),
                player_norm=self.tape.player_for(ticker),
                event_ticker=raw_leg["event_ticker"] or None,
            ))
            leg_specs.append((ticker, side, game_key))

        self._rfq_leg_specs[rfq_id] = leg_specs
        rfq_input = cand.RFQInput(
            rfq_id=rfq_id,
            market_ticker=parsed["market_ticker"],
            legs=tuple(leg_inputs),
            contracts=parsed["contracts"],
            target_cost_dollars=parsed["target_cost_dollars"],
        )
        now = self._clock()
        snapshot_ts = now if received_ts is None else received_ts
        decision = self.engine.process_rfq(rfq_input, snapshot_ts=snapshot_ts, now=now)
        self._check_429()
        if decision.reason == cand.R_FRESHNESS:
            self.counters["skipped_stale"] += 1
        q = self.journal.quote_for_rfq(rfq_id)
        if q is not None and q["state"] in (Q_SENT, Q_ACKED, Q_SEND_UNCERTAIN):
            self.counters["quotes_sent"] += 1
        self._log("debug", "rfq_decision", rfq_id=rfq_id, action=decision.action, reason=decision.reason)
        return decision

    def on_quote_accepted(self, msg: dict, received_ts: float | None = None) -> str:
        # Time-critical path (3 s confirm window): no network calls, no extra file I/O.
        venue_quote_id = str(msg.get("quote_id") or msg.get("id") or "")
        q = self._resolve_quote_by_venue_id(venue_quote_id)
        if q is None:
            return "IGNORED"
        accepted_side = str(msg.get("accepted_side") or msg.get("side") or "").lower()
        self._accepted_side[q["quote_id"]] = accepted_side
        now = self._clock()
        fair_now, inputs_fresh, game_ok = self._basket_state_for_rfq(q["rfq_id"], now)
        res = self.engine.on_quote_accepted(
            q["quote_id"], accepted_side, fair_now, inputs_fresh, game_ok, now=now
        )
        self._check_429()
        self._log("info", "quote_accepted", rfq_id=q["rfq_id"], action=res, side=accepted_side)
        return res

    def on_quote_executed(self, msg: dict, received_ts: float | None = None) -> str:
        venue_quote_id = str(msg.get("quote_id") or msg.get("id") or "")
        q = self._resolve_quote_by_venue_id(venue_quote_id)
        if q is None:
            return "IGNORED"
        now = self._clock()
        venue_exec_id, side, price, quantity, fee_actual = extract_execution_fields(
            msg, q, self._accepted_side.get(q["quote_id"])
        )
        res = self.engine.on_execution(
            q["quote_id"], venue_exec_id, side, price, quantity, fee_actual, now=now
        )
        if res.startswith("pos:"):
            self.counters["executions"] += 1
        self._log(
            "info", "quote_executed",
            rfq_id=q["rfq_id"], action=res, side=side, price=price,
            quantity=quantity, fee_reported=(fee_actual is not None),
        )
        return res

    def on_rfq_deleted(self, msg: dict, received_ts: float | None = None) -> str:
        rfq_id = str(msg.get("id") or msg.get("rfq_id") or "")
        if not rfq_id:
            return "IGNORED"
        now = self._clock()
        res = self.engine.on_rfq_deleted(rfq_id, now=now)
        self._log("debug", "rfq_deleted", rfq_id=rfq_id, action=res)
        return res

    def fair_update_sweep(self, now: float | None = None) -> int:
        now = self._clock() if now is None else now
        updates = 0
        for q in self.journal.quotes_in(_RESTING_STATES):
            rfq_id = q["rfq_id"]
            fair_now, _fresh, _game_ok = self._basket_state_for_rfq(rfq_id, now)
            if fair_now is None:
                continue
            last = self._last_fair_pushed.get(rfq_id)
            if last is None or abs(fair_now - last) > 1e-12:
                self._last_fair_pushed[rfq_id] = fair_now
                self.engine.on_fair_update(rfq_id, fair_now, now=now)
                self._check_429()
                updates += 1
        return updates

    def reconcile_rest(self, now: float | None = None, *, ws_connects: int = 0) -> None:
        """Reconcile resting local quotes against `client.get_quotes(status='open')`.
        Maps only unambiguous closed states; logs and skips anything ambiguous."""
        now = self._clock() if now is None else now
        if self.client is None or not hasattr(self.client, "get_quotes"):
            self._log("info", "ws_health", ws_connects=ws_connects)
            return
        local_active = self.journal.quotes_in(_RESTING_STATES + (Q_CANCEL_PENDING,))
        if not local_active:
            self._log("info", "ws_health", ws_connects=ws_connects, local_active=0)
            return
        try:
            open_quotes = self.client.get_quotes(status="open") or []
        except KalshiAPIError as exc:
            if exc.status == 429:
                self._log("error", "kalshi_429", error_type=type(exc).__name__, source="reconcile_open")
                raise RateLimitStop(f"Kalshi HTTP 429 during reconcile: {exc}") from exc
            self._log("warning", "reconcile_error", error_type=type(exc).__name__, ws_connects=ws_connects)
            return
        except Exception as exc:  # noqa: BLE001
            self._log("warning", "reconcile_error", error_type=type(exc).__name__, ws_connects=ws_connects)
            return

        open_ids = {str(item.get("id") or item.get("quote_id") or "") for item in open_quotes if isinstance(item, dict)}
        missing = [q for q in local_active if q.get("venue_quote_id") and q["venue_quote_id"] not in open_ids]
        self._log("info", "ws_health", ws_connects=ws_connects, local_active=len(local_active), missing_open=len(missing))
        if not missing:
            return

        # Fetch unambiguous closed statuses only when a local active quote disappeared from open.
        closed_by_id: dict[str, tuple[str, dict]] = {}
        for status in ("executed", "cancelled", "expired"):
            try:
                rows = self.client.get_quotes(status=status) or []
            except KalshiAPIError as exc:
                if exc.status == 429:
                    self._log("error", "kalshi_429", error_type=type(exc).__name__, source=f"reconcile_{status}")
                    raise RateLimitStop(f"Kalshi HTTP 429 during reconcile: {exc}") from exc
                self._log("warning", "reconcile_status_unavailable", status=status, error_type=type(exc).__name__)
                continue
            except Exception as exc:  # noqa: BLE001
                self._log("warning", "reconcile_status_unavailable", status=status, error_type=type(exc).__name__)
                continue
            for row in rows:
                if isinstance(row, dict):
                    vid = str(row.get("id") or row.get("quote_id") or "")
                    if vid:
                        closed_by_id[vid] = (status, row)

        for q in missing:
            vid = q["venue_quote_id"]
            hit = closed_by_id.get(vid)
            if hit is None:
                self._log("warning", "reconcile_ambiguous", rfq_id=q["rfq_id"], local_state=q["state"])
                continue
            status, row = hit
            if status == "cancelled" and q["state"] == Q_CANCEL_PENDING:
                self.engine.on_cancel_ack(q["quote_id"], now=now)
            elif status == "expired":
                self.engine.on_rfq_deleted(q["rfq_id"], now=now)
            elif status == "executed":
                venue_exec_id, side, price, quantity, fee_actual = extract_execution_fields(
                    row, q, self._accepted_side.get(q["quote_id"])
                )
                res = self.engine.on_execution(
                    q["quote_id"], venue_exec_id, side, price, quantity, fee_actual, now=now
                )
                if res.startswith("pos:"):
                    self.counters["executions"] += 1
            else:
                self._log("warning", "reconcile_ambiguous", rfq_id=q["rfq_id"], local_state=q["state"], venue_status=status)

    def log_counters(self, *, ws_connects: int = 0) -> None:
        self._log("info", "counters", ws_connects=ws_connects, **self.counters)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Live runner for frozen mak02_nearfair_participation_v1")
    p.add_argument("--env", choices=("production", "demo"), required=True,
                   help="Kalshi environment (required).")
    p.add_argument("--arm", action="store_true",
                   help="Arm live quote sending; omit for observation mode.")
    p.add_argument("--journal", default=DEFAULT_JOURNAL_PATH,
                   help="SQLite journal path (outside repo).")
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH,
                   help="BestBook live normalized JSONL tape path.")
    p.add_argument("--log", default=None,
                   help="JSONL runner log path (default: runner.log next to journal).")
    return p


def _build_client(env: str, armed: bool, key_id: str, pem_bytes: bytes):
    if env == "production":
        if armed:
            client = RFQProdQuoteClient(key_id, pem_bytes)
            ws_env = PROD_QUOTES_ENV
        else:
            client = RFQReadOnlyClient(key_id, pem_bytes)
            ws_env = PROD_READONLY_ENV
    else:
        client = RFQClient("demo", key_id, pem_bytes)
        ws_env = "demo"
    # Constraint 4: a Kalshi 429 is a hard stop, never retry-loop around it.
    client.max_retries = 0
    return client, ws_env


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    journal_path = os.path.expanduser(args.journal)
    tape_path = os.path.expanduser(args.tape)
    log_path = os.path.expanduser(args.log) if args.log else os.path.join(
        os.path.dirname(os.path.abspath(journal_path)), "runner.log"
    )
    os.makedirs(os.path.dirname(os.path.abspath(journal_path)), exist_ok=True)
    logger = JsonLineLogger(log_path)

    # (1) Verify frozen manifest before anything else.
    if not manifest.verify():
        logger.log("error", "manifest_failed", message="MANIFEST DRIFT")
        logger.close()
        return 1

    # (2) Load credentials into memory only.
    try:
        key_id, pem_bytes = load_kalshi_credentials(args.env)
    except Exception as exc:  # noqa: BLE001
        logger.log("error", "credentials_failed", env=args.env, error_type=type(exc).__name__)
        logger.close()
        return 1

    # Open journal and check kill switch BEFORE arming.
    journal = Journal(journal_path)
    if journal.killed:
        logger.log(
            "warning", "journal_killed",
            env=args.env, journal=journal_path, reason=journal.kill_reason,
        )
        journal.close()
        logger.close()
        return 0

    # (3) Set arm flags ONLY when explicitly armed.
    if args.env == "production" and args.arm:
        os.environ[PROD_QUOTES_ARM_ENV] = "1"
        os.environ[ENABLE_ENV_FLAG] = "1"
    elif args.env == "demo" and args.arm:
        os.environ[ENABLE_ENV_FLAG] = "1"

    # (4) Construct client, transport, engine, tape, ESPN poller.
    client, ws_env = _build_client(args.env, bool(args.arm), key_id, pem_bytes)
    rfq_cache: dict[str, dict] = {}
    transport = KalshiRFQTransport(client, rfq_meta=rfq_cache.get)
    cfg = cand.CandidateConfig()
    risk_cfg = RiskConfig()
    engine = Engine(journal, cfg=cfg, risk_cfg=risk_cfg, transport=transport,
                    armed=bool(args.arm), env=os.environ)

    tape = TapeConsensus(tape_path)
    espn = EspnGameStatePoller(
        leagues=("nba",),
        poll_interval_sec=ESPN_POLL_INTERVAL_S,
        fetcher=fetch_espn_json,
    )
    espn.poll_once()
    espn.start()

    runner = ParticipationRunner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=espn.snapshot,
        client=client,
        transport=transport,
        rfq_cache=rfq_cache,
        cfg=cfg,
        log_fn=logger.log,
    )

    # (6) Startup summary.
    logger.log(
        "info", "startup",
        env=args.env,
        mode="armed" if engine.armed else "observation",
        journal=journal_path,
        tape=tape_path,
        manifest="OK",
        candidate_config=cfg.as_dict(),
        risk_config=risk_cfg.as_dict(),
    )

    # WebSocket stream in a daemon thread feeding a Queue (all Engine calls stay on main thread).
    ev_queue: queue.Queue = queue.Queue()
    private_key = load_private_key(pem_bytes)
    stream = KalshiRFQStream(
        ws_env, key_id, private_key,
        lambda typ, msg, ts: ev_queue.put((typ, msg, ts)),
    )

    def _ws_thread_main() -> None:
        try:
            asyncio.run(stream.run())
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "ws_thread_exit", error_type=type(exc).__name__)

    ws_thread = threading.Thread(target=_ws_thread_main, name="kalshi-rfq-ws", daemon=True)
    ws_thread.start()

    stop_requested = False

    def _handle_signal(_signum, _frame) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGTERM, _handle_signal)

    now = time.time()
    next_tape = now + TAPE_POLL_INTERVAL_S
    next_tick = now + ENGINE_TICK_INTERVAL_S
    next_fair = now + FAIR_SWEEP_INTERVAL_S
    next_reconcile = now + REST_RECONCILE_INTERVAL_S
    next_counters = now + COUNTER_LOG_INTERVAL_S
    exit_code = 0

    try:
        while not stop_requested:
            try:
                typ, msg, recv_ts = ev_queue.get(timeout=0.02)
                runner.handle_event(typ, msg, received_ts=recv_ts)
                # Drain any backlog promptly.
                while not stop_requested:
                    try:
                        typ, msg, recv_ts = ev_queue.get_nowait()
                    except queue.Empty:
                        break
                    runner.handle_event(typ, msg, received_ts=recv_ts)
            except queue.Empty:
                pass

            now = time.time()
            if now >= next_tape:
                tape.poll()
                next_tape = now + TAPE_POLL_INTERVAL_S
            if now >= next_tick:
                engine.tick(now)
                runner._check_429()
                next_tick = now + ENGINE_TICK_INTERVAL_S
            if now >= next_fair:
                runner.fair_update_sweep(now)
                next_fair = now + FAIR_SWEEP_INTERVAL_S
            if now >= next_reconcile:
                runner.reconcile_rest(now, ws_connects=stream.connects)
                next_reconcile = now + REST_RECONCILE_INTERVAL_S
            if now >= next_counters:
                runner.log_counters(ws_connects=stream.connects)
                next_counters = now + COUNTER_LOG_INTERVAL_S
    except RateLimitStop:
        exit_code = 2
        try:
            engine.kill("kalshi_429")
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "kill_error", error_type=type(exc).__name__)
    except KeyboardInterrupt:
        stop_requested = True
    finally:
        try:
            if stop_requested:
                engine.kill("runner shutdown")
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "shutdown_kill_error", error_type=type(exc).__name__)
        stream.stop()
        espn.stop()
        journal.close()
        logger.log("info", "shutdown", exit_code=exit_code, ws_connects=stream.connects, **runner.counters)
        logger.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
