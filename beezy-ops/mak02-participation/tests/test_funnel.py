"""Tests for funnel.FunnelStore, TapeConsensus.leg_detail, and runner funnel hooks."""

from __future__ import annotations

import json
import os
import sqlite3
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                           # noqa: E402
from consensus_tape import TapeConsensus                           # noqa: E402
from engine import ENABLE_ENV_FLAG, Engine                         # noqa: E402
from funnel import (                                               # noqa: E402
    FunnelStore, FunnelWriter, band_hypothetical, cross_game_flag,
    quantity_status_for, tts_bin,
)
from journal import Journal                                        # noqa: E402
from mlb.execution.kalshi.espn_tipoff import (                     # noqa: E402
    GameState, GameStateSnapshot,
)
from runner import ParticipationRunner                             # noqa: E402

NOW = 1798066800.0
TIP = NOW + 1800.0


def _live_rfq_id(prefix: str, cfg: cand.CandidateConfig | None = None) -> str:
    cfg = cfg or cand.CandidateConfig()
    for i in range(100):
        rid = f"{prefix}-{i}"
        if cand.split_arm(rid, cfg) == "live":
            return rid
    raise AssertionError("no live rfq_id found")


class _FakeTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        self.confirmed.append((venue_quote_id, rfq_id))


def _write_tape(path, source_ts: float, p1: float = 0.50, p2: float = 0.50, books=("dk", "fd")):
    rows = []
    for tk, p, ev in (
        ("LEG1", p1, "nba:2026-12-23-CHI-MIA"),
        ("LEG2", p2, "nba:2026-12-23-POR-BOS"),
    ):
        for book in books:
            rows.append({
                "tk": tk, "book": book, "side": "yes", "prob": p,
                "t": source_ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
            rows.append({
                "tk": tk, "book": book, "side": "no", "prob": 1.0 - p,
                "t": source_ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _espn_snap() -> GameStateSnapshot:
    return GameStateSnapshot(
        games={
            "nba:2026-12-23:CHI@MIA": GameState(
                "nba:2026-12-23:CHI@MIA", "e1", TIP, "pre", "STATUS_SCHEDULED", "MIA", "CHI"
            ),
            "nba:2026-12-23:POR@BOS": GameState(
                "nba:2026-12-23:POR@BOS", "e2", TIP, "pre", "STATUS_SCHEDULED", "BOS", "POR"
            ),
        },
        fetched_at=NOW,
    )


def _rfq_msg(rfq_id: str, *, contracts: str | None = "1.00", event_prefix: str = "KXNBAGAME") -> dict:
    msg = {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-TEST",
        "mve_selected_legs": [
            {"event_ticker": f"{event_prefix}-26DEC23CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": f"{event_prefix}-26DEC23PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
    }
    if contracts is not None:
        msg["contracts_fp"] = contracts
    return msg


def test_store_record_update_sample_delete_round_trip(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    rec = {
        "rfq_id": "r1",
        "first_seen_ts": 1000.0,
        "received_ts": 999.9,
        "market_ticker": "MKT1",
        "contracts_raw": 1.0,
        "resolved_quantity": 1.0,
        "quantity_status": "resolved",
        "leg_count": 2,
        "legs_json": json.dumps([
            {"event_ticker": "KXNBAGAME-A", "market_ticker": "L1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-B", "market_ticker": "L2", "side": "yes"},
        ]),
        "game_keys_json": json.dumps(["nba:2026-12-23:CHI@MIA", "nba:2026-12-23:POR@BOS"]),
        "cross_game": 1,
        "earliest_start_ts": 2800.0,
        "time_to_start_sec": 1800.0,
        "tts_bin": "30-60",
        "consensus_coverage": 1,
        "min_books": 3,
        "fair_no": 0.75,
        "hypothetical_price": 0.75,
        "band_hypothetical": "primary",
        "eligibility_json": json.dumps([{"check": "sport", "result": "nba"}]),
    }
    assert store.record_rfq(rec) is True
    dup = dict(rec, market_ticker="OVERWRITE")
    assert store.record_rfq(dup) is False
    assert store.get_rfq("r1")["market_ticker"] == "MKT1"

    store.update_decision("r1", {
        "decision_action": "QUOTE",
        "decision_reason": "QUOTE",
        "decision_arm": "live",
        "decision_band": "primary",
        "decision_latency_ms": 12.5,
    })
    row = store.get_rfq("r1")
    assert row["decision_action"] == "QUOTE"
    assert row["decision_latency_ms"] == pytest.approx(12.5)
    assert row["samples_done"] == 0

    assert store.pending_samples(1000.5) == []
    assert [r["rfq_id"] for r in store.pending_samples(1001.0)] == ["r1"]
    store.record_sample("r1", "fair_t1", 0.74)
    assert store.get_rfq("r1")["samples_done"] == 1
    assert store.pending_samples(1004.9) == []
    assert [r["rfq_id"] for r in store.pending_samples(1005.0)] == ["r1"]
    store.record_sample("r1", "fair_t5", 0.73)
    assert store.pending_samples(1009.9) == []
    assert [r["rfq_id"] for r in store.pending_samples(1010.0)] == ["r1"]
    store.record_sample("r1", "fair_t10", 0.72)

    final = store.get_rfq("r1")
    assert final["samples_done"] == 3
    assert final["fair_t1"] == pytest.approx(0.74)
    assert final["fair_t5"] == pytest.approx(0.73)
    assert final["fair_t10"] == pytest.approx(0.72)
    assert store.pending_samples(2000.0) == []

    store.mark_deleted("r1", 1007.0)
    assert store.get_rfq("r1")["deleted_ts"] == pytest.approx(1007.0)
    store.bump_minute(960, non_nba=5, unparsed=2)
    store.bump_minute(960, non_nba=3)
    assert store.get_minute(960) == {"minute_ts": 960, "non_nba_count": 8, "unparsed_count": 2}
    store.close()


def test_pending_samples_ordered_by_first_seen_ts(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    for rid, ts in (("late", 1002.0), ("early", 1000.0), ("mid", 1001.0)):
        store.record_rfq({"rfq_id": rid, "first_seen_ts": ts})
    due = store.pending_samples(1005.0)
    assert [r["rfq_id"] for r in due] == ["early", "mid", "late"]
    store.close()


@pytest.mark.parametrize("seconds,expected", [
    (-1.0, "past"),
    (5 * 60.0, "0-10"),
    (20 * 60.0, "10-30"),
    (45 * 60.0, "30-60"),
    (75 * 60.0, "60-90"),
    (100 * 60.0, "90-120"),
    (200 * 60.0, "120+"),
    (None, "unknown"),
])
def test_tts_bin_mapping(seconds, expected):
    assert tts_bin(seconds) == expected


def test_band_hypothetical_uses_cfg():
    cfg = cand.CandidateConfig()
    assert band_hypothetical(None, cfg) is None
    assert band_hypothetical(0.55, cfg) == "out"
    assert band_hypothetical(0.60, cfg) == "out"
    assert band_hypothetical(0.61, cfg) == "primary"
    assert band_hypothetical(0.75, cfg) == "primary"
    assert band_hypothetical(0.90, cfg) == "primary"
    assert band_hypothetical(0.91, cfg) == "secondary"
    assert band_hypothetical(0.97, cfg) == "secondary"
    assert band_hypothetical(0.98, cfg) == "out"


def test_quantity_status_for_all_cases():
    assert quantity_status_for(1.0, None) == (1.0, "resolved")
    assert quantity_status_for(2.0, 1.5) == (2.0, "resolved")
    assert quantity_status_for(None, 5.0) == (None, "unknown_target_cost_only")
    assert quantity_status_for(None, None) == (None, "missing")


def test_cross_game_flag():
    assert cross_game_flag(["g1", "g2"], 2) == 1
    assert cross_game_flag(["g1", "g1"], 2) == 0
    assert cross_game_flag(["g1", None], 2) is None
    assert cross_game_flag(["g1"], 1) is None


def test_tape_leg_detail_direct_and_complement(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW, books=("dk", "fd", "mgm"))
    ev = "nba:2026-12-23-CLE-WAS"
    tk_cle = "KXNBAGAME-26DEC23CLEWAS-CLE"
    tk_was = "KXNBAGAME-26DEC23CLEWAS-WAS"
    with open(tape_path, "a", encoding="utf-8") as fh:
        for book in ("dk", "fd"):
            fh.write(json.dumps({
                "tk": tk_cle, "book": book, "side": "yes", "prob": 0.60,
                "t": NOW, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False,
            }) + "\n")
            fh.write(json.dumps({
                "tk": tk_was, "book": book, "side": "no", "prob": 0.45,
                "t": NOW, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False,
            }) + "\n")
    tc = TapeConsensus(str(tape_path))
    p, ts, bb, n_books = tc.leg_detail("LEG1")
    assert (p, ts, bb) == tc.leg("LEG1")
    assert n_books == 3

    cp, cts, cbb, cn_books = tc.leg_detail(tk_cle)
    assert (cp, cts, cbb) == tc.leg(tk_cle)
    assert cn_books == 2


def test_runner_with_funnel_preserves_decision_and_logs_all_nba(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW, p1=0.50, p2=0.50, books=("dk", "fd", "mgm"))
    tape = TapeConsensus(str(tape_path))
    snap = _espn_snap()

    # Baseline without funnel
    j0 = Journal(str(tmp_path / "j0.sqlite3"))
    t0 = _FakeTransport()
    e0 = Engine(j0, transport=t0, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    r0 = ParticipationRunner(engine=e0, journal=j0, tape=tape, espn_state=lambda: snap, transport=t0, clock=lambda: NOW)

    # With funnel
    j1 = Journal(str(tmp_path / "j1.sqlite3"))
    t1 = _FakeTransport()
    e1 = Engine(j1, transport=t1, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    r1 = ParticipationRunner(
        engine=e1, journal=j1, tape=tape, espn_state=lambda: snap,
        transport=t1, clock=lambda: NOW, funnel=funnel,
    )

    rfq_ok = _live_rfq_id("fn-ok")
    d0 = r0.handle_event("rfq_created", _rfq_msg(rfq_ok), received_ts=NOW)
    d1 = r1.handle_event("rfq_created", _rfq_msg(rfq_ok), received_ts=NOW)
    assert d1 == d0

    row_ok = funnel.get_rfq(rfq_ok)
    assert row_ok is not None
    assert row_ok["decision_action"] == cand.QUOTE
    assert row_ok["decision_reason"] == cand.QUOTE
    assert row_ok["consensus_coverage"] == 1
    assert row_ok["min_books"] == 3
    assert row_ok["cross_game"] == 1
    assert row_ok["fair_no"] == pytest.approx(0.75)
    assert row_ok["hypothetical_price"] == pytest.approx(0.75)
    assert row_ok["band_hypothetical"] == "primary"
    assert row_ok["tts_bin"] == "30-60"

    # Non-NBA RFQ bumps funnel_minutes and stores no row.
    nfl_id = "fn-nfl"
    r1.handle_event("rfq_created", _rfq_msg(nfl_id, event_prefix="KXNFLGAME"), received_ts=NOW)
    assert funnel.get_rfq(nfl_id) is None
    minute_row = funnel.get_minute(int(NOW // 60) * 60)
    assert minute_row is not None and minute_row["non_nba_count"] == 1

    # >1-contract NBA RFQ is stored in funnel even though engine abstains on quantity.
    big_id = _live_rfq_id("fn-big")
    d_big = r1.handle_event("rfq_created", _rfq_msg(big_id, contracts="2.00"), received_ts=NOW)
    assert d_big is not None and d_big.action == cand.ABSTAIN
    assert d_big.reason == cand.R_QUANTITY
    big_row = funnel.get_rfq(big_id)
    assert big_row is not None
    assert big_row["resolved_quantity"] == pytest.approx(2.0)
    assert big_row["quantity_status"] == "resolved"
    assert big_row["decision_reason"] == cand.R_QUANTITY

    # Sampling sweep records fair_t1 / fair_t5 / fair_t10.
    assert r1.funnel_sweep(NOW + 1.0) == 2
    assert funnel.get_rfq(rfq_ok)["fair_t1"] == pytest.approx(0.75)
    assert r1.funnel_sweep(NOW + 5.0) == 2
    assert funnel.get_rfq(rfq_ok)["fair_t5"] == pytest.approx(0.75)
    assert r1.funnel_sweep(NOW + 10.0) == 2
    assert funnel.get_rfq(rfq_ok)["fair_t10"] == pytest.approx(0.75)
    assert funnel.get_rfq(rfq_ok)["samples_done"] == 3

    funnel.close()
    j0.close()
    j1.close()


def test_store_defer_commits_visibility_flush_and_close(tmp_path):
    db_path = str(tmp_path / "funnel_defer.sqlite3")
    store = FunnelStore(db_path, defer_commits=True)
    reader = sqlite3.connect(db_path)
    reader.row_factory = sqlite3.Row
    try:
        # Uncommitted insert/update/sample/delete/minute writes are visible on `store`
        # immediately, but invisible to a second connection until flush().
        assert store.record_rfq({"rfq_id": "d1", "first_seen_ts": 1000.0, "market_ticker": "M1"}) is True
        store.update_decision("d1", {"decision_action": "QUOTE", "decision_reason": "QUOTE"})
        store.record_sample("d1", "fair_t1", 0.72)
        store.mark_deleted("d1", 1003.0)
        store.bump_minute(960, non_nba=4, unparsed=1)

        assert store.get_rfq("d1")["decision_action"] == "QUOTE"
        assert store.get_rfq("d1")["samples_done"] == 1
        assert store.get_minute(960) == {"minute_ts": 960, "non_nba_count": 4, "unparsed_count": 1}

        assert reader.execute("SELECT * FROM funnel_rfqs WHERE rfq_id = 'd1'").fetchone() is None
        assert reader.execute("SELECT * FROM funnel_minutes WHERE minute_ts = 960").fetchone() is None

        # flush() commits everything atomically for the second connection.
        store.flush()
        row = reader.execute("SELECT * FROM funnel_rfqs WHERE rfq_id = 'd1'").fetchone()
        assert row is not None
        assert row["market_ticker"] == "M1"
        assert row["decision_action"] == "QUOTE"
        assert row["fair_t1"] == pytest.approx(0.72)
        assert row["samples_done"] == 1
        assert row["deleted_ts"] == pytest.approx(1003.0)
        mrow = reader.execute("SELECT * FROM funnel_minutes WHERE minute_ts = 960").fetchone()
        assert dict(mrow) == {"minute_ts": 960, "non_nba_count": 4, "unparsed_count": 1}

        # No-op flush when nothing is pending.
        store.flush()

        # Writes pending at close() are flushed before the connection closes.
        assert store.record_rfq({"rfq_id": "d2", "first_seen_ts": 1010.0, "market_ticker": "M2"}) is True
        store.bump_minute(1020, non_nba=2)
        assert reader.execute("SELECT * FROM funnel_rfqs WHERE rfq_id = 'd2'").fetchone() is None
        assert reader.execute("SELECT * FROM funnel_minutes WHERE minute_ts = 1020").fetchone() is None

        store.close()
        assert reader.execute("SELECT market_ticker FROM funnel_rfqs WHERE rfq_id = 'd2'").fetchone()["market_ticker"] == "M2"
        assert dict(reader.execute("SELECT * FROM funnel_minutes WHERE minute_ts = 1020").fetchone()) == {
            "minute_ts": 1020, "non_nba_count": 2, "unparsed_count": 0,
        }
    finally:
        reader.close()


def test_store_defer_commits_false_flush_is_noop(tmp_path):
    db_path = str(tmp_path / "funnel_immediate.sqlite3")
    store = FunnelStore(db_path, defer_commits=False)
    reader = sqlite3.connect(db_path)
    try:
        assert store.record_rfq({"rfq_id": "i1", "first_seen_ts": 1000.0}) is True
        assert reader.execute("SELECT rfq_id FROM funnel_rfqs WHERE rfq_id = 'i1'").fetchone() is not None
        store.flush()
    finally:
        store.close()
        reader.close()


def test_funnel_writer_ordering_and_error_handling(tmp_path):
    store = FunnelStore(str(tmp_path / "fw_ok.sqlite3"), defer_commits=True)
    writer = FunnelWriter(store)
    try:
        assert writer.record_rfq({"rfq_id": "w1", "first_seen_ts": 1000.0, "market_ticker": "M1"}) is True
        writer.update_decision("w1", {"decision_action": "QUOTE", "decision_reason": "QUOTE"})
        assert writer.flush_wait(timeout=5.0) is True
        row = writer.get_rfq("w1")
        assert row is not None
        assert row["market_ticker"] == "M1"
        assert row["decision_action"] == "QUOTE"
        assert writer.healthy is True
    finally:
        writer.close()

    # Failing store: failed set, dropped_ops grows, record_rfq does not raise.
    bad_store = FunnelStore(str(tmp_path / "fw_bad.sqlite3"), defer_commits=True)
    errors: list[Exception] = []

    def _boom(_rec):
        raise RuntimeError("write exploded")

    bad_store.record_rfq = _boom
    bad_writer = FunnelWriter(bad_store, on_error=errors.append)
    try:
        assert bad_writer.record_rfq({"rfq_id": "b1", "first_seen_ts": 1000.0}) is True
        assert bad_writer.flush_wait(timeout=5.0) is True
        assert bad_writer.failed is not None
        assert bad_writer.healthy is False
        assert len(errors) == 1
        assert bad_writer.dropped_ops >= 1
        # Further writes drop silently and never raise.
        assert bad_writer.record_rfq({"rfq_id": "b2", "first_seen_ts": 1001.0}) is False
        assert bad_writer.dropped_ops >= 2
    finally:
        bad_writer.close()


def test_audit_sample_column_round_trip(tmp_path):
    store = FunnelStore(str(tmp_path / "audit.sqlite3"))
    try:
        assert store.record_rfq({"rfq_id": "a0", "first_seen_ts": 1000.0}) is True
        assert store.record_rfq({"rfq_id": "a1", "first_seen_ts": 1001.0, "audit_sample": 1}) is True
        assert store.get_rfq("a0")["audit_sample"] == 0
        assert store.get_rfq("a1")["audit_sample"] == 1
    finally:
        store.close()
