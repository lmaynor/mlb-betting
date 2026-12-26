"""
OPS-225 S1 decision wrapper applying the early-window reserve on top of frozen `candidate.decide`.
"""

from __future__ import annotations

import dataclasses

import candidate as cand
from s1_config import reserve_cents

_FROZEN_DECIDE = cand.decide


def max_loss_at(price: float, qty: float, cfg: cand.CandidateConfig) -> float:
    """Worst-case loss in dollars for `qty` NO contracts at `price`, including `fee_max`."""
    return round(price * qty + cand.fee_max(qty, price, cfg), 4)


def apply_reserve(
    decision: cand.Decision,
    minutes_out: float,
    cfg: cand.CandidateConfig,
) -> cand.Decision:
    """Apply the S1 early-window reserve to a QUOTE decision and re-run entry checks."""
    if decision.action != cand.QUOTE:
        return decision
    reserve = reserve_cents(decision.fair_no, minutes_out)
    if reserve == 0.0:
        return decision
    adjusted = round(decision.quote_price + reserve, 4)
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
    return dataclasses.replace(decision, quote_price=adjusted)


def decide_with_reserve(
    rfq: cand.RFQInput,
    now: float,
    cfg: cand.CandidateConfig,
    components: cand.ComponentIndex,
    delivery: cand.DeliveryState,
    *,
    _base_decide=None,
) -> cand.Decision:
    """Call frozen `candidate.decide`, then apply S1 early-window reserve on QUOTE decisions."""
    fn = _FROZEN_DECIDE if _base_decide is None else _base_decide
    d = fn(rfq, now, cfg, components, delivery)
    if d.action != cand.QUOTE:
        return d
    minutes_out = (min(leg.game_start_ts for leg in rfq.legs) - now) / 60.0
    return apply_reserve(d, minutes_out, cfg)
