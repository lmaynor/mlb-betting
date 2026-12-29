"""Tests for the OPS-226 gate-integrity fix (Dec 26, 2026): the planning
bound must branch on the RFQ's `target_cost_excludes_fees` flag.

The demo probe (KALSHI-DEMO-PROBE-2026-12-26.md) measured two venue
derivations: fee-inclusive `trunc2(T / (p + 0.07 * p * (1 - p)))` and
excludes-fees exactly `trunc2(T / p)` with the fee charged on top. The
Amendment 1 estimator implemented only the fee-inclusive fit and ignored
the flag, so for an excludes-fees request it planned a SMALLER count than
the venue derives and understated the worst case: T=$25 at p=0.65 planned
37.54 contracts / $24.9989, while the venue derives 38.46 contracts for a
true worst case of $25.6115 -- over the $25 cap the gate exists to
enforce. Only the post-send read-back (delete + integrity halt)
backstopped the error. These tests pin the branch at the risk layer and
through the native decision path.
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
    # Probe excludes-fees fit: exactly trunc2(T / p), fee charged on top.
    assert venue_derived_count(25.0, 0.65, excludes_fees=True) == 38.46
    assert venue_derived_count(25.0, 0.73, excludes_fees=True) == 34.24
    # Fee-inclusive default is unchanged.
    assert venue_derived_count(25.0, 0.65) == 37.54
    assert bound_contracts(25.0, 0.65, excludes_fees=True) == 38.46
    assert bound_contracts(25.0, 0.65) == 37.54


def test_excludes_fees_counterexample_breaches_cap_at_planning_gate():
    # The audit's traced counterexample: T=$25 at p=0.65.
    # Fee-inclusive planning: 37.54 contracts, WC $24.9989 -> allowed (correct
    # for a fee-inclusive request; the venue's count fits the budget).
    ok, c_bound, wc = pre_quote_check("target_cost", 25.0, 0.65)
    assert ok is True and c_bound == 37.54
    assert wc == pytest.approx(24.9989, abs=1e-4)
    # Excludes-fees planning: the venue derives 38.46 and charges the fee on
    # top, so the true worst case is $25.6115 -> the gate must refuse BEFORE
    # send, not rely on the post-send read-back halt.
    assert worst_case(38.46, 0.65) == pytest.approx(25.6115, abs=1e-4)
    ok, c_bound, wc = pre_quote_check("target_cost", 25.0, 0.65, excludes_fees=True)
    assert ok is False and c_bound == 38.46
    assert wc == pytest.approx(25.6115, abs=1e-4)
    assert wc > 25.00


def test_decide_path_branches_on_the_flag():
    # Named basket at T=$25 (fair_no ~0.7275 -> margin-floor quote 0.71):
    # fee-inclusive plans 34.51 / ~$24.9995 (inside cap -> QUOTE);
    # excludes-fees plans 35.21 / ~$25.5066 (over cap -> per-quote-cap abstain).
    rfq_incl = S2RFQInput(
        rfq_id="audit-excl-incl", market_ticker="KXNBACOMBO-TEST",
        legs=NAMED_LEGS, target_cost_dollars=25.0, target_cost_excludes_fees=0,
    )
    d = decide_s2(rfq_incl, DECISION_TS)
    assert d.action == S2_QUOTE
    assert d.quote_price == pytest.approx(0.71)
    assert d.c_bound == 34.51
    assert d.worst_case <= 25.00

    rfq_unset = S2RFQInput(
        rfq_id="audit-excl-unset", market_ticker="KXNBACOMBO-TEST",
        legs=NAMED_LEGS, target_cost_dollars=25.0, target_cost_excludes_fees=None,
    )
    d = decide_s2(rfq_unset, DECISION_TS)
    assert d.action == S2_QUOTE  # unset flag = venue default (fee-inclusive)

    rfq_excl = S2RFQInput(
        rfq_id="audit-excl-excl", market_ticker="KXNBACOMBO-TEST",
        legs=NAMED_LEGS, target_cost_dollars=25.0, target_cost_excludes_fees=1,
    )
    d = decide_s2(rfq_excl, DECISION_TS)
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_PER_QUOTE_CAP
    assert d.c_bound == 35.21
    assert d.worst_case == pytest.approx(25.5066, abs=1e-3)
    assert d.worst_case > 25.00
