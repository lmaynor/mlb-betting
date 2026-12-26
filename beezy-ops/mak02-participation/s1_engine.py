"""
OPS-225 S1 engine subclass and transmission quote-stop guard.

The frozen files (`candidate.py`, `engine.py`, `journal.py`, `manifest.py`,
`risk.py`, `settlement.py`, `manifest.json`) are untouched. The swap of
`candidate.decide` inside `S1Engine.process_rfq` is process-local to the S1
process and exists solely to apply the prereg's early-window reserve, which the
frozen candidate deliberately does not have. The control process never imports
this module.
"""

from __future__ import annotations

import time
from datetime import datetime

import candidate as cand
import s1_decide
from engine import Engine
from journal import Journal, Q_ACCEPTED, Q_ACKED, Q_CONFIRMED, Q_DECLINED, Q_SENT
from risk import RiskConfig
from s1_config import QUOTES_STOP_TS, S1_CONFIRM_SAFETY_MARGIN_S
from s1_risk import S1RiskGate

CONFIRM_DEADLINE_S = 3.0


class S1ConfirmDeadlineExpired(RuntimeError):
    """Raised at the transport boundary when `confirm_quote` misses the confirm budget."""


class S1QuotesStopped(RuntimeError):
    """Raised by `S1TransportGuard` when `send_quote` is attempted at/after `QUOTES_STOP_TS`."""


class S1SendBoundaryViolation(RuntimeError):
    """Raised by `S1TransportGuard` when send-boundary freshness or context checks fail."""


class S1TransportGuard:
    """Transport wrapper enforcing `QUOTES_STOP_TS` and send-boundary freshness before `send_quote`."""

    def __init__(
        self,
        transport,
        *,
        clock=time.time,
        stop_ts: float = QUOTES_STOP_TS,
        max_snapshot_ms: float = 250.0,
        max_leg_age_sec: float = 600.0,
        context_provider=None,
        event_sink=None,
    ):
        self._transport = transport
        self._clock = clock
        self._stop_ts = float(stop_ts)
        self._max_snapshot_ms = float(max_snapshot_ms)
        self._max_leg_age_sec = float(max_leg_age_sec)
        self._context_provider = context_provider
        self._event_sink = event_sink

    def _emit_send_boundary(self, rfq_id: str, payload: dict, ts: float) -> None:
        if self._event_sink is not None:
            self._event_sink("s1_send_boundary", rfq_id, payload, ts)

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        # The frozen engine treats a send exception as SEND_UNCERTAIN and pauses sends;
        # at the campaign stop or on send-boundary staleness that fail-closed outcome
        # is intended, and the venue never sees the quote.
        pre_now = float(self._clock())
        if pre_now >= self._stop_ts:
            raise S1QuotesStopped(
                f"quotes stopped at {self._stop_ts}; send_quote blocked for {rfq_id}"
            )

        ctx = self._context_provider(rfq_id) if self._context_provider is not None else None
        if (
            ctx is None
            or ctx.get("snapshot_ts") is None
            or ctx.get("oldest_leg_source_ts") is None
        ):
            self._emit_send_boundary(
                rfq_id,
                {
                    "rfq_id": rfq_id,
                    "outcome": "blocked",
                    "reason": "context_missing",
                    "context_missing": True,
                    "max_snapshot_ms": self._max_snapshot_ms,
                    "max_leg_age_sec": self._max_leg_age_sec,
                },
                pre_now,
            )
            raise S1SendBoundaryViolation(
                f"missing send-boundary context for {rfq_id}; send_quote blocked"
            )

        snapshot_ts = float(ctx["snapshot_ts"])
        oldest_leg_source_ts = float(ctx["oldest_leg_source_ts"])
        decision_now = ctx.get("decision_now")

        # (1) All blocking pre-check work (context fetch + pre-check event-sink write)
        # completes BEFORE the final boundary clock check.
        if self._event_sink is not None:
            self._event_sink(
                "s1_send_boundary_pre",
                rfq_id,
                {
                    "rfq_id": rfq_id,
                    "snapshot_ts": snapshot_ts,
                    "oldest_leg_source_ts": oldest_leg_source_ts,
                },
                pre_now,
            )

        # (2) Final clock check immediately before transport.send_quote with NO blocking
        # work between this check and the transport call.
        send_now = float(self._clock())
        if send_now >= self._stop_ts:
            raise S1QuotesStopped(
                f"quotes stopped at {self._stop_ts}; send_quote blocked for {rfq_id}"
            )
        snapshot_latency_ms = (send_now - snapshot_ts) * 1000.0
        oldest_leg_age_s = send_now - oldest_leg_source_ts
        decision_to_send_latency_ms = (
            (send_now - float(decision_now)) * 1000.0
            if decision_now is not None
            else None
        )

        snapshot_exceeded = snapshot_latency_ms > self._max_snapshot_ms + 1e-9
        leg_exceeded = oldest_leg_age_s > self._max_leg_age_sec + 1e-9
        if snapshot_exceeded and leg_exceeded:
            reason: str | None = "snapshot_and_leg_age_exceeded"
        elif snapshot_exceeded:
            reason = "snapshot_to_transmission_exceeded"
        elif leg_exceeded:
            reason = "leg_input_age_exceeded"
        else:
            reason = None

        payload_base = {
            "rfq_id": rfq_id,
            "context_missing": False,
            "decision_to_send_latency_ms": (
                round(decision_to_send_latency_ms, 4)
                if decision_to_send_latency_ms is not None
                else None
            ),
            "snapshot_latency_ms": round(snapshot_latency_ms, 4),
            "oldest_constituent_age_s": round(oldest_leg_age_s, 6),
            "max_snapshot_ms": self._max_snapshot_ms,
            "max_leg_age_sec": self._max_leg_age_sec,
        }

        if reason is not None:
            try:
                raise S1SendBoundaryViolation(
                    f"send-boundary violation ({reason}) for {rfq_id}: "
                    f"snapshot_ms={snapshot_latency_ms:.2f}, leg_age_s={oldest_leg_age_s:.2f}"
                )
            finally:
                # (3) Outcome event written after the final check raises.
                self._emit_send_boundary(
                    rfq_id,
                    {**payload_base, "outcome": "blocked", "reason": reason},
                    send_now,
                )

        try:
            result = self._transport.send_quote(rfq_id, yes_bid, no_bid)
        except BaseException as exc:
            self._emit_send_boundary(
                rfq_id,
                {
                    **payload_base,
                    "outcome": "transport_error",
                    "reason": type(exc).__name__,
                },
                send_now,
            )
            raise
        # (3) Outcome event written after the transport call returns.
        self._emit_send_boundary(
            rfq_id,
            {**payload_base, "outcome": "pass", "reason": None},
            send_now,
        )
        return result

    def delete_quote(self, venue_quote_id: str):
        return self._transport.delete_quote(venue_quote_id)

    def confirm_quote(
        self,
        venue_quote_id: str,
        rfq_id: str,
        *,
        deadline_mono: float | None = None,
    ):
        if deadline_mono is not None:
            now_mono = time.monotonic()
            if now_mono > float(deadline_mono) + 1e-9:
                raise S1ConfirmDeadlineExpired(
                    f"confirm deadline expired for {rfq_id} ({venue_quote_id})"
                )
        return self._transport.confirm_quote(venue_quote_id, rfq_id)

    def __getattr__(self, name: str):
        return getattr(self._transport, name)


class S1Engine(Engine):
    """Engine subclass wiring `S1RiskGate`, `S1TransportGuard`, and `decide_with_reserve`."""

    def __init__(
        self,
        journal: Journal,
        cfg: cand.CandidateConfig | None = None,
        risk_cfg: RiskConfig | None = None,
        transport=None,
        armed: bool = False,
        env=None,
        clock=time.time,
    ):
        super().__init__(
            journal,
            cfg=cfg,
            risk_cfg=risk_cfg,
            transport=transport,
            armed=armed,
            env=env,
            clock=clock,
        )
        self._pending_slate: str | None = None
        self._send_contexts: dict[str, dict] = {}
        self._accepted_instants: dict[str, tuple[float, float, float | None]] = {}
        self._last_look_decline_reasons: dict[str, str] = {}
        self.risk = S1RiskGate(
            self.journal,
            self.risk.cfg,
            slate_provider=lambda: self._pending_slate,
        )
        if self.armed:
            self.transport = S1TransportGuard(
                self.transport,
                clock=self._clock,
                max_snapshot_ms=self.cfg.snapshot_to_transmission_max_ms,
                max_leg_age_sec=self.cfg.max_leg_input_age_sec,
                context_provider=self._send_contexts.get,
                event_sink=self.journal.event,
            )

    def note_acceptance(
        self,
        quote_id: str,
        wall_ts: float,
        monotonic_ts: float | None,
        *,
        handler_entry_mono: float | None = None,
    ) -> None:
        """Stash acceptance receipt timestamps for confirm-deadline enforcement."""
        if monotonic_ts is None:
            self._accepted_instants.pop(quote_id, None)
            return
        self._accepted_instants[quote_id] = (
            float(wall_ts),
            float(monotonic_ts),
            None if handler_entry_mono is None else float(handler_entry_mono),
        )

    def note_last_look_decline(self, quote_id: str, reason: str) -> None:
        """Stash a specific last-look decline reason from the runner hook."""
        if quote_id and reason:
            self._last_look_decline_reasons[quote_id] = reason

    def process_rfq(
        self,
        rfq: cand.RFQInput,
        snapshot_ts: float,
        now: float | None = None,
    ) -> cand.Decision:
        orig_decide = cand.decide
        prev_slate = self._pending_slate
        prev_ctx = self._send_contexts.get(rfq.rfq_id)
        dec_now = float(self._clock()) if now is None else float(now)
        oldest_leg_source_ts = min(
            (float(leg.source_ts) for leg in rfq.legs),
            default=None,
        )
        self._send_contexts[rfq.rfq_id] = {
            "snapshot_ts": float(snapshot_ts),
            "oldest_leg_source_ts": oldest_leg_source_ts,
            "decision_now": dec_now,
        }
        slate_dates = {
            datetime.fromtimestamp(leg.game_start_ts, cand.ET).date().isoformat()
            for leg in rfq.legs
            if leg.game_start_ts
        }
        self._pending_slate = next(iter(slate_dates)) if len(slate_dates) == 1 else None
        cand.decide = s1_decide.decide_s1
        try:
            return super().process_rfq(rfq, snapshot_ts, now=dec_now)
        finally:
            cand.decide = orig_decide
            self._pending_slate = prev_slate
            if prev_ctx is None:
                self._send_contexts.pop(rfq.rfq_id, None)
            else:
                self._send_contexts[rfq.rfq_id] = prev_ctx

    def on_quote_accepted(
        self,
        quote_id: str,
        accepted_side: str,
        fair_now: float | None,
        inputs_fresh: bool,
        game_ok: bool,
        now: float | None = None,
    ) -> str:
        """Mirror `Engine.on_quote_accepted`, enforcing `CONFIRM_DEADLINE_S` shortened by
        queue delay from the receipt monotonic anchor, and failing closed if unavailable.
        """
        entry_mono = time.monotonic()
        stashed = self._accepted_instants.pop(quote_id, None)
        stashed_decline = self._last_look_decline_reasons.pop(quote_id, None)

        now = self._clock() if now is None else now
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] not in (Q_SENT, Q_ACKED):
            return "IGNORED"
        if accepted_side != "no":
            self.journal.trip_kill(
                f"wrong-side acceptance on {quote_id}: side {accepted_side!r}", now
            )
            return "STOP_WRONG_SIDE"
        self.journal.set_quote_state(quote_id, Q_ACCEPTED, now)
        decline = None
        if fair_now is None or not inputs_fresh or not game_ok:
            decline = stashed_decline or "last_look_inputs"
        elif fair_now <= q["fair_at_submission"] - self.cfg.cancel_fair_fall + 1e-12:
            decline = "last_look_fair_fall"
        if decline:
            self.journal.set_quote_state(quote_id, Q_DECLINED, now, note=decline)
            return "DECLINED"

        if stashed is None or stashed[1] is None:
            self.journal.set_quote_state(
                quote_id, Q_DECLINED, now, note="confirm_anchor_unavailable"
            )
            self.journal.event(
                "s1_last_look",
                q["rfq_id"],
                {
                    "outcome": "decline",
                    "reason": "confirm_anchor_unavailable",
                    "anchor": "missing",
                    "queue_delay_s": None,
                    "effective_deadline_s": None,
                    "quote_id": quote_id,
                    "ts": now,
                },
                now,
            )
            return "DECLINED"

        _accept_wall, receipt_mono, stashed_handler_entry = stashed
        handler_entry_mono = (
            entry_mono if stashed_handler_entry is None else float(stashed_handler_entry)
        )
        effective_budget = max(0.0, CONFIRM_DEADLINE_S - S1_CONFIRM_SAFETY_MARGIN_S)
        deadline_mono = float(receipt_mono) + effective_budget
        queue_delay_s = max(0.0, handler_entry_mono - receipt_mono)
        effective_deadline = effective_budget - queue_delay_s
        confirm_mono = time.monotonic()
        elapsed_mono = confirm_mono - receipt_mono
        handler_elapsed_s = max(0.0, confirm_mono - handler_entry_mono)
        if (
            effective_deadline <= 0.0
            or handler_elapsed_s > effective_deadline + 1e-9
            or elapsed_mono > effective_budget + 1e-9
        ):
            self.journal.set_quote_state(
                quote_id, Q_DECLINED, now, note="confirm_deadline_exceeded"
            )
            self.journal.event(
                "s1_last_look",
                q["rfq_id"],
                {
                    "outcome": "decline",
                    "reason": "confirm_deadline_exceeded",
                    "receipt_to_confirm_call_s": round(elapsed_mono, 6),
                    "queue_delay_s": round(queue_delay_s, 6),
                    "effective_deadline_s": round(effective_deadline, 6),
                    "safety_margin_s": S1_CONFIRM_SAFETY_MARGIN_S,
                    "budget_s": effective_budget,
                    "anchor": "receipt_mono",
                    "quote_id": quote_id,
                    "ts": now,
                },
                now,
            )
            return "DECLINED"

        if self.armed:
            try:
                if isinstance(self.transport, S1TransportGuard):
                    self.transport.confirm_quote(
                        q["venue_quote_id"],
                        q["rfq_id"],
                        deadline_mono=deadline_mono,
                    )
                else:
                    if time.monotonic() > deadline_mono + 1e-9:
                        raise S1ConfirmDeadlineExpired(
                            f"confirm deadline expired for {q['rfq_id']} ({q['venue_quote_id']})"
                        )
                    self.transport.confirm_quote(q["venue_quote_id"], q["rfq_id"])
            except S1ConfirmDeadlineExpired:
                final_elapsed = time.monotonic() - receipt_mono
                self.journal.set_quote_state(
                    quote_id, Q_DECLINED, now, note="confirm_deadline_exceeded"
                )
                self.journal.event(
                    "s1_last_look",
                    q["rfq_id"],
                    {
                        "outcome": "decline",
                        "reason": "confirm_deadline_exceeded",
                        "receipt_to_confirm_call_s": round(final_elapsed, 6),
                        "queue_delay_s": round(queue_delay_s, 6),
                        "effective_deadline_s": round(effective_deadline, 6),
                        "safety_margin_s": S1_CONFIRM_SAFETY_MARGIN_S,
                        "budget_s": effective_budget,
                        "anchor": "receipt_mono",
                        "quote_id": quote_id,
                        "ts": now,
                    },
                    now,
                )
                return "DECLINED"
            except Exception as e:  # noqa: BLE001 -- a missed confirm is a stop condition
                self.journal.trip_kill(
                    f"missed confirmation on {quote_id}: {e!r}", now
                )
                return "STOP_CONFIRM_FAILED"
        self.journal.set_quote_state(quote_id, Q_CONFIRMED, now)
        return "CONFIRMED"
