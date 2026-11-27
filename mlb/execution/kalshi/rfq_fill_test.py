"""MAK-02 $21 RFQ fill-test quoter, pure gate pipeline, exposure book, and flag sources.

Safety invariants:
- Boot default is zero live quote attempts: BOTH `KALSHI_RFQ_FILL_TEST_ENABLE=1` AND the
  remote/local ENABLE flag must be active (and STOP absent and flags readable).
- Production client construction (`build_prod_client`) is additionally gated behind
  `KALSHI_PROD_QUOTES_ARMED=1` in `KalshiClient`.
- Every evaluation, skip, quote, fill, withheld confirmation, and settlement is written to
  an append-only JSONL `DecisionLog`.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import logging
import math
import os
import queue
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Callable, Mapping

from ev.kalshi_rfq_filter import FilterConfig, RFQFilterState, classify_rfq_record
from ev.kalshi_rfq_pricer import QuoteDecision, parse_rfq
from mlb.execution.kalshi.client import KalshiAPIError, ProductionNotEnabled
from mlb.execution.kalshi.espn_tipoff import GameStateSnapshot, TipoffGate
from mlb.execution.kalshi.rfq_client import RFQProdQuoteClient
from mlb.execution.kalshi.rfq_maker import (
    RFQLedger,
    RFQMaker,
    _decimal_or_none,
    _excluded_series_class,
    _float_or_none,
    _series_of,
)
from mlb.execution.kalshi.sizing import kelly_fraction

log = logging.getLogger("kalshi_exec.rfq_fill_test")

ENABLE_ENV = "KALSHI_RFQ_FILL_TEST_ENABLE"
FLAG_PREFIX = "Kalshi/rfq_fill_test"
ENABLE_KEY = FLAG_PREFIX + "/ENABLE"
STOP_KEY = FLAG_PREFIX + "/STOP"


CAPS_ONLY_TEST_MAX_BANKROLL = 200.0  # raised Nov 26 evening: Luc set a $100 budget (account balance $171.32)

# Bound on the in-memory deleted-RFQ set (latency fix, Nov 26, 2026): FIFO eviction
# past this many ids. Observed flow is ~4-8k RFQs/day in our delivery partition, so
# 50k ids covers days of deletions while capping the set's memory on a multi-day run.
DELETED_RFQ_SET_MAX = 50_000

# Bound on the in-memory claimed-RFQ set (speed package, Nov 27, 2026): an RFQ id is
# claimed exactly once for evaluation (atomic test-and-set at intake), so stream and
# poll deliveries of the same id can never double-evaluate. FIFO eviction past this
# many ids; an evicted id simply returns to being re-evaluable, which is the pre-pool
# behavior and therefore the safe direction to fail.
CLAIMED_RFQ_SET_MAX = 100_000


@dataclass(frozen=True)
class FillTestConfig:
    per_quote_collateral_cap: float = 10.00
    aggregate_cap_abs: float = 100.00
    f0: float = 0.25                      # ratified base Kelly scalar (spec Section 3)
    tier_b_sizing: float = 0.75           # ratified Tier B live sizing (spec Section 4)
    tipoff_buffer_sec: float = 600.0      # chosen parameter: 10-minute tip-off buffer
    snapshot_max_age_sec: float = 180.0
    poll_interval_sec: float = 60.0
    sizing_mode: str = "kelly"
    eval_workers: int = 8                 # parallel evaluation pool size (speed package)
    queue_max_age_sec: float = 60.0       # dequeue age budget: older RFQs skip unpriced

    def __post_init__(self) -> None:
        if self.sizing_mode not in ("kelly", "caps_only_test"):
            raise ValueError(f"unsupported sizing_mode {self.sizing_mode!r}: expected 'kelly' or 'caps_only_test'")
        if self.eval_workers < 1:
            raise ValueError(f"eval_workers must be >= 1, got {self.eval_workers}")
        if self.queue_max_age_sec <= 0:
            raise ValueError(f"queue_max_age_sec must be > 0, got {self.queue_max_age_sec}")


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


@dataclass(frozen=True)
class FireView:
    rfq_id: str
    primary_class: str
    disposition: str
    fire_tier: str | None
    taper_weight: float | None
    flag_names: tuple[str, ...]
    collateral: float | None
    contracts: float | None
    no_bid: float | None
    p_yes_true: float | None
    game_keys: tuple[str, ...]
    ts: float


@dataclass(frozen=True)
class QuoteEvaluation:
    rfq_id: str
    outcome: str
    reason: str
    tier: str | None
    collateral: float | None
    kelly_ceiling: float
    headroom: float
    committed_after: float
    sizing_mode: str = "kelly"
    would_pass_kelly: bool = False
    kelly_mode_limit: float = 0.0
    caps_mode_limit: float = 0.0
    would_quote_other_mode: bool = False


@dataclass
class ExposureBook:
    open_quotes: dict[str, float] = field(default_factory=dict)
    filled_unsettled: dict[str, float] = field(default_factory=dict)
    # In-flight quote reservations, keyed by RFQ id (speed package): a worker that has
    # passed the caps holds its collateral here from the check-and-book critical section
    # until the submit resolves, so concurrent workers see the headroom as spent.
    reservations: dict[str, float] = field(default_factory=dict)

    def committed(self) -> float:
        return (
            sum(self.open_quotes.values())
            + sum(self.filled_unsettled.values())
            + sum(self.reservations.values())
        )

    def headroom(self, balance: float, cfg: FillTestConfig) -> float:
        return min(balance, cfg.aggregate_cap_abs) - self.committed()

    def add_open(self, quote_id: str, collateral: float) -> None:
        self.open_quotes[quote_id] = float(collateral)

    def reserve(self, rfq_id: str, collateral: float) -> None:
        self.reservations[rfq_id] = float(collateral)

    def release_reservation(self, rfq_id: str) -> None:
        self.reservations.pop(rfq_id, None)

    def convert_reservation(self, rfq_id: str, quote_id: str) -> None:
        collateral = self.reservations.pop(rfq_id, None)
        if collateral is not None:
            self.open_quotes[quote_id] = collateral

    def mark_filled(self, quote_id: str) -> None:
        if quote_id in self.open_quotes:
            self.filled_unsettled[quote_id] = self.open_quotes.pop(quote_id)

    def settle(self, quote_id: str) -> None:
        self.filled_unsettled.pop(quote_id, None)

    def release(self, quote_id: str) -> None:
        self.open_quotes.pop(quote_id, None)


def evaluate_fire(
    view: FireView,
    *,
    cfg: FillTestConfig,
    balance: float,
    committed: float,
    gate_ok: bool,
    gate_reason: str,
) -> QuoteEvaluation:
    """Pure 10-step gate pipeline in exact spec order (first failure wins)."""
    headroom = min(balance, cfg.aggregate_cap_abs) - committed

    def _skip(
        reason: str,
        ceiling: float = 0.0,
        *,
        would_pass_kelly: bool = False,
        kelly_mode_limit: float = 0.0,
        caps_mode_limit: float = 0.0,
        would_quote_other_mode: bool = False,
    ) -> QuoteEvaluation:
        return QuoteEvaluation(
            rfq_id=view.rfq_id,
            outcome="SKIPPED",
            reason=reason,
            tier=view.fire_tier,
            collateral=view.collateral,
            kelly_ceiling=ceiling,
            headroom=headroom,
            committed_after=committed,
            sizing_mode=cfg.sizing_mode,
            would_pass_kelly=would_pass_kelly,
            kelly_mode_limit=kelly_mode_limit,
            caps_mode_limit=caps_mode_limit,
            would_quote_other_mode=would_quote_other_mode,
        )

    if view.primary_class != "DENOMINATOR":
        return _skip("NOT_DENOMINATOR")
    if view.disposition != "ADMITTED_FIRE":
        return _skip(f"DISPOSITION_{view.disposition}")
    if "NON_SPORTS" in view.flag_names:
        return _skip("NON_SPORTS")
    if view.taper_weight is None:
        return _skip("TAPER_UNKNOWN")
    if view.taper_weight <= 0:
        return _skip("STALE_BOOK_45" if cfg.sizing_mode == "caps_only_test" else "STALE_ZERO")
    if view.collateral is None or view.collateral <= 0 or view.contracts is None:
        return _skip("SIZE_UNKNOWN")

    if view.p_yes_true is None or view.no_bid is None:
        ceiling = 0.0
    else:
        q = 1.0 - float(view.p_yes_true)
        kf = kelly_fraction(q, float(view.no_bid))
        sizing = cfg.tier_b_sizing if view.fire_tier == "B" else 1.0
        ceiling = balance * cfg.f0 * float(view.taper_weight) * sizing * kf

    kelly_mode_limit = min(ceiling, cfg.per_quote_collateral_cap, headroom)
    caps_mode_limit = min(cfg.per_quote_collateral_cap, headroom)
    would_pass_kelly = view.collateral <= ceiling + 1e-9
    other_limit = caps_mode_limit if cfg.sizing_mode == "kelly" else kelly_mode_limit
    would_quote_other_mode = bool(gate_ok and view.collateral <= other_limit + 1e-9)
    shadow_kw = dict(
        would_pass_kelly=would_pass_kelly,
        kelly_mode_limit=kelly_mode_limit,
        caps_mode_limit=caps_mode_limit,
        would_quote_other_mode=would_quote_other_mode,
    )

    if cfg.sizing_mode == "kelly" and view.collateral > ceiling + 1e-9:
        return _skip("KELLY_CEILING", ceiling, **shadow_kw)
    if view.collateral > cfg.per_quote_collateral_cap + 1e-9:
        return _skip("PER_QUOTE_CAP", ceiling, **shadow_kw)
    if view.collateral > headroom + 1e-9:
        return _skip("AGGREGATE_CAP", ceiling, **shadow_kw)
    if not gate_ok:
        return _skip(gate_reason, ceiling, **shadow_kw)

    return QuoteEvaluation(
        rfq_id=view.rfq_id,
        outcome="QUOTED",
        reason="",
        tier=view.fire_tier,
        collateral=view.collateral,
        kelly_ceiling=ceiling,
        headroom=headroom,
        committed_after=committed + view.collateral,
        sizing_mode=cfg.sizing_mode,
        **shadow_kw,
    )


class DecisionLog:
    """Append-only JSONL log of every fill-test evaluation and lifecycle event."""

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

    def record(self, entry: dict) -> dict:
        payload = dict(entry)
        payload["kind"] = "fill_test_decision"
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


def build_classification_record(rfq_msg: dict, decision: QuoteDecision, ts: float) -> dict:
    """Build the tape-shaped record consumed by `classify_rfq_record`, mirroring `RFQTape.record_rfq`."""
    rfq_msg = rfq_msg or {}
    raw_legs = rfq_msg.get("mve_selected_legs") or rfq_msg.get("legs") or []
    leg_tickers = [str(l.get("market_ticker") or l.get("ticker") or "") for l in raw_legs if isinstance(l, dict)]
    market_ticker = str(rfq_msg.get("market_ticker") or "")
    target_dec = _decimal_or_none(rfq_msg.get("target_cost_dollars"))
    preview_10 = target_dec is not None and target_dec == Decimal("10.00")
    excluded = _excluded_series_class(leg_tickers or [market_ticker])
    if raw_legs:
        pairs = sorted(
            f"{t}|{str(l.get('side') or '').lower()}"
            for l, t in zip(raw_legs, leg_tickers)
            if isinstance(l, dict)
        )
        combo_id = hashlib.sha256(",".join(pairs).encode("ascii", "replace")).hexdigest()
    else:
        combo_id = hashlib.sha256(market_ticker.encode("ascii", "replace")).hexdigest()

    enriched_legs: list[dict] = []
    for snap in decision.legs or ():
        leg = dict(snap or {})
        if "series" not in leg:
            leg["series"] = _series_of(leg.get("ticker"))
        if "age_sec" not in leg:
            fv_ts = leg.get("fv_updated_ts")
            leg["age_sec"] = (ts - float(fv_ts)) if fv_ts is not None else None
        leg.setdefault("assumed_leg", False)
        leg.setdefault("pricing_source", "book")
        enriched_legs.append(leg)

    return {
        "rfq": rfq_msg,
        "rfq_id": str(rfq_msg.get("id") or rfq_msg.get("rfq_id") or ""),
        "legs": enriched_legs,
        "notes": decision.notes,
        "is_fire": decision.action == "QUOTE",
        "preview_10": preview_10,
        "excluded_series_class": excluded,
        "creator_id": rfq_msg.get("creator_id"),
        "combo_id": combo_id,
        "ts": ts,
        "target_cost_dollars_num": float(target_dec) if target_dec is not None else None,
        "contracts_fp_num": _float_or_none(rfq_msg.get("contracts_fp", rfq_msg.get("contracts"))),
        "n_legs": len(raw_legs) if raw_legs else 1,
        "in_denominator": (not preview_10 and excluded == "none"),
    }


def build_fire_view(rfq_msg: dict, decision: QuoteDecision, stamp: dict, ts: float) -> FireView:
    """Normalize a live (rfq_msg, QuoteDecision, classifier stamp) tuple into a `FireView`."""
    rfq_msg = rfq_msg or {}
    rfq_id = str(rfq_msg.get("id") or rfq_msg.get("rfq_id") or decision.rfq_id or "")
    game_keys = tuple(
        sorted({str(leg["game_key"]) for leg in (decision.legs or ()) if isinstance(leg, dict) and leg.get("game_key")})
    )
    return FireView(
        rfq_id=rfq_id,
        primary_class=str(stamp["primary_class"]),
        disposition=str(stamp["disposition"]),
        fire_tier=stamp.get("fire_tier"),
        taper_weight=stamp.get("taper_weight"),
        flag_names=tuple(stamp.get("flag_names") or ()),
        collateral=decision.collateral,
        contracts=decision.contracts,
        no_bid=decision.no_bid,
        p_yes_true=decision.p_yes_true,
        game_keys=game_keys,
        ts=ts,
    )


class DryRunClient:
    """Zero-network offline stub client recording quote attempts and returning synthetic ids."""

    def __init__(self, balance: float = 21.00):
        self.balance = float(balance)
        self.attempts: list[dict] = []
        self.confirms: list[dict] = []
        self.deletes: list[str] = []

    def create_quote(self, rfq_id: str, yes_bid_fp: str, no_bid_fp: str, **kw) -> dict:
        self.attempts.append({"rfq_id": rfq_id, "yes_bid_fp": yes_bid_fp, "no_bid_fp": no_bid_fp, **kw})
        return {"id": f"dryrun-{len(self.attempts)}"}

    def confirm_quote(self, quote_id: str, rfq_id: str | None = None) -> dict:
        self.confirms.append({"quote_id": quote_id, "rfq_id": rfq_id})
        return {}

    def delete_quote(self, quote_id: str) -> dict:
        self.deletes.append(quote_id)
        return {}

    def get_balance(self) -> dict:
        return {"balance_dollars": f"{self.balance:.2f}"}


_SIZE_FIELD_NAMES = ("contracts_fp", "contracts", "target_cost_dollars", "target_cost_centi_cents")


def size_fields_of(msg: dict) -> dict:
    """The size fields of a raw RFQ payload, exactly as received (names + raw values)."""
    msg = msg or {}
    return {k: msg[k] for k in _SIZE_FIELD_NAMES if k in msg}


def rfq_created_ts(msg: dict) -> float | None:
    """Kalshi's creation timestamp for an RFQ payload as epoch seconds, or None.

    The wire carries `created_ts` as an ISO-8601 UTC string on BOTH the rfq_created
    websocket payload and the REST RFQ object (verified on the 2026-11-26 production
    tape: present on 60/60 sampled payloads across both sources). A numeric epoch is
    also accepted defensively. Absence or an unparseable value returns None; callers
    treat None as 'age unknown', never as epoch 0.
    """
    raw = (msg or {}).get("created_ts")
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            pass
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.timestamp()
    return None


def sort_rfqs_newest_first(rfqs: list[dict]) -> list[dict]:
    """Order an intake batch newest-first by Kalshi creation time.

    RFQs whose creation time is unknown sort after every timestamped one and keep
    their original relative order (the sort is stable), so a fresh RFQ is always
    priced before a stale one, never the reverse.
    """

    def _key(msg: dict) -> float:
        ts = rfq_created_ts(msg)
        return ts if ts is not None else float("-inf")

    return sorted(rfqs, key=_key, reverse=True)


class FillTestQuoter:
    """Live/offline fill-test RFQ quoter wrapping pricer, classifier, tip-off gate, and exposure book."""

    def __init__(
        self,
        pricer,
        client,
        ledger: RFQLedger,
        maker: RFQMaker,
        gate: TipoffGate,
        snapshot_provider: Callable[[], GameStateSnapshot | None],
        flag_source,
        balance_provider: Callable[[], float],
        decision_log: DecisionLog,
        cfg: FillTestConfig = FillTestConfig(),
        clock: Callable[[], float] = time.time,
        env: Mapping[str, str] | None = None,
    ):
        self.pricer = pricer
        self.client = client
        self.ledger = ledger
        self.maker = maker
        self.gate = gate
        self.snapshot_provider = snapshot_provider
        self.flag_source = flag_source
        self.balance_provider = balance_provider
        self.decision_log = decision_log
        self.cfg = cfg
        self._clock = clock
        self._env = os.environ if env is None else env
        self.balance = 0.0
        self.exposure = ExposureBook()
        # RFQ ids Kalshi has told us (rfq_deleted) are gone: never price them, never
        # submit to them. Insertion-ordered so eviction is FIFO past DELETED_RFQ_SET_MAX.
        self._deleted_rfqs: OrderedDict[str, float] = OrderedDict()
        self._filter_state = RFQFilterState()
        pcfg = getattr(pricer, "cfg", None)
        self._filter_cfg = (
            FilterConfig(min_legs=pcfg.min_legs)
            if pcfg is not None and hasattr(pcfg, "min_legs")
            else FilterConfig()
        )
        # Locking (speed package): the pre-pool code held one RLock around the whole
        # evaluation, which serialized pricing AND blocked the confirm path behind it.
        # The locks are now leaf-level, with a strict partial order (lifecycle lock
        # first, leaf locks singly, never the reverse):
        # - _lock: lifecycle events only (quote_accepted/executed, rfq_deleted,
        #   settle, sweep) -- serialized exactly as before, never held by workers.
        # - _set_lock: the deleted-RFQ set and the claimed-RFQ set.
        # - _exposure_lock: the exposure book and balance reads/writes on the
        #   evaluation path, including the check-and-book critical section.
        # - _filter_lock: classify_rfq_record (RFQFilterState is streaming state and
        #   is not thread-safe; classification is cheap next to copula pricing).
        # The ledger and the decision log carry their own internal locks.
        self._lock = threading.RLock()
        self._set_lock = threading.Lock()
        self._exposure_lock = threading.Lock()
        self._filter_lock = threading.Lock()
        # Claimed RFQ ids: atomic test-and-set at intake guarantees an RFQ is
        # evaluated at most once even when stream and poll deliver it concurrently.
        self._claimed_rfqs: OrderedDict[str, float] = OrderedDict()
        # Parallel evaluation pool: priority queue newest-first by Kalshi creation
        # time (unknown ages last), a monotonic sequence as stable tiebreak so heap
        # comparisons never reach the payload dicts.
        self._eval_queue: queue.PriorityQueue = queue.PriorityQueue()
        self._eval_seq = itertools.count()
        self._eval_threads: list[threading.Thread] = []
        self._pool_stop = threading.Event()
        self._pending_cond = threading.Condition()
        self._pending_evals = 0

    def start(self) -> None:
        with self._lock:
            self.balance = float(self.balance_provider())
            if self.cfg.sizing_mode == "caps_only_test" and (
                self.cfg.aggregate_cap_abs > CAPS_ONLY_TEST_MAX_BANKROLL
                or self.balance > CAPS_ONLY_TEST_MAX_BANKROLL
            ):
                self.decision_log.record({
                    "event": "SESSION_START_REFUSED",
                    "rfq_id": "",
                    "outcome": "SESSION_START_REFUSED",
                    "reason": "CAPS_ONLY_TEST_BANKROLL_LIMIT",
                    "balance": self.balance,
                    "aggregate_cap_abs": self.cfg.aggregate_cap_abs,
                    "sizing_mode": self.cfg.sizing_mode,
                })
                raise RuntimeError(
                    "caps_only_test refuses to start: bankroll/cap above the $200 test limit"
                )
            enabled, stopped, readable = self.flag_source.flags()
            self.decision_log.record({
                "event": "SESSION_START",
                "rfq_id": "",
                "outcome": "SESSION_START",
                "reason": "",
                "balance": self.balance,
                "sizing_mode": self.cfg.sizing_mode,
                "enabled": enabled,
                "stopped": stopped,
                "readable": readable,
                "env_enabled": self._env.get(ENABLE_ENV) == "1",
            })

    def _skip_result(self, rfq_id: str, reason: str, collateral: float | None = None) -> QuoteEvaluation:
        with self._exposure_lock:
            committed = self.exposure.committed()
            balance = self.balance
        headroom = min(balance, self.cfg.aggregate_cap_abs) - committed
        return QuoteEvaluation(
            rfq_id=rfq_id,
            outcome="SKIPPED",
            reason=reason,
            tier=None,
            collateral=collateral,
            kelly_ceiling=0.0,
            headroom=headroom,
            committed_after=committed,
            sizing_mode=self.cfg.sizing_mode,
        )

    def _note_rfq_deleted(self, rfq_id: str, ts: float) -> None:
        """Record an rfq_deleted receipt. FIFO-bounded; takes _set_lock itself."""
        if not rfq_id:
            return
        with self._set_lock:
            self._deleted_rfqs[rfq_id] = ts
            self._deleted_rfqs.move_to_end(rfq_id)
            while len(self._deleted_rfqs) > DELETED_RFQ_SET_MAX:
                self._deleted_rfqs.popitem(last=False)

    def _rfq_deleted_known(self, rfq_id: str) -> bool:
        with self._set_lock:
            return rfq_id in self._deleted_rfqs

    def _claim_rfq(self, rfq_id: str, ts: float) -> bool:
        """Atomic test-and-set: True iff this caller claimed the id for evaluation."""
        with self._set_lock:
            if rfq_id in self._claimed_rfqs:
                return False
            self._claimed_rfqs[rfq_id] = ts
            self._claimed_rfqs.move_to_end(rfq_id)
            while len(self._claimed_rfqs) > CLAIMED_RFQ_SET_MAX:
                self._claimed_rfqs.popitem(last=False)
            return True

    def _sync_open_exposure(self) -> None:
        with self._exposure_lock:
            for qid in list(self.exposure.open_quotes):
                q = self.ledger.get_quote(qid)
                if q is None or q["state"] not in ("open", "accepted", "confirmed"):
                    self.exposure.release(qid)

    def on_event(self, typ: str, msg: dict, received_ts: float | None = None):
        received_ts = self._clock() if received_ts is None else received_ts
        with self._lock:
            if typ == "rfq_created":
                return self.on_rfq_created(msg, received_ts)
            if typ == "quote_accepted":
                return self.on_quote_accepted(msg, received_ts)
            if typ == "quote_executed":
                return self.on_quote_executed(msg)
            if typ == "rfq_deleted":
                return self.on_rfq_deleted(msg)
        return None

    def on_rfq_created(self, msg: dict, received_ts: float | None = None) -> QuoteEvaluation | None:
        """Synchronous evaluation (offline/tests and any non-pool caller).

        The live runner uses the pool instead: `submit_rfq_created` + workers.
        queue_wait_sec is 0.0 here by definition: nothing queued ahead of this call.
        """
        return self._evaluate_rfq_created(msg, received_ts, queue_wait_sec=0.0)

    def _evaluate_rfq_created(
        self,
        msg: dict,
        received_ts: float | None = None,
        *,
        queue_wait_sec: float | None = None,
    ) -> QuoteEvaluation | None:
        # No quoter-wide lock is held anywhere in this path (speed package): the
        # copula pricing pass and the create_quote POST run unlocked so workers
        # proceed concurrently and lifecycle events (the 3s confirm window) never
        # wait behind pricing. Shared state is touched only in leaf-lock sections.
        now = self._clock()
        sf = size_fields_of(msg)
        created_ts = rfq_created_ts(msg)
        rfq_id_raw = str((msg or {}).get("id") or (msg or {}).get("rfq_id") or "")
        enabled, stopped, readable = self.flag_source.flags()
        if not readable:
            self.decision_log.record({
                "event": "EVALUATION",
                "rfq_id": rfq_id_raw,
                "outcome": "SKIPPED",
                "reason": "FLAG_UNREADABLE",
                "size_fields": sf,
                "ts": now,
            })
            return self._skip_result(rfq_id_raw, "FLAG_UNREADABLE")
        if stopped:
            self.decision_log.record({
                "event": "EVALUATION",
                "rfq_id": rfq_id_raw,
                "outcome": "SKIPPED",
                "reason": "STOPPED",
                "size_fields": sf,
                "ts": now,
            })
            return self._skip_result(rfq_id_raw, "STOPPED")
        if not enabled or self._env.get(ENABLE_ENV) != "1":
            self.decision_log.record({
                "event": "EVALUATION",
                "rfq_id": rfq_id_raw,
                "outcome": "SKIPPED",
                "reason": "DISABLED",
                "size_fields": sf,
                "ts": now,
            })
            return self._skip_result(rfq_id_raw, "DISABLED")

        if rfq_id_raw and self._rfq_deleted_known(rfq_id_raw):
            # Kalshi already told us this RFQ is gone (rfq_deleted): never price
            # it. This is the cheap rejection the 2026-11-26 rfq_closed 409s paid
            # full pricing latency for.
            self.decision_log.record({
                "event": "EVALUATION",
                "rfq_id": rfq_id_raw,
                "outcome": "SKIPPED",
                "reason": "REJ_RFQ_DELETED",
                "size_fields": sf,
                "ts": now,
            })
            return self._skip_result(rfq_id_raw, "REJ_RFQ_DELETED")

        rfq = parse_rfq(msg)
        if not rfq.rfq_id:
            return None
        if self.ledger.quote_for_rfq(rfq.rfq_id, "live"):
            return None

        d = self.pricer.price(rfq, now)
        if not d.quoted:
            self.decision_log.record({
                "event": "EVALUATION",
                "rfq_id": rfq.rfq_id,
                "outcome": "SKIPPED",
                "reason": d.reason,
                "collateral": d.collateral,
                "size_fields": sf,
                "ts": now,
            })
            return self._skip_result(rfq.rfq_id, d.reason, d.collateral)

        record = build_classification_record(msg, d, now)
        with self._filter_lock:
            stamp = classify_rfq_record(record, self._filter_state, self._filter_cfg)
        view = build_fire_view(msg, d, stamp, now)
        gate_ok, gate_reason = self.gate.check(view.game_keys, now, self.snapshot_provider())
        with self._exposure_lock:
            committed_snapshot = self.exposure.committed()
            balance_snapshot = self.balance
        ev = evaluate_fire(
            view,
            cfg=self.cfg,
            balance=balance_snapshot,
            committed=committed_snapshot,
            gate_ok=gate_ok,
            gate_reason=gate_reason,
        )
        self.decision_log.record({
            "event": "EVALUATION",
            "rfq_id": ev.rfq_id,
            "outcome": ev.outcome,
            "reason": ev.reason,
            "tier": ev.tier,
            "collateral": ev.collateral,
            "kelly_ceiling": ev.kelly_ceiling,
            "headroom": ev.headroom,
            "committed_after": ev.committed_after,
            "size_fields": sf,
            "sizing_mode": ev.sizing_mode,
            "taper_weight": view.taper_weight,
            "would_pass_kelly": ev.would_pass_kelly,
            "kelly_mode_limit": ev.kelly_mode_limit,
            "caps_mode_limit": ev.caps_mode_limit,
            "would_quote_other_mode": ev.would_quote_other_mode,
            "ts": now,
        })
        if ev.outcome != "QUOTED":
            return ev

        # Check-and-book, atomic (speed package): evaluate_fire decided on a
        # snapshot; under concurrency another worker may have spent the headroom
        # since. Re-check the aggregate headroom against the CURRENT book and
        # reserve this quote's collateral in the same critical section, so two
        # workers can never spend the same dollar. The per-quote cap is a config
        # constant evaluate_fire already enforced; it cannot move. Reservations
        # count toward committed() (pessimistic, the book's existing semantics),
        # so later evaluations see this quote's collateral as spent.
        collateral = float(ev.collateral or 0.0)
        with self._exposure_lock:
            headroom_now = self.exposure.headroom(self.balance, self.cfg)
            if collateral > headroom_now + 1e-9:
                committed_now = self.exposure.committed()
                self.decision_log.record({
                    "event": "EVALUATION",
                    "rfq_id": ev.rfq_id,
                    "outcome": "SKIPPED",
                    "reason": "AGGREGATE_CAP",
                    "tier": ev.tier,
                    "collateral": ev.collateral,
                    "kelly_ceiling": ev.kelly_ceiling,
                    "headroom": headroom_now,
                    "committed_after": committed_now,
                    "size_fields": sf,
                    "sizing_mode": ev.sizing_mode,
                    "taper_weight": view.taper_weight,
                    "would_pass_kelly": ev.would_pass_kelly,
                    "kelly_mode_limit": ev.kelly_mode_limit,
                    "caps_mode_limit": ev.caps_mode_limit,
                    "would_quote_other_mode": ev.would_quote_other_mode,
                    "ts": now,
                })
                return replace(ev, outcome="SKIPPED", reason="AGGREGATE_CAP",
                               headroom=headroom_now, committed_after=committed_now)
            self.exposure.reserve(rfq.rfq_id, collateral)

        # Pre-submit re-checks, immediately before the POST (mandatory, unchanged):
        # a fresh deleted-set read and a fresh age read at the submit point.
        submit_ts = self._clock()
        age_at_submit = (submit_ts - created_ts) if created_ts is not None else None
        if self._rfq_deleted_known(rfq.rfq_id):
            # Deleted while we were pricing it: abort instead of POSTing into a
            # known 409. The venue's rfq_closed stays the backstop for deletions
            # that reach us after this check.
            with self._exposure_lock:
                self.exposure.release_reservation(rfq.rfq_id)
                committed_now = self.exposure.committed()
            self.decision_log.record({
                "event": "EVALUATION",
                "rfq_id": rfq.rfq_id,
                "outcome": "SKIPPED",
                "reason": "RFQ_DELETED_BEFORE_SUBMIT",
                "tier": ev.tier,
                "collateral": ev.collateral,
                "size_fields": sf,
                "sizing_mode": ev.sizing_mode,
                "rfq_age_at_submit_sec": age_at_submit,
                "rfq_created_ts": created_ts,
                "queue_wait_sec": queue_wait_sec,
                "ts": now,
            })
            return replace(ev, outcome="SKIPPED", reason="RFQ_DELETED_BEFORE_SUBMIT",
                           committed_after=committed_now)

        try:
            resp = self.client.create_quote(rfq.rfq_id, d.yes_bid_fp, d.no_bid_fp)
        except KalshiAPIError as exc:
            with self._exposure_lock:
                self.exposure.release_reservation(rfq.rfq_id)
                committed_now = self.exposure.committed()
            self.decision_log.record({
                "event": "SUBMIT_ERROR",
                "rfq_id": rfq.rfq_id,
                "outcome": "SUBMIT_ERROR",
                "reason": "SUBMIT_ERROR",
                "error": str(exc)[:200],
                "rfq_age_at_submit_sec": age_at_submit,
                "rfq_created_ts": created_ts,
                "queue_wait_sec": queue_wait_sec,
                "ts": now,
            })
            return replace(ev, outcome="SKIPPED", reason="SUBMIT_ERROR", committed_after=committed_now)
        except Exception as exc:  # noqa: BLE001 -- ambiguous failure: do not record quote
            with self._exposure_lock:
                self.exposure.release_reservation(rfq.rfq_id)
                committed_now = self.exposure.committed()
            self.decision_log.record({
                "event": "SUBMIT_ERROR",
                "rfq_id": rfq.rfq_id,
                "outcome": "SUBMIT_ERROR",
                "reason": "SUBMIT_ERROR",
                "error": repr(exc)[:200],
                "rfq_age_at_submit_sec": age_at_submit,
                "rfq_created_ts": created_ts,
                "queue_wait_sec": queue_wait_sec,
                "ts": now,
            })
            return replace(ev, outcome="SKIPPED", reason="SUBMIT_ERROR", committed_after=committed_now)

        quote_id = str((resp or {}).get("id") or "")
        held = "no" if d.yes_bid <= 0 else "yes" if d.no_bid <= 0 else "both"
        self.ledger.add_quote(
            quote_id=quote_id,
            rfq_id=rfq.rfq_id,
            mode="live",
            kind=d.kind,
            market_ticker=rfq.market_ticker,
            held_side=held,
            yes_bid=d.yes_bid,
            no_bid=d.no_bid,
            contracts=d.contracts,
            collateral=d.collateral,
            ev=d.ev_per_contract,
            p_yes_true=d.p_yes_true,
            legs=d.legs,
            ts_epoch=now,
        )
        with self._exposure_lock:
            self.exposure.convert_reservation(rfq.rfq_id, quote_id)
            committed_after = self.exposure.committed()
        self.decision_log.record({
            "event": "QUOTED",
            "rfq_id": rfq.rfq_id,
            "quote_id": quote_id,
            "outcome": "QUOTED",
            "reason": "",
            "tier": ev.tier,
            "collateral": d.collateral,
            "kelly_ceiling": ev.kelly_ceiling,
            "headroom": ev.headroom,
            "committed_after": committed_after,
            "size_fields": sf,
            "sizing_mode": ev.sizing_mode,
            "taper_weight": view.taper_weight,
            "would_pass_kelly": ev.would_pass_kelly,
            "kelly_mode_limit": ev.kelly_mode_limit,
            "caps_mode_limit": ev.caps_mode_limit,
            "would_quote_other_mode": ev.would_quote_other_mode,
            "rfq_age_at_submit_sec": age_at_submit,
            "rfq_created_ts": created_ts,
            "queue_wait_sec": queue_wait_sec,
            "ts": now,
        })
        return ev

    # ------------------------------------------------------- parallel eval pool
    def submit_rfq_created(self, msg: dict, received_ts: float | None = None) -> bool:
        """Intake for the live runner: claim + enqueue an RFQ for the worker pool.

        Returns True iff the RFQ was enqueued. Known-deleted RFQs are pruned here
        (REJ_RFQ_DELETED, the same record the evaluator writes) and never claimed;
        a duplicate delivery (stream + poll) loses the atomic claim and is dropped
        silently, so an RFQ is evaluated at most once. Flag checks stay in the
        evaluator, exactly as the synchronous path applies them.
        """
        received_ts = self._clock() if received_ts is None else received_ts
        rfq_id_raw = str((msg or {}).get("id") or (msg or {}).get("rfq_id") or "")
        if not rfq_id_raw:
            return False
        if self._rfq_deleted_known(rfq_id_raw):
            self.decision_log.record({
                "event": "EVALUATION",
                "rfq_id": rfq_id_raw,
                "outcome": "SKIPPED",
                "reason": "REJ_RFQ_DELETED",
                "size_fields": size_fields_of(msg),
                "ts": received_ts,
            })
            return False
        if not self._claim_rfq(rfq_id_raw, received_ts):
            return False
        created_ts = rfq_created_ts(msg)
        # Priority: newest first; unknown creation times after every known one.
        key = -created_ts if created_ts is not None else math.inf
        with self._pending_cond:
            self._pending_evals += 1
        self._eval_queue.put((key, next(self._eval_seq), created_ts, received_ts, msg))
        return True

    def start_eval_pool(self) -> None:
        """Start cfg.eval_workers daemon worker threads. Idempotent."""
        if any(t.is_alive() for t in self._eval_threads):
            return
        self._pool_stop.clear()
        self._eval_threads = []
        for i in range(self.cfg.eval_workers):
            t = threading.Thread(
                target=self._eval_worker_loop, name=f"rfq-eval-{i}", daemon=True
            )
            t.start()
            self._eval_threads.append(t)

    def stop_eval_pool(self, timeout: float = 30.0) -> None:
        """Stop dequeuing new work; in-flight evaluations finish (a submit in
        flight must not be cut mid-POST). Bounded join per thread."""
        self._pool_stop.set()
        for t in self._eval_threads:
            t.join(timeout=timeout)
        self._eval_threads = [t for t in self._eval_threads if t.is_alive()]

    def wait_for_eval_idle(self, timeout: float | None = None) -> bool:
        """True once every enqueued evaluation has completed (tests, shutdown)."""
        with self._pending_cond:
            return self._pending_cond.wait_for(lambda: self._pending_evals == 0, timeout=timeout)

    def _eval_worker_loop(self) -> None:
        while not self._pool_stop.is_set():
            try:
                _key, _seq, created_ts, received_ts, msg = self._eval_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                now = self._clock()
                if created_ts is not None and (now - created_ts) > self.cfg.queue_max_age_sec:
                    # Queue-age budget: the RFQ sat too long behind other work.
                    # Survival is a seconds game (Nov 26: 8.7s landed, 19.8s and
                    # 90.5s died), so an over-budget RFQ is skipped unpriced and
                    # the worker moves to fresher flow.
                    self.decision_log.record({
                        "event": "EVALUATION",
                        "rfq_id": str((msg or {}).get("id") or (msg or {}).get("rfq_id") or ""),
                        "outcome": "SKIPPED",
                        "reason": "REJ_RFQ_STALE_QUEUE",
                        "size_fields": size_fields_of(msg),
                        "rfq_created_ts": created_ts,
                        "queue_wait_sec": now - created_ts,
                        "ts": now,
                    })
                else:
                    queue_wait = (now - created_ts) if created_ts is not None else None
                    self._evaluate_rfq_created(msg, received_ts, queue_wait_sec=queue_wait)
            except Exception:  # noqa: BLE001 -- one bad RFQ must never kill a worker
                log.exception("eval worker failed on rfq %r",
                              str((msg or {}).get("id") or (msg or {}).get("rfq_id") or ""))
            finally:
                self._eval_queue.task_done()
                with self._pending_cond:
                    self._pending_evals -= 1
                    self._pending_cond.notify_all()

    def on_quote_accepted(self, msg: dict, received_ts: float | None = None) -> str:
        with self._lock:
            now = self._clock()
            _, stopped, readable = self.flag_source.flags()
            if stopped or not readable:
                # Deliberately accept the missed-confirmation penalty rather than committing
                # live capital after STOP is tripped or when the flag store is unreadable.
                why = "STOPPED" if stopped else "FLAG_UNREADABLE"
                self.decision_log.record({
                    "event": "CONFIRM_WITHHELD_STOPPED",
                    "rfq_id": str((msg or {}).get("rfq_id") or ""),
                    "quote_id": str((msg or {}).get("quote_id") or ""),
                    "outcome": "CONFIRM_WITHHELD_STOPPED",
                    "reason": why,
                    "ts": now,
                })
                return "CONFIRM_WITHHELD_STOPPED"
            res = self.maker.on_quote_accepted(msg, received_ts=received_ts)
            self._sync_open_exposure()
            return res

    def on_quote_executed(self, msg: dict) -> str:
        with self._lock:
            res = self.maker.on_quote_executed(msg)
            if res == "FILLED":
                quote_id = str((msg or {}).get("quote_id") or "")
                with self._exposure_lock:
                    self.exposure.mark_filled(quote_id)
                    self.balance = float(self.balance_provider())
                    committed_after = self.exposure.committed()
                    balance_now = self.balance
                q = self.ledger.get_quote(quote_id)
                self.decision_log.record({
                    "event": "FILLED",
                    "rfq_id": q["rfq_id"] if q else str((msg or {}).get("rfq_id") or ""),
                    "quote_id": quote_id,
                    "outcome": "FILLED",
                    "reason": "",
                    "balance": balance_now,
                    "committed_after": committed_after,
                    "ts": self._clock(),
                })
            return res

    def on_rfq_deleted(self, msg: dict) -> str:
        with self._lock:
            rfq_id = str((msg or {}).get("id") or (msg or {}).get("rfq_id") or "")
            # Prune target for the latency fix: from this moment the id is known-dead
            # to the pre-pricing check and the pre-submit re-check, quoted or not.
            self._note_rfq_deleted(rfq_id, self._clock())
            # quotes are always recorded under mode "live" (see on_rfq_created)
            q = self.ledger.quote_for_rfq(rfq_id, "live") if rfq_id else None
            res = self.maker.on_rfq_deleted(msg)
            if res == "EXPIRED" and q is not None:
                with self._exposure_lock:
                    self.exposure.release(q["quote_id"])
            return res

    def settle(self, quote_id: str, won: bool | None) -> None:
        with self._lock:
            q = self.ledger.get_quote(quote_id)
            with self._exposure_lock:
                self.exposure.settle(quote_id)
                # ROLLOVER (Luc, Nov 26, 2026): settlement frees the collateral AND the
                # aggregate cap re-reads the live balance, so the same capital can work
                # the next game's pregame window instead of staying locked all day.
                try:
                    self.balance = float(self.balance_provider())
                except Exception:  # noqa: BLE001 -- keep the last known balance on a failed re-read
                    log.warning("balance refresh after settlement of %s failed", quote_id, exc_info=True)
                balance_now = self.balance
                committed_after = self.exposure.committed()
            self.decision_log.record({
                "event": "SETTLED",
                "rfq_id": q["rfq_id"] if q else "",
                "quote_id": quote_id,
                "outcome": "SETTLED",
                "reason": "",
                "won": won,
                "balance": balance_now,
                "committed_after": committed_after,
                "ts": self._clock(),
            })

    def sweep_settlements(self, settlements) -> list[str]:
        """Release filled-unsettled exposure for every quote whose market has settled.

        `settlements` rows are Kalshi /portfolio/settlements dicts carrying `ticker`
        and `market_result` ("yes"/"no"). `won` is graded against the ledger's held
        side when it is one-sided, else logged as None (offline grading joins the
        tape's settlement stream regardless). Returns the settled quote ids.
        """
        results: dict[str, str] = {}
        for row in settlements or ():
            if isinstance(row, dict):
                ticker, result = row.get("ticker"), row.get("market_result")
                if ticker and result in ("yes", "no"):
                    results[str(ticker)] = str(result)
        settled: list[str] = []
        with self._lock:
            for quote_id in list(self.exposure.filled_unsettled):
                q = self.ledger.get_quote(quote_id)
                if q is None:
                    continue
                result = results.get(str(q.get("market_ticker") or ""))
                if result is None:
                    continue
                held = q.get("held_side")
                won = (result == held) if held in ("yes", "no") else None
                self.settle(quote_id, won)
                settled.append(quote_id)
        return settled


def build_prod_client(
    key_id: str | None,
    private_key_pem: bytes | None,
    env: Mapping[str, str] | None = None,
) -> RFQProdQuoteClient:
    """Only supported factory for `RFQProdQuoteClient` in the fill-test path."""
    environ = os.environ if env is None else env
    if environ.get(ENABLE_ENV) != "1":
        raise ProductionNotEnabled(f"production fill-test client disabled: set {ENABLE_ENV}=1")
    return RFQProdQuoteClient(key_id, private_key_pem)
