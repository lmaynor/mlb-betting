"""
mak02-participation/candidate.py -- the frozen candidate `mak02_nearfair_participation_v1`.

Implements the configuration in Astra's Dec 22, 2026 participation ruling
(~/workspace/beezy/astra-rulings/ASTRA-20261222-rfq-participation.md) exactly:

  * NBA only; every leg in a different game (same-game hard-rejected, including pairs).
  * Leg count 2 through the venue maximum (no lane-imposed cap); 2-leg is an exploratory stratum.
  * Primary band NO 60.3-90c; secondary band >90c through 97c (capped: <=20% of delivered
    responses, <=$4 concurrent exposure, $10 secondary L+E sub-envelope inside the $60).
  * Verified pregame, 10-60 minutes before the earliest start; all games on the same NBA
    event slate (same ET calendar date), scheduled starts spanning <= 6 hours.
  * Pricing: quote NO at the UNADJUSTED consensus fair, p_NO = 1 - prod(p_leg,YES) with the
    leg slope frozen at 1 (raw consensus leg probabilities, side-adjusted), rounded to the
    nearest legal tick with ties down. NO fee deduction, NO modeled-profit deduction, NO
    calibration / timing / selection reserve in the bid. Fees are reserved in cash and
    deducted from results (see risk.py / settlement.py).
  * Quantity: one whole contract per response, one response per unique RFQ. A response is
    eligible only when the RFQ's FULL resolved quantity is exactly one contract under the
    documented request-size rule (contracts_fp when present; a target_cost-only RFQ does
    NOT resolve a quantity and is never reinterpreted to invent one). The venue permitting
    an enforceable one-contract response to a larger RFQ is NOT documented in this build,
    so that branch is closed (config flag False).
  * Fee bound (entry condition): fee exposure <= 2c per executed contract, and
    a(1-q) - F_max(a,q) >= 0.02a for every permitted positive executed quantity a.
    F_max is the repo's conservative fee stand-in: the general taker schedule
    0.07 * a * q * (1-q), ceiling to the centicent (mlb/execution/kalshi/fees.py taker_fee
    at multiplier 1.0), reimplemented here so this lane stays stdlib-only and syncable.
  * Comparator split: eligible selected decisions are assigned by a frozen hash to the
    live arm (80%) or the recorded-without-offer control arm (20%); the identical
    candidate price is recorded for both arms.
  * Deterministic component rule: a basket must lie wholly inside an established game
    component or be wholly disjoint from every established component. Bridging baskets
    are recorded abstentions (they would merge two components).

This module is pure and offline: no network, no clock reads except through arguments.
It produces decisions; it cannot send anything. The send path lives in engine.py behind
a disabled-by-default transport.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CANDIDATE_ID = "mak02_nearfair_participation_v1"

# ---- decision / abstention reason codes -------------------------------------------------
QUOTE = "QUOTE"
ABSTAIN = "ABSTAIN"

R_KILLED = "STOP_KILLED"                       # kill switch tripped (checked by the engine, listed for completeness)
R_NOT_NBA = "ABSTAIN_NOT_NBA"                  # any leg not NBA (NFL and everything else is out)
R_SAME_GAME = "ABSTAIN_SAME_GAME"              # two legs share a game_key
R_LEG_COUNT = "ABSTAIN_LEG_COUNT"              # fewer than 2 legs
R_DUPLICATE_RFQ = "ABSTAIN_DUPLICATE_RFQ"      # one response per unique RFQ (engine/journal enforces; listed here)
R_QUANTITY = "ABSTAIN_QUANTITY_NOT_ONE"       # full resolved quantity is not exactly one contract
R_QUANTITY_UNKNOWN = "ABSTAIN_QUANTITY_UNKNOWN"  # no contracts_fp: target_cost is never reinterpreted
R_BAND = "ABSTAIN_OUT_OF_BAND"               # quote price outside primary and secondary bands
R_TIMING = "ABSTAIN_TIMING"                  # earliest start not 10-60 min out, or status not verified pregame
R_SLATE = "ABSTAIN_SLATE_SPAN"               # starts span > 6h or legs sit on different ET slate dates
R_FRESHNESS = "ABSTAIN_STALE_INPUT"          # a leg input is older than the 2 s freshness bound at decision time
R_FEE_BOUND = "ABSTAIN_FEE_BOUND"            # fee exposure / winning-payoff test failed
R_PER_QUOTE_LOSS = "ABSTAIN_PER_QUOTE_LOSS"  # q + F_max(1,q) would exceed the $1 per-quote max loss
R_COMPONENT_BRIDGE = "ABSTAIN_COMPONENT_BRIDGE"  # basket bridges two established components
R_COMPONENT_CAP = "ABSTAIN_COMPONENT_EXEC_CAP"   # component already holds the max primary executions
R_DATE_CAP = "ABSTAIN_DATE_EXEC_CAP"             # event date already holds the max primary executions
R_CONTROL_ARM = "RECORDED_CONTROL_ARM"           # eligible, assigned by frozen hash to the 20% no-offer arm

ET = ZoneInfo("America/New_York")


# ---- configuration ----------------------------------------------------------------------
@dataclass(frozen=True)
class CandidateConfig:
    candidate_id: str = CANDIDATE_ID
    sport: str = "nba"
    min_legs: int = 2
    max_legs: int | None = None                # venue maximum; no lane-imposed cap (ruling section 1)
    tick: float = 0.01
    primary_band: tuple = (0.603, 0.90)        # NO price, dollars; lower bound rounds inward to a legal tick
    secondary_band: tuple = (0.90, 0.97)       # (lower exclusive, upper inclusive]
    timing_min_minutes: float = 10.0           # earliest start at least this far after decision time
    timing_max_minutes: float = 60.0           # ... and at most this far
    max_start_span_hours: float = 6.0
    quote_lifetime_sec: float = 10.0
    max_leg_input_age_sec: float = 2.0         # every leg input <= 2 s old at transmission (source timestamp)
    snapshot_to_transmission_max_ms: float = 250.0
    ack_pause_after_ms: float = 500.0          # an ack unresolved after 500 ms pauses new sends
    cancel_fair_fall: float = 0.005            # cancel when consensus NO fair falls 0.5c from submission value
    # quantity discipline
    venue_one_contract_response_documented: bool = False
    allowed_resolved_quantities: tuple = (1.0,)
    # fee bound (entry condition, ruling section 1)
    fee_rate: float = 0.07                     # general schedule, multiplier 1.0 (conservative stand-in)
    max_fee_per_contract: float = 0.02         # fee exposure <= 2c per executed contract
    min_winning_payoff_margin: float = 0.02    # a(1-q) - F_max(a,q) >= 0.02a
    # comparator split
    live_arm_fraction: float = 0.80
    split_salt: str = "mak02_nearfair_participation_v1:split:v1"
    # delivery caps (ruling section 2)
    max_primary_responses: int = 6000
    max_secondary_responses: int = 1500
    max_secondary_executions: int = 100
    max_primary_exec_per_component: int = 10
    max_primary_exec_per_date: int = 20
    participation_failure_responses: int = 200  # valid primary responses with zero executions -> stop
    # secondary-band caps
    secondary_max_response_share: float = 0.20
    secondary_max_concurrent_exposure: float = 4.0

    def as_dict(self) -> dict:
        d = {}
        for k, v in self.__dict__.items():
            d[k] = list(v) if isinstance(v, tuple) else v
        return d


# ---- fees -------------------------------------------------------------------------------
def _ceil_centicent(dollars: float) -> float:
    """Ceiling to the nearest $0.0001, guarded against float noise. Mirrors
    mlb/execution/kalshi/fees.py:_ceil_centicent so the two schedules agree to the centicent."""
    centicents = math.ceil(dollars / 0.0001 - 1e-9)
    return round(centicents * 0.0001, 4) + 0.0


def fee_max(contracts: float, price: float, cfg: CandidateConfig) -> float:
    """F_max(a, q): the conservative fee bound in dollars for `contracts` executed at `price`.

    The general taker schedule at multiplier 1.0, ceiling-rounded to the centicent -- the same
    stand-in the repo pricer uses because the RFQ quote-creator fee schedule is undocumented."""
    if contracts <= 0 or price <= 0.0 or price >= 1.0:
        return 0.0
    return _ceil_centicent(cfg.fee_rate * contracts * price * (1.0 - price))


def fee_bound_ok(contracts: float, price: float, cfg: CandidateConfig) -> tuple[bool, str]:
    """The ruling's entry fee test for one permitted executed quantity:
    fee per contract <= 2c AND a(1-q) - F_max(a,q) >= 0.02a (the winning-payoff test)."""
    f = fee_max(contracts, price, cfg)
    if f > cfg.max_fee_per_contract * contracts + 1e-9:
        return False, f"fee {f:.4f} exceeds {cfg.max_fee_per_contract:.2f}/contract at a={contracts} q={price}"
    if contracts * (1.0 - price) - f < cfg.min_winning_payoff_margin * contracts - 1e-9:
        return False, (f"winning payoff {contracts * (1.0 - price) - f:.4f} below "
                       f"{cfg.min_winning_payoff_margin:.2f}/contract at a={contracts} q={price}")
    return True, ""


def split_fee_stress_ok(price: float, cfg: CandidateConfig, splits: int = 100) -> bool:
    """The ruling's failure mode, checked explicitly: if one contract could execute as `splits`
    separately penny-rounded fills, each fill's fee rounds up to a full cent and the 2c/contract
    bound collapses. Returns False in that world -- such execution semantics FAIL this candidate;
    the replacement is documented fee/quantity control, not a lower bid. Under this build's
    indivisible-one-contract semantics the governing test is fee_bound_ok(1, q)."""
    per_fill = _ceil_centicent(cfg.fee_rate * (1.0 / splits) * price * (1.0 - price))
    penny_rounded = math.ceil(per_fill / 0.01 - 1e-9) * 0.01
    return penny_rounded * splits <= cfg.max_fee_per_contract + 1e-9


# ---- inputs -----------------------------------------------------------------------------
@dataclass(frozen=True)
class LegInput:
    """One basket leg as the candidate consumes it. p_cons_yes is the leg's raw consensus
    P(YES) (leave-Kalshi-out, de-vigged -- the feed's consensus field, NOT a model blend);
    the leg's contribution to the joint uses its selected side. source_ts is the leg input's
    own source timestamp (freshness is judged on it, never on receipt time)."""
    ticker: str
    side: str                       # 'yes' | 'no' -- the side the RFQ selected for this leg
    sport: str                      # 'nba' | 'nfl' | ... (lowercased)
    game_key: str                   # '{sport}:{date}:{AWAY}@{HOME}'
    p_cons_yes: float
    source_ts: float                # epoch seconds, the input's source timestamp
    game_start_ts: float            # epoch seconds, scheduled start
    game_status: str = "pregame"    # verified status; anything but 'pregame' disqualifies
    player_norm: str | None = None
    event_ticker: str | None = None


@dataclass(frozen=True)
class RFQInput:
    rfq_id: str
    market_ticker: str
    legs: tuple                     # tuple[LegInput, ...]
    contracts: float | None = None          # contracts_fp when the venue supplies it
    target_cost_dollars: float | None = None


@dataclass(frozen=True)
class Decision:
    action: str                     # QUOTE | ABSTAIN
    reason: str                     # 'QUOTE' when action == QUOTE, else an R_* / arm code
    rfq_id: str
    band: str | None = None         # 'primary' | 'secondary' when priced
    arm: str | None = None          # 'live' | 'control' for eligible decisions
    fair_no: float | None = None
    quote_price: float | None = None        # dollars, on the legal tick
    tick_delta: float | None = None         # quote_price - fair_no (rounding contribution, logged per ruling)
    component_games: tuple = ()             # sorted game_keys of the basket
    component_id: str | None = None         # established component, or the deterministic id a disjoint basket will establish
    event_date: str | None = None           # ET slate date of the earliest start
    resolved_quantity: float | None = None


# ---- pricing ----------------------------------------------------------------------------
def nearest_tick_ties_down(price: float, tick: float = 0.01) -> float:
    """Nearest legal tick; an exact half-tick rounds DOWN (the ruling's tie rule)."""
    units = price / tick
    q = math.ceil(units - 0.5 - 1e-9) * tick
    return round(q, 4)


def consensus_no_fair(legs) -> float:
    """p_NO = 1 - prod(p_leg,YES), leg slope frozen at 1: each leg contributes its raw
    consensus probability of winning on its selected side (p_cons_yes for a YES leg,
    1 - p_cons_yes for a NO leg). No blend, no pad, no reserve."""
    joint = 1.0
    for leg in legs:
        p_leg = leg.p_cons_yes if leg.side == "yes" else 1.0 - leg.p_cons_yes
        joint *= p_leg
    return 1.0 - joint


def resolve_quantity(rfq: RFQInput, cfg: CandidateConfig) -> tuple[float | None, str]:
    """The documented request-size rule, and nothing else:
      * contracts_fp present -> that is the full resolved quantity.
      * target_cost only -> the quantity does NOT resolve (it depends on the accepted
        price, which is ours to set; deriving it from our own bid would reinterpret
        target_cost to invent authority). Returns (None, R_QUANTITY_UNKNOWN).
    A one-contract response to a larger RFQ is allowed only when the venue documents an
    enforceable indivisible one-contract response; this build does not have that
    documentation (config flag False), so larger RFQs abstain."""
    if rfq.contracts is not None:
        q = float(rfq.contracts)
        if q in cfg.allowed_resolved_quantities:
            return q, ""
        if cfg.venue_one_contract_response_documented:
            return 1.0, ""
        return q, R_QUANTITY
    return None, R_QUANTITY_UNKNOWN


def split_arm(rfq_id: str, cfg: CandidateConfig) -> str:
    """Frozen-hash comparator assignment: 80% live / 20% recorded-without-offer."""
    h = hashlib.sha256(f"{cfg.split_salt}:{rfq_id}".encode("utf-8")).digest()
    frac = int.from_bytes(h[:8], "big") / float(1 << 64)
    return "live" if frac < cfg.live_arm_fraction else "control"


def band_for_price(price: float, cfg: CandidateConfig) -> str | None:
    """Band by quote price on the legal tick. The primary lower bound (60.3c) rounds
    inward to the smallest legal tick >= the bound (61c at a 1c tick)."""
    lo = math.ceil(cfg.primary_band[0] / cfg.tick - 1e-9) * cfg.tick
    if lo - 1e-9 <= price <= cfg.primary_band[1] + 1e-9:
        return "primary"
    if cfg.secondary_band[0] + 1e-9 < price <= cfg.secondary_band[1] + 1e-9:
        return "secondary"
    return None


# ---- eligibility + decision ---------------------------------------------------------------
def decide(rfq: RFQInput, now: float, cfg: CandidateConfig,
           components: "ComponentIndex", delivery: "DeliveryState") -> Decision:
    """Full candidate decision for one RFQ. `components` is the established-component index
    (see ComponentIndex); `delivery` carries the campaign delivery counters the caps read.
    Pure: recording the decision and any component registration is the caller's job."""
    legs = list(rfq.legs)
    games = tuple(sorted({l.game_key for l in legs}))

    def abstain(reason, **kw):
        return Decision(ABSTAIN, reason, rfq.rfq_id, component_games=games, **kw)

    if len(legs) < cfg.min_legs or (cfg.max_legs is not None and len(legs) > cfg.max_legs):
        return abstain(R_LEG_COUNT)
    if any(l.sport != cfg.sport for l in legs):
        return abstain(R_NOT_NBA)
    if len(games) != len(legs):
        return abstain(R_SAME_GAME)
    if any(l.side not in ("yes", "no") for l in legs):
        return abstain(R_LEG_COUNT)
    if any(not (0.0 < l.p_cons_yes < 1.0) for l in legs):
        return abstain(R_FRESHNESS)

    # Timing: verified pregame; earliest start 10-60 min out; same ET slate date; span <= 6h.
    if any(l.game_status != "pregame" for l in legs):
        return abstain(R_TIMING)
    starts = [l.game_start_ts for l in legs]
    earliest, latest = min(starts), max(starts)
    minutes_out = (earliest - now) / 60.0
    if minutes_out < cfg.timing_min_minutes - 1e-9 or minutes_out > cfg.timing_max_minutes + 1e-9:
        return abstain(R_TIMING)
    slate_dates = {datetime.fromtimestamp(s, ET).date().isoformat() for s in starts}
    if len(slate_dates) != 1 or (latest - earliest) > cfg.max_start_span_hours * 3600.0 + 1e-9:
        return abstain(R_SLATE)
    event_date = next(iter(slate_dates))

    # Freshness at decision time (the engine re-checks at transmission: inputs must be
    # <= 2 s old there too, and snapshot-to-transmission <= 250 ms). Two-sided since
    # the Dec 26, 2026 gate-integrity audit (decision item 7; Luc authorized the fix
    # Dec 26, 20:31 CT): the pre-fix check was one-sided, so a future source_ts
    # yielded a negative age and passed -- a leg "from the future" was treated as
    # fresh. S2's staleness checks are two-sided in all three of its places; this
    # now matches: age must satisfy 0 <= age <= max_leg_input_age_sec.
    if any(
        now - l.source_ts > cfg.max_leg_input_age_sec + 1e-9
        or l.source_ts - now > 1e-9
        for l in legs
    ):
        return abstain(R_FRESHNESS)

    # Quantity discipline.
    qty, qbad = resolve_quantity(rfq, cfg)
    if qbad:
        return abstain(qbad, resolved_quantity=qty)
    assert qty is not None

    # Pricing: unadjusted consensus fair, nearest tick, ties down. No deductions.
    fair_no = consensus_no_fair(legs)
    price = nearest_tick_ties_down(fair_no, cfg.tick)
    band = band_for_price(price, cfg)
    base = dict(band=band, fair_no=fair_no, quote_price=price,
                tick_delta=round(price - fair_no, 4), event_date=event_date,
                resolved_quantity=qty)
    if band is None:
        return abstain(R_BAND, **base)

    # Fee bound + per-quote max-loss entry conditions (the $1 cap itself lives in risk.py;
    # the price-side half is checked here so an impossible quote never reaches the gate).
    ok, why = fee_bound_ok(qty, price, cfg)
    if not ok:
        return abstain(R_FEE_BOUND, **base)
    if price * qty + fee_max(qty, price, cfg) > 1.00 + 1e-9:
        return abstain(R_PER_QUOTE_LOSS, **base)

    # Component rule: wholly inside one established component, or wholly disjoint.
    comp_id, bridge = components.classify(games)
    if bridge:
        return abstain(R_COMPONENT_BRIDGE, **base)
    base["component_id"] = comp_id

    # Delivery caps that gate eligibility (execution-count caps read the journal's counts
    # through DeliveryState; response caps are enforced again atomically by the engine).
    if band == "primary":
        if comp_id is not None and delivery.component_primary_execs.get(comp_id, 0) >= cfg.max_primary_exec_per_component:
            return abstain(R_COMPONENT_CAP, **base)
        if delivery.date_primary_execs.get(event_date, 0) >= cfg.max_primary_exec_per_date:
            return abstain(R_DATE_CAP, **base)

    arm = split_arm(rfq.rfq_id, cfg)
    if arm == "control":
        return Decision(ABSTAIN, R_CONTROL_ARM, rfq.rfq_id, arm="control",
                        component_games=games, **base)
    return Decision(QUOTE, QUOTE, rfq.rfq_id, arm="live", component_games=games, **base)


# ---- components ---------------------------------------------------------------------------
def component_id_for(games) -> str:
    """Deterministic component id for a game set: the component IS the exact game set of
    the selected basket that established it (components never merge or grow, below)."""
    return "comp:" + hashlib.sha256("|".join(sorted(games)).encode("utf-8")).hexdigest()[:16]


class ComponentIndex:
    """Established game components, under the ruling's deterministic rule: a basket must
    lie WHOLLY INSIDE an established component or be WHOLLY DISJOINT from every one of
    them; anything else is a bridging abstention. Components are established by selected
    (live-arm) baskets and are exactly that basket's game set: a later basket whose games
    are a subset of an established component is inside it; a basket that partially
    overlaps a component (shares some games, adds others, or spans two components)
    bridges and abstains, so components never merge and one slate cannot masquerade as
    many independent observations."""

    def __init__(self, components: dict | None = None):
        # component_id -> frozenset(game_keys)
        self._components: dict[str, frozenset] = dict(components or {})

    def as_dict(self) -> dict:
        return {cid: sorted(games) for cid, games in self._components.items()}

    @classmethod
    def from_dict(cls, d: dict) -> "ComponentIndex":
        return cls({cid: frozenset(games) for cid, games in (d or {}).items()})

    def classify(self, games) -> tuple[str | None, bool]:
        """-> (component_id, bridges). For a disjoint basket the returned id is the
        deterministic id its game set WILL carry if selected; for an inside basket it is
        the established component's id."""
        g = frozenset(games)
        touched = [cid for cid, cg in self._components.items() if g & cg]
        if not touched:
            return component_id_for(g), False
        if len(touched) == 1 and g <= self._components[touched[0]]:
            return touched[0], False
        return None, True

    def register(self, component_id: str, games) -> None:
        """Establish a component from a selected basket. Inside baskets change nothing;
        disjoint baskets create a component of exactly their game set."""
        g = frozenset(games)
        if component_id in self._components:
            assert g <= self._components[component_id], "inside basket must be a subset"
            return
        assert component_id == component_id_for(g), "disjoint component id must be its game-set id"
        self._components[component_id] = g


@dataclass
class DeliveryState:
    """Campaign delivery counters the eligibility caps read (the journal is the source
    of truth; the engine rebuilds this from it)."""
    component_primary_execs: dict = field(default_factory=dict)   # component_id -> primary executions (+possible)
    date_primary_execs: dict = field(default_factory=dict)        # event_date -> primary executions (+possible)
