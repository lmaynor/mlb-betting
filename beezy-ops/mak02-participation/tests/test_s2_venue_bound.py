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
    # Quoter-seat derivation at verified 0.035 maker fee coefficient:
    # $10 at 0.45 -> trunc2(10 / (0.45 + 0.035*0.45*0.55)) = 21.80
    # $5  at 0.45 -> trunc2(5  / (0.45 + 0.035*0.45*0.55)) = 10.90
    assert venue_derived_count(10.0, 0.45) == 21.80
    assert venue_derived_count(5.0, 0.45) == 10.90
    for target in (5.0, 10.0, 20.0, 25.0):
        for price in (0.45, 0.55, 0.65, 0.73, 0.78):
            est = venue_derived_count(target, price)
            exact = target / (price + 0.035 * price * (1.0 - price))
            assert est <= exact + 1e-9
            assert est > exact - 0.011
    # High price: flat $0.01 reserve moved out to the named cushion, so the
    # estimator follows the verified 0.035 percentage shape directly.
    assert venue_derived_count(10.0, 0.90) == 11.07


def test_tonights_closest_basket_named_case():
    # Dec 26, 2026 first-take basket: MEM yes + DAL yes + ORL yes legs,
    # fair NO 0.7275 -> quote 0.73, target cost $20, ~25 minutes out.
    # Superseded estimator: 75 contracts, $55.78 worst case -> cap abstain.
    # Verified 0.035 maker basis: 27.14 contracts, $19.9995 worst case -> inside cap.
    assert bound_contracts(20.0, 0.73) == 27.14
    assert worst_case(27.14, 0.73) == pytest.approx(19.9995, abs=1e-4)

    ok, c_bound, wc = pre_quote_check("target_cost", 20.0, 0.73)
    assert ok is True
    assert c_bound == 27.14
    assert wc == pytest.approx(19.9995, abs=1e-4)
    assert wc <= 25.00

    # Same basket through the native decision path (legs multiply to fair 0.7275)
    legs = (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:MEM@LAC", 0.65, NOW, NOW + 1500, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:PHX@DAL", 0.65, NOW, NOW + 1500, "pregame", n_books=3),
        S2LegInput("L3", "yes", "nba", "nba:2026-12-26:ORL@MIA", 0.645, NOW, NOW + 1500, "pregame", n_books=3),
    )
    d = decide_s2(
        S2RFQInput("rfq-named-basket", "MVE", legs, target_cost_dollars=20.0),
        NOW,
    )
    assert d.action == S2_QUOTE
    assert d.fair_no == pytest.approx(0.7275, abs=2e-4)
    # OPS-226 FV-first margin floor: 0.7275 -> 0.71 (fee 0.0073, margin 0.0102 >= 0.01)
    assert d.quote_price == pytest.approx(0.71)
    assert d.c_bound == 27.88
    assert d.worst_case == pytest.approx(19.9958, abs=1e-4)


def test_envelope_scope_worked_points_recomputed():
    # OPS-223-S2-ENVELOPE-SCOPE-2026-12-25.md points under the verified 0.035 basis
    # (old ceil estimator in parentheses): the venue count sizes WC to the budget.
    ok, c, wc = pre_quote_check("target_cost", 10.0, 0.65)   # was 29 / $19.3119
    assert ok is True and c == 15.19
    assert wc == pytest.approx(9.9945, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.78)    # was 23 / ~$18.22
    assert ok is True and c == 6.36
    assert wc == pytest.approx(4.9990, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.65)    # was 15 / ~$9.99
    assert ok is True and c == 7.59
    assert wc == pytest.approx(4.9940, abs=1e-4)


def test_venue_derived_worst_case_over_cap_still_abstains():
    # Same price as tonight's basket, bigger budget: the venue basis is not a
    # rubber stamp. T=$30 at p=0.73 -> 40.71 contracts, WC $29.9992 > $25.
    ok, c_bound, wc = pre_quote_check("target_cost", 30.0, 0.73)
    assert ok is False
    assert c_bound == 40.71
    assert wc == pytest.approx(29.9992, abs=1e-4)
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
    return S2RFQInput(rfq_id, "MVE", legs, target_cost_dollars=20.0)


def test_readback_one_cent_contract_over_venue_bound_deletes(tmp_path):
    # At margin-floor price 0.71, planned count 27.88 (WC $19.9958, inside the cap).
    # Read-back returns 27.89: one cent-contract over the plan -> delete-on-breach must fire.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "27.89"})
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
    # Read-back exactly at the planned 27.88 (at margin-floor price 0.71) -> verified, quote stands.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "27.88"})
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t,
        armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    d = eng.process_rfq(_named_basket_rfq("rfq-rb-exact"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert t.deleted == []
    assert eng.integrity_halted is False
    rq = eng.ledger.get_quote_row("q:rfq-rb-exact")
    assert rq["readback_count"] == 2788
    assert float(rq["c_bound"]) == pytest.approx(27.88)
    eng.ledger.close()
    j.close()
