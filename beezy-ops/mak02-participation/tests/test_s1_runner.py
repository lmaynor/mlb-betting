"""Tests for S1Runner gates, cumulative game cap, quotes stop, and last-look."""

from __future__ import annotations

import json
import os

import pytest

import candidate as cand
import s1_service_guard as s1_sg
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore
from journal import Journal, Q_DECLINED, Q_SENT
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_config import (
    FROZEN_CFG,
    QUOTES_STOP_TS,
    s1_candidate_config,
    s1_risk_config,
)
from s1_decide import max_loss_at
from s1_engine import S1Engine
from s1_runner import (
    S1_BOOK_COUNT,
    S1_CONTROL_PRIORITY,
    S1_GAME_CUMULATIVE_CAP,
    S1_QUOTES_STOPPED,
    S1Runner,
    game_cumulative_totals,
)

NOW = 1798300000.0  # 2026-12-26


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


def _rfq_id_for_frozen_split(prefix: str, target_arm: str) -> str:
    for i in range(500):
        rid = f"{prefix}-{i}"
        if cand.split_arm(rid, FROZEN_CFG) == target_arm:
            return rid
    raise AssertionError(f"no {target_arm} rfq_id found")


def _write_tape(
    path,
    source_ts: float,
    *,
    p1: float = 0.50,
    p2: float = 0.50,
    books1=("dk", "fd", "mgm"),
    books2=("dk", "fd", "mgm"),
    include_leg1: bool = True,
):
    rows = []
    specs = []
    if include_leg1:
        specs.append(("LEG1", p1, "nba:2026-12-26-CHI-MIA", books1))
    specs.append(("LEG2", p2, "nba:2026-12-26-POR-BOS", books2))
    for tk, p, ev, books in specs:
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


def _espn_snap(tip_offset_sec: float = 300 * 60, state: str = "pre") -> GameStateSnapshot:
    tip = NOW + tip_offset_sec
    return GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState(
                "nba:2026-12-26:CHI@MIA", "e1", tip, state, "STATUS_SCHEDULED", "MIA", "CHI"
            ),
            "nba:2026-12-26:POR@BOS": GameState(
                "nba:2026-12-26:POR@BOS", "e2", tip, state, "STATUS_SCHEDULED", "BOS", "POR"
            ),
        },
        fetched_at=NOW,
    )


def _rfq_msg(rfq_id: str) -> dict:
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S1",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "contracts_fp": "1.00",
    }


def _make_s1_harness(
    tmp_path,
    *,
    tip_offset_sec: float = 300 * 60,
    books1=("dk", "fd", "mgm"),
    books2=("dk", "fd", "mgm"),
    p1: float = 0.50,
    p2: float = 0.50,
    clock=None,
    funnel=None,
):
    tmp_path.mkdir(parents=True, exist_ok=True)
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW, p1=p1, p2=p2, books1=books1, books2=books2)
    tape = TapeConsensus(str(tape_path))
    journal = Journal(str(tmp_path / "journal.sqlite3"))
    transport = _FakeTransport()
    clk = (lambda: NOW) if clock is None else clock
    cfg = s1_candidate_config()
    rc = s1_risk_config()
    engine = S1Engine(journal, cfg=cfg, risk_cfg=rc, transport=transport, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=clk)
    snap = _espn_snap(tip_offset_sec=tip_offset_sec)
    runner = S1Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=lambda: snap,
        transport=transport,
        cfg=cfg,
        clock=clk,
        funnel=funnel,
    )
    return runner, journal, transport, tape_path, tape


def test_book_count_gate(tmp_path):
    # One leg with 2 books -> S1_BOOK_COUNT abstention in journal, no send
    r_bad, j_bad, t_bad, _, _ = _make_s1_harness(tmp_path / "bad", books1=("dk", "fd"))
    d_bad = r_bad.handle_event("rfq_created", _rfq_msg("s1-bk-2"), received_ts=NOW)
    assert d_bad is not None and d_bad.action == cand.ABSTAIN
    assert d_bad.reason == S1_BOOK_COUNT
    assert t_bad.sent == []
    assert j_bad.decision_for_rfq("s1-bk-2")["reason"] == S1_BOOK_COUNT
    assert j_bad.quote_for_rfq("s1-bk-2") is None
    j_bad.close()

    # 3 books everywhere -> passes gate and sends with +1c reserve
    r_ok, j_ok, t_ok, _, _ = _make_s1_harness(tmp_path / "ok", books1=("dk", "fd", "mgm"))
    d_ok = r_ok.handle_event("rfq_created", _rfq_msg("s1-bk-3"), received_ts=NOW)
    assert d_ok is not None and d_ok.action == cand.QUOTE
    assert t_ok.sent == [("s1-bk-3", "0.0000", "0.7600")]
    j_ok.close()


def test_control_priority_gate(tmp_path):
    live_id = _rfq_id_for_frozen_split("s1-cp", "live")
    ctrl_id = _rfq_id_for_frozen_split("s1-cp", "control")

    # In-window (30 min) + frozen split "live" -> S1_CONTROL_PRIORITY
    r_in, j_in, t_in, _, _ = _make_s1_harness(tmp_path / "inwin", tip_offset_sec=30 * 60)
    d_live = r_in.handle_event("rfq_created", _rfq_msg(live_id), received_ts=NOW)
    assert d_live is not None and d_live.action == cand.ABSTAIN
    assert d_live.reason == S1_CONTROL_PRIORITY
    assert t_in.sent == []

    # In-window (30 min) + frozen split "control" -> S1 proceeds and quotes
    d_ctrl = r_in.handle_event("rfq_created", _rfq_msg(ctrl_id), received_ts=NOW)
    assert d_ctrl is not None and d_ctrl.action == cand.QUOTE
    assert t_in.sent == [(ctrl_id, "0.0000", "0.7500")]
    j_in.close()

    # Out-of-window (300 min) + frozen split "live" -> S1 proceeds and quotes
    r_out, j_out, t_out, _, _ = _make_s1_harness(tmp_path / "outwin", tip_offset_sec=300 * 60)
    d_out = r_out.handle_event("rfq_created", _rfq_msg(live_id), received_ts=NOW)
    assert d_out is not None and d_out.action == cand.QUOTE
    assert t_out.sent == [(live_id, "0.0000", "0.7600")]
    j_out.close()


def test_cumulative_game_cap(tmp_path):
    # p1=0.60, p2=0.55 -> joint YES=0.33 -> fair_no=0.67 -> base=0.67 + 0.01 reserve = 0.68
    # ml ~ 0.68 + 0.0153 = 0.6953
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    r, j, t, _, _ = _make_s1_harness(
        tmp_path, p1=0.60, p2=0.55, tip_offset_sec=300 * 60, funnel=funnel,
    )
    game_g = "nba:2026-12-26:CHI@MIA"
    fresh_g = "nba:2026-12-26:LAL@GSW"

    # Seed settled losing position on game_g (loss $3.00)
    d_loss = cand.Decision(
        cand.QUOTE, cand.QUOTE, "seed-loss", band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=(game_g, "nba:2026-12-26:NYK@BOS"),
        component_id="comp:seed1", event_date="2026-12-26", resolved_quantity=1.0,
    )
    j.record_decision(d_loss, [], NOW - 100.0)
    j.persist_intent(
        quote_id="q:seed-loss", decision_id="dec:seed-loss", rfq_id="seed-loss",
        price=0.75, quantity=4.0, reserved_fee=0.0, reserved_exposure=3.00,
        band="primary", component_id="comp:seed1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW - 100.0,
    )
    pos_id = j.record_execution(
        execution_id="ex:seed-loss", quote_id="q:seed-loss", venue_execution_id="vex-1",
        side="no", price=0.75, quantity=4.0, fee_actual=0.0, ts=NOW - 90.0,
    )
    j.set_quote_state("q:seed-loss", "executed", NOW - 90.0)
    j.settle_position(pos_id, "yes_win", -3.00, NOW - 80.0)
    j.mark_reconciled(pos_id, NOW - 80.0)

    # Seed resting quote on game_g ($1.50 reserved)
    d_rest = cand.Decision(
        cand.QUOTE, cand.QUOTE, "seed-rest", band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=(game_g, "nba:2026-12-26:DEN@PHX"),
        component_id="comp:seed2", event_date="2026-12-26", resolved_quantity=1.0,
    )
    j.record_decision(d_rest, [], NOW - 50.0)
    j.persist_intent(
        quote_id="q:seed-rest", decision_id="dec:seed-rest", rfq_id="seed-rest",
        price=0.75, quantity=2.0, reserved_fee=0.0, reserved_exposure=1.50,
        band="primary", component_id="comp:seed2", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW - 50.0,
    )
    j.set_quote_state("q:seed-rest", Q_SENT, NOW - 50.0, venue_quote_id="vq-seed")

    totals = game_cumulative_totals(j, r.engine.risk)
    assert totals[game_g] == pytest.approx(4.50)

    # New RFQ touching game_g -> 4.50 + ~0.695 > 5.00 -> S1_GAME_CUMULATIVE_CAP
    d_cap = r.handle_event("rfq_created", _rfq_msg("s1-cap-hit"), received_ts=NOW)
    assert d_cap is not None and d_cap.action == cand.ABSTAIN
    assert d_cap.reason == S1_GAME_CUMULATIVE_CAP
    assert d_cap.band == "primary"
    assert d_cap.fair_no == pytest.approx(0.67)
    assert d_cap.quote_price == pytest.approx(0.68)
    assert t.sent == []

    # Same RFQ shape on fresh games -> passes cumulative cap and quotes
    tape_fresh = tmp_path / "tape_fresh.jsonl"
    rows = []
    for tk, p, ev in (
        ("FLEG1", 0.60, "nba:2026-12-26-LAL-GSW"),
        ("FLEG2", 0.55, "nba:2026-12-26-SAC-LAC"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tape_fresh.write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    r.tape = TapeConsensus(str(tape_fresh))
    snap2 = GameStateSnapshot(
        games={
            fresh_g: GameState(fresh_g, "e3", NOW + 300 * 60, "pre", "STATUS_SCHEDULED", "GSW", "LAL"),
            "nba:2026-12-26:SAC@LAC": GameState("nba:2026-12-26:SAC@LAC", "e4", NOW + 300 * 60, "pre", "STATUS_SCHEDULED", "LAC", "SAC"),
        },
        fetched_at=NOW,
    )
    r._espn_state = lambda: snap2
    msg_fresh = {
        "id": "s1-cap-ok",
        "market_ticker": "KXMVECROSS-S1",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26LALGSW", "market_ticker": "FLEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26SACLAC", "market_ticker": "FLEG2", "side": "yes"},
        ],
        "contracts_fp": "1.00",
    }
    d_fresh = r.handle_event("rfq_created", msg_fresh, received_ts=NOW)
    assert d_fresh is not None and d_fresh.action == cand.QUOTE
    assert max_loss_at(0.68, 1.0, s1_candidate_config()) > 0.65
    assert len(t.sent) == 1
    funnel.close()
    j.close()


def test_quotes_stopped_after_cutoff(tmp_path):
    after_stop = QUOTES_STOP_TS + 1.0
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    r, j, t, _, _ = _make_s1_harness(tmp_path, clock=lambda: after_stop, funnel=funnel)
    d = r.handle_event("rfq_created", _rfq_msg("s1-stopped"), received_ts=after_stop)
    assert d is not None and d.action == cand.ABSTAIN
    assert d.reason == S1_QUOTES_STOPPED
    assert t.sent == []
    assert j.decision_for_rfq("s1-stopped")["reason"] == S1_QUOTES_STOPPED
    frow = funnel.get_rfq("s1-stopped")
    assert frow is not None and frow["decision_reason"] == S1_QUOTES_STOPPED
    funnel.close()
    j.close()


def test_last_look_leg_adverse_move_and_missing_market(tmp_path):
    r, j, t, tape_path, tape = _make_s1_harness(tmp_path, p1=0.50, p2=0.50)
    d = r.handle_event("rfq_created", _rfq_msg("s1-ll"), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE

    # Leg 1 rises +0.014 (0.50 -> 0.514) -> unchanged (still fresh)
    _write_tape(tape_path, NOW, p1=0.514, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    fair_ok, fresh_ok, game_ok = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_ok is True and game_ok is True and fair_ok is not None

    # Leg 1 rises +0.016 (0.50 -> 0.516) -> inputs_fresh False + s1_last_look event
    _write_tape(tape_path, NOW, p1=0.516, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    fair_bad, fresh_bad, game_bad = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_bad is False
    ev_rows = j._c.execute(
        "SELECT * FROM events WHERE kind='s1_last_look' AND ref='s1-ll'"
    ).fetchall()
    assert len(ev_rows) == 1
    assert json.loads(ev_rows[0]["payload_json"])["reason"] == "leg_adverse_move"

    # Confirm declines at on_quote_accepted
    res = r.handle_event("quote_accepted", {"quote_id": "vq-s1-ll", "accepted_side": "no"}, received_ts=NOW)
    assert res == "DECLINED"
    assert j.quote_for_rfq("s1-ll")["state"] == Q_DECLINED

    # Leg missing from tape -> (None, False, False) + leg_market_gone event
    _write_tape(tape_path, NOW, p1=0.50, p2=0.50, include_leg1=False)
    r.tape = TapeConsensus(str(tape_path))
    res_miss = r._basket_state_for_rfq("s1-ll", NOW)
    assert res_miss == (None, False, False)
    ev_rows2 = j._c.execute(
        "SELECT * FROM events WHERE kind='s1_last_look' AND ref='s1-ll'"
    ).fetchall()
    assert any(json.loads(row["payload_json"])["reason"] == "leg_market_gone" for row in ev_rows2)
    j.close()


def test_s1_service_guard_unit_name_and_contract(tmp_path):
    assert s1_sg.UNIT_NAME == "ops-225-runner.service"
    assert os.path.expanduser(s1_sg.DEFAULT_STATE_DIR).endswith("mak02-participation-s1")
    state_dir = tmp_path / "s1_state"
    state_dir.mkdir()
    (state_dir / s1_sg.UNIT_NAME).write_text("[Unit]\nDescription=s1\n")
    j = Journal(str(state_dir / "journal.sqlite3"))
    j.close()
    dest = tmp_path / "etc" / s1_sg.UNIT_NAME
    dest.parent.mkdir()
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    rc = s1_sg.ensure_service(
        state_dir=str(state_dir),
        journal_path=str(state_dir / "journal.sqlite3"),
        unit_dest=str(dest),
        run_fn=fake_run,
    )
    assert rc == 0
    assert dest.exists()
    assert [c[1] for c in calls] == ["daemon-reload", "enable", "is-active", "start"]
