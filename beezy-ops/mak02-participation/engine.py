"""
mak02-participation/engine.py -- orchestration: decision -> journal -> risk -> (dark) send.

THE SEND PATH IS DARK IN THIS BUILD. The engine ships with `armed=False` and a
DisabledTransport; every quote it produces stops at a persisted INTENT. Arming requires
ALL of: armed=True at construction, the environment flag MAK02_PARTICIPATION_ENABLED=1,
and a transport object. None of those is set anywhere in this build's configuration, and
production keys, code-lock opening and deliberate enablement remain Luc's separate call
at manifest freeze (Astra ruling, "What Luc is approving"). The full path is exercised
in tests with a fixture transport so the mechanics fixtures (side, quantity, fees,
cancellation, breach detection) run against the real engine code.

Ordering guarantees the ruling requires:
  * intended price, quantity and reserved exposure are persisted (and committed) BEFORE
    any transport call;
  * an ambiguous send leaves the quote SEND_UNCERTAIN and fully reserved;
  * an acknowledgement unresolved after 500 ms pauses new sends until reconciled;
  * resting quotes are cancelled on a 0.5c adverse fair fall, on stale inputs, on game
    disqualification, at the 10 s lifetime, and on kill;
  * stops trip the kill switch immediately: wrong-side execution, unexplained quantity
    or price, fee beyond its envelope or unreported at execution, cap breach (audited
    after every execution and settlement), premature release, participation failure
    (200 valid primary responses, zero executions).
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import asdict

import candidate as cand
from candidate import CandidateConfig, DeliveryState, RFQInput
from journal import (
    Journal, Q_ACCEPTED, Q_ACKED, Q_CANCELLED, Q_CANCEL_PENDING, Q_CONFIRMED, Q_DECLINED,
    Q_EXECUTED, Q_EXPIRED, Q_INTENT, Q_SEND_UNCERTAIN, Q_SENT, Q_UNSENT, QUOTE_RESERVED_STATES,
)
from risk import PrematureReleaseError, RiskConfig, RiskGate

ENABLE_ENV_FLAG = "MAK02_PARTICIPATION_ENABLED"


class TransportDisabled(RuntimeError):
    """Raised by DisabledTransport on any venue call. The dark build's only transport."""


class DisabledTransport:
    """The shipped transport: refuses everything. There is no code path from this build
    to a venue."""

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        raise TransportDisabled("send path is dark in this build")

    def delete_quote(self, venue_quote_id: str):
        raise TransportDisabled("send path is dark in this build")

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        raise TransportDisabled("send path is dark in this build")


class Transport:
    """The venue interface the engine drives when (and only when) a future enablement
    supplies one. send_quote returns (venue_quote_id, ack_latency_ms)."""

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):  # -> tuple[str, float]
        raise NotImplementedError

    def delete_quote(self, venue_quote_id: str):
        raise NotImplementedError

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        raise NotImplementedError


class Engine:
    def __init__(self, journal: Journal, cfg: CandidateConfig | None = None,
                 risk_cfg: RiskConfig | None = None, transport=None,
                 armed: bool = False, env=None, clock=time.time):
        self.journal = journal
        self.cfg = cfg or CandidateConfig()
        self.risk = RiskGate(journal, risk_cfg or RiskConfig())
        env = os.environ if env is None else env
        # Triple lock: explicit construction flag AND env flag AND a real transport.
        self.armed = bool(armed and transport is not None and env.get(ENABLE_ENV_FLAG) == "1")
        self.transport = transport if self.armed else DisabledTransport()
        self._clock = clock
        self._decision_lock = threading.RLock()   # serializes risk check + intent persist (atomic gate)

    # ---- state rebuilt from the journal --------------------------------------------------
    def _delivery_state(self) -> DeliveryState:
        comp: dict = {}
        dates: dict = {}

        def bump(q):
            if q["band"] != "primary":
                return
            if q["component_id"]:
                comp[q["component_id"]] = comp.get(q["component_id"], 0) + 1
            if q["event_date"]:
                dates[q["event_date"]] = dates.get(q["event_date"], 0) + 1

        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):   # still-possible fills
            bump(q)
        for p in self.journal.positions():                        # executions (open + settled)
            q = self.journal.get_quote(p["quote_id"])
            if q:
                bump(q)
        return DeliveryState(component_primary_execs=comp, date_primary_execs=dates)

    def _response_counts(self) -> tuple[int, int, int]:
        primary = secondary = executions = 0
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES + ("executed", "cancelled", "expired", "declined")):
            if q["band"] == "primary":
                primary += 1
            elif q["band"] == "secondary":
                secondary += 1
        executions = len(self.journal.positions())
        return primary, secondary, executions

    # ---- decision path ----------------------------------------------------------------------
    def process_rfq(self, rfq: RFQInput, snapshot_ts: float, now: float | None = None) -> cand.Decision:
        now = self._clock() if now is None else now
        existing = self.journal.decision_for_rfq(rfq.rfq_id)
        if existing is not None:
            return cand.Decision(existing["action"], existing["reason"], rfq.rfq_id)
        legs = [asdict(l) for l in rfq.legs]
        index = cand.ComponentIndex.from_dict(self.journal.components())
        if self.journal.killed:
            d = cand.Decision(cand.ABSTAIN, cand.R_KILLED, rfq.rfq_id,
                              component_games=tuple(sorted({l.game_key for l in rfq.legs})))
            self.journal.record_decision(d, legs, now)
            return d
        d = cand.decide(rfq, now, self.cfg, index, self._delivery_state())
        self.journal.record_decision(d, legs, now)
        if d.action != cand.QUOTE:
            return d

        # A live-arm selection establishes its component (deterministic rule).
        decision_id = f"dec:{rfq.rfq_id}"
        self.journal.register_component(d.component_id, d.component_games, decision_id, now)

        # Delivery caps: response ceilings + the secondary share of delivered responses.
        primary_n, secondary_n, exec_n = self._response_counts()
        if d.band == "primary" and primary_n >= self.cfg.max_primary_responses:
            return self._gate_reject(d, "DELIVERY_PRIMARY_RESPONSES", now)
        if d.band == "secondary":
            if secondary_n >= self.cfg.max_secondary_responses:
                return self._gate_reject(d, "DELIVERY_SECONDARY_RESPONSES", now)
            share = (secondary_n + 1) / max(1, primary_n + secondary_n + 1)
            if share > self.cfg.secondary_max_response_share + 1e-9:
                return self._gate_reject(d, "DELIVERY_SECONDARY_SHARE", now)
            sec_execs = sum(1 for p in self.journal.positions()
                            if (self.journal.get_quote(p["quote_id"]) or {}).get("band") == "secondary")
            if sec_execs >= self.cfg.max_secondary_executions:
                return self._gate_reject(d, "DELIVERY_SECONDARY_EXECUTIONS", now)

        # Participation-failure stop: 200 valid primary responses, zero executions.
        if d.band == "primary" and primary_n + 1 >= self.cfg.participation_failure_responses and exec_n == 0:
            self.journal.trip_kill(
                f"participation failure: {primary_n + 1} primary responses, zero executions", now)

        qty = d.resolved_quantity
        fee = cand.fee_max(qty, d.quote_price, self.cfg)
        players = sorted({l.player_norm for l in rfq.legs if l.player_norm})
        quote_id = f"q:{rfq.rfq_id}"
        with self._decision_lock:
            ok, why, max_loss = self.risk.check(price=d.quote_price, quantity=qty, reserved_fee=fee,
                                                 band=d.band, games=list(d.component_games),
                                                 players=players, component_id=d.component_id)
            if not ok:
                return self._gate_reject(d, why, now)
            # Persist intent BEFORE any send. This commit is the reservation.
            self.journal.persist_intent(
                quote_id=quote_id, decision_id=decision_id, rfq_id=rfq.rfq_id,
                price=d.quote_price, quantity=qty, reserved_fee=fee, reserved_exposure=max_loss,
                band=d.band, component_id=d.component_id, event_date=d.event_date,
                fair_at_submission=d.fair_no, ts=now)
        if not self.armed:
            self.journal.set_quote_state(quote_id, Q_INTENT, now, note="held_dark: send path disabled in this build")
            return d
        if self.journal.meta_get("sends_paused"):
            self.journal.set_quote_state(quote_id, Q_INTENT, now, note="sends paused: unreconciled ack/send")
            return d

        # Snapshot-to-transmission budget: a stale snapshot aborts BEFORE sending; the
        # venue never saw this quote, so the local reservation releases as never-sent.
        if (now - snapshot_ts) * 1000.0 > self.cfg.snapshot_to_transmission_max_ms + 1e-9:
            self.journal.set_quote_state(quote_id, Q_UNSENT, now, note="snapshot_to_transmission_over_250ms")
            return d

        try:
            venue_quote_id, ack_ms = self.transport.send_quote(
                rfq.rfq_id, "0.0000", f"{d.quote_price:.4f}")
        except Exception as e:  # noqa: BLE001 -- ambiguous outcome: stays reserved, sends pause
            self.journal.set_quote_state(quote_id, Q_SEND_UNCERTAIN, now, note=f"send outcome unknown: {e!r}")
            self.journal.meta_set("sends_paused", "send_uncertain")
            return d
        self.journal.mark_sent(quote_id, venue_quote_id, now)
        if ack_ms is not None and ack_ms > self.cfg.ack_pause_after_ms:
            self.journal.meta_set("sends_paused", f"ack_unresolved_{ack_ms:.0f}ms")
        else:
            self.journal.mark_acked(quote_id, now)
        return d

    def _gate_reject(self, d: cand.Decision, why: str, now: float) -> cand.Decision:
        self.journal.event("quote_gate_rejected", d.rfq_id, {"reason": why}, now)
        return cand.Decision(cand.ABSTAIN, why, d.rfq_id, band=d.band, arm=d.arm,
                               fair_no=d.fair_no, quote_price=d.quote_price,
                               tick_delta=d.tick_delta, component_games=d.component_games,
                               component_id=d.component_id, event_date=d.event_date,
                               resolved_quantity=d.resolved_quantity)

    def resume_sends(self, now: float | None = None) -> bool:
        """Reconcile-and-resume: clears the send pause only when no quote remains in a
        send-uncertain state. Operator action; nothing automatic calls this."""
        now = self._clock() if now is None else now
        if self.journal.quotes_in((Q_SEND_UNCERTAIN,)):
            return False
        self.journal.meta_del("sends_paused")
        self.journal.event("sends_resumed", None, {}, now)
        return True

    # ---- venue event path ---------------------------------------------------------------------
    def on_quote_accepted(self, quote_id: str, accepted_side: str, fair_now: float | None,
                          inputs_fresh: bool, game_ok: bool, now: float | None = None) -> str:
        """Last look, then confirm. `fair_now` is the current consensus NO fair for the
        basket (None = unavailable, which fails closed). Declining = not confirming."""
        now = self._clock() if now is None else now
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] not in (Q_SENT, Q_ACKED):
            return "IGNORED"
        if accepted_side != "no":
            # The venue accepted a side we never bid (our yes_bid is always 0.0000).
            self.journal.trip_kill(f"wrong-side acceptance on {quote_id}: side {accepted_side!r}", now)
            return "STOP_WRONG_SIDE"
        self.journal.set_quote_state(quote_id, Q_ACCEPTED, now)
        decline = None
        if fair_now is None or not inputs_fresh or not game_ok:
            decline = "last_look_inputs"
        elif fair_now <= q["fair_at_submission"] - self.cfg.cancel_fair_fall + 1e-12:
            decline = "last_look_fair_fall"
        if decline:
            self.journal.set_quote_state(quote_id, Q_DECLINED, now, note=decline)
            return "DECLINED"
        if self.armed:
            try:
                self.transport.confirm_quote(q["venue_quote_id"], q["rfq_id"])
            except Exception as e:  # noqa: BLE001 -- a missed confirm is a stop condition
                self.journal.trip_kill(f"missed confirmation on {quote_id}: {e!r}", now)
                return "STOP_CONFIRM_FAILED"
        self.journal.set_quote_state(quote_id, Q_CONFIRMED, now)
        return "CONFIRMED"

    def on_execution(self, quote_id: str, venue_execution_id: str, side: str, price: float,
                     quantity: float, fee_actual: float | None, now: float | None = None) -> str:
        now = self._clock() if now is None else now
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] in (Q_EXECUTED,):
            return "IGNORED"
        execution_id = f"ex:{venue_execution_id or quote_id}"
        position_id = self.journal.record_execution(
            execution_id=execution_id, quote_id=quote_id, venue_execution_id=venue_execution_id,
            side=side, price=price, quantity=quantity, fee_actual=fee_actual, ts=now)
        self.journal.set_quote_state(quote_id, Q_EXECUTED, now)
        # Stop detectors, in the ruling's order.
        if side != "no":
            self.journal.trip_kill(f"wrong-side execution on {quote_id}: side {side!r}", now)
            return "STOP_WRONG_SIDE"
        if abs(quantity - q["quantity"]) > 1e-9:
            self.journal.trip_kill(
                f"unexplained quantity on {quote_id}: executed {quantity} vs quoted {q['quantity']}", now)
            return "STOP_UNEXPLAINED_QUANTITY"
        if abs(price - q["price"]) > 1e-9:
            self.journal.trip_kill(
                f"unreconciled execution price on {quote_id}: {price} vs quoted {q['price']}", now)
            return "STOP_UNRECONCILED_PRICE"
        if fee_actual is None:
            self.journal.trip_kill(f"fee unreported at execution on {quote_id}: unreconciled state", now)
            return "STOP_FEE_UNREPORTED"
        fee_cap = cand.fee_max(quantity, price, self.cfg)
        if fee_actual > fee_cap + 1e-9 or fee_actual > self.cfg.max_fee_per_contract * quantity + 1e-9:
            self.journal.trip_kill(
                f"fee beyond envelope on {quote_id}: actual {fee_actual:.4f} vs bound {fee_cap:.4f}", now)
            return "STOP_FEE_BREACH"
        violations = self.risk.audit_caps()
        if violations:
            self.journal.trip_kill(f"cap breach after execution on {quote_id}: {violations}", now)
            return "STOP_CAP_BREACH"
        return position_id

    # ---- cancellation path -----------------------------------------------------------------------
    def request_cancel(self, quote_id: str, reason: str, now: float | None = None) -> str:
        """Send deletion; the reservation stays until the venue acknowledges. An
        unacknowledged cancellation remains fully reserved exposure (ruling)."""
        now = self._clock() if now is None else now
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] not in (Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED):
            return "IGNORED"
        if self.armed and q["venue_quote_id"]:
            try:
                self.transport.delete_quote(q["venue_quote_id"])
            except Exception as e:  # noqa: BLE001 -- deletion unproven: stays reserved
                self.journal.set_quote_state(quote_id, Q_CANCEL_PENDING, now,
                                             note=f"delete failed, still reserved: {e!r}")
                return "CANCEL_UNPROVEN"
        self.journal.set_quote_state(quote_id, Q_CANCEL_PENDING, now, note=reason)
        return "CANCEL_PENDING"

    def on_cancel_ack(self, quote_id: str, now: float | None = None) -> str:
        now = self._clock() if now is None else now
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] != Q_CANCEL_PENDING:
            return "IGNORED"
        self.journal.set_quote_state(quote_id, Q_CANCELLED, now)
        return "CANCELLED"

    def on_rfq_deleted(self, rfq_id: str, now: float | None = None) -> str:
        now = self._clock() if now is None else now
        q = self.journal.quote_for_rfq(rfq_id)
        if q is None or q["state"] not in QUOTE_RESERVED_STATES:
            return "IGNORED"
        self.journal.set_quote_state(q["quote_id"], Q_EXPIRED, now, note="rfq_deleted")
        return "EXPIRED"

    def on_fair_update(self, rfq_id: str, new_fair_no: float, now: float | None = None) -> str:
        """Cancel a resting quote when the consensus NO fair falls 0.5c from submission."""
        now = self._clock() if now is None else now
        q = self.journal.quote_for_rfq(rfq_id)
        if q is None or q["state"] not in (Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED):
            return "IGNORED"
        if new_fair_no <= q["fair_at_submission"] - self.cfg.cancel_fair_fall + 1e-12:
            return self.request_cancel(q["quote_id"], "fair_fall_0.5c", now)
        return "HELD"

    def tick(self, now: float | None = None) -> list[str]:
        """Lifetime enforcement: any quote at/past its 10 s lifetime gets a deletion."""
        now = self._clock() if now is None else now
        out = []
        for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
            anchor = q["sent_ts"] or q["created_ts"]
            if now - anchor >= self.cfg.quote_lifetime_sec:
                out.append(self.request_cancel(q["quote_id"], "lifetime_10s", now))
        return out

    # ---- kill switch --------------------------------------------------------------------------------
    def kill(self, reason: str, now: float | None = None) -> int:
        """Trip the kill switch and cancel every resting quote. Cancels still need venue
        acknowledgement to release exposure; the kill blocks all new decisions at once."""
        now = self._clock() if now is None else now
        self.journal.trip_kill(reason, now)
        n = 0
        for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
            if self.request_cancel(q["quote_id"], f"kill: {reason}", now) != "IGNORED":
                n += 1
        return n

    # ---- premature-release detector -------------------------------------------------------------------
    def try_release(self, quote_id: str) -> str:
        """The only sanctioned way to ask whether a reservation may leave E. Raises (and
        trips the kill switch) on a premature release -- the fixture exercises exactly
        this path."""
        q = self.journal.get_quote(quote_id)
        if q is None:
            raise KeyError(f"unknown quote {quote_id}")
        try:
            return self.risk.assert_release_allowed(q)
        except PrematureReleaseError:
            self.journal.trip_kill(f"premature release attempted on {quote_id} in state {q['state']}")
            raise
