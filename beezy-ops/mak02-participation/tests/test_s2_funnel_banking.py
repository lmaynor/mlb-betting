"""Tests that S2 funnel records round-trip target_cost_dollars and target_cost_excludes_fees."""

from __future__ import annotations

import json
import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from funnel import FunnelStore
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0
TIP = NOW + 3600.0


def test_s2_funnel_round_trips_target_cost_and_excludes_fees(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    rows = []
    for tk, p, ev in (
        ("LEG1", 0.70, "nba:2026-12-26-CHI-MIA"),
        ("LEG2", 0.50, "nba:2026-12-26-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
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
    s2_cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(j, cfg=s2_cfg, armed=False, clock=lambda: NOW, state_dir=str(tmp_path))
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    runner = S2Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: snap,
        s2_cfg=s2_cfg, clock=lambda: NOW, funnel=funnel, funnel_retention=True,
    )

    # 1. Protected cross-game in-band target-cost RFQ with target_cost_excludes_fees=True
    runner.handle_event("rfq_created", {
        "id": "s2-tc-excl-true",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
        "target_cost_excludes_fees": True,
    }, received_ts=NOW)

    r1 = funnel.get_rfq("s2-tc-excl-true")
    assert r1 is not None
    assert r1["target_cost_dollars"] == pytest.approx(10.0)
    assert r1["target_cost_excludes_fees"] == 1

    # 2. Protected cross-game in-band target-cost RFQ with target_cost_excludes_fees=False
    runner.handle_event("rfq_created", {
        "id": "s2-tc-excl-false",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "7.50",
        "target_cost_excludes_fees": False,
    }, received_ts=NOW)

    r2 = funnel.get_rfq("s2-tc-excl-false")
    assert r2 is not None
    assert r2["target_cost_dollars"] == pytest.approx(7.5)
    assert r2["target_cost_excludes_fees"] == 0

    # 3. Non-protected same-game target-cost RFQ folds into funnel_class_counts with both dims
    runner.handle_event("rfq_created", {
        "id": "s2-tc-fold",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "no"},
        ],
        "target_cost_dollars": "12.00",
        "target_cost_excludes_fees": True,
    }, received_ts=NOW)

    r3 = funnel.get_rfq("s2-tc-fold")
    assert r3 is not None
    assert r3["decision_reason"] == "S2_ABSTAIN_SAME_GAME"
    totals = funnel.class_count_totals()
    assert len(totals) == 1
    assert totals[0]["has_target_cost"] == 1
    assert totals[0]["target_cost_excludes_fees"] == 1
    assert totals[0]["n"] == 0

    funnel.close()
    eng.ledger.close()
    j.close()
