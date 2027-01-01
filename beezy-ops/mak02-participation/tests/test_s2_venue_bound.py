"""Tests for OPS-226 Amendment 1 (Dec 26, 2026): venue-derived count as the
bound basis for S2's $25 per-quote cap, unified on the verified maker fee
coefficient (W-P3 Dec 29, 2026; Astra fee unification, Dec 30, 2026).

Amendment 1 stands: the planning estimator is the venue-derived count
`trunc2(T / (p + fee_term))`, replacing Neon's `ceil(T / (1 - p))`. For S2's
quoter-seat prediction the fee term is the verified 0.035 maker percentage
shape `0.035 * p * (1 - p)`. The flat $0.01/contract reserve shape observed
on a counterparty account in the Dec 26 demo probe moved to the named
capital-layer cushion (`S2Config.fee_reserve_cushion_per_contract`), held only
at the pre-send shard-cash check. The $25 cap, the worst-case expression, and
the read-back + delete-on-breach enforcement are unchanged.
"""

from __future__ import annotations

import pytest

from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CANCEL_PENDING
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE, decide_s2
from s2_engine import READBACK_BREACH, S2Engine
from s2_risk import bound_contracts, pre_quote_check, venue_derived_count, worst_case

NOW = 1798300000.0  # 2026-12-26


def test_verified_maker_derivation_cells():
    # Venue derivation on the counter price (corrected Dec 31, 2026). The
    # bound covers both probe-observed requester fee shapes (percentage
    # 0.07 * pc * (1 - pc) and flat $0.01) via the smaller fee term.
    # $10 at no_price 0.55 (counter 0.45) -> trunc2(10 / (0.45 + 0.01)) = 21.73,
    # which covers the probe's flat-shape read-back 21.73 and its
    # percentage-shape read-back 21.39 at the same prices.
    assert venue_derived_count(10.0, 0.55) == 21.73
    assert venue_derived_count(5.0, 0.55) == 10.86
    # Probe maker-seat cells reproduced as bounds (bound >= venue read-back):
    assert venue_derived_count(10.0, 0.65) == 27.77  # venue read back 27.77
    assert venue_derived_count(10.0, 0.78) == 43.47  # venue read back 43.47
    # The Dec 31, 2026 live breach cell: T=$1 at no_price 0.69 read back 3.07;
    # the bound is 3.12, so the read-back would NOT have tripped.
    assert venue_derived_count(1.0, 0.69) == 3.12
    assert venue_derived_count(1.0, 0.69) >= 3.07
    for target in (5.0, 10.0, 20.0, 25.0):
        for price in (0.45, 0.55, 0.65, 0.73, 0.78):
            est = venue_derived_count(target, price)
            counter = 1.0 - price
            fee_term = min(0.07 * counter * (1.0 - counter), 0.01)
            exact = target / (counter + fee_term)
            assert est <= exact + 1e-9
            assert est > exact - 0.011


def test_tonights_closest_basket_named_case():
    # Dec 26, 2026 first-take basket: MEM yes + DAL yes + ORL yes legs,
    # fair NO 0.7275 -> quote 0.73, target cost $20, ~25 minutes out.
    # Superseded estimator: 75 contracts, $55.78 worst case -> cap abstain.
    # Corrected venue basis (Dec 31, 2026): the venue derives on the counter
    # price 0.27, so this $20 requester budget creates 71.42 contracts and a
    # $52.6293 quoter worst case -> the cap abstain is CORRECT and now happens
    # pre-send instead of via the post-send read-back breach.
    assert bound_contracts(20.0, 0.73) == 71.42
    assert worst_case(71.42, 0.73) == pytest.approx(52.6293, abs=1e-4)

    ok, c_bound, wc = pre_quote_check("target_cost", 20.0, 0.73)
    assert ok is False
    assert c_bound == 71.42
    assert wc == pytest.approx(52.6293, abs=1e-4)
    assert wc > 25.00

    # Same basket through the native decision path (legs multiply to fair 0.7275)
    legs = (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:MEM@LAC", 0.65, NOW, NOW + 1500, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:PHX@DAL", 0.65, NOW, NOW + 1500, "pregame", n_books=3),
        S2LegInput("L3", "yes", "nba", "nba:2026-12-26:ORL@MIA", 0.645, NOW, NOW + 1500, "pregame", n_books=3),
    )
    d = decide_s2(
        S2RFQInput("rfq-named-basket", "MVE", legs, target_cost_dollars=7.0),
        NOW,
    )
    assert d.action == S2_QUOTE
    assert d.fair_no == pytest.approx(0.7275, abs=2e-4)
    # OPS-226 FV-first margin floor: 0.7275 -> 0.71 (fee 0.0073, margin 0.0102 >= 0.01)
    assert d.quote_price == pytest.approx(0.71)
    # Counter price 0.29: trunc2(7 / (0.29 + 0.01)) = 23.33; WC at our 0.71.
    assert d.c_bound == 23.33
    assert d.worst_case == pytest.approx(16.7325, abs=1e-4)


def test_envelope_scope_worked_points_recomputed():
    # OPS-223-S2-ENVELOPE-SCOPE-2026-12-25.md points under the verified 0.035 basis
    # (old ceil estimator in parentheses): the venue count sizes WC to the budget.
    ok, c, wc = pre_quote_check("target_cost", 10.0, 0.65)   # was 29 / $19.3119
    assert ok is True and c == 27.77
    assert wc == pytest.approx(18.2717, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.78)    # was 23 / ~$18.22
    assert ok is True and c == 21.73
    assert wc == pytest.approx(17.08, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.65)    # was 15 / ~$9.99
    assert ok is True and c == 13.88
    assert wc == pytest.approx(9.1326, abs=1e-4)


def test_venue_derived_worst_case_over_cap_still_abstains():
    # Same price as tonight's basket, bigger budget: the venue basis is not a
    # rubber stamp. T=$30 at p=0.73 -> 107.14 contracts, WC $78.9514 > $25.
    ok, c_bound, wc = pre_quote_check("target_cost", 30.0, 0.73)
    assert ok is False
    assert c_bound == 107.14
    assert wc == pytest.approx(78.9514, abs=1e-4)
    assert wc > 25.00


class _FakeReadbackTransport:
    def __init__(self, readback_fn):
        self.readback_fn = readback_fn
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return self.readback_fn(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))


def _named_basket_rfq(rfq_id: str) -> S2RFQInput:
    legs = (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:MEM@LAC", 0.65, NOW, NOW + 1500, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:PHX@DAL", 0.65, NOW, NOW + 1500, "pregame", n_books=3),
        S2LegInput("L3", "yes", "nba", "nba:2026-12-26:ORL@MIA", 0.645, NOW, NOW + 1500, "pregame", n_books=3),
    )
    return S2RFQInput(rfq_id, "MVE", legs, target_cost_dollars=7.0)


def test_readback_one_cent_contract_over_venue_bound_deletes(tmp_path):
    # At margin-floor price 0.71, planned count 23.33 (WC $16.7325, inside the cap).
    # Read-back returns 23.34: one cent-contract over the plan -> delete-on-breach must fire.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "23.34"})
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t,
        armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    d = eng.process_rfq(_named_basket_rfq("rfq-rb-over"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_ABSTAIN
    assert d.reason == READBACK_BREACH
    assert "vq-rfq-rb-over" in t.deleted
    assert j.get_quote("q:rfq-rb-over")["state"] == Q_CANCEL_PENDING
    assert eng.integrity_halted is True
    eng.ledger.close()
    j.close()


def test_readback_at_venue_bound_verifies(tmp_path):
    # Read-back exactly at the planned 23.33 (at margin-floor price 0.71) -> verified, quote stands.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "23.33"})
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t,
        armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    d = eng.process_rfq(_named_basket_rfq("rfq-rb-exact"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert t.deleted == []
    assert eng.integrity_halted is False
    rq = eng.ledger.get_quote_row("q:rfq-rb-exact")
    assert rq["readback_count"] == 2333
    assert float(rq["c_bound"]) == pytest.approx(23.33)
    eng.ledger.close()
    j.close()
