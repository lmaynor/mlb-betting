"""Gate 34: recorded `timing_known` metadata in the S2 decision record.

Claim named by the gate: timing_known reflects ALL legs (it is True only if every leg's game
has a known start). The decision itself uses s2_decide._extract_timing (all-legs, fail closed);
the journal metadata is computed separately in s2_runner.on_rfq_created as bool(starts) over
only the legs that HAVE a start.

Method: run the REAL S2Runner on a two-leg basket where one leg's game is absent from the ESPN
snapshot, then read the journal's `s2_decision_meta` event payload from the sqlite file.
"""
import json
import sqlite3

import pytest

import test_s2_espn_alias_snapshot as h
from mlb.execution.kalshi.espn_tipoff import GameState
from s2_decide import S2_ABSTAIN, S2_LEG_BUILD_FAILED, S2LegInput, _extract_timing

NOW, TIP = h.NOW, h.TIP


def _run(tmp_path, snap_games, rfq_id):
    j, t, eng, runner = h._setup(
        tmp_path,
        tape_games=(("L1", 0.70, "nba:2026-12-26-NOP-BKN"), ("L2", 0.50, "nba:2026-12-26-POR-BOS")),
        snap_games=snap_games,
    )
    d = runner.on_rfq_created(
        h._rfq(rfq_id, [("KXNBAGAME-26DEC26NOPBKN", "L1"), ("KXNBAGAME-26DEC26PORBOS", "L2")]),
        received_ts=NOW)
    con = sqlite3.connect(str(tmp_path / "journal.sqlite3"))
    rows = con.execute("select kind, ref, payload_json from events where kind='s2_decision_meta'").fetchall()
    con.close()
    meta = [json.loads(r[2]) for r in rows if r[1] == rfq_id]
    eng.ledger.close(); j.close()
    return d, t, meta


POR_BOS = {"nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", TIP, "pre", "STATUS_SCHEDULED", "BOS", "POR")}


def test_trace_one_leg_missing_decision_fails_closed_but_metadata_says_timing_known(tmp_path):
    d, t, meta = _run(tmp_path, POR_BOS, "r-one-missing")
    # The decision is correct and fail-closed:
    assert d.action == S2_ABSTAIN and d.reason == S2_LEG_BUILD_FAILED
    assert t.sent == []
    assert len(meta) == 1
    print("\nTRACE one leg missing: decision=%s/%s s2_decision_meta=%s" % (d.action, d.reason, meta[0]))
    # The authoritative all-legs function says timing is NOT known for the same two legs:
    legs = [
        S2LegInput(ticker="L1", side="yes", sport="nba", game_key="nba:2026-12-26:NOP@BKN",
                   p_cons_yes=0.7, source_ts=NOW, game_start_ts=None, game_status="unknown", n_books=3),
        S2LegInput(ticker="L2", side="yes", sport="nba", game_key="nba:2026-12-26:POR@BOS",
                   p_cons_yes=0.5, source_ts=NOW, game_start_ts=TIP, game_status="pregame", n_books=3),
    ]
    assert _extract_timing(legs, NOW) == (None, False, None, [])
    print("TRACE _extract_timing(same legs) -> (None, False, None, [])  (authoritative: timing NOT known)")
    # What the metadata recorded:
    assert meta[0]["timing_known"] is True          # observed (the defect)


@pytest.mark.xfail(strict=True, reason="GATE 34 FAILS: s2_runner.py:506 timing_known = bool(starts) is True when "
                                       "only one of two legs has a start; claim is 'reflects all legs'")
def test_g34_timing_known_false_when_any_leg_start_missing(tmp_path):
    d, t, meta = _run(tmp_path, POR_BOS, "r-one-missing-b")
    assert meta[0]["timing_known"] is False


def test_all_legs_missing_records_false_correctly(tmp_path):
    d, t, meta = _run(tmp_path, {}, "r-none")
    assert d.action == S2_ABSTAIN
    assert meta[0]["timing_known"] is False and meta[0]["minutes_out"] is None
    print("\nTRACE all legs missing: s2_decision_meta=%s" % meta[0])
