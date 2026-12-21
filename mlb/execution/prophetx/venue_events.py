"""mlb.execution.prophetx.venue_events -- Normalized ProphetX venue event types & capability gate.

Pure data/normalization module (zero network I/O). Normalizes `/mm` market payloads
into per-outcome `BookSnapshot` ladders sorted best-first by `price_prob` descending,
and enforces fail-closed source capability gating before paper matching may run.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from mlb.execution.prophetx.books import american_to_prob

DEFAULT_VENUE = "prophetx"


@dataclass(frozen=True)
class PriceLevel:
    price_prob: float
    price_american: int
    size_usd: float
    updated_at_ns: int | None
    supply_id: str | None


@dataclass(frozen=True)
class BookSnapshot:
    venue: str
    event_id: str
    market_id: str
    market_name: str
    outcome_index: int
    levels: tuple[PriceLevel, ...]
    exchange_ts_ns: int | None
    recv_ts_ns: int
    local_seq: int
    ordering_ambiguous: bool = False
    market_status: str = "OPEN"

    @property
    def best_level(self) -> PriceLevel | None:
        return self.levels[0] if self.levels else None


@dataclass(frozen=True)
class TradePrint:
    event_id: str
    market_id: str
    outcome_index: int
    price_prob: float
    contracts: float
    aggressor: str
    exchange_ts_ns: int | None
    recv_ts_ns: int
    ordering_ambiguous: bool = False


@dataclass(frozen=True)
class VenueSourceManifest:
    source_id: str
    has_trade_stream: bool | None
    has_contra_book_cross: bool | None
    has_l1_depth: bool | None
    has_exchange_seq: bool | None
    median_poll_gap_s: float | None
    max_poll_gap_s: float | None


@dataclass(frozen=True)
class SourceCapabilityDecision:
    eligible: bool
    mode: str
    reasons: tuple[str, ...]


def capability_gate_status(decision: SourceCapabilityDecision) -> str:
    """Return 'PASS' if eligible, else 'FAIL:<comma-joined reasons>'."""
    if decision.eligible:
        return "PASS"
    return "FAIL:" + ",".join(decision.reasons)


def validate_source_capabilities(
    manifest: VenueSourceManifest,
    *,
    max_poll_gap_threshold_s: float = 120.0,
) -> SourceCapabilityDecision:
    """Fail-closed capability gate deciding whether matching is permitted.

    Eligible iff:
      - (`has_trade_stream is True`) OR (`has_contra_book_cross is True` AND `has_l1_depth is True`), AND
      - `max_poll_gap_s` is finite, non-negative, and `<= max_poll_gap_threshold_s`.
    """
    reasons: list[str] = []

    has_trade = manifest.has_trade_stream is True
    has_contra = manifest.has_contra_book_cross is True
    has_l1 = manifest.has_l1_depth is True

    if not (has_trade or (has_contra and has_l1)):
        if not has_trade:
            if not has_contra:
                reasons.append("missing:has_contra_book_cross")
            if not has_l1:
                reasons.append("missing:has_l1_depth")

    gap = manifest.max_poll_gap_s
    if gap is None:
        reasons.append("missing:max_poll_gap_s")
    elif not math.isfinite(gap) or gap < 0.0 or gap > max_poll_gap_threshold_s:
        reasons.append("poll_gap_exceeded")

    if reasons:
        return SourceCapabilityDecision(eligible=False, mode="OBSERVATION", reasons=tuple(reasons))
    return SourceCapabilityDecision(eligible=True, mode="MATCHING", reasons=())


def _extract_levels(raw_levels: Any) -> tuple[PriceLevel, ...]:
    if not isinstance(raw_levels, (list, tuple)):
        return ()
    levels: list[PriceLevel] = []
    for lv in raw_levels:
        if not isinstance(lv, dict):
            continue
        raw_price = lv.get("price")
        if raw_price is None or isinstance(raw_price, bool):
            continue
        price_prob = american_to_prob(raw_price)
        if price_prob is None:
            continue
        price_american = int(raw_price)
        size_usd = float(lv.get("quantity") or 0.0)
        raw_ts = lv.get("updated_at")
        updated_at_ns = int(raw_ts) if raw_ts is not None and not isinstance(raw_ts, bool) else None
        raw_sid = lv.get("strike_id")
        supply_id = str(raw_sid) if raw_sid is not None else None
        levels.append(
            PriceLevel(
                price_prob=price_prob,
                price_american=price_american,
                size_usd=size_usd,
                updated_at_ns=updated_at_ns,
                supply_id=supply_id,
            )
        )
    levels.sort(key=lambda x: (x.price_prob, x.price_american, x.size_usd), reverse=True)
    return tuple(levels)


def _max_exchange_ts(levels: tuple[PriceLevel, ...]) -> int | None:
    stamps = [lv.updated_at_ns for lv in levels if lv.updated_at_ns is not None]
    return max(stamps) if stamps else None


def _first_level_attr(selections: Any, attr: str) -> Any:
    if not isinstance(selections, (list, tuple)):
        return None
    for outcome in selections:
        if not isinstance(outcome, (list, tuple)):
            continue
        for lv in outcome:
            if isinstance(lv, dict) and lv.get(attr) is not None:
                return lv.get(attr)
    return None


def normalize_markets_payload(
    payload: dict[str, Any],
    *,
    recv_ts_ns: int,
    local_seq_start: int = 0,
    venue: str = DEFAULT_VENUE,
) -> list[BookSnapshot]:
    """Normalize a ProphetX `/mm` markets payload into per-outcome `BookSnapshot`s.

    Accepts either the full envelope `{"data": {"markets": [...]}}` or the inner
    dict `{"markets": [...]}`. Handles both `market["selections"]` and
    `market["market_strikes"][*]["selections"]`.

    For `market_strikes` entries, `market_id` becomes `f"{market_id}:{first_strike_id}"`
    when a `strike_id` is present on the first level of the strike's selections, so
    both outcomes of the same strike share a single `market_id` for pairing.
    """
    if not isinstance(payload, dict):
        raise ValueError(f"Expected dict payload, got {type(payload).__name__}")

    inner: dict[str, Any]
    if "data" in payload:
        data = payload.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("markets"), list):
            raise ValueError("Payload 'data' must be a dict containing a 'markets' list")
        inner = data
    elif isinstance(payload.get("markets"), list):
        inner = payload
    else:
        raise ValueError("Unknown payload shape: expected 'data.markets' or 'markets' list")

    default_event_id = str(inner.get("event_id") or payload.get("event_id") or "")
    snapshots: list[BookSnapshot] = []
    seq = int(local_seq_start)

    def _emit_selections(
        *,
        event_id: str,
        market_id: str,
        market_name: str,
        market_status: str,
        selections: Any,
    ) -> None:
        nonlocal seq
        if not isinstance(selections, (list, tuple)):
            return
        for outcome_index, raw_levels in enumerate(selections):
            levels = _extract_levels(raw_levels)
            snapshots.append(
                BookSnapshot(
                    venue=venue,
                    event_id=event_id,
                    market_id=market_id,
                    market_name=market_name,
                    outcome_index=outcome_index,
                    levels=levels,
                    exchange_ts_ns=_max_exchange_ts(levels),
                    recv_ts_ns=int(recv_ts_ns),
                    local_seq=seq,
                    ordering_ambiguous=False,
                    market_status=market_status,
                )
            )
            seq += 1

    for market in inner["markets"]:
        if not isinstance(market, dict):
            continue
        event_id = str(market.get("event_id") or default_event_id)
        base_market_id = str(market.get("id") or market.get("market_id") or "")
        base_market_name = str(market.get("name") or "")
        market_status = str(market.get("status") or market.get("market_status") or "OPEN")

        top_sels = market.get("selections")
        if isinstance(top_sels, (list, tuple)) and top_sels:
            _emit_selections(
                event_id=event_id,
                market_id=base_market_id,
                market_name=base_market_name,
                market_status=market_status,
                selections=top_sels,
            )

        for strike in market.get("market_strikes") or ():
            if not isinstance(strike, dict):
                continue
            s_sels = strike.get("selections")
            if not isinstance(s_sels, (list, tuple)) or not s_sels:
                continue
            first_strike_id = _first_level_attr(s_sels, "strike_id")
            strike_market_id = (
                f"{base_market_id}:{first_strike_id}"
                if first_strike_id is not None
                else base_market_id
            )
            strike_display = strike.get("name") or strike.get("display") or _first_level_attr(s_sels, "strike")
            if strike_display is not None and str(strike_display) not in base_market_name:
                strike_market_name = f"{base_market_name} ({strike_display})" if base_market_name else str(strike_display)
            else:
                strike_market_name = base_market_name
            _emit_selections(
                event_id=event_id,
                market_id=strike_market_id,
                market_name=strike_market_name,
                market_status=market_status,
                selections=s_sels,
            )

    return snapshots
