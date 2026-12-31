"""Tests for funnel target-cost banking fix and legacy schema migration."""

from __future__ import annotations

import json
import sqlite3

import pytest

import candidate as cand
from consensus_tape import TapeConsensus
from engine import Engine
from funnel import FunnelStore, FunnelWriter
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from retention_migration import build_retained_db
from runner import ParticipationRunner, parse_rfq_msg

NOW = 1798300000.0
TIP = NOW + 1800.0

_LEGACY_FUNNEL_DDL = """
CREATE TABLE funnel_rfqs (
    rfq_id TEXT PRIMARY KEY,
    first_seen_ts REAL NOT NULL,
    received_ts REAL,
    market_ticker TEXT,
    contracts_raw REAL,
    resolved_quantity REAL,
    quantity_status TEXT,
    leg_count INTEGER,
    legs_json TEXT,
    game_keys_json TEXT,
    cross_game INTEGER,
    earliest_start_ts REAL,
    time_to_start_sec REAL,
    tts_bin TEXT,
    consensus_coverage INTEGER,
    min_books INTEGER,
    fair_no REAL,
    hypothetical_price REAL,
    band_hypothetical TEXT,
    eligibility_json TEXT,
    decision_action TEXT,
    decision_reason TEXT,
    decision_arm TEXT,
    decision_band TEXT,
    decision_latency_ms REAL,
    audit_sample INTEGER NOT NULL DEFAULT 0,
    fair_t1 REAL,
    fair_t5 REAL,
    fair_t10 REAL,
    samples_done INTEGER NOT NULL DEFAULT 0,
    deleted_ts REAL
);
CREATE INDEX ix_funnel_pending ON funnel_rfqs(samples_done, first_seen_ts);

CREATE TABLE funnel_minutes (
    minute_ts INTEGER PRIMARY KEY,
    non_nba_count INTEGER NOT NULL DEFAULT 0,
    unparsed_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE funnel_class_counts (
    minute_ts INTEGER NOT NULL,
    cross_game INTEGER NOT NULL,
    quantity_class TEXT NOT NULL,
    coverage INTEGER NOT NULL,
    band_class TEXT NOT NULL,
    n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (minute_ts, cross_game, quantity_class, coverage, band_class)
);

CREATE TABLE runner_metrics (
    minute_ts INTEGER PRIMARY KEY,
    payload_json TEXT NOT NULL
);
"""


def test_parse_rfq_msg_target_cost_excludes_fees_normalization():
    base = {
        "id": "r1",
        "market_ticker": "MVE",
        "mve_selected_legs": [],
        "target_cost_dollars": "10.00",
    }
    assert parse_rfq_msg(base)["target_cost_excludes_fees"] is None
    assert parse_rfq_msg({**base, "target_cost_excludes_fees": True})["target_cost_excludes_fees"] == 1
    assert parse_rfq_msg({**base, "target_cost_excludes_fees": False})["target_cost_excludes_fees"] == 0
    assert parse_rfq_msg({**base, "target_cost_excludes_fees": 1})["target_cost_excludes_fees"] == 1
    assert parse_rfq_msg({**base, "target_cost_excludes_fees": 0})["target_cost_excludes_fees"] == 0
    assert parse_rfq_msg({**base, "target_cost_excludes_fees": "yes"})["target_cost_excludes_fees"] is None
    assert parse_rfq_msg({**base, "target_cost_excludes_fees": 1.5})["target_cost_excludes_fees"] is None


def test_funnel_store_target_cost_round_trip_and_class_counts(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    try:
        assert store.record_rfq({
            "rfq_id": "tc-1",
            "first_seen_ts": 1000.0,
            "target_cost_dollars": 12.5,
            "target_cost_excludes_fees": 1,
        })
        assert store.record_rfq({
            "rfq_id": "tc-2",
            "first_seen_ts": 1001.0,
            "target_cost_dollars": 5.0,
            "target_cost_excludes_fees": None,
        })
        r1 = store.get_rfq("tc-1")
        assert r1["target_cost_dollars"] == pytest.approx(12.5)
        assert r1["target_cost_excludes_fees"] == 1
        r2 = store.get_rfq("tc-2")
        assert r2["target_cost_dollars"] == pytest.approx(5.0)
        assert r2["target_cost_excludes_fees"] is None

        # Existing positional callers + new keyword dims
        store.bump_class_count(1020, 0, "unknown", 0, "none")
        store.bump_class_count(1020, 0, "unknown", 0, "none", 2)
        store.bump_class_count(1020, 0, "unknown", 0, "none", n=3, has_target_cost=1, target_cost_excludes_fees=1)
        store.bump_class_count(1080, 0, "unknown", 0, "none", n=4, has_target_cost=1, target_cost_excludes_fees=0)

        totals = {
            (
                r["cross_game"],
                r["quantity_class"],
                r["coverage"],
                r["band_class"],
                r["has_target_cost"],
                r["target_cost_excludes_fees"],
            ): r["n"]
            for r in store.class_count_totals()
        }
        assert totals == {
            (0, "unknown", 0, "none", 0, -1): 3,
            (0, "unknown", 0, "none", 1, 1): 3,
            (0, "unknown", 0, "none", 1, 0): 4,
        }
    finally:
        store.close()


def test_funnel_writer_forwards_target_cost_dims(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel.sqlite3"), defer_commits=True)
    writer = FunnelWriter(store)
    try:
        writer.bump_class_count(1020, 1, "unknown", 0, "none", n=2, has_target_cost=1, target_cost_excludes_fees=1)
        writer.bump_class_count(1020, 1, "unknown", 0, "none")
        assert writer.flush_wait(timeout=5.0) is True
        totals = {
            (r["has_target_cost"], r["target_cost_excludes_fees"]): r["n"]
            for r in writer.class_count_totals()
        }
        assert totals == {(1, 1): 2, (0, -1): 1}
    finally:
        writer.close()


def test_runner_funnel_record_nba_banks_target_cost_in_both_paths(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    rows = []
    for tk, ev in (("LEG1", "nba:2026-12-26-CHI-MIA"), ("LEG2", "nba:2026-12-26-POR-BOS")):
        for book in ("dk", "fd"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": 0.5, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 0.5, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tape_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    tape = TapeConsensus(str(tape_path))
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", TIP, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", TIP, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )
    j = Journal(str(tmp_path / "journal.sqlite3"))
    engine = Engine(j, clock=lambda: NOW)
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    runner = ParticipationRunner(
        engine=engine, journal=j, tape=tape, espn_state=lambda: snap,
        clock=lambda: NOW, funnel=funnel, funnel_retention=True,
    )

    # Protected row (cross-game, covered, in-band) -> stored verbatim in funnel_rfqs
    runner.handle_event("rfq_created", {
        "id": "tc-prot",
        "market_ticker": "MVE",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "25.00",
        "target_cost_excludes_fees": False,
    }, received_ts=NOW)
    row = funnel.get_rfq("tc-prot")
    assert row is not None
    assert row["target_cost_dollars"] == pytest.approx(25.0)
    assert row["target_cost_excludes_fees"] == 0

    # Non-protected row (same-game) -> decided RFQs materialize their funnel row
    # at finish and reverse the retention class-count bump (leaving n == 0).
    runner.handle_event("rfq_created", {
        "id": "tc-fold",
        "market_ticker": "MVE",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "no"},
        ],
        "target_cost_dollars": "10.00",
        "target_cost_excludes_fees": True,
    }, received_ts=NOW)
    fold_row = funnel.get_rfq("tc-fold")
    assert fold_row is not None
    assert fold_row["decision_reason"] == cand.R_SAME_GAME
    totals = funnel.class_count_totals()
    assert len(totals) == 1
    assert totals[0]["has_target_cost"] == 1
    assert totals[0]["target_cost_excludes_fees"] == 1
    assert totals[0]["n"] == 0
    funnel.close()
    j.close()


def test_legacy_funnel_migration_and_retention_migration(tmp_path):
    legacy_path = tmp_path / "legacy_funnel.sqlite3"
    conn = sqlite3.connect(str(legacy_path))
    conn.executescript(_LEGACY_FUNNEL_DDL)
    conn.execute(
        """
        INSERT INTO funnel_rfqs (
            rfq_id, first_seen_ts, resolved_quantity, cross_game, consensus_coverage,
            fair_no, hypothetical_price, band_hypothetical, legs_json
        ) VALUES ('old-1', 1000.0, 1.0, 1, 1, 0.75, 0.75, 'primary', '[]')
        """
    )
    conn.execute(
        """
        INSERT INTO funnel_rfqs (
            rfq_id, first_seen_ts, resolved_quantity, cross_game, consensus_coverage, legs_json
        ) VALUES ('old-bulk', 1001.0, NULL, 0, 1, '[]')
        """
    )
    conn.execute(
        """
        INSERT INTO funnel_class_counts (minute_ts, cross_game, quantity_class, coverage, band_class, n)
        VALUES (960, 0, 'unknown', 0, 'none', 7)
        """
    )
    conn.commit()
    conn.close()

    # Open FunnelStore on legacy DB -> migrates funnel_rfqs and funnel_class_counts in place
    store = FunnelStore(str(legacy_path))
    try:
        rfq_cols = {
            r[1] for r in store._conn.execute("PRAGMA table_info(funnel_rfqs)").fetchall()
        }
        assert "target_cost_dollars" in rfq_cols
        assert "target_cost_excludes_fees" in rfq_cols

        cc_cols = {
            r[1] for r in store._conn.execute("PRAGMA table_info(funnel_class_counts)").fetchall()
        }
        assert "has_target_cost" in cc_cols
        assert "target_cost_excludes_fees" in cc_cols

        old_row = store.get_rfq("old-1")
        assert old_row["fair_no"] == pytest.approx(0.75)
        assert old_row["target_cost_dollars"] is None
        assert old_row["target_cost_excludes_fees"] is None

        totals = store.class_count_totals()
        assert totals == [{
            "cross_game": 0,
            "quantity_class": "unknown",
            "coverage": 0,
            "band_class": "none",
            "has_target_cost": 0,
            "target_cost_excludes_fees": -1,
            "n": 7,
        }]

        # New writes work after migration
        assert store.record_rfq({
            "rfq_id": "new-1",
            "first_seen_ts": 1002.0,
            "target_cost_dollars": 15.0,
            "target_cost_excludes_fees": 1,
        })
        store.bump_class_count(960, 0, "unknown", 0, "none", n=2, has_target_cost=1, target_cost_excludes_fees=0)
        assert store.get_rfq("new-1")["target_cost_dollars"] == pytest.approx(15.0)
        assert sum(r["n"] for r in store.class_count_totals()) == 9
    finally:
        store.close()

    # Verify retention_migration handles legacy rows without target_cost fields cleanly
    old_only = tmp_path / "old_only.sqlite3"
    conn2 = sqlite3.connect(str(old_only))
    conn2.executescript(_LEGACY_FUNNEL_DDL)
    conn2.execute(
        "INSERT INTO funnel_rfqs (rfq_id, first_seen_ts, resolved_quantity, cross_game, consensus_coverage, fair_no, hypothetical_price, band_hypothetical, legs_json) "
        "VALUES ('p1', 1000.0, 1.0, 1, 1, 0.75, 0.75, 'primary', '[]')"
    )
    conn2.execute(
        "INSERT INTO funnel_rfqs (rfq_id, first_seen_ts, resolved_quantity, cross_game, consensus_coverage, legs_json) "
        "VALUES ('b1', 1001.0, NULL, 0, 1, '[]')"
    )
    conn2.commit()
    conn2.close()

    retained_path = tmp_path / "retained.sqlite3"
    stats = build_retained_db(str(old_only), str(retained_path))
    assert stats["verified"] is True
    assert stats["protected_rows"] == 1
    assert stats["counted_rows"] == 1
    ret_store = FunnelStore(str(retained_path))
    try:
        assert ret_store.class_count_totals() == [{
            "cross_game": 0,
            "quantity_class": "unknown",
            "coverage": 1,
            "band_class": "none",
            "has_target_cost": 0,
            "target_cost_excludes_fees": -1,
            "n": 1,
        }]
    finally:
        ret_store.close()
