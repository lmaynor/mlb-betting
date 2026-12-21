"""mlb.execution.prophetx.paper_matcher -- venue_event_stress_v1 paper matcher.

Pure offline simulation module (zero network I/O). Produces PAPER STRESS-SCENARIO
outputs only (`execution_evidence=False`).

v1 simplifications:
  (a) L1-only queue-ahead; fills when JOINING require a strictly-through contra
      cross; when IMPROVING, at-or-through. (When priced below best, total resting
      size at or above our price is stored as initial queue_ahead_contracts, though
      only our own level is tracked for trade depletion.)
  (b) Both the 1.00c fair drift and the 1.50c adverse move cancel the leg
      (cancel-and-re-enter next cycle; no in-place reprice; `fair_at_activation`
      stays frozen on the record).
  (c) Single-fill cap per episode leg; per-fill fee rounding applied once via
      `mlb.execution.prophetx.fees.fee_usd_rounded` with per-order carry.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Sequence

from mlb.execution.prophetx.fees import fee_usd_rounded
from mlb.execution.prophetx.venue_events import (
    BookSnapshot,
    PriceLevel,
    TradePrint,
    VenueSourceManifest,
    capability_gate_status,
    validate_source_capabilities,
)

FILL_MODEL = "venue_event_stress_v1"
EVIDENCE_CLASS = "PAPER STRESS-SCENARIO"

QUORUM_MAX_DIFF_NS = 30 * 1_000_000_000
MIN_FEE_NET_EDGE = 0.005
ADVERSE_MOVE_THRESHOLD = 0.015
FAIR_DRIFT_THRESHOLD = 0.010
DEFAULT_LATENCY_BUFFER_S = 1.2
_EPS = 1e-12


@dataclass(frozen=True)
class LegSpec:
    outcome_index: int
    price_prob: float
    contracts: float
    fair_at_activation: float


@dataclass(frozen=True)
class EpisodeSpec:
    episode_id: str
    event_id: str
    market_id: str
    observation_day_id: str
    legs: tuple[LegSpec, LegSpec]
    activated_ts_ns: int


@dataclass
class LegState:
    spec: LegSpec
    status: str = "ACTIVE"
    join: bool = True
    queue_ahead_contracts: float = 0.0
    remaining_contracts: float = 0.0
    fee_carry_usd: float = 0.0
    reentry_eligible: bool = False
    other_level_depleted_contracts: float = 0.0
    cancel_reason: str | None = None


@dataclass(frozen=True)
class AdmissionResult:
    admitted: bool
    reason: str
    legs_state: dict[int, LegState] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperFill:
    episode_id: str
    outcome_index: int
    price_prob: float
    contracts: float
    notional_usd: float
    fee_charged_usd: float
    source: str


@dataclass(frozen=True)
class EpisodeResult:
    episode_id: str
    event_id: str
    market_id: str
    observation_day_id: str
    admitted: bool
    admission_reason: str
    leg_status: dict[int, str]
    fair_at_activation: dict[int, float]
    reentry_eligible: dict[int, bool]
    fills: tuple[PaperFill, ...]
    winning_outcome_index: int | None
    receipts_usd: float | None
    total_notional_usd: float
    total_fees_usd: float
    contribution_usd: float | None
    leg_states: dict[int, LegState] = field(default_factory=dict)


def admit_episode(
    spec: EpisodeSpec,
    activation_snapshots: dict[int, BookSnapshot],
    *,
    latency_buffer_s: float = DEFAULT_LATENCY_BUFFER_S,
) -> AdmissionResult:
    """Apply admission gates and initialize per-leg queue state.

    Order of checks:
      1. QUORUM: both legs must have an activation snapshot with levels and
         `|recv_ts_0 - recv_ts_1| <= 30s`, else `SKIPPED_QUORUM`.
      2. FEE-NET ENTRY GUARD: per leg, using `fee_usd_rounded(price, contracts, "maker", carry_in=0.0)`,
         `edge = fair_at_activation - price - fee_charged / contracts`; if `< 0.005`,
         reject with `SKIP_FEE_NET_EDGE`.
      3. Queue initialization from each leg's activation snapshot.
    """
    _ = latency_buffer_s  # Accepted for signature parity with EpisodeMatcher.

    if len(spec.legs) != 2:
        return AdmissionResult(admitted=False, reason="SKIPPED_QUORUM")

    leg_a, leg_b = spec.legs
    if leg_a.outcome_index == leg_b.outcome_index:
        return AdmissionResult(admitted=False, reason="SKIPPED_QUORUM")

    snap_a = activation_snapshots.get(leg_a.outcome_index)
    snap_b = activation_snapshots.get(leg_b.outcome_index)
    if snap_a is None or snap_b is None or not snap_a.levels or not snap_b.levels:
        return AdmissionResult(admitted=False, reason="SKIPPED_QUORUM")

    if abs(snap_a.recv_ts_ns - snap_b.recv_ts_ns) > QUORUM_MAX_DIFF_NS:
        return AdmissionResult(admitted=False, reason="SKIPPED_QUORUM")

    for leg in spec.legs:
        if leg.contracts <= 0.0 or leg.price_prob <= 0.0 or leg.price_prob >= 1.0:
            return AdmissionResult(admitted=False, reason="SKIP_FEE_NET_EDGE")
        fee_charged, _ = fee_usd_rounded(leg.price_prob, leg.contracts, "maker", carry_in=0.0)
        edge = leg.fair_at_activation - leg.price_prob - (fee_charged / leg.contracts)
        if edge < MIN_FEE_NET_EDGE:
            return AdmissionResult(admitted=False, reason="SKIP_FEE_NET_EDGE")

    legs_state: dict[int, LegState] = {}
    for leg in spec.legs:
        snap = activation_snapshots[leg.outcome_index]
        best = snap.levels[0]
        if abs(leg.price_prob - best.price_prob) <= _EPS:
            join = True
            queue_ahead = best.size_usd / leg.price_prob
        elif leg.price_prob > best.price_prob:
            join = False
            queue_ahead = 0.0
        else:
            join = True
            queue_ahead = sum(
                lv.size_usd / lv.price_prob
                for lv in snap.levels
                if lv.price_prob >= leg.price_prob - _EPS and lv.price_prob > 0.0
            )
        legs_state[leg.outcome_index] = LegState(
            spec=leg,
            status="ACTIVE",
            join=join,
            queue_ahead_contracts=queue_ahead,
            remaining_contracts=leg.contracts,
            fee_carry_usd=0.0,
            reentry_eligible=False,
        )

    return AdmissionResult(admitted=True, reason="ADMITTED", legs_state=legs_state)


class EpisodeMatcher:
    """Event-driven single-episode matcher implementing `venue_event_stress_v1`."""

    def __init__(
        self,
        spec: EpisodeSpec,
        legs_state: dict[int, LegState],
        *,
        latency_buffer_s: float = DEFAULT_LATENCY_BUFFER_S,
    ) -> None:
        self.spec = spec
        self.legs_state: dict[int, LegState] = {
            idx: replace(state) for idx, state in legs_state.items()
        }
        self._latency_buffer_ns = int(round(latency_buffer_s * 1_000_000_000))
        self.fills: list[PaperFill] = []

    def _apply_fair_guards(self, fair_prob0: float) -> None:
        for leg in self.legs_state.values():
            if leg.status != "ACTIVE":
                continue
            fair_now = fair_prob0 if leg.spec.outcome_index == 0 else (1.0 - fair_prob0)
            adverse_move = leg.spec.fair_at_activation - fair_now
            drift = abs(fair_now - leg.spec.fair_at_activation)
            if adverse_move >= ADVERSE_MOVE_THRESHOLD - _EPS:
                leg.status = "CANCELLED_ADVERSE"
                leg.reentry_eligible = False
                leg.cancel_reason = f"adverse_move={adverse_move:.6f}"
            elif drift >= FAIR_DRIFT_THRESHOLD - _EPS:
                leg.status = "CANCELLED_DRIFT"
                leg.reentry_eligible = True
                leg.cancel_reason = f"fair_drift={drift:.6f}"

    def _record_fill(self, leg: LegState, fill_contracts: float, source: str) -> PaperFill:
        fee_charged, carry_out = fee_usd_rounded(
            leg.spec.price_prob,
            fill_contracts,
            "maker",
            carry_in=leg.fee_carry_usd,
        )
        leg.fee_carry_usd = carry_out
        leg.remaining_contracts = max(0.0, leg.remaining_contracts - fill_contracts)
        leg.status = "FILLED"
        fill = PaperFill(
            episode_id=self.spec.episode_id,
            outcome_index=leg.spec.outcome_index,
            price_prob=leg.spec.price_prob,
            contracts=fill_contracts,
            notional_usd=fill_contracts * leg.spec.price_prob,
            fee_charged_usd=fee_charged,
            source=source,
        )
        self.fills.append(fill)
        return fill

    def process_snapshot(
        self,
        snapshot: BookSnapshot,
        fair_prob0: float | None = None,
    ) -> list[PaperFill]:
        """Process one book snapshot: fair guards first, then contra-cross fill check."""
        if snapshot.event_id != self.spec.event_id or snapshot.market_id != self.spec.market_id:
            return []

        # 1. Guards FIRST (before any fill from this snapshot; ties read against us).
        if fair_prob0 is not None:
            self._apply_fair_guards(float(fair_prob0))

        # 2. Contra-cross eligibility checks.
        if not snapshot.levels or snapshot.ordering_ambiguous:
            return []
        if snapshot.recv_ts_ns <= self.spec.activated_ts_ns + self._latency_buffer_ns:
            return []
        if snapshot.exchange_ts_ns is not None and snapshot.exchange_ts_ns <= self.spec.activated_ts_ns:
            return []

        best = snapshot.levels[0]
        q = best.price_prob
        if q <= 0.0:
            return []

        emitted: list[PaperFill] = []
        for leg in self.legs_state.values():
            if leg.status != "ACTIVE" or leg.spec.outcome_index == snapshot.outcome_index:
                continue
            threshold = 1.0 - leg.spec.price_prob
            if leg.join:
                crossed = q > threshold + _EPS
            else:
                crossed = q >= threshold - _EPS
            if not crossed:
                continue
            contra_contracts = best.size_usd / q
            fill_contracts = min(leg.remaining_contracts, contra_contracts)
            if fill_contracts <= 0.0:
                continue
            emitted.append(self._record_fill(leg, fill_contracts, source="CONTRA_CROSS"))
        return emitted

    def process_trade(self, trade: TradePrint) -> list[PaperFill]:
        """Process one trade print against the leg on `trade.outcome_index`."""
        if trade.event_id != self.spec.event_id or trade.market_id != self.spec.market_id:
            return []

        leg = self.legs_state.get(trade.outcome_index)
        if leg is None or leg.status != "ACTIVE":
            return []

        # Trade eligibility: exchange_ts required and strictly after activation,
        # unambiguous ordering, and recv outside latency buffer.
        if trade.exchange_ts_ns is None or trade.exchange_ts_ns <= self.spec.activated_ts_ns:
            return []
        if trade.ordering_ambiguous:
            return []
        if trade.recv_ts_ns <= self.spec.activated_ts_ns + self._latency_buffer_ns:
            return []
        if trade.contracts <= 0.0:
            return []

        if trade.price_prob > leg.spec.price_prob + _EPS:
            leg.other_level_depleted_contracts += trade.contracts
            return []

        if str(trade.aggressor).upper() == "SELL":
            available = trade.contracts
            used = min(leg.queue_ahead_contracts, available)
            leg.queue_ahead_contracts -= used
            available -= used
            if available > 0.0:
                fill_contracts = min(leg.remaining_contracts, available)
                if fill_contracts > 0.0:
                    return [self._record_fill(leg, fill_contracts, source="TRADE_PRINT")]
            return []

        # BUY or UNKNOWN aggressor: deplete queue only, never fill.
        used = min(leg.queue_ahead_contracts, trade.contracts)
        leg.queue_ahead_contracts -= used
        return []

    def finalize(self, winning_outcome_index: int | None = None) -> EpisodeResult:
        """Expire remaining ACTIVE legs and compute episode contribution."""
        for leg in self.legs_state.values():
            if leg.status == "ACTIVE":
                leg.status = "EXPIRED"

        fills_tuple = tuple(self.fills)
        total_notional = sum(f.notional_usd for f in fills_tuple)
        total_fees = sum(f.fee_charged_usd for f in fills_tuple)

        if winning_outcome_index is not None:
            receipts = sum(
                f.contracts for f in fills_tuple if f.outcome_index == winning_outcome_index
            ) * 1.0
            contribution = receipts - total_notional - total_fees
        else:
            receipts = None
            contribution = None

        return EpisodeResult(
            episode_id=self.spec.episode_id,
            event_id=self.spec.event_id,
            market_id=self.spec.market_id,
            observation_day_id=self.spec.observation_day_id,
            admitted=True,
            admission_reason="ADMITTED",
            leg_status={idx: leg.status for idx, leg in self.legs_state.items()},
            fair_at_activation={idx: leg.spec.fair_at_activation for idx, leg in self.legs_state.items()},
            reentry_eligible={idx: leg.reentry_eligible for idx, leg in self.legs_state.items()},
            fills=fills_tuple,
            winning_outcome_index=winning_outcome_index,
            receipts_usd=receipts,
            total_notional_usd=total_notional,
            total_fees_usd=total_fees,
            contribution_usd=contribution,
            leg_states={idx: replace(leg) for idx, leg in self.legs_state.items()},
        )


def _snapshot_from_dict(d: dict[str, Any]) -> BookSnapshot:
    levels = tuple(
        PriceLevel(
            price_prob=float(lv["price_prob"]),
            price_american=int(lv["price_american"]),
            size_usd=float(lv["size_usd"]),
            updated_at_ns=int(lv["updated_at_ns"]) if lv.get("updated_at_ns") is not None else None,
            supply_id=str(lv["supply_id"]) if lv.get("supply_id") is not None else None,
        )
        for lv in d.get("levels", ())
    )
    return BookSnapshot(
        venue=str(d.get("venue", "prophetx")),
        event_id=str(d["event_id"]),
        market_id=str(d["market_id"]),
        market_name=str(d.get("market_name", "")),
        outcome_index=int(d["outcome_index"]),
        levels=levels,
        exchange_ts_ns=int(d["exchange_ts_ns"]) if d.get("exchange_ts_ns") is not None else None,
        recv_ts_ns=int(d["recv_ts_ns"]),
        local_seq=int(d.get("local_seq", 0)),
        ordering_ambiguous=bool(d.get("ordering_ambiguous", False)),
        market_status=str(d.get("market_status", "OPEN")),
    )


def _trade_from_dict(d: dict[str, Any]) -> TradePrint:
    return TradePrint(
        event_id=str(d["event_id"]),
        market_id=str(d["market_id"]),
        outcome_index=int(d["outcome_index"]),
        price_prob=float(d["price_prob"]),
        contracts=float(d["contracts"]),
        aggressor=str(d["aggressor"]),
        exchange_ts_ns=int(d["exchange_ts_ns"]) if d.get("exchange_ts_ns") is not None else None,
        recv_ts_ns=int(d["recv_ts_ns"]),
        ordering_ambiguous=bool(d.get("ordering_ambiguous", False)),
    )


def _spec_from_dict(d: dict[str, Any]) -> EpisodeSpec:
    legs = tuple(
        LegSpec(
            outcome_index=int(lg["outcome_index"]),
            price_prob=float(lg["price_prob"]),
            contracts=float(lg["contracts"]),
            fair_at_activation=float(lg["fair_at_activation"]),
        )
        for lg in d["legs"]
    )
    if len(legs) != 2:
        raise ValueError(f"EpisodeSpec requires exactly 2 legs, got {len(legs)}")
    return EpisodeSpec(
        episode_id=str(d["episode_id"]),
        event_id=str(d["event_id"]),
        market_id=str(d["market_id"]),
        observation_day_id=str(d["observation_day_id"]),
        legs=(legs[0], legs[1]),
        activated_ts_ns=int(d["activated_ts_ns"]),
    )


def _manifest_from_input(manifest: VenueSourceManifest | dict[str, Any]) -> VenueSourceManifest:
    if isinstance(manifest, VenueSourceManifest):
        return manifest
    return VenueSourceManifest(
        source_id=str(manifest.get("source_id", "unknown")),
        has_trade_stream=manifest.get("has_trade_stream"),
        has_contra_book_cross=manifest.get("has_contra_book_cross"),
        has_l1_depth=manifest.get("has_l1_depth"),
        has_exchange_seq=manifest.get("has_exchange_seq"),
        median_poll_gap_s=manifest.get("median_poll_gap_s"),
        max_poll_gap_s=manifest.get("max_poll_gap_s"),
    )


def _skipped_result(
    spec: EpisodeSpec,
    reason: str,
    winning_outcome_index: int | None,
) -> EpisodeResult:
    return EpisodeResult(
        episode_id=spec.episode_id,
        event_id=spec.event_id,
        market_id=spec.market_id,
        observation_day_id=spec.observation_day_id,
        admitted=False,
        admission_reason=reason,
        leg_status={leg.outcome_index: "SKIPPED" for leg in spec.legs},
        fair_at_activation={leg.outcome_index: leg.fair_at_activation for leg in spec.legs},
        reentry_eligible={leg.outcome_index: False for leg in spec.legs},
        fills=(),
        winning_outcome_index=winning_outcome_index,
        receipts_usd=None,
        total_notional_usd=0.0,
        total_fees_usd=0.0,
        contribution_usd=None,
        leg_states={},
    )


def summarize_day_clusters(episode_results: Iterable[EpisodeResult]) -> dict[str, Any]:
    """Group graded episode contributions by `observation_day_id` with cluster SE."""
    days: dict[str, dict[str, Any]] = {}
    for res in episode_results:
        if res.contribution_usd is None:
            continue
        bucket = days.setdefault(res.observation_day_id, {"episodes": 0, "contribution": 0.0})
        bucket["episodes"] += 1
        bucket["contribution"] += float(res.contribution_usd)

    n_days = len(days)
    if n_days == 0:
        return {
            "days": {},
            "n_days": 0,
            "mean_daily_contribution": 0.0,
            "cluster_se": 0.0,
            "lb95_one_sided": 0.0,
        }

    daily_vals = [d["contribution"] for d in days.values()]
    mean = sum(daily_vals) / n_days
    if n_days < 2:
        cluster_se = 0.0
    else:
        var = sum((x - mean) ** 2 for x in daily_vals) / (n_days - 1)
        cluster_se = math.sqrt(var) / math.sqrt(n_days)
    lb95 = mean - 1.645 * cluster_se

    return {
        "days": days,
        "n_days": n_days,
        "mean_daily_contribution": mean,
        "cluster_se": cluster_se,
        "lb95_one_sided": lb95,
    }


def run_matcher(
    manifest: VenueSourceManifest | dict[str, Any],
    episodes_with_streams: Sequence[dict[str, Any] | tuple[Any, ...]],
    *,
    max_poll_gap_threshold_s: float = 120.0,
    latency_buffer_s: float = DEFAULT_LATENCY_BUFFER_S,
) -> dict[str, Any]:
    """Gate on source capabilities and, only if eligible, run all episodes."""
    m = _manifest_from_input(manifest)
    decision = validate_source_capabilities(
        m,
        max_poll_gap_threshold_s=max_poll_gap_threshold_s,
    )
    summary: dict[str, Any] = {
        "fill_model": FILL_MODEL,
        "evidence_class": EVIDENCE_CLASS,
        "execution_evidence": False,
        "mode": decision.mode,
        "capability_gate_status": capability_gate_status(decision),
        "capability_reasons": list(decision.reasons),
        "inferred_fills": 0,
        "episodes": [],
        "day_clusters": summarize_day_clusters([]),
    }

    if not decision.eligible:
        return summary

    results: list[EpisodeResult] = []
    for entry in episodes_with_streams:
        if isinstance(entry, dict):
            raw_spec = entry["spec"]
            spec = raw_spec if isinstance(raw_spec, EpisodeSpec) else _spec_from_dict(raw_spec)
            raw_snaps = entry.get("activation_snapshots", {})
            activation_snapshots: dict[int, BookSnapshot] = {
                int(k): (v if isinstance(v, BookSnapshot) else _snapshot_from_dict(v))
                for k, v in raw_snaps.items()
            }
            stream = entry.get("stream", ())
            winning_outcome_index = entry.get("winning_outcome_index")
        else:
            spec, activation_snapshots, stream, winning_outcome_index = entry

        admission = admit_episode(spec, activation_snapshots, latency_buffer_s=latency_buffer_s)
        if not admission.admitted:
            results.append(_skipped_result(spec, admission.reason, winning_outcome_index))
            continue

        matcher = EpisodeMatcher(spec, admission.legs_state, latency_buffer_s=latency_buffer_s)
        for ev in stream:
            if isinstance(ev, BookSnapshot):
                matcher.process_snapshot(ev)
            elif isinstance(ev, TradePrint):
                matcher.process_trade(ev)
            elif isinstance(ev, dict):
                ev_type = ev.get("type")
                if ev_type == "snapshot":
                    snap = _snapshot_from_dict(ev)
                    fair_prob0 = ev.get("fair_prob0")
                    matcher.process_snapshot(snap, fair_prob0=fair_prob0)
                elif ev_type == "trade":
                    trade = _trade_from_dict(ev)
                    matcher.process_trade(trade)
                else:
                    raise ValueError(f"Unknown stream event type: {ev_type!r}")
            else:
                raise ValueError(f"Unsupported stream event object: {type(ev).__name__}")

        results.append(matcher.finalize(winning_outcome_index))

    inferred_fills = sum(len(r.fills) for r in results)
    graded = [r for r in results if r.admitted and r.contribution_usd is not None]
    summary["episodes"] = results
    summary["inferred_fills"] = inferred_fills
    summary["day_clusters"] = summarize_day_clusters(graded)
    return summary
