"""Tests for OPS-225 S1 wide window, freshness, and early-window reserve logic."""

from __future__ import annotations

import dataclasses
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

import candidate as cand
from s1_config import s1_candidate_config
from s1_decide import apply_reserve, decide_with_reserve, max_loss_at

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

    # 300 min out, fair_no = 0.75 (1.0c zone) -> quote_price = 0.76, band = primary
    d_1c = decide_with_reserve(_rfq(legs=(_leg("T1", "g1", p=0.50), _leg("T2", "g2", p=0.50))), NOW, cfg, idx, dlv)
    assert d_1c.action == cand.QUOTE
    assert d_1c.fair_no == pytest.approx(0.75)
    assert d_1c.quote_price == pytest.approx(0.76)
    assert d_1c.band == "primary"
    assert d_1c.tick_delta == pytest.approx(0.0)

    # 300 min out, fair_no = 0.90 (0.5c zone) -> base 0.90 (primary), adjusted 0.905, band stays primary
    p_leg = (1.0 - 0.90) ** 0.5
    d_half = decide_with_reserve(_rfq(legs=(_leg("T1", "g1", p=p_leg), _leg("T2", "g2", p=p_leg))), NOW, cfg, idx, dlv)
    assert d_half.action == cand.QUOTE
    assert d_half.fair_no == pytest.approx(0.90)
    assert d_half.quote_price == pytest.approx(0.905)
    assert d_half.band == "primary"

    # 60 min out -> unchanged (0.75)
    d_60 = decide_with_reserve(
        _rfq(legs=(_leg("T1", "g1", p=0.50, start_ts=NOW + 60 * 60), _leg("T2", "g2", p=0.50, start_ts=NOW + 60 * 60))),
        NOW, cfg, idx, dlv,
    )
    assert d_60.action == cand.QUOTE
    assert d_60.quote_price == pytest.approx(0.75)


def test_apply_reserve_recheck_fee_bound_and_per_quote_loss():
    cfg = s1_candidate_config()
    # Synthetic decision at 0.975 where +0.005 would fail fee_bound_ok (winning payoff < 0.02)
    base_d = cand.Decision(
        action=cand.QUOTE,
        reason=cand.QUOTE,
        rfq_id="r-syn",
        band="secondary",
        arm="live",
        fair_no=0.91,
        quote_price=0.975,
        tick_delta=0.0,
        component_games=("g1", "g2"),
        component_id="comp:1",
        event_date="2026-12-26",
        resolved_quantity=1.0,
    )
    d_fee = apply_reserve(base_d, 300.0, cfg)
    assert d_fee.action == cand.ABSTAIN
    assert d_fee.reason == cand.R_FEE_BOUND

    # Synthetic 2-contract decision passes fee_bound_ok on real cfg, then hits R_PER_QUOTE_LOSS
    high_d = dataclasses.replace(base_d, fair_no=0.75, quote_price=0.60, resolved_quantity=2.0)
    assert max_loss_at(0.61, 2.0, cfg) > 1.00
    d_loss = apply_reserve(high_d, 300.0, cfg)
    assert d_loss.action == cand.ABSTAIN
    assert d_loss.reason == cand.R_PER_QUOTE_LOSS
