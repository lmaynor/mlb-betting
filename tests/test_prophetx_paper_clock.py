"""Tests for scripts/prophetx_paper_clock.py (MAK-04 paper clock).

Covers the pieces that carry the clock's correctness: the lossless stream
tail across rotation, slate selection from the mapping, and the gate
bookkeeping's restart-safe fill counting. The quoter/panel behavior itself
is covered by the ProphetX suites and the paper harness.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "prophetx_paper_clock",
    Path(__file__).resolve().parents[1] / "scripts" / "prophetx_paper_clock.py",
)
pc = importlib.util.module_from_spec(_SPEC)
sys.modules["prophetx_paper_clock"] = pc
_SPEC.loader.exec_module(pc)


def test_stream_tail_reads_appends_and_survives_rotation(tmp_path):
    path = tmp_path / "bestbook_stream.jsonl"
    path.write_bytes(b'{"recv_t": 1.0}\n{"recv_t": 2.0}\n')
    tail = pc.StreamTail(path)
    assert tail.read_lines() == []  # starts at EOF: history is not re-folded
    with open(path, "ab") as fh:
        fh.write(b'{"recv_t": 3.0}\n{"recv_t": 4.0}\n')
    assert tail.read_lines() == [b'{"recv_t": 3.0}', b'{"recv_t": 4.0}']
    # Partial line is buffered, not emitted half-parsed.
    with open(path, "ab") as fh:
        fh.write(b'{"recv_t": 5.')
    assert tail.read_lines() == []
    with open(path, "ab") as fh:
        fh.write(b'0}\n')
    assert tail.read_lines() == [b'{"recv_t": 5.0}']
    # Rotation: rename the open file, create a fresh one. The tail drains
    # the rotated inode first, then reads the new file: nothing lost,
    # nothing duplicated.
    rotated = tmp_path / "bestbook_stream_seg1.jsonl"
    with open(path, "ab") as fh:
        fh.write(b'{"recv_t": 6.0}\n')
    os.rename(path, rotated)
    path.write_bytes(b'{"recv_t": 7.0}\n')
    got = tail.read_lines()
    assert got == [b'{"recv_t": 6.0}', b'{"recv_t": 7.0}']
    assert tail.read_lines() == []
    tail.close()


def test_select_slate_filters_league_and_window():
    now = 1_800_000_000.0
    mapping = {
        "by_our_code": {
            "A": {"bb_event_id": "nba:2026-12-18-AAA-BBB", "league": "nba",
                  "start": "2026-12-19T01:00:00Z"},   # ~now+? -> inside window if within 36h
            "B": {"bb_event_id": "nfl:2026-12-18-CCC-DDD", "league": "nfl",
                  "start": "2026-12-19T01:00:00Z"},   # wrong league
            "C": {"bb_event_id": "nhl:2026-12-18-EEE-FFF", "league": "nhl",
                  "start": "2026-12-25T01:00:00Z"},   # too far out
            "D": {"bb_event_id": "nba:2026-12-18-GGG-HHH", "league": "nba",
                  "start": "2026-12-18T01:00:00Z"},   # already started (past)
            "E": {"bb_event_id": None, "league": "nba", "start": "2026-12-19T01:00:00Z"},
        }
    }
    # Anchor `now` just before A's start: use the real parse of A's start.
    a_start = pc.harness.parse_iso("2026-12-19T01:00:00Z")
    starts, leagues = pc.select_slate(mapping, {"nba", "nhl"}, a_start - 3600)
    assert set(starts) == {"nba:2026-12-18-AAA-BBB"}
    assert leagues["nba:2026-12-18-AAA-BBB"] == "nba"
    assert pc.slate_date_of(starts) == "2026-12-18"
    assert now > 0  # (fixture anchor sanity)


def test_gate_book_counts_fills_from_ledger(tmp_path):
    gate_path = tmp_path / "gate.json"
    ledger = tmp_path / "fills_ledger.jsonl"
    rows = [
        {"external_id": "x1", "slate_date": "2026-12-18"},
        {"external_id": "x2", "slate_date": "2026-12-18"},
        {"external_id": "x3", "slate_date": "2026-12-19"},
    ]
    ledger.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    gate = pc.GateBook(gate_path, ledger)
    gate.ensure_day("2026-12-18", ["nba:2026-12-18-AAA-BBB"], "logs/2026-12-18/decisions.jsonl")
    gate.finalize_day("2026-12-18")
    data = json.loads(gate_path.read_text(encoding="utf-8"))
    assert data["days"][0]["fills"] == 2
    assert data["days"][0]["settled"] == 0  # grader gap: nothing settles yet
    assert data["days"][0]["status"] == "complete"
    assert data["totals"] == {"game_days": 1, "fills": 2, "settled": 0}
    # Re-finalizing after a restart recomputes from the ledger (no double count).
    gate.finalize_day("2026-12-18")
    assert json.loads(gate_path.read_text(encoding="utf-8"))["totals"]["fills"] == 2


def test_seed_from_cache_populates_panel_and_extras():
    provider = pc.BestBookPanelFairProvider()
    ev = "nba:2026-12-18-AAA-BBB"
    lid = f"{ev}/moneyline/full/-/-"
    line = {
        "id": lid, "event": ev, "type": "moneyline", "period": "full",
        "player": None, "team": None, "line": None,
        "outcomes": [{"name": "AAA", "side": "yes"}, {"name": "BBB", "side": "no"}],
        "prices": [
            {"book": "px", "side": "yes", "prob": 0.52, "american": -115, "size": 40.0,
             "since": 1_800_000_000_000, "book_ts": None},
            {"book": "px", "side": "no", "prob": 0.50, "american": -105, "size": 35.0,
             "since": 1_800_000_000_000, "book_ts": None},
            {"book": "dk", "side": "yes", "prob": 0.53, "american": -110, "size": None,
             "since": 1_800_000_000_000, "book_ts": None},
        ],
    }
    px_extras: dict = {}
    line_ctx: dict = {}
    n = pc.seed_from_cache(provider, px_extras, line_ctx, {ev}, {lid: line}, 1_800_000_000.0)
    assert n == 1
    assert lid in provider.service.state.lines
    assert px_extras[lid]["yes"]["size"] == 40.0
    assert line_ctx[lid]["outcomes"] == {"yes": "AAA", "no": "BBB"}


def test_live_sim_client_is_zero_network_dry_run():
    client = pc.LiveSimClient(balance=200.0)
    out = client.submit_order(strike_id="bb:x:yes", price=50, quantity=10.0, external_id="e1")
    assert out["order_id"].startswith("dryrun-")
    t0 = time.time()
    client.cancel_order(external_id="e1")
    assert time.time() - t0 >= pc.SIM_CANCEL_ACK_S  # simulated pacing, measured on the wall clock
    assert client.available_balance() == 200.0
