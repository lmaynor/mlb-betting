"""Tests for OPS-225 S1 isolation from the frozen control arm."""

from __future__ import annotations

import glob
import json
import os

import pytest

import candidate as cand
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG, Engine
from journal import Journal, Q_SENT
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_config import s1_candidate_config, s1_risk_config
from s1_engine import S1Engine
from s1_runner import S1Runner

NOW = 1798300000.0


class _FailingSendTransport:
    def __init__(self):
        self.deleted: list[str] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        raise RuntimeError("boom on send")

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        pass


class _ControlTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"ctrl-vq-{rfq_id}", 5.0

    def delete_quote(self, venue_quote_id: str):
        pass

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        pass


class _FailingClvStore:
    def record_print(self, **kwargs):
        raise OSError("clv disk error")


def _write_tape(path, source_ts: float):
    rows = []
    for tk, ev in (("LEG1", "nba:2026-12-26-CHI-MIA"), ("LEG2", "nba:2026-12-26-POR-BOS")):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": 0.50, "t": source_ts, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 0.50, "t": source_ts, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def _control_live_rfq_id(prefix: str) -> str:
    cfg = cand.CandidateConfig()
    for i in range(200):
        rid = f"{prefix}-{i}"
        if cand.split_arm(rid, cfg) == "live":
            return rid
    raise AssertionError("no control live rfq_id")


def test_s1_failures_kill_only_s1_and_never_touch_control(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW)
    tape = TapeConsensus(str(tape_path))

    # Control journal & engine on separate tmp path
    ctrl_j_path = tmp_path / "control" / "journal.sqlite3"
    ctrl_j_path.parent.mkdir(parents=True)
    ctrl_j = Journal(str(ctrl_j_path))
    ctrl_transport = _ControlTransport()
    ctrl_engine = Engine(
        ctrl_j, transport=ctrl_transport, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    ctrl_bytes_before = ctrl_j_path.read_bytes()

    # S1 runner on separate tmp path with failing transport & failing clv_store
    s1_dir = tmp_path / "s1"
    s1_dir.mkdir()
    s1_j = Journal(str(s1_dir / "journal.sqlite3"))
    s1_transport = _FailingSendTransport()
    s1_engine = S1Engine(
        s1_j, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=s1_transport, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", NOW + 300 * 60, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", NOW + 300 * 60, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )
    logs: list = []
    s1_runner = S1Runner(
        engine=s1_engine,
        journal=s1_j,
        tape=tape,
        espn_state=lambda: snap,
        transport=s1_transport,
        cfg=s1_candidate_config(),
        log_fn=lambda lvl, ev, **kw: logs.append((lvl, ev, kw)),
        clock=lambda: NOW,
        clv_store=_FailingClvStore(),
    )

    msg = {
        "id": "s1-fail-1",
        "market_ticker": "KXMVECROSS-S1",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "contracts_fp": "1.00",
    }
    s1_runner.handle_event("rfq_created", msg, received_ts=NOW)

    # S1 fails closed: kill tripped, no quote in Q_SENT, error logged
    assert s1_j.killed
    assert "s1_clv_record_failed" in (s1_j.kill_reason or "")
    assert s1_j.quotes_in((Q_SENT,)) == []
    assert any(ev == "s1_clv_record_failed" for _, ev, _ in logs)

    # Control journal file bytes completely unchanged; control engine still decides normally
    assert ctrl_j_path.read_bytes() == ctrl_bytes_before
    assert not ctrl_j.killed

    ctrl_rid = _control_live_rfq_id("ctrl-ok")
    ctrl_rfq = cand.RFQInput(
        rfq_id=ctrl_rid,
        market_ticker="KXMVECROSS-CTRL",
        legs=(
            cand.LegInput("LEG1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.50, NOW, NOW + 30 * 60),
            cand.LegInput("LEG2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 30 * 60),
        ),
        contracts=1.0,
    )
    cd = ctrl_engine.process_rfq(ctrl_rfq, snapshot_ts=NOW, now=NOW)
    assert cd.action == cand.QUOTE
    assert ctrl_transport.sent == [(ctrl_rid, "0.0000", "0.7500")]

    s1_j.close()
    ctrl_j.close()


def test_s1_modules_never_reference_control_state_dir():
    pkg_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    s1_files = sorted(glob.glob(os.path.join(pkg_dir, "s1_*.py")))
    assert len(s1_files) >= 6
    for path in s1_files:
        text = open(path, encoding="utf-8").read()
        cleaned = text.replace("mak02-participation-s1", "")
        assert "mak02-participation/" not in cleaned, f"{os.path.basename(path)} references control dir"
