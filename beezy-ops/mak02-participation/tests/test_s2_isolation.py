"""Tests for S2 isolation, frozen file hash verification, and PROBE_PENDING runner gate."""

from __future__ import annotations

import glob
import hashlib
import json
import os

import manifest
import s2_runner
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG, Engine
from journal import Journal, Q_SENT
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
import candidate as cand
from s2_config import S2Config, S2_STATE_DIR
from s2_engine import PROBE_PENDING, S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0


class _FailingClvStore:
    def record_print(self, **kwargs):
        raise OSError("s2 clv disk failure")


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


def _write_tape(path, source_ts: float):
    rows = []
    for tk, p, ev in (
        ("LEG1", 0.70, "nba:2026-12-26-CHI-MIA"),
        ("LEG2", 0.50, "nba:2026-12-26-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": source_ts, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": source_ts, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def _control_live_rfq_id(prefix: str) -> str:
    cfg = cand.CandidateConfig()
    for i in range(200):
        rid = f"{prefix}-{i}"
        if cand.split_arm(rid, cfg) == "live":
            return rid
    raise AssertionError("no control live rfq_id")


def test_frozen_manifest_hashes_and_no_cross_arm_references():
    assert manifest.verify() is True
    pkg_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    s2_files = sorted(glob.glob(os.path.join(pkg_dir, "s2_*.py")))
    # 7 build modules + s2_service_guard.py (2026-12-26) + s2_read_budget.py
    # (OPS-226 Build 2, 2026-12-30).
    assert len(s2_files) == 9
    assert S2_STATE_DIR == "~/workspace/beezy/mak02-participation-s2"

    for path in s2_files:
        text = open(path, encoding="utf-8").read()
        cleaned = text.replace("mak02-participation-s2", "")
        assert "mak02-participation/" not in cleaned, f"{os.path.basename(path)} references control dir"
        assert "mak02-participation-s1" not in cleaned, f"{os.path.basename(path)} references S1 dir"


def test_s2_fault_kills_only_s2_and_never_touches_control_or_s1_journals(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW)
    tape = TapeConsensus(str(tape_path))

    # Control and S1 journals on separate paths
    ctrl_dir = tmp_path / "control"
    ctrl_dir.mkdir()
    ctrl_j_path = ctrl_dir / "journal.sqlite3"
    ctrl_j = Journal(str(ctrl_j_path))
    ctrl_t = _ControlTransport()
    ctrl_engine = Engine(ctrl_j, transport=ctrl_t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    ctrl_bytes_before = hashlib.sha256(ctrl_j_path.read_bytes()).hexdigest()

    s1_dir = tmp_path / "s1"
    s1_dir.mkdir()
    s1_j_path = s1_dir / "journal.sqlite3"
    s1_j = Journal(str(s1_j_path))
    s1_bytes_before = hashlib.sha256(s1_j_path.read_bytes()).hexdigest()

    # S2 runner in its own directory with failing CLV store
    s2_dir = tmp_path / "s2"
    s2_dir.mkdir()
    s2_j = Journal(str(s2_dir / "journal.sqlite3"))
    s2_cfg = S2Config(require_probe_confirmation=False)
    s2_t = _ControlTransport()
    s2_eng = S2Engine(
        s2_j, cfg=s2_cfg, transport=s2_t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, state_dir=str(s2_dir),
    )
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", NOW + 3600, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", NOW + 3600, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )
    runner = S2Runner(
        engine=s2_eng, journal=s2_j, tape=tape, espn_state=lambda: snap,
        transport=s2_t, s2_cfg=s2_cfg, clock=lambda: NOW, clv_store=_FailingClvStore(),
    )

    msg = {
        "id": "s2-fault-1",
        "market_ticker": "MVE",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "5.00",
    }
    # Luc Dec 30, 2026: CLV write failures no longer kill S2 (covered by
    # test_s2_clv_no_halt.py); verify isolation when S2 trips its own kill switch.
    s2_eng.kill("s2_injected_fault", now=NOW)
    runner.handle_event("rfq_created", msg, received_ts=NOW)

    # S2 failed closed and tripped its own kill switch
    assert s2_j.killed is True
    assert s2_j.quotes_in((Q_SENT,)) == []
    assert s2_t.sent == []

    # Control and S1 journals are byte-identical and untouched
    assert hashlib.sha256(ctrl_j_path.read_bytes()).hexdigest() == ctrl_bytes_before
    assert hashlib.sha256(s1_j_path.read_bytes()).hexdigest() == s1_bytes_before
    assert not ctrl_j.killed
    assert not s1_j.killed

    # Control engine still quotes normally
    ctrl_rid = _control_live_rfq_id("ctrl-live")
    cd = ctrl_engine.process_rfq(
        cand.RFQInput(
            rfq_id=ctrl_rid,
            market_ticker="MVE",
            legs=(
                cand.LegInput("LEG1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 1800),
                cand.LegInput("LEG2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 1800),
            ),
            contracts=1.0,
        ),
        snapshot_ts=NOW,
        now=NOW,
    )
    assert cd.action == cand.QUOTE
    assert ctrl_t.sent == [(ctrl_rid, "0.0000", "0.6500")]

    s2_eng.ledger.close()
    s2_j.close()
    s1_j.close()
    ctrl_j.close()


def test_runner_status_reports_probe_resolution_and_known_unknowns(tmp_path, monkeypatch):
    assert PROBE_PENDING is False
    monkeypatch.setattr(
        s2_runner,
        "load_kalshi_credentials",
        lambda _env: (_ for _ in ()).throw(RuntimeError("no network creds in test")),
    )
    j_path = tmp_path / "s2_arm_test" / "journal.sqlite3"
    rc = s2_runner.main(["--env", "demo", "--journal", str(j_path)])
    assert rc == 1

    status_path = tmp_path / "s2_arm_test" / "runner_status.json"
    assert status_path.exists()
    st = json.loads(status_path.read_text())
    assert st["probe_pending"] is False
    assert st["probe_pending_markers"] == []
    assert st["known_unknowns"] == ["maker_fee_schedule"]
    assert sorted(st["probe_confirmed_markers"]) == [
        "get_quote_readback_no_contracts_fp",
        "target_cost_count_rounding",
    ]

    j = Journal(str(j_path))
    evs = j._c.execute("SELECT kind FROM events WHERE kind = 's2_arm_refused_probe_pending'").fetchall()
    assert len(evs) == 0
    j.close()
