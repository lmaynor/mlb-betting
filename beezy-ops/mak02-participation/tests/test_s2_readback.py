"""Tests for S2 read-back-and-delete, execution read-back check, and PROBE_PENDING wrapper."""

from __future__ import annotations

import pytest

from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CANCELLED, Q_CANCEL_PENDING, Q_EXECUTED
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE
from s2_risk import S2RiskLedger, bound_contracts, fee_bound, worst_case
from s2_engine import (
    PROBE_PENDING,
    PROBE_PENDING_MARKERS,
    READBACK_BREACH,
    READBACK_UNAVAILABLE,
    S2Engine,
    S2ProbePendingError,
    S2TransportGuard,
)

NOW = 1798300000.0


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


def _rfq(rfq_id: str, *, target_cost: float = 10.0) -> S2RFQInput:
    # p1=0.70, p2=0.50 -> fair_no = 0.65 -> at $10 budget the venue-derived
    # count (Amendment 1) is 15.01, WC=9.9956
    return S2RFQInput(
        rfq_id=rfq_id,
        market_ticker="KXMVECROSS-S2",
        legs=(
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ),
        target_cost_dollars=target_cost,
    )


def _cfg() -> S2Config:
    return S2Config(require_probe_confirmation=False)


def test_probe_markers_resolved_default_arm_not_refused(tmp_path):
    assert PROBE_PENDING is False
    assert PROBE_PENDING_MARKERS == {}
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "28.00"})
    eng = S2Engine(j, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    assert eng.armed is True
    evs = j._c.execute("SELECT kind FROM events WHERE kind = 's2_arm_refused_probe_pending'").fetchall()
    assert len(evs) == 0
    eng.ledger.close()
    j.close()


def test_transport_guard_wraps_client_get_quote(tmp_path):
    class _StubClient:
        def __init__(self):
            self.calls = []

        def request(self, method, path, body=None, **kw):
            self.calls.append((method, path))
            return {"quote": {"id": "vq-1", "no_contracts_fp": "15.00"}}

    class _BaseTransport:
        def __init__(self):
            self.client = _StubClient()
            self.last_429 = None

        def send_quote(self, rfq_id, y, n):
            return "vq-1", 1.0

        def delete_quote(self, vid):
            pass

        def confirm_quote(self, vid, rid):
            pass

    guard = S2TransportGuard(_BaseTransport(), clock=lambda: NOW)
    assert guard.probe_pending is False
    assert guard.known_unknowns == ["maker_fee_schedule"]
    rb = guard.get_quote("vq-1")
    assert rb == {"id": "vq-1", "no_contracts_fp": "15.00"}


def test_readback_breach_deletes_quote_and_trips_integrity_halt(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    # Venue-derived bound = 15.01; venue returns 40 (> bound AND WC > $25)
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "40.00"})
    eng = S2Engine(j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)

    d = eng.process_rfq(_rfq("rfq-breach", target_cost=10.0), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_ABSTAIN
    assert d.reason == READBACK_BREACH
    assert "vq-rfq-breach" in t.deleted
    # Exposure is preserved in Q_CANCEL_PENDING until terminal venue evidence!
    assert j.get_quote("q:rfq-breach")["state"] == Q_CANCEL_PENDING
    assert eng.integrity_halted is True
    assert j.killed is True
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] > 0.0

    # Once venue confirms terminal cancelled status, recovery releases exposure
    t.readback_fn = lambda vid: {"id": vid, "status": "cancelled", "no_contracts_fp": "40.00"}
    eng.recovery_sweep(now=NOW + 0.5)
    assert j.get_quote("q:rfq-breach")["state"] == Q_CANCELLED
    assert eng.ledger.snapshot(NOW + 0.5)["concurrent_wc"] == 0.0

    # Integrity halt blocks further sends until operator clears it
    d_blocked = eng.process_rfq(_rfq("rfq-after-halt"), snapshot_ts=NOW, now=NOW)
    assert d_blocked.action == S2_ABSTAIN
    assert len(t.sent) == 1

    # Operator clearance recorded in journal
    eng.clear_integrity_halt("luc", "verified test", now=NOW + 1.0)
    assert eng.integrity_halted is False
    evs = j._c.execute("SELECT kind FROM events WHERE kind = 's2_integrity_halt_cleared'").fetchall()
    assert len(evs) == 1

    eng.ledger.close()
    j.close()


def test_readback_unavailable_deletes_quote_and_never_rests(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))

    # Case 1: get_quote raises
    def _boom(_vid):
        raise TimeoutError("venue get_quote timeout")

    t = _FakeReadbackTransport(_boom)
    eng = S2Engine(j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)

    d = eng.process_rfq(_rfq("rfq-unavail-1"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_ABSTAIN
    assert d.reason == READBACK_UNAVAILABLE
    assert t.deleted == ["vq-rfq-unavail-1"]
    assert j.get_quote("q:rfq-unavail-1")["state"] == Q_CANCEL_PENDING
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] > 0.0
    assert eng.integrity_halted is False  # deleted cleanly, recorded READBACK_UNAVAILABLE

    # Case 2: get_quote returns dict missing no_contracts_fp
    t.readback_fn = lambda vid: {"id": vid, "status": "open"}
    d2 = eng.process_rfq(_rfq("rfq-unavail-2"), snapshot_ts=NOW, now=NOW)
    assert d2.reason == READBACK_UNAVAILABLE
    assert "vq-rfq-unavail-2" in t.deleted
    assert j.get_quote("q:rfq-unavail-2")["state"] == Q_CANCEL_PENDING

    # Terminal venue confirmation releases both
    t.readback_fn = lambda vid: {"id": vid, "status": "cancelled"}
    eng.recovery_sweep(now=NOW + 0.5)
    assert j.get_quote("q:rfq-unavail-1")["state"] == Q_CANCELLED
    assert j.get_quote("q:rfq-unavail-2")["state"] == Q_CANCELLED
    assert eng.ledger.snapshot(NOW + 0.5)["concurrent_wc"] == 0.0

    eng.ledger.close()
    j.close()


def test_executed_count_above_readback_triggers_integrity_halt(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    # Read-back verified 15.00 contracts (<= venue-derived bound 15.01)
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    eng = S2Engine(j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)

    d = eng.process_rfq(_rfq("rfq-over-exec"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    res = eng.on_execution("q:rfq-over-exec", "vx-1", "no", 0.65, 16.0, 0.25, now=NOW + 1)
    assert res == "STOP_EXECUTED_OVER_READBACK"
    assert eng.integrity_halted is True
    assert j.killed is True
    eng.ledger.close()
    j.close()


def test_normal_path_books_fill_at_executed_count(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    # At margin-floor price 0.63 (fair_no=0.65, verified 0.035 maker fee):
    # venue-derived bound = trunc2(10 / (0.63 + 0.035*0.63*0.37)) = 15.67,
    # read-back = 15.00, executed = 14.0 (< read-back), fee_bound = 0.1143
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, mono_clock=lambda: 100.2,
    )

    d = eng.process_rfq(_rfq("rfq-ok"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert d.quote_price == pytest.approx(0.63)
    assert eng.on_quote_accepted("q:rfq-ok", "no", 0.65, True, True, now=NOW + 0.5, receipt_mono=100.0) == "CONFIRMED"
    pos_id = eng.on_execution("q:rfq-ok", "vx-ok", "no", 0.63, 14.0, 0.114, now=NOW + 1.0)
    assert pos_id.startswith("pos:")
    pos = j.get_position(pos_id)
    assert pos["quantity"] == pytest.approx(14.0)
    assert j.get_quote("q:rfq-ok")["state"] == Q_EXECUTED

    snap = eng.ledger.snapshot(NOW + 1.0)
    expected_wc = round(14.0 * 0.63 + 0.114, 4)
    assert snap["concurrent_wc"] == pytest.approx(expected_wc)
    assert snap["fills_today"] == 1
    assert eng.integrity_halted is False
    eng.ledger.close()
    j.close()


def test_live_breach_cell_2026_12_31_readback_now_verifies(tmp_path):
    # Regression for the Dec 31, 2026 live integrity halt (OPS-226): RFQ
    # 4fc6fb7a-889c-4475-8a61-5a95e2137573, T=$1.00, legs MIA@OKC (p_yes
    # 0.5499045801526717) + NYK@PHX (p_yes 0.5173277355933679) -> fair_no
    # 0.715519108757197, quote price 0.69. The venue read back 3.07 (its
    # counter-price derivation: trunc2(1 / (0.31 + 0.07*0.31*0.69)) = 3.07).
    # Under the ruled ceil2(T / (1 - p)) bound (3.23), the 3.07 read-back
    # verifies, the quote stands, and the ledger reservation trues up to 3.07.
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "3.07"})
    eng = S2Engine(j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    rfq = S2RFQInput(
        rfq_id="rfq-live-20261231",
        market_ticker="KXMVECROSS-S2",
        legs=(
            S2LegInput("KXNBAGAME-26DEC31MIAOKC-OKC", "yes", "nba", "nba:2026-12-31:MIA@OKC", 0.5499045801526717, NOW, NOW + 3600, "pregame", n_books=4),
            S2LegInput("KXNBAGAME-26DEC31NYKPHX-NYK", "yes", "nba", "nba:2026-12-31:NYK@PHX", 0.5173277355933679, NOW, NOW + 3600, "pregame", n_books=14),
        ),
        target_cost_dollars=1.0,
    )
    d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert d.quote_price == pytest.approx(0.69)
    assert d.c_bound == pytest.approx(3.23)
    assert t.deleted == []
    assert eng.integrity_halted is False
    rq = eng.ledger.get_quote_row("q:rfq-live-20261231")
    assert rq["readback_count"] == 307
    assert rq["reserved_wc"] == pytest.approx(worst_case(3.07, 0.69, cfg=_cfg()))
    assert rq["reserved_fee"] == pytest.approx(fee_bound(3.07, 0.69, cfg=_cfg()))
    eng.ledger.close()
    j.close()


def test_zero_fee_requester_cell_2026_12_31_readback_verifies(tmp_path):
    # A requester on a 0% fee schedule derives trunc2(T / (1 - p)); on the
    # Dec 31 cell (T=$1.00, no_price=0.69) that is trunc2(1 / 0.31) = 3.22.
    # Under ceil2(1 / 0.31) = 3.23, a "3.22" read-back verifies with no breach/halt.
    assert 3.22 <= bound_contracts(1.0, 0.69) == 3.23
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "3.22"})
    eng = S2Engine(j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    rfq = S2RFQInput(
        rfq_id="rfq-zero-fee-20261231",
        market_ticker="KXMVECROSS-S2",
        legs=(
            S2LegInput("KXNBAGAME-26DEC31MIAOKC-OKC", "yes", "nba", "nba:2026-12-31:MIA@OKC", 0.5499045801526717, NOW, NOW + 3600, "pregame", n_books=4),
            S2LegInput("KXNBAGAME-26DEC31NYKPHX-NYK", "yes", "nba", "nba:2026-12-31:NYK@PHX", 0.5173277355933679, NOW, NOW + 3600, "pregame", n_books=14),
        ),
        target_cost_dollars=1.0,
    )
    d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert d.quote_price == pytest.approx(0.69)
    assert d.c_bound == pytest.approx(3.23)
    assert t.deleted == []
    assert eng.integrity_halted is False
    rq = eng.ledger.get_quote_row("q:rfq-zero-fee-20261231")
    assert rq["readback_count"] == 322
    assert rq["reserved_wc"] == pytest.approx(worst_case(3.22, 0.69, cfg=_cfg()))
    assert rq["reserved_fee"] == pytest.approx(fee_bound(3.22, 0.69, cfg=_cfg()))
    eng.ledger.close()
    j.close()


def test_record_readback_trues_up_reserved_fee_and_wc(tmp_path):
    # Two-stage reserve contract (RUL-20261231-s2-readback-restart Q2):
    # 1. Pre-send reserves locally on bound_contracts = ceil2(T / (1 - p)) = 3.23.
    # 2. record_readback(quote_id, 307) trues reserved_wc & reserved_fee down to 3.07.
    ledger = S2RiskLedger(str(tmp_path / "risk.sqlite3"), cfg=_cfg())
    try:
        allowed, reason, c_bound, res_fee, res_wc = ledger.check_and_reserve(
            quote_id="q-trueup",
            rfq_id="rfq-trueup",
            shape="target_cost",
            T_or_C=1.0,
            price=0.69,
            games=("nba:2026-12-31:MIA@OKC", "nba:2026-12-31:NYK@PHX"),
            event_date="2026-12-31",
            now=NOW,
        )
        assert allowed is True and reason == ""
        assert c_bound == 3.23
        assert res_wc == pytest.approx(worst_case(3.23, 0.69, cfg=_cfg()))
        assert res_fee == pytest.approx(fee_bound(3.23, 0.69, cfg=_cfg()))

        ledger.record_readback("q-trueup", 307, now=NOW + 1.0)
        row = ledger.get_quote_row("q-trueup")
        assert row is not None
        assert row["readback_count"] == 307
        assert row["reserved_wc"] == pytest.approx(worst_case(3.07, 0.69, cfg=_cfg()))
        assert row["reserved_fee"] == pytest.approx(fee_bound(3.07, 0.69, cfg=_cfg()))

        # Missing quote row must not raise (0 rows affected).
        ledger.record_readback("q-nonexistent", 307, now=NOW + 2.0)
    finally:
        ledger.close()


def test_over_cap_readback_still_deletes_and_halts_on_ceil2_basis(tmp_path):
    # Regression (e): even when pre-send planning is inside a tight cap or
    # a read-back count is returned whose worst case exceeds per_quote_cap,
    # _verify_readback_or_delete must still delete the quote and trip integrity halt.
    j = Journal(str(tmp_path / "j.sqlite3"))
    # Canary cap = $5.00. T=$2.00 at quote_price=0.63 -> ceil2(2 / 0.37) = 5.41,
    # WC(5.41, 0.63) = $3.4525 <= $5.00 (pre-send passes).
    # Venue read-back "8.00" -> WC(8.00, 0.63) = $5.1053 > $5.00 cap -> DELETE + halt.
    cfg = S2Config(require_probe_confirmation=False, per_quote_cap=5.00)
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "8.00"})
    eng = S2Engine(j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)

    d = eng.process_rfq(_rfq("rfq-over-cap-rb", target_cost=2.0), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_ABSTAIN
    assert d.reason == READBACK_BREACH
    assert "vq-rfq-over-cap-rb" in t.deleted
    assert j.get_quote("q:rfq-over-cap-rb")["state"] == Q_CANCEL_PENDING
    assert eng.integrity_halted is True
    assert j.killed is True
    eng.ledger.close()
    j.close()
