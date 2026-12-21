"""mlb.execution.prophetx.quoter -- ProphetX live two-sided game-lines quoter (built DARK).

Safety invariants:
- Boot default is zero live quote attempts: BOTH `PROPHETX_LIVE_QUOTES_ENABLE=1` AND the
  GCS/file ENABLE flag must be active (with STOP absent and flags readable).
- `build_orders_client` is additionally gated behind `PROPHETX_PROD_ORDERS_ARMED=1` in
  `ProphetXClient`.
- Every evaluation, skip, submission error, quote, fill, close, cancel-all, and settlement
  is recorded in an append-only JSONL `DecisionLog`.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from mlb.execution.prophetx.books import BookView, prob_to_american_conservative
from mlb.execution.prophetx.client import ProductionNotEnabled
from mlb.execution.prophetx.fees import fee_coefficient, fee_per_payout
from mlb.execution.prophetx.freshness import (
    FairObservation,
    FreshnessConfig,
    FreshnessPolicy,
    RestingQuote,
    designated_leader,
)

log = logging.getLogger("prophetx_exec.quoter")

ENABLE_ENV = "PROPHETX_LIVE_QUOTES_ENABLE"
FLAG_PREFIX = "ProphetX/live_quotes"
ENABLE_KEY = FLAG_PREFIX + "/ENABLE"
STOP_KEY = FLAG_PREFIX + "/STOP"


@dataclass(frozen=True)
class ProphetXQuoterConfig:
    fee_side: str = "maker"           # quoter rests ALO orders -> maker side of the published fee (fees.py)
    fee_coef: float | None = None     # None = published coefficient for fee_side; a value is a sensitivity override ONLY
    quote_offset: float = 0.01        # probability points inside fair, per side
    base_quote_usd: float = 5.00
    per_quote_cap_usd: float = 10.00  # placeholder; Luc sets at enablement
    aggregate_cap_usd: float = 50.00  # placeholder; Luc sets at enablement
    min_stake_usd: float = 1.00       # venue minimum order
    min_book_spread: float = 0.015
    min_touch_qty: float = 25.0
    max_net_per_market_multiple: float = 2.0
    inventory_skew_per_unit: float = 0.005
    window_open_min: float = 240.0    # quote from T-4h
    window_close_min: float = 15.0    # stop at T-15m (pregame only)
    snapshot_max_age_sec: float = 240.0
    quote_ttl_sec: float = 3600.0
    freshness: FreshnessConfig = field(default_factory=FreshnessConfig)


def resolved_fee_coef(cfg: ProphetXQuoterConfig) -> float:
    """Published fee coefficient for the quoter's side, unless a sensitivity override is set."""
    if cfg.fee_coef is not None:
        return float(cfg.fee_coef)
    return fee_coefficient(cfg.fee_side)


def expected_fee_drag(prob: float, fee_coef: float) -> float:
    """Probability-space per-contract fee drag coef * P * (1 - P) for a fill at `prob`.

    Published form (mlb.execution.prophetx.fees): fee = coef * C * P * (1 - P) per
    trade, charged on every fill; divided by contracts C that is coef * P * (1 - P).
    Unit fix (Neon RUL-20261126 Item 2 pattern): the previous implementation returned
    the per-$1-stake drag coef * (1 - P) and evaluate_market subtracted it from a
    probability target, overstating the fee term by 1/P (2x at 50/50, 4x at 25/75).
    """
    return fee_per_payout(prob, coef_override=fee_coef)


def paper_clock_config(poll_cadence_sec: float = 120.0) -> ProphetXQuoterConfig:
    """Paper-clock configuration per Neon Q9/Q10 (FALLBACK window per PROPHETX-T90-RESCORE-2026-12-18).

    Quoting window T-60m..T-15m only. Inside the window the snapshot cap is
    120s, or 1.5x the panel poll cadence when that is larger, capped at
    180s (Q10). The in-window steam protection is armed (FAIR_JUMP /
    LEADER_AHEAD pulls cancel, never widen). Production defaults are
    unchanged; this preset is opt-in for the paper harness and the future
    paper clock.
    """
    snap_cap = min(180.0, max(120.0, 1.5 * float(poll_cadence_sec)))
    return ProphetXQuoterConfig(
        window_open_min=60.0,
        window_close_min=15.0,
        snapshot_max_age_sec=snap_cap,
        freshness=FreshnessConfig(
            pregame_snapshot_max_age_sec=snap_cap,
            protect_window_min=60.0,
            protect_fair_jump=0.015,
            protect_fair_jump_window_sec=60.0,
            protect_leader_jump=0.020,
        ),
    )


def _deterministic_external_id(
    market_id: str,
    strike_id: str,
    outcome_index: int,
    american_price: int,
    stake_usd: float,
    ts: float,
) -> str:
    """Deterministic client_order_id (Neon Blocker C): derived from the placement
    decision itself, so a retry of the same submission reuses the same id and
    cannot duplicate the order, while any distinct decision gets a distinct id."""
    raw = f"pxq|{market_id}|{strike_id}|{outcome_index}|{american_price}|{stake_usd:.2f}|{ts:.3f}"
    return hashlib.sha256(raw.encode("ascii")).hexdigest()[:32]


@dataclass(frozen=True)
class QuoteSide:
    strike_id: str
    outcome_index: int
    outcome_name: str
    american_price: int
    target_prob: float
    stake_usd: float


@dataclass(frozen=True)
class MarketEvaluation:
    event_id: str
    market_id: str
    outcome: str
    reason: str
    sides: tuple[QuoteSide, ...]
    committed_after: float


def evaluate_market(
    view: BookView,
    fair_prob0: float | None,
    *,
    cfg: ProphetXQuoterConfig,
    balance: float,
    committed: float,
    net_inventory_usd: float,
    now: float,
    observation: FairObservation | None = None,
    policy: FreshnessPolicy | None = None,
) -> MarketEvaluation:
    """Pure evaluation pipeline for a single binary market (first failure wins)."""

    def _skip(reason: str) -> MarketEvaluation:
        return MarketEvaluation(
            event_id=view.event_id,
            market_id=view.market_id,
            outcome="SKIPPED",
            reason=reason,
            sides=(),
            committed_after=float(committed),
        )

    if len(view.outcomes) != 2:
        return _skip("NOT_TWO_SIDED")

    if view.mins_to_start is None:
        return _skip("WINDOW_UNKNOWN")
    if view.mins_to_start > cfg.window_open_min:
        return _skip("TOO_EARLY")
    if view.mins_to_start < cfg.window_close_min:
        return _skip("INSIDE_CLOSE_BUFFER")

    if observation is not None and policy is not None:
        decision = policy.evaluate_entry(observation)
        if not decision.allowed:
            return _skip(decision.reason)
    elif float(now) - view.sample_ts > cfg.snapshot_max_age_sec:
        return _skip("STALE_SNAPSHOT")

    if view.spread < cfg.min_book_spread:
        return _skip("SPREAD_TOO_TIGHT")

    if min(o.touch_qty for o in view.outcomes) < cfg.min_touch_qty:
        return _skip("TOUCH_TOO_THIN")

    if fair_prob0 is None or not (0.0 < float(fair_prob0) < 1.0):
        return _skip("FAIR_MISSING")

    fair0 = float(fair_prob0)
    fair1 = 1.0 - fair0
    skew_units = (float(net_inventory_usd) / cfg.base_quote_usd) if cfg.base_quote_usd > 0.0 else 0.0

    drag_coef = resolved_fee_coef(cfg)
    pre0 = fair0 - cfg.quote_offset - cfg.inventory_skew_per_unit * skew_units
    pre1 = fair1 - cfg.quote_offset + cfg.inventory_skew_per_unit * skew_units
    raw_target0 = pre0 - expected_fee_drag(min(0.99, max(0.01, pre0)), drag_coef)
    raw_target1 = pre1 - expected_fee_drag(min(0.99, max(0.01, pre1)), drag_coef)
    targets = (
        max(0.01, min(0.99, raw_target0)),
        max(0.01, min(0.99, raw_target1)),
    )

    cap_usd = cfg.max_net_per_market_multiple * cfg.base_quote_usd
    inv_dropped: set[int] = set()
    if net_inventory_usd >= cap_usd:
        inv_dropped.add(0)
    if net_inventory_usd <= -cap_usd:
        inv_dropped.add(1)

    headroom = min(float(balance), cfg.aggregate_cap_usd) - float(committed)
    kept_sides: list[QuoteSide] = []
    headroom_bound_drops = 0
    min_stake_drops = 0
    config_cap = min(cfg.base_quote_usd, cfg.per_quote_cap_usd)

    for idx in (0, 1):
        if idx in inv_dropped:
            continue
        stake = min(config_cap, headroom)
        if stake < cfg.min_stake_usd:
            if config_cap >= cfg.min_stake_usd and headroom < cfg.min_stake_usd:
                headroom_bound_drops += 1
            else:
                min_stake_drops += 1
            continue
        ov = view.outcomes[idx]
        target = targets[idx]
        kept_sides.append(
            QuoteSide(
                strike_id=ov.strike_id,
                outcome_index=idx,
                outcome_name=ov.name,
                american_price=prob_to_american_conservative(target),
                target_prob=target,
                stake_usd=float(stake),
            )
        )
        headroom -= stake

    if not kept_sides:
        if len(inv_dropped) == 2:
            return _skip("INVENTORY_CAP")
        if headroom_bound_drops > 0 and min_stake_drops == 0:
            return _skip("AGGREGATE_CAP")
        return _skip("MIN_STAKE")

    committed_after = float(committed) + sum(s.stake_usd for s in kept_sides)
    return MarketEvaluation(
        event_id=view.event_id,
        market_id=view.market_id,
        outcome="QUOTED",
        reason="",
        sides=tuple(kept_sides),
        committed_after=committed_after,
    )


@dataclass
class ExposureBook:
    """Tracks open quotes, filled unsettled stakes, and signed net inventory per market."""

    open_quotes: dict[str, float] = field(default_factory=dict)
    filled_unsettled: dict[str, tuple[str, int, float]] = field(default_factory=dict)
    net_by_market: dict[str, float] = field(default_factory=dict)

    def committed(self) -> float:
        return sum(self.open_quotes.values()) + sum(stake for (_, _, stake) in self.filled_unsettled.values())

    def net_inventory(self, market_id: str) -> float:
        return float(self.net_by_market.get(market_id, 0.0))

    def add_open(self, external_id: str, stake: float) -> None:
        self.open_quotes[external_id] = float(stake)

    def mark_filled(self, external_id: str, market_id: str, outcome_index: int) -> None:
        if external_id not in self.open_quotes:
            return
        stake = self.open_quotes.pop(external_id)
        self.filled_unsettled[external_id] = (market_id, outcome_index, stake)
        sign = 1.0 if outcome_index == 0 else -1.0
        self.net_by_market[market_id] = self.net_by_market.get(market_id, 0.0) + sign * stake

    def settle(self, external_id: str) -> None:
        if external_id not in self.filled_unsettled:
            return
        market_id, outcome_index, stake = self.filled_unsettled.pop(external_id)
        sign = 1.0 if outcome_index == 0 else -1.0
        new_net = self.net_by_market.get(market_id, 0.0) - sign * stake
        if abs(new_net) < 1e-12:
            self.net_by_market.pop(market_id, None)
        else:
            self.net_by_market[market_id] = new_net

    def release(self, external_id: str) -> None:
        self.open_quotes.pop(external_id, None)

    def hydrate_filled(self, external_id: str, market_id: str, outcome_index: int, stake: float) -> None:
        """Register a filled-but-unsettled position learned from venue truth at boot."""
        self.filled_unsettled[external_id] = (market_id, int(outcome_index), float(stake))
        sign = 1.0 if outcome_index == 0 else -1.0
        self.net_by_market[market_id] = self.net_by_market.get(market_id, 0.0) + sign * float(stake)


class DecisionLog:
    """Append-only JSONL log of every ProphetX quoting evaluation and lifecycle event."""

    def __init__(
        self,
        path: str | os.PathLike[str] | None = None,
        storage_prefix: str | None = None,
        writer: Callable[[bytes, str], None] | None = None,
        clock: Callable[[], float] = time.time,
    ):
        self.path = str(path) if path is not None else None
        self.storage_prefix = storage_prefix
        self._writer = writer
        self._clock = clock
        self._buf: list[str] = []
        self._seq = 0
        self._lock = threading.Lock()

    def record(self, entry: dict[str, Any]) -> dict[str, Any]:
        payload = dict(entry)
        payload["kind"] = "prophetx_quote_decision"
        payload.setdefault("ts", self._clock())
        line = json.dumps(payload, default=str, sort_keys=True, ensure_ascii=True) + "\n"
        with self._lock:
            if self.path is not None:
                parent = os.path.dirname(self.path)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(self.path, "a", encoding="ascii") as fh:
                    fh.write(line)
            if self.storage_prefix is not None:
                self._buf.append(line)
        return payload

    def flush(self) -> int:
        if self.storage_prefix is None:
            return 0
        with self._lock:
            if not self._buf:
                return 0
            lines, self._buf = self._buf, []
            self._seq += 1
            seq = self._seq
        ts = datetime.fromtimestamp(self._clock(), timezone.utc)
        key = f"{self.storage_prefix}/{ts.date().isoformat()}/{ts.strftime('%H%M%S')}_{seq:05d}.jsonl"
        try:
            writer = self._writer
            if writer is None:
                from mlb_core.storage import write_bytes as writer
            writer("".join(lines).encode("ascii"), key)
        except Exception as exc:  # noqa: BLE001 -- preserve buffer on failed flush
            log.warning("decision log flush to %s failed (%d lines kept): %r", key, len(lines), exc)
            with self._lock:
                self._buf = lines + self._buf
            return 0
        return len(lines)


class GcsFlagSource:
    """GCS/storage-backed ENABLE/STOP flag reader; unreadable fails closed as stopped."""

    def __init__(
        self,
        enable_key: str = ENABLE_KEY,
        stop_key: str = STOP_KEY,
        exists_fn: Callable[[str], bool] | None = None,
    ):
        self.enable_key = enable_key
        self.stop_key = stop_key
        self._exists_fn = exists_fn

    def flags(self) -> tuple[bool, bool, bool]:
        try:
            exists_fn = self._exists_fn
            if exists_fn is None:
                from mlb_core.storage import exists as exists_fn
            enabled = bool(exists_fn(self.enable_key))
            stopped = bool(exists_fn(self.stop_key))
            return (enabled, stopped, True)
        except Exception:  # noqa: BLE001 -- fail closed on unreadable flag store
            return (False, True, False)


class FileFlagSource:
    """Local-directory ENABLE/STOP flag reader; missing directory fails closed as stopped."""

    def __init__(self, directory: str | os.PathLike[str]):
        self.directory = Path(directory)

    def flags(self) -> tuple[bool, bool, bool]:
        try:
            if not self.directory.is_dir():
                return (False, True, False)
            enabled = (self.directory / "ENABLE").exists()
            stopped = (self.directory / "STOP").exists()
            return (enabled, stopped, True)
        except Exception:  # noqa: BLE001 -- fail closed on unreadable directory
            return (False, True, False)


class DryRunClient:
    """Zero-network offline stub client recording order submissions and cancellations."""

    def __init__(self, balance: float = 0.0):
        self.balance = float(balance)
        self.attempts: list[dict[str, Any]] = []
        self.cancels: list[dict[str, Any]] = []

    def submit_order(
        self,
        strike_id: str,
        price: int,
        quantity: float,
        external_id: str,
        order_strategy: str = "ALO",
    ) -> dict[str, Any]:
        self.attempts.append(
            {
                "strike_id": strike_id,
                "price": int(price),
                "quantity": float(quantity),
                "external_id": external_id,
                "order_strategy": order_strategy,
            }
        )
        return {"order_id": f"dryrun-{len(self.attempts)}", "external_id": external_id}

    def cancel_order(
        self,
        order_id: str | None = None,
        external_id: str | None = None,
    ) -> dict[str, Any]:
        self.cancels.append({"action": "cancel_order", "order_id": order_id, "external_id": external_id})
        return {}

    def cancel_all_orders(
        self,
        event_id: str | int | None = None,
        market_id: str | int | None = None,
    ) -> dict[str, Any]:
        self.cancels.append({"action": "cancel_all_orders", "event_id": event_id, "market_id": market_id})
        return {}

    def get_balance(self) -> dict[str, float]:
        return {"balance": self.balance}

    def available_balance(self) -> float:
        return float(self.balance)


class ProphetXQuoter:
    """Two-sided game-lines quoter wrapping fair provider, flags, exposure book, and decision log."""

    def __init__(
        self,
        client,
        fair_provider,
        flag_source,
        decision_log: DecisionLog,
        cfg: ProphetXQuoterConfig = ProphetXQuoterConfig(),
        clock: Callable[[], float] = time.time,
        env: Mapping[str, str] | None = None,
        open_state_provider: Callable[[], Mapping[str, Any]] | None = None,
    ):
        self.client = client
        self.fair_provider = fair_provider
        self.flag_source = flag_source
        self.decision_log = decision_log
        self.cfg = cfg
        self._clock = clock
        self._env = os.environ if env is None else env
        self._open_state_provider = open_state_provider
        self.balance = 0.0
        self.exposure = ExposureBook()
        self._orders_meta: dict[str, tuple[str, int]] = {}
        self._open_ts: dict[str, float] = {}
        self._policy = FreshnessPolicy(cfg.freshness)
        self._resting: dict[str, tuple[RestingQuote, FairObservation]] = {}
        self._lock = threading.RLock()

    def _observation(self, view: BookView, now: float) -> FairObservation | None:
        fn = getattr(self.fair_provider, "fair_observation", None)
        if not callable(fn):
            return None
        try:
            return fn(view, now)
        except Exception as exc:  # noqa: BLE001 -- observation failure must never break the cycle
            log.warning("fair_observation failed for market %s: %r", view.market_id, exc)
            return None

    def _record_decision_tick(self, view: BookView, obs: FairObservation, now: float) -> None:
        leader = designated_leader(obs)
        self.decision_log.record({
            "event": "DECISION_TICK",
            "event_id": view.event_id,
            "market_id": view.market_id,
            "outcome": "DECISION_TICK",
            "reason": "",
            "fair_prob0": obs.fair_prob0,
            "snapshot_age_s": obs.snapshot_age_sec,
            "fair_age_s": obs.fair_age_sec,
            "n_fresh_books": obs.n_fresh_books,
            "dispersion_c": obs.dispersion_c,
            "leader_book": leader.book if leader is not None else None,
            "leader_prob": leader.prob if leader is not None else None,
            "leader_age_s": (obs.eval_ts - leader.tick_ts) if leader is not None else None,
            "books": [
                {"book": b.book, "prob": b.prob, "age_s": obs.eval_ts - b.tick_ts, "tier": b.tier, "weight": b.weight}
                for b in obs.books
            ],
            "ts": now,
        })

    def _drop_resting(self, external_id: str) -> None:
        self._resting.pop(external_id, None)

    def _cancel_order_timed(self, external_id: str) -> float | None:
        """Cancel one order; return the ack latency in seconds on the quoter clock.

        This is the cancel-latency measurement substrate the Q10 precondition
        requires: every quoter-initiated cancel records how long the venue (or
        the offline stub) took to acknowledge. Returns None when the cancel
        raised; the caller releases the exposure regardless, as today.
        """
        t0 = self._clock()
        try:
            self.client.cancel_order(external_id=external_id)
        except Exception as exc:  # noqa: BLE001 -- best-effort cancel; release regardless
            log.warning("cancel_order failed for %s: %r", external_id, exc)
            return None
        return self._clock() - t0

    def _cancel_single_quote(
        self,
        external_id: str,
        market_id: str,
        reason: str,
        event: str,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        latency = self._cancel_order_timed(external_id)
        self.exposure.release(external_id)
        self._drop_resting(external_id)
        self._open_ts.pop(external_id, None)
        record: dict[str, Any] = {
            "event": event,
            "external_id": external_id,
            "market_id": market_id,
            "outcome": event,
            "reason": reason,
            "cancel_ack_latency_s": latency,
            "committed_after": self.exposure.committed(),
            "ts": self._clock(),
        }
        if details is not None:
            record["trigger"] = dict(details)
        self.decision_log.record(record)

    def _cancel_market_quotes(self, market_id: str, reason: str, event: str) -> int:
        cancelled = 0
        for eid in list(self.exposure.open_quotes):
            if self._orders_meta.get(eid, ("", 0))[0] == market_id:
                self._cancel_single_quote(eid, market_id, reason, event)
                cancelled += 1
        return cancelled

    def hydrate_open_state(self, state: Mapping[str, Any]) -> dict[str, int]:
        """Rebuild the exposure book from venue truth at boot (Neon Blocker C).

        `state` carries NORMALIZED rows -- the same discipline as
        sweep_settlements: venue payload shapes are sandbox-verification
        items and are deliberately not guessed here:
          {"open_orders": [{"external_id", "market_id", "outcome_index", "stake_usd", "ts"?}],
           "filled_unsettled": [{"external_id", "market_id", "outcome_index", "stake_usd"}]}
        Hydrated open orders carry no RestingQuote state, so resting delta
        checks skip them; TTL expiry and reconcile still manage them.
        """
        counts = {"open_orders": 0, "filled_unsettled": 0}
        for row in state.get("open_orders") or ():
            ext = str(row["external_id"])
            mid = str(row["market_id"])
            idx = int(row["outcome_index"])
            stake = float(row["stake_usd"])
            self.exposure.add_open(ext, stake)
            self._orders_meta[ext] = (mid, idx)
            if row.get("ts") is not None:
                self._open_ts[ext] = float(row["ts"])
            counts["open_orders"] += 1
        for row in state.get("filled_unsettled") or ():
            ext = str(row["external_id"])
            mid = str(row["market_id"])
            idx = int(row["outcome_index"])
            stake = float(row["stake_usd"])
            self.exposure.hydrate_filled(ext, mid, idx, stake)
            self._orders_meta.setdefault(ext, (mid, idx))
            counts["filled_unsettled"] += 1
        return counts

    def start(self) -> None:
        with self._lock:
            self.balance = float(self.client.available_balance())
            hydration: dict[str, Any] = {"mode": "not_configured", "open_orders": 0, "filled_unsettled": 0}
            if self._open_state_provider is not None:
                try:
                    counts = self.hydrate_open_state(self._open_state_provider() or {})
                except Exception as exc:
                    self.decision_log.record(
                        {
                            "event": "HYDRATION_FAILED",
                            "outcome": "HYDRATION_FAILED",
                            "reason": "HYDRATION_FAILED",
                            "error": repr(exc)[:200],
                            "ts": self._clock(),
                        }
                    )
                    raise RuntimeError("start() hydration failed; refusing to quote on unknown venue state") from exc
                hydration = {"mode": "provider", **counts}
            enabled, stopped, readable = self.flag_source.flags()
            self.decision_log.record(
                {
                    "event": "SESSION_START",
                    "outcome": "SESSION_START",
                    "reason": "",
                    "enabled": enabled,
                    "stopped": stopped,
                    "readable": readable,
                    "env_enabled": self._env.get(ENABLE_ENV) == "1",
                    "balance": self.balance,
                    "hydration": hydration,
                    "ts": self._clock(),
                }
            )

    def _expire_ttl(self, now: float) -> None:
        """Cancel open quotes older than cfg.quote_ttl_sec (60-min price-band TTL, RUL-20261124 (c)).

        Resting orders persist on the venue until filled, cancelled, or wiped at go-live;
        without this, a quote anchored to a stale fair would rest indefinitely. Also prunes
        submit timestamps for quotes no longer open.
        """
        for external_id in list(self._open_ts):
            if external_id not in self.exposure.open_quotes:
                self._open_ts.pop(external_id, None)
                self._drop_resting(external_id)
                continue
            if now - self._open_ts[external_id] <= self.cfg.quote_ttl_sec:
                continue
            latency = self._cancel_order_timed(external_id)
            self.exposure.release(external_id)
            self._open_ts.pop(external_id, None)
            self._drop_resting(external_id)
            self.decision_log.record(
                {
                    "event": "ORDER_CLOSED",
                    "external_id": external_id,
                    "outcome": "ORDER_CLOSED",
                    "reason": "ttl_expired",
                    "cancel_ack_latency_s": latency,
                    "committed_after": self.exposure.committed(),
                    "ts": now,
                }
            )

    def quote_cycle(self, views: Sequence[BookView]) -> list[MarketEvaluation]:
        with self._lock:
            now = self._clock()
            enabled, stopped, readable = self.flag_source.flags()
            if not readable:
                self.decision_log.record(
                    {
                        "event": "EVALUATION",
                        "event_id": "",
                        "market_id": "",
                        "outcome": "SKIPPED",
                        "reason": "FLAG_UNREADABLE",
                        "ts": now,
                    }
                )
                return []
            if stopped:
                self.cancel_all_open("STOP")
                self.decision_log.record(
                    {
                        "event": "EVALUATION",
                        "event_id": "",
                        "market_id": "",
                        "outcome": "SKIPPED",
                        "reason": "STOPPED",
                        "ts": now,
                    }
                )
                return []
            if not enabled or self._env.get(ENABLE_ENV) != "1":
                self.decision_log.record(
                    {
                        "event": "EVALUATION",
                        "event_id": "",
                        "market_id": "",
                        "outcome": "SKIPPED",
                        "reason": "DISABLED",
                        "ts": now,
                    }
                )
                return []

            self._expire_ttl(now)
            open_markets = {
                self._orders_meta[e][0]
                for e in self.exposure.open_quotes
                if e in self._orders_meta
            }
            evals: list[MarketEvaluation] = []
            for view in views:
                obs: FairObservation | None = None
                if view.market_id in open_markets:
                    if view.mins_to_start is not None and view.mins_to_start < self.cfg.window_close_min:
                        self._cancel_market_quotes(view.market_id, "T15_SWEEP", "CANCEL_SWEEP")
                        open_markets.discard(view.market_id)
                    else:
                        obs = self._observation(view, now)
                        if obs is not None:
                            self._record_decision_tick(view, obs, now)
                        pull_reason: str | None = None
                        reprice_triggered = False
                        if obs is not None:
                            market_eids = [
                                eid
                                for eid in list(self.exposure.open_quotes)
                                if self._orders_meta.get(eid, ("", 0))[0] == view.market_id
                                and eid in self._resting
                            ]
                            for eid in market_eids:
                                rq, q_obs = self._resting[eid]
                                dec = self._policy.evaluate_resting(rq, q_obs, obs)
                                if dec.action in ("PULL", "REPRICE"):
                                    self._cancel_single_quote(
                                        eid,
                                        view.market_id,
                                        dec.reason,
                                        "RESTING_PULL",
                                        details=dec.details,
                                    )
                                    if dec.action == "PULL" and pull_reason is None:
                                        pull_reason = dec.reason
                                    elif dec.action == "REPRICE":
                                        reprice_triggered = True
                        if pull_reason is not None:
                            self.decision_log.record(
                                {
                                    "event": "EVALUATION",
                                    "event_id": view.event_id,
                                    "market_id": view.market_id,
                                    "outcome": "SKIPPED",
                                    "reason": pull_reason,
                                    "ts": now,
                                }
                            )
                            evals.append(
                                MarketEvaluation(
                                    event_id=view.event_id,
                                    market_id=view.market_id,
                                    outcome="SKIPPED",
                                    reason=pull_reason,
                                    sides=(),
                                    committed_after=self.exposure.committed(),
                                )
                            )
                            continue
                        still_open = any(
                            self._orders_meta.get(e, ("", 0))[0] == view.market_id
                            for e in self.exposure.open_quotes
                        )
                        if reprice_triggered and not still_open:
                            open_markets.discard(view.market_id)
                        else:
                            # Resting quotes from an earlier cycle are still working on this
                            # market; never stack a duplicate pair on top of them.
                            self.decision_log.record(
                                {
                                    "event": "EVALUATION",
                                    "event_id": view.event_id,
                                    "market_id": view.market_id,
                                    "outcome": "SKIPPED",
                                    "reason": "ALREADY_OPEN",
                                    "ts": now,
                                }
                            )
                            evals.append(
                                MarketEvaluation(
                                    event_id=view.event_id,
                                    market_id=view.market_id,
                                    outcome="SKIPPED",
                                    reason="ALREADY_OPEN",
                                    sides=(),
                                    committed_after=self.exposure.committed(),
                                )
                            )
                            continue
                if obs is None:
                    obs = self._observation(view, now)
                    if obs is not None:
                        self._record_decision_tick(view, obs, now)
                fair = self.fair_provider.fair_prob0(view)
                ev = evaluate_market(
                    view,
                    fair,
                    cfg=self.cfg,
                    balance=self.balance,
                    committed=self.exposure.committed(),
                    net_inventory_usd=self.exposure.net_inventory(view.market_id),
                    now=now,
                    observation=obs,
                    policy=self._policy if obs is not None else None,
                )
                evals.append(ev)
                self.decision_log.record(
                    {
                        "event": "EVALUATION",
                        "event_id": ev.event_id,
                        "market_id": ev.market_id,
                        "outcome": ev.outcome,
                        "reason": ev.reason,
                        "sides": [
                            {
                                "strike_id": s.strike_id,
                                "outcome_index": s.outcome_index,
                                "outcome_name": s.outcome_name,
                                "american_price": s.american_price,
                                "target_prob": s.target_prob,
                                "stake_usd": s.stake_usd,
                            }
                            for s in ev.sides
                        ],
                        "committed_after": ev.committed_after,
                        "ts": now,
                    }
                )
                if ev.outcome != "QUOTED":
                    continue

                for side in ev.sides:
                    external_id = _deterministic_external_id(
                        ev.market_id,
                        side.strike_id,
                        side.outcome_index,
                        side.american_price,
                        side.stake_usd,
                        now,
                    )
                    try:
                        resp = self.client.submit_order(
                            strike_id=side.strike_id,
                            price=side.american_price,
                            quantity=side.stake_usd,
                            external_id=external_id,
                            order_strategy="ALO",
                        )
                    except Exception as exc:  # noqa: BLE001 -- do not record open exposure on failure
                        self.decision_log.record(
                            {
                                "event": "SUBMIT_ERROR",
                                "event_id": ev.event_id,
                                "market_id": ev.market_id,
                                "external_id": external_id,
                                "strike_id": side.strike_id,
                                "american_price": side.american_price,
                                "stake_usd": side.stake_usd,
                                "outcome": "SUBMIT_ERROR",
                                "reason": "SUBMIT_ERROR",
                                "error": repr(exc)[:200],
                                "ts": self._clock(),
                            }
                        )
                        continue

                    self.exposure.add_open(external_id, side.stake_usd)
                    self._orders_meta[external_id] = (ev.market_id, side.outcome_index)
                    self._open_ts[external_id] = self._clock()
                    if obs is not None:
                        side_targets = {s.outcome_index: s.target_prob for s in ev.sides}
                        self._resting[external_id] = (
                            RestingQuote(
                                market_id=ev.market_id,
                                event_id=ev.event_id,
                                fair_prob0_at_quote=float(fair),
                                target_prob0=side_targets.get(0, float(fair)),
                                target_prob1=side_targets.get(1, 1.0 - float(fair)),
                                quoted_ts=now,
                                regime=self._policy.regime_of(obs),
                            ),
                            obs,
                        )
                    open_markets.add(ev.market_id)
                    resp_dict = resp if isinstance(resp, dict) else {}
                    data_dict = resp_dict.get("data") if isinstance(resp_dict.get("data"), dict) else {}
                    order_id = str(
                        resp_dict.get("order_id")
                        or data_dict.get("order_id")
                        or resp_dict.get("id")
                        or ""
                    )
                    self.decision_log.record(
                        {
                            "event": "QUOTED",
                            "event_id": ev.event_id,
                            "market_id": ev.market_id,
                            "external_id": external_id,
                            "order_id": order_id,
                            "strike_id": side.strike_id,
                            "outcome_index": side.outcome_index,
                            "american_price": side.american_price,
                            "fair_prob0": (float(fair) if fair is not None else None),
                            "target_prob": side.target_prob,
                            "stake_usd": side.stake_usd,
                            "outcome": "QUOTED",
                            "reason": "",
                            "committed_after": self.exposure.committed(),
                            "ts": self._clock(),
                        }
                    )

            return evals

    def on_order_update(
        self,
        external_id: str,
        status: str,
        market_id: str | None = None,
        outcome_index: int | None = None,
        simulated: bool = False,
    ) -> None:
        with self._lock:
            st = str(status).lower()
            if st == "filled":
                meta = self._orders_meta.get(external_id)
                mkt_id = market_id if market_id is not None else (meta[0] if meta is not None else "")
                out_idx = outcome_index if outcome_index is not None else (meta[1] if meta is not None else 0)
                self.exposure.mark_filled(external_id, mkt_id, out_idx)
                self._drop_resting(external_id)
                try:
                    self.balance = float(self.client.available_balance())
                except Exception:  # noqa: BLE001 -- retain prior balance if refresh fails
                    log.warning("balance refresh after fill of %s failed", external_id, exc_info=True)
                record: dict[str, Any] = {
                    "event": "FILLED",
                    "external_id": external_id,
                    "market_id": mkt_id,
                    "outcome_index": out_idx,
                    "outcome": "FILLED",
                    "reason": "",
                    "balance": self.balance,
                    "net_inventory_usd": self.exposure.net_inventory(mkt_id),
                    "committed_after": self.exposure.committed(),
                    "ts": self._clock(),
                }
                if simulated:
                    record["simulated"] = True
                self.decision_log.record(record)
            elif st in {"cancelled", "expired", "wiped"}:
                self.exposure.release(external_id)
                self._drop_resting(external_id)
                self.decision_log.record(
                    {
                        "event": "ORDER_CLOSED",
                        "external_id": external_id,
                        "outcome": "ORDER_CLOSED",
                        "reason": st,
                        "committed_after": self.exposure.committed(),
                        "ts": self._clock(),
                    }
                )

    def reconcile(self, open_external_ids: set[str]) -> None:
        with self._lock:
            for external_id in list(self.exposure.open_quotes):
                if external_id not in open_external_ids:
                    self.exposure.release(external_id)
                    self._drop_resting(external_id)
                    self.decision_log.record(
                        {
                            "event": "ORDER_CLOSED",
                            "external_id": external_id,
                            "outcome": "ORDER_CLOSED",
                            "reason": "reconciled_out",
                            "committed_after": self.exposure.committed(),
                            "ts": self._clock(),
                        }
                    )

    def settle(self, external_id: str, won: bool | None) -> None:
        with self._lock:
            self.exposure.settle(external_id)
            self._drop_resting(external_id)
            try:
                self.balance = float(self.client.available_balance())
            except Exception:  # noqa: BLE001 -- keep last known balance on failed refresh
                log.warning("balance refresh after settlement of %s failed", external_id, exc_info=True)
            self.decision_log.record(
                {
                    "event": "SETTLED",
                    "external_id": external_id,
                    "outcome": "SETTLED",
                    "reason": "",
                    "won": won,
                    "balance": self.balance,
                    "committed_after": self.exposure.committed(),
                    "ts": self._clock(),
                }
            )

    def sweep_settlements(self, rows: Sequence[dict[str, Any]]) -> list[str]:
        """Settle filled-unsettled quotes from normalized settlement rows.

        Rows must already be normalized into `{"external_id": str, "settled": bool, "won": bool | None}`.
        Live wiring maps venue `get_order_history`/`get_trades` payloads into this shape; exact venue
        payload shapes are sandbox-verification items, so that mapping is deliberately NOT guessed here.
        """
        settled: list[str] = []
        with self._lock:
            for row in rows or ():
                if not isinstance(row, dict) or not row.get("settled"):
                    continue
                ext_id = str(row.get("external_id") or "")
                if ext_id in self.exposure.filled_unsettled:
                    self.settle(ext_id, row.get("won"))
                    settled.append(ext_id)
        return settled

    def cancel_all_open(self, reason: str) -> int:
        with self._lock:
            open_ids = list(self.exposure.open_quotes)
            latencies: dict[str, float | None] = {}
            for ext_id in open_ids:
                latencies[ext_id] = self._cancel_order_timed(ext_id)
                self.exposure.release(ext_id)
                self._drop_resting(ext_id)
            self.decision_log.record(
                {
                    "event": "CANCEL_ALL",
                    "outcome": "CANCEL_ALL",
                    "reason": reason,
                    "count": len(open_ids),
                    "cancel_ack_latency_s": latencies,
                    "committed_after": self.exposure.committed(),
                    "ts": self._clock(),
                }
            )
            return len(open_ids)


def build_orders_client(
    access_key: str | None,
    secret_key: str | None,
    env: Mapping[str, str] | None = None,
):
    """Only supported factory for `production-orders` `ProphetXClient`."""
    from mlb.execution.prophetx.client import ProphetXClient

    environ = os.environ if env is None else env
    if environ.get(ENABLE_ENV) != "1":
        raise ProductionNotEnabled(f"production quoting disabled: set {ENABLE_ENV}=1")
    return ProphetXClient(access_key, secret_key, environment="production-orders", env=environ)
