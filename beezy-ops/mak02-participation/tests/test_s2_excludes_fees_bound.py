"""Tests for the OPS-226 gate-integrity fix (Dec 26, 2026): the planning
bound must branch on the RFQ's `target_cost_excludes_fees` flag.

The demo probe (KALSHI-DEMO-PROBE-2026-12-26.md) measured two venue
derivations: fee-inclusive and excludes-fees (exactly `trunc2(T / p)` with
the fee charged on top). Under the unified verified maker coefficient (W-P3
Dec 29, 2026; Astra fee unification, Dec 30, 2026), the fee-inclusive fit is
now `trunc2(T / (p + 0.035 * p * (1 - p)))`; excludes-fees has no fee term
and is unchanged. The Amendment 1 estimator previously implemented only the fee-inclusive fit and ignored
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
    # Probe excludes-fees fit: exactly trunc2(T / p_counter), fee charged on
    # top, where p_counter = 1 - no_price is what the requester pays.
    assert venue_derived_count(25.0, 0.65, excludes_fees=True) == 71.42
    assert venue_derived_count(25.0, 0.73, excludes_fees=True) == 92.59
    # Fee-inclusive default (corrected Dec 31, 2026): the venue derives on
    # the counter price at the requester's fee shapes; the bound covers both
    # observed shapes via the smaller fee term ($0.01 flat here):
    # trunc2(25 / (0.35 + 0.01)) = 69.44.
    assert venue_derived_count(25.0, 0.65) == 69.44
    assert bound_contracts(25.0, 0.65, excludes_fees=True) == 71.42
    assert bound_contracts(25.0, 0.65) == 69.44


def test_excludes_fees_counterexample_breaches_cap_at_planning_gate():
    # Counterexample at T=$13.50, no_price=0.65 (counter price 0.35):
    # Fee-inclusive planning: 37.50 contracts, WC $24.6736 -> allowed.
    ok, c_bound, wc = pre_quote_check("target_cost", 13.5, 0.65)
    assert ok is True and c_bound == 37.50
    assert wc == pytest.approx(24.6736, abs=1e-4)
    # Excludes-fees planning: the venue derives 38.57 and charges the fee on
    # top, so the true worst case is $25.3777 -> the gate must refuse BEFORE
    # send, not rely on the post-send read-back halt.
    assert worst_case(38.57, 0.65) == pytest.approx(25.3777, abs=1e-4)
    ok, c_bound, wc = pre_quote_check("target_cost", 13.5, 0.65, excludes_fees=True)
    assert ok is False and c_bound == 38.57
    assert wc == pytest.approx(25.3777, abs=1e-4)
    assert wc > 25.00


def test_decide_path_branches_on_the_flag():
    # Named basket at T=$10.30 (fair_no ~0.7275 -> margin-floor quote 0.71,
    # counter price 0.29): fee-inclusive plans 34.33 / $24.6217 (inside cap
    # -> QUOTE); excludes-fees plans 35.51 / $25.4681 (over cap -> abstain).
    rfq_incl = S2RFQInput(
        rfq_id="audit-excl-incl", market_ticker="KXNBACOMBO-TEST",
        legs=NAMED_LEGS, target_cost_dollars=10.3, target_cost_excludes_fees=0,
    )
    d = decide_s2(rfq_incl, DECISION_TS)
    assert d.action == S2_QUOTE
    assert d.quote_price == pytest.approx(0.71)
    assert d.c_bound == 34.33
    assert d.worst_case <= 25.00

    rfq_unset = S2RFQInput(
        rfq_id="audit-excl-unset", market_ticker="KXNBACOMBO-TEST",
        legs=NAMED_LEGS, target_cost_dollars=10.3, target_cost_excludes_fees=None,
    )
    d = decide_s2(rfq_unset, DECISION_TS)
    assert d.action == S2_QUOTE  # unset flag = venue default (fee-inclusive)

    rfq_excl = S2RFQInput(
        rfq_id="audit-excl-excl", market_ticker="KXNBACOMBO-TEST",
        legs=NAMED_LEGS, target_cost_dollars=10.3, target_cost_excludes_fees=1,
    )
    d = decide_s2(rfq_excl, DECISION_TS)
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_PER_QUOTE_CAP
    assert d.c_bound == 35.51
    assert d.worst_case == pytest.approx(25.4681, abs=1e-3)
    assert d.worst_case > 25.00
