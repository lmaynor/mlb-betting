"""Tests for S2 caps ($25 quote, $100 game conc+cum, $200 conc, 10 fills, -$50/-$100/-$500)."""

from __future__ import annotations

import pytest

from s2_risk import (
    REJ_CONCURRENT_CAP,
    REJ_DAILY_FILL_BUDGET,
    REJ_DAILY_INTRADAY_BRAKE,
    REJ_DAILY_SETTLED_STOP,
    REJ_ENVELOPE_HALT,
    REJ_GAME_CONCURRENT_CAP,
    REJ_GAME_CUMULATIVE_CAP,
    REJ_PER_QUOTE_CAP,
    REJ_SLATE_ACTIVE,
    S2RiskLedger,
    worst_case,
)

NOW = 1798300000.0  # 2026-12-26 ET


def _clip_params():
    # At price=0.75, resolved C=33? Max resolved is 25; at price=0.90, C=27:
    # Actually at resolved C=25, price=0.90 -> 25*0.90 + fee(25,0.90)=22.50+0.1575=22.6575
    # With target_cost=6.00 at price=0.75 -> C_bound = ceil(6/0.25) = 24 -> WC = 18.3150
    # Target_cost=8.50 at price=0.65 -> C_bound = ceil(8.5/0.35) = 25 -> WC = 16.6482
    # Target_cost=12.95 at price=0.65 -> C_bound = 37 -> WC = 24.6393 (~$25 clip!)
    wc = worst_case(37, 0.65)
    assert 24.5 < wc <= 25.00
    return 12.95, 0.65, 37, wc


def test_per_quote_and_per_game_4_clip_concurrent_and_cumulative_caps(tmp_path):
    ledger = S2RiskLedger(str(tmp_path / "risk.sqlite3"))
    t_cost, price, c_bound, wc = _clip_params()

    # Over $25 per quote rejected
    ok_over, why_over, _, _, _ = ledger.check_and_reserve(
        quote_id="q-over", rfq_id="r-over", shape="target_cost", T_or_C=13.00,
        price=0.65, games=("g1", "g2"), event_date="2026-12-26", now=NOW,
    )
    assert not ok_over and why_over == REJ_PER_QUOTE_CAP

    # 4 full ~$25 clips on game g_target (with distinct partner games so only g_target stacks)
    for i in range(4):
        ok, why, cb, _, r_wc = ledger.check_and_reserve(
            quote_id=f"q-{i}", rfq_id=f"r-{i}", shape="target_cost", T_or_C=t_cost,
            price=price, games=("g_target", f"g_other_{i}"), event_date="2026-12-26", now=NOW + i,
        )
        assert ok, f"clip {i} failed: {why}"
        assert cb == c_bound and r_wc == pytest.approx(wc)

    # 5th clip on g_target fails concurrent game cap (4 * 24.6393 + 24.6393 > 100)
    ok5, why5, _, _, _ = ledger.check_and_reserve(
        quote_id="q-4", rfq_id="r-4", shape="target_cost", T_or_C=t_cost,
        price=price, games=("g_target", "g_other_4"), event_date="2026-12-26", now=NOW + 5,
    )
    assert not ok5 and why5 == REJ_GAME_CONCURRENT_CAP

    # Now execute and settle all 4 as WINS -> concurrent game exposure drops to 0,
    # yet cumulative game cap STILL blocks a 5th clip on g_target!
    for i in range(4):
        ledger.book_execution(
            position_id=f"pos-{i}", quote_id=f"q-{i}",
            quantity=37, price=price, fee_actual=0.58, now=NOW + 10 + i,
        )
        ledger.settle_position(
            position_id=f"pos-{i}", outcome="no_win", cashflow=12.37, now=NOW + 20 + i,
        )

    assert ledger.snapshot(NOW + 30)["concurrent_wc"] == 0.0
    ok_cum, why_cum, _, _, _ = ledger.check_and_reserve(
        quote_id="q-cum", rfq_id="r-cum", shape="target_cost", T_or_C=t_cost,
        price=price, games=("g_target", "g_other_5"), event_date="2026-12-26", now=NOW + 30,
    )
    assert not ok_cum and why_cum == REJ_GAME_CUMULATIVE_CAP

    # Disjoint games still allowed (per-game cap is per game_key)
    ok_disjoint, _, _, _, _ = ledger.check_and_reserve(
        quote_id="q-disj", rfq_id="r-disj", shape="target_cost", T_or_C=t_cost,
        price=price, games=("g_fresh_1", "g_fresh_2"), event_date="2026-12-26", now=NOW + 31,
    )
    assert ok_disjoint is True
    ledger.close()


def test_concurrent_cap_200_and_active_slate_enforcement(tmp_path):
    ledger = S2RiskLedger(str(tmp_path / "risk.sqlite3"))
    t_cost, price, _, _ = _clip_params()

    # 8 full ~$25 resting clips across disjoint game pairs = ~$197.11 (<= $200)
    for i in range(8):
        ok, why, _, _, _ = ledger.check_and_reserve(
            quote_id=f"qc-{i}", rfq_id=f"rc-{i}", shape="target_cost", T_or_C=t_cost,
            price=price, games=(f"ga-{i}", f"gb-{i}"), event_date="2026-12-26", now=NOW + i,
        )
        assert ok, f"clip {i} failed: {why}"

    # 9th full clip pushes concurrent > $200 -> REJ_CONCURRENT_CAP
    ok9, why9, _, _, _ = ledger.check_and_reserve(
        quote_id="qc-8", rfq_id="rc-8", shape="target_cost", T_or_C=t_cost,
        price=price, games=("ga-8", "gb-8"), event_date="2026-12-26", now=NOW + 10,
    )
    assert not ok9 and why9 == REJ_CONCURRENT_CAP

    # Different slate date rejected while 2026-12-26 is active (test with small clip after releasing one)
    ledger.release_quote("qc-7", now=NOW + 11)
    ok_slate, why_slate, _, _, _ = ledger.check_and_reserve(
        quote_id="qc-slate", rfq_id="rc-slate", shape="resolved", T_or_C=2,
        price=0.65, games=("ga-9", "gb-9"), event_date="2026-12-27", now=NOW + 12,
    )
    assert not ok_slate and why_slate == REJ_SLATE_ACTIVE
    ledger.close()


def test_daily_fill_budget_10_and_daily_stops_and_envelope_halt(tmp_path):
    # 1. Daily fill budget = 10 fills (resolved 2-contract small clips so intraday brake doesn't bind)
    l1 = S2RiskLedger(str(tmp_path / "l1.sqlite3"))
    for i in range(10):
        ok, why, _, _, _ = l1.check_and_reserve(
            quote_id=f"qf-{i}", rfq_id=f"rf-{i}", shape="resolved", T_or_C=2,
            price=0.65, games=(f"g1-{i}", f"g2-{i}"), event_date="2026-12-26", now=NOW + i,
        )
        assert ok, why
        l1.book_execution(
            position_id=f"pf-{i}", quote_id=f"qf-{i}",
            quantity=2, price=0.65, fee_actual=0.03, now=NOW + i,
        )
    assert l1.snapshot(NOW + 10)["fills_today"] == 10
    assert l1.snapshot(NOW + 10)["daily_fill_budget_stopped"] is True
    ok11, why11, _, _, _ = l1.check_and_reserve(
        quote_id="qf-10", rfq_id="rf-10", shape="resolved", T_or_C=2,
        price=0.65, games=("g1-10", "g2-10"), event_date="2026-12-26", now=NOW + 11,
    )
    assert not ok11 and why11 == REJ_DAILY_FILL_BUDGET
    # Next calendar day allows quoting again (pacing stop, not a halt!)
    next_day = NOW + 24 * 3600.0
    # Release/settle open positions first or open on same slate; settle one to clear slate if needed
    for i in range(10):
        l1.settle_position(position_id=f"pf-{i}", outcome="no_win", cashflow=0.67, now=NOW + 12)
    ok_next, _, _, _, _ = l1.check_and_reserve(
        quote_id="qf-next", rfq_id="rf-next", shape="resolved", T_or_C=2,
        price=0.65, games=("g1-n", "g2-n"), event_date="2026-12-27", now=next_day,
    )
    assert ok_next is True
    l1.close()

    # 2. Daily settled stop at -$50
    l2 = S2RiskLedger(str(tmp_path / "l2.sqlite3"))
    for i in range(2):
        l2.check_and_reserve(
            quote_id=f"qs-{i}", rfq_id=f"rs-{i}", shape="target_cost", T_or_C=12.95,
            price=0.65, games=(f"gs1-{i}", f"gs2-{i}"), event_date="2026-12-26", now=NOW + i,
        )
        l2.book_execution(
            position_id=f"ps-{i}", quote_id=f"qs-{i}",
            quantity=37, price=0.65, fee_actual=0.58, now=NOW + i,
        )
        l2.settle_position(
            position_id=f"ps-{i}", outcome="yes_win", cashflow=-25.00, now=NOW + 5 + i,
        )
    assert l2.snapshot(NOW + 10)["daily_settled_stopped"] is True
    ok_ds, why_ds, _, _, _ = l2.check_and_reserve(
        quote_id="qs-2", rfq_id="rs-2", shape="resolved", T_or_C=2,
        price=0.65, games=("gs1-2", "gs2-2"), event_date="2026-12-26", now=NOW + 10,
    )
    assert not ok_ds and why_ds == REJ_DAILY_SETTLED_STOP
    l2.close()

    # 3. Intraday brake at -$100 settled-minus-open
    l3 = S2RiskLedger(str(tmp_path / "l3.sqlite3"))
    # Settle -$25, leave -$75 open -> intraday = -25 - 75 = -100 -> brake trips
    for i in range(4):
        l3.check_and_reserve(
            quote_id=f"qi-{i}", rfq_id=f"ri-{i}", shape="target_cost", T_or_C=12.95,
            price=0.65, games=(f"gi1-{i}", f"gi2-{i}"), event_date="2026-12-26", now=NOW + i,
        )
        l3.book_execution(
            position_id=f"pi-{i}", quote_id=f"qi-{i}",
            quantity=37, price=0.65, fee_actual=0.95, now=NOW + i,  # WC = 25.00 exact
        )
    l3.settle_position(position_id="pi-0", outcome="yes_win", cashflow=-25.00, now=NOW + 10)
    assert l3.snapshot(NOW + 10)["daily_intraday_braked"] is True
    ok_ib, why_ib, _, _, _ = l3.check_and_reserve(
        quote_id="qi-4", rfq_id="ri-4", shape="resolved", T_or_C=2,
        price=0.65, games=("gi1-4", "gi2-4"), event_date="2026-12-26", now=NOW + 11,
    )
    assert not ok_ib and why_ib == REJ_DAILY_INTRADAY_BRAKE
    l3.close()

    # 4. Envelope halt at -$500 cumulative net across multiple days
    l4 = S2RiskLedger(str(tmp_path / "l4.sqlite3"))
    for d in range(10):
        day_ts = NOW + d * 24 * 3600.0
        for k in range(2):
            idx = d * 2 + k
            l4.check_and_reserve(
                quote_id=f"qe-{idx}", rfq_id=f"re-{idx}", shape="target_cost", T_or_C=12.95,
                price=0.65, games=(f"ge1-{idx}", f"ge2-{idx}"), event_date=f"2026-12-{26 + d:02d}", now=day_ts + k,
            )
            l4.book_execution(
                position_id=f"pe-{idx}", quote_id=f"qe-{idx}",
                quantity=37, price=0.65, fee_actual=0.95, now=day_ts + k,
            )
            l4.settle_position(
                position_id=f"pe-{idx}", outcome="yes_win", cashflow=-25.00, now=day_ts + 10 + k,
            )
    assert l4.envelope_halted is True
    assert l4.snapshot(NOW + 11 * 24 * 3600.0)["cumulative_net_pnl"] == pytest.approx(-500.00)
    ok_env, why_env, _, _, _ = l4.check_and_reserve(
        quote_id="qe-after", rfq_id="re-after", shape="resolved", T_or_C=2,
        price=0.65, games=("ge1-x", "ge2-x"), event_date="2027-01-10", now=NOW + 11 * 24 * 3600.0,
    )
    assert not ok_env and why_env == REJ_ENVELOPE_HALT
    l4.close()
