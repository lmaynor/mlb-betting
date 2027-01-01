"""Tests for the OPS-226 unified `ceil2(T / (1 - p))` planning bound across
`target_cost_excludes_fees` modes (RUL-20261231-s2-readback-restart Q2).

Per ruling Q2, `bound_contracts` / `venue_derived_count` no longer branches on
`excludes_fees` or hard-codes an unobservable requester fee floor: both
fee-inclusive and fee-exclusive target-cost RFQs use the single fee-schedule-free
upper bound `ceil2(T / (1 - p))` in exact Decimal arithmetic (`ROUND_CEILING`
to 0.01 contracts), covering the supremum at `f_req = 0`.
"""

from __future__ import annotations

import pytest

from s2_decide import (
    S2_ABSTAIN,
    S2_PER_QUOTE_CAP,
    S2_QUOTE,
    S2LegInput,
    S2RFQInput,
    decide_s2,
)
from s2_risk import bound_contracts, pre_quote_check, venue_derived_count, worst_case

# The named Dec 26, 2026 basket (journal rfq b6ccddb2): MEM/DAL/ORL yes legs,
# decided 2026-12-26 23:35:03 UTC with fair NO 0.7275365 -> quote price 0.73.
DECISION_TS = 1798328103.0
NAMED_LEGS = (
    S2LegInput(
        ticker="KXNBAGAME-26DEC26MEMLAC-MEM", side="yes", sport="nba",
        game_key="nba:2026-12-26:MEM@LAC", p_cons_yes=0.7697040726633461,
        source_ts=1798327711.220647, game_start_ts=1798342200.0,
        game_status="pregame", event_ticker="KXNBAGAME-26DEC26MEMLAC", n_books=4,
    ),
    S2LegInput(
        ticker="KXNBAGAME-26DEC26PHXDAL-DAL", side="yes", sport="nba",
        game_key="nba:2026-12-26:PHX@DAL", p_cons_yes=0.572123498461233,
        source_ts=1798327783.594154, game_start_ts=1798333200.0,
        game_status="pregame", event_ticker="KXNBAGAME-26DEC26PHXDAL", n_books=3,
    ),
    S2LegInput(
        ticker="KXNBAGAME-26DEC26TORORL-ORL", side="yes", sport="nba",
        game_key="nba:2026-12-26:TOR@ORL", p_cons_yes=0.6187208083118863,
        source_ts=1798327783.594154, game_start_ts=1798329600.0,
        game_status="pregame", event_ticker="KXNBAGAME-26DEC26TORORL", n_books=3,
    ),
)


def test_excludes_fees_count_is_trunc2_T_over_p():
    # Unified ceil2(T / (1 - p)) bound across excludes_fees=False and True:
    # ceil2(25 / 0.35) = 71.43, ceil2(25 / 0.27) = 92.60.
    assert venue_derived_count(25.0, 0.65, excludes_fees=True) == 71.43
    assert venue_derived_count(25.0, 0.73, excludes_fees=True) == 92.60
    assert venue_derived_count(25.0, 0.65) == 71.43
    assert venue_derived_count(25.0, 0.73) == 92.60
    assert bound_contracts(25.0, 0.65, excludes_fees=True) == 71.43
    assert bound_contracts(25.0, 0.65) == 71.43


def test_excludes_fees_counterexample_breaches_cap_at_planning_gate():
    # At T=$13.25, no_price=0.65 (counter price 0.35):
    # ceil2(13.25 / 0.35) = 37.86, WC = $24.9105 <= $25 -> allowed in both modes.
    ok, c_bound, wc = pre_quote_check("target_cost", 13.25, 0.65)
    assert ok is True and c_bound == 37.86
    assert wc == pytest.approx(24.9105, abs=1e-4)
    ok_e, c_bound_e, wc_e = pre_quote_check("target_cost", 13.25, 0.65, excludes_fees=True)
    assert ok_e is True and c_bound_e == 37.86
    assert wc_e == pytest.approx(24.9105, abs=1e-4)

    # At T=$13.50, no_price=0.65: ceil2(13.50 / 0.35) = 38.58, WC = $25.3842 > $25
    # -> gate refuses BEFORE send for both fee-inclusive and excludes-fees.
    assert worst_case(38.58, 0.65) == pytest.approx(25.3842, abs=1e-4)
    for excl in (False, True):
        ok, c_bound, wc = pre_quote_check("target_cost", 13.5, 0.65, excludes_fees=excl)
        assert ok is False and c_bound == 38.58
        assert wc == pytest.approx(25.3842, abs=1e-4)
        assert wc > 25.00


def test_decide_path_branches_on_the_flag():
    # Named basket (fair_no ~0.7275 -> margin-floor quote 0.71, counter price 0.29):
    # Under unified ceil2(T / (1 - p)):
    # - At T=$10.00 -> ceil2(10 / 0.29) = 34.49, WC = $24.7365 <= $25 -> QUOTE regardless of flag.
    # - At T=$10.30 -> ceil2(10.3 / 0.29) = 35.52, WC = $25.4752 > $25 -> ABSTAIN regardless of flag.
    for rid, excl_val in (("audit-excl-incl-ok", 0), ("audit-excl-unset-ok", None), ("audit-excl-excl-ok", 1)):
        d_ok = decide_s2(
            S2RFQInput(
                rfq_id=rid, market_ticker="KXNBACOMBO-TEST",
                legs=NAMED_LEGS, target_cost_dollars=10.0, target_cost_excludes_fees=excl_val,
            ),
            DECISION_TS,
        )
        assert d_ok.action == S2_QUOTE
        assert d_ok.quote_price == pytest.approx(0.71)
        assert d_ok.c_bound == 34.49
        assert d_ok.worst_case == pytest.approx(24.7365, abs=1e-3)
        assert d_ok.worst_case <= 25.00

    for rid, excl_val in (("audit-excl-incl-over", 0), ("audit-excl-unset-over", None), ("audit-excl-excl-over", 1)):
        d_over = decide_s2(
            S2RFQInput(
                rfq_id=rid, market_ticker="KXNBACOMBO-TEST",
                legs=NAMED_LEGS, target_cost_dollars=10.3, target_cost_excludes_fees=excl_val,
            ),
            DECISION_TS,
        )
        assert d_over.action == S2_ABSTAIN
        assert d_over.reason == S2_PER_QUOTE_CAP
        assert d_over.c_bound == 35.52
        assert d_over.worst_case == pytest.approx(25.4752, abs=1e-3)
        assert d_over.worst_case > 25.00
