"""
OPS-226 S2 live/test runner (`s2_runner.py`).

Own state dir (`~/workspace/beezy/mak02-participation-s2`), own journal, own
`S2RiskLedger`, own funnel partition, own CLV store, own status/alert/log files.
Shares the frozen admission/scheduling/funnel layer (`admission.py`, `funnel.py`,
`consensus_tape.py`, `runner.py` helpers) by import. Never touches control or S1
state directories, and installs/starts NO systemd unit.

Refuses to arm (fail hard, recorded) while any PROBE_PENDING gate is unconfirmed
if `cfg.require_probe_confirmation` is True (default True).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import queue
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
from consensus_tape import DEFAULT_TAPE_PATH, TapeConsensus        # noqa: E402
from engine import ENABLE_ENV_FLAG                                 # noqa: E402
from fee_reconcile import FeeReconciler                            # noqa: E402
from funnel import FunnelStore, FunnelWriter                       # noqa: E402
from journal import (                                              # noqa: E402
    Journal,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_DECLINED,
    Q_EXECUTED,
    Q_EXPIRED,
    Q_INTENT,
    Q_SEND_UNCERTAIN,
    Q_SENT,
    Q_UNSENT,
)
from kalshi_transport import KalshiRFQTransport                    # noqa: E402
from mlb.execution.kalshi.client import (                          # noqa: E402
    PROD_QUOTES_ARM_ENV,
    load_private_key,
)
from mlb.execution.kalshi.espn_tipoff import EspnGameStatePoller    # noqa: E402
from mlb.execution.kalshi.rfq_client import KalshiRFQStream        # noqa: E402
from runner import (                                               # noqa: E402
    COUNTER_LOG_INTERVAL_S,
    DRAIN_MAX_EVENTS,
    ENGINE_TICK_INTERVAL_S,
    ESPN_POLL_INTERVAL_S,
    FAIR_SWEEP_INTERVAL_S,
    FEE_RECONCILE_INTERVAL_S,
    FUNNEL_FLUSH_INTERVAL_S,
    JsonLineLogger,
    KnownRFQSet,
    MetricsRecorder,
    ParticipationRunner,
    REST_RECONCILE_INTERVAL_S,
    RateLimitStop,
    SCHED_CACHE_REFRESH_INTERVAL_S,
    STATUS_INTERVAL_S,
    TAPE_POLL_INTERVAL_S,
    WS_EVENT_QUEUE_MAXSIZE,
    WSEventPrefilter,
    _RESTING_STATES,
    _build_client,
    bb_event_to_game_key,
    build_schedule_mapping,
    extract_execution_fields,
    fetch_espn_json,
    flush_prefilter_minutes,
    map_espn_status,
    parse_rfq_msg,
    write_status_file,
)
from s2_clv import (                                               # noqa: E402
    CLOSE_DEADLINE_S,
    CLOSE_MAX_AGE_S,
    PRINT_INTENT,
    PRINT_QUARANTINED,
    PRINT_UNRECONCILED,
    PRINT_VALID,
    S2ClvStore,
    normalize_event_id,
)
from s2_config import (                                            # noqa: E402
    S2Config,
    S2_CANDIDATE_ID,
    S2_STATE_DIR,
    default_s2_config,
    reserve_cents,
    s2_candidate_config,
)
from s2_decide import (                                            # noqa: E402
    S2Decision,
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_KILLED,
    S2_LEG_BUILD_FAILED,
    S2_QUOTES_STOPPED,
    S2_STALE_INPUT,
)
from s2_engine import (                                            # noqa: E402
    PROBE_PENDING,
    PROBE_PENDING_MARKERS,
    S2Engine,
    S2ProbePendingError,
    _write_alert_file,
)
from secrets_loader import load_kalshi_credentials                 # noqa: E402

CLV_SWEEP_INTERVAL_S = 15.0
CLV_MISSING_PRINT_AGE_S = 120.0
DEFAULT_S2_JOURNAL_PATH = os.path.expanduser(os.path.join(S2_STATE_DIR, "journal.sqlite3"))

_CLV_RECONCILE_STATES = (
    Q_SENT,
    Q_CANCEL_PENDING,
    Q_CANCELLED,
    Q_EXPIRED,
    Q_DECLINED,
    Q_EXECUTED,
    Q_SEND_UNCERTAIN,
    "acked",
    "accepted",
    "confirmed",
)


class S2Runner(ParticipationRunner):
    """ParticipationRunner subclass for OPS-226 S2."""

    def __init__(
        self,
        *args,
        s2_cfg: S2Config | None = None,
        clv_store: S2ClvStore | None = None,
        mono_clock=time.monotonic,
        **kwargs,
    ):
        self.s2_cfg = default_s2_config() if s2_cfg is None else s2_cfg
        if "cfg" not in kwargs or kwargs["cfg"] is None:
            kwargs["cfg"] = s2_candidate_config(self.s2_cfg)
        super().__init__(*args, **kwargs)
        self.clv_store = clv_store
        self._mono_clock = mono_clock
        self._clv_halt_tripped = False
        self._clv_halt_reason: str | None = None
        self._clv_close_incomplete = False
        self._accept_mono: dict[str, float] = {}
        self._pinned_constituents: dict[str, dict] = {}

    def _qualify_constituents(
        self,
        ticker: str,
        now: float,
        *,
        max_age: float | None = None,
    ) -> dict | None:
        cons = self.tape.leg_constituents(ticker)
        if cons is None:
            return None
        bound = self.s2_cfg.max_leg_staleness_s if max_age is None else float(max_age)
        qualifying: list[dict] = []
        for b in cons["books"]:
            age_a = now - float(b["ts_a"])
            age_b = now - float(b["ts_b"])
            if 0.0 <= age_a <= bound + 1e-9 and 0.0 <= age_b <= bound + 1e-9:
                qualifying.append(b)
        if len(qualifying) < self.s2_cfg.min_books_per_leg:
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

    def _build_leg_inputs_partial(
        self,
        raw_legs: list[dict],
        snap,
        *,
        now: float,
    ) -> tuple[list[S2LegInput], dict[str, int], bool]:
        """Build `S2LegInput` list preserving partial legs/timing even if some legs fail.

        Returns `(built_legs, book_counts_by_ticker, all_complete)`.
        """
        built: list[S2LegInput] = []
        book_counts: dict[str, int] = {}
        all_complete = True
        for raw_leg in raw_legs:
            ticker = str(raw_leg["market_ticker"])
            side = str(raw_leg["side"]).lower()
            cons = self.tape.leg_constituents(ticker)
            if cons is None:
                all_complete = False
                continue
            # Also try strict qualification for pinned pricing
            q_detail = self._qualify_constituents(ticker, now)
            bb_event = str(cons["bb_event"])
            game_key = bb_event_to_game_key(bb_event)
            if not game_key:
                all_complete = False
                continue
            gs = snap.games.get(game_key) if snap is not None else None
            start_ts = float(gs.start_ts) if (gs is not None and gs.start_ts) else None
            status = map_espn_status(gs.state) if gs is not None else "unknown"
            player_norm = self.tape.player_for(ticker)

            if q_detail is None:
                # Preserve partial leg identity & timing if available, while flagging incomplete
                valid_books = [
                    b for b in cons["books"]
                    if 0.0 <= (now - float(b["ts_a"])) <= self.s2_cfg.max_leg_staleness_s + 1e-9
                    and 0.0 <= (now - float(b["ts_b"])) <= self.s2_cfg.max_leg_staleness_s + 1e-9
                ]
                n_books = len(valid_books)
                if valid_books:
                    p_cons = float(statistics.median(float(b["fair"]) for b in valid_books))
                    src_ts = float(min(min(float(b["ts_a"]), float(b["ts_b"])) for b in valid_books))
                else:
                    p_cons = float(statistics.median(float(b["fair"]) for b in cons["books"])) if cons["books"] else 0.5
                    src_ts = float(min(min(float(b["ts_a"]), float(b["ts_b"])) for b in cons["books"])) if cons["books"] else 0.0
                book_counts[ticker] = n_books
                built.append(S2LegInput(
                    ticker=ticker,
                    side=side,
                    sport="nba",
                    game_key=game_key,
                    p_cons_yes=p_cons,
                    source_ts=src_ts,
                    game_start_ts=start_ts,
                    game_status=status,
                    player_norm=player_norm,
                    event_ticker=raw_leg.get("event_ticker") or None,
                    n_books=n_books,
                ))
                if gs is None or start_ts is None:
                    all_complete = False
                continue

            if gs is None or start_ts is None:
                all_complete = False
            book_counts[ticker] = int(q_detail["n_books"])
            built.append(S2LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=float(q_detail["p_cons_yes"]),
                source_ts=float(q_detail["conservative_ts"]),
                game_start_ts=start_ts,
                game_status=status,
                player_norm=player_norm,
                event_ticker=raw_leg.get("event_ticker") or None,
                n_books=int(q_detail["n_books"]),
            ))

        if len(built) != len(raw_legs):
            all_complete = False
        return built, book_counts, all_complete

    def _record_abstain_with_funnel(
        self,
        *,
        parsed: dict,
        raw_legs: list[dict],
        snap,
        received_ts: float | None,
        entry_ts: float,
        latency_base: float,
        admission: dict | None,
        leg_inputs: list[S2LegInput],
        decision: S2Decision,
    ) -> S2Decision:
        rfq_id = parsed["rfq_id"]
        self.counters["rfqs_seen"] += 1
        self._cache_rfq(parsed)
        if self.known_rfqs is not None:
            self.known_rfqs.add(rfq_id)
        self._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base, admission=admission
        )
        now = float(self._clock())
        leg_dicts = [asdict(l) for l in leg_inputs]
        if self.journal.decision_for_rfq(rfq_id) is None:
            self.journal.record_decision(decision, leg_dicts, now)
            self.journal.event(
                "s2_decision_meta",
                rfq_id,
                {
                    "shape": decision.shape,
                    "target_cost_dollars": decision.target_cost_dollars,
                    "target_cost_excludes_fees": decision.target_cost_excludes_fees,
                    "minutes_out": decision.minutes_out,
                    "timing_known": decision.timing_known,
                },
                now,
            )
        self._funnel_finish(
            rfq_id,
            {"check": "s2_gate", "result": decision.reason},
            decision=decision,
            started=latency_base,
        )
        if self.metrics is not None:
            starts = [float(l.game_start_ts) for l in leg_inputs if l.game_start_ts]
            deadline = (
                min(starts) - self.s2_cfg.window_min_minutes * 60.0
                if starts
                else (admission or {}).get("deadline")
            )
            self.metrics.record_decision(rfq_id, now, deadline)
        return decision

    def on_rfq_created(
        self,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
    ) -> S2Decision | None:
        entry_ts = float(self._clock())
        latency_base = entry_ts if received_ts is None else float(received_ts)
        parsed = parse_rfq_msg(msg)
        if parsed is None:
            self.counters["rfqs_seen"] += 1
            self._funnel_bump_minute(entry_ts, unparsed=1)
            return None

        raw_legs = parsed["legs"]
        if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
            self.counters["rfqs_seen"] += 1
            self.counters["skipped_non_nba"] += 1
            self._funnel_bump_minute(entry_ts, non_nba=1)
            return None

        rfq_id = parsed["rfq_id"]
        existing = self.journal.decision_for_rfq(rfq_id)
        if existing is not None:
            return S2Decision(existing["action"], existing["reason"], rfq_id)

        snap = self._espn_state()
        built_legs, book_counts, all_complete = self._build_leg_inputs_partial(
            raw_legs, snap, now=entry_ts
        )
        games = tuple(sorted({l.game_key for l in built_legs if l.game_key}))
        starts = [float(l.game_start_ts) for l in built_legs if l.game_start_ts]
        minutes_out = ((min(starts) - entry_ts) / 60.0) if starts else None
        timing_known = bool(starts)

        if not all_complete:
            # Explicit reason when leg build failed, while still preserving partial legs + timing!
            if any(bc < self.s2_cfg.min_books_per_leg for bc in book_counts.values()):
                reason = S2_BOOK_COUNT
            else:
                reason = S2_LEG_BUILD_FAILED
            d_fail = S2Decision(
                action=S2_ABSTAIN,
                reason=reason,
                rfq_id=rfq_id,
                target_cost_dollars=parsed["target_cost_dollars"],
                target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
                component_games=games,
                minutes_out=minutes_out,
                timing_known=timing_known,
            )
            return self._record_abstain_with_funnel(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=built_legs,
                decision=d_fail,
            )

        self.counters["rfqs_seen"] += 1
        self._cache_rfq(parsed)
        if self.known_rfqs is not None:
            self.known_rfqs.add(rfq_id)
        self._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base, admission=admission
        )

        if self.fee_reconciler is not None and self.fee_reconciler.paused:
            self._funnel_finish(
                rfq_id,
                {"check": "fee_pause", "result": "paused_fee_reconciliation"},
                decision=None,
                started=latency_base,
            )
            return None

        self._rfq_leg_specs[rfq_id] = [
            (l.ticker, l.side, l.game_key) for l in built_legs
        ]
        rfq_input = S2RFQInput(
            rfq_id=rfq_id,
            market_ticker=parsed["market_ticker"],
            legs=tuple(built_legs),
            contracts=parsed["contracts"],
            target_cost_dollars=parsed["target_cost_dollars"],
            target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
        )

        # Write CLV outbox BEFORE send when pre-send eligibility passes
        if self.clv_store is not None:
            outbox_legs = []
            for leg in built_legs:
                side = str(leg.side).lower()
                p_yes = float(leg.p_cons_yes)
                p_quote = p_yes if side == "yes" else (1.0 - p_yes)
                outbox_legs.append({
                    "ticker": leg.ticker,
                    "side": side,
                    "game_key": leg.game_key,
                    "event_id": normalize_event_id(leg.game_key),
                    "start_ts": float(leg.game_start_ts),
                    "p_quote": p_quote,
                })
            try:
                self.clv_store.record_print(
                    rfq_id=rfq_id,
                    ts=entry_ts,
                    legs=outbox_legs,
                    state=PRINT_INTENT,
                    minutes_out=minutes_out,
                )
            except Exception as exc:  # noqa: BLE001 -- fail closed on S2 only
                self._log("error", "s2_clv_record_failed", rfq_id=rfq_id, error=repr(exc))
                self.engine.kill(f"s2_clv_record_failed: {exc!r}", now=entry_ts)
                d_kill = S2Decision(
                    S2_ABSTAIN, S2_KILLED, rfq_id, component_games=games,
                    minutes_out=minutes_out, timing_known=timing_known,
                )
                return d_kill

        snapshot_ts = entry_ts if received_ts is None else float(received_ts)
        decision = self.engine.process_rfq(
            rfq_input,
            snapshot_ts=snapshot_ts,
            now=entry_ts,
            book_counts=book_counts,
        )
        self._check_429()

        if self.clv_store is not None:
            q = self.journal.quote_for_rfq(rfq_id)
            try:
                if q is not None and q["state"] not in (Q_INTENT, Q_UNSENT):
                    dec_row = self.journal.decision_for_rfq(rfq_id)
                    fair_no = float(dec_row["fair_no"]) if (dec_row and dec_row.get("fair_no") is not None) else float(q["fair_at_submission"])
                    dec_ts = float(dec_row["ts"]) if dec_row is not None else entry_ts
                    rec_reserve = reserve_cents(fair_no, float(minutes_out or 0.0), self.s2_cfg)
                    self.clv_store.update_print_send(
                        rfq_id=rfq_id,
                        quote_id=q["quote_id"],
                        band=q["band"],
                        quote_price=float(q["price"]),
                        fair_no=fair_no,
                        reserve=rec_reserve,
                        ts=dec_ts,
                        minutes_out=minutes_out,
                        state=PRINT_VALID,
                    )
                else:
                    self.clv_store.void_print(rfq_id)
            except Exception as exc:  # noqa: BLE001
                self._log("error", "s2_clv_update_failed", rfq_id=rfq_id, error=repr(exc))
                self.engine.kill(f"s2_clv_update_failed: {exc!r}", now=entry_ts)

        q = self.journal.quote_for_rfq(rfq_id)
        if q is not None and q["state"] in (Q_SENT, "acked", Q_SEND_UNCERTAIN):
            self.counters["quotes_sent"] += 1
        self._funnel_finish(
            rfq_id,
            {"check": "s2_engine_decision", "result": decision.reason},
            decision=decision,
            started=latency_base,
        )
        return decision

    # ---- last-look confirm path -----------------------------------------------------
    def _basket_state_for_rfq_s2(
        self,
        rfq_id: str,
        now: float,
    ) -> tuple[float | None, bool, bool, bool, str | None]:
        """Return `(fair_now, inputs_fresh, game_ok, adverse_move, decline_reason)`."""
        specs = self._leg_specs_for_rfq(rfq_id)
        decision = self.journal.decision_for_rfq(rfq_id)
        if not specs or decision is None or not decision.get("legs"):
            return None, False, False, False, "missing_decision_or_specs"

        sub_probs: dict[str, tuple[str, float]] = {}
        for leg in decision["legs"]:
            tk = str(leg.get("ticker") or "")
            if tk:
                sub_probs[tk] = (str(leg.get("side") or "").lower(), float(leg["p_cons_yes"]))

        snap = self._espn_state()
        game_ok = snap is not None
        max_age = self.s2_cfg.max_leg_staleness_s
        adverse_thresh = self.s2_cfg.last_look_adverse_c / 100.0
        stubs: list[cand.LegInput] = []

        for ticker, spec_side, game_key in specs:
            if game_ok:
                gs = snap.games.get(game_key) if snap is not None else None
                if gs is None or str(gs.state).lower() != "pre":
                    game_ok = False
            cons = self.tape.leg_constituents(ticker)
            if cons is None:
                return None, False, False, False, "leg_market_gone"
            qualifying = [
                b for b in cons["books"]
                if 0.0 <= (now - float(b["ts_a"])) <= max_age + 1e-9
                and 0.0 <= (now - float(b["ts_b"])) <= max_age + 1e-9
            ]
            if len(qualifying) < self.s2_cfg.min_books_per_leg:
                return None, False, False, False, "leg_insufficient_books"
            cur_p_yes = float(statistics.median(float(b["fair"]) for b in qualifying))
            freshest_ts = float(max(max(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying))
            if (now - freshest_ts) > self.s2_cfg.last_look_window_s + 1e-9:
                return None, False, game_ok, False, "leg_stale_at_confirm"

            sub_info = sub_probs.get(ticker)
            if sub_info is None:
                return None, False, game_ok, False, "leg_missing_submission"
            side, sub_p_yes = sub_info
            sub_sel = sub_p_yes if side == "yes" else (1.0 - sub_p_yes)
            cur_sel = cur_p_yes if side == "yes" else (1.0 - cur_p_yes)
            if (cur_sel - sub_sel) > adverse_thresh + 1e-9:
                return None, True, game_ok, True, "leg_adverse_move"

            stubs.append(cand.LegInput(
                ticker=ticker,
                side=spec_side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=cur_p_yes,
                source_ts=freshest_ts,
                game_start_ts=0.0,
            ))

        fair_now = cand.consensus_no_fair(stubs)
        return fair_now, True, game_ok, False, None

    def on_quote_accepted(self, msg: dict, received_ts: float | None = None) -> str:
        accept_mono = float(self._mono_clock())
        venue_quote_id = str(msg.get("quote_id") or msg.get("id") or "")
        q = self._resolve_quote_by_venue_id(venue_quote_id)
        if q is None:
            return "IGNORED"
        accepted_side = str(msg.get("accepted_side") or msg.get("side") or "").lower()
        self._accepted_side[q["quote_id"]] = accepted_side
        now = float(self._clock()) if received_ts is None else float(received_ts)

        fair_now, inputs_fresh, game_ok, adverse_move, dec_reason = self._basket_state_for_rfq_s2(
            q["rfq_id"], now
        )
        res = self.engine.on_quote_accepted(
            q["quote_id"],
            accepted_side,
            fair_now,
            inputs_fresh,
            game_ok,
            now=now,
            accept_mono=accept_mono,
            adverse_move=adverse_move,
            decline_reason=dec_reason,
        )
        self._check_429()
        return res

    # ---- execution sync & CLV sweep -------------------------------------------------
    def _sync_clv_fills(self) -> None:
        if self.clv_store is None:
            return
        for p in self.journal.positions():
            q = self.journal.get_quote(p["quote_id"])
            if q is not None:
                self.clv_store.mark_filled(q["rfq_id"])

    def deliver_execution(self, quote_row: dict, fields: tuple, now: float, source: str) -> str:
        res = super().deliver_execution(quote_row, fields, now, source)
        self._sync_clv_fills()
        return res

    def clv_sweep(self, now: float | None = None) -> int:
        """Reconcile CLV prints against journal, capture event-keyed pregame closes,
        and evaluate the S2 adverse-selection auto-halt.
        """
        if self.clv_store is None:
            return 0
        cur_now = float(self._clock()) if now is None else float(now)

        # Backfill any missing prints from journal quotes before validating
        for q in self.journal.quotes_in(_CLV_RECONCILE_STATES):
            rfq_id = str(q["rfq_id"])
            if self.clv_store.get_print(rfq_id) is not None:
                continue
            dec_row = self.journal.decision_for_rfq(rfq_id)
            dec_legs = (dec_row or {}).get("legs") or []
            if dec_row is None or not dec_legs:
                self.clv_store.record_print(
                    rfq_id=rfq_id,
                    quote_id=q["quote_id"],
                    band=q["band"],
                    quote_price=float(q["price"]),
                    fair_no=q.get("fair_at_submission"),
                    ts=float(q["created_ts"]),
                    legs=[],
                    state=PRINT_UNRECONCILED,
                )
            else:
                clv_legs = []
                for leg in dec_legs:
                    side = str(leg["side"]).lower()
                    p_yes = float(leg["p_cons_yes"])
                    p_quote = p_yes if side == "yes" else (1.0 - p_yes)
                    clv_legs.append({
                        "ticker": leg["ticker"],
                        "side": side,
                        "game_key": leg["game_key"],
                        "event_id": normalize_event_id(leg["game_key"]),
                        "start_ts": float(leg["game_start_ts"]),
                        "p_quote": p_quote,
                    })
                self.clv_store.record_print(
                    rfq_id=rfq_id,
                    quote_id=q["quote_id"],
                    band=q["band"],
                    quote_price=float(q["price"]),
                    fair_no=dec_row.get("fair_no"),
                    ts=float(dec_row["ts"]),
                    legs=clv_legs,
                    state=PRINT_UNRECONCILED,
                )

        self.clv_store.reconcile_with_journal(self.journal, now=cur_now)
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
            event_id = leg.get("event_id") or normalize_event_id(game_key)
            start_ts = float(leg["start_ts"])
            game = snap.games.get(game_key) if snap is not None else None
            started = (game is not None and str(game.state).lower() != "pre") or cur_now >= start_ts

            if not started:
                q_obs = self._qualify_constituents(ticker, cur_now)
                if q_obs is not None:
                    obs_event = normalize_event_id(q_obs["bb_event"])
                    if obs_event == event_id:
                        p_yes = float(q_obs["p_cons_yes"])
                        p_sel = p_yes if side == "yes" else (1.0 - p_yes)
                        self.clv_store.record_close_observation(
                            event_id,
                            ticker,
                            side,
                            p_sel,
                            capture_ts=cur_now,
                            conservative_ts=float(q_obs["conservative_ts"]),
                            newest_ts=float(q_obs["newest_ts"]),
                            n_books=int(q_obs["n_books"]),
                        )
                continue

            obs = self.clv_store.get_close_observation(
                event_id,
                ticker,
                side,
                start_ts=start_ts,
                max_age_s=CLOSE_MAX_AGE_S,
                min_books=self.s2_cfg.min_books_per_leg,
            )
            if obs is None:
                self.clv_store.record_missing_close(rfq_id, leg_seq, cur_now)
                legs_closed += 1
            else:
                self.clv_store.record_leg_close(
                    rfq_id,
                    leg_seq,
                    float(obs["p_selected"]),
                    closed_ts=cur_now,
                    close_capture_ts=float(obs["capture_ts"]),
                    close_obs_ts=float(obs["conservative_ts"]),
                )
                legs_closed += 1

        if self.clv_store.has_incomplete_filled_past_deadline(cur_now, CLOSE_DEADLINE_S):
            self._clv_close_incomplete = True

        halt_eval = self.clv_store.evaluate_auto_halt(
            min_fills=self.s2_cfg.clv_halt_min_fills,
            threshold_cents=self.s2_cfg.clv_halt_mean_c,
        )
        if halt_eval["tripped"] and not self._clv_halt_tripped:
            self._clv_halt_tripped = True
            self._clv_halt_reason = halt_eval["reason"]
            self.engine.ledger.trip_clv_halt(str(halt_eval["reason"]))
            self.journal.event("s2_clv_auto_halt", None, halt_eval, cur_now)
            self.engine._emit_halt_alert("clv_halt", str(halt_eval["reason"]), cur_now, {"clv": halt_eval})
            self.engine.kill(str(halt_eval["reason"]), now=cur_now)

        return legs_closed

    def kill_recovery_sweep(self, now: float | None = None) -> dict:
        cur_now = float(self._clock()) if now is None else float(now)
        if not self.journal.killed:
            return {
                "ts": round(cur_now, 4),
                "killed": False,
                "reason": None,
                "unresolved_count": 0,
                "unresolved_exposure": 0.0,
                "all_terminal": True,
            }
        return self.engine.recovery_sweep(now=cur_now)

    def status_payload(self, now: float | None = None, *, ws_connects: int = 0) -> dict:
        cur_now = float(self._clock()) if now is None else float(now)
        return {
            "ts": round(cur_now, 4),
            "arm": "ops226_s2",
            "candidate_id": self.s2_cfg.candidate_id,
            "probe_pending": bool(PROBE_PENDING),
            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
            "armed": bool(self.engine.armed),
            "ws_connects": ws_connects,
            "decisions_total": self.journal.count_decisions(),
            "quotes_sent": self.counters["quotes_sent"],
            "executions": self.counters["executions"],
            "rfqs_seen": self.counters["rfqs_seen"],
            "ledger": self.engine.ledger.snapshot(now=cur_now),
            "clv": self.clv_store.summary() if self.clv_store is not None else None,
            "clv_halt_tripped": self._clv_halt_tripped,
            "clv_halt_reason": self._clv_halt_reason,
            "integrity_halted": self.engine.integrity_halted,
            "killed": self.journal.killed,
            "kill_reason": self.journal.kill_reason,
        }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Runner for OPS-226 S2 target-cost arm")
    p.add_argument("--env", choices=("production", "demo"), required=True)
    p.add_argument("--arm", action="store_true")
    p.add_argument("--journal", default=DEFAULT_S2_JOURNAL_PATH)
    p.add_argument("--funnel", default=None)
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH)
    p.add_argument("--log", default=None)
    return p


def main(argv: list[str] | None = None, *, cfg: S2Config | None = None) -> int:
    args = _build_parser().parse_args(argv)
    s2_cfg = default_s2_config() if cfg is None else cfg
    journal_path = os.path.expanduser(args.journal)
    journal_dir = os.path.dirname(os.path.abspath(journal_path))
    funnel_path = os.path.expanduser(args.funnel) if args.funnel else os.path.join(
        journal_dir, "funnel.sqlite3"
    )
    clv_path = os.path.join(journal_dir, "s2_clv.sqlite3")
    status_path = os.path.join(journal_dir, "runner_status.json")
    tape_path = os.path.expanduser(args.tape)
    log_path = os.path.expanduser(args.log) if args.log else os.path.join(
        journal_dir, "runner.log"
    )
    os.makedirs(journal_dir, exist_ok=True)
    logger = JsonLineLogger(log_path, stream=open(os.devnull, "w", encoding="utf-8"))

    if not manifest.verify():
        logger.log("error", "manifest_failed", message="MANIFEST DRIFT")
        logger.close()
        return 1

    journal = Journal(journal_path)
    write_status_file(status_path, {
        "ts": round(time.time(), 4),
        "arm": "ops226_s2",
        "candidate_id": s2_cfg.candidate_id,
        "env": args.env,
        "mode": "armed" if args.arm else "observation",
        "probe_pending": bool(PROBE_PENDING),
        "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
        "killed": journal.killed,
        "kill_reason": journal.kill_reason,
    })

    # Killed startup: run kill recovery sweep FIRST and write exposure status before exit.
    if journal.killed:
        rec_transport = None
        can_arm_recovery = bool(
            args.arm and not (s2_cfg.require_probe_confirmation and PROBE_PENDING)
        )
        if can_arm_recovery:
            try:
                key_id, pem_bytes = load_kalshi_credentials(args.env)
                if args.env == "production":
                    os.environ[PROD_QUOTES_ARM_ENV] = "1"
                os.environ[ENABLE_ENV_FLAG] = "1"
                client, _ws_env = _build_client(args.env, True, key_id, pem_bytes)
                rec_transport = KalshiRFQTransport(client)
            except Exception as exc:  # noqa: BLE001
                logger.log("warning", "startup_recovery_creds_unavailable", error_type=type(exc).__name__)
        engine = S2Engine(
            journal,
            cfg=s2_cfg,
            transport=rec_transport,
            armed=bool(can_arm_recovery and rec_transport is not None),
            env=os.environ,
            state_dir=journal_dir,
        )
        recovery = engine.recovery_sweep()
        write_status_file(status_path, {
            "ts": round(time.time(), 4),
            "arm": "ops226_s2",
            "candidate_id": s2_cfg.candidate_id,
            "env": args.env,
            "mode": "killed_recovery",
            "probe_pending": bool(PROBE_PENDING),
            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
            "killed": True,
            "kill_reason": journal.kill_reason,
            "kill_recovery": recovery,
        })
        logger.log("warning", "startup_kill_recovery", recovery=recovery)
        engine.ledger.close()
        journal.close()
        logger.close()
        return 0

    # Refuse to arm while PROBE_PENDING is unconfirmed and require_probe_confirmation is True
    if args.arm and s2_cfg.require_probe_confirmation and PROBE_PENDING:
        journal.event(
            "s2_arm_refused_probe_pending",
            None,
            {"markers": sorted(PROBE_PENDING_MARKERS.keys())},
            time.time(),
        )
        logger.log(
            "error",
            "arm_refused_probe_pending",
            markers=sorted(PROBE_PENDING_MARKERS.keys()),
        )
        _write_alert_file(
            journal_dir,
            "s2_arm_refused_probe_pending.json",
            {"ts": round(time.time(), 4), "markers": sorted(PROBE_PENDING_MARKERS.keys())},
        )
        journal.close()
        logger.close()
        return 1

    try:
        key_id, pem_bytes = load_kalshi_credentials(args.env)
    except Exception as exc:  # noqa: BLE001
        logger.log("error", "credentials_failed", env=args.env, error_type=type(exc).__name__)
        journal.close()
        logger.close()
        return 1

    if args.env == "production" and args.arm:
        os.environ[PROD_QUOTES_ARM_ENV] = "1"
        os.environ[ENABLE_ENV_FLAG] = "1"
    elif args.env == "demo" and args.arm:
        os.environ[ENABLE_ENV_FLAG] = "1"

    client, ws_env = _build_client(args.env, bool(args.arm), key_id, pem_bytes)
    rfq_cache: dict[str, dict] = {}
    transport = KalshiRFQTransport(client, rfq_meta=rfq_cache.get)
    engine = S2Engine(
        journal,
        cfg=s2_cfg,
        transport=transport,
        armed=bool(args.arm),
        env=os.environ,
        state_dir=journal_dir,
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
        funnel = FunnelWriter(FunnelStore(funnel_path, defer_commits=True))
    except Exception:  # noqa: BLE001
        funnel = None

    clv_store = S2ClvStore(clv_path)
    cand_cfg = s2_candidate_config(s2_cfg)
    runner = S2Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=espn.snapshot,
        client=client,
        transport=transport,
        rfq_cache=rfq_cache,
        cfg=cand_cfg,
        s2_cfg=s2_cfg,
        log_fn=logger.log,
        funnel=funnel,
        fee_reconciler=FeeReconciler(journal, cand_cfg),
        known_rfqs=KnownRFQSet(),
        metrics=MetricsRecorder(),
        funnel_retention=True,
        clv_store=clv_store,
    )

    ev_queue = DeadlineEventQueue(maxsize=WS_EVENT_QUEUE_MAXSIZE)
    schedule_cache = GameScheduleCache()
    schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))
    prefilter = WSEventPrefilter(
        ev_queue,
        runner.known_rfqs,
        log_fn=logger.log,
        schedule_cache=schedule_cache,
        admission_cfg=cand_cfg,
    )
    stream = KalshiRFQStream(ws_env, key_id, load_private_key(pem_bytes), prefilter)
    ws_thread = threading.Thread(
        target=lambda: asyncio.run(stream.run()), name="kalshi-rfq-ws-s2", daemon=True
    )
    ws_thread.start()

    stop_requested = False

    def _handle_signal(_signum, _frame) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGTERM, _handle_signal)

    now = time.time()
    next_tick = now + ENGINE_TICK_INTERVAL_S
    next_clv = now + CLV_SWEEP_INTERVAL_S
    next_status = now + STATUS_INTERVAL_S
    try:
        while not stop_requested:
            try:
                typ, msg, recv_ts, meta = ev_queue.get(timeout=0.02)
                runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
            except queue.Empty:
                pass
            now = time.time()
            if now >= next_tick:
                engine.tick(now)
                next_tick = now + ENGINE_TICK_INTERVAL_S
            if now >= next_clv:
                runner.clv_sweep(now)
                next_clv = now + CLV_SWEEP_INTERVAL_S
            if now >= next_status:
                write_status_file(status_path, runner.status_payload(now, ws_connects=stream.connects))
                next_status = now + STATUS_INTERVAL_S
    finally:
        stream.stop()
        espn.stop()
        if funnel is not None:
            funnel.close()
        clv_store.close()
        engine.ledger.close()
        journal.close()
        logger.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
