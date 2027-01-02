"""Branch B $25 canary tests for OPS-226 S2 (Luc's order, Jan 1, 2027,
19:03 CT; Neon ruling RUL-20261231-s2-tfresh-canary-coupling).

The $25 canary keeps the standing $25.00 per-quote cap and adds
max_in_flight_canary_quotes = 1: at most one canary quote may be
active/sent at once until one venue-confirmed send (HTTP 201 +
read-back verified + reserve trued up) clears the canary, after which
the in-flight limit lapses.
"""

from __future__ import annotations

import pytest

from engine import ENABLE_ENV_FLAG
from journal import Journal
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE
from s2_engine import CANARY_IN_FLIGHT, S2Engine
from s2_risk import bound_contracts

NOW = 1798300000.0


class _FakeTransport:
    def __init__(self, readback_fn):
        self.readback_fn = readback_fn
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return self.readback_fn(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono=None):
        pass


def _rfq(rfq_id: str, *, target_cost: float = 10.0) -> S2RFQInput:
    return S2RFQInput(
        rfq_id=rfq_id,
        market_ticker="KXMVECROSS-S2",
        legs=(
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ),
        target_cost_dollars=target_cost,
    )


def _canary25_cfg() -> S2Config:
    return S2Config(
        require_probe_confirmation=False,
        per_quote_cap=25.00,
        canary_max_in_flight=1,
    )


def _engine(tmp_path, transport, cfg=None):
    j = Journal(str(tmp_path / "j.sqlite3"))
    eng = S2Engine(
        j,
        cfg=cfg if cfg is not None else _canary25_cfg(),
        transport=transport,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    return j, eng


def test_canary_max_in_flight_must_be_positive():
    with pytest.raises(ValueError):
        S2Config(canary_max_in_flight=0)


def test_existing_reserved_quote_blocks_second_canary_send(tmp_path):
    # Read-back would succeed, but the gate fires before any send.
    t = _FakeTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    j, eng = _engine(tmp_path, t)
    try:
        ok, reason, *_ = eng.ledger.check_and_reserve(
            quote_id="q:other",
            rfq_id="rfq-other",
            shape="target_cost",
            T_or_C=10.0,
            price=0.65,
            games=("nba:2026-12-26:CHI@MIA", "nba:2026-12-26:POR@BOS"),
            event_date="2026-12-26",
            now=NOW,
        )
        assert ok, reason
        d = eng.process_rfq(_rfq("rfq-blocked"), snapshot_ts=NOW, now=NOW)
        assert d.action == S2_ABSTAIN
        assert d.reason == CANARY_IN_FLIGHT
        assert t.sent == []
        evs = j._c.execute(
            "SELECT COUNT(*) FROM events WHERE kind = 's2_canary_in_flight_abstain'"
        ).fetchone()[0]
        assert evs == 1
    finally:
        eng.ledger.close()
        j.close()


def test_no_canary_limit_means_reserved_quote_does_not_block(tmp_path):
    t = _FakeTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    j, eng = _engine(
        tmp_path, t, cfg=S2Config(require_probe_confirmation=False, per_quote_cap=25.00)
    )
    try:
        ok, reason, *_ = eng.ledger.check_and_reserve(
            quote_id="q:other",
            rfq_id="rfq-other",
            shape="target_cost",
            T_or_C=10.0,
            price=0.65,
            games=("nba:2026-12-26:CHI@MIA", "nba:2026-12-26:POR@BOS"),
            event_date="2026-12-26",
            now=NOW,
        )
        assert ok, reason
        d = eng.process_rfq(_rfq("rfq-free"), snapshot_ts=NOW, now=NOW)
        assert d.action == S2_QUOTE
        assert len(t.sent) == 1
    finally:
        eng.ledger.close()
        j.close()


def test_confirmed_send_clears_canary_and_limit_lapses(tmp_path):
    t = _FakeTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    j, eng = _engine(tmp_path, t)
    marker = tmp_path / "canary_25usd.active"
    marker.write_text("canary\n", encoding="utf-8")
    try:
        d1 = eng.process_rfq(_rfq("rfq-first"), snapshot_ts=NOW, now=NOW)
        assert d1.action == S2_QUOTE
        assert eng._canary_cleared is True
        # The clearing send removes the marker so a restart also runs clear.
        assert not marker.exists()
        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_canary_outcome'"
        ).fetchall()
        assert len(evs) == 1
        # Limit lapsed: a second send proceeds even while the first
        # quote's reservation is still open.
        d2 = eng.process_rfq(_rfq("rfq-second"), snapshot_ts=NOW, now=NOW)
        assert d2.action == S2_QUOTE
        assert len(t.sent) == 2
    finally:
        eng.ledger.close()
        j.close()


def test_canary25_bound_admits_basket_over_five_dollar_cap(tmp_path):
    # At price 0.63, a $14 target-cost basket has worst case ~$24.15:
    # it cap-abstains under the $5 canary and must quote under Branch B
    # ($25 bound). Read-back returns the exact ceil2 bound so the
    # reserve true-up matches to the cent.
    holder: dict[str, float] = {}

    def _rb(vid):
        return {"id": vid, "no_contracts_fp": f"{holder['bound']:.2f}"}

    t = _FakeTransport(_rb)
    j, eng = _engine(tmp_path, t)
    try:
        rfq = _rfq("rfq-twenty", target_cost=14.0)
        ev = eng.evaluate_rfq(rfq, snapshot_ts=NOW, now=NOW)
        price = float(ev.decision.quote_price)
        holder["bound"] = bound_contracts(14.0, price)
        d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
        assert d.action == S2_QUOTE
        assert len(t.sent) == 1
        assert eng._canary_cleared is True
    finally:
        eng.ledger.close()
        j.close()
