#!/usr/bin/env python3
"""Decision core for the Kalshi NBA prop singles TAKER desk (SHADOW ONLY).

Doctrine wiring (all standing, none invented here):
  - Probability-first gate: OUR strike probability (STACK+E close
    predictor repriced through its NegBin machinery) vs Kalshi's
    takeable price, net of the exact Kalshi taker fee
    (mlb.execution.kalshi.fees.taker_fee, multiplier 1.0 as the shadow
    uses; the series' live fee_multiplier is logged by the desk when
    readable). The sportsbook panel is a witness and the blend input,
    never the trigger.
  - Blend: repo blend math (ev.daily_projections.blend_p_over),
    logit-space market-anchored posterior. The WEIGHTS are config,
    not code: blend_weights.json carries the model weight c and the
    per-book witness weights per family (owner decision, Nov 29,
    2026). The shipped set is PROVISIONAL (c = 0.14, the repo
    walk-forward constant for NBA rebounds; uniform book weights)
    pending the dedicated weights study, whose recommendation goes
    to the owner before any weights are adopted.
  - Sizing: fractional Kelly on the blended probability at the all-in
    cost (ask + fee), fraction 0.25, bankroll $1000, per-bet cap 5%
    (ev.sizing constants PAPER_BANKROLL_USD / KELLY_FRACTION /
    MAX_STAKE_FRACTION). Binary-contract Kelly f* = (p - c)/(1 - c)
    is algebraically identical to mlb_core.odds.utils.kelly_pct on the
    equivalent decimal price; it is computed directly here to avoid
    American-odds rounding, then the same caps are applied.
  - Correlated exposure (log-growth approach rule 5): all strikes and
    sides on the same player-game are one combined position. V1
    treatment: the group's total shadow stake is capped at the
    per-bet cap (5% of bankroll) and the slate-day total at 25%.
    The exact joint Kelly over the player's NegBin count distribution
    is computable from the same machinery and is the named upgrade;
    the cap is the conservative approximation, not a silent shortcut.
  - Entry band 0.20-0.80 and the fee + 2.5c net-edge bar mirror the
    live-props ruling's entry guards (RUL-20261129-nba-live-props-
    design, fee-drag guard), applied here to shadow decisions.

Family admission: FAMILIES is the single switchboard. A family is
admitted only when a validated probability provider is registered for
it. KXNBAREB is admitted (STACK+E). KXNBAPTS is present but NOT
admitted: no validated fundamental Points model exists, and the
decision core will refuse it until a provider is registered — that
refusal is the architecture working, not a gap.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

MODEL_DIR = Path("/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, str(MODEL_DIR))

from ev.daily_projections import blend_p_over  # noqa: E402
from ev.sizing import (  # noqa: E402
    KELLY_FRACTION,
    MAX_STAKE_FRACTION,
    PAPER_BANKROLL_USD,
)
from mlb.execution.kalshi.fees import taker_fee  # noqa: E402
from modeling.build1 import rebounds_shadow as RS  # noqa: E402

# ---------------------------------------------------------------------------
# Family admission switchboard. Admitting a family later = register a
# probability provider + flip "admitted"; the decision core below does
# not change.
# ---------------------------------------------------------------------------
FAMILIES: dict[str, dict] = {
    "KXNBAREB": {
        "admitted": True,
        "stat": "rebounds",
        "provider": "stack_e_rebounds",
        "market_bestbook": "player_rebounds",
    },
    "KXNBAPTS": {
        "admitted": False,
        "stat": "points",
        "provider": None,  # no validated fundamental Points model exists
        "market_bestbook": "player_points",
    },
}

# Gate / sizing constants (see module docstring for provenance).
TRIGGER_NET_EDGE = 0.025     # model prob - ask - fee must reach +2.5pp
NEAR_MISS_FLOOR = 0.0        # log near-misses with net model edge in [0, bar)
ASK_BAND = (0.20, 0.80)      # takeable price band for entries
GROUP_CAP_FRACTION = MAX_STAKE_FRACTION   # per player-game combined cap
DAY_CAP_FRACTION = 0.25                   # per slate-day total shadow stake cap
COOLDOWN_S = 900.0           # min seconds between fires on same (ticker, side)
REFIRE_IMPROVE = 0.01        # ... unless the ask improves by >= 1c
BOOK_MAX_AGE_S = 180.0       # book freshness required for a decision
FEE_MULTIPLIER = 1.0         # matches the shadow; desk logs the live series value


import re

_OWN_DOWNGRADE = re.compile(r"own:[^;]*->\s*(Out|Doubtful|Questionable)")


def own_downgrade(prob_row: dict) -> bool:
    """True only when the player's OWN injury status worsened after the
    sportsbook open (detail entries prefixed 'own:'). Teammate entries
    ('tm(Name):...->Out') are the model's opportunity context — the
    frozen model's evidence base includes those spots — and do NOT
    veto; they are logged as context on the decision row instead."""
    detail = str(prob_row.get("post_open_inj_detail") or "")
    return bool(_OWN_DOWNGRADE.search(detail))


def apply_exposure_caps(fires: list[dict], bankroll: float = PAPER_BANKROLL_USD) -> list[dict]:
    """Stateless group/day caps for replay post-processing (the live
    desk applies the same caps statefully, plus its refire cooldown).
    Group key = (event, player). Fires are processed in list order;
    a fire that exceeds the remaining room is scaled down to fit
    (FIRE_CAPPED_EXPOSURE) or zeroed (FIRE_BLOCKED_EXPOSURE)."""
    from mlb.execution.kalshi.fees import taker_fee as _tf
    g_cap = GROUP_CAP_FRACTION * bankroll
    d_cap = DAY_CAP_FRACTION * bankroll
    groups: dict[str, float] = {}
    total = 0.0
    for d in fires:
        if d.get("reason") != "FIRE":
            continue
        g = f"{d.get('game')}:{d.get('player')}"
        room = min(g_cap - groups.get(g, 0.0), d_cap - total)
        if room <= 0:
            d["reason"] = "FIRE_BLOCKED_EXPOSURE"
            d["size_contracts"] = 0
            d["size_usd"] = 0.0
            continue
        if d["size_usd"] > room:
            ask = d["ask_side"]
            n = int(room // (ask + d["fee_per_contract"]))
            if n <= 0:
                d["reason"] = "FIRE_BLOCKED_EXPOSURE"
                d["size_contracts"] = 0
                d["size_usd"] = 0.0
                continue
            d["size_contracts"] = n
            d["size_usd"] = round(n * ask + _tf(ask, float(n), multiplier=FEE_MULTIPLIER), 4)
            d["reason"] = "FIRE_CAPPED_EXPOSURE"
        groups[g] = groups.get(g, 0.0) + d["size_usd"]
        total += d["size_usd"]
    return fires


def p_over_at_strike(prob_row: dict, strike: float, phi_table: dict) -> float:
    """Our P(rebounds > strike) for one player-game: the shadow mapper's
    exact reprice call (open_line, p_glm) -> strike."""
    return float(RS.reprice_rebounds_nbinom(
        float(prob_row["open_line"]), float(prob_row["p_glm"]), float(strike), phi_table))


# ---------------------------------------------------------------------------
# Blend weights: CONFIG, not code (owner decision, Nov 29, 2026).
# blend_weights.json carries, per family, the model weight c and the
# per-book witness weights. The shipped set is PROVISIONAL pending the
# dedicated weights study; its recommendation goes to the owner before
# any weights are adopted. The blend MATH stays the repo's
# (ev.daily_projections.blend_p_over, logit-space, market-anchored);
# only the weights moved to config.
# ---------------------------------------------------------------------------
BLEND_CONFIG_PATH = Path(__file__).resolve().parent / "blend_weights.json"
_BLEND_CFG: dict | None = None


def load_blend_config() -> dict:
    global _BLEND_CFG
    if _BLEND_CFG is None:
        _BLEND_CFG = json.loads(BLEND_CONFIG_PATH.read_text())
    return _BLEND_CFG


def family_blend(family: str) -> dict:
    """{c, book_weights, version, status} for a family, from config."""
    cfg = load_blend_config()
    fam = (cfg.get("families") or {}).get(family) or {}
    return {
        "c": float(fam.get("model_weight_c", 0.14)),
        "book_weights": fam.get("book_weights") or {"default": 1.0},
        "version": cfg.get("version", "unknown"),
        "status": cfg.get("status", "unknown"),
    }


def blend_over(p_model_over: float, p_mkt_over: float | None, c: float) -> float | None:
    """Repo blend math with the config's model weight c:
    logit(p) = logit(market) + c * (logit(model) - logit(market))."""
    if p_mkt_over is None:
        return None
    return blend_p_over(p_model_over, p_mkt_over, c=c)


def kelly_contracts(p_blend_side: float, ask: float, fee_per_contract: float,
                    bankroll: float = PAPER_BANKROLL_USD) -> tuple[int, float]:
    """(contracts, stake_usd) at quarter Kelly on the blended prob,
    all-in cost c = ask + fee. 0 unless the all-in price beats the blend
    (the repo price gate). Stake capped at MAX_STAKE_FRACTION * bankroll;
    the exact aggregate fee for the final contract count is then
    recomputed with taker_fee and the count trimmed to fit the cap."""
    c = ask + fee_per_contract
    if c <= 0.0 or c >= 1.0 or p_blend_side <= c:
        return 0, 0.0
    f_full = (p_blend_side - c) / (1.0 - c)
    stake_cap = MAX_STAKE_FRACTION * bankroll
    stake = min(KELLY_FRACTION * f_full * bankroll, stake_cap)
    n = int(stake // c)
    while n > 0:
        total = n * ask + taker_fee(ask, float(n), multiplier=FEE_MULTIPLIER)
        if total <= stake_cap + 1e-9:
            return n, round(total, 4)
        n -= 1
    return 0, 0.0


def evaluate_contract(
    *,
    prob_row: dict,
    phi_table: dict,
    strike: float,
    side: str,                    # "yes" (over) or "no" (under)
    yes_bid: float,
    yes_ask: float,
    depth_side: float,            # contracts resting at the taken side's ask
    book_age_s: float,
    p_mkt_over: float | None,     # witness panel prob of OVER at this strike
    witness_summary: dict | None,
    family: str = "KXNBAREB",
) -> dict:
    """One contract evaluation. Returns the full decision record fields
    (minus timestamps/identity, which the caller adds). Every outcome
    carries a reason code; FIREs carry the would-be size."""
    ask = yes_ask if side == "yes" else (1.0 - yes_bid)
    out: dict = {
        "strike": strike,
        "side": side,
        "kalshi_yes_bid": yes_bid,
        "kalshi_yes_ask": yes_ask,
        "ask_side": round(ask, 4) if math.isfinite(ask) else None,
        "depth_side": depth_side,
        "book_age_s": round(book_age_s, 1),
        "witness": witness_summary,
    }
    if not (math.isfinite(yes_bid) and math.isfinite(yes_ask)) or yes_ask <= 0 or yes_bid < 0:
        out.update(reason="PASS_NO_BOOK", size_contracts=0, size_usd=0.0)
        return out
    if book_age_s > BOOK_MAX_AGE_S:
        out.update(reason="PASS_STALE_BOOK", size_contracts=0, size_usd=0.0)
        return out
    out["inj_context"] = prob_row.get("post_open_inj_detail") or None
    if own_downgrade(prob_row):
        out.update(reason="PASS_INJURY_FLAG", size_contracts=0, size_usd=0.0)
        return out

    p_over = p_over_at_strike(prob_row, strike, phi_table)
    p_model = p_over if side == "yes" else 1.0 - p_over
    fee1 = taker_fee(ask, 1.0, multiplier=FEE_MULTIPLIER) if 0.0 < ask < 1.0 else float("nan")
    net_edge_model = p_model - ask - fee1 if math.isfinite(fee1) else float("nan")
    out.update({
        "p_model_over": round(p_over, 6),
        "p_model_side": round(p_model, 6),
        "fee_per_contract": round(fee1, 6) if math.isfinite(fee1) else None,
        "net_edge_model_pp": round(net_edge_model * 100.0, 3) if math.isfinite(net_edge_model) else None,
    })

    if not (ASK_BAND[0] <= ask <= ASK_BAND[1]):
        out.update(reason="PASS_PRICE_BAND", size_contracts=0, size_usd=0.0)
        return out
    if depth_side < 1:
        out.update(reason="PASS_DEPTH", size_contracts=0, size_usd=0.0)
        return out
    if not math.isfinite(net_edge_model) or net_edge_model < NEAR_MISS_FLOOR:
        out.update(reason="PASS_NO_EDGE", size_contracts=0, size_usd=0.0)
        return out
    if net_edge_model < TRIGGER_NET_EDGE:
        out.update(reason="NEAR_MISS", size_contracts=0, size_usd=0.0)
        return out

    # Trigger passed on the raw model probability (probability-first).
    fb = family_blend(family)
    out["blend_c"] = fb["c"]
    out["blend_weights_version"] = fb["version"]
    out["blend_weights_status"] = fb["status"]
    blend = blend_over(p_over, p_mkt_over, fb["c"])
    if blend is None:
        out.update(reason="FIRE_NO_WITNESS", size_contracts=0, size_usd=0.0,
                   p_blend_side=None)
        return out
    p_blend_side = blend if side == "yes" else 1.0 - blend
    out["p_mkt_over"] = round(p_mkt_over, 6) if p_mkt_over is not None else None
    out["p_blend_side"] = round(p_blend_side, 6)
    n, stake = kelly_contracts(p_blend_side, ask, fee1)
    if n <= 0:
        out.update(reason="FIRE_BLOCKED_BLEND", size_contracts=0, size_usd=0.0)
        return out
    if math.isfinite(depth_side):
        n = min(n, int(depth_side))
    if n <= 0:
        out.update(reason="PASS_DEPTH", size_contracts=0, size_usd=0.0)
        return out
    total = n * ask + taker_fee(ask, float(n), multiplier=FEE_MULTIPLIER)
    out.update(reason="FIRE", size_contracts=n, size_usd=round(total, 4))
    return out
