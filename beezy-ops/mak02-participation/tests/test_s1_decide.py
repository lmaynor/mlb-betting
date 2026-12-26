"""Tests for OPS-225 S1 wide window, freshness, and early-window reserve logic."""

from __future__ import annotations

import dataclasses
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

import candidate as cand
from s1_config import s1_candidate_config
from s1_decide import S1_BAND_FAIR, apply_reserve, decide_s1, decide_with_reserve, fair_band, max_loss_at

ET = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 26, 8, 0, tzinfo=ET).timestamp()  # 08:00 ET


def _leg(
    ticker: str,
    game: str,
    *,
    p: float = 0.50,
    side: str = "yes",
    source_ts: float = NOW - 10.0,
    start_ts: float = NOW + 300 * 60,
):
    gmap = {
        "g1": "nba:2026-12-26:AAA@BBB",
        "g2": "nba:2026-12-26:CCC@DDD",
    }
    return cand.LegInput(
        ticker=ticker,
        side=side,
        sport="nba",
        game_key=gmap[game],
        p_cons_yes=p,
        source_ts=source_ts,
        game_start_ts=start_ts,
        game_status="pregame",
    )


def _rfq(rid: str = "s1-r1", legs=None) -> cand.RFQInput:
    if legs is None:
        legs = (_leg("T1", "g1"), _leg("T2", "g2"))
    return cand.RFQInput(
        rfq_id=rid,
        market_ticker="MVE-S1",
        legs=tuple(legs),
        contracts=1.0,
    )


def test_s1_window_boundaries():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()

    # 10 min -> QUOTE
    d10 = cand.decide(_rfq(legs=(_leg("T1", "g1", start_ts=NOW + 10 * 60), _leg("T2", "g2", start_ts=NOW + 10 * 60))), NOW, cfg, idx, dlv)
    assert d10.action == cand.QUOTE

    # 9.9 min -> R_TIMING
    d99 = cand.decide(_rfq(legs=(_leg("T1", "g1", start_ts=NOW + 9.9 * 60), _leg("T2", "g2", start_ts=NOW + 9.9 * 60))), NOW, cfg, idx, dlv)
    assert d99.action == cand.ABSTAIN and d99.reason == cand.R_TIMING

    # 840 min -> QUOTE
    d840 = cand.decide(_rfq(legs=(_leg("T1", "g1", start_ts=NOW + 840 * 60), _leg("T2", "g2", start_ts=NOW + 840 * 60))), NOW, cfg, idx, dlv)
    assert d840.action == cand.QUOTE

    # 841 min -> R_TIMING
    d841 = cand.decide(_rfq(legs=(_leg("T1", "g1", start_ts=NOW + 841 * 60), _leg("T2", "g2", start_ts=NOW + 841 * 60))), NOW, cfg, idx, dlv)
    assert d841.action == cand.ABSTAIN and d841.reason == cand.R_TIMING


def test_s1_span_and_slate_date():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()

    # 14h span on same ET date (08:15 ET and 22:15 ET) -> QUOTE
    t1 = NOW + 15 * 60
    t2_ok = t1 + 14 * 3600
    d_ok = cand.decide(_rfq(legs=(_leg("T1", "g1", start_ts=t1), _leg("T2", "g2", start_ts=t2_ok))), NOW, cfg, idx, dlv)
    assert d_ok.action == cand.QUOTE

    # 14h + 1m span on same ET date -> R_SLATE
    t2_bad = t1 + 14 * 3600 + 60
    d_span = cand.decide(_rfq(legs=(_leg("T1", "g1", start_ts=t1), _leg("T2", "g2", start_ts=t2_bad))), NOW, cfg, idx, dlv)
    assert d_span.action == cand.ABSTAIN and d_span.reason == cand.R_SLATE

    # Different ET dates -> R_SLATE (e.g. 23:30 ET Dec 26 and 00:30 ET Dec 27)
    now_late = datetime(2026, 12, 26, 22, 0, tzinfo=ET).timestamp()
    s1 = datetime(2026, 12, 26, 23, 30, tzinfo=ET).timestamp()
    s2 = datetime(2026, 12, 27, 0, 30, tzinfo=ET).timestamp()
    d_date = cand.decide(
        _rfq(legs=(
            _leg("T1", "g1", source_ts=now_late - 10, start_ts=s1),
            _leg("T2", "g2", source_ts=now_late - 10, start_ts=s2),
        )),
        now_late, cfg, idx, dlv,
    )
    assert d_date.action == cand.ABSTAIN and d_date.reason == cand.R_SLATE


def test_s1_freshness_600s():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()

    d_ok = cand.decide(_rfq(legs=(_leg("T1", "g1", source_ts=NOW - 599.0), _leg("T2", "g2", source_ts=NOW - 10.0))), NOW, cfg, idx, dlv)
    assert d_ok.action == cand.QUOTE

    d_stale = cand.decide(_rfq(legs=(_leg("T1", "g1", source_ts=NOW - 601.0), _leg("T2", "g2", source_ts=NOW - 10.0))), NOW, cfg, idx, dlv)
    assert d_stale.action == cand.ABSTAIN and d_stale.reason == cand.R_FRESHNESS


def test_decide_with_reserve_zones_and_band_preservation():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()

    # 300 min out, fair_no = 0.75 (1.0c zone) -> subtracted: 0.75 - 0.01 = 0.74, band = primary
    d_1c = decide_with_reserve(_rfq(legs=(_leg("T1", "g1", p=0.50), _leg("T2", "g2", p=0.50))), NOW, cfg, idx, dlv)
    assert d_1c.action == cand.QUOTE
    assert d_1c.fair_no == pytest.approx(0.75)
    assert d_1c.quote_price == pytest.approx(0.74)
    assert d_1c.band == "primary"
    assert d_1c.tick_delta == pytest.approx(-0.01)

    # 300 min out, fair_no = 0.90 (0.5c zone) -> 0.90 - 0.005 = 0.895 floored to 0.89, band = primary
    p_leg = (1.0 - 0.90) ** 0.5
    d_half = decide_with_reserve(_rfq(legs=(_leg("T1", "g1", p=p_leg), _leg("T2", "g2", p=p_leg))), NOW, cfg, idx, dlv)
    assert d_half.action == cand.QUOTE
    assert d_half.fair_no == pytest.approx(0.90)
    assert d_half.quote_price == pytest.approx(0.89)
    assert d_half.band == "primary"
    assert d_half.tick_delta == pytest.approx(-0.01)

    # 60 min out -> unchanged (0.75)
    d_60 = decide_with_reserve(
        _rfq(legs=(_leg("T1", "g1", p=0.50, start_ts=NOW + 60 * 60), _leg("T2", "g2", p=0.50, start_ts=NOW + 60 * 60))),
        NOW, cfg, idx, dlv,
    )
    assert d_60.action == cand.QUOTE
    assert d_60.quote_price == pytest.approx(0.75)


def test_apply_reserve_worked_examples_and_tick_legality():
    cfg = s1_candidate_config()
    # Worked check (F1): fair 0.8462936157, 424.26 min out, reserve 0.010 -> floor(0.8362936) = 0.83
    d_worked = cand.Decision(
        action=cand.QUOTE,
        reason=cand.QUOTE,
        rfq_id="r-worked",
        band="primary",
        arm="live",
        fair_no=0.8462936157,
        quote_price=0.85,
        tick_delta=round(0.85 - 0.8462936157, 4),
        component_games=("g1", "g2"),
        component_id="comp:1",
        event_date="2026-12-26",
        resolved_quantity=1.0,
    )
    res_w = apply_reserve(d_worked, 424.26, cfg)
    assert res_w.action == cand.QUOTE
    assert res_w.quote_price == pytest.approx(0.83)
    assert res_w.tick_delta == pytest.approx(round(0.83 - 0.8462936157, 4))

    # Half-cent tier: fair 0.86, 300 min out, reserve 0.005 -> floor(0.855) = 0.85 (legal 1c tick)
    d_half = dataclasses.replace(d_worked, fair_no=0.86, quote_price=0.86, tick_delta=0.0)
    res_h = apply_reserve(d_half, 300.0, cfg)
    assert res_h.action == cand.QUOTE
    assert res_h.quote_price == pytest.approx(0.85)
    assert res_h.tick_delta == pytest.approx(-0.01)

    # Adjusted below cfg.tick -> ABSTAIN R_PER_QUOTE_LOSS
    big_tick_cfg = dataclasses.replace(cfg, tick=0.90)
    res_low = apply_reserve(d_half, 300.0, big_tick_cfg)
    assert res_low.action == cand.ABSTAIN
    assert res_low.reason == cand.R_PER_QUOTE_LOSS

    # Adjusted above base quote_price -> ABSTAIN R_FEE_BOUND
    d_above = dataclasses.replace(d_worked, fair_no=0.86, quote_price=0.80)
    res_above = apply_reserve(d_above, 300.0, cfg)
    assert res_above.action == cand.ABSTAIN
    assert res_above.reason == cand.R_FEE_BOUND


def test_apply_reserve_recheck_fee_bound_and_per_quote_loss():
    cfg = s1_candidate_config()
    base_d = cand.Decision(
        action=cand.QUOTE,
        reason=cand.QUOTE,
        rfq_id="r-syn",
        band="secondary",
        arm="live",
        fair_no=0.91,
        quote_price=0.91,
        tick_delta=0.0,
        component_games=("g1", "g2"),
        component_id="comp:1",
        event_date="2026-12-26",
        resolved_quantity=1.0,
    )
    # Tight payoff margin fails fee_bound_ok on adjusted 0.90
    strict_cfg = dataclasses.replace(cfg, min_winning_payoff_margin=0.15)
    d_fee = apply_reserve(base_d, 300.0, strict_cfg)
    assert d_fee.action == cand.ABSTAIN
    assert d_fee.reason == cand.R_FEE_BOUND

    # Synthetic 2-contract decision passes fee_bound_ok on real cfg, then hits R_PER_QUOTE_LOSS
    high_d = dataclasses.replace(base_d, fair_no=0.75, quote_price=0.75, resolved_quantity=2.0)
    assert max_loss_at(0.74, 2.0, cfg) > 1.00
    d_loss = apply_reserve(high_d, 300.0, cfg)
    assert d_loss.action == cand.ABSTAIN
    assert d_loss.reason == cand.R_PER_QUOTE_LOSS


def test_fair_band_classification_and_future_ts_guard():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()

    assert fair_band(0.8999) == "primary"
    assert fair_band(0.90) == "primary"
    assert fair_band(0.9049) == "secondary"
    assert fair_band(0.97) == "secondary"
    assert fair_band(0.9749) is None
    assert fair_band(0.6029) is None

    # fair 0.9049 -> base price 0.90 (base band primary) -> S1 classifies secondary, then reserves 0.005 -> 0.89
    p_9049 = (1.0 - 0.9049) ** 0.5
    d_sec = decide_with_reserve(_rfq(rid="r-9049", legs=(_leg("T1", "g1", p=p_9049), _leg("T2", "g2", p=p_9049))), NOW, cfg, idx, dlv)
    assert d_sec.action == cand.QUOTE
    assert d_sec.band == "secondary"
    assert d_sec.quote_price == pytest.approx(0.89)

    # fair 0.9749 -> base price 0.97 (base band secondary) -> ABSTAIN S1_BAND_FAIR
    p_9749 = (1.0 - 0.9749) ** 0.5
    d_oob = decide_with_reserve(_rfq(rid="r-9749", legs=(_leg("T1", "g1", p=p_9749), _leg("T2", "g2", p=p_9749))), NOW, cfg, idx, dlv)
    assert d_oob.action == cand.ABSTAIN
    assert d_oob.reason == S1_BAND_FAIR
    assert d_oob.arm is None
    assert d_oob.fair_no == pytest.approx(0.9749)
    assert d_oob.quote_price == pytest.approx(0.97)

    # fair 0.8999 -> primary
    p_8999 = (1.0 - 0.8999) ** 0.5
    d_pri = decide_with_reserve(_rfq(rid="r-8999", legs=(_leg("T1", "g1", p=p_8999), _leg("T2", "g2", p=p_8999))), NOW, cfg, idx, dlv)
    assert d_pri.action == cand.QUOTE
    assert d_pri.band == "primary"

    # Future source_ts rejected with R_FRESHNESS inside decide_with_reserve
    d_fut = decide_with_reserve(
        _rfq(rid="r-fut", legs=(_leg("T1", "g1", source_ts=NOW + 1.0), _leg("T2", "g2"))),
        NOW, cfg, idx, dlv,
    )
    assert d_fut.action == cand.ABSTAIN
    assert d_fut.reason == cand.R_FRESHNESS


def _rfq_with_fair(rid: str, fair_no: float, *, minutes_out: float = 60.0) -> cand.RFQInput:
    p_leg = (1.0 - fair_no) ** 0.5
    start = NOW + minutes_out * 60.0
    return _rfq(
        rid=rid,
        legs=(
            _leg("T1", "g1", p=p_leg, source_ts=NOW - 5.0, start_ts=start),
            _leg("T2", "g2", p=p_leg, source_ts=NOW - 5.0, start_ts=start),
        ),
    )


def test_r3_f1_raw_fair_band_boundaries():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()

    # 0.6029 -> abstain S1_BAND_FAIR
    d_low = decide_s1(_rfq_with_fair("r-06029", 0.6029), NOW, cfg, idx, dlv)
    assert d_low.action == cand.ABSTAIN and d_low.reason == S1_BAND_FAIR

    # 0.6030 -> primary, quotes (frozen candidate.decide abstained because nearest tick 0.60 < 0.61)
    d_603 = decide_s1(_rfq_with_fair("r-06030", 0.6030), NOW, cfg, idx, dlv)
    assert d_603.action == cand.QUOTE and d_603.band == "primary"
    assert d_603.quote_price == pytest.approx(0.60)

    # 0.6099 at >120m (early window): raw fair is primary, reserves to 0.59 and quotes
    # (frozen price-band path abstained after reserve or on rounded band boundary)
    d_6099 = decide_s1(_rfq_with_fair("r-06099", 0.6099, minutes_out=300.0), NOW, cfg, idx, dlv)
    assert d_6099.action == cand.QUOTE and d_6099.band == "primary"
    assert d_6099.quote_price == pytest.approx(0.59)

    # 0.8999 -> primary
    d_8999 = decide_s1(_rfq_with_fair("r-8999", 0.8999), NOW, cfg, idx, dlv)
    assert d_8999.action == cand.QUOTE and d_8999.band == "primary"

    # 0.9001 -> secondary
    d_9001 = decide_s1(_rfq_with_fair("r-9001", 0.9001), NOW, cfg, idx, dlv)
    assert d_9001.action == cand.QUOTE and d_9001.band == "secondary"

    # 0.9049 -> secondary even though nearest tick is 0.90
    d_9049 = decide_s1(_rfq_with_fair("r-9049", 0.9049), NOW, cfg, idx, dlv)
    assert d_9049.action == cand.QUOTE and d_9049.band == "secondary"
    assert d_9049.quote_price == pytest.approx(0.90)

    # 0.9699 -> secondary
    d_9699 = decide_s1(_rfq_with_fair("r-9699", 0.9699), NOW, cfg, idx, dlv)
    assert d_9699.action == cand.QUOTE and d_9699.band == "secondary"

    # 0.9701 -> abstain S1_BAND_FAIR
    d_9701 = decide_s1(_rfq_with_fair("r-9701", 0.9701), NOW, cfg, idx, dlv)
    assert d_9701.action == cand.ABSTAIN and d_9701.reason == S1_BAND_FAIR


def test_r3_f1_exhausted_primary_caps_do_not_block_secondary():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    rfq_pri = _rfq_with_fair("r-cap-pri", 0.8990)  # nearest tick 0.90, raw band primary
    comp_id, _ = idx.classify(("nba:2026-12-26:AAA@BBB", "nba:2026-12-26:CCC@DDD"))
    dlv_comp_full = cand.DeliveryState(
        component_primary_execs={comp_id: cfg.max_primary_exec_per_component},
        date_primary_execs={},
    )
    d_pri_cap = decide_s1(rfq_pri, NOW, cfg, idx, dlv_comp_full)
    assert d_pri_cap.action == cand.ABSTAIN and d_pri_cap.reason == cand.R_COMPONENT_CAP

    # Secondary raw-fair (0.9049, nearest tick 0.90) with BOTH primary caps exhausted -> still QUOTE
    dlv_both_full = cand.DeliveryState(
        component_primary_execs={comp_id: cfg.max_primary_exec_per_component},
        date_primary_execs={"2026-12-26": cfg.max_primary_exec_per_date},
    )
    rfq_sec = _rfq_with_fair("r-cap-sec", 0.9049)
    d_sec = decide_s1(rfq_sec, NOW, cfg, idx, dlv_both_full)
    assert d_sec.action == cand.QUOTE and d_sec.band == "secondary"


def test_r3_f1_differential_equivalence_with_candidate_decide():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()
    # Grid of fairs inside [0.62, 0.89] and [0.91, 0.96] where raw-fair band == price band,
    # and minutes_out <= 120 (no reserve).
    fairs = [0.62, 0.70, 0.75, 0.83, 0.89, 0.91, 0.94, 0.96]
    for i, f in enumerate(fairs):
        rfq = _rfq_with_fair(f"r-eq-{i}", f, minutes_out=45.0)
        d_s1 = decide_s1(rfq, NOW, cfg, idx, dlv)
        d_cand = cand.decide(rfq, NOW, cfg, idx, dlv)
        assert d_s1.action == d_cand.action
        assert d_s1.reason == d_cand.reason
        assert d_s1.quote_price == d_cand.quote_price
        assert d_s1.band == d_cand.band


def test_r3_f1_reserve_still_applies_after_banding():
    cfg = s1_candidate_config()
    idx = cand.ComponentIndex()
    dlv = cand.DeliveryState()
    d = decide_s1(_rfq_with_fair("r-worked-s1", 0.8462936157, minutes_out=424.26), NOW, cfg, idx, dlv)
    assert d.action == cand.QUOTE
    assert d.band == "primary"
    assert d.quote_price == pytest.approx(0.83)
