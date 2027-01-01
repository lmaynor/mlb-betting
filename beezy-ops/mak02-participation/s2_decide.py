"""
OPS-226 S2 native decision path (`s2_decide.py`).

Order (strictly native; never routes through frozen `candidate.decide`):
  1. Parse shape (`target_cost` vs `resolved` 2..25; exactly 1 is NOT S2's; >25 rejected).
  2. Leg structure, window (10-840 min before earliest tip), same ET slate day / 14h span,
     both-bounds leg staleness (0 <= age <= 600s), and active book count (>= 3 per leg).
  3. Raw consensus NO fair and primary-band classification ([0.603, 0.90] ONLY).
  4. Early-window reserve (>120 min out) on raw fair, floored to legal tick -> final price.
  5. Pre-quote worst-case check (`s2_risk.pre_quote_check`: WC <= $25.00).
  6. Caps ledger check (when `ledger` is supplied).
  7. QUOTE or named ABSTAIN reason.

Every decision (QUOTE or ABSTAIN) explicitly preserves built legs and timing
(`minutes_out`, `timing_known`) so downstream strata/reads never drop decisions silently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

import candidate as cand
from s2_config import (
    S2Config,
    VERIFIED_MAKER_FEE_COEF,
    default_s2_config,
    reserve_cents,
    s2_candidate_config,
)
from s2_risk import S2RiskLedger, bound_contracts, pre_quote_check, worst_case

# S2 decision / abstention reason codes
S2_QUOTE = cand.QUOTE
S2_ABSTAIN = cand.ABSTAIN

S2_SHAPE_UNKNOWN = "S2_ABSTAIN_SHAPE_UNKNOWN"
S2_QUANTITY_ONE = "S2_ABSTAIN_QUANTITY_ONE"
S2_QUANTITY_OUT_OF_RANGE = "S2_ABSTAIN_QUANTITY_OUT_OF_RANGE"
S2_INVALID_TARGET_COST = "S2_ABSTAIN_INVALID_TARGET_COST"
S2_LEG_COUNT = "S2_ABSTAIN_LEG_COUNT"
S2_NOT_NBA = "S2_ABSTAIN_NOT_NBA"
S2_SAME_GAME = "S2_ABSTAIN_SAME_GAME"
S2_BAD_LEG_INPUT = "S2_ABSTAIN_BAD_LEG_INPUT"
S2_TIMING = "S2_ABSTAIN_TIMING"
S2_TIMING_UNKNOWN = "S2_ABSTAIN_TIMING_UNKNOWN"
S2_SLATE = "S2_ABSTAIN_SLATE"
S2_STALE_INPUT = "S2_ABSTAIN_STALE_INPUT"
S2_ESPN_SNAPSHOT_STALE = "S2_ABSTAIN_ESPN_SNAPSHOT_STALE"
S2_BOOK_COUNT = "S2_ABSTAIN_BOOK_COUNT"
S2_OUT_OF_BAND = "S2_ABSTAIN_OUT_OF_BAND"
S2_MARGIN_FLOOR = "S2_ABSTAIN_MARGIN_FLOOR"
S2_PRICE_INVALID = "S2_ABSTAIN_PRICE_INVALID"
S2_FEE_BOUND = cand.R_FEE_BOUND
S2_PER_QUOTE_CAP = "S2_ABSTAIN_PER_QUOTE_CAP"
S2_COMPONENT_BRIDGE = cand.R_COMPONENT_BRIDGE
S2_LEG_BUILD_FAILED = "S2_LEG_BUILD_FAILED"
S2_FV_MISSING = "S2_ABSTAIN_FV_MISSING"
S2_NO_LIVE_TWO_SIDED = "S2_ABSTAIN_NO_LIVE_TWO_SIDED"
S2_READER_LAG_STALE = "S2_READER_LAG_STALE"
S2_TAPE_SILENT = "S2_TAPE_SILENT"
S2_QUOTES_STOPPED = "S2_QUOTES_STOPPED"
S2_KILLED = "S2_STOP_KILLED"

# Verified KXMVECROSSCATEGORY combo maker coefficient (W-P3 Dec 29, 2026) and
# thin-edge volume quoting floor constants. S2Config.fee_rate is the same
# verified coefficient, so the pricing floor and the capital/reserve layer
# share one fee input (Astra fee unification, Dec 30, 2026); the old 0.07
# stand-in is retired.
# Value comes from the single shared constant VERIFIED_MAKER_FEE_COEF in s2_config.
MAKER_FEE_COEF_VERIFIED = VERIFIED_MAKER_FEE_COEF
MARGIN_FLOOR = 0.01
WITNESS_FUZZ = 0.005


def verified_fee_per_unit(price: float) -> float:
    """Per-contract-unit maker fee in dollars (0.035 * p * (1 - p)), rounded UP
    to the next 0.0001."""
    p = float(price)
    raw = MAKER_FEE_COEF_VERIFIED * p * (1.0 - p)
    return math.ceil(raw * 10000.0 - 1e-12) / 10000.0

# Ruling Q2 (Dec 27, 2026): a leg carrying one of these tags was priced under
# the ruling's own book-count standard, enforced at construction time in
# pricing_construction.construct_price, and is exempt from
# cfg.min_books_per_leg in decide_s2's book-count gate; all other legs are
# unchanged.
# Dec 29, 2026 Astra tightening (Luc-approved, 08:41 CT): removed the
# single-book live sub-tier (`midpoint_single_book_bracket`);
# `midpoint_single_book_shadow` is intentionally omitted so a shadow-tagged
# leg can never satisfy the book-count exemption (fail-closed).
CONSTRUCTED_PRICE_SOURCES = frozenset({
    "direct_1book_corroborated", "midpoint_bracket",
    "anchored_dist_prop", "prot_adjusted"})

# Dec 29, 2026 FV-first re-aim (OPS-226): fair-value / fallback pricing bases
# exempt from cfg.min_books_per_leg in decide_s2's book-count gate.
# `midpoint_single_book_shadow` is intentionally absent from both sets.
FV_PRICE_SOURCES = frozenset({
    "model_fv_prop", "prot_model_fv",
    "lastknown_tape", "tape_carry_90s", "parlayapi_ref"})

# OPS-226 timestamp-integrity fix (Astra D4/D5): explicit freshness-rule markers
# distinguishing legs with an external market observation from model-implied legs.
FRESHNESS_RULE_OBSERVED = "observed"
FRESHNESS_RULE_MODEL_IMPLIED = "model_implied_no_observation"


def leg_freshness_rule(leg) -> str:
    """Return the freshness-guard rule governing `leg`."""
    explicit = getattr(leg, "freshness_rule", None)
    if explicit is not None:
        return str(explicit)
    if (
        getattr(leg, "approx_kind", None) == "model_implied_anchor"
        or getattr(leg, "anchor_source", None) == "model"
    ):
        return FRESHNESS_RULE_MODEL_IMPLIED
    return FRESHNESS_RULE_OBSERVED


@dataclass(frozen=True)
class S2LegInput:
    ticker: str
    side: str
    sport: str
    game_key: str
    p_cons_yes: float
    source_ts: float | None
    game_start_ts: float | None
    game_status: str = "pregame"
    player_norm: str | None = None
    event_ticker: str | None = None
    n_books: int | None = None
    price_source: str | None = None
    bracket_gap: float | None = None
    max_bracket_age_sec: float | None = None
    bracket_sync_delta_sec: float | None = None
    key_number_flag: bool = False
    prot_p_c: float | None = None
    anchor_line: float | None = None
    anchor_p_mkt: float | None = None
    anchor_p_model: float | None = None
    anchor_scale: float | None = None
    anchor_divergence: bool = False
    witness_p: float | None = None
    prot_class: str | None = None
    prot_minutes_class: str | None = None
    prot_injury_tags: tuple | None = None
    prot_base_source: str | None = None
    prop_refusal: str | None = None
    bracket_low_books: tuple | None = None
    bracket_high_books: tuple | None = None
    bracket_low_p: float | None = None
    bracket_high_p: float | None = None
    source_quote_ts: float | None = None
    newest_quote_ts: float | None = None
    book_oldest_age_sec: float | None = None
    book_newest_age_sec: float | None = None
    n_quote_missing: int | None = None
    shadow_price_source: str | None = None
    shadow_p_cons_yes: float | None = None
    devig_power_p: float | None = None
    devig_abs_diff: float | None = None
    anchor_source: str | None = None        # "tape" | "parlayapi" | "last_known_tape" | "model"
    approx_kind: str | None = None          # None | "midpoint_bracket" | "last_known_anchor" | "model_implied_anchor"
    anchor_age_sec: float | None = None
    anchor_ts: float | None = None
    witness_divergence: float | None = None # p_cons_yes - witness_p when both exist
    witness_within_fuzz: bool | None = None # abs(witness_divergence) <= WITNESS_FUZZ
    artifact_states_asof: str | None = None # serving artifact states_asof for FV legs
    assembled_ts: float | None = None       # runner build time (epoch seconds)
    provider_fetch_ts: float | None = None  # ParlayAPI cache fetch time (kept separate per D5)
    freshness_rule: str | None = None       # explicit guard-treatment marker when set by builder


@dataclass(frozen=True)
class S2RFQInput:
    rfq_id: str
    market_ticker: str
    legs: tuple
    contracts: float | None = None
    target_cost_dollars: float | None = None
    target_cost_excludes_fees: int | bool | None = None


@dataclass(frozen=True)
class S2Decision:
    action: str
    reason: str
    rfq_id: str
    shape: str | None = None                 # 'target_cost' | 'resolved' | None
    target_cost_dollars: float | None = None
    target_cost_excludes_fees: int | None = None
    band: str | None = None                  # 'primary' | None
    arm: str | None = None                   # 'live' when QUOTE, else None
    fair_no: float | None = None
    reserve: float | None = None
    quote_price: float | None = None
    tick_delta: float | None = None
    c_bound: float | None = None
    worst_case: float | None = None
    component_games: tuple = ()
    component_id: str | None = None
    event_date: str | None = None
    resolved_quantity: float | None = None
    minutes_out: float | None = None
    timing_known: bool = False
    margin_demanded: float | None = None
    margin_after_fee: float | None = None


def fair_band_s2(fair_no: float, cfg: S2Config | None = None) -> str | None:
    """Classify band on raw NO fair. S2 quotes primary band [0.603, 0.90] ONLY."""
    c = default_s2_config() if cfg is None else cfg
    lo, hi = c.band
    if lo - 1e-12 <= fair_no <= hi + 1e-12:
        return "primary"
    return None


def _parse_shape(
    rfq: S2RFQInput | cand.RFQInput,
    cfg: S2Config,
) -> tuple[str | None, float | int | None, int | None, str | None]:
    """Return `(shape, T_or_C, excl_fees_flag, reject_reason)`.

    Shape rules:
      * If `contracts` is present:
        - exact 1 -> reject `S2_QUANTITY_ONE` (belongs to control/S1, not S2)
        - integer in `[2, 25]` -> `("resolved", int(contracts), None, None)`
        - otherwise -> reject `S2_QUANTITY_OUT_OF_RANGE`
      * Else if `target_cost_dollars` is present:
        - finite > 0 -> `("target_cost", float(target_cost_dollars), excl, None)`
        - otherwise -> reject `S2_INVALID_TARGET_COST`
      * Else -> reject `S2_SHAPE_UNKNOWN`.
    """
    raw_excl = getattr(rfq, "target_cost_excludes_fees", None)
    if isinstance(raw_excl, bool):
        excl_flag: int | None = 1 if raw_excl else 0
    elif isinstance(raw_excl, int) and raw_excl in (0, 1):
        excl_flag = int(raw_excl)
    else:
        excl_flag = None

    if rfq.contracts is not None:
        try:
            q_val = float(rfq.contracts)
        except (TypeError, ValueError):
            return None, None, excl_flag, S2_QUANTITY_OUT_OF_RANGE
        if not math.isfinite(q_val):
            return None, None, excl_flag, S2_QUANTITY_OUT_OF_RANGE
        if abs(q_val - 1.0) <= 1e-9:
            return "resolved", 1, excl_flag, S2_QUANTITY_ONE
        if abs(q_val - round(q_val)) > 1e-9:
            return "resolved", q_val, excl_flag, S2_QUANTITY_OUT_OF_RANGE
        q_int = int(round(q_val))
        if q_int < cfg.resolved_min_qty or q_int > cfg.resolved_max_qty:
            return "resolved", q_int, excl_flag, S2_QUANTITY_OUT_OF_RANGE
        return "resolved", q_int, excl_flag, None

    if rfq.target_cost_dollars is not None:
        try:
            t_val = float(rfq.target_cost_dollars)
        except (TypeError, ValueError):
            return "target_cost", None, excl_flag, S2_INVALID_TARGET_COST
        if not math.isfinite(t_val) or t_val <= 0.0:
            return "target_cost", t_val, excl_flag, S2_INVALID_TARGET_COST
        return "target_cost", t_val, excl_flag, None

    return None, None, excl_flag, S2_SHAPE_UNKNOWN


def _extract_timing(legs: list, now: float) -> tuple[float | None, bool, str | None, list[float]]:
    starts: list[float] = []
    for l in legs:
        st = getattr(l, "game_start_ts", None)
        if st is None:
            return None, False, None, []
        st_f = float(st)
        if not math.isfinite(st_f) or st_f <= 0.0:
            return None, False, None, []
        starts.append(st_f)
    if not starts:
        return None, False, None, []
    earliest = min(starts)
    minutes_out = (earliest - float(now)) / 60.0
    slate_dates = {datetime.fromtimestamp(s, cand.ET).date().isoformat() for s in starts}
    event_date = next(iter(slate_dates)) if len(slate_dates) == 1 else None
    return minutes_out, True, event_date, starts


def _book_count_ok(leg, nb, cfg) -> bool:
    ps = getattr(leg, "price_source", None)
    if ps in CONSTRUCTED_PRICE_SOURCES or ps in FV_PRICE_SOURCES:
        return True
    if nb is None or isinstance(nb, bool):
        return False
    return int(nb) >= cfg.min_books_per_leg


def decide_s2(
    rfq: S2RFQInput | cand.RFQInput,
    now: float,
    cfg: S2Config | None = None,
    *,
    book_counts: Iterable[int] | dict[str, int] | None = None,
    ledger: S2RiskLedger | None = None,
    components: cand.ComponentIndex | None = None,
) -> S2Decision:
    """Native OPS-226 S2 decision path."""
    c = default_s2_config() if cfg is None else cfg
    legs = list(rfq.legs or ())
    games = tuple(sorted({str(l.game_key) for l in legs if getattr(l, "game_key", None)}))
    minutes_out, timing_known, event_date, starts = _extract_timing(legs, now)

    raw_tc = getattr(rfq, "target_cost_dollars", None)
    tc_val = float(raw_tc) if (raw_tc is not None and isinstance(raw_tc, (int, float)) and math.isfinite(float(raw_tc))) else None

    def abstain(reason: str, **kw) -> S2Decision:
        return S2Decision(
            action=S2_ABSTAIN,
            reason=reason,
            rfq_id=rfq.rfq_id,
            component_games=games,
            minutes_out=minutes_out,
            timing_known=timing_known,
            event_date=kw.pop("event_date", event_date),
            target_cost_dollars=kw.pop("target_cost_dollars", tc_val),
            **kw,
        )

    # 1. Parse shape
    shape, t_or_c, excl_flag, shape_err = _parse_shape(rfq, c)
    if shape_err is not None:
        return abstain(
            shape_err,
            shape=shape,
            target_cost_excludes_fees=excl_flag,
            resolved_quantity=float(t_or_c) if (shape == "resolved" and t_or_c is not None) else None,
        )

    # 2. Structural leg + window + slate-day + staleness + book-count gates
    if len(legs) < c.min_legs or (c.max_legs is not None and len(legs) > c.max_legs):
        return abstain(S2_LEG_COUNT, shape=shape, target_cost_excludes_fees=excl_flag)
    if any(l.sport != c.sport for l in legs):
        return abstain(S2_NOT_NBA, shape=shape, target_cost_excludes_fees=excl_flag)
    if len(games) != len(legs):
        return abstain(S2_SAME_GAME, shape=shape, target_cost_excludes_fees=excl_flag)
    if any(l.side not in ("yes", "no") for l in legs):
        return abstain(S2_BAD_LEG_INPUT, shape=shape, target_cost_excludes_fees=excl_flag)
    if any(not math.isfinite(float(l.p_cons_yes)) or not (0.0 < float(l.p_cons_yes) < 1.0) for l in legs):
        return abstain(S2_BAD_LEG_INPUT, shape=shape, target_cost_excludes_fees=excl_flag)

    if not timing_known or minutes_out is None:
        return abstain(S2_TIMING_UNKNOWN, shape=shape, target_cost_excludes_fees=excl_flag)
    if any(l.game_status != "pregame" for l in legs):
        return abstain(S2_TIMING, shape=shape, target_cost_excludes_fees=excl_flag)
    if minutes_out < c.window_min_minutes - 1e-9 or minutes_out > c.window_max_minutes + 1e-9:
        return abstain(S2_TIMING, shape=shape, target_cost_excludes_fees=excl_flag)

    slate_dates = {datetime.fromtimestamp(s, cand.ET).date().isoformat() for s in starts}
    if len(slate_dates) != 1 or (max(starts) - min(starts)) > c.max_start_span_hours * 3600.0 + 1e-9:
        return abstain(S2_SLATE, shape=shape, target_cost_excludes_fees=excl_flag)
    assert event_date is not None

    # Staleness: both bounds (reject future timestamps and inputs > max_leg_staleness_s).
    # Model-implied legs have no external observation to age; skip under the named rule.
    # Any other leg with source_ts None fails closed (S2_STALE_INPUT).
    for l in legs:
        if l.source_ts is None:
            if leg_freshness_rule(l) == FRESHNESS_RULE_MODEL_IMPLIED:
                continue
            return abstain(S2_STALE_INPUT, shape=shape, target_cost_excludes_fees=excl_flag)
        age = float(now) - float(l.source_ts)
        if not math.isfinite(age) or age < 0.0 or age > c.max_leg_staleness_s + 1e-9:
            return abstain(S2_STALE_INPUT, shape=shape, target_cost_excludes_fees=excl_flag)

    # Book count gate (>= min_books_per_leg = 3; constructed legs exempt per ruling Q2);
    # fail closed on any missing/None/bool count.
    if isinstance(book_counts, dict):
        for l in legs:
            if l.ticker not in book_counts:
                return abstain(S2_BOOK_COUNT, shape=shape, target_cost_excludes_fees=excl_flag)
            if not _book_count_ok(l, book_counts.get(l.ticker), c):
                return abstain(S2_BOOK_COUNT, shape=shape, target_cost_excludes_fees=excl_flag)
    elif book_counts is not None:
        bc_list = list(book_counts)
        if len(bc_list) != len(legs) or any(
            not _book_count_ok(l, nb, c) for l, nb in zip(legs, bc_list)
        ):
            return abstain(S2_BOOK_COUNT, shape=shape, target_cost_excludes_fees=excl_flag)
    else:
        for l in legs:
            if not _book_count_ok(l, getattr(l, "n_books", None), c):
                return abstain(S2_BOOK_COUNT, shape=shape, target_cost_excludes_fees=excl_flag)

    # 3. Raw consensus NO fair and band classification on raw fair (primary ONLY)
    fair_no = cand.consensus_no_fair(legs)
    band = fair_band_s2(fair_no, c)
    if band is None:
        base_price = cand.nearest_tick_ties_down(fair_no, c.tick)
        return abstain(
            S2_OUT_OF_BAND,
            shape=shape,
            target_cost_excludes_fees=excl_flag,
            band=None,
            fair_no=fair_no,
            reserve=0.0,
            quote_price=base_price,
            tick_delta=round(base_price - fair_no, 4),
        )

    # 4. Thin-edge margin-floor pricing on raw NO fair using verified 0.035 maker fee.
    # Largest tick multiple <= fair_no - MARGIN_FLOOR - verified_fee_per_unit(price).
    price = round(
        math.floor((fair_no - MARGIN_FLOOR - verified_fee_per_unit(fair_no)) / c.tick + 1e-9)
        * c.tick,
        4,
    )
    # In case fee decreases as price decreases (price < 0.5), step up if a higher tick clears the floor.
    while price + c.tick < 1.0 - 1e-9:
        cand_up = round(price + c.tick, 4)
        if fair_no - cand_up - verified_fee_per_unit(cand_up) >= MARGIN_FLOOR - 1e-12:
            price = cand_up
        else:
            break
    while price >= c.tick - 1e-9 and (
        fair_no - price - verified_fee_per_unit(price) < MARGIN_FLOOR - 1e-12
    ):
        price = round(price - c.tick, 4)

    if price < c.tick - 1e-9 or price >= 1.0 - 1e-9:
        return abstain(
            S2_MARGIN_FLOOR,
            shape=shape,
            target_cost_excludes_fees=excl_flag,
            band=band,
            fair_no=fair_no,
            reserve=None,
            quote_price=None,
            tick_delta=None,
        )

    reserve = fair_no - price
    margin_after_fee = fair_no - price - verified_fee_per_unit(price)
    tick_delta = round(price - fair_no, 4)

    # 5. Inherited fee + winning-payoff entry tests and S2 per-quote worst-case check
    assert t_or_c is not None and shape is not None
    c_bound = bound_contracts(float(t_or_c), price, excludes_fees=(excl_flag == 1)) if shape == "target_cost" else int(round(float(t_or_c)))
    wc = worst_case(c_bound, price, cfg=c)
    cand_cfg = s2_candidate_config(c)
    fee_ok, _fee_why = cand.fee_bound_ok(c_bound, price, cand_cfg)
    if not fee_ok:
        return abstain(
            S2_FEE_BOUND,
            shape=shape,
            target_cost_excludes_fees=excl_flag,
            band=band,
            fair_no=fair_no,
            reserve=reserve,
            quote_price=price,
            tick_delta=tick_delta,
            c_bound=c_bound,
            worst_case=wc,
            resolved_quantity=float(c_bound) if shape == "resolved" else None,
        )

    pq_ok, c_bound, wc = pre_quote_check(shape, t_or_c, price, cfg=c, excludes_fees=(excl_flag == 1))
    if not pq_ok:
        return abstain(
            S2_PER_QUOTE_CAP,
            shape=shape,
            target_cost_excludes_fees=excl_flag,
            band=band,
            fair_no=fair_no,
            reserve=reserve,
            quote_price=price,
            tick_delta=tick_delta,
            c_bound=c_bound,
            worst_case=wc,
            resolved_quantity=float(c_bound) if shape == "resolved" else None,
        )

    # 5b. Inherited component-bridge rule (via frozen ComponentIndex when provided)
    if components is not None:
        comp_id, bridge = components.classify(games)
        if bridge:
            return abstain(
                S2_COMPONENT_BRIDGE,
                shape=shape,
                target_cost_excludes_fees=excl_flag,
                band=band,
                fair_no=fair_no,
                reserve=reserve,
                quote_price=price,
                tick_delta=tick_delta,
                c_bound=c_bound,
                worst_case=wc,
                resolved_quantity=float(c_bound) if shape == "resolved" else None,
            )
    else:
        comp_id = cand.component_id_for(games)

    # 6. Caps ledger check (when ledger provided)
    if ledger is not None:
        ok, rej_reason, _, _ = ledger.check(
            shape=shape,
            T_or_C=t_or_c,
            price=price,
            games=games,
            event_date=event_date,
            now=now,
            excludes_fees=(excl_flag == 1),
        )
        if not ok:
            return abstain(
                rej_reason,
                shape=shape,
                target_cost_excludes_fees=excl_flag,
                band=band,
                fair_no=fair_no,
                reserve=reserve,
                quote_price=price,
                tick_delta=tick_delta,
                c_bound=c_bound,
                worst_case=wc,
                resolved_quantity=float(c_bound) if shape == "resolved" else None,
            )

    return S2Decision(
        action=S2_QUOTE,
        reason=S2_QUOTE,
        rfq_id=rfq.rfq_id,
        shape=shape,
        target_cost_dollars=tc_val,
        target_cost_excludes_fees=excl_flag,
        band=band,
        arm="live",
        fair_no=fair_no,
        reserve=reserve,
        quote_price=price,
        tick_delta=tick_delta,
        c_bound=c_bound,
        worst_case=wc,
        component_games=games,
        component_id=comp_id,
        event_date=event_date,
        resolved_quantity=float(c_bound) if shape == "resolved" else None,
        minutes_out=minutes_out,
        timing_known=timing_known,
        margin_demanded=MARGIN_FLOOR,
        margin_after_fee=margin_after_fee,
    )
