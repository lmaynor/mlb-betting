"""
mak02-participation/fee_reconcile.py -- runner-layer fee pause-and-reconcile helper.

When an armed execution arrives without a venue-reported fee field, the runner pauses
new quotes, cancels other resting quotes, and polls REST executed quotes until the fee
arrives or the deadline expires (or price/quantity disagree). On failure, the runner
still delivers `fee_actual=None` to the frozen Engine, which trips the kill switch.
"""

from __future__ import annotations

import time
from typing import Callable

import candidate as cand

_FEE_KEYS = ("fee_actual", "fee_dollars", "fee_cost", "fee")


def _float_or_none(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _is_rate_limit_error(exc: BaseException) -> bool:
    return getattr(exc, "status", None) == 429 or type(exc).__name__ == "RateLimitStop"


class FeeReconciler:
    """Tracks executions waiting for an authoritative venue fee field."""

    def __init__(
        self,
        journal,
        cfg: cand.CandidateConfig,
        *,
        deadline_sec: float = 300.0,
        attempt_interval_sec: float = 5.0,
        clock: Callable[[], float] = time.time,
    ):
        self.journal = journal
        self.cfg = cfg
        self.deadline_sec = float(deadline_sec)
        self.attempt_interval_sec = float(attempt_interval_sec)
        self._clock = clock
        self.pending: dict[str, dict] = {}

    @property
    def paused(self) -> bool:
        """True while at least one fee-less execution is awaiting reconciliation."""
        return bool(self.pending)

    def clear(self) -> None:
        """Drop all pending entries (e.g. after the campaign kill switch trips)."""
        self.pending.clear()

    def reserve_for(self, price: float, quantity: float) -> tuple[float, float]:
        """Return `(fee_reserve, loss_reserve)` for an unresolved execution."""
        fee_reserve = cand.fee_max(quantity, price, self.cfg)
        loss_reserve = float(price) * float(quantity)
        return fee_reserve, loss_reserve

    def begin(self, quote_row: dict, fields: tuple, now: float | None = None) -> dict:
        """Register a fee-less execution as pending reconciliation."""
        quote_id = quote_row["quote_id"]
        existing = self.pending.get(quote_id)
        if existing is not None:
            return existing
        now = self._clock() if now is None else now
        venue_execution_id, side, price, quantity, _fee_actual = fields
        fee_reserve, loss_reserve = self.reserve_for(price, quantity)
        deadline_ts = now + self.deadline_sec
        entry = {
            "quote_id": quote_id,
            "venue_quote_id": quote_row.get("venue_quote_id"),
            "rfq_id": quote_row.get("rfq_id"),
            "venue_execution_id": venue_execution_id,
            "side": side,
            "price": float(price),
            "quantity": float(quantity),
            "received_ts": now,
            "deadline_ts": deadline_ts,
            "attempts": [],
            "last_attempt_ts": None,
            "fee_reserve": fee_reserve,
            "loss_reserve": loss_reserve,
        }
        self.pending[quote_id] = entry
        self.journal.event(
            "fee_reconciliation_pending",
            quote_id,
            {
                "venue_quote_id": entry["venue_quote_id"],
                "venue_execution_id": venue_execution_id,
                "side": side,
                "price": entry["price"],
                "quantity": entry["quantity"],
                "fee_reserve": fee_reserve,
                "loss_reserve": loss_reserve,
                "deadline_ts": deadline_ts,
            },
            now,
        )
        return entry

    @staticmethod
    def extract_fee(row: dict) -> float | None:
        """Extract the explicit venue fee field from a quote/execution dict, or None."""
        if not isinstance(row, dict):
            return None
        for key in _FEE_KEYS:
            if key in row and row.get(key) is not None:
                return _float_or_none(row.get(key))
        return None

    def sweep(
        self,
        now: float,
        fetch_fields: Callable[[str | None], tuple[str, float, float, float | None] | None],
    ) -> list[tuple[dict, str, float | None]]:
        """Attempt reconciliation for pending entries due at `now`.

        `fetch_fields(venue_quote_id)` returns `(side, price, quantity, fee_actual)` or None.
        Kalshi HTTP 429 errors propagate so the runner can hard-stop.
        Returns a list of `(entry, outcome, fee)` for entries resolved during this sweep,
        where outcome is `'reconciled'`, `'disagree'`, or `'deadline'`.
        """
        resolved: list[tuple[dict, str, float | None]] = []
        for quote_id, entry in list(self.pending.items()):
            last = entry["last_attempt_ts"]
            due = last is None or (now - last) >= self.attempt_interval_sec - 1e-12
            if due:
                res = None
                try:
                    res = fetch_fields(entry["venue_quote_id"])
                except Exception as exc:
                    if _is_rate_limit_error(exc):
                        raise
                    entry["attempts"].append(now)
                    entry["last_attempt_ts"] = now
                    self.journal.event(
                        "fee_reconciliation_attempt",
                        quote_id,
                        {"attempt": len(entry["attempts"]), "found": False},
                        now,
                    )
                    if now > entry["deadline_ts"]:
                        self.pending.pop(quote_id, None)
                        resolved.append((entry, "deadline", None))
                    continue

                entry["attempts"].append(now)
                entry["last_attempt_ts"] = now
                found = res is not None
                self.journal.event(
                    "fee_reconciliation_attempt",
                    quote_id,
                    {"attempt": len(entry["attempts"]), "found": found},
                    now,
                )
                if res is not None:
                    _side, price, quantity, fee_actual = res
                    if fee_actual is not None:
                        price_ok = abs(float(price) - entry["price"]) <= 1e-9
                        qty_ok = abs(float(quantity) - entry["quantity"]) <= 1e-9
                        self.pending.pop(quote_id, None)
                        if price_ok and qty_ok:
                            resolved.append((entry, "reconciled", float(fee_actual)))
                        else:
                            resolved.append((entry, "disagree", None))
                        continue

            if now > entry["deadline_ts"]:
                self.pending.pop(quote_id, None)
                resolved.append((entry, "deadline", None))

        return resolved
