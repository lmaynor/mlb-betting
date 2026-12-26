"""Tests for funnel retention helpers, class counts, and retention_migration."""

from __future__ import annotations

import json
import sqlite3

import pytest

from funnel import FunnelStore, quantity_class, retention_protected
from retention_migration import build_retained_db


# Exact pre-change funnel_rfqs schema (no audit_sample column, no class_counts/runner_metrics tables).
_OLD_SCHEMA = """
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
    fair_t1 REAL,
    fair_t5 REAL,
    fair_t10 REAL,
    samples_done INTEGER NOT NULL DEFAULT 0,
    deleted_ts REAL
);
CREATE TABLE funnel_minutes (
    minute_ts INTEGER PRIMARY KEY,
    non_nba_count INTEGER NOT NULL DEFAULT 0,
    unparsed_count INTEGER NOT NULL DEFAULT 0
);
"""


def test_quantity_class_mapping():
    assert quantity_class(None) == "unknown"
    assert quantity_class(1.0) == "one"
    assert quantity_class(1) == "one"
    assert quantity_class(2.0) == "larger"
    assert quantity_class(0.5) == "other"
    assert quantity_class(0.0) == "other"


def test_retention_protected_truth_table():
    assert retention_protected({"cross_game": 1, "consensus_coverage": 1, "band_hypothetical": "primary"}) is True
    assert retention_protected({"cross_game": 1, "consensus_coverage": 1, "band_hypothetical": "secondary"}) is True
    assert retention_protected({"cross_game": 1, "consensus_coverage": 1, "band_hypothetical": "out"}) is True
    assert retention_protected({"cross_game": 1, "consensus_coverage": 1, "band_hypothetical": None}) is False
    assert retention_protected({"cross_game": 1, "consensus_coverage": 0, "band_hypothetical": "primary"}) is False
    assert retention_protected({"cross_game": 0, "consensus_coverage": 1, "band_hypothetical": "primary"}) is False
    assert retention_protected({"cross_game": None, "consensus_coverage": 1, "band_hypothetical": "primary"}) is False


def test_class_count_accumulation_and_totals(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    try:
        store.bump_class_count(1020, 1, "one", 0, "none", n=2)
        store.bump_class_count(1020, 1, "one", 0, "none", n=3)
        store.bump_class_count(1080, 1, "one", 0, "none", n=4)
        store.bump_class_count(1080, 0, "larger", 0, "none", n=1)

        totals = {
            (r["cross_game"], r["quantity_class"], r["coverage"], r["band_class"]): r["n"]
            for r in store.class_count_totals()
        }
        assert totals == {
            (1, "one", 0, "none"): 9,
            (0, "larger", 0, "none"): 1,
        }
    finally:
        store.close()


def test_build_retained_db_migrates_old_format_and_verifies(tmp_path):
    old_path = tmp_path / "old.sqlite3"
    new_path = tmp_path / "new.sqlite3"
    conn = sqlite3.connect(str(old_path))
    conn.executescript(_OLD_SCHEMA)
    # Mix of protected rows (primary, secondary, out) and bulk non-protected rows
    rows = [
        # protected: cross_game=1, cov=1, band not None
        ("p-prim", 1000.0, 1.0, 1, 1, 0.75, 0.75, "primary", "QUOTE", "QUOTE", "live", "primary", 0.74, 1),
        ("p-sec", 1001.0, 1.0, 1, 1, 0.93, 0.93, "secondary", "ABSTAIN", "RECORDED_CONTROL_ARM", "control", "secondary", 0.92, 1),
        ("p-out", 1002.0, 2.0, 1, 1, 0.50, 0.50, "out", None, None, None, None, None, 0),
        # bulk: not protected
        ("b-nocov", 1003.0, 1.0, 1, 0, None, None, None, None, None, None, None, None, 0),
        ("b-same", 1004.0, 1.0, 0, 1, 0.75, 0.75, "primary", None, None, None, None, None, 0),
        ("b-unkq", 1005.0, None, 1, 0, None, None, None, None, None, None, None, None, 0),
        ("b-other", 1006.0, 0.5, 1, 0, None, None, None, None, None, None, None, None, 0),
        ("b-nullx", 1065.0, 1.0, None, 0, None, None, None, None, None, None, None, None, 0),
    ]
    for r in rows:
        conn.execute(
            """
            INSERT INTO funnel_rfqs (
                rfq_id, first_seen_ts, resolved_quantity, cross_game, consensus_coverage,
                fair_no, hypothetical_price, band_hypothetical,
                decision_action, decision_reason, decision_arm, decision_band,
                fair_t1, samples_done, legs_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            r + (json.dumps([]),),
        )
    conn.execute(
        "INSERT INTO funnel_minutes (minute_ts, non_nba_count, unparsed_count) VALUES (960, 10, 2)"
    )
    conn.execute(
        "INSERT INTO funnel_minutes (minute_ts, non_nba_count, unparsed_count) VALUES (1020, 7, 1)"
    )
    conn.commit()
    conn.close()

    stats = build_retained_db(str(old_path), str(new_path))
    assert stats["verified"] is True
    assert stats["total_rows"] == 8
    assert stats["protected_rows"] == 3
    assert stats["counted_rows"] == 5
    assert stats["minute_rows"] == 2

    # Refuse overwrite
    with pytest.raises(FileExistsError):
        build_retained_db(str(old_path), str(new_path))

    # Inspect new DB
    new_store = FunnelStore(str(new_path))
    try:
        for pid in ("p-prim", "p-sec", "p-out"):
            assert new_store.get_rfq(pid) is not None
        assert new_store.get_rfq("p-prim")["fair_t1"] == pytest.approx(0.74)
        assert new_store.get_rfq("p-prim")["samples_done"] == 1
        assert new_store.get_rfq("p-prim")["audit_sample"] == 0
        for bid in ("b-nocov", "b-same", "b-unkq", "b-other", "b-nullx"):
            assert new_store.get_rfq(bid) is None

        assert new_store.get_minute(960) == {"minute_ts": 960, "non_nba_count": 10, "unparsed_count": 2}
        assert new_store.get_minute(1020) == {"minute_ts": 1020, "non_nba_count": 7, "unparsed_count": 1}

        cc_sum = sum(r["n"] for r in new_store.class_count_totals())
        assert cc_sum == 5
    finally:
        new_store.close()
