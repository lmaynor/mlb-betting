"""
OPS-225 S1 wide-window runner (`S1Runner` + `main()`).

Runs as a separate process with its own state dir (`~/workspace/beezy/mak02-participation-s1`),
own journal, own funnel, own CLV store, own status/log files, and own kill switch.
Never opens or writes to the control arm's state directory.
"""

from __future__ import annotations

import argparse
import asyncio
import math
import os
import queue
import re
import signal
import statistics
import sys
import threading
import time
from dataclasses import asdict

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                           # noqa: E402
import manifest                                                    # noqa: E402
from admission import DeadlineEventQueue, GameScheduleCache        # noqa: E402
from consensus_tape import (                                       # noqa: E402
    DEFAULT_TAPE_PATH, MIN_CONTRIBUTING_BOOKS, TapeConsensus,
)
from engine import ENABLE_ENV_FLAG                                 # noqa: E402
from fee_reconcile import FeeReconciler                            # noqa: E402
from funnel import FunnelStore, FunnelWriter                       # noqa: E402
from journal import (                                              # noqa: E402
    QUOTE_RESERVED_STATES, Journal, Q_ACCEPTED, Q_ACKED, Q_CANCELLED,
    Q_CANCEL_PENDING, Q_CONFIRMED, Q_DECLINED, Q_EXECUTED, Q_EXPIRED, Q_INTENT,
    Q_SEND_UNCERTAIN, Q_SENT, Q_UNSENT,
)
from kalshi_transport import KalshiRFQTransport                    # noqa: E402
from mlb.execution.kalshi.client import (                          # noqa: E402
    PROD_QUOTES_ARM_ENV, load_private_key,
)
from mlb.execution.kalshi.espn_tipoff import EspnGameStatePoller    # noqa: E402
from mlb.execution.kalshi.rfq_client import KalshiRFQStream        # noqa: E402
from runner import (                                               # noqa: E402
    COUNTER_LOG_INTERVAL_S, DRAIN_MAX_EVENTS, ENGINE_TICK_INTERVAL_S,
    ESPN_POLL_INTERVAL_S, FAIR_SWEEP_INTERVAL_S, FEE_RECONCILE_INTERVAL_S,
    FUNNEL_FLUSH_INTERVAL_S, JsonLineLogger, KnownRFQSet, MetricsRecorder,
    ParticipationRunner, REST_RECONCILE_INTERVAL_S, RateLimitStop,
    SCHED_CACHE_REFRESH_INTERVAL_S, STATUS_INTERVAL_S, TAPE_POLL_INTERVAL_S,
    WS_EVENT_QUEUE_MAXSIZE, WSEventPrefilter, _RESTING_STATES,
    _build_client, bb_event_to_game_key, build_schedule_mapping,
    extract_execution_fields, fetch_espn_json, flush_prefilter_minutes,
    map_espn_status, parse_rfq_msg, write_status_file,
)
from s1_clv import CLOSE_DEADLINE_S, CLOSE_MAX_AGE_S, ClvStore     # noqa: E402
from s1_config import (                                            # noqa: E402
    FROZEN_CFG, QUOTES_STOP_TS, S1_CANDIDATE_ID, S1_CONFIRM_SAFETY_MARGIN_S,
    S1_STATE_DIR, control_window, reserve_cents, s1_candidate_config,
    s1_risk_config,
)
from s1_engine import CONFIRM_DEADLINE_S, S1Engine                      # noqa: E402
from secrets_loader import load_kalshi_credentials                 # noqa: E402

S1_CONTROL_PRIORITY = "S1_CONTROL_PRIORITY"
S1_BOOK_COUNT = "S1_BOOK_COUNT"
S1_LEG_AGE = "S1_LEG_AGE"
S1_QUOTES_STOPPED = "S1_QUOTES_STOPPED"
S1_LEG_BUILD_FAILED = "S1_LEG_BUILD_FAILED"

CLV_SWEEP_INTERVAL_S = 15.0
CLV_MISSING_PRINT_AGE_S = 120.0
SEND_UNCERTAIN_ABSENT_ROUNDS = 2
SEND_UNCERTAIN_GRACE_S = 120.0
# Authoritative leg-market status fetched via Kalshi GET /markets/{ticker} must be
# younger than this bound at confirm-time last look to guard against scratches.
LEG_MARKET_STATUS_MAX_AGE_S = 5.0
PRINT_FLOAT_TOL = 1e-9
_CLV_RECONCILE_STATES = (
    Q_SENT, Q_ACKED, Q_SEND_UNCERTAIN, Q_ACCEPTED, Q_CONFIRMED,
    Q_EXECUTED, Q_CANCEL_PENDING, Q_CANCELLED, Q_EXPIRED, Q_DECLINED,
)
DEFAULT_S1_JOURNAL_PATH = os.path.expanduser(os.path.join(S1_STATE_DIR, "journal.sqlite3"))

_KALSHI_NBA_EVENT_RE = re.compile(r"^KXNBA[A-Z]+-(\d{2})([A-Z]{3})(\d{2})([A-Z]{4,8})$")
_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}


def _game_key_from_event_ticker(event_ticker: str, snap) -> str | None:
    """Resolve `game_key` from `event_ticker` (BestBook or Kalshi NBA format) via `snap`."""
    if not event_ticker:
        return None
    gk = bb_event_to_game_key(event_ticker)
    if gk:
        return gk
    m = _KALSHI_NBA_EVENT_RE.match(event_ticker.strip().upper())
    if m and snap is not None:
        yy, mon_str, dd, matchup = m.groups()
        mon = _MONTHS.get(mon_str)
        if mon is not None:
            prefix = f"nba:20{yy}-{mon:02d}-{dd}:"
            for k in snap.games:
                if not k.startswith(prefix):
                    continue
                teams_part = k[len(prefix):].replace("@", "").upper()
                if teams_part == matchup:
                    return k
    return None


class _PinnedTape:
    """Immutable per-RFQ tape snapshot wrapper so `super().on_rfq_created` and
    decision/transmission paths see the exact snapshot S1 gated on.
    """

    def __init__(
        self,
        real_tape,
        pinned_detail: dict[str, tuple[float, float, str, int, str | None]],
    ):
        self._real = real_tape
        self._pinned = dict(pinned_detail)

    def leg(self, ticker: str) -> tuple[float, float, str] | None:
        item = self._pinned.get(ticker)
        if item is not None:
            return item[0], item[1], item[2]
        return self._real.leg(ticker)

    def leg_detail(self, ticker: str) -> tuple[float, float, str, int] | None:
        item = self._pinned.get(ticker)
        if item is not None:
            return item[0], item[1], item[2], item[3]
        return self._real.leg_detail(ticker)

    def player_for(self, ticker: str) -> str | None:
        if ticker in self._pinned:
            return self._pinned[ticker][4]
        return self._real.player_for(ticker)

    def __getattr__(self, name: str):
        return getattr(self._real, name)


class S1DeadlineEventQueue(DeadlineEventQueue):
    """S1-owned `DeadlineEventQueue` subclass recording a monotonic receipt timestamp
    at `put_rfq` / `put_lifecycle` (socket-thread enqueue) and surfacing it as
    `meta["receipt_mono"]` from `get()`. Items enqueued via any path that bypasses
    these methods yield `receipt_mono=None`.
    """

    def __init__(
        self,
        maxsize: int = 20_000,
        clock=time.time,
        mono_clock=None,
    ):
        super().__init__(maxsize=maxsize, clock=clock)
        self._mono_clock = mono_clock
        self._lifecycle_monos: dict[int, float] = {}

    def _read_mono(self) -> float:
        return float(self._mono_clock() if self._mono_clock is not None else time.monotonic())

    def put_lifecycle(self, item: tuple, timeout: float | None = None) -> bool:
        with self._cond:
            receipt_mono = self._read_mono()
            fresh_item = (item[0], item[1], item[2])
            ok = super().put_lifecycle(fresh_item, timeout=timeout)
            if ok:
                self._lifecycle_monos[id(fresh_item)] = receipt_mono
            return ok

    def put_rfq(
        self,
        item: tuple,
        *,
        klass: int,
        sort_key: float,
        deadline: float | None,
        sampled: bool,
        would_exclude: str | None = None,
        earliest_start: float | None = None,
        timeout: float = 0.0,
    ) -> bool:
        with self._cond:
            receipt_mono = self._read_mono()
            ok = super().put_rfq(
                item,
                klass=klass,
                sort_key=sort_key,
                deadline=deadline,
                sampled=sampled,
                would_exclude=would_exclude,
                earliest_start=earliest_start,
                timeout=timeout,
            )
            if ok:
                seq = self._seq
                for entry in reversed(self._heap):
                    if entry[2] == seq:
                        entry[4]["receipt_mono"] = receipt_mono
                        break
            return ok

    def _pop_next_locked(self) -> tuple | None:
        if self._lifecycle:
            item = self._lifecycle[0]
            mono = self._lifecycle_monos.pop(id(item), None)
            out = super()._pop_next_locked()
            if out is None:
                return None
            typ, msg, ts, meta = out
            meta_copy = dict(meta)
            meta_copy["receipt_mono"] = mono
            return (typ, msg, ts, meta_copy)
        out = super()._pop_next_locked()
        if out is None:
            return None
        typ, msg, ts, meta = out
        meta_copy = dict(meta)
        if "receipt_mono" not in meta_copy:
            meta_copy["receipt_mono"] = None
        return (typ, msg, ts, meta_copy)


class KalshiLegMarketStatusProvider:
    """Default S1 leg-market status provider reading `client.get_market(ticker)`."""

    def __init__(self, client, *, mono_clock=None):
        self._client = client
        self._mono_clock = mono_clock

    def get_market_status(self, ticker: str) -> tuple[str, float] | None:
        if self._client is None or not hasattr(self._client, "get_market"):
            return None
        try:
            mkt = self._client.get_market(ticker)
        except Exception:  # noqa: BLE001 -- fail closed on unavailable market status
            return None
        if not isinstance(mkt, dict):
            return None
        status = mkt.get("status")
        if not status:
            return None
        mono_ts = float(self._mono_clock() if self._mono_clock is not None else time.monotonic())
        return str(status).lower(), mono_ts


class S1Runner(ParticipationRunner):
    """ParticipationRunner subclass enforcing OPS-225 S1 gates, last-look, and CLV tracking."""

    def __init__(
        self,
        *args,
        clv_store: ClvStore | None = None,
        market_status_provider=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.clv_store = clv_store
        self._clv_halt_tripped = False
        self._clv_halt_reason: str | None = None
        self._clv_close_incomplete = False
        self._pinned_detail: dict[str, tuple[float, float, str, int, str | None]] = {}
        self._accept_ts: dict[str, float] = {}
        if market_status_provider is not None:
            self.market_status_provider = market_status_provider
        else:
            transport_client = (
                getattr(self.transport, "client", None)
                if self.transport is not None
                else None
            )
            client_obj = transport_client if transport_client is not None else self.client
            self.market_status_provider = KalshiLegMarketStatusProvider(client_obj)

    def _qualify_constituents(
        self,
        ticker: str,
        now: float,
        *,
        max_age: float | None = None,
    ) -> dict | None:
        """Qualify constituent books for `ticker` at time `now` under `max_age`.

        Conservative definitions:
          * A book QUALIFIES iff both of its constituent rows satisfy
            `0 <= now - t <= max_age` (`max_age = self.cfg.max_leg_input_age_sec`).
          * The leg's consensus fair is the median over QUALIFYING books only.
          * The leg's conservative `source_ts` is `min` over qualifying books of
            `min(ts_a, ts_b)` (the stalest constituent side governs).
          * Returns `None` when fewer than `MIN_CONTRIBUTING_BOOKS` qualify.
        """
        cons = self.tape.leg_constituents(ticker)
        if cons is None:
            return None
        bound = self.cfg.max_leg_input_age_sec if max_age is None else float(max_age)
        qualifying: list[dict] = []
        for b in cons["books"]:
            age_a = now - float(b["ts_a"])
            age_b = now - float(b["ts_b"])
            if 0.0 <= age_a <= bound + 1e-9 and 0.0 <= age_b <= bound + 1e-9:
                qualifying.append(b)
        if len(qualifying) < MIN_CONTRIBUTING_BOOKS:
            return None
        p_cons_yes = float(statistics.median(float(b["fair"]) for b in qualifying))
        conservative_ts = float(
            min(min(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying)
        )
        newest_ts = float(
            max(max(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying)
        )
        return {
            "p_cons_yes": p_cons_yes,
            "conservative_ts": conservative_ts,
            "newest_ts": newest_ts,
            "bb_event": str(cons["bb_event"]),
            "n_books": len(qualifying),
        }

    def _qualified_leg(
        self,
        ticker: str,
        now: float,
    ) -> tuple[float, float, str, int] | None:
        """Compute `(p_cons_yes, conservative_source_ts, bb_event, n_qualifying_books)`
        for `ticker` at `now`, or `None` when fewer than 2 books qualify.
        """
        q = self._qualify_constituents(ticker, now, max_age=self.cfg.max_leg_input_age_sec)
        if q is None:
            return None
        return q["p_cons_yes"], q["conservative_ts"], q["bb_event"], q["n_books"]

    def _build_leg_inputs_with_books(
        self,
        raw_legs: list[dict],
        snap,
        *,
        now: float | None = None,
    ) -> tuple[list[cand.LegInput], list[int]] | None:
        cur_now = self._clock() if now is None else float(now)
        leg_inputs: list[cand.LegInput] = []
        n_books_list: list[int] = []
        pinned: dict[str, tuple[float, float, str, int, str | None]] = {}
        for raw_leg in raw_legs:
            ticker = raw_leg["market_ticker"]
            side = raw_leg["side"]
            detail = self._qualified_leg(ticker, cur_now)
            if detail is None:
                self._pinned_detail = {}
                return None
            p_cons_yes, source_ts, bb_event, n_books = detail
            game_key = bb_event_to_game_key(bb_event)
            if not game_key:
                self._pinned_detail = {}
                return None
            gs = snap.games.get(game_key) if snap is not None else None
            if gs is None:
                self._pinned_detail = {}
                return None
            player_norm = self.tape.player_for(ticker)
            pinned[ticker] = (p_cons_yes, source_ts, bb_event, int(n_books), player_norm)
            leg_inputs.append(cand.LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=p_cons_yes,
                source_ts=source_ts,
                game_start_ts=gs.start_ts,
                game_status=map_espn_status(gs.state),
                player_norm=player_norm,
                event_ticker=raw_leg["event_ticker"] or None,
            ))
            n_books_list.append(int(n_books))
        self._pinned_detail = pinned
        return leg_inputs, n_books_list

    def _record_s1_abstain(
        self,
        *,
        parsed: dict,
        raw_legs: list[dict],
        snap,
        received_ts: float | None,
        entry_ts: float,
        latency_base: float,
        admission: dict | None,
        leg_inputs: list[cand.LegInput],
        decision: cand.Decision,
        leg_dicts: list[dict] | None = None,
    ) -> cand.Decision:
        rfq_id = parsed["rfq_id"]
        self.counters["rfqs_seen"] += 1
        self._cache_rfq(parsed)
        if self.known_rfqs is not None:
            self.known_rfqs.add(rfq_id)
        self._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base,
            admission=admission,
        )
        now = self._clock()
        stored_legs = leg_dicts if leg_dicts is not None else [asdict(l) for l in leg_inputs]
        self.journal.record_decision(decision, stored_legs, now)
        self._funnel_finish(
            rfq_id,
            {"check": "s1_gate", "result": decision.reason},
            decision=decision,
            started=latency_base,
        )
        if self.metrics is not None:
            if leg_inputs:
                deadline = min(l.game_start_ts for l in leg_inputs) - self.cfg.timing_min_minutes * 60.0
            else:
                starts = [
                    float(l["game_start_ts"])
                    for l in stored_legs
                    if isinstance(l, dict) and l.get("game_start_ts") is not None
                ]
                deadline = (
                    min(starts) - self.cfg.timing_min_minutes * 60.0
                    if starts
                    else (admission or {}).get("deadline")
                )
            self.metrics.record_decision(rfq_id, now, deadline)
        self._log("debug", "rfq_decision", rfq_id=rfq_id, action=decision.action, reason=decision.reason)
        return decision

    def on_rfq_created(
        self,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
    ) -> cand.Decision | None:
        parsed = parse_rfq_msg(msg)
        if parsed is None:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)
        raw_legs = parsed["legs"]
        if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        rfq_id = parsed["rfq_id"]
        if self.journal.decision_for_rfq(rfq_id) is not None:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        entry_ts = self._clock()
        latency_base = entry_ts if received_ts is None else received_ts
        snap = self._espn_state()

        if entry_ts >= QUOTES_STOP_TS:
            built = self._build_leg_inputs_with_books(raw_legs, snap, now=entry_ts)
            leg_inputs = built[0] if built is not None else []
            games = tuple(sorted({l.game_key for l in leg_inputs}))
            d = cand.Decision(cand.ABSTAIN, S1_QUOTES_STOPPED, rfq_id, component_games=games)
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=leg_inputs,
                decision=d,
            )

        if self.fee_reconciler is not None and self.fee_reconciler.paused:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        if self.journal.killed:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        built = self._build_leg_inputs_with_books(raw_legs, snap, now=entry_ts)
        if built is None:
            partial_legs: list[dict] = []
            n_legs_with_start = 0
            for raw_leg in raw_legs:
                ev_tk = str(raw_leg.get("event_ticker") or "")
                gk = _game_key_from_event_ticker(ev_tk, snap)
                gs = snap.games.get(gk) if (gk and snap is not None) else None
                start_ts = float(gs.start_ts) if (gs is not None and gs.start_ts is not None) else None
                if start_ts is not None:
                    n_legs_with_start += 1
                partial_legs.append({
                    "ticker": raw_leg["market_ticker"],
                    "side": raw_leg["side"],
                    "event_ticker": ev_tk or None,
                    "game_key": gk,
                    "game_start_ts": start_ts,
                })
            fail_payload = {
                "rfq_id": rfq_id,
                "assignment": cand.split_arm(rfq_id, FROZEN_CFG),
                "received_ts": received_ts,
                "n_legs": len(raw_legs),
                "n_legs_with_start": n_legs_with_start,
            }
            if admission:
                if admission.get("earliest_start") is not None:
                    fail_payload["earliest_start"] = admission.get("earliest_start")
                if admission.get("deadline") is not None:
                    fail_payload["deadline"] = admission.get("deadline")
            self.journal.event("s1_leg_build_failed", rfq_id, fail_payload, entry_ts)
            d = cand.Decision(cand.ABSTAIN, S1_LEG_BUILD_FAILED, rfq_id, component_games=())
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=[],
                decision=d,
                leg_dicts=partial_legs,
            )
        leg_inputs, n_books_list = built

        games = tuple(sorted({l.game_key for l in leg_inputs}))

        # 4a. Book count gate (>= 3 active books per leg).
        if any(nb < 3 for nb in n_books_list):
            d = cand.Decision(cand.ABSTAIN, S1_BOOK_COUNT, rfq_id, component_games=games)
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=leg_inputs,
                decision=d,
            )

        # 4a-bis. Leg-age validation (both bounds: 0 <= age <= max_leg_input_age_sec).
        for leg_input in leg_inputs:
            age = entry_ts - leg_input.source_ts
            if age < 0.0 or age > self.cfg.max_leg_input_age_sec + 1e-9:
                d = cand.Decision(cand.ABSTAIN, S1_LEG_AGE, rfq_id, component_games=games)
                return self._record_s1_abstain(
                    parsed=parsed,
                    raw_legs=raw_legs,
                    snap=snap,
                    received_ts=received_ts,
                    entry_ts=entry_ts,
                    latency_base=latency_base,
                    admission=admission,
                    leg_inputs=leg_inputs,
                    decision=d,
                )

        # 4b. Control priority inside the frozen 10-60m window when frozen split assigns live.
        earliest_start = min(l.game_start_ts for l in leg_inputs)
        minutes_out = (earliest_start - entry_ts) / 60.0
        if control_window(minutes_out) and cand.split_arm(rfq_id, FROZEN_CFG) == "live":
            d = cand.Decision(cand.ABSTAIN, S1_CONTROL_PRIORITY, rfq_id, component_games=games)
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=leg_inputs,
                decision=d,
            )

        # 5. All S1 gates pass -> write CLV outbox row before send, then run frozen engine
        #    on the immutable pinned snapshot.
        if self.clv_store is not None:
            outbox_legs = []
            for leg in leg_inputs:
                side = str(leg.side).lower()
                p_yes = float(leg.p_cons_yes)
                p_quote = p_yes if side == "yes" else (1.0 - p_yes)
                outbox_legs.append({
                    "ticker": leg.ticker,
                    "side": side,
                    "game_key": leg.game_key,
                    "start_ts": float(leg.game_start_ts),
                    "p_quote": p_quote,
                })
            try:
                self.clv_store.record_print(
                    rfq_id=rfq_id,
                    ts=entry_ts,
                    legs=outbox_legs,
                    state="intent",
                    minutes_out=minutes_out,
                )
            except Exception as exc:  # noqa: BLE001 -- fail closed before send
                self._log(
                    "error",
                    "s1_clv_record_failed",
                    rfq_id=rfq_id,
                    error_type=type(exc).__name__,
                    detail=str(exc)[:200],
                )
                self.engine.kill(f"s1_clv_record_failed: {type(exc).__name__}: {exc}")
                d_kill = cand.Decision(cand.ABSTAIN, cand.R_KILLED, rfq_id, component_games=games)
                return self._record_s1_abstain(
                    parsed=parsed,
                    raw_legs=raw_legs,
                    snap=snap,
                    received_ts=received_ts,
                    entry_ts=entry_ts,
                    latency_base=latency_base,
                    admission=admission,
                    leg_inputs=leg_inputs,
                    decision=d_kill,
                )

        real_tape = self.tape
        self.tape = _PinnedTape(real_tape, self._pinned_detail)
        try:
            decision = super().on_rfq_created(msg, received_ts=received_ts, admission=admission)
        finally:
            self.tape = real_tape

        if self.clv_store is not None:
            q = self.journal.quote_for_rfq(rfq_id)
            try:
                if q is not None and q["state"] not in (Q_INTENT, Q_UNSENT):
                    dec_row = self.journal.decision_for_rfq(rfq_id)
                    dec_legs = (dec_row or {}).get("legs") or []
                    dec_ts = float(dec_row["ts"]) if dec_row is not None else entry_ts
                    dec_earliest = (
                        min(float(l["game_start_ts"]) for l in dec_legs)
                        if dec_legs
                        else earliest_start
                    )
                    dec_minutes_out = (dec_earliest - dec_ts) / 60.0
                    fair_no = (
                        float(dec_row["fair_no"])
                        if dec_row is not None and dec_row.get("fair_no") is not None
                        else float(q["fair_at_submission"])
                    )
                    rec_reserve = reserve_cents(fair_no, dec_minutes_out)
                    self.clv_store.update_print_send(
                        rfq_id=rfq_id,
                        quote_id=q["quote_id"],
                        band=q["band"],
                        quote_price=float(q["price"]),
                        fair_no=fair_no,
                        reserve=rec_reserve,
                        ts=dec_ts,
                        minutes_out=dec_minutes_out,
                    )
                else:
                    self.clv_store.void_print(rfq_id)
            except Exception as exc:  # noqa: BLE001 -- fail closed on S1 only
                self._log(
                    "error",
                    "s1_clv_record_failed",
                    rfq_id=rfq_id,
                    error_type=type(exc).__name__,
                    detail=str(exc)[:200],
                )
                self.engine.kill(f"s1_clv_record_failed: {type(exc).__name__}: {exc}")
        return decision

    def handle_event(
        self,
        typ: str,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
        received_mono: float | None = None,
    ):
        if typ == "quote_accepted":
            if self.fee_reconciler is not None and self.fee_reconciler.paused:
                self._log(
                    "info", "quote_accepted_paused",
                    quote_id=str(msg.get("quote_id") or msg.get("id") or ""),
                )
                return "PAUSED"
            mono_anchor = (
                received_mono
                if received_mono is not None
                else (admission.get("receipt_mono") if isinstance(admission, dict) else None)
            )
            return self.on_quote_accepted(
                msg, received_ts=received_ts, received_mono=mono_anchor
            )
        return super().handle_event(
            typ, msg, received_ts=received_ts, admission=admission
        )

    def on_quote_accepted(
        self,
        msg: dict,
        received_ts: float | None = None,
        received_mono: float | None = None,
    ) -> str:
        handler_entry_mono = time.monotonic()
        accept_ts = float(received_ts) if received_ts is not None else float(self._clock())
        venue_quote_id = str(msg.get("quote_id") or msg.get("id") or "")
        q = self._resolve_quote_by_venue_id(venue_quote_id)
        qid = q["quote_id"] if q is not None else None
        if qid is not None:
            self._accept_ts[qid] = accept_ts
            if hasattr(self.engine, "note_acceptance"):
                self.engine.note_acceptance(
                    qid,
                    accept_ts,
                    received_mono,
                    handler_entry_mono=handler_entry_mono,
                )
        try:
            return super().on_quote_accepted(msg, received_ts=received_ts)
        finally:
            if qid is not None:
                self._accept_ts.pop(qid, None)
                if hasattr(self.engine, "_accepted_instants"):
                    self.engine._accepted_instants.pop(qid, None)
                if hasattr(self.engine, "_last_look_decline_reasons"):
                    self.engine._last_look_decline_reasons.pop(qid, None)

    def _note_last_look_decline(self, q_row: dict | None, reason: str) -> None:
        if q_row is not None and hasattr(self.engine, "note_last_look_decline"):
            self.engine.note_last_look_decline(q_row["quote_id"], reason)

    def _basket_state_for_rfq(self, rfq_id: str, now: float) -> tuple[float | None, bool, bool]:
        """Confirm-time last-look evaluation using constituent-level freshness,
        event identity verification, and qualifying-book liveness/adverse-move checks.
        """
        hook_t0 = time.monotonic()

        def _hook_dur() -> float:
            return round(time.monotonic() - hook_t0, 6)

        q_row = self.journal.quote_for_rfq(rfq_id)
        accept_ts = self._accept_ts.pop(q_row["quote_id"], None) if q_row is not None else None
        effective_budget = max(0.0, CONFIRM_DEADLINE_S - S1_CONFIRM_SAFETY_MARGIN_S)
        if accept_ts is not None and now - accept_ts > effective_budget + 1e-9:
            self._note_last_look_decline(q_row, "confirm_deadline_exceeded")
            self.journal.event(
                "s1_last_look",
                rfq_id,
                {
                    "outcome": "decline",
                    "reason": "confirm_deadline_exceeded",
                    "accept_ts": accept_ts,
                    "elapsed_s": round(now - accept_ts, 4),
                    "budget_s": effective_budget,
                    "hook_duration_s": _hook_dur(),
                    "ts": now,
                },
                now,
            )
            return None, False, False

        specs = self._leg_specs_for_rfq(rfq_id)
        decision = self.journal.decision_for_rfq(rfq_id)
        if not specs or decision is None or not decision.get("legs"):
            self.journal.event(
                "s1_last_look",
                rfq_id,
                {
                    "outcome": "decline",
                    "reason": "missing_decision_or_specs",
                    "hook_duration_s": _hook_dur(),
                    "ts": now,
                },
                now,
            )
            return None, False, False

        sub_probs: dict[str, tuple[str, float]] = {}
        sub_bb_events: dict[str, str] = {}
        for leg in decision["legs"]:
            tk = str(leg.get("ticker") or "")
            if tk:
                sub_probs[tk] = (str(leg.get("side") or "").lower(), float(leg["p_cons_yes"]))
                if leg.get("bb_event"):
                    sub_bb_events[tk] = str(leg["bb_event"])

        snap = self._espn_state()
        game_ok = snap is not None
        max_age = self.cfg.max_leg_input_age_sec
        stubs: list[cand.LegInput] = []
        leg_evals: list[dict] = []

        for ticker, spec_side, game_key in specs:
            if game_ok:
                gs = snap.games.get(game_key) if snap is not None else None
                if gs is None or str(gs.state).lower() != "pre":
                    game_ok = False
            cons = self.tape.leg_constituents(ticker)
            if cons is None:
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_market_gone",
                        "ticker": ticker,
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return None, False, False

            saved_gk = game_key
            if not saved_gk and ticker in sub_bb_events:
                saved_gk = bb_event_to_game_key(sub_bb_events[ticker]) or ""
            cons_bb_event = cons.get("bb_event") if isinstance(cons, dict) else None
            cons_gk = bb_event_to_game_key(str(cons_bb_event)) if cons_bb_event else None
            if not saved_gk or not cons_gk or cons_gk != saved_gk:
                self._note_last_look_decline(q_row, "leg_event_mismatch")
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_event_mismatch",
                        "ticker": ticker,
                        "saved_game_key": saved_gk or None,
                        "constituent_bb_event": cons_bb_event,
                        "constituent_game_key": cons_gk,
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return None, False, False

            qualifying: list[dict] = []
            any_future = False
            for b in cons["books"]:
                ts_a = float(b["ts_a"])
                ts_b = float(b["ts_b"])
                age_a = now - ts_a
                age_b = now - ts_b
                if age_a < 0.0 or age_b < 0.0:
                    any_future = True
                    continue
                if age_a <= max_age + 1e-9 and age_b <= max_age + 1e-9:
                    qualifying.append(b)

            if len(qualifying) < 3:
                if any_future:
                    self.journal.event(
                        "s1_last_look",
                        rfq_id,
                        {
                            "outcome": "decline",
                            "reason": "leg_future_ts",
                            "ticker": ticker,
                            "hook_duration_s": _hook_dur(),
                            "ts": now,
                        },
                        now,
                    )
                    return None, False, game_ok
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_market_gone",
                        "ticker": ticker,
                        "n_qualifying": len(qualifying),
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return None, False, False

            cur_p_yes = float(statistics.median(float(b["fair"]) for b in qualifying))
            conservative_ts = float(
                min(min(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying)
            )
            freshest_ts = float(
                max(max(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying)
            )
            liveness_age_s = now - freshest_ts

            stubs.append(cand.LegInput(
                ticker=ticker,
                side=spec_side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=cur_p_yes,
                source_ts=conservative_ts,
                game_start_ts=0.0,
            ))
            leg_evals.append({
                "ticker": ticker,
                "cur_p_yes": cur_p_yes,
                "liveness_age_s": liveness_age_s,
                "n_books": len(qualifying),
                "books": qualifying,
            })

        fair_now = cand.consensus_no_fair(stubs)
        leg_audit: list[dict] = []
        for ev in leg_evals:
            ticker = ev["ticker"]
            liveness_age_s = ev["liveness_age_s"]
            if liveness_age_s > 3.0 + 1e-9:
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_stale_at_confirm",
                        "ticker": ticker,
                        "age_s": round(liveness_age_s, 4),
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return fair_now, False, game_ok

            sub_info = sub_probs.get(ticker)
            if sub_info is None:
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_missing_submission",
                        "ticker": ticker,
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return fair_now, False, game_ok

            side, sub_p_yes = sub_info
            sub_sel = sub_p_yes if side == "yes" else (1.0 - sub_p_yes)
            cur_sel = ev["cur_p_yes"] if side == "yes" else (1.0 - ev["cur_p_yes"])
            move = cur_sel - sub_sel
            if move > 0.015 + 1e-9:
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_adverse_move",
                        "ticker": ticker,
                        "move": round(move, 4),
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return fair_now, False, game_ok
            leg_audit.append({
                "ticker": ticker,
                "age_s": round(liveness_age_s, 4),
                "move": round(move, 6),
                "n_books": ev["n_books"],
            })

        if not game_ok:
            self.journal.event(
                "s1_last_look",
                rfq_id,
                {
                    "outcome": "decline",
                    "reason": "game_not_pregame",
                    "hook_duration_s": _hook_dur(),
                    "ts": now,
                },
                now,
            )
            return fair_now, True, False

        provider = getattr(self, "market_status_provider", None)
        polled_statuses: list[tuple[str, str, float]] = []
        for ticker, _spec_side, _game_key in specs:
            status_res = None
            if provider is not None:
                try:
                    if callable(provider):
                        status_res = provider(ticker)
                    elif hasattr(provider, "get_market_status"):
                        status_res = provider.get_market_status(ticker)
                except Exception:  # noqa: BLE001 -- fail closed
                    status_res = None
            check_mono = time.monotonic()
            if (
                not isinstance(status_res, tuple)
                or len(status_res) != 2
                or not status_res[0]
                or status_res[1] is None
            ):
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_market_not_open",
                        "ticker": ticker,
                        "market_status": "unavailable",
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return fair_now, False, False
            mkt_status_raw, fetched_mono_raw = status_res
            mkt_status = str(mkt_status_raw).lower()
            try:
                fetched_mono = float(fetched_mono_raw)
                status_age_s = check_mono - fetched_mono
            except (TypeError, ValueError):
                fetched_mono = float("nan")
                status_age_s = float("inf")
            if (
                mkt_status != "active"
                or not math.isfinite(status_age_s)
                or status_age_s < 0.0
                or status_age_s > LEG_MARKET_STATUS_MAX_AGE_S + 1e-9
            ):
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_market_not_open",
                        "ticker": ticker,
                        "market_status": mkt_status,
                        "status_age_s": round(status_age_s, 4),
                        "max_age_s": LEG_MARKET_STATUS_MAX_AGE_S,
                        "hook_duration_s": _hook_dur(),
                        "ts": now,
                    },
                    now,
                )
                return fair_now, False, False
            polled_statuses.append((ticker, mkt_status, fetched_mono))

        # Final clock sample immediately before confirm decision: re-validate every leg's
        # market status age and tape constituent age at that final instant.
        final_mono = time.monotonic()
        final_wall = max(now, float(self._clock()))
        for ticker, mkt_status, fetched_mono in polled_statuses:
            final_status_age_s = final_mono - fetched_mono
            if (
                not math.isfinite(final_status_age_s)
                or final_status_age_s < 0.0
                or final_status_age_s > LEG_MARKET_STATUS_MAX_AGE_S + 1e-9
            ):
                self._note_last_look_decline(q_row, "leg_market_not_open")
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_market_not_open",
                        "ticker": ticker,
                        "market_status": mkt_status,
                        "status_age_s": round(final_status_age_s, 4),
                        "max_age_s": LEG_MARKET_STATUS_MAX_AGE_S,
                        "final_revalidation": True,
                        "hook_duration_s": _hook_dur(),
                        "ts": final_wall,
                    },
                    final_wall,
                )
                return fair_now, False, False

        for ev in leg_evals:
            ticker = ev["ticker"]
            final_qual = [
                b for b in ev["books"]
                if 0.0 <= (final_wall - float(b["ts_a"])) <= max_age + 1e-9
                and 0.0 <= (final_wall - float(b["ts_b"])) <= max_age + 1e-9
            ]
            if len(final_qual) < 3:
                self._note_last_look_decline(q_row, "leg_market_gone")
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_market_gone",
                        "ticker": ticker,
                        "n_qualifying": len(final_qual),
                        "final_revalidation": True,
                        "hook_duration_s": _hook_dur(),
                        "ts": final_wall,
                    },
                    final_wall,
                )
                return fair_now, False, False
            final_freshest = float(
                max(max(float(b["ts_a"]), float(b["ts_b"])) for b in final_qual)
            )
            final_liveness_age_s = final_wall - final_freshest
            if final_liveness_age_s < 0.0 or final_liveness_age_s > 3.0 + 1e-9:
                self._note_last_look_decline(q_row, "leg_stale_at_confirm")
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_stale_at_confirm",
                        "ticker": ticker,
                        "age_s": round(final_liveness_age_s, 4),
                        "final_revalidation": True,
                        "hook_duration_s": _hook_dur(),
                        "ts": final_wall,
                    },
                    final_wall,
                )
                return fair_now, False, game_ok
            # Final-set recompute (R3 contained item): the median and the
            # adverse-move check are recomputed from the FINAL qualifying
            # book set, not carried over from the initial set.
            final_p_yes = float(statistics.median(float(b["fair"]) for b in final_qual))
            ev["final_p_yes"] = final_p_yes
            sub_info = sub_probs.get(ticker)
            if sub_info is None:
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_missing_submission",
                        "ticker": ticker,
                        "final_revalidation": True,
                        "hook_duration_s": _hook_dur(),
                        "ts": final_wall,
                    },
                    final_wall,
                )
                return fair_now, False, game_ok
            side, sub_p_yes = sub_info
            sub_sel = sub_p_yes if side == "yes" else (1.0 - sub_p_yes)
            final_sel = final_p_yes if side == "yes" else (1.0 - final_p_yes)
            final_move = final_sel - sub_sel
            if final_move > 0.015 + 1e-9:
                self._note_last_look_decline(q_row, "leg_adverse_move")
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_adverse_move",
                        "ticker": ticker,
                        "move": round(final_move, 4),
                        "final_revalidation": True,
                        "hook_duration_s": _hook_dur(),
                        "ts": final_wall,
                    },
                    final_wall,
                )
                return fair_now, False, game_ok

        # Basket fair recomputed from the final qualifying sets.
        final_stubs = [
            cand.LegInput(
                ticker=ev["ticker"],
                side=spec_side,
                sport="nba",
                game_key=spec_game_key,
                p_cons_yes=float(ev["final_p_yes"]),
                source_ts=0.0,
                game_start_ts=0.0,
            )
            for ev, (_tk, spec_side, spec_game_key) in zip(leg_evals, specs)
        ]
        fair_now = cand.consensus_no_fair(final_stubs)

        self.journal.event(
            "s1_last_look",
            rfq_id,
            {
                "outcome": "pass",
                "legs": leg_audit,
                "hook_duration_s": _hook_dur(),
                "ts": final_wall,
            },
            final_wall,
        )
        return fair_now, True, True

    def _sync_clv_fills(self) -> None:
        """Mark CLV prints filled for every journal position (idempotent).

        Needed because executions reach positions by more than one path:
        `deliver_execution` (WS / REST reconcile) and the base class's
        `fee_reconcile_sweep`, which calls `engine.on_execution` directly
        and never passes through `deliver_execution`. Syncing from the
        journal (the source of truth) covers every path.
        """
        if self.clv_store is None:
            return
        for p in self.journal.positions():
            q = self.journal.get_quote(p["quote_id"])
            if q is not None:
                self.clv_store.mark_filled(q["rfq_id"])

    def deliver_execution(
        self,
        quote_row: dict,
        fields: tuple[str, str, float, float, float | None],
        now: float,
        source: str,
    ) -> str:
        res = super().deliver_execution(quote_row, fields, now, source)
        self._sync_clv_fills()
        return res

    def fee_reconcile_sweep(self, now: float | None = None) -> int:
        n = super().fee_reconcile_sweep(now)
        self._sync_clv_fills()
        return n

    @staticmethod
    def _legs_match_decision(
        print_legs: list[dict],
        dec_legs: list[dict],
        *,
        print_row: dict | None = None,
        quote_row: dict | None = None,
        dec_row: dict | None = None,
    ) -> bool:
        """Full-payload validation of print + print legs against quote and decision.

        When `print_row` is provided, also validates `quote_id` and `band` (exact
        equality) and `quote_price` and `fair_no` (within `PRINT_FLOAT_TOL = 1e-9`).
        """
        if print_row is not None:
            if quote_row is None or dec_row is None:
                return False
            p_qid = print_row.get("quote_id")
            q_qid = quote_row.get("quote_id")
            if not p_qid or not q_qid or str(p_qid) != str(q_qid):
                return False
            p_band = print_row.get("band")
            q_band = quote_row.get("band")
            if not p_band or not q_band or str(p_band) != str(q_band):
                return False
            if dec_row.get("band") is not None and str(p_band) != str(dec_row["band"]):
                return False
            p_price = print_row.get("quote_price")
            q_price = quote_row.get("price")
            if p_price is None or q_price is None:
                return False
            if abs(float(p_price) - float(q_price)) > PRINT_FLOAT_TOL:
                return False
            if (
                dec_row.get("quote_price") is not None
                and abs(float(p_price) - float(dec_row["quote_price"])) > PRINT_FLOAT_TOL
            ):
                return False
            p_fair = print_row.get("fair_no")
            if p_fair is None:
                return False
            expected_fair = (
                dec_row["fair_no"]
                if dec_row.get("fair_no") is not None
                else quote_row.get("fair_at_submission")
            )
            if expected_fair is None:
                return False
            if abs(float(p_fair) - float(expected_fair)) > PRINT_FLOAT_TOL:
                return False
            if (
                quote_row.get("fair_at_submission") is not None
                and abs(float(p_fair) - float(quote_row["fair_at_submission"])) > PRINT_FLOAT_TOL
            ):
                return False

        if len(print_legs) != len(dec_legs):
            return False
        for seq, (pl, dl) in enumerate(zip(print_legs, dec_legs)):
            if int(pl["leg_seq"]) != seq:
                return False
            pl_side = str(pl["side"]).lower()
            dl_side = str(dl["side"]).lower()
            if (
                str(pl["ticker"]),
                pl_side,
                str(pl["game_key"]),
            ) != (
                str(dl["ticker"]),
                dl_side,
                str(dl["game_key"]),
            ):
                return False
            dl_start = dl.get("game_start_ts")
            if dl_start is None or pl.get("start_ts") is None:
                return False
            if float(pl["start_ts"]) != float(dl_start):
                return False
            dl_pyes = dl.get("p_cons_yes")
            if dl_pyes is None or pl.get("p_quote") is None:
                return False
            expected_p_quote = float(dl_pyes) if dl_side == "yes" else (1.0 - float(dl_pyes))
            if abs(float(pl["p_quote"]) - expected_p_quote) > PRINT_FLOAT_TOL:
                return False
        return True

    def _reconcile_clv_prints(self, now: float) -> list[str]:
        """Backfill/complete/validate CLV prints for sent/terminal journal quotes.

        Quarantines recorded prints on full-payload validation failure or absent
        decision evidence. Returns `rfq_id`s remaining unreconciled or quarantined
        whose quote `created_ts` is older than `CLV_MISSING_PRINT_AGE_S`.
        """
        if self.clv_store is None:
            return []
        unreconciled_old: list[str] = []
        for q in self.journal.quotes_in(_CLV_RECONCILE_STATES):
            rfq_id = str(q["rfq_id"])
            existing = self.clv_store.get_print(rfq_id)
            dec_row = self.journal.decision_for_rfq(rfq_id)
            dec_legs = (dec_row or {}).get("legs") or []
            if existing is not None and existing["state"] == "quarantined":
                if now - float(q["created_ts"]) > CLV_MISSING_PRINT_AGE_S:
                    unreconciled_old.append(rfq_id)
                continue
            if dec_row is None or not dec_legs:
                if existing is not None and existing["state"] not in ("void", "quarantined"):
                    self.clv_store.quarantine_print(rfq_id, "missing_decision_evidence")
                    self.journal.event(
                        "s1_clv_print_quarantined",
                        rfq_id,
                        {
                            "rfq_id": rfq_id,
                            "reason": "missing_decision_evidence",
                            "detail": "decision row or legs absent",
                        },
                        now,
                    )
                if now - float(q["created_ts"]) > CLV_MISSING_PRINT_AGE_S:
                    unreconciled_old.append(rfq_id)
                continue
            if existing is not None and existing["state"] == "recorded":
                print_legs = self.clv_store.get_print_legs(rfq_id)
                if not self._legs_match_decision(
                    print_legs,
                    dec_legs,
                    print_row=existing,
                    quote_row=q,
                    dec_row=dec_row,
                ):
                    self.clv_store.quarantine_print(rfq_id, "payload_mismatch")
                    self.journal.event(
                        "s1_clv_print_quarantined",
                        rfq_id,
                        {
                            "rfq_id": rfq_id,
                            "reason": "payload_mismatch",
                            "detail": {
                                "print_legs": len(print_legs),
                                "decision_legs": len(dec_legs),
                            },
                        },
                        now,
                    )
                    if now - float(q["created_ts"]) > CLV_MISSING_PRINT_AGE_S:
                        unreconciled_old.append(rfq_id)
                continue
            try:
                clv_legs = []
                for leg in dec_legs:
                    side = str(leg["side"]).lower()
                    p_yes = float(leg["p_cons_yes"])
                    p_quote = p_yes if side == "yes" else (1.0 - p_yes)
                    clv_legs.append({
                        "ticker": leg["ticker"],
                        "side": side,
                        "game_key": leg["game_key"],
                        "start_ts": float(leg["game_start_ts"]),
                        "p_quote": p_quote,
                    })
                dec_ts = float(dec_row["ts"])
                dec_earliest = min(float(l["game_start_ts"]) for l in dec_legs)
                dec_minutes_out = (dec_earliest - dec_ts) / 60.0
                fair_no = (
                    float(dec_row["fair_no"])
                    if dec_row.get("fair_no") is not None
                    else float(q["fair_at_submission"])
                )
                rec_reserve = reserve_cents(fair_no, dec_minutes_out)
                if existing is not None and existing["state"] == "intent":
                    print_legs = self.clv_store.get_print_legs(rfq_id)
                    if not self._legs_match_decision(print_legs, dec_legs):
                        self.clv_store.replace_print_legs(rfq_id, clv_legs)
                        self.journal.event(
                            "s1_clv_outbox_repaired",
                            rfq_id,
                            {"rfq_id": rfq_id, "n_legs": len(clv_legs)},
                            now,
                        )
                    repaired_legs = self.clv_store.get_print_legs(rfq_id)
                    if not self._legs_match_decision(repaired_legs, dec_legs):
                        self.clv_store.quarantine_print(
                            rfq_id, "intent_repair_validation_failed"
                        )
                        self.journal.event(
                            "s1_clv_print_quarantined",
                            rfq_id,
                            {
                                "rfq_id": rfq_id,
                                "reason": "intent_repair_validation_failed",
                                "detail": {
                                    "print_legs": len(repaired_legs),
                                    "decision_legs": len(dec_legs),
                                },
                            },
                            now,
                        )
                        if now - float(q["created_ts"]) > CLV_MISSING_PRINT_AGE_S:
                            unreconciled_old.append(rfq_id)
                        continue
                    self.clv_store.update_print_send(
                        rfq_id=rfq_id,
                        quote_id=q["quote_id"],
                        band=q["band"],
                        quote_price=float(q["price"]),
                        fair_no=fair_no,
                        reserve=rec_reserve,
                        ts=dec_ts,
                        minutes_out=dec_minutes_out,
                    )
                else:
                    self.clv_store.record_print(
                        rfq_id=rfq_id,
                        quote_id=q["quote_id"],
                        band=q["band"],
                        quote_price=float(q["price"]),
                        fair_no=fair_no,
                        reserve=rec_reserve,
                        ts=dec_ts,
                        legs=clv_legs,
                        state="recorded",
                        minutes_out=dec_minutes_out,
                    )
                self.journal.event("s1_clv_reconciled", rfq_id, {"rfq_id": rfq_id}, now)
            except Exception as exc:  # noqa: BLE001
                self._log(
                    "warning",
                    "s1_clv_reconcile_failed",
                    rfq_id=rfq_id,
                    error_type=type(exc).__name__,
                )
                if now - float(q["created_ts"]) > CLV_MISSING_PRINT_AGE_S:
                    unreconciled_old.append(rfq_id)
        return unreconciled_old

    def _trip_clv_halt(self, reason: str, acct: dict, now: float) -> None:
        if self._clv_halt_tripped:
            return
        self._clv_halt_tripped = True
        self._clv_halt_reason = reason
        self._log("error", "s1_clv_auto_halt", reason=reason, accounting=acct)
        self.journal.event(
            "s1_clv_auto_halt",
            None,
            {"reason": reason, "accounting": acct},
            now,
        )
        self.engine.kill(reason, now=now)
        jpath = getattr(self.journal, "path", "")
        if jpath and jpath != ":memory:":
            jdir = os.path.dirname(os.path.abspath(jpath))
            if jdir:
                write_status_file(
                    os.path.join(jdir, "clv_halt_alert.json"),
                    {"ts": round(now, 4), "reason": reason, "accounting": acct},
                )

    def clv_sweep(self, now: float | None = None) -> int:
        """Reconcile CLV outbox, capture pregame closes, resolve started legs, and enforce CLV auto-halt."""
        if self.clv_store is None:
            return 0
        now = self._clock() if now is None else now
        unreconciled_old = self._reconcile_clv_prints(now)
        self._sync_clv_fills()
        snap = self._espn_state()
        legs_closed = 0

        for leg in self.clv_store.open_print_legs():
            if leg.get("close_status") is not None:
                continue
            rfq_id = leg["rfq_id"]
            leg_seq = int(leg["leg_seq"])
            ticker = leg["ticker"]
            side = str(leg["side"]).lower()
            game_key = leg["game_key"]
            raw_start = leg.get("start_ts")
            if raw_start is None:
                self._log(
                    "warning",
                    "s1_clv_close_missing",
                    rfq_id=rfq_id,
                    leg_seq=leg_seq,
                    ticker=ticker,
                    game_key=game_key,
                    start_ts=None,
                    reason="missing_start_ts",
                )
                self.clv_store.record_missing_close(rfq_id, leg_seq, now)
                legs_closed += 1
                continue
            start_ts = float(raw_start)
            game = snap.games.get(game_key) if snap is not None else None
            started = (game is not None and str(game.state).lower() != "pre") or now >= start_ts

            if not started:
                q_obs = self._qualify_constituents(
                    ticker, now, max_age=self.cfg.max_leg_input_age_sec
                )
                if q_obs is not None:
                    p_yes = float(q_obs["p_cons_yes"])
                    p_sel = p_yes if side == "yes" else (1.0 - p_yes)
                    self.clv_store.record_close_observation(
                        ticker,
                        side,
                        p_sel,
                        float(q_obs["conservative_ts"]),
                        bb_event=q_obs["bb_event"],
                        capture_ts=now,
                        conservative_ts=float(q_obs["conservative_ts"]),
                        newest_ts=float(q_obs["newest_ts"]),
                        n_books=int(q_obs["n_books"]),
                    )
                continue

            # Once started, NEVER read tape at or after start for a close.
            obs = self.clv_store.get_close_observation_for_game(
                ticker,
                side,
                game_key,
                start_ts=start_ts,
                max_age_s=CLOSE_MAX_AGE_S,
            )
            if obs is not None:
                self.clv_store.record_leg_close(
                    rfq_id,
                    leg_seq,
                    float(obs["p_selected"]),
                    closed_ts=now,
                    close_obs_ts=float(obs["obs_ts"]),
                )
                legs_closed += 1
                continue

            latest_for_game = self.clv_store.get_close_observation_for_game(
                ticker, side, game_key
            )
            if latest_for_game is None:
                if self.clv_store.has_close_observation(ticker, side):
                    missing_reason = "event_mismatch"
                else:
                    missing_reason = "no_obs"
            elif float(latest_for_game["obs_ts"]) >= start_ts:
                missing_reason = "obs_after_start"
            elif (
                latest_for_game.get("capture_ts") is None
                or float(latest_for_game["capture_ts"]) >= start_ts
            ):
                missing_reason = "capture_after_start"
            else:
                missing_reason = "obs_too_old"

            self._log(
                "warning",
                "s1_clv_close_missing",
                rfq_id=rfq_id,
                leg_seq=leg_seq,
                ticker=ticker,
                game_key=game_key,
                start_ts=start_ts,
                reason=missing_reason,
            )
            self.clv_store.record_missing_close(rfq_id, leg_seq, now)
            legs_closed += 1

        acct = self.clv_store.fills_accounting()
        with self.journal._lock:
            journal_fills_total = int(
                self.journal._c.execute("SELECT COUNT(*) FROM positions").fetchone()[0]
            )
        accumulated_fills = max(journal_fills_total, int(acct["fills_total"]))
        if self.clv_store.has_incomplete_filled_past_deadline(now, CLOSE_DEADLINE_S):
            self._clv_close_incomplete = True
            self.journal.event(
                "s1_clv_close_incomplete",
                None,
                {
                    "ts": now,
                    "fills_total": acct["fills_total"],
                    "journal_fills_total": journal_fills_total,
                    "legs_missing": acct["legs_missing"],
                },
                now,
            )

        halt_reason: str | None = None
        if (
            accumulated_fills >= 20
            and acct["pooled_mean_all_observed"] is not None
            and acct["pooled_mean_all_observed"] < -0.015
        ):
            halt_reason = (
                f"S1 CLV auto-halt (frozen rule: >= 20 accumulated fills): "
                f"{accumulated_fills} fills, mean leg CLV "
                f"{acct['pooled_mean_all_observed']:.4f} < -0.015"
            )
        # Records-integrity halt under prereg read bar 4, distinct from the CLV halt.
        if halt_reason is None and (
            unreconciled_old
            or (
                accumulated_fills >= 20
                and acct["pooled_mean_all_observed"] is None
                and (
                    acct["prints_quarantined"] > 0
                    or acct["fills_total"] < journal_fills_total
                    or acct["fills_unresolved"] == 0
                )
            )
        ):
            n_unrec = len(unreconciled_old) or max(
                int(acct["prints_quarantined"]),
                max(0, journal_fills_total - int(acct["fills_total"])),
                accumulated_fills,
            )
            halt_reason = f"integrity: clv_record_missing ({n_unrec} unreconciled)"

        if halt_reason is not None and not self._clv_halt_tripped:
            acct_payload = {
                **acct,
                "journal_fills_total": journal_fills_total,
                "accumulated_fills": accumulated_fills,
            }
            self._trip_clv_halt(halt_reason, acct_payload, now)

        return legs_closed

    def kill_recovery_sweep(
        self,
        now: float | None = None,
        *,
        max_rounds: int = 1,
    ) -> dict:
        """Delegate to `run_kill_recovery` preserving return shape and `kill_recovery.json`."""
        clk = self._clock if now is None else (lambda: float(now))
        return run_kill_recovery(
            self.journal,
            self.engine,
            self.client,
            clock=clk,
            max_rounds=max_rounds,
            log_fn=self._log,
        )


def _journal_execution_for_quote(journal: Journal, quote_id: str) -> dict | None:
    with journal._lock:
        row = journal._c.execute(
            "SELECT execution_id, venue_execution_id, side, price, quantity, fee_actual, ts "
            "FROM executions WHERE quote_id = ? ORDER BY ts ASC LIMIT 1",
            (quote_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def _lookup_quote_status_checked(
    client, venue_quote_id: str, log_fn, round_idx: int
) -> tuple[dict | None, Exception | None]:
    if client is None or not hasattr(client, "get_quote"):
        return None, None
    try:
        res = client.get_quote(venue_quote_id)
    except Exception as exc:  # noqa: BLE001 -- lookup failure leaves quote unresolved
        if log_fn is not None:
            log_fn(
                "warning",
                "kill_recovery_quote_lookup_failed",
                round=round_idx,
                venue_quote_id=venue_quote_id,
                error_type=type(exc).__name__,
            )
        return None, exc
    return (res if isinstance(res, dict) else None), None


def _lookup_quote_status(client, venue_quote_id: str, log_fn, round_idx: int) -> dict | None:
    res, _err = _lookup_quote_status_checked(client, venue_quote_id, log_fn, round_idx)
    return res


def _classify_quote_lookup(lookup: dict | None) -> str | None:
    if not isinstance(lookup, dict):
        return None
    status = str(lookup.get("status") or "").strip().lower()
    if (
        status in ("executed", "filled")
        or lookup.get("executed") is True
        or any(lookup.get(k) for k in ("execution_id", "order_id", "trade_id"))
    ):
        return "executed"
    if status in ("cancelled", "canceled"):
        return "cancelled"
    if status in ("expired", "closed"):
        return "expired"
    if status in ("open", "accepted", "confirmed", "active", "resting"):
        return "open"
    return None


def _clear_absent_meta(journal: Journal, qid: str) -> None:
    journal.meta_del(f"kill_recovery_absent_rounds:{qid}")
    journal.meta_del(f"kill_recovery_first_absent_ts:{qid}")
    journal.meta_del(f"send_uncertain_absent_rounds:{qid}")
    journal.meta_del(f"send_uncertain_first_absent_ts:{qid}")
    journal.meta_del(f"kill_recovery_deleted:{qid}")


def _record_absent_round(
    journal: Journal, qid: str, cur_now: float
) -> tuple[bool, int, float]:
    """Record a clean absent round and check rounds + elapsed grace from first absence."""
    rounds_key = f"kill_recovery_absent_rounds:{qid}"
    legacy_key = f"send_uncertain_absent_rounds:{qid}"
    first_ts_key = f"kill_recovery_first_absent_ts:{qid}"
    legacy_first_key = f"send_uncertain_first_absent_ts:{qid}"

    prev_rounds = int(journal.meta_get(rounds_key) or journal.meta_get(legacy_key) or 0)
    cur_rounds = prev_rounds + 1
    first_raw = journal.meta_get(first_ts_key) or journal.meta_get(legacy_first_key)
    if first_raw is None:
        first_absent_ts = float(cur_now)
        journal.meta_set(first_ts_key, str(first_absent_ts))
    else:
        first_absent_ts = float(first_raw)
    journal.meta_set(rounds_key, str(cur_rounds))
    elapsed_s = float(cur_now) - first_absent_ts
    proof_met = (
        cur_rounds >= SEND_UNCERTAIN_ABSENT_ROUNDS
        and elapsed_s >= SEND_UNCERTAIN_GRACE_S - 1e-9
    )
    return proof_met, cur_rounds, elapsed_s


def _book_execution_from_lookup(
    journal: Journal,
    engine: S1Engine,
    q: dict,
    lookup: dict,
    cur_now: float,
) -> str:
    qid = str(q["quote_id"])
    venue_exec_id, side, price, quantity, fee_actual = extract_execution_fields(lookup, q)
    res = engine.on_execution(
        qid, venue_exec_id, side, price, quantity, fee_actual, now=cur_now
    )
    if str(journal.get_quote(qid)["state"]) != Q_EXECUTED:
        journal.set_quote_state(
            qid, Q_EXECUTED, cur_now, note="kill_recovery_execution_booked"
        )
    return res


def run_kill_recovery(
    journal: Journal,
    engine: S1Engine,
    client,
    *,
    clock=time.time,
    max_rounds: int = 5,
    log_fn=None,
) -> dict:
    """Resolve killed exposure across rounds: cancel resting quotes, retry deletes on
    found-open quotes (never ACK-and-forget), verify terminal status via per-quote
    lookup or journal executions, require repeated-absence + grace for listing absence,
    count EVERY `QUOTE_RESERVED_STATES` quote as unresolved, persist `kill_recovery.json`,
    and flag `escalated` when exposure remains unresolved after `max_rounds`.
    """
    cur_now = float(clock())
    if not journal.killed:
        return {
            "killed": False,
            "ts": round(cur_now, 4),
            "reason": None,
            "cancelled": 0,
            "counts_by_state": {s: 0 for s in QUOTE_RESERVED_STATES},
            "unresolved": 0,
            "rounds": 0,
            "escalated": False,
            "resolutions": [],
        }

    reason = journal.kill_reason or "kill_recovery"
    has_client = client is not None and hasattr(client, "get_quotes")
    total_cancelled = 0
    all_resolutions: list[dict] = []
    rounds_run = 0
    counts_by_state: dict[str, int] = {s: 0 for s in QUOTE_RESERVED_STATES}
    unresolved = 0
    escalated = False

    for round_idx in range(1, max(1, int(max_rounds)) + 1):
        cur_now = float(clock())
        rounds_run = round_idx
        round_resolutions: list[dict] = []

        # 1. Cancel resting quotes (transitions SENT/ACKED/ACCEPTED/CONFIRMED -> CANCEL_PENDING).
        cancelled_round = engine.kill(reason, now=cur_now)
        total_cancelled += cancelled_round

        # 2. Fetch venue open quotes.
        open_quotes: list | None = None
        open_fetch_err: Exception | None = None
        if has_client:
            try:
                open_quotes = client.get_quotes(status="open") or []
            except Exception as exc:  # noqa: BLE001 -- resolution unproven; do not guess
                open_fetch_err = exc
                if log_fn is not None:
                    log_fn(
                        "warning",
                        "kill_recovery_fetch_failed",
                        round=round_idx,
                        fetch="open_list",
                        error_type=type(exc).__name__,
                        detail=str(exc)[:200],
                    )
                journal.event(
                    "kill_recovery_fetch_failed",
                    None,
                    {
                        "round": round_idx,
                        "fetch": "open_list",
                        "error_type": type(exc).__name__,
                        "detail": str(exc)[:200],
                    },
                    cur_now,
                )
                open_quotes = None

        open_by_vqid: dict[str, dict] = {}
        open_by_rfq: dict[str, tuple[str, dict]] = {}
        if open_quotes is not None:
            for item in open_quotes:
                if not isinstance(item, dict):
                    continue
                vqid = str(item.get("id") or item.get("quote_id") or "")
                rid = str(item.get("rfq_id") or "")
                if vqid:
                    open_by_vqid[vqid] = item
                if rid and vqid:
                    open_by_rfq[rid] = (vqid, item)

        executed_fetched = False
        executed_fetch_err: Exception | None = None
        executed_by_vqid: dict[str, dict] = {}
        executed_by_rfq: dict[str, dict] = {}

        def _ensure_executed_fetched() -> bool:
            nonlocal executed_fetched, executed_fetch_err
            if executed_fetched:
                return executed_fetch_err is None
            executed_fetched = True
            if not has_client:
                executed_fetch_err = RuntimeError("no_client_get_quotes")
                return False
            try:
                ex_rows = client.get_quotes(status="executed") or []
            except Exception as exc:  # noqa: BLE001 -- failed fetch is UNKNOWN, never absence
                executed_fetch_err = exc
                if log_fn is not None:
                    log_fn(
                        "warning",
                        "kill_recovery_fetch_failed",
                        round=round_idx,
                        fetch="executed_list",
                        error_type=type(exc).__name__,
                        detail=str(exc)[:200],
                    )
                return False
            for ex_item in ex_rows:
                if not isinstance(ex_item, dict):
                    continue
                ex_vid = str(ex_item.get("id") or ex_item.get("quote_id") or "")
                ex_rid = str(ex_item.get("rfq_id") or "")
                ex_st = str(ex_item.get("status") or "").strip().lower()
                if ex_vid and ex_vid not in open_by_vqid and ex_st in ("", "executed", "filled"):
                    executed_by_vqid[ex_vid] = ex_item
                if ex_rid and ex_rid not in open_by_rfq and ex_st in ("", "executed", "filled"):
                    executed_by_rfq[ex_rid] = ex_item
            return True

        def _record_quote_fetch_failed(
            qid: str, rid: str, vqid_s: str, which_fetch: str, exc: Exception
        ) -> None:
            journal.event(
                "kill_recovery_fetch_failed",
                rid,
                {
                    "round": round_idx,
                    "quote_id": qid,
                    "rfq_id": rid,
                    "venue_quote_id": vqid_s or None,
                    "fetch": which_fetch,
                    "error_type": type(exc).__name__,
                    "detail": str(exc)[:200],
                },
                cur_now,
            )
            round_resolutions.append({
                "quote_id": qid,
                "rfq_id": rid,
                "venue_quote_id": vqid_s or None,
                "resolution": "fetch_failed",
                "fetch": which_fetch,
                "error": type(exc).__name__,
            })

        # 3. Reconcile EVERY quote in QUOTE_RESERVED_STATES.
        for q in journal.quotes_in(QUOTE_RESERVED_STATES):
            qid = str(q["quote_id"])
            rid = str(q["rfq_id"])
            state = str(q["state"])
            vqid = q.get("venue_quote_id")
            vqid_s = str(vqid) if vqid else ""

            # (a)/(b) Local journal execution evidence always wins and transitions to Q_EXECUTED.
            j_exec = _journal_execution_for_quote(journal, qid)
            if j_exec is not None:
                journal.set_quote_state(
                    qid, Q_EXECUTED, cur_now, note="kill_recovery_journal_execution"
                )
                _clear_absent_meta(journal, qid)
                journal.event(
                    "s1_kill_recovery_resolved",
                    rid,
                    {
                        "quote_id": qid,
                        "venue_quote_id": vqid_s or None,
                        "resolution": "executed_from_journal",
                        "execution_id": j_exec["execution_id"],
                    },
                    cur_now,
                )
                round_resolutions.append({
                    "quote_id": qid,
                    "rfq_id": rid,
                    "venue_quote_id": vqid_s or None,
                    "resolution": "executed_from_journal",
                    "execution_id": j_exec["execution_id"],
                })
                continue

            if open_quotes is None:
                if open_fetch_err is not None:
                    _record_quote_fetch_failed(qid, rid, vqid_s, "open_list", open_fetch_err)
                continue

            is_open = (bool(vqid_s) and vqid_s in open_by_vqid) or (
                not vqid_s and rid in open_by_rfq
            )
            if is_open:
                if not vqid_s:
                    vqid_s = open_by_rfq[rid][0]
                _clear_absent_meta(journal, qid)

                delete_err: Exception | None = None
                if engine.armed:
                    try:
                        engine.transport.delete_quote(vqid_s)
                    except Exception as exc:  # noqa: BLE001
                        delete_err = exc
                    else:
                        journal.meta_set(f"kill_recovery_deleted:{qid}", vqid_s)

                # Never mark ACKED-and-forget; stay in Q_CANCEL_PENDING (reserved) until
                # terminal evidence confirms cancellation, expiry, or execution.
                if state != Q_CANCEL_PENDING or not q.get("venue_quote_id"):
                    note = (
                        f"kill_recovery_delete_failed: {type(delete_err).__name__}"
                        if delete_err is not None
                        else "kill_recovery_delete_attempted"
                    )
                    journal.set_quote_state(
                        qid,
                        Q_CANCEL_PENDING,
                        cur_now,
                        note=note,
                        venue_quote_id=vqid_s,
                    )

                lookup, lookup_err = _lookup_quote_status_checked(
                    client, vqid_s, log_fn, round_idx
                )
                if lookup_err is not None:
                    _record_quote_fetch_failed(qid, rid, vqid_s, "per_quote_lookup", lookup_err)
                    continue
                kind = _classify_quote_lookup(lookup)
                if kind == "executed":
                    exec_res = _book_execution_from_lookup(
                        journal, engine, q, lookup, cur_now
                    )
                    journal.event(
                        "s1_kill_recovery_resolved",
                        rid,
                        {
                            "quote_id": qid,
                            "venue_quote_id": vqid_s,
                            "resolution": "executed_booked",
                            "engine_result": exec_res,
                        },
                        cur_now,
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "executed_booked",
                        "engine_result": exec_res,
                    })
                elif kind == "cancelled":
                    engine.on_cancel_ack(qid, now=cur_now)
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "venue_cancelled",
                    })
                elif kind == "expired":
                    journal.set_quote_state(
                        qid, Q_EXPIRED, cur_now, note="kill_recovery_venue_expired"
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "venue_expired",
                    })
                elif delete_err is not None:
                    if log_fn is not None:
                        log_fn(
                            "warning",
                            "kill_recovery_delete_retry_failed",
                            quote_id=qid,
                            venue_quote_id=vqid_s,
                            error_type=type(delete_err).__name__,
                        )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "cancel_retry_failed",
                        "error": type(delete_err).__name__,
                    })
                else:
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "cancel_retried",
                    })
                continue

            # Not in open listing: check per-quote lookup first if venue_quote_id is known.
            if vqid_s:
                lookup, lookup_err = _lookup_quote_status_checked(
                    client, vqid_s, log_fn, round_idx
                )
                if lookup_err is not None:
                    _record_quote_fetch_failed(qid, rid, vqid_s, "per_quote_lookup", lookup_err)
                    continue
                kind = _classify_quote_lookup(lookup)
                if kind == "executed":
                    _clear_absent_meta(journal, qid)
                    exec_res = _book_execution_from_lookup(
                        journal, engine, q, lookup, cur_now
                    )
                    journal.event(
                        "s1_kill_recovery_resolved",
                        rid,
                        {
                            "quote_id": qid,
                            "venue_quote_id": vqid_s,
                            "resolution": "executed_booked",
                            "engine_result": exec_res,
                        },
                        cur_now,
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "executed_booked",
                        "engine_result": exec_res,
                    })
                    continue
                if kind == "cancelled":
                    _clear_absent_meta(journal, qid)
                    if state == Q_CANCEL_PENDING:
                        engine.on_cancel_ack(qid, now=cur_now)
                    else:
                        journal.set_quote_state(
                            qid, Q_CANCELLED, cur_now, note="kill_recovery_venue_cancelled"
                        )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "venue_cancelled",
                    })
                    continue
                if kind == "expired":
                    _clear_absent_meta(journal, qid)
                    journal.set_quote_state(
                        qid, Q_EXPIRED, cur_now, note="kill_recovery_venue_expired"
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "venue_expired",
                    })
                    continue
                if kind == "open":
                    _clear_absent_meta(journal, qid)
                    if engine.armed:
                        try:
                            engine.transport.delete_quote(vqid_s)
                        except Exception as exc:  # noqa: BLE001
                            round_resolutions.append({
                                "quote_id": qid,
                                "rfq_id": rid,
                                "venue_quote_id": vqid_s,
                                "resolution": "cancel_retry_failed",
                                "error": type(exc).__name__,
                            })
                            continue
                    if state != Q_CANCEL_PENDING:
                        journal.set_quote_state(
                            qid,
                            Q_CANCEL_PENDING,
                            cur_now,
                            note="kill_recovery_lookup_open_delete_attempted",
                        )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "cancel_retried",
                    })
                    continue

                # Any cancellation or absent-proof path requires a SUCCESSFUL executed-list
                # fetch showing no execution for the quote.
                if not _ensure_executed_fetched():
                    assert executed_fetch_err is not None
                    _record_quote_fetch_failed(
                        qid, rid, vqid_s, "executed_list", executed_fetch_err
                    )
                    continue

                ex_row = executed_by_vqid.get(vqid_s) or executed_by_rfq.get(rid)
                if ex_row is not None:
                    _clear_absent_meta(journal, qid)
                    exec_res = _book_execution_from_lookup(
                        journal, engine, q, ex_row, cur_now
                    )
                    journal.event(
                        "s1_kill_recovery_resolved",
                        rid,
                        {
                            "quote_id": qid,
                            "venue_quote_id": vqid_s,
                            "resolution": "executed_booked",
                            "engine_result": exec_res,
                        },
                        cur_now,
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "executed_booked",
                        "engine_result": exec_res,
                    })
                    continue

                # A successful delete followed by open/executed fetches showing the quote
                # no longer open and not executed is terminal cancellation evidence.
                if journal.meta_get(f"kill_recovery_deleted:{qid}") == vqid_s:
                    _clear_absent_meta(journal, qid)
                    if state == Q_CANCEL_PENDING:
                        engine.on_cancel_ack(qid, now=cur_now)
                    else:
                        journal.set_quote_state(
                            qid, Q_CANCELLED, cur_now, note="kill_recovery_deleted_not_open"
                        )
                    journal.event(
                        "s1_kill_recovery_resolved",
                        rid,
                        {
                            "quote_id": qid,
                            "venue_quote_id": vqid_s,
                            "resolution": "deleted_and_not_open",
                        },
                        cur_now,
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "deleted_and_not_open",
                    })
                    continue

                # Repeated-absence-plus-grace for any reserved state with a venue id.
                proof_met, cur_rounds, elapsed_s = _record_absent_round(journal, qid, cur_now)
                if proof_met:
                    if state == Q_CANCEL_PENDING:
                        engine.on_cancel_ack(qid, now=cur_now)
                    else:
                        journal.set_quote_state(
                            qid,
                            Q_CANCELLED,
                            cur_now,
                            note="kill_recovery_absent_past_grace",
                        )
                    _clear_absent_meta(journal, qid)
                    journal.event(
                        "s1_kill_recovery_resolved",
                        rid,
                        {
                            "quote_id": qid,
                            "venue_quote_id": vqid_s,
                            "resolution": "absent_past_grace",
                            "absent_rounds": cur_rounds,
                            "elapsed_s": round(elapsed_s, 2),
                        },
                        cur_now,
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "absent_past_grace",
                        "absent_rounds": cur_rounds,
                        "elapsed_s": round(elapsed_s, 2),
                    })
                else:
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": vqid_s,
                        "resolution": "absent_pending",
                        "absent_rounds": cur_rounds,
                        "elapsed_s": round(elapsed_s, 2),
                    })
                continue

            # No venue_quote_id: Q_SEND_UNCERTAIN uses repeated-absence-plus-grace by rfq_id;
            # other states without venue evidence remain unresolved/escalated.
            if state == Q_SEND_UNCERTAIN:
                if not _ensure_executed_fetched():
                    assert executed_fetch_err is not None
                    _record_quote_fetch_failed(
                        qid, rid, "", "executed_list", executed_fetch_err
                    )
                    continue
                ex_row = executed_by_rfq.get(rid)
                if ex_row is not None:
                    _clear_absent_meta(journal, qid)
                    exec_res = _book_execution_from_lookup(
                        journal, engine, q, ex_row, cur_now
                    )
                    journal.event(
                        "s1_kill_recovery_resolved",
                        rid,
                        {
                            "quote_id": qid,
                            "venue_quote_id": None,
                            "resolution": "executed_booked",
                            "engine_result": exec_res,
                        },
                        cur_now,
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "venue_quote_id": None,
                        "resolution": "executed_booked",
                        "engine_result": exec_res,
                    })
                    continue

                proof_met, cur_rounds, elapsed_s = _record_absent_round(journal, qid, cur_now)
                if proof_met:
                    journal.set_quote_state(
                        qid,
                        Q_UNSENT,
                        cur_now,
                        note="send_uncertain_absent_on_venue",
                    )
                    _clear_absent_meta(journal, qid)
                    journal.event(
                        "s1_send_uncertain_resolved",
                        rid,
                        {
                            "quote_id": qid,
                            "resolution": "absent_on_venue",
                            "absent_rounds": cur_rounds,
                            "elapsed_s": round(elapsed_s, 2),
                        },
                        cur_now,
                    )
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "resolution": "absent_on_venue",
                        "absent_rounds": cur_rounds,
                        "elapsed_s": round(elapsed_s, 2),
                    })
                else:
                    round_resolutions.append({
                        "quote_id": qid,
                        "rfq_id": rid,
                        "resolution": "absent_pending",
                        "absent_rounds": cur_rounds,
                        "elapsed_s": round(elapsed_s, 2),
                    })
            else:
                round_resolutions.append({
                    "quote_id": qid,
                    "rfq_id": rid,
                    "state": state,
                    "resolution": "no_venue_evidence",
                })

        all_resolutions.extend(round_resolutions)

        # 4. Recount EVERY reserved state, resume sends ONLY if unresolved == 0,
        #    persist kill_recovery.json, and journal sweep event.
        counts_by_state = {s: 0 for s in QUOTE_RESERVED_STATES}
        for q in journal.quotes_in(QUOTE_RESERVED_STATES):
            st = str(q["state"])
            counts_by_state[st] = counts_by_state.get(st, 0) + 1
        unresolved = sum(counts_by_state.values())
        if unresolved == 0 and journal.meta_get("sends_paused") is not None:
            engine.resume_sends(now=cur_now)

        done = unresolved == 0
        escalated = (not done) and (round_idx == int(max_rounds) or not has_client)

        file_payload = {
            "ts": round(cur_now, 4),
            "reason": reason,
            "counts_by_state": counts_by_state,
            "unresolved": unresolved,
            "round": round_idx,
            "escalated": escalated,
            "resolutions": list(all_resolutions),
        }
        jpath = getattr(journal, "path", "")
        if jpath and jpath != ":memory:":
            jdir = os.path.dirname(os.path.abspath(jpath))
            if jdir:
                write_status_file(os.path.join(jdir, "kill_recovery.json"), file_payload)
        journal.event(
            "kill_recovery_sweep",
            None,
            {
                "reason": reason,
                "round": round_idx,
                "cancelled": cancelled_round,
                "counts_by_state": counts_by_state,
                "unresolved": unresolved,
                "escalated": escalated,
                "resolutions": round_resolutions,
            },
            cur_now,
        )
        if done or not has_client:
            break

    return {
        "killed": True,
        "cancelled": total_cancelled,
        "ts": round(cur_now, 4),
        "reason": reason,
        "counts_by_state": counts_by_state,
        "unresolved": unresolved,
        "rounds": rounds_run,
        "escalated": escalated,
        "resolutions": all_resolutions,
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Live runner for OPS-225 S1 wide-window arm")
    p.add_argument("--env", choices=("production", "demo"), required=True,
                   help="Kalshi environment (required).")
    p.add_argument("--arm", action="store_true",
                   help="Arm live quote sending; omit for observation mode.")
    p.add_argument("--journal", default=DEFAULT_S1_JOURNAL_PATH,
                   help="SQLite journal path (outside repo, S1 state dir).")
    p.add_argument("--funnel", default=None,
                   help="Shadow SQLite funnel path (default: funnel.sqlite3 next to journal).")
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH,
                   help="BestBook live normalized JSONL tape path.")
    p.add_argument("--log", default=None,
                   help="JSONL runner log path (default: runner.log next to journal).")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    journal_path = os.path.expanduser(args.journal)
    journal_dir = os.path.dirname(os.path.abspath(journal_path))
    funnel_path = os.path.expanduser(args.funnel) if args.funnel else os.path.join(
        journal_dir, "funnel.sqlite3"
    )
    clv_path = os.path.join(journal_dir, "s1_clv.sqlite3")
    status_path = os.path.join(journal_dir, "runner_status.json")
    tape_path = os.path.expanduser(args.tape)
    log_path = os.path.expanduser(args.log) if args.log else os.path.join(
        journal_dir, "runner.log"
    )
    os.makedirs(journal_dir, exist_ok=True)
    log_stream = open(os.devnull, "w", encoding="utf-8") if log_path else None
    logger = JsonLineLogger(log_path, stream=log_stream)

    # (1) Verify frozen manifest before anything else.
    if not manifest.verify():
        logger.log("error", "manifest_failed", message="MANIFEST DRIFT")
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 1

    # (2) Load credentials into memory only.
    try:
        key_id, pem_bytes = load_kalshi_credentials(args.env)
    except Exception as exc:  # noqa: BLE001
        logger.log("error", "credentials_failed", env=args.env, error_type=type(exc).__name__)
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 1

    # Open journal and check kill switch BEFORE arming the loop.
    journal = Journal(journal_path)
    cfg = s1_candidate_config()
    risk_cfg = s1_risk_config()
    if journal.killed:
        if not args.arm:
            logger.log(
                "warning", "journal_killed",
                env=args.env, journal=journal_path, reason=journal.kill_reason,
            )
            reserved_quotes = journal.quotes_in(QUOTE_RESERVED_STATES)
            if reserved_quotes:
                logger.log(
                    "warning",
                    "startup_killed_unarmed_reserved",
                    env=args.env,
                    journal=journal_path,
                    reserved_count=len(reserved_quotes),
                )
            journal.close()
            logger.close()
            if log_stream is not None:
                log_stream.close()
            return 0
        if args.env == "production":
            os.environ[PROD_QUOTES_ARM_ENV] = "1"
            os.environ[ENABLE_ENV_FLAG] = "1"
        else:
            os.environ[ENABLE_ENV_FLAG] = "1"
        client, _ws_env = _build_client(args.env, True, key_id, pem_bytes)
        rfq_cache: dict[str, dict] = {}
        transport = KalshiRFQTransport(client, rfq_meta=rfq_cache.get)
        engine = S1Engine(
            journal,
            cfg=cfg,
            risk_cfg=risk_cfg,
            transport=transport,
            armed=True,
            env=os.environ,
        )
        recovery = run_kill_recovery(
            journal,
            engine,
            client,
            clock=time.time,
            log_fn=logger.log,
        )
        logger.log(
            "warning",
            "startup_kill_recovery",
            env=args.env,
            journal=journal_path,
            **recovery,
        )
        journal.close()
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 0

    # (3) Set arm flags ONLY when explicitly armed.
    if args.env == "production" and args.arm:
        os.environ[PROD_QUOTES_ARM_ENV] = "1"
        os.environ[ENABLE_ENV_FLAG] = "1"
    elif args.env == "demo" and args.arm:
        os.environ[ENABLE_ENV_FLAG] = "1"

    # (4) Construct client, transport, S1Engine, tape, ESPN poller, CLV store.
    client, ws_env = _build_client(args.env, bool(args.arm), key_id, pem_bytes)
    rfq_cache: dict[str, dict] = {}
    transport = KalshiRFQTransport(client, rfq_meta=rfq_cache.get)
    engine = S1Engine(
        journal,
        cfg=cfg,
        risk_cfg=risk_cfg,
        transport=transport,
        armed=bool(args.arm),
        env=os.environ,
    )

    tape = TapeConsensus(tape_path)
    espn = EspnGameStatePoller(
        leagues=("nba",),
        poll_interval_sec=ESPN_POLL_INTERVAL_S,
        fetcher=fetch_espn_json,
    )
    espn.poll_once()
    espn.start()

    funnel: FunnelWriter | None = None
    try:
        funnel_store = FunnelStore(funnel_path, defer_commits=True)
        funnel = FunnelWriter(funnel_store)
    except Exception as exc:  # noqa: BLE001
        logger.log("warning", "funnel_disabled", op="init", error_type=type(exc).__name__, detail=str(exc)[:200])
        funnel = None

    clv_store = ClvStore(clv_path)
    fee_reconciler = FeeReconciler(journal, cfg)
    known_rfqs = KnownRFQSet()
    for q in journal.quotes_in(_RESTING_STATES):
        if q.get("rfq_id"):
            known_rfqs.add(str(q["rfq_id"]))
    metrics = MetricsRecorder()
    schedule_cache = GameScheduleCache()
    schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))

    runner = S1Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=espn.snapshot,
        client=client,
        transport=transport,
        rfq_cache=rfq_cache,
        cfg=cfg,
        log_fn=logger.log,
        funnel=funnel,
        fee_reconciler=fee_reconciler,
        known_rfqs=known_rfqs,
        metrics=metrics,
        funnel_retention=True,
        clv_store=clv_store,
    )

    # (6) Startup summary.
    logger.log(
        "info", "startup",
        arm="ops225_s1",
        env=args.env,
        mode="armed" if engine.armed else "observation",
        journal=journal_path,
        tape=tape_path,
        clv_store=clv_path,
        manifest="OK",
        candidate_config=cfg.as_dict(),
        risk_config=risk_cfg.as_dict(),
    )

    ev_queue = S1DeadlineEventQueue(maxsize=WS_EVENT_QUEUE_MAXSIZE)
    prefilter = WSEventPrefilter(
        ev_queue,
        known_rfqs,
        log_fn=logger.log,
        schedule_cache=schedule_cache,
        admission_cfg=cfg,
    )
    private_key = load_private_key(pem_bytes)
    stream = KalshiRFQStream(ws_env, key_id, private_key, prefilter)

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
    next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S
    next_reconcile = now + REST_RECONCILE_INTERVAL_S
    next_clv_sweep = now + CLV_SWEEP_INTERVAL_S
    next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S
    next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S
    next_status = now + STATUS_INTERVAL_S
    next_counters = now + COUNTER_LOG_INTERVAL_S
    funnel_flush_enabled = funnel is not None
    status_enabled = True
    last_expired_shed = 0
    last_kill_recovery = runner.kill_recovery_sweep(now)
    exit_code = 0

    def _drain_metrics_and_persist(cur_now: float, *, include_partial: bool) -> None:
        nonlocal last_expired_shed
        cur_shed = ev_queue.expired_shed
        delta = cur_shed - last_expired_shed
        last_expired_shed = cur_shed
        if delta > 0:
            metrics.record_expired(delta)
        before_minute = None if include_partial else (int(cur_now // 60) * 60)
        adm_counts = prefilter.drain_admission_counts(before_minute=before_minute)
        for m_ts, counts in sorted(adm_counts.items()):
            metrics.record_admission_counts(m_ts, counts)
        if funnel_flush_enabled and runner._funnel_enabled and funnel is not None:
            metric_minutes = metrics.drain_minutes(before_minute=before_minute)
            for m_ts, payload in sorted(metric_minutes.items()):
                funnel.record_metrics(m_ts, payload)

    try:
        while not stop_requested:
            try:
                typ, msg, recv_ts, meta = ev_queue.get(timeout=0.02)
                runner.handle_event(
                    typ,
                    msg,
                    received_ts=recv_ts,
                    admission=meta or None,
                    received_mono=(meta or {}).get("receipt_mono"),
                )
                drained = 0
                while not stop_requested and drained < DRAIN_MAX_EVENTS:
                    try:
                        typ, msg, recv_ts, meta = ev_queue.get(timeout=0)
                    except queue.Empty:
                        break
                    runner.handle_event(
                        typ,
                        msg,
                        received_ts=recv_ts,
                        admission=meta or None,
                        received_mono=(meta or {}).get("receipt_mono"),
                    )
                    drained += 1
            except queue.Empty:
                pass

            now = time.time()
            if now >= next_tape:
                tape.poll()
                next_tape = now + TAPE_POLL_INTERVAL_S
            if now >= next_sched_cache:
                schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))
                next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S
            if now >= next_tick:
                engine.tick(now)
                runner._check_429()
                next_tick = now + ENGINE_TICK_INTERVAL_S
            if now >= next_fair:
                runner.fair_update_sweep(now)
                runner.funnel_sweep(now)
                next_fair = now + FAIR_SWEEP_INTERVAL_S
            if now >= next_fee_reconcile:
                runner.fee_reconcile_sweep(now)
                next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S
            if now >= next_reconcile:
                runner.reconcile_rest(now, ws_connects=stream.connects)
                next_reconcile = now + REST_RECONCILE_INTERVAL_S
            if now >= next_clv_sweep:
                runner.clv_sweep(now)
                last_kill_recovery = runner.kill_recovery_sweep(now)
                next_clv_sweep = now + CLV_SWEEP_INTERVAL_S
            if funnel_flush_enabled and runner._funnel_enabled and now >= next_funnel_flush:
                funnel_flush_enabled = flush_prefilter_minutes(
                    prefilter, funnel, now=now, include_partial=False, log_fn=logger.log,
                )
                _drain_metrics_and_persist(now, include_partial=False)
                next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S
            if funnel_flush_enabled:
                runner.flush_funnel()
            if status_enabled and now >= next_status:
                try:
                    write_status_file(status_path, {
                        "ts": round(now, 4),
                        "arm": "ops225_s1",
                        "candidate_id": S1_CANDIDATE_ID,
                        "env": args.env,
                        "mode": "armed" if engine.armed else "observation",
                        "pid": os.getpid(),
                        "ws_connects": stream.connects,
                        "decisions_total": journal.count_decisions(),
                        "quotes_sent": runner.counters["quotes_sent"],
                        "executions": runner.counters["executions"],
                        "rfqs_seen": runner.counters["rfqs_seen"],
                        "queue_depth": ev_queue.qsize(),
                        "ws_dropped": prefilter.total_dropped,
                        "ws_ignored_created": prefilter.ignored_created,
                        "settling": metrics.snapshot(),
                        "clv": clv_store.summary(),
                        "clv_halt_tripped": runner._clv_halt_tripped,
                        "clv_halt_reason": runner._clv_halt_reason,
                        "clv_close_incomplete": runner._clv_close_incomplete,
                        "kill_recovery": last_kill_recovery,
                        "killed": journal.killed,
                        "kill_reason": journal.kill_reason,
                    })
                except Exception as exc:  # noqa: BLE001
                    status_enabled = False
                    logger.log(
                        "warning", "status_file_disabled",
                        error_type=type(exc).__name__, detail=str(exc)[:200],
                    )
                next_status = now + STATUS_INTERVAL_S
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
            n = runner.cancel_all_resting("runner_shutdown")
            logger.log("info", "shutdown_cancel_sweep", cancelled=n)
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "shutdown_cancel_error", error_type=type(exc).__name__)
        stream.stop()
        espn.stop()
        end_now = time.time()
        _drain_metrics_and_persist(end_now, include_partial=True)
        if funnel_flush_enabled and runner._funnel_enabled and funnel is not None:
            funnel_flush_enabled = flush_prefilter_minutes(
                prefilter, funnel, now=end_now, include_partial=True, log_fn=logger.log,
            )
        if funnel_flush_enabled:
            runner.flush_funnel()
        if funnel is not None:
            try:
                funnel.close()
            except Exception as exc:  # noqa: BLE001
                logger.log("warning", "funnel_close_error", error_type=type(exc).__name__)
        clv_store.close()
        journal.close()
        logger.log("info", "shutdown", exit_code=exit_code, ws_connects=stream.connects, **runner.counters)
        logger.close()
        if log_stream is not None:
            log_stream.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
