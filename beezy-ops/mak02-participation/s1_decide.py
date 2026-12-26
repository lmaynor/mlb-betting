"""
OPS-225 S1 native decision path (`decide_s1`), raw-fair band classification, and
early-window reserve (subtracted from NO fair, floored to a legal tick).
"""

from __future__ import annotations

import dataclasses
import math
from datetime import datetime

import candidate as cand
from s1_config import reserve_cents

S1_BAND_FAIR = "S1_BAND_FAIR"


def fair_band(fair: float) -> str | None:
    """Classify band on raw NO fair (DECIDED prereg definition).

    Primary NO fair in [0.603, 0.90]; secondary in (0.90, 0.97]; else None.
    """
    if 0.603 <= fair <= 0.90:
        return "primary"
    if 0.90 < fair <= 0.97:
        return "secondary"
    return None


def max_loss_at(price: float, qty: float, cfg: cand.CandidateConfig) -> float:
    """Worst-case loss in dollars for `qty` NO contracts at `price`, including `fee_max`."""
    return round(price * qty + cand.fee_max(qty, price, cfg), 4)


def apply_reserve(
    decision: cand.Decision,
    minutes_out: float,
    cfg: cand.CandidateConfig,
) -> cand.Decision:
    """Subtract the S1 early-window reserve from raw NO fair, floor to a legal tick,
    and re-run entry fee and per-quote loss checks on the adjusted price.
    """
    if decision.action != cand.QUOTE:
        return decision
    reserve = reserve_cents(decision.fair_no, minutes_out)
    if reserve == 0.0:
        return decision
    adjusted_raw = decision.fair_no - reserve
    # Conservative rounding for a NO buyer: floor to legal tick, never round up.
    adjusted = round(math.floor(adjusted_raw / cfg.tick + 1e-9) * cfg.tick, 4)
    if adjusted < cfg.tick - 1e-9:
        return dataclasses.replace(
            decision,
            action=cand.ABSTAIN,
            reason=cand.R_PER_QUOTE_LOSS,
            arm=None,
            quote_price=adjusted,
        )
    if adjusted > decision.quote_price + 1e-9:
        return dataclasses.replace(
            decision,
            action=cand.ABSTAIN,
            reason=cand.R_FEE_BOUND,
            arm=None,
            quote_price=adjusted,
        )
    qty = decision.resolved_quantity
    ok, _why = cand.fee_bound_ok(qty, adjusted, cfg)
    if not ok:
        return dataclasses.replace(
            decision,
            action=cand.ABSTAIN,
            reason=cand.R_FEE_BOUND,
            arm=None,
            quote_price=adjusted,
        )
    if adjusted * qty + cand.fee_max(qty, adjusted, cfg) > 1.00 + 1e-9:
        return dataclasses.replace(
            decision,
            action=cand.ABSTAIN,
            reason=cand.R_PER_QUOTE_LOSS,
            arm=None,
            quote_price=adjusted,
        )
    return dataclasses.replace(
        decision,
        quote_price=adjusted,
        tick_delta=round(adjusted - decision.fair_no, 4),
    )


def decide_s1(
    rfq: cand.RFQInput,
    now: float,
    cfg: cand.CandidateConfig,
    components: cand.ComponentIndex,
    delivery: cand.DeliveryState,
) -> cand.Decision:
    """S1-native decision path mirroring `candidate.decide` step for step, with:
      a. Both-bounds freshness check (`0 <= age <= cfg.max_leg_input_age_sec`).
      b. Band classification on raw NO fair BEFORE fee/loss/component/cap checks.
      c. Early-window reserve subtracted from raw fair and floored to legal tick,
         with fee-bound and per-quote-loss checks run on the final price.
      d. Primary-only execution caps keyed on the raw-fair band (`band == "primary"`).
    """
    legs = list(rfq.legs)
    games = tuple(sorted({l.game_key for l in legs}))

    def abstain(reason: str, **kw) -> cand.Decision:
        return cand.Decision(cand.ABSTAIN, reason, rfq.rfq_id, component_games=games, **kw)

    if len(legs) < cfg.min_legs or (cfg.max_legs is not None and len(legs) > cfg.max_legs):
        return abstain(cand.R_LEG_COUNT)
    if any(l.sport != cfg.sport for l in legs):
        return abstain(cand.R_NOT_NBA)
    if len(games) != len(legs):
        return abstain(cand.R_SAME_GAME)
    if any(l.side not in ("yes", "no") for l in legs):
        return abstain(cand.R_LEG_COUNT)
    if any(not (0.0 < l.p_cons_yes < 1.0) for l in legs):
        return abstain(cand.R_FRESHNESS)

    # Timing: verified pregame; earliest start within cfg timing window; same ET slate; span <= cfg.
    if any(l.game_status != "pregame" for l in legs):
        return abstain(cand.R_TIMING)
    starts = [l.game_start_ts for l in legs]
    earliest, latest = min(starts), max(starts)
    minutes_out = (earliest - now) / 60.0
    if minutes_out < cfg.timing_min_minutes - 1e-9 or minutes_out > cfg.timing_max_minutes + 1e-9:
        return abstain(cand.R_TIMING)
    slate_dates = {datetime.fromtimestamp(s, cand.ET).date().isoformat() for s in starts}
    if len(slate_dates) != 1 or (latest - earliest) > cfg.max_start_span_hours * 3600.0 + 1e-9:
        return abstain(cand.R_SLATE)
    event_date = next(iter(slate_dates))

    # Freshness: both bounds (reject future timestamps and stale inputs).
    for l in legs:
        age = now - l.source_ts
        if age < 0.0 or age > cfg.max_leg_input_age_sec + 1e-9:
            return abstain(cand.R_FRESHNESS)

    # Quantity discipline.
    qty, qbad = cand.resolve_quantity(rfq, cfg)
    if qbad:
        return abstain(qbad, resolved_quantity=qty)
    assert qty is not None

    # Pricing and raw-fair band classification BEFORE fee/loss/band-dependent checks.
    fair_no = cand.consensus_no_fair(legs)
    base_price = cand.nearest_tick_ties_down(fair_no, cfg.tick)
    band = fair_band(fair_no)
    if band is None:
        return abstain(
            S1_BAND_FAIR,
            band=None,
            fair_no=fair_no,
            quote_price=base_price,
            tick_delta=round(base_price - fair_no, 4),
            event_date=event_date,
            resolved_quantity=qty,
        )

    # Early-window reserve: subtract from raw fair and floor to legal tick.
    reserve = reserve_cents(fair_no, minutes_out)
    if reserve > 0.0:
        adjusted_raw = fair_no - reserve
        price = round(math.floor(adjusted_raw / cfg.tick + 1e-9) * cfg.tick, 4)
        base = dict(
            band=band,
            fair_no=fair_no,
            quote_price=price,
            tick_delta=round(price - fair_no, 4),
            event_date=event_date,
            resolved_quantity=qty,
        )
        if price < cfg.tick - 1e-9:
            return abstain(cand.R_PER_QUOTE_LOSS, **base)
        if price > base_price + 1e-9:
            return abstain(cand.R_FEE_BOUND, **base)
    else:
        price = base_price
        base = dict(
            band=band,
            fair_no=fair_no,
            quote_price=price,
            tick_delta=round(price - fair_no, 4),
            event_date=event_date,
            resolved_quantity=qty,
        )

    # Fee bound + per-quote max-loss checks on FINAL price (after banding and reserve).
    ok, _why = cand.fee_bound_ok(qty, price, cfg)
    if not ok:
        return abstain(cand.R_FEE_BOUND, **base)
    if price * qty + cand.fee_max(qty, price, cfg) > 1.00 + 1e-9:
        return abstain(cand.R_PER_QUOTE_LOSS, **base)

    # Component rule: wholly inside one established component, or wholly disjoint.
    comp_id, bridge = components.classify(games)
    if bridge:
        return abstain(cand.R_COMPONENT_BRIDGE, **base)
    base["component_id"] = comp_id

    # Band-dependent execution caps: primary-only, keyed on raw-fair band.
    if band == "primary":
        if comp_id is not None and delivery.component_primary_execs.get(comp_id, 0) >= cfg.max_primary_exec_per_component:
            return abstain(cand.R_COMPONENT_CAP, **base)
        if delivery.date_primary_execs.get(event_date, 0) >= cfg.max_primary_exec_per_date:
            return abstain(cand.R_DATE_CAP, **base)

    arm = cand.split_arm(rfq.rfq_id, cfg)
    if arm == "control":
        return cand.Decision(
            cand.ABSTAIN,
            cand.R_CONTROL_ARM,
            rfq.rfq_id,
            arm="control",
            component_games=games,
            **base,
        )
    return cand.Decision(
        cand.QUOTE,
        cand.QUOTE,
        rfq.rfq_id,
        arm="live",
        component_games=games,
        **base,
    )


def decide_with_reserve(
    rfq: cand.RFQInput,
    now: float,
    cfg: cand.CandidateConfig,
    components: cand.ComponentIndex,
    delivery: cand.DeliveryState,
    *,
    _base_decide=None,
) -> cand.Decision:
    """Thin delegate to `decide_s1` (preserves signature; ignores `_base_decide`)."""
    del _base_decide
    return decide_s1(rfq, now, cfg, components, delivery)
