"""Candidate configuration fixtures: pricing, eligibility, bands, quantity, fees,
component rule, comparator split. All offline, all deterministic."""
from datetime import datetime
from zoneinfo import ZoneInfo

import candidate as cand
from candidate import (
    CandidateConfig, ComponentIndex, DeliveryState, LegInput, RFQInput,
    ABSTAIN, QUOTE,
)

ET = ZoneInfo("America/New_York")
CFG = CandidateConfig()
NOW = datetime(2026, 12, 24, 19, 0, tzinfo=ET).timestamp()   # Dec 24, 2026 19:00 ET
START = NOW + 30 * 60                                          # earliest start: 30 min out


def leg(ticker="KXNBAGAME-AAA", side="yes", sport="nba", game="g1", p=0.5,
        source_ts=NOW - 0.5, start=START, status="pregame", player=None):
    gk = {"g1": "nba:2026-12-24:AAA@BBB", "g2": "nba:2026-12-24:CCC@DDD",
          "g3": "nba:2026-12-24:EEE@FFF", "g4": "nba:2026-12-24:GGG@HHH"}[game]
    return LegInput(ticker=ticker, side=side, sport=sport, game_key=gk, p_cons_yes=p,
                    source_ts=source_ts, game_start_ts=start, game_status=status,
                    player_norm=player)


def rfq(rid="r1", legs=None, contracts=1.0, target=None):
    if legs is None:
        legs = (leg("T1", game="g1"), leg("T2", game="g2"))
    return RFQInput(rfq_id=rid, market_ticker="MVE-TEST", legs=tuple(legs),
                    contracts=contracts, target_cost_dollars=target)


def decide(r, now=NOW, index=None, delivery=None):
    return cand.decide(r, now, CFG, index or ComponentIndex(), delivery or DeliveryState())


# ---- pricing ----------------------------------------------------------------------------
def test_pricing_is_unadjusted_consensus_product():
    d = decide(rfq())                                    # 0.5 * 0.5 -> joint YES 0.25
    assert d.fair_no == 0.75 and d.quote_price == 0.75   # no fee/reserve deduction of any kind
    assert d.band == "primary"


def test_pricing_side_adjusts_no_legs():
    legs = (leg("T1", game="g1", side="yes", p=0.6),
            leg("T2", game="g2", side="no", p=0.7))      # NO leg contributes 1 - 0.7 = 0.3
    d = decide(rfq(legs=legs))
    assert abs(d.fair_no - (1 - 0.6 * 0.3)) < 1e-12
    assert d.quote_price == 0.82


def test_nearest_tick_ties_down():
    assert cand.nearest_tick_ties_down(0.745) == 0.74    # exact half-tick rounds DOWN
    assert cand.nearest_tick_ties_down(0.746) == 0.75
    assert cand.nearest_tick_ties_down(0.744) == 0.74
    assert cand.nearest_tick_ties_down(0.75) == 0.75


# ---- eligibility --------------------------------------------------------------------------
def test_same_game_hard_rejected():
    legs = (leg("T1", game="g1"), leg("T2", game="g1"))
    assert decide(rfq(legs=legs)).reason == cand.R_SAME_GAME


def test_non_nba_rejected():
    legs = (leg("T1", game="g1", sport="nfl"), leg("T2", game="g2"))
    assert decide(rfq(legs=legs)).reason == cand.R_NOT_NBA
    legs = (leg("T1", game="g1", sport="nhl"), leg("T2", game="g2"))
    assert decide(rfq(legs=legs)).reason == cand.R_NOT_NBA


def test_leg_count_floor():
    assert decide(rfq(legs=(leg("T1", game="g1"),))).reason == cand.R_LEG_COUNT


def test_timing_window():
    early = (leg("T1", game="g1", start=NOW + 5 * 60), leg("T2", game="g2", start=NOW + 5 * 60))
    assert decide(rfq(legs=early)).reason == cand.R_TIMING
    late = (leg("T1", game="g1", start=NOW + 61 * 60), leg("T2", game="g2", start=NOW + 61 * 60))
    assert decide(rfq(legs=late)).reason == cand.R_TIMING
    live = (leg("T1", game="g1", status="in_progress"), leg("T2", game="g2"))
    assert decide(rfq(legs=live)).reason == cand.R_TIMING


def test_slate_span_and_date():
    span = (leg("T1", game="g1", start=START), leg("T2", game="g2", start=START + 7 * 3600))
    assert decide(rfq(legs=span)).reason == cand.R_SLATE
    # 5h span but crossing the ET midnight: different slate dates.
    s1 = datetime(2026, 12, 24, 20, 0, tzinfo=ET).timestamp()
    s2 = datetime(2026, 12, 25, 1, 0, tzinfo=ET).timestamp()
    now = datetime(2026, 12, 24, 19, 30, tzinfo=ET).timestamp()
    legs = (leg("T1", game="g1", start=s1, source_ts=now), leg("T2", game="g2", start=s2, source_ts=now))
    assert decide(rfq(legs=legs), now=now).reason == cand.R_SLATE


def test_stale_input_rejected():
    legs = (leg("T1", game="g1", source_ts=NOW - 3.0), leg("T2", game="g2"))
    assert decide(rfq(legs=legs)).reason == cand.R_FRESHNESS


def test_future_input_rejected():
    """Gate-integrity audit decision item 7 (Dec 26, 2026): the freshness
    check was one-sided -- a future source_ts yields a negative age and
    passed as fresh. A leg timestamped in the future must abstain
    R_FRESHNESS, matching S2's two-sided checks."""
    legs = (leg("T1", game="g1", source_ts=NOW + 30.0), leg("T2", game="g2"))
    assert decide(rfq(legs=legs)).reason == cand.R_FRESHNESS


# ---- bands ----------------------------------------------------------------------------------
def _two_leg_for_no_fair(joint_yes):
    """Two YES legs whose product is (approximately) the wanted joint YES probability."""
    import math
    p = math.sqrt(joint_yes)
    return (leg("T1", game="g1", p=p), leg("T2", game="g2", p=p))


def test_band_edges():
    assert decide(rfq(legs=_two_leg_for_no_fair(0.394))).quote_price == 0.61   # fair 0.606 -> primary floor tick
    assert decide(rfq(legs=_two_leg_for_no_fair(0.395))).reason == cand.R_BAND  # fair 0.605 -> ties down to 0.60, out
    assert decide(rfq(legs=_two_leg_for_no_fair(0.10))).band == "primary"       # fair 0.90 exactly
    assert decide(rfq(legs=_two_leg_for_no_fair(0.09))).band == "secondary"     # fair 0.91
    assert decide(rfq(legs=_two_leg_for_no_fair(0.03))).band == "secondary"     # fair 0.97 exactly
    assert decide(rfq(legs=_two_leg_for_no_fair(0.02))).reason == cand.R_BAND  # fair 0.98: no live authorization
    assert decide(rfq(legs=_two_leg_for_no_fair(0.40))).reason == cand.R_BAND  # fair 0.60: below the measured floor


# ---- quantity discipline ----------------------------------------------------------------------
def test_quantity_rules():
    assert decide(rfq(contracts=2.0)).reason == cand.R_QUANTITY
    assert decide(rfq(contracts=None, target=50.0)).reason == cand.R_QUANTITY_UNKNOWN
    assert decide(rfq(contracts=None, target=None)).reason == cand.R_QUANTITY_UNKNOWN
    assert decide(rfq(contracts=1.0)).action in (QUOTE, ABSTAIN)  # arm split decides; quantity passes
    q, why = cand.resolve_quantity(rfq(contracts=1.0), CFG)
    assert (q, why) == (1.0, "")


# ---- fee bound -----------------------------------------------------------------------------------
def test_fee_bound_and_split_stress():
    ok, _ = cand.fee_bound_ok(1.0, 0.97, CFG)
    assert ok                                            # 0.03 - 0.0021 >= 0.02, fee <= 2c
    ok, _ = cand.fee_bound_ok(1.0, 0.50, CFG)
    assert ok                                            # fee 1.75c at the schedule's worst point
    assert cand.fee_max(1.0, 0.80, CFG) == 0.0112        # the supplied formula: ~1c at 80c
    # The ruling's failure mode: 100 separately penny-rounded fills destroy the bound,
    # and the checker must SAY so (such semantics fail this candidate).
    assert cand.split_fee_stress_ok(0.75, CFG) is False


# ---- component rule --------------------------------------------------------------------------------
def test_component_rule():
    idx = ComponentIndex()
    idx.register(cand.component_id_for(["A", "B"]), ["A", "B"])
    cid, bridge = idx.classify(["A", "B"])
    assert cid == cand.component_id_for(["A", "B"]) and not bridge     # wholly inside
    cid, bridge = idx.classify(["C", "D"])
    assert cid == cand.component_id_for(["C", "D"]) and not bridge     # wholly disjoint
    _, bridge = idx.classify(["A", "C"])
    assert bridge                                                      # partial overlap bridges
    _, bridge = idx.classify(["A", "B", "C"])
    assert bridge                                                      # superset is not "wholly inside"


# ---- comparator split ----------------------------------------------------------------------------------
def test_split_is_frozen_and_both_arms_exist():
    arms = {cand.split_arm(f"rfq-{i}", CFG) for i in range(50)}
    assert arms == {"live", "control"}
    assert cand.split_arm("rfq-7", CFG) == cand.split_arm("rfq-7", CFG)


def test_control_arm_records_same_price():
    rid = next(f"ctl-{i}" for i in range(500) if cand.split_arm(f"ctl-{i}", CFG) == "control")
    d = decide(rfq(rid=rid))
    assert d.reason == cand.R_CONTROL_ARM and d.arm == "control"
    assert d.quote_price == 0.75 and d.band == "primary"   # identical candidate price, recorded without an offer
