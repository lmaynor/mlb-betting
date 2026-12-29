"""Tests for OPS-226 Amendment 1 (Dec 26, 2026): venue-derived count as the
bound basis for S2's $25 per-quote cap.

Luc's decision (Dec 26, 2026, 19:04 CT) replaced the planning estimator
(Neon's `ceil(T / (1 - p))`) with the venue's own derivation as measured by
the Kalshi demo probe (`KALSHI-DEMO-PROBE-2026-12-26.md`): the fee-inclusive
fit `trunc2(T / (p + 0.07 * p * (1 - p)))`, with the fee term floored at the
probe's flat $0.01/contract reserve shape. The $25 cap, the worst-case
expression, and the read-back + delete-on-breach enforcement are unchanged.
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


def test_probe_requester_seat_cells_reproduce_exactly():
    # Probe Q1 requester-seat executions against our account's percentage-fee
    # reserve: $10 at counter 0.45 executed 21.39; $5 executed 10.69.
    assert venue_derived_count(10.0, 0.45) == 21.39
    assert venue_derived_count(5.0, 0.45) == 10.69
    # The probe's one soft cell read back 0.01 BELOW the formula, never above:
    # where the percentage reserve dominates (p in [0.171, 0.829] band region),
    # the estimator must sit within one cent-contract under the venue's fit.
    for target in (5.0, 10.0, 20.0, 25.0):
        for price in (0.45, 0.55, 0.65, 0.73, 0.78):
            est = venue_derived_count(target, price)
            exact = target / (price + 0.07 * price * (1.0 - price))
            assert est <= exact + 1e-9
            assert est > exact - 0.011
    # Where the flat $0.01 reserve dominates (e.g. p=0.90), the estimator is
    # deliberately MORE conservative than the percentage formula, never less.
    assert venue_derived_count(10.0, 0.90) <= 10.0 / (0.90 + 0.07 * 0.90 * 0.10)


def test_tonights_closest_basket_named_case():
    # Dec 26, 2026 first-take basket: MEM yes + DAL yes + ORL yes legs,
    # fair NO 0.7275 -> quote 0.73, target cost $20, ~25 minutes out.
    # Superseded estimator: 75 contracts, $55.78 worst case -> cap abstain.
    # Venue-derived basis: 26.88 contracts, $19.9933 worst case -> inside cap.
    assert bound_contracts(20.0, 0.73) == 26.88
    assert worst_case(26.88, 0.73) == pytest.approx(19.9933, abs=1e-4)

    ok, c_bound, wc = pre_quote_check("target_cost", 20.0, 0.73)
    assert ok is True
    assert c_bound == 26.88
    assert wc == pytest.approx(19.9933, abs=1e-4)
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
    assert d.c_bound == 27.60
    assert d.worst_case == pytest.approx(19.9938, abs=1e-4)


def test_envelope_scope_worked_points_recomputed():
    # OPS-223-S2-ENVELOPE-SCOPE-2026-12-25.md points under the new basis
    # (old basis in parentheses): the venue count sizes WC to the budget.
    ok, c, wc = pre_quote_check("target_cost", 10.0, 0.65)   # was 29 / $19.3119
    assert ok is True and c == 15.01
    assert wc == pytest.approx(9.9956, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.78)    # was 23 / ~$18.22
    assert ok is True and c == 6.31
    assert wc == pytest.approx(4.9976, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.65)    # was 15 / ~$9.99
    assert ok is True and c == 7.50
    assert wc == pytest.approx(4.9945, abs=1e-4)


def test_venue_derived_worst_case_over_cap_still_abstains():
    # Same price as tonight's basket, bigger budget: the venue basis is not a
    # rubber stamp. T=$30 at p=0.73 -> 40.33 contracts, WC $29.9974 > $25.
    ok, c_bound, wc = pre_quote_check("target_cost", 30.0, 0.73)
    assert ok is False
    assert c_bound == 40.33
    assert wc == pytest.approx(29.9974, abs=1e-4)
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
    # At margin-floor price 0.71, planned count 27.60 (WC $19.9938, inside the cap).
    # Read-back returns 27.61: one cent-contract over the plan -> delete-on-breach must fire.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "27.61"})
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
    # Read-back exactly at the planned 27.60 (at margin-floor price 0.71) -> verified, quote stands.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "27.60"})
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t,
        armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    d = eng.process_rfq(_named_basket_rfq("rfq-rb-exact"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert t.deleted == []
    assert eng.integrity_halted is False
    rq = eng.ledger.get_quote_row("q:rfq-rb-exact")
    assert rq["readback_count"] == 2760
    assert float(rq["c_bound"]) == pytest.approx(27.60)
    eng.ledger.close()
    j.close()
