"""Tests for OPS-226 Step 0 amendment (RUL-20261231-s2-readback-restart Q2):
the fee-schedule-free fractional upper bound `ceil2(T / (1 - p))` as the
bound basis for S2's $25 per-quote cap.

Ruling Q2 replaces the Dec 31 dual-fee-schedule estimator (303d3c3) with the
single fee-schedule-free upper bound `ceil2(T / (1 - p))` in exact Decimal
arithmetic (`ROUND_CEILING` to 0.01 contracts), unified across fee-inclusive
and fee-exclusive target-cost RFQs. The $25 cap, the worst-case expression,
and the read-back + delete-on-breach enforcement are unchanged.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, ROUND_DOWN
import pytest

from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CANCEL_PENDING
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE, decide_s2
from s2_engine import READBACK_BREACH, S2Engine
from s2_risk import bound_contracts, pre_quote_check, venue_derived_count, worst_case

NOW = 1798300000.0  # 2026-12-26


def test_verified_maker_derivation_cells():
    # Fee-schedule-free upper bound ceil2(T / (1 - p)) per RUL-20261231-s2-readback-restart Q2.
    # Sanity cells (identical with excludes_fees=True or any fee_rate):
    assert bound_contracts(1.0, 0.69) == 3.23  # Dec 31 live cell: venue read back 3.07
    assert bound_contracts(10.0, 0.55) == 22.23
    assert bound_contracts(5.0, 0.55) == 11.12
    assert bound_contracts(10.0, 0.65) == 28.58
    assert bound_contracts(10.0, 0.78) == 45.46

    for args in [(1.0, 0.69), (10.0, 0.55), (5.0, 0.55), (10.0, 0.65), (10.0, 0.78)]:
        assert venue_derived_count(*args) == bound_contracts(*args)
        assert bound_contracts(*args, excludes_fees=True) == bound_contracts(*args)
        assert bound_contracts(*args, fee_rate=0.0) == bound_contracts(*args)
        assert bound_contracts(*args, fee_rate=0.035) == bound_contracts(*args)

    for target in (5.0, 10.0, 20.0, 25.0):
        for price in (0.45, 0.55, 0.65, 0.73, 0.78):
            est = venue_derived_count(target, price)
            exact = Decimal(str(target)) / (Decimal("1") - Decimal(str(price)))
            expected = float(exact.quantize(Decimal("0.01"), rounding=ROUND_CEILING))
            assert est == expected
            assert Decimal(str(est)) >= exact
            assert Decimal(str(est)) < exact + Decimal("0.01")


@pytest.mark.parametrize(
    ("seat", "target", "mode", "no_bid", "venue_count"),
    [
        # Dec 26, 2026 probe requester-seat target-cost cells:
        ("requester", 10.0, "incl", 0.55, 21.39),
        ("requester", 5.0, "incl", 0.55, 10.69),
        ("requester", 5.0, "excl", 0.55, 11.11),
        ("requester", 25.0, "excl", 0.55, 55.55),
        ("requester", 25.0, "incl", 0.56, 54.66),
        # Dec 26, 2026 probe maker-seat target-cost cells:
        ("maker", 10.0, "incl", 0.55, 21.73),
        ("maker", 10.0, "incl", 0.65, 27.77),
        ("maker", 10.0, "incl", 0.78, 43.47),
    ],
)
def test_dec26_probe_cells_covered_by_ceil2_bound(seat, target, mode, no_bid, venue_count):
    bound = bound_contracts(target, no_bid, excludes_fees=(mode == "excl"))
    assert venue_count <= bound, f"{seat} cell {(target, mode, no_bid)} exceeded bound {bound}"
    assert venue_count <= target / (1.0 - no_bid)


def test_zero_fee_requester_trunc2_covered():
    # A requester on a 0% fee schedule derives trunc2(T / (1 - p)).
    # On the Dec 31 cell (T=$1.00, no_price=0.69): trunc2(1 / 0.31) = 3.22.
    trunc2_val = float((Decimal("1.0") / (Decimal("1") - Decimal("0.69"))).quantize(Decimal("0.01"), rounding=ROUND_DOWN))
    assert trunc2_val == 3.22
    assert bound_contracts(1.0, 0.69) == 3.23
    assert trunc2_val <= bound_contracts(1.0, 0.69)


def test_tonights_closest_basket_named_case():
    # Dec 26, 2026 first-take basket: MEM yes + DAL yes + ORL yes legs,
    # fair NO 0.7275 -> quote 0.73, target cost $20, ~25 minutes out.
    # Under ceil2(T / (1 - p)): ceil2(20 / 0.27) = 74.08 contracts,
    # WC $54.5895 -> cap abstain pre-send.
    assert bound_contracts(20.0, 0.73) == 74.08
    assert worst_case(74.08, 0.73) == pytest.approx(54.5895, abs=1e-4)

    ok, c_bound, wc = pre_quote_check("target_cost", 20.0, 0.73)
    assert ok is False
    assert c_bound == 74.08
    assert wc == pytest.approx(54.5895, abs=1e-4)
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
    # Counter price 0.29: ceil2(7 / 0.29) = 24.14; WC at our 0.71.
    assert d.c_bound == 24.14
    assert d.worst_case == pytest.approx(17.3134, abs=1e-4)


def test_envelope_scope_worked_points_recomputed():
    # OPS-223-S2-ENVELOPE-SCOPE-2026-12-25.md points under ceil2(T / (1 - p)):
    ok, c, wc = pre_quote_check("target_cost", 10.0, 0.65)
    assert ok is True and c == 28.58
    assert wc == pytest.approx(18.8046, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.78)
    assert ok is True and c == 22.73
    assert wc == pytest.approx(17.8660, abs=1e-4)

    ok, c, wc = pre_quote_check("target_cost", 5.0, 0.65)
    assert ok is True and c == 14.29
    assert wc == pytest.approx(9.4023, abs=1e-4)


def test_venue_derived_worst_case_over_cap_still_abstains():
    # Same price as tonight's basket, bigger budget: the bound is not a
    # rubber stamp. T=$30 at p=0.73 -> ceil2(30 / 0.27) = 111.12 contracts, WC $81.8842 > $25.
    ok, c_bound, wc = pre_quote_check("target_cost", 30.0, 0.73)
    assert ok is False
    assert c_bound == 111.12
    assert wc == pytest.approx(81.8842, abs=1e-4)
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
    # At margin-floor price 0.71, planned count ceil2(7 / 0.29) = 24.14 (WC $17.3134, inside the cap).
    # Read-back returns 24.15: one cent-contract over the plan -> delete-on-breach must fire.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "24.15"})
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
    # Read-back exactly at the planned 24.14 (at margin-floor price 0.71) -> verified, quote stands.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "24.14"})
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t,
        armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    d = eng.process_rfq(_named_basket_rfq("rfq-rb-exact"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert t.deleted == []
    assert eng.integrity_halted is False
    rq = eng.ledger.get_quote_row("q:rfq-rb-exact")
    assert rq["readback_count"] == 2414
    assert float(rq["c_bound"]) == pytest.approx(24.14)
    eng.ledger.close()
    j.close()
