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
from ev.kalshi_rfq_pricer import REJ_NO_EDGE, QuoteDecision, floor_to_tick, parse_rfq
from mlb.execution.kalshi.client import KalshiAPIError, ProductionNotEnabled
from mlb.execution.kalshi.fees import taker_fee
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


CAPS_ONLY_TEST_MAX_BANKROLL = 272.0  # Luc's caps_only_test ceiling: $200 on Nov 26 (account $171.32); raised Nov 27 evening when Luc set the aggregate cap to $271 against a $271.3163 balance -- the ceiling must clear BOTH the aggregate and the unrounded live balance the startup check compares against, so it is the smallest whole dollar above both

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
    # Tier-aware per-quote raise (Luc, Nov 27, 2026, on Neon's RUL-20261127b
    # recommendation: at ~90c NO prices a $10 cap covers ~11 contracts, which
    # locks the quoter out of all but $1-$2 micro-stakes): in caps_only_test
    # mode a Tier A fire (zero unpriced legs) may post up to this cap; Tier B
    # (1-3 unpriced legs, strict bound) keeps the flat cap above. Kelly mode
    # ignores this field -- the paper/evidence path keeps the flat cap for
    # both tiers, so Window-1 grading is unchanged.
    tier_a_per_quote_cap: float = 40.00
    aggregate_cap_abs: float = 100.00
    f0: float = 0.25                      # ratified base Kelly scalar (spec Section 3)
    tier_b_sizing: float = 0.75           # ratified Tier B live sizing (spec Section 4)
    tipoff_buffer_sec: float = 600.0      # chosen parameter: 10-minute tip-off buffer
    snapshot_max_age_sec: float = 180.0
    poll_interval_sec: float = 60.0
    sizing_mode: str = "kelly"
    eval_workers: int = 4                 # parallel evaluation pool size (speed package; Neon P1: was 8)
    queue_max_age_sec: float = 20.0       # dequeue age budget: older RFQs skip unpriced (Neon P2: was 60)
    submit_max_age_sec: float = 25.0      # pre-submit age ceiling: older RFQs abort before the POST (Neon P2)
    reconcile_min_checks: int = 2         # ambiguous-submit reconcile: venue checks before a not-found release
    reconcile_min_span_sec: float = 60.0  # ...spanning at least this long (covers venue read-after-write lag)
    # Thin pricing (Luc, Nov 27, 2026: "price thin in general... compound pennies";
    # schedule per Neon RUL-20261127b): in the live caps_only_test path the
    # submitted NO price is the conservative fair minus a TAIL-AWARE shade,
    # replacing the shared pricer's fat demanded edge (1.5c/leg, 3.5c floor, 6c
    # cap). A flat shade is a 20-50% tax on the buyer's YES price at the
    # longshot tails where this flow lives (fair NO 90-95c), so the shade scales
    # with the YES price; thin_shade_cents is the schedule's MID-BAND ANCHOR and
    # the other bands derive from it (see _thin_schedule). The bar stays in the
    # pricer and the paper filter untouched -- it is Window-1 evidence design,
    # not a price policy. Range-checked at live startup (start() refuses when
    # any schedule value falls outside [0, 5]), deliberately NOT in
    # __post_init__: the refusal is a session-level fail-closed with a
    # SESSION_START_REFUSED record, like the caps refusal.
    thin_shade_cents: float = 1.0
    # Resting-quote TTL (RUL-20261127b; raised 60 -> 300 on Nov 27, 2026 per
    # the fill-test root-cause memo): an unaccepted quote older than this is
    # venue-cancelled so its collateral recycles to fresh flow instead of
    # locking the aggregate cap until the venue's ~3h auto-close. The 60s
    # value assumed synchronous retail acceptance; the tape says otherwise
    # (execution time from RFQ creation: median 131s, only ~28% within 60s),
    # so 300s covers roughly two-thirds of the execution window. Enforced by
    # cancel_expired_quotes() on the runner's sweep.
    quote_ttl_sec: float = 300.0

    def __post_init__(self) -> None:
        if self.sizing_mode not in ("kelly", "caps_only_test"):
            raise ValueError(f"unsupported sizing_mode {self.sizing_mode!r}: expected 'kelly' or 'caps_only_test'")
        if self.eval_workers < 1:
            raise ValueError(f"eval_workers must be >= 1, got {self.eval_workers}")
        if self.queue_max_age_sec <= 0:
            raise ValueError(f"queue_max_age_sec must be > 0, got {self.queue_max_age_sec}")
        if self.submit_max_age_sec <= 0:
            raise ValueError(f"submit_max_age_sec must be > 0, got {self.submit_max_age_sec}")
        if self.reconcile_min_checks < 1:
            raise ValueError(f"reconcile_min_checks must be >= 1, got {self.reconcile_min_checks}")
        if self.reconcile_min_span_sec < 0:
            raise ValueError(f"reconcile_min_span_sec must be >= 0, got {self.reconcile_min_span_sec}")
        if self.quote_ttl_sec <= 0:
            raise ValueError(f"quote_ttl_sec must be > 0, got {self.quote_ttl_sec}")
        if self.tier_a_per_quote_cap <= 0:
            raise ValueError(f"tier_a_per_quote_cap must be > 0, got {self.tier_a_per_quote_cap}")


class GcsFlagSource:
    """GCS/storage-backed ENABLE/STOP flag reader; unreadable fails closed as stopped.

    Reads are CACHED (Nov 28, 2026 wedge fix): flags() sits at the top of every
    evaluation, and the uncached version issued two GCS existence probes per
    evaluation through a storage helper that built a fresh client per call and
    passed no timeout -- a stalled flag read could park every evaluation worker
    before any of them wrote a decision record, which is the shape of the
    2026-11-28 quoter wedge (evaluations frozen ~39 min, housekeeping alive).
    A successful read is now served from cache for cache_ttl_sec; a failed read
    still fails closed immediately (same semantics as before) and the failure
    is cached for the shorter error_ttl_sec so an outage cannot turn into a
    per-evaluation retry storm against a sick store.
    """

    def __init__(
        self,
        enable_key: str = ENABLE_KEY,
        stop_key: str = STOP_KEY,
        exists_fn: Callable[[str], bool] | None = None,
        *,
        cache_ttl_sec: float = 20.0,
        error_ttl_sec: float = 5.0,
        clock: Callable[[], float] = time.time,
    ):
        self.enable_key = enable_key
        self.stop_key = stop_key
        self._exists_fn = exists_fn
        self.cache_ttl_sec = float(cache_ttl_sec)
        self.error_ttl_sec = float(error_ttl_sec)
        self._clock = clock
        self._lock = threading.Lock()
        self._cached: tuple[bool, bool, bool] | None = None
        self._cached_at = 0.0
        self._cached_ttl = 0.0

    def flags(self) -> tuple[bool, bool, bool]:
        with self._lock:
            now = self._clock()
            if self._cached is not None and (now - self._cached_at) < self._cached_ttl:
                return self._cached
            try:
                exists_fn = self._exists_fn
                if exists_fn is None:
                    from mlb_core.storage import exists as exists_fn
                enabled = bool(exists_fn(self.enable_key))
                stopped = bool(exists_fn(self.stop_key))
                result = (enabled, stopped, True)
                ttl = self.cache_ttl_sec
            except Exception:  # noqa: BLE001 -- fail closed on unreadable flag store
                result = (False, True, False)
                ttl = self.error_ttl_sec
            self._cached = result
            self._cached_at = now
            self._cached_ttl = ttl
            return result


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
    # The per-quote cap this evaluation actually applied (tier-aware in caps
    # mode), so a PER_QUOTE_CAP record names the cap it enforced.
    per_quote_cap: float = 0.0


@dataclass
class ExposureBook:
    open_quotes: dict[str, float] = field(default_factory=dict)
    filled_unsettled: dict[str, float] = field(default_factory=dict)
    # In-flight quote reservations, keyed by RFQ id (speed package): a worker that has
    # passed the caps holds its collateral here from the check-and-book critical section
    # until the submit resolves, so concurrent workers see the headroom as spent.
    reservations: dict[str, float] = field(default_factory=dict)
    # Ambiguous submits (Neon P0, RUL-20261127): the POST's outcome is unknown (timeout,
    # 5xx, transport drop, unparseable response), so the quote may exist at the venue.
    # The collateral stays committed here, keyed by RFQ id, until reconciliation against
    # the venue's open quotes resolves it found (converts to an open quote) or not found
    # (released after the bounded check window).
    pending_reconcile: dict[str, float] = field(default_factory=dict)
    # Startup hydration (Neon P1): venue open quotes from a PREVIOUS process that have
    # no row in this process's ledger (host swap with a fresh ledger file). Keyed by
    # quote id; counted as committed so the collateral cannot be double-spent, and
    # pruned by the reconcile sweep once the venue no longer lists them open.
    hydrated_quotes: dict[str, float] = field(default_factory=dict)

    def committed(self) -> float:
        return (
            sum(self.open_quotes.values())
            + sum(self.filled_unsettled.values())
            + sum(self.reservations.values())
            + sum(self.pending_reconcile.values())
            + sum(self.hydrated_quotes.values())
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

    def mark_pending_reconcile(self, rfq_id: str, collateral: float) -> None:
        """Move a reservation into pending_reconcile (headroom stays committed)."""
        held = self.reservations.pop(rfq_id, None)
        self.pending_reconcile[rfq_id] = float(held if held is not None else collateral)

    def resolve_pending_found(self, rfq_id: str, quote_id: str) -> None:
        collateral = self.pending_reconcile.pop(rfq_id, None)
        if collateral is not None:
            self.open_quotes[quote_id] = collateral

    def resolve_pending_missing(self, rfq_id: str) -> None:
        self.pending_reconcile.pop(rfq_id, None)

    def release_hydrated(self, quote_id: str) -> None:
        self.hydrated_quotes.pop(quote_id, None)

    def mark_filled(self, quote_id: str) -> None:
        if quote_id in self.open_quotes:
            self.filled_unsettled[quote_id] = self.open_quotes.pop(quote_id)

    def settle(self, quote_id: str) -> None:
        self.filled_unsettled.pop(quote_id, None)

    def release(self, quote_id: str) -> None:
        self.open_quotes.pop(quote_id, None)


@dataclass
class _PendingSubmit:
    """Everything reconciliation needs to finish an ambiguous submit exactly as the
    success path would have: the pricer's decision (for the ledger row), the pipeline
    evaluation (for the decision-log stamps), and the reconcile bookkeeping."""

    rfq_id: str
    market_ticker: str
    decision: QuoteDecision
    evaluation: QuoteEvaluation
    taper_weight: float | None
    size_fields: dict
    created_ts: float | None
    queue_wait_sec: float | None
    age_at_submit: float | None
    failed_ts: float
    error: str
    checks: int = 0
    first_check_ts: float | None = None
    # Thin-pricing shadow (the bar price this submit would have carried before
    # the thin re-derivation, and the shade applied; None in Kelly mode), so
    # SUBMIT_AMBIGUOUS / SUBMIT_RECONCILED records grade thin-vs-bar too.
    bar_price_cents: float | None = None
    thin_shade_cents: float | None = None
    thin_band: str | None = None


def _thin_schedule(anchor_cents: float) -> dict[str, float]:
    """Tail-aware shade schedule (Neon RUL-20261127b, adopted by Luc Nov 27, 2026).

    A flat shade on the NO side is a 20-50% tax on the buyer's YES price at the
    longshot tails where this flow lives (fair NO 90-95c = YES 5-10c), so the
    shade scales with the YES price instead. `anchor_cents` is the config's
    mid-band value; the other bands derive from it, reproducing the ratified
    schedule at the default anchor of 1.0: low 2c, mid 1c, tail-with-correlation
    0c, tail-without 1c. Values are RAW (tail_corr is anchor - 1, negative for
    an anchor below 1): live startup refuses any schedule with a value outside
    [0, 5], and the applied tail_corr shade is floored at 0 at use time.
    """
    return {
        "low": anchor_cents + 1.0,
        "mid": anchor_cents,
        "tail_corr": anchor_cents - 1.0,
        "tail": anchor_cents,
    }


def _thin_shade_for(fair_no_cents: float, d: QuoteDecision, anchor_cents: float) -> tuple[str, float]:
    """Pick the (band, shade_cents) for a combo decision under the schedule.

    Bands key on the fair NO price in cents (the conservative fair the quote
    derives from): below 86 the YES price is fat enough to carry anchor+1c;
    86-92 takes the anchor; at 93+ the YES price is 7c or less, where even the
    anchor is a 14%+ buyer tax, so the shade drops to anchor-1 ONLY when the
    copula joint exceeds the independent-legs product (positive correlation:
    independent pricers overprice NO there, so quoting copula fair still holds
    hidden edge). The product runs over the decision's leg snapshots (p_leg,
    the side-adjusted leg fairs -- the same legs the joint covers); a missing
    snapshot fails to the full anchor shade, never to the discount. A sub-50
    fair cannot occur for a combo that passed the pricer's longshot gate
    (p_cons <= 0.35 leaves fair NO >= 65c) and takes the low band if one ever
    appears.
    """
    schedule = _thin_schedule(anchor_cents)
    if fair_no_cents < 86.0:
        return "low", schedule["low"]
    if fair_no_cents < 93.0:
        return "mid", schedule["mid"]
    product: float | None = 1.0
    for leg in d.legs or ():
        p_leg = leg.get("p_leg") if isinstance(leg, dict) else None
        if p_leg is None:
            product = None
            break
        product *= float(p_leg)
    corr_lift = product is not None and d.p_yes_true is not None and float(d.p_yes_true) > product + 1e-9
    if corr_lift:
        # Floored at 0 at use: a validated live start already guarantees
        # tail_corr >= 0 (anchor >= 1); the floor keeps an unvalidated
        # (dry-run) config from ever pricing through fair.
        return "tail_corr", max(0.0, schedule["tail_corr"])
    return "tail", schedule["tail"]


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
    # Tier-aware per-quote cap: a Tier A fire's cap is cfg.tier_a_per_quote_cap
    # in caps_only_test mode (the live raise); every other combination -- Tier
    # B in caps mode, both tiers in Kelly mode -- uses the flat cap. The caps
    # mode's shadow limit always reflects the tier cap, so would-quote
    # telemetry grades the live policy faithfully from either mode.
    tier_cap = cfg.tier_a_per_quote_cap if view.fire_tier == "A" else cfg.per_quote_collateral_cap
    applied_cap = tier_cap if cfg.sizing_mode == "caps_only_test" else cfg.per_quote_collateral_cap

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
            per_quote_cap=applied_cap,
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
    caps_mode_limit = min(tier_cap, headroom)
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
    if view.collateral > applied_cap + 1e-9:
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
        per_quote_cap=applied_cap,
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
        # Liveness counters (Nov 28, 2026 wedge fix): the runner's watchdog and
        # heartbeat read these to prove the decision path is still writing.
        self.records_written = 0
        self.last_record_ts: float | None = None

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
            self.records_written += 1
            try:
                self.last_record_ts = float(payload["ts"])
            except (TypeError, ValueError):
                self.last_record_ts = self._clock()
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


def _venue_not_found(exc: BaseException) -> bool:
    """True iff the venue answered with its not_found error: HTTP 404 carrying
    the venue's "not_found" code in the error body.

    Kalshi purges a quote when its RFQ dies, so a request against the purged
    quote returns exactly this. That answer is positive venue confirmation
    the resource does not exist -- the strongest confirmation there is --
    NOT an absence of information. A network error, 5xx, auth failure, or a
    404 without the venue's code says nothing about the resource's state and
    returns False (callers keep failing closed on those).
    """
    if getattr(exc, "status", None) != 404:
        return False
    return "not_found" in str(getattr(exc, "body", "") or "")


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
        # - _accept_lock: the early-acceptance buffer (leaf; entries are popped under
        #   it and replayed after it is released, never held across a _lock call).
        # The ledger and the decision log carry their own internal locks.
        self._lock = threading.RLock()
        self._set_lock = threading.Lock()
        self._exposure_lock = threading.Lock()
        self._filter_lock = threading.Lock()
        self._accept_lock = threading.Lock()
        # Ambiguous submits awaiting venue reconciliation (Neon P0): rfq_id -> context.
        # Guarded by _exposure_lock, together with the ExposureBook.pending_reconcile
        # collateral they hold.
        self._pending_submits: dict[str, _PendingSubmit] = {}
        # quote_accepted events that raced their own POST response (Neon P0): the
        # acceptance arrived while the quote had no ledger row yet, so the maker
        # could only IGNORE it. Buffered by rfq_id (first one wins) and replayed by
        # the submit path the moment the ledger row exists. Guarded by _accept_lock;
        # entries are popped under the lock and replayed outside it.
        self._early_acceptances: dict[str, tuple[dict, float | None]] = {}
        # Hydrated venue quotes with no ledger row in this process: quote_id -> rfq_id
        # (the collateral lives in ExposureBook.hydrated_quotes). Guarded by
        # _exposure_lock.
        self._hydrated_rfq: dict[str, str] = {}
        # Open-quote venue reconciliation (Nov 27 wedge fix): quote_id -> count
        # of CONSECUTIVE sweep reads on which the venue's open-quotes list did
        # not contain the quote. Guarded by _exposure_lock. A quote is released
        # only at cfg.reconcile_min_checks consecutive absences; presence on
        # any read, or a failed read, resets/keeps the count as-is.
        self._open_absent_checks: dict[str, int] = {}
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
        # Liveness (Nov 28, 2026 wedge fix): completed-evaluation counter and
        # the clock time of the most recent completion. Guarded by
        # _pending_cond, the same lock as _pending_evals. The runner's
        # watchdog exits the process when work is pending but no evaluation
        # has completed inside the stale window -- the 2026-11-28 wedge sat
        # in exactly that state for ~39 minutes while housekeeping ran on.
        self._evaluations_completed = 0
        self._last_evaluation_ts: float | None = None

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
            _thin_sched = _thin_schedule(float(self.cfg.thin_shade_cents))
            if (
                self.cfg.sizing_mode == "caps_only_test"
                and getattr(self.maker, "mode", None) == "live"
                and any(v < 0.0 or v > 5.0 for v in _thin_sched.values())
            ):
                # Thin-pricing config guard (Luc, Nov 27, 2026; schedule per
                # RUL-20261127b): EVERY schedule value must sit in [0, 5] -- a
                # negative value quotes THROUGH fair (paying the requester to
                # take our quote) and a value above 5c is no longer thin by
                # any definition. With the bands deriving from the anchor this
                # admits anchors in [1, 4]. Refused at live startup exactly
                # like the caps limit: a SESSION_START_REFUSED record, then a
                # raise, before intake.
                self.decision_log.record({
                    "event": "SESSION_START_REFUSED",
                    "rfq_id": "",
                    "outcome": "SESSION_START_REFUSED",
                    "reason": "THIN_SHADE_INVALID",
                    "balance": self.balance,
                    "thin_shade_cents": self.cfg.thin_shade_cents,
                    "thin_schedule_cents": _thin_sched,
                    "sizing_mode": self.cfg.sizing_mode,
                })
                raise RuntimeError(
                    "caps_only_test live start refuses: every thin-schedule value must be in "
                    f"[0, 5] cents (anchor in [1, 4]); got anchor {self.cfg.thin_shade_cents} "
                    f"-> schedule {_thin_sched}"
                )
            # Hydration BEFORE intake opens (Neon P1): seed the exposure book and
            # the claim set from the venue's live state, so a restart (or the host
            # swap) can never re-quote an RFQ that already carries a resting quote
            # or double-spend collateral a fill already committed. Fails closed.
            hydration = self._hydrate_from_venue()
            enabled, stopped, readable = self.flag_source.flags()
            self.decision_log.record({
                "event": "SESSION_START",
                "rfq_id": "",
                "outcome": "SESSION_START",
                "reason": "",
                "balance": self.balance,
                "sizing_mode": self.cfg.sizing_mode,
                "thin_shade_cents": (
                    self.cfg.thin_shade_cents if self.cfg.sizing_mode == "caps_only_test" else None
                ),
                "thin_schedule_cents": (
                    _thin_schedule(float(self.cfg.thin_shade_cents))
                    if self.cfg.sizing_mode == "caps_only_test" else None
                ),
                "quote_ttl_sec": self.cfg.quote_ttl_sec,
                "per_quote_collateral_cap": self.cfg.per_quote_collateral_cap,
                "tier_a_per_quote_cap": self.cfg.tier_a_per_quote_cap,
                "enabled": enabled,
                "stopped": stopped,
                "readable": readable,
                "env_enabled": self._env.get(ENABLE_ENV) == "1",
                "hydration": hydration,
            })

    def _venue_open_quotes(self) -> list[dict]:
        """Our open quotes at the venue, through the ONE self-filtered read
        that startup hydration and pending-submit reconcile both use, so the
        two paths can never drift into different call shapes again.

        The venue requires a recognized creator filter on the quotes list
        (HTTP 403 otherwise); the client sends user_filter=self, the spec's
        "quotes created by the authenticated user" filter, so no user id is
        ever resolved, configured, or bootstrapped here. Raises RuntimeError
        when the client exposes no get_quotes; venue read errors propagate
        as raised by the client, and both callers fail closed on them
        (hydration refuses the start, reconcile stays parked).
        """
        get_quotes = getattr(self.client, "get_quotes", None)
        if not callable(get_quotes):
            raise RuntimeError("client exposes no get_quotes")
        return get_quotes(status="open", own=True) or []

    def _hydrate_from_venue(self) -> dict:
        """Seed exposure + claims from Kalshi's current state. Live mode only, and
        only when the client exposes the read surface (the production RFQ client
        does; offline stubs do not, and dry-run/shadow quoters skip by mode).

        Open quotes are claimed by rfq_id so neither the stream nor the poll can
        re-quote them. A quote with a ledger row in this process's ledger seeds
        `open_quotes` at its recorded collateral (_sync_open_exposure keeps it:
        the row's state is open). A quote with NO ledger row (host swap onto a
        fresh ledger) seeds `hydrated_quotes` at reconstructed collateral --
        contracts x max(yes_bid, no_bid), the pricer's own formula, falling back
        to the per-quote cap -- because _sync_open_exposure would drop a
        ledger-less open_quotes entry at the first acceptance event. Filled
        quotes whose market Kalshi has not settled seed `filled_unsettled`.

        Any venue read failure refuses the start (mirrors the caps refusal):
        quoting unhydrated risks exactly the double-booking this prevents. The
        read goes through _venue_open_quotes (the venue 403s a quotes list
        carrying no recognized creator filter; the read sends user_filter=self).
        """
        counts = {"open_quotes": 0, "hydrated_quotes": 0, "filled_unsettled": 0, "skipped": False}
        if getattr(self.maker, "mode", None) != "live":
            counts["skipped"] = True
            return counts
        get_quotes = getattr(self.client, "get_quotes", None)
        if not callable(get_quotes):
            log.warning("live start: client exposes no get_quotes; venue hydration skipped")
            counts["skipped"] = True
            return counts
        try:
            venue_quotes = self._venue_open_quotes()
            settlements = []
            get_settlements = getattr(self.client, "get_settlements", None)
            if callable(get_settlements):
                settlements = get_settlements() or []
        except Exception as exc:  # noqa: BLE001 -- fail closed: never start unhydrated
            self.decision_log.record({
                "event": "SESSION_START_REFUSED",
                "rfq_id": "",
                "outcome": "SESSION_START_REFUSED",
                "reason": "HYDRATION_FAILED",
                "error": repr(exc)[:200],
                "balance": self.balance,
                "sizing_mode": self.cfg.sizing_mode,
            })
            raise RuntimeError(f"live start refused: venue hydration failed: {exc!r}") from exc
        settled_tickers = {
            str(r.get("ticker"))
            for r in settlements
            if isinstance(r, dict) and r.get("ticker") and r.get("market_result") in ("yes", "no")
        }
        now = self._clock()
        rfq_map: dict[str, dict] | None = None  # fetched lazily, only for reconstruction
        for vq in venue_quotes:
            if not isinstance(vq, dict):
                continue
            quote_id = str(vq.get("id") or vq.get("quote_id") or "")
            rfq_id = str(vq.get("rfq_id") or "")
            if not quote_id or not rfq_id:
                continue
            self._claim_rfq(rfq_id, now)
            row = self.ledger.get_quote(quote_id)
            if row is not None and row.get("collateral"):
                with self._exposure_lock:
                    self.exposure.add_open(quote_id, float(row["collateral"]))
                counts["open_quotes"] += 1
                continue
            collateral: float | None = None
            if rfq_map is None:
                rfq_map = {}
                get_rfqs = getattr(self.client, "get_rfqs", None)
                if callable(get_rfqs):
                    try:
                        for r in get_rfqs(status="open") or []:
                            if isinstance(r, dict):
                                rfq_map[str(r.get("id") or r.get("rfq_id") or "")] = r
                    except Exception as exc:  # noqa: BLE001 -- reconstruction degrades to the cap fallback
                        log.warning("hydration: get_rfqs for collateral reconstruction failed: %r", exc)
            rfq_row = rfq_map.get(rfq_id) if rfq_map else None
            contracts = (
                _float_or_none(rfq_row.get("contracts_fp", rfq_row.get("contracts")))
                if rfq_row
                else None
            )
            yes_bid = _float_or_none(vq.get("yes_bid"))
            no_bid = _float_or_none(vq.get("no_bid"))
            if contracts and (yes_bid is not None or no_bid is not None):
                collateral = contracts * max(yes_bid or 0.0, no_bid or 0.0)
            if not collateral or collateral <= 0:
                # Conservative hold: the largest per-quote cap a live quote
                # could carry (the Tier A cap in caps mode), so an
                # unreconstructable quote can never understate committed.
                collateral = float(max(self.cfg.per_quote_collateral_cap,
                                       self.cfg.tier_a_per_quote_cap))
                log.warning(
                    "hydration: venue quote %s on %s has no ledger row and no "
                    "reconstructable collateral; holding the max per-quote cap $%.2f",
                    quote_id, rfq_id, collateral,
                )
            with self._exposure_lock:
                self.exposure.hydrated_quotes[quote_id] = float(collateral)
                self._hydrated_rfq[quote_id] = rfq_id
            counts["hydrated_quotes"] += 1
        for row in self.ledger.quotes_in("live", ("filled",)):
            if str(row.get("market_ticker") or "") in settled_tickers:
                continue
            if not row.get("collateral"):
                continue
            self._claim_rfq(str(row["rfq_id"]), now)
            with self._exposure_lock:
                self.exposure.filled_unsettled[str(row["quote_id"])] = float(row["collateral"])
            counts["filled_unsettled"] += 1
        if counts["open_quotes"] or counts["hydrated_quotes"] or counts["filled_unsettled"]:
            self.decision_log.record({
                "event": "HYDRATION",
                "rfq_id": "",
                "outcome": "HYDRATED",
                "reason": "",
                **counts,
                "ts": now,
            })
        return counts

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

    def _apply_thin_pricing(self, d: QuoteDecision, rfq) -> tuple[QuoteDecision, dict | None]:
        """Re-derive a quoted combo decision at the thin shade (live caps_only_test).

        The shared pricer's combo derivation sets the NO bid off the conservative
        joint fair (1 - p_yes_cons) minus a fat demanded edge (1.5c per leg,
        floored at 3.5c, capped at 6c). That bar is Window-1 evidence design,
        not a money-making price policy, and the pricer is shared with the
        paper filter and tape grading, so the bar stays there untouched. Here,
        in the live test path only, the SAME derivation is re-run with the
        demanded edge replaced by the tail-aware shade schedule (RUL-20261127b;
        see _thin_shade_for): the same fair (Tier B's strict p-bar_u = 1.0
        bound lives inside p_yes_cons and is inherited unchanged -- the shade
        applies on top of the bounded fair exactly as on Tier A's), the same
        tick flooring, the same 0.99 cap, and the pricer's own
        contracts/collateral arithmetic (a cash-denominated RFQ buys more
        contracts at the thinner YES price, floor+1 rounding unchanged). EV
        and ROI are recomputed at the submitted price so the ledger grades the
        quote actually sent. Returns (decision, thin_info) where thin_info is
        {"shade_cents": applied shade, "band": band name} or None when
        unapplied (a non-combo decision or one without a conservative joint;
        singles are off in the deployed PricerConfig and keep the pricer
        derivation).
        """
        if d.kind != "combo" or d.p_yes_cons is None:
            return d, None
        pcfg = getattr(self.pricer, "cfg", None)
        tick = float(getattr(pcfg, "tick", 0.01) or 0.01)
        fair_no = 1.0 - float(d.p_yes_cons)
        band, shade_cents = _thin_shade_for(fair_no * 100.0, d, float(self.cfg.thin_shade_cents))
        shade = shade_cents / 100.0
        no_bid = min(0.99, floor_to_tick(fair_no - shade, tick))
        thin_info = {"shade_cents": shade_cents, "band": band}
        if no_bid <= 0.0:
            # Mirror the pricer's own REJ_NO_EDGE: no positive bid exists at
            # this fair. Unreachable for a combo that passed the pricer's
            # longshot gate (p_cons <= 0.35 leaves fair_NO >= 0.65), but the
            # fail-closed shape is kept rather than ever quoting at 0.
            return replace(d, action="REJECT", reason=REJ_NO_EDGE, no_bid=no_bid, collateral=0.0), thin_info
        contracts = d.contracts
        if not rfq.contracts and rfq.target_cost:
            # Cash-denominated RFQ: the pricer's contract count at the
            # SUBMITTED price (floor + 1, RUL-20261126 item 2, unchanged).
            contracts = math.floor(rfq.target_cost / max(1.0 - no_bid, tick)) + 1
        collateral = (contracts or 0.0) * no_bid
        ev = (1.0 - float(d.p_yes_true)) - no_bid if d.p_yes_true is not None else d.ev_per_contract
        fee_mult = float(getattr(pcfg, "maker_fee_mult", 0.5) or 0.5)
        fee = taker_fee(no_bid, 100, fee_mult) / 100.0
        roi = (ev - fee) / no_bid if ev is not None else d.roi_on_collateral
        return replace(
            d,
            no_bid=no_bid,
            edge=shade,
            ev_per_contract=ev,
            roi_on_collateral=roi,
            contracts=contracts,
            collateral=collateral,
        ), thin_info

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
        bar_no_bid = d.no_bid
        thin_info: dict | None = None
        if d.quoted and self.cfg.sizing_mode == "caps_only_test":
            # Thin pricing (Luc, Nov 27, 2026): the live test path re-derives
            # the submitted price at the tail-aware shade schedule off the
            # same fair the pricer used, replacing ONLY its demanded edge.
            # Kelly mode (the paper/evidence path) never reaches this and
            # keeps the bar price. bar_no_bid keeps the pre-thin price for the
            # shadow fields below; thin_shade_cents on the records is the
            # APPLIED shade for this quote and thin_band the schedule band
            # that produced it.
            d, thin_info = self._apply_thin_pricing(d, rfq)
        price_shadow = {
            "price_cents": round(float(d.no_bid) * 100.0, 4),
            "bar_price_cents": round(float(bar_no_bid) * 100.0, 4),
            "thin_shade_cents": thin_info["shade_cents"] if thin_info else None,
            "thin_band": thin_info["band"] if thin_info else None,
        }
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
            "per_quote_cap": ev.per_quote_cap,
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
                    "per_quote_cap": ev.per_quote_cap,
                    "would_quote_other_mode": ev.would_quote_other_mode,
                    "ts": now,
                })
                return replace(ev, outcome="SKIPPED", reason="AGGREGATE_CAP",
                               headroom=headroom_now, committed_after=committed_now)
            self.exposure.reserve(rfq.rfq_id, collateral)

        # From here the reservation must reach exactly one terminal state --
        # converted (quote landed), released (quote provably never existed), or
        # parked in pending_reconcile (venue state unknown). The `resolved` flag
        # + finally guard enforce that on EVERY path, including exceptions in
        # the ledger write or the decision log: an unresolved reservation is
        # parked for reconciliation, never silently leaked and never released
        # while a live quote may exist at the venue (Neon P0, RUL-20261127).
        ctx = _PendingSubmit(
            rfq_id=rfq.rfq_id,
            market_ticker=rfq.market_ticker,
            decision=d,
            evaluation=ev,
            taper_weight=view.taper_weight,
            size_fields=sf,
            created_ts=created_ts,
            queue_wait_sec=queue_wait_sec,
            age_at_submit=None,
            failed_ts=now,
            error="",
            bar_price_cents=price_shadow["bar_price_cents"],
            thin_shade_cents=price_shadow["thin_shade_cents"],
            thin_band=price_shadow["thin_band"],
        )
        resolved = False
        try:
            # Pre-submit re-checks, immediately before the POST (mandatory):
            # a fresh deleted-set read and a fresh age read at the submit point.
            submit_ts = self._clock()
            age_at_submit = (submit_ts - created_ts) if created_ts is not None else None
            ctx.age_at_submit = age_at_submit
            if self._rfq_deleted_known(rfq.rfq_id):
                # Deleted while we were pricing it: abort instead of POSTing into a
                # known 409. The venue's rfq_closed stays the backstop for deletions
                # that reach us after this check. No POST was sent, so no quote can
                # exist and the reservation releases outright.
                with self._exposure_lock:
                    self.exposure.release_reservation(rfq.rfq_id)
                    committed_now = self.exposure.committed()
                resolved = True
                self._drop_buffered_acceptance(rfq.rfq_id, "RFQ_DELETED_BEFORE_SUBMIT")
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
            if age_at_submit is not None and age_at_submit > self.cfg.submit_max_age_sec:
                # Pre-submit age ceiling (Neon P2): pricing took so long that the
                # RFQ is past the observed survival window; a POST now buys a
                # near-certain rfq_closed and adverse selection on the rare
                # survivor. No POST was sent: release outright.
                with self._exposure_lock:
                    self.exposure.release_reservation(rfq.rfq_id)
                    committed_now = self.exposure.committed()
                resolved = True
                self._drop_buffered_acceptance(rfq.rfq_id, "REJ_RFQ_STALE_SUBMIT")
                self.decision_log.record({
                    "event": "EVALUATION",
                    "rfq_id": rfq.rfq_id,
                    "outcome": "SKIPPED",
                    "reason": "REJ_RFQ_STALE_SUBMIT",
                    "tier": ev.tier,
                    "collateral": ev.collateral,
                    "size_fields": sf,
                    "sizing_mode": ev.sizing_mode,
                    "rfq_age_at_submit_sec": age_at_submit,
                    "rfq_created_ts": created_ts,
                    "queue_wait_sec": queue_wait_sec,
                    "ts": now,
                })
                return replace(ev, outcome="SKIPPED", reason="REJ_RFQ_STALE_SUBMIT",
                               committed_after=committed_now)

            try:
                resp = self.client.create_quote(rfq.rfq_id, d.yes_bid_fp, d.no_bid_fp)
            except KalshiAPIError as exc:
                if 400 <= exc.status < 500:
                    # Definitive rejection (incl. 409 rfq_closed and 429, which
                    # Kalshi rejects BEFORE processing): the quote provably does
                    # not exist, so the reservation releases as before.
                    with self._exposure_lock:
                        self.exposure.release_reservation(rfq.rfq_id)
                        committed_now = self.exposure.committed()
                    resolved = True
                    self._drop_buffered_acceptance(rfq.rfq_id, "SUBMIT_ERROR")
                    self.decision_log.record({
                        "event": "SUBMIT_ERROR",
                        "rfq_id": rfq.rfq_id,
                        "outcome": "SUBMIT_ERROR",
                        "reason": "SUBMIT_ERROR",
                        "error": str(exc)[:200],
                        "rfq_age_at_submit_sec": age_at_submit,
                        "rfq_created_ts": created_ts,
                        "queue_wait_sec": queue_wait_sec,
                        **price_shadow,
                        "ts": now,
                    })
                    return replace(ev, outcome="SKIPPED", reason="SUBMIT_ERROR", committed_after=committed_now)
                # 5xx: Kalshi may have accepted before failing. Ambiguous.
                ctx.error = str(exc)[:200]
                ctx.failed_ts = self._clock()
                committed_now = self._park_pending_reconcile(ctx)
                resolved = True
                self._record_submit_ambiguous(ctx, committed_now)
                return replace(ev, outcome="SKIPPED", reason="SUBMIT_AMBIGUOUS",
                               committed_after=committed_now)
            except Exception as exc:  # noqa: BLE001 -- ambiguous failure: the quote may exist at the venue
                ctx.error = repr(exc)[:200]
                ctx.failed_ts = self._clock()
                committed_now = self._park_pending_reconcile(ctx)
                resolved = True
                self._record_submit_ambiguous(ctx, committed_now)
                return replace(ev, outcome="SKIPPED", reason="SUBMIT_AMBIGUOUS",
                               committed_after=committed_now)

            quote_id = str(resp.get("id") or "") if isinstance(resp, dict) else ""
            if not quote_id:
                # Response-parse failure: a 201 whose body we cannot read is the
                # same ambiguity as a dropped socket -- the quote may be live.
                ctx.error = f"create_quote response carried no quote id: {str(resp)[:120]!r}"
                ctx.failed_ts = self._clock()
                committed_now = self._park_pending_reconcile(ctx)
                resolved = True
                self._record_submit_ambiguous(ctx, committed_now)
                return replace(ev, outcome="SKIPPED", reason="SUBMIT_AMBIGUOUS",
                               committed_after=committed_now)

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
            resolved = True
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
                "per_quote_cap": ev.per_quote_cap,
                "would_quote_other_mode": ev.would_quote_other_mode,
                "rfq_age_at_submit_sec": age_at_submit,
                "rfq_created_ts": created_ts,
                "queue_wait_sec": queue_wait_sec,
                **price_shadow,
                "ts": now,
            })
            # An acceptance may have raced this POST and been buffered (Neon P0):
            # the ledger row exists now, so replay it and let the maker confirm
            # inside whatever is left of the window.
            self._replay_buffered_acceptance(rfq.rfq_id)
            return ev
        finally:
            if not resolved:
                # An exception escaped the handled paths above (ledger write,
                # decision log, ...). The venue state is unknown, so park the
                # reservation for reconciliation instead of leaking it or
                # freeing headroom a live quote may be holding.
                try:
                    ctx.error = "unhandled exception in submit path"
                    ctx.failed_ts = self._clock()
                    committed_now = self._park_pending_reconcile(ctx)
                    self._record_submit_ambiguous(ctx, committed_now)
                except Exception:  # noqa: BLE001 -- never mask the original exception
                    log.exception("failed to park pending reconcile for %s", rfq.rfq_id)

    # ------------------------------------------- ambiguous submits + early accepts
    def _park_pending_reconcile(self, ctx: _PendingSubmit) -> float:
        """Move ctx's reservation into pending_reconcile (headroom stays committed)
        and register the context for the reconcile sweep. Returns committed()."""
        with self._exposure_lock:
            self.exposure.mark_pending_reconcile(ctx.rfq_id, float(ctx.evaluation.collateral or 0.0))
            self._pending_submits[ctx.rfq_id] = ctx
            return self.exposure.committed()

    def _record_submit_ambiguous(self, ctx: _PendingSubmit, committed_after: float) -> None:
        self.decision_log.record({
            "event": "SUBMIT_AMBIGUOUS",
            "rfq_id": ctx.rfq_id,
            "outcome": "SKIPPED",
            "reason": "SUBMIT_AMBIGUOUS",
            "tier": ctx.evaluation.tier,
            "collateral": ctx.evaluation.collateral,
            "error": ctx.error,
            "committed_after": committed_after,
            "size_fields": ctx.size_fields,
            "sizing_mode": ctx.evaluation.sizing_mode,
            "rfq_age_at_submit_sec": ctx.age_at_submit,
            "rfq_created_ts": ctx.created_ts,
            "queue_wait_sec": ctx.queue_wait_sec,
            "price_cents": round(float(ctx.decision.no_bid) * 100.0, 4),
            "bar_price_cents": ctx.bar_price_cents,
            "thin_shade_cents": ctx.thin_shade_cents,
            "thin_band": ctx.thin_band,
            "ts": self._clock(),
        })

    def reconcile_pending_submits(self) -> list[str]:
        """Resolve pending_reconcile reservations against the venue's open quotes.

        Runs on the runner's 60s sweep cadence. FOUND: the ledger row is written
        exactly as the submit success path writes it and the held collateral
        converts to an open quote; a buffered early acceptance (if any) replays.
        NOT FOUND: the reservation releases only after cfg.reconcile_min_checks
        checks spanning at least cfg.reconcile_min_span_sec (the span covers the
        venue's read-after-write lag, so a just-landed quote is never mistaken
        for a missing one). A failed venue read leaves everything parked for the
        next sweep. The same venue snapshot also prunes hydrated quotes the
        venue no longer lists open. Returns the rfq_ids resolved this pass.
        """
        with self._exposure_lock:
            pending = dict(self._pending_submits)
            hydrated_ids = set(self.exposure.hydrated_quotes)
        if not pending and not hydrated_ids:
            return []
        try:
            venue_quotes = self._venue_open_quotes()
        except Exception as exc:  # noqa: BLE001 -- stay parked; retry next sweep
            log.warning("pending-submit reconcile: venue open-quotes read failed, staying parked: %r", exc)
            return []
        by_rfq: dict[str, dict] = {}
        open_quote_ids: set[str] = set()
        for vq in venue_quotes:
            if not isinstance(vq, dict):
                continue
            qid = str(vq.get("id") or vq.get("quote_id") or "")
            if qid:
                open_quote_ids.add(qid)
            rfq_id = str(vq.get("rfq_id") or "")
            if rfq_id and qid:
                by_rfq[rfq_id] = vq
        resolved: list[str] = []
        now = self._clock()
        for rfq_id, ctx in pending.items():
            vq = by_rfq.get(rfq_id)
            if vq is not None:
                quote_id = str(vq.get("id") or vq.get("quote_id") or "")
                d = ctx.decision
                held = "no" if d.yes_bid <= 0 else "yes" if d.no_bid <= 0 else "both"
                if self.ledger.get_quote(quote_id) is None:
                    self.ledger.add_quote(
                        quote_id=quote_id,
                        rfq_id=rfq_id,
                        mode="live",
                        kind=d.kind,
                        market_ticker=ctx.market_ticker,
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
                    self.exposure.resolve_pending_found(rfq_id, quote_id)
                    self._pending_submits.pop(rfq_id, None)
                    committed_after = self.exposure.committed()
                self.decision_log.record({
                    "event": "SUBMIT_RECONCILED",
                    "rfq_id": rfq_id,
                    "quote_id": quote_id,
                    "outcome": "QUOTED",
                    "reason": "",
                    "resolution": "FOUND",
                    "tier": ctx.evaluation.tier,
                    "collateral": d.collateral,
                    "committed_after": committed_after,
                    "size_fields": ctx.size_fields,
                    "sizing_mode": ctx.evaluation.sizing_mode,
                    "rfq_age_at_submit_sec": ctx.age_at_submit,
                    "rfq_created_ts": ctx.created_ts,
                    "queue_wait_sec": ctx.queue_wait_sec,
                    "price_cents": round(float(d.no_bid) * 100.0, 4),
                    "bar_price_cents": ctx.bar_price_cents,
                    "thin_shade_cents": ctx.thin_shade_cents,
                    "thin_band": ctx.thin_band,
                    "ts": now,
                })
                resolved.append(rfq_id)
                self._replay_buffered_acceptance(rfq_id)
                continue
            with self._exposure_lock:
                ctx.checks += 1
                if ctx.first_check_ts is None:
                    ctx.first_check_ts = now
                checks, first_check_ts = ctx.checks, ctx.first_check_ts
            if (
                checks >= self.cfg.reconcile_min_checks
                and first_check_ts is not None
                and (now - first_check_ts) >= self.cfg.reconcile_min_span_sec
            ):
                with self._exposure_lock:
                    self.exposure.resolve_pending_missing(rfq_id)
                    self._pending_submits.pop(rfq_id, None)
                    committed_after = self.exposure.committed()
                self.decision_log.record({
                    "event": "SUBMIT_RECONCILED",
                    "rfq_id": rfq_id,
                    "outcome": "SKIPPED",
                    "reason": "SUBMIT_AMBIGUOUS",
                    "resolution": "NOT_FOUND_RELEASED",
                    "tier": ctx.evaluation.tier,
                    "collateral": ctx.evaluation.collateral,
                    "checks": checks,
                    "committed_after": committed_after,
                    "size_fields": ctx.size_fields,
                    "sizing_mode": ctx.evaluation.sizing_mode,
                    "price_cents": round(float(ctx.decision.no_bid) * 100.0, 4),
                    "bar_price_cents": ctx.bar_price_cents,
                    "thin_shade_cents": ctx.thin_shade_cents,
                    "thin_band": ctx.thin_band,
                    "ts": now,
                })
                self._drop_buffered_acceptance(rfq_id, "RECONCILE_NOT_FOUND")
                resolved.append(rfq_id)
        # Hydrated-quote pruning: a quote seeded at startup that the venue no
        # longer lists open has expired, been deleted with its RFQ, or filled.
        # A ledger row in state "filled" means it filled: move the held
        # collateral to filled_unsettled so the settlement sweep grades it.
        # Anything else releases.
        for quote_id in sorted(hydrated_ids - open_quote_ids):
            row = self.ledger.get_quote(quote_id)
            with self._exposure_lock:
                collateral = self.exposure.hydrated_quotes.pop(quote_id, None)
                rfq_id = self._hydrated_rfq.pop(quote_id, "")
                if collateral is not None and row is not None and row.get("state") == "filled":
                    self.exposure.filled_unsettled[quote_id] = collateral
            if collateral is not None:
                self.decision_log.record({
                    "event": "HYDRATED_RELEASED",
                    "rfq_id": rfq_id,
                    "quote_id": quote_id,
                    "outcome": "HYDRATED_RELEASED",
                    "reason": "",
                    "collateral": collateral,
                    "to_filled_unsettled": bool(row is not None and row.get("state") == "filled"),
                    "ts": now,
                })
        return resolved

    def _maybe_buffer_early_acceptance(self, msg: dict, received_ts: float | None) -> bool:
        """Buffer a quote_accepted the maker had to IGNORE because the quote has
        no ledger row yet -- its POST response is still in flight (Neon P0).

        Buffering is deliberately narrow: the quote_id must be unknown to the
        ledger (a known quote in a non-open state is a genuine ignore) AND the
        rfq must hold an in-flight reservation or a pending_reconcile entry (an
        acceptance for anything else is not ours to confirm). First one wins;
        a duplicate delivery is a no-op. The submit path replays the buffer the
        moment the ledger row exists.
        """
        quote_id = str((msg or {}).get("quote_id") or "")
        rfq_id = str((msg or {}).get("rfq_id") or "")
        if not quote_id or not rfq_id:
            return False
        if self.ledger.get_quote(quote_id) is not None:
            return False
        with self._exposure_lock:
            in_flight = (
                rfq_id in self.exposure.reservations
                or rfq_id in self.exposure.pending_reconcile
            )
        if not in_flight:
            return False
        with self._accept_lock:
            if rfq_id in self._early_acceptances:
                return True
            self._early_acceptances[rfq_id] = (dict(msg), received_ts)
        self.decision_log.record({
            "event": "QUOTE_ACCEPTED_EARLY",
            "rfq_id": rfq_id,
            "quote_id": quote_id,
            "outcome": "BUFFERED",
            "reason": "ACCEPTANCE_BEFORE_SUBMIT_RETURN",
            "ts": self._clock(),
        })
        return True

    def _replay_buffered_acceptance(self, rfq_id: str) -> None:
        """Replay a buffered early acceptance now that the ledger row exists.

        Exactly-once rests on the maker's own state machine: the replay runs the
        normal on_quote_accepted path (flags, last look, confirm), and the quote
        transitions open -> accepted -> confirmed, so no second delivery can
        confirm it again. If the replay still IGNOREs (a quote_id mismatch),
        the buffer condition no longer holds -- the reservation has converted --
        so it cannot re-buffer; the dead end is logged instead.
        """
        with self._accept_lock:
            item = self._early_acceptances.pop(rfq_id, None)
        if item is None:
            return
        msg, received_ts = item
        res = self.on_quote_accepted(msg, received_ts)
        if res == "IGNORED":
            self.decision_log.record({
                "event": "QUOTE_ACCEPTED_EARLY",
                "rfq_id": rfq_id,
                "quote_id": str(msg.get("quote_id") or ""),
                "outcome": "REPLAY_IGNORED",
                "reason": "QUOTE_ID_MISMATCH",
                "ts": self._clock(),
            })

    def _drop_buffered_acceptance(self, rfq_id: str, why: str) -> None:
        """Drop a buffered acceptance whose quote provably never existed (the
        submit definitively failed or never happened)."""
        with self._accept_lock:
            item = self._early_acceptances.pop(rfq_id, None)
        if item is None:
            return
        msg, _received_ts = item
        self.decision_log.record({
            "event": "QUOTE_ACCEPTED_EARLY",
            "rfq_id": rfq_id,
            "quote_id": str(msg.get("quote_id") or ""),
            "outcome": "DROPPED",
            "reason": why,
            "ts": self._clock(),
        })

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

    def liveness_stats(self) -> dict:
        """Evaluation-path liveness for the runner's watchdog and heartbeat."""
        with self._pending_cond:
            return {
                "pending_evals": self._pending_evals,
                "evaluations_completed": self._evaluations_completed,
                "last_evaluation_ts": self._last_evaluation_ts,
                "eval_queue_depth": self._eval_queue.qsize(),
            }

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
                    self._evaluations_completed += 1
                    self._last_evaluation_ts = self._clock()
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
            if res == "IGNORED" and self._maybe_buffer_early_acceptance(msg, received_ts):
                # The acceptance raced its own POST response: the quote has no
                # ledger row yet, so the maker could not see it. Buffered; the
                # submit path replays it the moment the row exists (Neon P0).
                return "BUFFERED_EARLY_ACCEPTANCE"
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
            # Hydrated quotes have no ledger row, so the maker cannot expire
            # them; the RFQ's deletion is their terminal venue event too.
            if rfq_id:
                with self._exposure_lock:
                    for qid in [k for k, r in self._hydrated_rfq.items() if r == rfq_id]:
                        self.exposure.release_hydrated(qid)
                        self._hydrated_rfq.pop(qid, None)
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

    def cancel_expired_quotes(self) -> int:
        """TTL-cancel resting quotes older than cfg.quote_ttl_sec (RUL-20261127b).

        An unaccepted quote otherwise rests until the venue's ~3h auto-close,
        locking its collateral out of the aggregate cap the whole time. The
        venue cancel is real (RFQProdQuoteClient.delete_quote -> DELETE
        /communications/quotes/{id}, the same call the maker's cancel path
        uses). The exposure hold is released ONLY on venue confirmation, and
        confirmation comes in two forms:

        - the DELETE succeeds (the quote existed and is now cancelled), or
        - the DELETE answers the venue's not_found error: Kalshi purges a
          quote when its RFQ dies, so a purged quote's DELETE 404s. That 404
          IS venue confirmation the quote does not exist -- the row is
          expired and the hold released (QUOTE_EXPIRED_VENUE_GONE /
          DELETE_NOT_FOUND). The Nov 27 wedge was this branch missing: 15
          purged quotes failed closed on their 404s every sweep, silently,
          pinning $99.96 of the $100 aggregate cap for hours.

        Any other delete failure (network, 5xx, auth, timeout) is NOT
        confirmation: the hold stays for the next sweep (fail closed), and
        the failure is written to the decision log (QUOTE_TTL_DELETE_FAILED)
        -- no silent path remains. Only ledger state "open" (resting,
        unaccepted) is eligible -- accepted/confirmed quotes belong to the
        3-second confirm path and are never TTL-cancelled. Live mode only;
        the runner calls this on its 60-second sweep cadence. Returns the
        number of quotes whose holds were released this pass.
        """
        if getattr(self.maker, "mode", None) != "live" or self.client is None:
            return 0
        now = self._clock()
        released = 0
        for q in self.ledger.quotes_in("live", ("open",)):
            age = now - float(q["ts_epoch"])
            if age < self.cfg.quote_ttl_sec:
                continue
            try:
                self.client.delete_quote(q["quote_id"])
            except Exception as exc:  # noqa: BLE001 -- classified below; never silently swallowed
                if _venue_not_found(exc):
                    self.ledger.set_state(q["quote_id"], "expired", "QUOTE_VENUE_GONE")
                    with self._exposure_lock:
                        self.exposure.release(q["quote_id"])
                        committed_after = self.exposure.committed()
                    self.decision_log.record({
                        "event": "QUOTE_EXPIRED_VENUE_GONE",
                        "rfq_id": q["rfq_id"],
                        "outcome": "QUOTE_EXPIRED_VENUE_GONE",
                        "reason": "DELETE_NOT_FOUND",
                        "quote_id": q["quote_id"],
                        "age_sec": round(age, 1),
                        "collateral": float(q["collateral"]),
                        "committed_after": committed_after,
                        "ts": now,
                    })
                    released += 1
                else:
                    self.decision_log.record({
                        "event": "QUOTE_TTL_DELETE_FAILED",
                        "rfq_id": q["rfq_id"],
                        "outcome": "QUOTE_TTL_DELETE_FAILED",
                        "reason": "DELETE_FAILED_HOLD_KEPT",
                        "quote_id": q["quote_id"],
                        "age_sec": round(age, 1),
                        "collateral": float(q["collateral"]),
                        "error": repr(exc)[:200],
                        "ts": now,
                    })
                continue
            self.ledger.set_state(q["quote_id"], "cancelled", "QUOTE_TTL")
            with self._exposure_lock:
                self.exposure.release(q["quote_id"])
            self.decision_log.record({
                "event": "QUOTE_TTL_CANCELLED",
                "rfq_id": q["rfq_id"],
                "outcome": "QUOTE_TTL_CANCELLED",
                "reason": "QUOTE_TTL",
                "quote_id": q["quote_id"],
                "age_sec": round(age, 1),
                "collateral": float(q["collateral"]),
                "quote_ttl_sec": self.cfg.quote_ttl_sec,
                "ts": now,
            })
            released += 1
        return released

    def reconcile_open_quotes(self) -> list[str]:
        """Release ledger-open quotes the venue no longer lists as ours.

        Self-healing backstop for the whole class of release-path leaks the
        Nov 27 wedge exposed (root-cause memo, 2026-11-27): any path that
        strands a ledger "open" row whose quote is gone at the venue pins
        its collateral against the aggregate cap forever. On the runner's
        sweep cadence this compares ledger-open quotes against the venue's
        own open-quotes list (the user_filter=self read startup hydration
        uses, via _venue_open_quotes). A quote absent on
        cfg.reconcile_min_checks CONSECUTIVE successful reads is expired,
        its hold released, and the release logged
        (QUOTE_EXPIRED_VENUE_GONE / RECONCILE_ABSENT) -- the same two-check
        rule the ambiguous-submit reconcile uses, bounding the venue list's
        read-after-write lag. A failed read is no evidence: counters stay
        untouched and nothing releases. Presence on any read resets the
        count. Hydrated quotes are NOT touched here (the pending-submit
        reconcile already prunes them). Live mode only. Returns the quote
        ids released this pass.
        """
        if getattr(self.maker, "mode", None) != "live" or self.client is None:
            return []
        open_rows = self.ledger.quotes_in("live", ("open",))
        open_ids = {str(q["quote_id"]) for q in open_rows}
        with self._exposure_lock:
            for qid in [k for k in self._open_absent_checks if k not in open_ids]:
                self._open_absent_checks.pop(qid, None)
        if not open_rows:
            return []
        try:
            venue_quotes = self._venue_open_quotes()
        except Exception as exc:  # noqa: BLE001 -- no evidence: stay held, retry next sweep
            log.warning("open-quote reconcile: venue open-quotes read failed, staying held: %r", exc)
            return []
        venue_ids = {
            str(vq.get("id") or vq.get("quote_id") or "")
            for vq in venue_quotes
            if isinstance(vq, dict)
        }
        venue_ids.discard("")
        now = self._clock()
        released: list[str] = []
        for q in open_rows:
            qid = str(q["quote_id"])
            with self._exposure_lock:
                if qid in venue_ids:
                    self._open_absent_checks.pop(qid, None)
                    continue
                checks = self._open_absent_checks.get(qid, 0) + 1
                self._open_absent_checks[qid] = checks
            if checks < self.cfg.reconcile_min_checks:
                continue
            self.ledger.set_state(qid, "expired", "QUOTE_VENUE_GONE")
            with self._exposure_lock:
                self.exposure.release(qid)
                self._open_absent_checks.pop(qid, None)
                committed_after = self.exposure.committed()
            self.decision_log.record({
                "event": "QUOTE_EXPIRED_VENUE_GONE",
                "rfq_id": q["rfq_id"],
                "outcome": "QUOTE_EXPIRED_VENUE_GONE",
                "reason": "RECONCILE_ABSENT",
                "quote_id": qid,
                "checks": checks,
                "collateral": float(q["collateral"]),
                "committed_after": committed_after,
                "ts": now,
            })
            released.append(qid)
        return released

    def sweep_settlements(self, settlements) -> list[str]:
        """Release filled-unsettled exposure for every quote whose market has settled.

        `settlements` rows are Kalshi /portfolio/settlements dicts carrying `ticker`
        and `market_result` ("yes"/"no"). `won` is graded against the ledger's held
        side when it is one-sided, else logged as None (offline grading joins the
        tape's settlement stream regardless). Returns the settled quote ids.

        Sweep-safety audit (Neon P1, RUL-20261127): this sweep iterates ONLY
        `filled_unsettled` and `settle()` pops only from `filled_unsettled`, so it
        cannot clear reservations, pending_reconcile entries, or hydrated quotes.
        `_sync_open_exposure` likewise touches only `open_quotes`, and a fresh
        quote enters `open_quotes` strictly AFTER its ledger row exists (the
        submit path and the reconcile-found path both add the row first), so the
        sync can never clobber a just-created quote. Regression tests pin both.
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
