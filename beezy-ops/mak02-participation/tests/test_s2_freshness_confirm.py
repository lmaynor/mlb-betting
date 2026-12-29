"""Tests for S2 send-boundary freshness guard (snapshot data age & leg staleness)
and monotonic confirm-deadline discipline.
"""

from __future__ import annotations

import json
import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CONFIRMED, Q_DECLINED, Q_SENT, Q_UNSENT
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE
from s2_engine import (
    SEND_FRESHNESS_ABORTED,
    S2Engine,
    S2SendFreshnessError,
    S2TransportGuard,
)
from s2_runner import S2Runner

NOW = 1798300000.0


class _RecordingTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return {"id": venue_quote_id, "no_contracts_fp": "10.00"}

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def _cfg() -> S2Config:
    return S2Config(require_probe_confirmation=False)


def test_leg_crossing_600s_between_decision_and_send_aborts_unsent(tmp_path):
    # Clock returns NOW at decision entry, then advances +2s at the send-boundary re-read!
    # Leg source_ts is NOW - 599.0: passes 600s at decision (599 <= 600), crosses at send (601 > 600).
    times = iter([NOW, NOW + 2.0])
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: next(times, NOW + 2.0),
    )

    rfq = S2RFQInput(
        "rfq-boundary",
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW - 599.0, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW - 10.0, NOW + 3600, "pregame", n_books=3),
        ),
        target_cost_dollars=5.0,
    )
    # snapshot_ts = NOW + 1.9 so snapshot latency stays <= 250ms while leg age crosses 600s!
    # Pass now=None so cur_now reads NOW from clock, then send_now re-reads NOW + 2.0.
    d = eng.process_rfq(rfq, snapshot_ts=NOW + 1.9)
    assert d.action == S2_ABSTAIN
    assert d.reason == SEND_FRESHNESS_ABORTED
    assert t.sent == []  # Venue never called!
    assert j.get_quote("q:rfq-boundary")["state"] == Q_UNSENT
    assert eng.ledger.snapshot(NOW + 2.0)["concurrent_wc"] == 0.0
    evs = j._c.execute("SELECT payload_json FROM events WHERE kind = 's2_send_freshness_aborted'").fetchall()
    assert len(evs) == 1
    assert json.loads(evs[0]["payload_json"])["oldest_constituent_age_s"] > 600.0
    eng.ledger.close()
    j.close()


def test_snapshot_assembly_latency_no_longer_gates_send(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    rfq = S2RFQInput(
        "rfq-asm-lag",
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW - 120.0, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW - 300.0, NOW + 3600, "pregame", n_books=3),
        ),
        target_cost_dollars=10.0,
    )
    d = eng.process_rfq(rfq, snapshot_ts=NOW - 5.0, now=NOW)
    assert d.action == S2_QUOTE
    assert len(t.sent) == 1
    evs = j._c.execute("SELECT payload_json FROM events WHERE kind = 's2_send_freshness_ok'").fetchall()
    assert len(evs) == 1
    payload = json.loads(evs[0]["payload_json"])
    assert payload["snapshot_data_age_s"] == pytest.approx(120.0, abs=0.01)
    assert payload["snapshot_data_max_age_s"] == 500.0
    eng.ledger.close()
    j.close()


def test_stale_snapshot_data_at_send_aborts_unsent(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    rfq = S2RFQInput(
        "rfq-snap-stale",
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW - 550.0, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW - 580.0, NOW + 3600, "pregame", n_books=3),
        ),
        target_cost_dollars=5.0,
    )
    d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
    assert d.reason == SEND_FRESHNESS_ABORTED
    assert t.sent == []
    assert j.get_quote("q:rfq-snap-stale")["state"] == Q_UNSENT
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] == 0.0
    evs = j._c.execute("SELECT payload_json FROM events WHERE kind = 's2_send_freshness_aborted'").fetchall()
    assert len(evs) == 1
    payload = json.loads(evs[0]["payload_json"])
    assert payload["detail"].startswith("snapshot_data_age_")
    assert payload["snapshot_data_age_s"] == pytest.approx(550.0, abs=0.01)
    eng.ledger.close()
    j.close()


class _StubBaseTransport:
    def __init__(self):
        self.calls: list[tuple[str, str, str]] = []

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.calls.append((rfq_id, yes_bid, no_bid))
        return "vq-x", 1.0


def test_transport_guard_rejects_stale_snapshot_data():
    base = _StubBaseTransport()
    guard = S2TransportGuard(base, cfg=_cfg(), clock=lambda: NOW)
    with pytest.raises(S2SendFreshnessError):
        guard.send_quote(
            "r1",
            "0.0000",
            "0.5000",
            constituent_timestamps=[NOW - 550.0, NOW - 580.0],
            snapshot_ts=NOW,
        )
    assert base.calls == []


def test_transport_guard_ignores_assembly_snapshot_ts():
    base = _StubBaseTransport()
    guard = S2TransportGuard(base, cfg=_cfg(), clock=lambda: NOW)
    res = guard.send_quote(
        "r2",
        "0.0000",
        "0.5000",
        constituent_timestamps=[NOW - 550.0, NOW - 120.0],
        snapshot_ts=NOW - 3600.0,
    )
    assert res == ("vq-x", 1.0)
    assert base.calls == [("r2", "0.0000", "0.5000")]


def test_transport_guard_rejects_empty_constituents():
    base = _StubBaseTransport()
    guard = S2TransportGuard(base, cfg=_cfg(), clock=lambda: NOW)
    with pytest.raises(S2SendFreshnessError):
        guard.send_quote(
            "r3",
            "0.0000",
            "0.5000",
            constituent_timestamps=[],
            snapshot_ts=NOW,
        )
    assert base.calls == []


def test_confirm_deadline_expiring_during_hook_work_declines_before_confirm_call(tmp_path):
    # Monotonic clock is 100.0 at accept entry, then 103.1 immediately before confirm_quote (> 3.0s)
    mono_vals = iter([100.0, 103.1])
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
        mono_clock=lambda: next(mono_vals, 103.1),
    )

    rfq = S2RFQInput(
        "rfq-confirm-late",
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ),
        # $10 budget: venue-derived bound at 0.65 is 15.01, so the fake
        # venue's 10.00 readback verifies (Amendment 1).
        target_cost_dollars=10.0,
    )
    d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    assert j.get_quote("q:rfq-confirm-late")["state"] == "acked"

    accept_m = next(mono_vals)  # 100.0
    out = eng.on_quote_accepted(
        "q:rfq-confirm-late", "no", 0.65, True, True, now=NOW + 1.0, accept_mono=accept_m
    )
    assert out == "DECLINED"
    assert t.confirmed == []
    assert j.get_quote("q:rfq-confirm-late")["state"] == Q_DECLINED
    # R3 (c2): the decline reservation is held; this fake's venue lookup
    # returns no terminal status, so the hold processor fails closed and
    # the reservation stays held (never released without venue evidence).
    assert eng.ledger.snapshot(NOW + 1.0)["concurrent_wc"] > 0.0
    eng._process_decline_holds(NOW + 1.0)
    assert eng.ledger.snapshot(NOW + 1.0)["concurrent_wc"] > 0.0
    evs = j._c.execute("SELECT kind FROM events WHERE kind = 's2_confirm_deadline_expired'").fetchall()
    assert len(evs) == 1
    eng.ledger.close()
    j.close()


def test_last_look_adverse_move_declines_via_runner_and_cap_never_declines(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    rows = []
    for tk, p, ev in (
        ("L1", 0.70, "nba:2026-12-26-CHI-MIA"),
        ("L2", 0.50, "nba:2026-12-26-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False})
    tape_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    tape = TapeConsensus(str(tape_path))

    cur_now = [NOW]
    mono_now = [500.0]
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", NOW + 3600, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", NOW + 3600, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )

    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: cur_now[0], mono_clock=lambda: mono_now[0],
    )
    runner = S2Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: snap, transport=t,
        s2_cfg=_cfg(), clock=lambda: cur_now[0], mono_clock=lambda: mono_now[0],
    )

    # Quote two RFQs on different games? First RFQ moves adversely (>1.5c) at confirm
    msg1 = {
        "id": "rfq-adv",
        "market_ticker": "MVE",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "L1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "L2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
    }
    d1 = runner.on_rfq_created(msg1, received_ts=NOW)
    assert d1.action == S2_QUOTE

    # Append adverse move on L1 (p_yes rises from 0.70 to 0.72 -> +2.0c > 1.5c adverse to NO)
    cur_now[0] = NOW + 1.0
    mono_now[0] = 501.0
    with open(tape_path, "a") as fh:
        for book in ("dk", "fd", "mgm"):
            fh.write(json.dumps({"tk": "L1", "book": book, "side": "yes", "prob": 0.72, "t": NOW + 1.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False}) + "\n")
            fh.write(json.dumps({"tk": "L1", "book": book, "side": "no", "prob": 0.28, "t": NOW + 1.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False}) + "\n")
            fh.write(json.dumps({"tk": "L2", "book": book, "side": "yes", "prob": 0.50, "t": NOW + 1.0, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False}) + "\n")
            fh.write(json.dumps({"tk": "L2", "book": book, "side": "no", "prob": 0.50, "t": NOW + 1.0, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False}) + "\n")
    tape.poll()

    res1 = runner.handle_event(
        "quote_accepted",
        {"quote_id": "vq-rfq-adv", "accepted_side": "no"},
        received_ts=NOW + 1.0,
        receipt_mono=mono_now[0],
    )
    assert res1 == "DECLINED"
    assert t.confirmed == []

    # Second quote: even if cap is near full, clean last-look ALWAYS confirms (caps never decline)
    d2 = runner.on_rfq_created({**msg1, "id": "rfq-clean"}, received_ts=NOW + 1.0)
    assert d2.action == S2_QUOTE
    res2 = runner.handle_event(
        "quote_accepted",
        {"quote_id": "vq-rfq-clean", "accepted_side": "no"},
        received_ts=NOW + 1.0,
        receipt_mono=mono_now[0],
    )
    assert res2 == "CONFIRMED"
    assert t.confirmed == [("vq-rfq-clean", "rfq-clean")]
    assert j.get_quote("q:rfq-clean")["state"] == Q_CONFIRMED

    eng.ledger.close()
    j.close()
