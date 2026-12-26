"""
OPS-226 S2 engine, transport guard, read-back-and-delete, confirm discipline,
halt wiring, and kill-recovery coordinator (`s2_engine.py`).

Frozen base modules (`engine.py`, `candidate.py`, `journal.py`, `risk.py`,
`kalshi_transport.py`, `manifest.py`, `settlement.py`) and all `s1_*.py` modules
are untouched; S2 wraps/subclasses `Engine` and `KalshiRFQTransport` locally.
"""

from __future__ import annotations

import dataclasses
import json
import math
import os
import time
from typing import Callable, Sequence

import candidate as cand
from engine import ENABLE_ENV_FLAG, DisabledTransport, Engine
from journal import (
    Journal,
    Q_ACCEPTED,
    Q_ACKED,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_CONFIRMED,
    Q_DECLINED,
    Q_EXECUTED,
    Q_EXPIRED,
    Q_INTENT,
    Q_SEND_UNCERTAIN,
    Q_SENT,
    Q_UNSENT,
    QUOTE_RESERVED_STATES,
)
from s2_config import S2Config, default_s2_config, s2_candidate_config, s2_risk_config
from s2_decide import (
    S2Decision,
    S2RFQInput,
    S2_ABSTAIN,
    S2_KILLED,
    S2_QUOTE,
    S2_QUOTES_STOPPED,
    decide_s2,
)
from s2_risk import S2RiskLedger, fee_bound, worst_case

# PROBE_PENDING markers: demo probe has not yet confirmed these venue semantics.
PROBE_PENDING = True
PROBE_PENDING_MARKERS: dict[str, str] = {
    "get_quote_readback_no_contracts_fp": (
        "PROBE_PENDING: demo probe has not verified that GET /communications/quotes/{id} "
        "returns no_contracts_fp pre-acceptance on the real venue"
    ),
    "maker_fee_schedule": (
        "PROBE_PENDING: demo probe has not verified the actual maker fee schedule; "
        "using frozen candidate fee_max stand-in"
    ),
    "target_cost_count_rounding": (
        "PROBE_PENDING: demo probe has not verified derived-count rounding and confirm discipline"
    ),
}

INTEGRITY_HALT_META_KEY = "s2_integrity_halt"
ENVELOPE_HALT_META_KEY = "s2_envelope_halt"

READBACK_UNAVAILABLE = "READBACK_UNAVAILABLE"
READBACK_BREACH = "READBACK_BREACH"
SEND_FRESHNESS_ABORTED = "S2_SEND_FRESHNESS_ABORTED"


class S2ProbePendingError(RuntimeError):
    """Raised when attempting to arm S2 while PROBE_PENDING gates are unconfirmed."""


class S2QuotesStopped(RuntimeError):
    """Raised by `S2TransportGuard` when `send_quote` is attempted at/after `quotes_stop_ts`."""


class S2SendFreshnessError(RuntimeError):
    """Raised by `S2TransportGuard` when leg staleness or snapshot latency fails at send."""


class S2ConfirmDeadlineExpired(RuntimeError):
    """Raised by `S2TransportGuard` when the 3s acceptance deadline expires before confirm."""


def _write_alert_file(state_dir: str | None, filename: str, payload: dict) -> None:
    if not state_dir:
        return
    abs_dir = os.path.abspath(os.path.expanduser(state_dir))
    os.makedirs(abs_dir, exist_ok=True)
    path = os.path.join(abs_dir, filename)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, sort_keys=True, default=str)
        fh.write("\n")
        fh.flush()
    os.replace(tmp_path, path)


def _parse_no_contracts_fp(resp: object) -> int | None:
    """Extract positive integer `no_contracts_fp` from a read-back quote payload."""
    if not isinstance(resp, dict):
        return None
    obj = resp.get("quote") if isinstance(resp.get("quote"), dict) else resp
    raw = obj.get("no_contracts_fp")
    if raw is None or raw == "" or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val <= 0.0 or abs(val - round(val)) > 1e-6:
        return None
    return int(round(val))


class S2TransportGuard:
    """S2 transport wrapper providing:
      * Send-boundary freshness + quote-stop enforcement (re-reading clock before send)
      * `get_quote` read-back surface wrapping base transport/client (PROBE_PENDING)
      * Monotonic-clock deadline enforcement immediately before `confirm_quote`
    """

    def __init__(
        self,
        transport,
        *,
        cfg: S2Config | None = None,
        clock: Callable[[], float] = time.time,
        mono_clock: Callable[[], float] = time.monotonic,
    ):
        self._transport = transport
        self._cfg = default_s2_config() if cfg is None else cfg
        self._clock = clock
        self._mono_clock = mono_clock
        self._stop_ts = self._cfg.quotes_stop_ts
        self.probe_pending = PROBE_PENDING

    @property
    def last_429(self):
        return getattr(self._transport, "last_429", None)

    def _note_429_if_needed(self, exc: BaseException) -> None:
        fn = getattr(self._transport, "_note_if_429", None)
        if callable(fn):
            fn(exc)

    def send_quote(
        self,
        rfq_id: str,
        yes_bid: str,
        no_bid: str,
        *,
        constituent_timestamps: Sequence[float] | None = None,
        snapshot_ts: float | None = None,
    ):
        now = float(self._clock())
        if now >= self._stop_ts:
            raise S2QuotesStopped(
                f"quotes stopped at {self._cfg.quotes_stop_utc}; send_quote blocked for {rfq_id}"
            )
        if constituent_timestamps is not None:
            for ts in constituent_timestamps:
                age = now - float(ts)
                if not math.isfinite(age) or age < 0.0 or age > self._cfg.max_leg_staleness_s + 1e-9:
                    raise S2SendFreshnessError(
                        f"send-boundary leg staleness exceeded for {rfq_id}: age={age:.3f}s"
                    )
        if snapshot_ts is not None:
            lat_ms = (now - float(snapshot_ts)) * 1000.0
            if not math.isfinite(lat_ms) or lat_ms < 0.0 or lat_ms > self._cfg.snapshot_to_transmission_max_ms + 1e-9:
                raise S2SendFreshnessError(
                    f"send-boundary snapshot latency exceeded for {rfq_id}: {lat_ms:.2f}ms"
                )
        return self._transport.send_quote(rfq_id, yes_bid, no_bid)

    def get_quote(self, venue_quote_id: str) -> dict | None:
        """Read back a quote by `venue_quote_id` via transport or underlying client."""
        if hasattr(self._transport, "get_quote") and callable(self._transport.get_quote):
            return self._transport.get_quote(venue_quote_id)
        client = getattr(self._transport, "client", None)
        if client is not None:
            if hasattr(client, "get_quote") and callable(client.get_quote):
                try:
                    return client.get_quote(venue_quote_id)
                except Exception as exc:
                    self._note_429_if_needed(exc)
                    raise
            if hasattr(client, "request") and callable(client.request):
                try:
                    resp = client.request("GET", f"/communications/quotes/{venue_quote_id}")
                    if isinstance(resp, dict) and isinstance(resp.get("quote"), dict):
                        return resp["quote"]
                    return resp
                except Exception as exc:
                    self._note_429_if_needed(exc)
                    raise
            if hasattr(client, "get_quotes") and callable(client.get_quotes):
                for status in ("open", "executed", "cancelled", "expired"):
                    rows = client.get_quotes(status=status) or []
                    for row in rows:
                        if isinstance(row, dict) and str(row.get("id") or row.get("quote_id") or "") == str(venue_quote_id):
                            return row
        return None

    def get_quotes(self, status: str = "open") -> list[dict]:
        if hasattr(self._transport, "get_quotes") and callable(self._transport.get_quotes):
            return self._transport.get_quotes(status=status)
        client = getattr(self._transport, "client", None)
        if client is not None and hasattr(client, "get_quotes") and callable(client.get_quotes):
            return client.get_quotes(status=status) or []
        return []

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
            now_mono = float(self._mono_clock())
            if now_mono > float(deadline_mono) + 1e-9:
                raise S2ConfirmDeadlineExpired(
                    f"confirm deadline expired for {rfq_id} ({venue_quote_id})"
                )
        return self._transport.confirm_quote(venue_quote_id, rfq_id)

    def __getattr__(self, name: str):
        return getattr(self._transport, name)


class S2Engine(Engine):
    """OPS-226 S2 execution engine with worst-case ledger, read-back-and-delete,
    monotonic confirm deadline, kill-recovery coordinator, and durable halts.
    """

    def __init__(
        self,
        journal: Journal,
        cfg: S2Config | None = None,
        risk_ledger: S2RiskLedger | None = None,
        transport=None,
        armed: bool = False,
        env=None,
        clock: Callable[[], float] = time.time,
        mono_clock: Callable[[], float] = time.monotonic,
        probe_confirmed: bool = False,
        state_dir: str | None = None,
        escalation_max_retries: int = 5,
        escalation_age_s: float = 120.0,
    ):
        self.s2_cfg = default_s2_config() if cfg is None else cfg
        cand_cfg = s2_candidate_config(self.s2_cfg)
        risk_cfg = s2_risk_config(self.s2_cfg)
        super().__init__(
            journal,
            cfg=cand_cfg,
            risk_cfg=risk_cfg,
            transport=transport,
            armed=armed,
            env=env,
            clock=clock,
        )
        self._mono_clock = mono_clock
        self._probe_confirmed = bool(probe_confirmed)
        self._escalation_max_retries = int(escalation_max_retries)
        self._escalation_age_s = float(escalation_age_s)

        if state_dir is not None:
            self._state_dir: str | None = os.path.expanduser(state_dir)
        elif getattr(journal, "path", "") and journal.path != ":memory:":
            self._state_dir = os.path.dirname(os.path.abspath(journal.path))
        else:
            self._state_dir = None

        if risk_ledger is not None:
            self.ledger = risk_ledger
        elif self._state_dir is not None:
            self.ledger = S2RiskLedger(
                os.path.join(self._state_dir, "s2_risk.sqlite3"),
                cfg=self.s2_cfg,
            )
        else:
            self.ledger = S2RiskLedger(":memory:", cfg=self.s2_cfg)

        if armed and self.s2_cfg.require_probe_confirmation and PROBE_PENDING and not self._probe_confirmed:
            self.armed = False
            self.transport = DisabledTransport()
            now_ts = float(self._clock())
            self.journal.event(
                "s2_arm_refused_probe_pending",
                None,
                {"markers": sorted(PROBE_PENDING_MARKERS.keys())},
                now_ts,
            )
            raise S2ProbePendingError(
                "S2 cannot arm while PROBE_PENDING is True and require_probe_confirmation is enabled"
            )

        if self.armed:
            self.transport = S2TransportGuard(
                self.transport,
                cfg=self.s2_cfg,
                clock=self._clock,
                mono_clock=self._mono_clock,
            )

        self._cancel_retry_counts: dict[str, int] = {}
        self._unresolved_first_seen: dict[str, float] = {}

    # ---- durable halt helpers -------------------------------------------------------
    @property
    def integrity_halted(self) -> bool:
        return (
            self.journal.meta_get(INTEGRITY_HALT_META_KEY) is not None
            or self.ledger.integrity_halted
        )

    def _emit_halt_alert(self, kind: str, reason: str, now: float, extra: dict | None = None) -> None:
        payload = {
            "ts": round(float(now), 4),
            "arm": "ops226_s2",
            "halt_kind": kind,
            "reason": reason,
            **(extra or {}),
        }
        _write_alert_file(self._state_dir, "s2_halt_alert.json", payload)
        _write_alert_file(self._state_dir, f"{kind}_alert.json", payload)

    def trip_integrity_halt(self, reason: str, now: float | None = None) -> None:
        cur_now = float(self._clock()) if now is None else float(now)
        if self.journal.meta_get(INTEGRITY_HALT_META_KEY) is None:
            self.journal.meta_set(INTEGRITY_HALT_META_KEY, reason)
            self.journal.event("s2_integrity_halt", None, {"reason": reason}, cur_now)
        self.ledger.trip_integrity_halt(reason)
        self._emit_halt_alert("integrity_halt", reason, cur_now)
        self.kill(f"integrity: {reason}", now=cur_now)

    def clear_integrity_halt(self, operator: str, reason: str, now: float | None = None) -> bool:
        """Explicit operator clearance recorded in the journal (never automatic)."""
        if not operator or not str(operator).strip():
            raise ValueError("operator name is required to clear integrity halt")
        cur_now = float(self._clock()) if now is None else float(now)
        if not self.integrity_halted:
            return False
        self.journal.meta_del(INTEGRITY_HALT_META_KEY)
        self.ledger.clear_integrity_halt()
        self.journal.event(
            "s2_integrity_halt_cleared",
            None,
            {"operator": str(operator), "reason": str(reason)},
            cur_now,
        )
        return True

    def trip_envelope_halt(self, reason: str, now: float | None = None) -> None:
        cur_now = float(self._clock()) if now is None else float(now)
        if self.journal.meta_get(ENVELOPE_HALT_META_KEY) is None:
            self.journal.meta_set(ENVELOPE_HALT_META_KEY, reason)
            self.journal.event("s2_envelope_halt", None, {"reason": reason}, cur_now)
        self._emit_halt_alert("envelope_halt", reason, cur_now)
        self.kill(f"envelope: {reason}", now=cur_now)

    # ---- decision & send path -------------------------------------------------------
    def _build_leg_dicts(self, legs: Sequence) -> list[dict]:
        out: list[dict] = []
        for l in legs:
            d = dataclasses.asdict(l) if dataclasses.is_dataclass(l) else dict(l)
            out.append(d)
        return out

    def process_rfq(
        self,
        rfq: S2RFQInput | cand.RFQInput,
        snapshot_ts: float,
        now: float | None = None,
        *,
        book_counts: Sequence[int] | dict[str, int] | None = None,
    ) -> S2Decision:
        cur_now = float(self._clock()) if now is None else float(now)
        existing = self.journal.decision_for_rfq(rfq.rfq_id)
        if existing is not None:
            return S2Decision(
                action=existing["action"],
                reason=existing["reason"],
                rfq_id=rfq.rfq_id,
                band=existing.get("band"),
                arm=existing.get("arm"),
                fair_no=existing.get("fair_no"),
                quote_price=existing.get("quote_price"),
                tick_delta=existing.get("tick_delta"),
                component_games=tuple(existing.get("games") or ()),
                component_id=existing.get("component_id"),
                event_date=existing.get("event_date"),
                resolved_quantity=existing.get("resolved_quantity"),
            )

        leg_dicts = self._build_leg_dicts(rfq.legs or ())
        games = tuple(sorted({str(l.game_key) for l in (rfq.legs or ()) if getattr(l, "game_key", None)}))
        starts = [float(l.game_start_ts) for l in (rfq.legs or ()) if getattr(l, "game_start_ts", None)]
        minutes_out = ((min(starts) - cur_now) / 60.0) if starts else None
        timing_known = bool(starts)

        if self.journal.killed or self.integrity_halted or self.ledger.envelope_halted or self.ledger.clv_halted:
            d = S2Decision(
                S2_ABSTAIN,
                S2_KILLED,
                rfq.rfq_id,
                component_games=games,
                minutes_out=minutes_out,
                timing_known=timing_known,
            )
            self.journal.record_decision(d, leg_dicts, cur_now)
            return d

        if cur_now >= self.s2_cfg.quotes_stop_ts:
            d = S2Decision(
                S2_ABSTAIN,
                S2_QUOTES_STOPPED,
                rfq.rfq_id,
                component_games=games,
                minutes_out=minutes_out,
                timing_known=timing_known,
            )
            self.journal.record_decision(d, leg_dicts, cur_now)
            return d

        d = decide_s2(rfq, cur_now, self.s2_cfg, book_counts=book_counts, ledger=None)
        if d.action != S2_QUOTE:
            self.journal.record_decision(d, leg_dicts, cur_now)
            return d

        decision_id = f"dec:{rfq.rfq_id}"
        quote_id = f"q:{rfq.rfq_id}"
        t_or_c = d.target_cost_dollars if d.shape == "target_cost" else d.resolved_quantity
        assert t_or_c is not None and d.shape is not None and d.quote_price is not None and d.event_date is not None

        with self._decision_lock:
            ok, rej_reason, c_bound, res_fee, res_wc = self.ledger.check_and_reserve(
                quote_id=quote_id,
                rfq_id=rfq.rfq_id,
                shape=d.shape,
                T_or_C=t_or_c,
                price=d.quote_price,
                games=d.component_games,
                event_date=d.event_date,
                now=cur_now,
            )
            if not ok:
                rej_d = dataclasses.replace(
                    d,
                    action=S2_ABSTAIN,
                    reason=rej_reason,
                    arm=None,
                    c_bound=c_bound,
                    worst_case=res_wc,
                )
                self.journal.record_decision(rej_d, leg_dicts, cur_now)
                self.journal.event("quote_gate_rejected", d.rfq_id, {"reason": rej_reason}, cur_now)
                return rej_d

            d = dataclasses.replace(d, c_bound=c_bound, worst_case=res_wc)
            self.journal.record_decision(d, leg_dicts, cur_now)
            self.journal.event(
                "s2_decision_meta",
                rfq.rfq_id,
                {
                    "shape": d.shape,
                    "target_cost_dollars": d.target_cost_dollars,
                    "target_cost_excludes_fees": d.target_cost_excludes_fees,
                    "c_bound": c_bound,
                    "worst_case": res_wc,
                    "minutes_out": d.minutes_out,
                    "timing_known": d.timing_known,
                },
                cur_now,
            )
            self.journal.persist_intent(
                quote_id=quote_id,
                decision_id=decision_id,
                rfq_id=rfq.rfq_id,
                price=d.quote_price,
                quantity=float(c_bound),
                reserved_fee=res_fee,
                reserved_exposure=res_wc,
                band=d.band or "primary",
                component_id=d.component_id,
                event_date=d.event_date,
                fair_at_submission=float(d.fair_no),
                ts=cur_now,
            )

        if not self.armed:
            self.journal.set_quote_state(quote_id, Q_INTENT, cur_now, note="held_dark: send path disabled")
            return d

        if self.journal.meta_get("sends_paused"):
            self.journal.set_quote_state(quote_id, Q_INTENT, cur_now, note="sends paused: unreconciled ack/send")
            return d

        # Send-boundary freshness guard: re-read clock immediately before transport call
        pinned_ts = [float(l.source_ts) for l in rfq.legs]
        send_now = float(self._clock())
        decision_to_send_ms = round((send_now - cur_now) * 1000.0, 3)
        oldest_age_s = max(send_now - t for t in pinned_ts) if pinned_ts else 0.0
        snap_lat_ms = (send_now - float(snapshot_ts)) * 1000.0

        fresh_fail_reason: str | None = None
        if send_now >= self.s2_cfg.quotes_stop_ts:
            fresh_fail_reason = "quotes_stop_reached"
        elif snap_lat_ms > self.s2_cfg.snapshot_to_transmission_max_ms + 1e-9 or snap_lat_ms < -1e-9:
            fresh_fail_reason = f"snapshot_latency_{snap_lat_ms:.2f}ms"
        elif any((send_now - t) < -1e-9 or (send_now - t) > self.s2_cfg.max_leg_staleness_s + 1e-9 for t in pinned_ts):
            fresh_fail_reason = f"leg_age_{oldest_age_s:.3f}s"

        if fresh_fail_reason is not None:
            return self._abort_unsent_freshness(
                d, quote_id, send_now, fresh_fail_reason, decision_to_send_ms, oldest_age_s
            )

        try:
            venue_quote_id, ack_ms = self.transport.send_quote(
                rfq.rfq_id,
                "0.0000",
                f"{d.quote_price:.4f}",
                constituent_timestamps=pinned_ts,
                snapshot_ts=snapshot_ts,
            )
        except (S2SendFreshnessError, S2QuotesStopped) as exc:
            return self._abort_unsent_freshness(
                d, quote_id, float(self._clock()), repr(exc), decision_to_send_ms, oldest_age_s
            )
        except Exception as exc:  # noqa: BLE001 -- venue call attempted; ambiguous outcome
            self.journal.set_quote_state(quote_id, Q_SEND_UNCERTAIN, send_now, note=f"send outcome unknown: {exc!r}")
            self.journal.meta_set("sends_paused", "send_uncertain")
            return d

        self.journal.event(
            "s2_send_freshness_ok",
            rfq.rfq_id,
            {
                "decision_to_send_ms": decision_to_send_ms,
                "oldest_constituent_age_s": round(oldest_age_s, 4),
                "snapshot_latency_ms": round(snap_lat_ms, 3),
            },
            send_now,
        )
        self.journal.mark_sent(quote_id, venue_quote_id, send_now)

        # Read-back-and-delete immediately after create_quote returns
        rb_ok, rb_reason = self._verify_readback_or_delete(
            quote_id=quote_id,
            rfq_id=rfq.rfq_id,
            venue_quote_id=venue_quote_id,
            price=float(d.quote_price),
            c_bound=c_bound,
            now=send_now,
        )
        if not rb_ok:
            return dataclasses.replace(d, action=S2_ABSTAIN, reason=rb_reason, arm=None)

        if ack_ms is not None and ack_ms > self.s2_cfg.ack_pause_after_ms:
            self.journal.meta_set("sends_paused", f"ack_unresolved_{ack_ms:.0f}ms")
        else:
            self.journal.mark_acked(quote_id, send_now)
        return d

    def _abort_unsent_freshness(
        self,
        d: S2Decision,
        quote_id: str,
        now: float,
        detail: str,
        decision_to_send_ms: float,
        oldest_age_s: float,
    ) -> S2Decision:
        self.journal.set_quote_state(quote_id, Q_UNSENT, now, note=f"send_freshness_aborted:{detail}")
        self.ledger.release_quote(quote_id, now=now)
        self.journal.event(
            "s2_send_freshness_aborted",
            d.rfq_id,
            {
                "quote_id": quote_id,
                "detail": detail,
                "decision_to_send_ms": decision_to_send_ms,
                "oldest_constituent_age_s": round(oldest_age_s, 4),
            },
            now,
        )
        return dataclasses.replace(d, action=S2_ABSTAIN, reason=SEND_FRESHNESS_ABORTED, arm=None)

    def _delete_after_readback_failure(
        self,
        quote_id: str,
        venue_quote_id: str,
        reason: str,
        now: float,
    ) -> None:
        try:
            self.transport.delete_quote(venue_quote_id)
        except Exception as exc:  # noqa: BLE001 -- stays reserved until recovery confirms delete
            self.journal.set_quote_state(
                quote_id,
                Q_CANCEL_PENDING,
                now,
                note=f"{reason}: delete failed: {exc!r}",
            )
            return
        self.journal.set_quote_state(quote_id, Q_CANCELLED, now, note=reason)
        self.ledger.release_quote(quote_id, now=now)

    def _verify_readback_or_delete(
        self,
        *,
        quote_id: str,
        rfq_id: str,
        venue_quote_id: str,
        price: float,
        c_bound: int,
        now: float,
    ) -> tuple[bool, str]:
        try:
            rb_payload = self.transport.get_quote(venue_quote_id)
        except Exception as exc:  # noqa: BLE001
            self.journal.event(
                "s2_readback_unavailable",
                rfq_id,
                {"quote_id": quote_id, "venue_quote_id": venue_quote_id, "error": repr(exc)},
                now,
            )
            self._delete_after_readback_failure(quote_id, venue_quote_id, READBACK_UNAVAILABLE, now)
            return False, READBACK_UNAVAILABLE

        rb_count = _parse_no_contracts_fp(rb_payload)
        if rb_count is None:
            self.journal.event(
                "s2_readback_unavailable",
                rfq_id,
                {"quote_id": quote_id, "venue_quote_id": venue_quote_id, "payload": rb_payload},
                now,
            )
            self._delete_after_readback_failure(quote_id, venue_quote_id, READBACK_UNAVAILABLE, now)
            return False, READBACK_UNAVAILABLE

        rb_wc = worst_case(rb_count, price, cfg=self.s2_cfg)
        if rb_count > c_bound or rb_wc > self.s2_cfg.per_quote_cap + 1e-9:
            self.journal.event(
                "s2_readback_breach",
                rfq_id,
                {
                    "quote_id": quote_id,
                    "venue_quote_id": venue_quote_id,
                    "readback_count": rb_count,
                    "c_bound": c_bound,
                    "readback_wc": rb_wc,
                    "per_quote_cap": self.s2_cfg.per_quote_cap,
                },
                now,
            )
            self._delete_after_readback_failure(quote_id, venue_quote_id, READBACK_BREACH, now)
            self.trip_integrity_halt(
                f"read-back breach on {quote_id}: count={rb_count} (bound={c_bound}), wc={rb_wc:.4f}",
                now=now,
            )
            return False, READBACK_BREACH

        self.ledger.record_readback(quote_id, rb_count, now=now)
        self.journal.event(
            "s2_readback_verified",
            rfq_id,
            {
                "quote_id": quote_id,
                "venue_quote_id": venue_quote_id,
                "readback_count": rb_count,
                "c_bound": c_bound,
                "readback_wc": rb_wc,
            },
            now,
        )
        return True, ""

    # ---- venue event path -----------------------------------------------------------
    def on_quote_accepted(
        self,
        quote_id: str,
        accepted_side: str,
        fair_now: float | None,
        inputs_fresh: bool,
        game_ok: bool,
        now: float | None = None,
        *,
        accept_mono: float | None = None,
        adverse_move: bool = False,
        decline_reason: str | None = None,
    ) -> str:
        """Last look (>1.5c adverse move or scratch declines) + monotonic confirm deadline."""
        cur_now = float(self._clock()) if now is None else float(now)
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] not in (Q_SENT, Q_ACKED):
            return "IGNORED"
        if accepted_side != "no":
            self.trip_integrity_halt(
                f"wrong-side acceptance on {quote_id}: side {accepted_side!r}",
                now=cur_now,
            )
            return "STOP_WRONG_SIDE"

        self.journal.set_quote_state(quote_id, Q_ACCEPTED, cur_now)

        decline: str | None = None
        if adverse_move:
            decline = decline_reason or "last_look_leg_adverse_move"
        elif fair_now is None or not inputs_fresh or not game_ok:
            decline = decline_reason or "last_look_inputs"
        else:
            adverse_thresh = self.s2_cfg.last_look_adverse_c / 100.0
            if float(fair_now) < float(q["fair_at_submission"]) - adverse_thresh - 1e-12:
                decline = decline_reason or "last_look_fair_fall"

        if decline is not None:
            self.journal.set_quote_state(quote_id, Q_DECLINED, cur_now, note=decline)
            self.ledger.release_quote(quote_id, now=cur_now)
            return "DECLINED"

        # Re-check acceptance deadline with monotonic clock immediately before confirm call
        deadline_mono: float | None = None
        if accept_mono is not None:
            deadline_mono = float(accept_mono) + self.s2_cfg.last_look_window_s
            now_mono = float(self._mono_clock())
            elapsed_s = now_mono - float(accept_mono)
            if now_mono > deadline_mono + 1e-9:
                self.journal.set_quote_state(
                    quote_id, Q_DECLINED, cur_now, note="confirm_deadline_exceeded"
                )
                self.ledger.release_quote(quote_id, now=cur_now)
                self.journal.event(
                    "s2_confirm_deadline_expired",
                    q["rfq_id"],
                    {"quote_id": quote_id, "elapsed_s": round(elapsed_s, 6)},
                    cur_now,
                )
                return "DECLINED"

        if self.armed:
            try:
                self.transport.confirm_quote(
                    q["venue_quote_id"],
                    q["rfq_id"],
                    deadline_mono=deadline_mono,
                )
            except S2ConfirmDeadlineExpired as exc:
                self.journal.set_quote_state(
                    quote_id, Q_DECLINED, cur_now, note="confirm_deadline_exceeded"
                )
                self.ledger.release_quote(quote_id, now=cur_now)
                self.journal.event(
                    "s2_confirm_deadline_expired",
                    q["rfq_id"],
                    {"quote_id": quote_id, "detail": str(exc)},
                    cur_now,
                )
                return "DECLINED"
            except Exception as exc:  # noqa: BLE001
                self.journal.event(
                    "s2_confirm_failed",
                    q["rfq_id"],
                    {"quote_id": quote_id, "error": repr(exc)},
                    cur_now,
                )
                self.journal.trip_kill(f"missed confirmation on {quote_id}: {exc!r}", cur_now)
                return "STOP_CONFIRM_FAILED"

        self.journal.set_quote_state(quote_id, Q_CONFIRMED, cur_now)
        return "CONFIRMED"

    def on_execution(
        self,
        quote_id: str,
        venue_execution_id: str,
        side: str,
        price: float,
        quantity: float,
        fee_actual: float | None,
        now: float | None = None,
    ) -> str:
        cur_now = float(self._clock()) if now is None else float(now)
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] == Q_EXECUTED:
            return "IGNORED"

        execution_id = f"ex:{venue_execution_id or quote_id}"
        position_id = self.journal.record_execution(
            execution_id=execution_id,
            quote_id=quote_id,
            venue_execution_id=venue_execution_id,
            side=side,
            price=price,
            quantity=quantity,
            fee_actual=fee_actual,
            ts=cur_now,
        )
        self.journal.set_quote_state(quote_id, Q_EXECUTED, cur_now)

        if side != "no":
            self.trip_integrity_halt(
                f"wrong-side execution on {quote_id}: side {side!r}",
                now=cur_now,
            )
            return "STOP_WRONG_SIDE"

        with self.ledger._lock:
            rq = self.ledger._conn.execute(
                "SELECT readback_count, c_bound FROM risk_quotes WHERE quote_id = ?",
                (str(quote_id),),
            ).fetchone()
        rb_count = None if rq is None else rq["readback_count"]
        if rb_count is None or float(quantity) > float(rb_count) + 1e-9:
            self.journal.event(
                "s2_executed_over_readback",
                q["rfq_id"],
                {
                    "quote_id": quote_id,
                    "executed_qty": quantity,
                    "readback_count": rb_count,
                },
                cur_now,
            )
            self.trip_integrity_halt(
                f"executed count {quantity} exceeds read-back {rb_count} on {quote_id}",
                now=cur_now,
            )
            return "STOP_EXECUTED_OVER_READBACK"

        if abs(float(price) - float(q["price"])) > 1e-9:
            self.trip_integrity_halt(
                f"unreconciled execution price on {quote_id}: {price} vs {q['price']}",
                now=cur_now,
            )
            return "STOP_UNRECONCILED_PRICE"

        if fee_actual is None:
            # Book conservative worst-case in ledger, then fail closed on unreported fee
            self.ledger.book_execution(
                position_id=position_id,
                quote_id=quote_id,
                quantity=quantity,
                price=price,
                fee_actual=None,
                now=cur_now,
            )
            self.journal.trip_kill(
                f"fee unreported at execution on {quote_id}: unreconciled state",
                cur_now,
            )
            return "STOP_FEE_UNREPORTED"

        fee_cap = fee_bound(quantity, price, self.s2_cfg)
        if float(fee_actual) > fee_cap + 1e-9:
            self.trip_integrity_halt(
                f"fee beyond bound on {quote_id}: actual {fee_actual:.4f} > bound {fee_cap:.4f}",
                now=cur_now,
            )
            return "STOP_FEE_BREACH"

        res = self.ledger.book_execution(
            position_id=position_id,
            quote_id=quote_id,
            quantity=quantity,
            price=price,
            fee_actual=fee_actual,
            now=cur_now,
        )
        if res["violations"]:
            self.trip_integrity_halt(
                f"cap breach after execution on {quote_id}: {res['violations']}",
                now=cur_now,
            )
            return "STOP_CAP_BREACH"

        stops = res["stops"]
        if stops.get("envelope_halt"):
            self.trip_envelope_halt(str(stops["envelope_halt"]), now=cur_now)
            return "STOP_ENVELOPE_HALT"
        if stops.get("daily_fill_budget"):
            self.journal.event(
                "s2_daily_fill_budget_stop",
                q["rfq_id"],
                {"fills_today": res["fills_today"]},
                cur_now,
            )
        if stops.get("daily_settled_stop") or stops.get("daily_intraday_brake"):
            self.journal.event("s2_daily_loss_stop", q["rfq_id"], stops, cur_now)
            _write_alert_file(
                self._state_dir,
                "s2_daily_stop_alert.json",
                {"ts": round(cur_now, 4), "stops": stops},
            )
        return position_id

    def on_settlement(
        self,
        *,
        position_id: str,
        outcome: str,
        cashflow: float,
        now: float | None = None,
    ) -> dict:
        """Mirror a settled position into S2RiskLedger and evaluate daily/envelope stops."""
        cur_now = float(self._clock()) if now is None else float(now)
        res = self.ledger.settle_position(
            position_id=position_id,
            outcome=outcome,
            cashflow=cashflow,
            now=cur_now,
        )
        stops = res["stops"]
        if stops.get("envelope_halt"):
            self.trip_envelope_halt(str(stops["envelope_halt"]), now=cur_now)
        elif stops.get("daily_settled_stop") or stops.get("daily_intraday_brake"):
            self.journal.event("s2_daily_loss_stop", position_id, stops, cur_now)
            _write_alert_file(
                self._state_dir,
                "s2_daily_stop_alert.json",
                {"ts": round(cur_now, 4), "stops": stops},
            )
        return res

    # ---- cancellation & expiry ------------------------------------------------------
    def request_cancel(self, quote_id: str, reason: str, now: float | None = None) -> str:
        res = super().request_cancel(quote_id, reason, now=now)
        return res

    def on_cancel_ack(self, quote_id: str, now: float | None = None) -> str:
        cur_now = float(self._clock()) if now is None else float(now)
        res = super().on_cancel_ack(quote_id, now=cur_now)
        if res == "CANCELLED":
            self.ledger.release_quote(quote_id, now=cur_now)
        return res

    def on_rfq_deleted(self, rfq_id: str, now: float | None = None) -> str:
        cur_now = float(self._clock()) if now is None else float(now)
        q = self.journal.quote_for_rfq(rfq_id)
        res = super().on_rfq_deleted(rfq_id, now=cur_now)
        if res == "EXPIRED" and q is not None:
            self.ledger.release_quote(q["quote_id"], now=cur_now)
        return res

    def tick(self, now: float | None = None) -> list[str]:
        cur_now = float(self._clock()) if now is None else float(now)
        out = []
        for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
            anchor = q["sent_ts"] or q["created_ts"]
            if cur_now - anchor >= self.s2_cfg.ttl_seconds:
                out.append(self.request_cancel(q["quote_id"], "lifetime_10s", cur_now))
        return out

    # ---- kill & recovery coordinator ------------------------------------------------
    def _venue_quote_lookup(self, quote: dict) -> tuple[bool, dict | None]:
        """Query venue for `quote` (`venue_quote_id` first, then `get_quotes` by rfq_id).

        Returns `(query_succeeded, matching_venue_quote_dict_or_None)`.
        """
        vid = quote.get("venue_quote_id")
        if vid and hasattr(self.transport, "get_quote"):
            try:
                res = self.transport.get_quote(vid)
                if isinstance(res, dict):
                    return True, res
            except Exception:  # noqa: BLE001
                pass

        if hasattr(self.transport, "get_quotes"):
            rfq_id = str(quote.get("rfq_id") or "")
            seen_any_list = False
            for status in ("open", "executed", "cancelled", "expired"):
                try:
                    rows = self.transport.get_quotes(status=status) or []
                    seen_any_list = True
                except Exception:  # noqa: BLE001
                    return False, None
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    row_vid = str(row.get("id") or row.get("quote_id") or "")
                    row_rfq = str(row.get("rfq_id") or "")
                    if (vid and row_vid == str(vid)) or (rfq_id and row_rfq == rfq_id):
                        if "status" not in row:
                            row = {**row, "status": status}
                        return True, row
            if seen_any_list:
                return True, None

        return False, None

    def recovery_sweep(self, now: float | None = None) -> dict:
        """Kill-recovery coordinator:
          1. Cancel any still-resting quotes (`Q_SENT`, `Q_ACKED`, `Q_ACCEPTED`, `Q_CONFIRMED`).
          2. Retry deletes for `Q_CANCEL_PENDING` quotes and verify terminal status.
          3. Resolve `Q_SEND_UNCERTAIN` quotes against venue records (cancel if open,
             confirm terminal if cancelled/expired/absent, book if executed).
          4. Track unresolved exposure, escalate if past retry/age budget, and persist
             `kill_recovery_status.json` (plus `kill_recovery.json`).
        """
        cur_now = float(self._clock()) if now is None else float(now)
        reason = self.journal.kill_reason or "kill_recovery"

        # Step 1: cancel resting quotes
        cancelled_now = 0
        for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
            if self.request_cancel(q["quote_id"], f"kill: {reason}", cur_now) != "IGNORED":
                cancelled_now += 1

        # Step 2: retry Q_CANCEL_PENDING
        for q in self.journal.quotes_in((Q_CANCEL_PENDING,)):
            qid = str(q["quote_id"])
            vid = q.get("venue_quote_id")
            self._unresolved_first_seen.setdefault(qid, cur_now)

            ok_lookup, v_row = self._venue_quote_lookup(q)
            if ok_lookup and v_row is not None:
                v_status = str(v_row.get("status") or "").lower()
                if v_status == "cancelled":
                    self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_venue_cancelled")
                    self.ledger.release_quote(qid, now=cur_now)
                    continue
                if v_status == "expired":
                    self.journal.set_quote_state(qid, Q_EXPIRED, cur_now, note="recovery_venue_expired")
                    self.ledger.release_quote(qid, now=cur_now)
                    continue

            if self.armed and vid:
                try:
                    self.transport.delete_quote(vid)
                except Exception as exc:  # noqa: BLE001
                    self._cancel_retry_counts[qid] = self._cancel_retry_counts.get(qid, 0) + 1
                    self.journal.set_quote_state(
                        qid, Q_CANCEL_PENDING, cur_now, note=f"recovery delete retry failed: {exc!r}"
                    )
                    continue

                # Re-check venue record after successful delete retry
                ok_post, v_post = self._venue_quote_lookup(q)
                if ok_post and (v_post is None or str(v_post.get("status") or "").lower() in ("cancelled", "")):
                    self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_delete_confirmed")
                    self.ledger.release_quote(qid, now=cur_now)
                elif ok_post and str(v_post.get("status") or "").lower() == "expired":
                    self.journal.set_quote_state(qid, Q_EXPIRED, cur_now, note="recovery_venue_expired")
                    self.ledger.release_quote(qid, now=cur_now)
                elif not ok_post:
                    self._cancel_retry_counts[qid] = self._cancel_retry_counts.get(qid, 0) + 1
                else:
                    self._cancel_retry_counts[qid] = self._cancel_retry_counts.get(qid, 0) + 1

        # Step 3: resolve Q_SEND_UNCERTAIN against venue records
        for q in self.journal.quotes_in((Q_SEND_UNCERTAIN,)):
            qid = str(q["quote_id"])
            self._unresolved_first_seen.setdefault(qid, cur_now)
            ok_lookup, v_row = self._venue_quote_lookup(q)
            if not ok_lookup:
                self._cancel_retry_counts[qid] = self._cancel_retry_counts.get(qid, 0) + 1
                continue
            if v_row is None:
                # Venue records cleanly confirmed absent
                self.journal.set_quote_state(qid, Q_UNSENT, cur_now, note="recovery_send_absent_on_venue")
                self.ledger.release_quote(qid, now=cur_now)
                continue
            v_vid = str(v_row.get("id") or v_row.get("quote_id") or "")
            v_status = str(v_row.get("status") or "open").lower()
            if v_vid and not q.get("venue_quote_id"):
                self.journal.set_quote_state(qid, Q_SEND_UNCERTAIN, cur_now, venue_quote_id=v_vid)
            if v_status == "cancelled":
                self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_send_cancelled")
                self.ledger.release_quote(qid, now=cur_now)
            elif v_status == "expired":
                self.journal.set_quote_state(qid, Q_EXPIRED, cur_now, note="recovery_send_expired")
                self.ledger.release_quote(qid, now=cur_now)
            elif v_status == "open":
                self.journal.mark_sent(qid, v_vid, cur_now)
                if self.armed and v_vid:
                    try:
                        self.transport.delete_quote(v_vid)
                    except Exception as exc:  # noqa: BLE001
                        self.journal.set_quote_state(
                            qid, Q_CANCEL_PENDING, cur_now, note=f"recovery cancel of uncertain send failed: {exc!r}"
                        )
                        continue
                    ok_post, v_post = self._venue_quote_lookup({**q, "venue_quote_id": v_vid})
                    if ok_post and (v_post is None or str(v_post.get("status") or "").lower() == "cancelled"):
                        self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_uncertain_cancelled")
                        self.ledger.release_quote(qid, now=cur_now)
                    else:
                        self.journal.set_quote_state(qid, Q_CANCEL_PENDING, cur_now, note="recovery_uncertain_cancel_sent")
            elif v_status == "executed":
                qty_val = None
                for k in ("contracts_accepted_fp", "executed_contracts_fp", "contracts_fp", "contracts"):
                    if v_row.get(k) is not None:
                        qty_val = float(v_row[k])
                        break
                if qty_val is not None:
                    fee_val = None
                    for fk in ("fee_actual", "fee_dollars", "fee_cost", "fee"):
                        if v_row.get(fk) is not None:
                            fee_val = float(v_row[fk])
                            break
                    self.on_execution(
                        qid,
                        str(v_row.get("order_id") or v_row.get("execution_id") or v_vid),
                        str(v_row.get("accepted_side") or v_row.get("side") or "no").lower(),
                        float(v_row.get("no_bid_dollars") or q["price"]),
                        qty_val,
                        fee_val,
                        now=cur_now,
                    )

        # Step 4: compute exposure status & escalations
        counts_by_state: dict[str, int] = {s: 0 for s in QUOTE_RESERVED_STATES}
        unresolved_exposure = 0.0
        escalated: list[str] = []
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            st = str(q["state"])
            qid = str(q["quote_id"])
            counts_by_state[st] = counts_by_state.get(st, 0) + 1
            unresolved_exposure += float(q["reserved_exposure"])
            retries = self._cancel_retry_counts.get(qid, 0)
            age_s = cur_now - self._unresolved_first_seen.get(qid, cur_now)
            if retries >= self._escalation_max_retries or age_s >= self._escalation_age_s:
                escalated.append(qid)

        unresolved_count = sum(counts_by_state.values())
        status_payload = {
            "ts": round(cur_now, 4),
            "killed": self.journal.killed,
            "reason": reason,
            "cancelled_this_sweep": cancelled_now,
            "counts_by_state": counts_by_state,
            "unresolved_count": unresolved_count,
            "unresolved_exposure": round(unresolved_exposure, 4),
            "escalated": escalated,
            "all_terminal": unresolved_count == 0,
        }
        _write_alert_file(self._state_dir, "kill_recovery_status.json", status_payload)
        _write_alert_file(self._state_dir, "kill_recovery.json", status_payload)
        if escalated:
            self.journal.event(
                "s2_kill_escalation",
                None,
                {"escalated": escalated, "unresolved_exposure": round(unresolved_exposure, 4)},
                cur_now,
            )
            _write_alert_file(self._state_dir, "s2_kill_escalation_alert.json", status_payload)

        self.journal.event("s2_kill_recovery_sweep", None, status_payload, cur_now)
        return status_payload

    def kill(self, reason: str, now: float | None = None) -> int:
        """Trip kill switch, cancel resting quotes, and run recovery sweep immediately."""
        cur_now = float(self._clock()) if now is None else float(now)
        self.journal.trip_kill(reason, cur_now)
        res = self.recovery_sweep(now=cur_now)
        self._emit_halt_alert("kill_halt", reason, cur_now, {"recovery": res})
        return int(res["cancelled_this_sweep"])
