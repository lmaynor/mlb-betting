"""Tests for S1Runner gates, cumulative game cap, quotes stop, and last-look."""

from __future__ import annotations

import io
import json
import os
import queue
import time

import pytest

import candidate as cand
import s1_runner
import s1_service_guard as s1_sg
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore
from journal import Journal, Q_CANCELLED, Q_CANCEL_PENDING, Q_DECLINED, Q_SEND_UNCERTAIN, Q_SENT
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_clv import ClvStore
from s1_config import (
    FROZEN_CFG,
    QUOTES_STOP_TS,
    s1_candidate_config,
    s1_risk_config,
)
from s1_decide import max_loss_at
from s1_engine import S1Engine, S1QuotesStopped, S1TransportGuard
from s1_runner import (
    S1_BOOK_COUNT,
    S1_CONTROL_PRIORITY,
    S1_LEG_AGE,
    S1_LEG_BUILD_FAILED,
    S1_QUOTES_STOPPED,
    S1Runner,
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
    market_status_provider=None,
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
    msp = (
        (lambda _tk: ("active", time.monotonic()))
        if market_status_provider is None
        else market_status_provider
    )
    runner = S1Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=lambda: snap,
        transport=transport,
        cfg=cfg,
        clock=clk,
        funnel=funnel,
        market_status_provider=msp,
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

    # 3 books everywhere -> passes gate and sends with -1c reserve (0.75 - 0.01 = 0.74)
    r_ok, j_ok, t_ok, _, _ = _make_s1_harness(tmp_path / "ok", books1=("dk", "fd", "mgm"))
    d_ok = r_ok.handle_event("rfq_created", _rfq_msg("s1-bk-3"), received_ts=NOW)
    assert d_ok is not None and d_ok.action == cand.QUOTE
    assert t_ok.sent == [("s1-bk-3", "0.0000", "0.7400")]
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

    # Out-of-window (300 min) + frozen split "live" -> S1 proceeds and quotes (0.75 - 0.01 = 0.74)
    r_out, j_out, t_out, _, _ = _make_s1_harness(tmp_path / "outwin", tip_offset_sec=300 * 60)
    d_out = r_out.handle_event("rfq_created", _rfq_msg(live_id), received_ts=NOW)
    assert d_out is not None and d_out.action == cand.QUOTE
    assert t_out.sent == [(live_id, "0.0000", "0.7400")]
    j_out.close()


def test_cumulative_game_cap(tmp_path):
    # Cumulative game cap is enforced atomically in S1RiskGate (F3/F7).
    # p1=0.60, p2=0.55 -> fair_no=0.67 -> adjusted = floor(0.67 - 0.01) = 0.66
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    r, j, t, _, _ = _make_s1_harness(
        tmp_path, p1=0.60, p2=0.55, tip_offset_sec=300 * 60, funnel=funnel,
    )
    game_g = "nba:2026-12-26:CHI@MIA"
    fresh_g = "nba:2026-12-26:LAL@GSW"

    # Seed settled WINNING quote on game_g ($3.00 committed) — still counted in cumulative ledger
    d_win = cand.Decision(
        cand.QUOTE, cand.QUOTE, "seed-win", band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=(game_g, "nba:2026-12-26:NYK@BOS"),
        component_id="comp:seed1", event_date="2026-12-26", resolved_quantity=1.0,
    )
    j.record_decision(d_win, [], NOW - 100.0)
    j.persist_intent(
        quote_id="q:seed-win", decision_id="dec:seed-win", rfq_id="seed-win",
        price=0.75, quantity=4.0, reserved_fee=0.0, reserved_exposure=3.00,
        band="primary", component_id="comp:seed1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW - 100.0,
    )
    pos_id = j.record_execution(
        execution_id="ex:seed-win", quote_id="q:seed-win", venue_execution_id="vex-1",
        side="no", price=0.75, quantity=4.0, fee_actual=0.0, ts=NOW - 90.0,
    )
    j.set_quote_state("q:seed-win", "executed", NOW - 90.0)
    j.settle_position(pos_id, "no_win", 1.00, NOW - 80.0)
    j.mark_reconciled(pos_id, NOW - 80.0)

    # Seed resting quote on game_g ($1.50 committed) -> total committed = 4.50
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

    # New RFQ touching game_g -> 4.50 + ~0.676 > 5.00 -> REJ_GAME_CUMULATIVE_CAP from S1RiskGate
    d_cap = r.handle_event("rfq_created", _rfq_msg("s1-cap-hit"), received_ts=NOW)
    assert d_cap is not None and d_cap.action == cand.ABSTAIN
    assert d_cap.reason == "REJ_GAME_CUMULATIVE_CAP"
    assert d_cap.band == "primary"
    assert d_cap.fair_no == pytest.approx(0.67)
    assert d_cap.quote_price == pytest.approx(0.66)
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
    assert max_loss_at(0.66, 1.0, s1_candidate_config()) > 0.65
    assert len(t.sent) == 1
    funnel.close()
    j.close()


def test_quotes_stopped_at_and_after_cutoff_and_transport_guard(tmp_path):
    # Entry abstains at exact QUOTES_STOP_TS (exclusive bound, F11)
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    r, j, t, _, _ = _make_s1_harness(tmp_path, clock=lambda: QUOTES_STOP_TS, funnel=funnel)
    d = r.handle_event("rfq_created", _rfq_msg("s1-stopped-exact"), received_ts=QUOTES_STOP_TS)
    assert d is not None and d.action == cand.ABSTAIN
    assert d.reason == S1_QUOTES_STOPPED
    assert t.sent == []
    assert j.decision_for_rfq("s1-stopped-exact")["reason"] == S1_QUOTES_STOPPED
    frow = funnel.get_rfq("s1-stopped-exact")
    assert frow is not None and frow["decision_reason"] == S1_QUOTES_STOPPED
    funnel.close()
    j.close()

    # Transport guard passes 1s before and raises S1QuotesStopped at exact QUOTES_STOP_TS
    now_ref = [QUOTES_STOP_TS - 1.0]
    raw_t = _FakeTransport()
    guard = S1TransportGuard(
        raw_t,
        clock=lambda: now_ref[0],
        context_provider=lambda _rid: {
            "snapshot_ts": now_ref[0],
            "oldest_leg_source_ts": now_ref[0],
            "decision_now": now_ref[0],
        },
    )
    assert guard.send_quote("r1", "0.0000", "0.7500") == ("vq-r1", 5.0)
    now_ref[0] = QUOTES_STOP_TS
    with pytest.raises(S1QuotesStopped):
        guard.send_quote("r2", "0.0000", "0.7500")
    assert len(raw_t.sent) == 1


def test_leg_age_both_bounds_and_pinned_tape(tmp_path):
    # All books future-dated (1s in future) -> < 2 qualifying books -> S1_LEG_BUILD_FAILED
    r_fut, j_fut, t_fut, tp_fut, _ = _make_s1_harness(tmp_path / "fut")
    _write_tape(tp_fut, NOW + 1.0)
    r_fut.tape = TapeConsensus(str(tp_fut))
    d_fut = r_fut.handle_event("rfq_created", _rfq_msg("s1-age-fut"), received_ts=NOW)
    assert d_fut is not None and d_fut.action == cand.ABSTAIN and d_fut.reason == S1_LEG_BUILD_FAILED
    assert t_fut.sent == []
    j_fut.close()

    # All books aged 601s -> < 2 qualifying books -> S1_LEG_BUILD_FAILED
    r_old, j_old, t_old, tp_old, _ = _make_s1_harness(tmp_path / "old")
    _write_tape(tp_old, NOW - 601.0)
    r_old.tape = TapeConsensus(str(tp_old))
    d_old = r_old.handle_event("rfq_created", _rfq_msg("s1-age-old"), received_ts=NOW)
    assert d_old is not None and d_old.action == cand.ABSTAIN and d_old.reason == S1_LEG_BUILD_FAILED
    assert t_old.sent == []
    j_old.close()

    # Stale-side coverage: 2 books whose older side is 700s old + 1 fresh book -> < 2 qualifying -> S1_LEG_BUILD_FAILED
    r_stale, j_stale, t_stale, tp_stale, _ = _make_s1_harness(tmp_path / "stale_side")
    stale_rows = []
    for book, no_ts in (("dk", NOW), ("fd", NOW - 700.0), ("mgm", NOW - 700.0)):
        stale_rows.append({"tk": "LEG1", "book": book, "side": "yes", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
        stale_rows.append({"tk": "LEG1", "book": book, "side": "no", "prob": 0.50, "t": no_ts, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    for book in ("dk", "fd", "mgm"):
        stale_rows.append({"tk": "LEG2", "book": book, "side": "yes", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
        stale_rows.append({"tk": "LEG2", "book": book, "side": "no", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tp_stale.write_text("\n".join(json.dumps(x) for x in stale_rows) + "\n")
    r_stale.tape = TapeConsensus(str(tp_stale))
    d_stale = r_stale.handle_event("rfq_created", _rfq_msg("s1-stale-side"), received_ts=NOW)
    assert d_stale is not None and d_stale.action == cand.ABSTAIN and d_stale.reason == S1_LEG_BUILD_FAILED
    assert t_stale.sent == []
    j_stale.close()

    # Mixed case: 1 future-dated book + 3 fresh books -> builds from fresh books only and quotes
    r_mix, j_mix, t_mix, tp_mix, _ = _make_s1_harness(tmp_path / "mix")
    mix_rows = []
    for book, t_val, p_val in (("dk", NOW, 0.50), ("fd", NOW, 0.50), ("mgm", NOW, 0.50), ("brs", NOW + 1.0, 0.90)):
        mix_rows.append({"tk": "LEG1", "book": book, "side": "yes", "prob": p_val, "t": t_val, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
        mix_rows.append({"tk": "LEG1", "book": book, "side": "no", "prob": 1.0 - p_val, "t": t_val, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    for book in ("dk", "fd", "mgm"):
        mix_rows.append({"tk": "LEG2", "book": book, "side": "yes", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
        mix_rows.append({"tk": "LEG2", "book": book, "side": "no", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tp_mix.write_text("\n".join(json.dumps(x) for x in mix_rows) + "\n")
    r_mix.tape = TapeConsensus(str(tp_mix))
    d_mix = r_mix.handle_event("rfq_created", _rfq_msg("s1-mix-fut"), received_ts=NOW)
    assert d_mix is not None and d_mix.reason != S1_LEG_BUILD_FAILED
    assert d_mix.action == cand.QUOTE
    assert t_mix.sent == [("s1-mix-fut", "0.0000", "0.7400")]
    j_mix.close()

    # Pinned tape: mutate underlying tape after S1 gates build snapshot; base path still sees gated value
    r_pin, j_pin, t_pin, tp_pin, _ = _make_s1_harness(tmp_path / "pin", p1=0.50, p2=0.50)

    class _MutatingTape:
        def __init__(self, inner):
            self._inner = inner
            self._mutated = False

        def leg_constituents(self, ticker):
            if not self._mutated:
                return self._inner.leg_constituents(ticker)
            return {
                "path": "direct",
                "bb_event": "nba:2026-12-26-CHI-MIA",
                "books": [
                    {"book": b, "fair": 0.10, "ts_a": NOW, "ts_b": NOW}
                    for b in ("dk", "fd", "mgm")
                ],
            }

        def leg_detail(self, ticker):
            if not self._mutated:
                return self._inner.leg_detail(ticker)
            return (0.10, NOW, "nba:2026-12-26-CHI-MIA", 3)

        def leg(self, ticker):
            if not self._mutated:
                return self._inner.leg(ticker)
            return (0.10, NOW, "nba:2026-12-26-CHI-MIA")

        def player_for(self, ticker):
            return self._inner.player_for(ticker)

    mt = _MutatingTape(r_pin.tape)
    r_pin.tape = mt
    orig_build = r_pin._build_leg_inputs_with_books

    def _build_and_mutate(raw_legs, snap, **kw):
        res = orig_build(raw_legs, snap, **kw)
        mt._mutated = True  # mutate underlying tape right after S1 gates build snapshot
        return res

    r_pin._build_leg_inputs_with_books = _build_and_mutate
    d_pin = r_pin.handle_event("rfq_created", _rfq_msg("s1-pinned"), received_ts=NOW)
    assert d_pin is not None and d_pin.action == cand.QUOTE
    # Must quote 0.7400 (from p1=p2=0.50), NOT from mutated 0.10
    assert t_pin.sent == [("s1-pinned", "0.0000", "0.7400")]
    j_pin.close()


def test_last_look_all_decline_reasons_and_clean_pass(tmp_path):
    r, j, t, tape_path, _ = _make_s1_harness(tmp_path, p1=0.50, p2=0.50)
    d = r.handle_event("rfq_created", _rfq_msg("s1-ll"), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE

    def _last_events():
        rows = j._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='s1-ll' ORDER BY id ASC"
        ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    # Clean pass (age 0.0 <= 3.0, move 0.0 <= 0.015) -> outcome pass
    fair_ok, fresh_ok, game_ok = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_ok is True and game_ok is True and fair_ok is not None
    assert _last_events()[-1]["outcome"] == "pass"

    # Also verify KalshiLegMarketStatusProvider against real monotonic clock
    class _FakeMarketClient:
        def get_market(self, ticker):
            return {"ticker": ticker, "status": "active"}

    orig_msp_clean = r.market_status_provider
    r.market_status_provider = s1_runner.KalshiLegMarketStatusProvider(_FakeMarketClient())
    fair_k, fresh_k, game_k = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_k is True and game_k is True and fair_k is not None
    assert _last_events()[-1]["outcome"] == "pass"
    r.market_status_provider = orig_msp_clean

    # Future source_ts at confirm -> leg_future_ts
    _write_tape(tape_path, NOW + 1.0, p1=0.50, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    _, fresh_fut, _ = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_fut is False
    assert _last_events()[-1]["reason"] == "leg_future_ts"

    # Stale at confirm (> 3.0s) -> leg_stale_at_confirm
    _write_tape(tape_path, NOW - 4.0, p1=0.50, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    _, fresh_stale, _ = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_stale is False
    ev_stale = _last_events()[-1]
    assert ev_stale["reason"] == "leg_stale_at_confirm"
    assert ev_stale["age_s"] == pytest.approx(4.0)

    # Game not pregame -> game_not_pregame
    _write_tape(tape_path, NOW, p1=0.50, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    orig_snap = r._espn_state
    r._espn_state = lambda: _espn_snap(tip_offset_sec=300 * 60, state="in")
    _, _, g_bad = r._basket_state_for_rfq("s1-ll", NOW)
    assert g_bad is False
    assert _last_events()[-1]["reason"] == "game_not_pregame"
    r._espn_state = orig_snap

    # Adverse move (> 0.015) -> leg_adverse_move + confirm declines
    _write_tape(tape_path, NOW, p1=0.516, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    _, fresh_bad, _ = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_bad is False
    assert _last_events()[-1]["reason"] == "leg_adverse_move"

    res = r.handle_event("quote_accepted", {"quote_id": "vq-s1-ll", "accepted_side": "no"}, received_ts=NOW)
    assert res == "DECLINED"
    assert j.quote_for_rfq("s1-ll")["state"] == Q_DECLINED

    # Leg missing from tape -> leg_market_gone
    _write_tape(tape_path, NOW, p1=0.50, p2=0.50, include_leg1=False)
    r.tape = TapeConsensus(str(tape_path))
    assert r._basket_state_for_rfq("s1-ll", NOW) == (None, False, False)
    assert _last_events()[-1]["reason"] == "leg_market_gone"

    # Leg-market status unavailable, closed, or stale -> leg_market_not_open
    _write_tape(tape_path, NOW, p1=0.50, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    orig_msp = r.market_status_provider
    r.market_status_provider = lambda _tk: None
    _, fresh_unavail, game_unavail = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_unavail is False and game_unavail is False
    assert _last_events()[-1]["reason"] == "leg_market_not_open"
    r.market_status_provider = lambda _tk: ("closed", time.monotonic())
    _, fresh_closed, _ = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_closed is False
    assert _last_events()[-1]["reason"] == "leg_market_not_open"
    r.market_status_provider = lambda _tk: ("active", time.monotonic() - 10.0)
    _, fresh_old_mkt, _ = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_old_mkt is False
    assert _last_events()[-1]["reason"] == "leg_market_not_open"
    r.market_status_provider = orig_msp

    # Missing submission prob (regression: old code continued silently) -> leg_missing_submission
    _write_tape(tape_path, NOW, p1=0.50, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))
    orig_dec_for_rfq = j.decision_for_rfq

    def _dec_without_leg1(rfq_id):
        dec = orig_dec_for_rfq(rfq_id)
        if dec is not None:
            dec = dict(dec)
            dec["legs"] = [l for l in dec["legs"] if l["ticker"] != "LEG1"]
        return dec

    j.decision_for_rfq = _dec_without_leg1
    _, fresh_miss_sub, _ = r._basket_state_for_rfq("s1-ll", NOW)
    assert fresh_miss_sub is False
    assert _last_events()[-1]["reason"] == "leg_missing_submission"
    j.decision_for_rfq = orig_dec_for_rfq
    j.close()


def test_clv_outbox_before_send_void_and_reconciliation(tmp_path):
    store = ClvStore(str(tmp_path / "clv.sqlite3"))
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW, p1=0.50, p2=0.50)
    tape = TapeConsensus(str(tape_path))
    journal = Journal(str(tmp_path / "journal.sqlite3"))
    now_ref = [NOW]

    class _AssertingTransport(_FakeTransport):
        def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
            # Outbox row MUST already exist in 'intent' state BEFORE transport is called
            pr = store.get_print(rfq_id)
            assert pr is not None and pr["state"] == "intent"
            return super().send_quote(rfq_id, yes_bid, no_bid)

    transport = _AssertingTransport()
    cfg = s1_candidate_config()
    engine = S1Engine(
        journal, cfg=cfg, risk_cfg=s1_risk_config(),
        transport=transport, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: now_ref[0],
    )
    snap = _espn_snap()
    runner = S1Runner(
        engine=engine, journal=journal, tape=tape, espn_state=lambda: snap,
        transport=transport, cfg=cfg, clock=lambda: now_ref[0], clv_store=store,
    )

    # 1. Valid send -> outbox intent transitions to 'recorded'
    d_ok = runner.handle_event("rfq_created", _rfq_msg("s1-ob-ok"), received_ts=NOW)
    assert d_ok is not None and d_ok.action == cand.QUOTE
    pr_ok = store.get_print("s1-ob-ok")
    assert pr_ok is not None and pr_ok["state"] == "recorded"
    assert pr_ok["quote_price"] == pytest.approx(0.74)
    assert pr_ok["minutes_out"] == pytest.approx(300.0)

    # 2. Gate-rejected RFQ (e.g., REJ_CONCURRENT_CAP under $2 start lock -> third quote)
    d_ok2 = runner.handle_event("rfq_created", _rfq_msg("s1-ob-ok2"), received_ts=NOW)
    assert d_ok2 is not None and d_ok2.action == cand.QUOTE
    d_rej = runner.handle_event("rfq_created", _rfq_msg("s1-ob-rej"), received_ts=NOW)
    assert d_rej is not None and d_rej.action == cand.ABSTAIN and d_rej.reason == "REJ_CONCURRENT_CAP"
    pr_rej = store.get_print("s1-ob-rej")
    assert pr_rej is not None and pr_rej["state"] == "void"
    assert store.fills_accounting()["fills_total"] == 0

    # 3. Quote present in journal with NO CLV print gets backfilled by clv_sweep
    store._conn.execute("DELETE FROM clv_legs WHERE rfq_id='s1-ob-ok'")
    store._conn.execute("DELETE FROM clv_prints WHERE rfq_id='s1-ob-ok'")
    store._conn.commit()
    assert store.get_print("s1-ob-ok") is None
    runner.clv_sweep(NOW + 10.0)
    pr_rec = store.get_print("s1-ob-ok")
    assert pr_rec is not None and pr_rec["state"] == "recorded"
    rec_evs = journal._c.execute(
        "SELECT * FROM events WHERE kind='s1_clv_reconciled' AND ref='s1-ob-ok'"
    ).fetchall()
    assert len(rec_evs) == 1
    journal.close()
    store.close()


def test_startup_kill_recovery_and_exception_shutdown_cancel(tmp_path, monkeypatch):
    # (a) Killed journal + --arm -> cancels resting quote at venue, logs startup_kill_recovery, exits 0
    j_path = tmp_path / "killed_j.sqlite3"
    j = Journal(str(j_path))
    d = cand.Decision(
        cand.QUOTE, cand.QUOTE, "r-kill", band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=("g1", "g2"), component_id="c1", event_date="2026-12-26", resolved_quantity=1.0,
    )
    j.record_decision(d, [], NOW)
    j.persist_intent(
        quote_id="q:r-kill", decision_id="dec:r-kill", rfq_id="r-kill",
        price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    j.mark_sent("q:r-kill", "vq-resting-1", NOW)
    j.trip_kill("manual_stop", NOW)
    j.close()

    fake_t = _FakeTransport()
    monkeypatch.setattr(s1_runner, "load_kalshi_credentials", lambda env: ("kid", b"pem"))
    monkeypatch.setattr(s1_runner, "_build_client", lambda env, arm, k, p: (object(), env))
    monkeypatch.setattr(s1_runner, "KalshiRFQTransport", lambda client, rfq_meta=None: fake_t)
    monkeypatch.setattr(s1_runner, "EspnGameStatePoller", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("loop should not start")))

    log_path = tmp_path / "recovery.log"
    rc = s1_runner.main(["--env", "demo", "--arm", "--journal", str(j_path), "--log", str(log_path)])
    assert rc == 0
    assert fake_t.deleted == ["vq-resting-1"]
    assert "startup_kill_recovery" in log_path.read_text()

    # (b) Non-signal uncaught exception in main() loop still cancels resting quotes in finally
    j2_path = tmp_path / "exc_j.sqlite3"
    j2 = Journal(str(j2_path))
    j2.record_decision(d, [], NOW)
    j2.persist_intent(
        quote_id="q:r-kill", decision_id="dec:r-kill", rfq_id="r-kill",
        price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    j2.mark_sent("q:r-kill", "vq-resting-2", NOW)
    j2.close()

    fake_t2 = _FakeTransport()
    tape_p = tmp_path / "empty_tape.jsonl"
    tape_p.write_text("")

    class _FakeEspn:
        def __init__(self, *a, **kw):
            pass

        def poll_once(self):
            pass

        def start(self):
            pass

        def stop(self):
            pass

        def snapshot(self):
            return GameStateSnapshot(games={}, fetched_at=NOW)

    class _FakeStream:
        connects = 0

        def __init__(self, *a, **kw):
            pass

        async def run(self):
            return None

        def stop(self):
            pass

    class _FakePrefilter:
        total_dropped = 0
        ignored_created = 0

        def __init__(self, *a, **kw):
            pass

        def drain_minute_counts(self, **kw):
            return {}

        def drain_admission_counts(self, **kw):
            return {}

    class _BoomQueue:
        expired_shed = 0

        def __init__(self, *a, **kw):
            pass

        def qsize(self):
            return 0

        def get(self, timeout=0):
            raise RuntimeError("unexpected loop crash")

    monkeypatch.setattr(s1_runner, "KalshiRFQTransport", lambda client, rfq_meta=None: fake_t2)
    monkeypatch.setattr(s1_runner, "EspnGameStatePoller", _FakeEspn)
    monkeypatch.setattr(s1_runner, "KalshiRFQStream", _FakeStream)
    monkeypatch.setattr(s1_runner, "load_private_key", lambda pem: object())
    monkeypatch.setattr(s1_runner, "WSEventPrefilter", _FakePrefilter)
    monkeypatch.setattr(s1_runner, "S1DeadlineEventQueue", _BoomQueue)

    with pytest.raises(RuntimeError, match="unexpected loop crash"):
        s1_runner.main([
            "--env", "demo", "--arm",
            "--journal", str(j2_path),
            "--tape", str(tape_p),
            "--log", str(tmp_path / "exc.log"),
        ])
    assert fake_t2.deleted == ["vq-resting-2"]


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


def test_r3_f2_leg_build_failure_is_fail_closed_abstention(tmp_path):
    r, j, t, tape_path, _ = _make_s1_harness(tmp_path)
    _write_tape(tape_path, NOW, include_leg1=False)
    r.tape = TapeConsensus(str(tape_path))
    assert r.tape.leg_detail("LEG1") is None
    assert r.tape.leg_constituents("LEG1") is None

    d = r.handle_event("rfq_created", _rfq_msg("r3-f2-fail"), received_ts=NOW)
    assert d is not None and d.action == cand.ABSTAIN
    assert d.reason == S1_LEG_BUILD_FAILED
    assert j.decision_for_rfq("r3-f2-fail")["reason"] == S1_LEG_BUILD_FAILED
    assert j.quote_for_rfq("r3-f2-fail") is None
    assert t.sent == []
    j.close()


def test_r3_f3_decision_uses_conservative_constituent_ts(tmp_path):
    # LEG1 has 3 qualifying books (dk's no side is 500s old; newest update is 2s old)
    # plus 1 stale-sided book (brs's no side is 700s old -> excluded by qualification).
    r, j, t, tape_path, _ = _make_s1_harness(tmp_path / "pass")
    rows = [
        # dk: yes 2s old, no 500s old -> qualifying, stalest qualifying side = NOW - 500.0
        {"tk": "LEG1", "book": "dk", "side": "yes", "prob": 0.50, "t": NOW - 2.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "dk", "side": "no", "prob": 0.50, "t": NOW - 500.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        # fd, mgm: fresh
        {"tk": "LEG1", "book": "fd", "side": "yes", "prob": 0.50, "t": NOW - 5.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "fd", "side": "no", "prob": 0.50, "t": NOW - 10.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "mgm", "side": "yes", "prob": 0.50, "t": NOW - 3.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "mgm", "side": "no", "prob": 0.50, "t": NOW - 20.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        # brs: stale-sided (700s old) -> excluded by qualification
        {"tk": "LEG1", "book": "brs", "side": "yes", "prob": 0.90, "t": NOW - 2.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "brs", "side": "no", "prob": 0.10, "t": NOW - 700.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
    ]
    for book in ("dk", "fd", "mgm"):
        rows.append({"tk": "LEG2", "book": book, "side": "yes", "prob": 0.50, "t": NOW - 1.0, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
        rows.append({"tk": "LEG2", "book": book, "side": "no", "prob": 0.50, "t": NOW - 1.0, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tape_path.write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    r.tape = TapeConsensus(str(tape_path))

    d = r.handle_event("rfq_created", _rfq_msg("r3-f3-cons"), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE
    dec = j.decision_for_rfq("r3-f3-cons")
    assert dec["legs"][0]["source_ts"] == pytest.approx(NOW - 500.0)
    j.close()

    # >= 3 book gate counts qualifying books only: 2 qualifying + 1 stale-sided -> S1_BOOK_COUNT
    r2, j2, t2, tp2, _ = _make_s1_harness(tmp_path / "two_qual")
    rows2 = [
        {"tk": "LEG1", "book": "dk", "side": "yes", "prob": 0.50, "t": NOW - 2.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "dk", "side": "no", "prob": 0.50, "t": NOW - 2.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "fd", "side": "yes", "prob": 0.50, "t": NOW - 3.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "fd", "side": "no", "prob": 0.50, "t": NOW - 3.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "mgm", "side": "yes", "prob": 0.50, "t": NOW - 2.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "mgm", "side": "no", "prob": 0.50, "t": NOW - 700.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
    ]
    for book in ("dk", "fd", "mgm"):
        rows2.append({"tk": "LEG2", "book": book, "side": "yes", "prob": 0.50, "t": NOW - 1.0, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
        rows2.append({"tk": "LEG2", "book": book, "side": "no", "prob": 0.50, "t": NOW - 1.0, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tp2.write_text("\n".join(json.dumps(x) for x in rows2) + "\n")
    r2.tape = TapeConsensus(str(tp2))
    d2 = r2.handle_event("rfq_created", _rfq_msg("r3-f3-bk"), received_ts=NOW)
    assert d2 is not None and d2.action == cand.ABSTAIN and d2.reason == S1_BOOK_COUNT
    assert t2.sent == []
    j2.close()


def test_r3_f3_last_look_declines_when_qualifying_books_below_three(tmp_path):
    r, j, t, tape_path, _ = _make_s1_harness(tmp_path, p1=0.50, p2=0.50)
    d = r.handle_event("rfq_created", _rfq_msg("r3-f3-ll"), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE

    # At confirm time, mgm has one stale side (700s old) -> only 2 books qualify,
    # even though the aggregate tape leg still exists with 3 books.
    rows = [
        {"tk": "LEG1", "book": "dk", "side": "yes", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "dk", "side": "no", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "fd", "side": "yes", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "fd", "side": "no", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "mgm", "side": "yes", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "LEG1", "book": "mgm", "side": "no", "prob": 0.50, "t": NOW - 700.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
    ]
    for book in ("dk", "fd", "mgm"):
        rows.append({"tk": "LEG2", "book": book, "side": "yes", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
        rows.append({"tk": "LEG2", "book": book, "side": "no", "prob": 0.50, "t": NOW, "bb_event": "nba:2026-12-26-POR-BOS", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tape_path.write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    r.tape = TapeConsensus(str(tape_path))
    assert r.tape.leg("LEG1") is not None

    res = r.handle_event("quote_accepted", {"quote_id": "vq-r3-f3-ll", "accepted_side": "no"}, received_ts=NOW)
    assert res == "DECLINED"
    assert j.quote_for_rfq("r3-f3-ll")["state"] == Q_DECLINED
    assert t.confirmed == []
    ev = json.loads(
        j._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='r3-f3-ll' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev["outcome"] == "decline" and ev["reason"] == "leg_market_gone"
    j.close()


def test_r3_f8_confirm_deadline_exceeded_declines(tmp_path, monkeypatch):
    mono_now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: mono_now[0])

    # Case 1: acceptance received 3.5s before confirm hook runs -> confirm_deadline_exceeded
    now_ref = [NOW]
    r1, j1, t1, _, _ = _make_s1_harness(tmp_path / "late", clock=lambda: now_ref[0])
    d1 = r1.handle_event("rfq_created", _rfq_msg("r3-f8-late"), received_ts=NOW)
    assert d1 is not None and d1.action == cand.QUOTE

    now_ref[0] = NOW + 3.5
    mono_now[0] = 1003.5
    res1 = r1.handle_event(
        "quote_accepted",
        {"quote_id": "vq-r3-f8-late", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=1000.0,
    )
    assert res1 == "DECLINED"
    assert t1.confirmed == []
    assert j1.quote_for_rfq("r3-f8-late")["state"] == Q_DECLINED
    ev1 = json.loads(
        j1._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='r3-f8-late' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev1["outcome"] == "decline" and ev1["reason"] == "confirm_deadline_exceeded"
    j1.close()

    # Case 2: acceptance received 1.0s before confirm hook runs -> normal checks run (confirms)
    now_ref2 = [NOW]
    mono_now[0] = 2001.0
    r2, j2, t2, _, _ = _make_s1_harness(tmp_path / "ontime", clock=lambda: now_ref2[0])
    d2 = r2.handle_event("rfq_created", _rfq_msg("r3-f8-ok"), received_ts=NOW)
    assert d2 is not None and d2.action == cand.QUOTE

    now_ref2[0] = NOW + 1.0
    res2 = r2.handle_event(
        "quote_accepted",
        {"quote_id": "vq-r3-f8-ok", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=2000.0,
    )
    assert res2 == "CONFIRMED"
    assert t2.confirmed == [("vq-r3-f8-ok", "r3-f8-ok")]
    ev2 = json.loads(
        j2._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='r3-f8-ok' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev2["outcome"] == "pass"
    assert "hook_duration_s" in ev2
    j2.close()

    # Case 3: 1.6s queue delay + 0.2s hook (1.8s total <= 3.0s) confirms (no double-count)
    now_ref3 = [NOW]
    mono_now[0] = 3001.6
    r3, j3, t3, _, _ = _make_s1_harness(tmp_path / "queued", clock=lambda: now_ref3[0])
    r3.handle_event("rfq_created", _rfq_msg("r3-f8-q"), received_ts=NOW)
    orig_hook3 = r3._basket_state_for_rfq

    def _hook_delay(rfq_id, now):
        res = orig_hook3(rfq_id, now)
        mono_now[0] += 0.2
        return res

    r3._basket_state_for_rfq = _hook_delay
    now_ref3[0] = NOW + 1.6
    res3 = r3.handle_event(
        "quote_accepted",
        {"quote_id": "vq-r3-f8-q", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=3000.0,
    )
    assert res3 == "CONFIRMED"
    assert t3.confirmed == [("vq-r3-f8-q", "r3-f8-q")]
    j3.close()


def test_r3_f7_kill_coordinator_cancels_resting_and_reports_uncertain(tmp_path):
    r, j, t, _, _ = _make_s1_harness(tmp_path)
    for rid, st, vqid in (("rest-1", Q_SENT, "vq-rest-1"), ("unc-1", Q_SEND_UNCERTAIN, None)):
        d = cand.Decision(
            cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
            fair_no=0.75, quote_price=0.75, tick_delta=0.0,
            component_games=("g1", "g2"), component_id=f"c:{rid}",
            event_date="2026-12-26", resolved_quantity=1.0,
        )
        j.record_decision(d, [], NOW)
        j.persist_intent(
            quote_id=f"q:{rid}", decision_id=f"dec:{rid}", rfq_id=rid,
            price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
            band="primary", component_id=f"c:{rid}", event_date="2026-12-26",
            fair_at_submission=0.75, ts=NOW,
        )
        if st == Q_SENT:
            j.mark_sent(f"q:{rid}", vqid, NOW)
        else:
            j.set_quote_state(f"q:{rid}", st, NOW)

    # Simulate frozen engine's direct journal.trip_kill path (no cancels issued yet)
    j.trip_kill("wrong-side acceptance", ts=NOW)
    assert t.deleted == []

    res = r.kill_recovery_sweep(NOW + 1.0)
    assert t.deleted == ["vq-rest-1"]
    assert res["killed"] is True
    assert res["cancelled"] == 1
    assert res["counts_by_state"][Q_SEND_UNCERTAIN] == 1
    assert res["counts_by_state"][Q_CANCEL_PENDING] == 1
    assert res["unresolved"] == 2

    recovery_file = tmp_path / "kill_recovery.json"
    assert recovery_file.exists()
    data = json.loads(recovery_file.read_text())
    assert data["reason"] == "wrong-side acceptance"
    assert data["counts_by_state"][Q_SEND_UNCERTAIN] == 1
    assert data["unresolved"] == 2
    evs = j._c.execute("SELECT * FROM events WHERE kind='kill_recovery_sweep'").fetchall()
    assert len(evs) == 1
    j.close()


def test_r3_f7_guard_starts_killed_inactive_service_for_recovery(tmp_path):
    state_dir = tmp_path / "s1_state"
    state_dir.mkdir()
    (state_dir / s1_sg.UNIT_NAME).write_text("[Unit]\nDescription=s1\n")
    jpath = str(state_dir / "journal.sqlite3")
    j = Journal(jpath)
    j.trip_kill("manual_stop", ts=1000.0)
    j.close()

    dest = tmp_path / "etc" / s1_sg.UNIT_NAME
    dest.parent.mkdir()
    calls_inactive = []

    def run_inactive(cmd):
        calls_inactive.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    out1 = io.StringIO()
    rc1 = s1_sg.ensure_service(
        state_dir=str(state_dir),
        journal_path=jpath,
        unit_dest=str(dest),
        run_fn=run_inactive,
        stdout=out1,
    )
    assert rc1 == 3
    assert dest.exists()
    assert ["systemctl", "start", s1_sg.UNIT_NAME] in calls_inactive
    assert "service_guard_killed_recovery_start" in out1.getvalue()

    # Killed + active -> no start call, alert-only
    calls_active = []

    def run_active(cmd):
        calls_active.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 0, "active"
        return 0, ""

    out2 = io.StringIO()
    rc2 = s1_sg.ensure_service(
        state_dir=str(state_dir),
        journal_path=jpath,
        unit_dest=str(dest),
        run_fn=run_active,
        stdout=out2,
    )
    assert rc2 == 3
    assert not any(c[1] == "start" for c in calls_active)
    assert "service_guard_killed_no_start" in out2.getvalue()


def test_r4_c1_send_boundary_stale_leg_and_snapshot_budget_fail_closed(tmp_path):
    from journal import Q_SEND_UNCERTAIN
    from s1_engine import S1SendBoundaryViolation

    # 1. Stale leg aged past 600s between decision and send (within 250ms snapshot budget)
    #    -> guard raises, wrapped transport never called
    now_ref = [NOW]
    j1 = Journal(str(tmp_path / "j1.sqlite3"))
    t1 = _FakeTransport()
    cfg = s1_candidate_config()
    eng1 = S1Engine(
        j1, cfg=cfg, risk_cfg=s1_risk_config(), transport=t1, armed=True,
        env={ENABLE_ENV_FLAG: "1"}, clock=lambda: now_ref[0],
    )
    orig_persist = j1.persist_intent

    def _persist_with_leg_delay(**kw):
        orig_persist(**kw)
        now_ref[0] = NOW + 0.20  # 200ms <= 250ms snapshot budget, but leg 599.9 -> 600.1s > 600s

    j1.persist_intent = _persist_with_leg_delay
    rfq_stale = cand.RFQInput(
        rfq_id="r4-c1-stale",
        market_ticker="MVE",
        legs=(
            cand.LegInput("L1", "yes", "nba", "g1", 0.50, NOW - 599.9, NOW + 300 * 60),
            cand.LegInput("L2", "yes", "nba", "g2", 0.50, NOW - 10.0, NOW + 300 * 60),
        ),
        contracts=1.0,
    )
    eng1.process_rfq(rfq_stale, snapshot_ts=NOW, now=NOW)
    assert t1.sent == []
    assert j1.quote_for_rfq("r4-c1-stale")["state"] == Q_SEND_UNCERTAIN
    assert j1.meta_get("sends_paused") == "send_uncertain"
    evs1 = [
        json.loads(r["payload_json"])
        for r in j1._c.execute("SELECT payload_json FROM events WHERE kind='s1_send_boundary'").fetchall()
    ]
    assert len(evs1) == 1
    assert evs1[0]["outcome"] == "blocked"
    assert evs1[0]["reason"] == "leg_input_age_exceeded"
    assert evs1[0]["oldest_constituent_age_s"] == pytest.approx(600.1)
    assert evs1[0]["decision_to_send_latency_ms"] == pytest.approx(200.0)
    j1.close()

    # 2. Snapshot budget (> 250ms) exceeded at send -> guard raises, wrapped transport never called
    now_ref2 = [NOW]
    j2 = Journal(str(tmp_path / "j2.sqlite3"))
    t2 = _FakeTransport()
    eng2 = S1Engine(
        j2, cfg=cfg, risk_cfg=s1_risk_config(), transport=t2, armed=True,
        env={ENABLE_ENV_FLAG: "1"}, clock=lambda: now_ref2[0],
    )
    orig_persist2 = j2.persist_intent

    def _persist_with_snap_delay(**kw):
        orig_persist2(**kw)
        now_ref2[0] = NOW + 0.300  # 300ms > 250ms snapshot budget

    j2.persist_intent = _persist_with_snap_delay
    rfq_snap = cand.RFQInput(
        rfq_id="r4-c1-snap",
        market_ticker="MVE",
        legs=(
            cand.LegInput("L1", "yes", "nba", "g1", 0.50, NOW - 10.0, NOW + 300 * 60),
            cand.LegInput("L2", "yes", "nba", "g2", 0.50, NOW - 10.0, NOW + 300 * 60),
        ),
        contracts=1.0,
    )
    eng2.process_rfq(rfq_snap, snapshot_ts=NOW, now=NOW)
    assert t2.sent == []
    assert j2.quote_for_rfq("r4-c1-snap")["state"] == Q_SEND_UNCERTAIN
    evs2 = json.loads(
        j2._c.execute("SELECT payload_json FROM events WHERE kind='s1_send_boundary'").fetchone()["payload_json"]
    )
    assert evs2["outcome"] == "blocked"
    assert evs2["reason"] == "snapshot_to_transmission_exceeded"
    j2.close()

    # 3. Fresh context -> send succeeds & s1_send_boundary records pass latency & age
    now_ref3 = [NOW]
    j3 = Journal(str(tmp_path / "j3.sqlite3"))
    t3 = _FakeTransport()
    eng3 = S1Engine(
        j3, cfg=cfg, risk_cfg=s1_risk_config(), transport=t3, armed=True,
        env={ENABLE_ENV_FLAG: "1"}, clock=lambda: now_ref3[0],
    )
    orig_persist3 = j3.persist_intent

    def _persist_fast(**kw):
        orig_persist3(**kw)
        now_ref3[0] = NOW + 0.050

    j3.persist_intent = _persist_fast
    rfq_ok = cand.RFQInput(
        rfq_id="r4-c1-ok",
        market_ticker="MVE",
        legs=(
            cand.LegInput("L1", "yes", "nba", "g1", 0.50, NOW - 20.0, NOW + 300 * 60),
            cand.LegInput("L2", "yes", "nba", "g2", 0.50, NOW - 10.0, NOW + 300 * 60),
        ),
        contracts=1.0,
    )
    eng3.process_rfq(rfq_ok, snapshot_ts=NOW, now=NOW)
    assert len(t3.sent) == 1
    evs3 = json.loads(
        j3._c.execute("SELECT payload_json FROM events WHERE kind='s1_send_boundary'").fetchone()["payload_json"]
    )
    assert evs3["outcome"] == "pass"
    assert evs3["decision_to_send_latency_ms"] == pytest.approx(50.0)
    assert evs3["oldest_constituent_age_s"] == pytest.approx(20.05)
    j3.close()

    # 4. Missing context on standalone guard fails closed and logs context_missing=True
    logged_evs = []
    guard_missing = S1TransportGuard(
        _FakeTransport(), clock=lambda: NOW, event_sink=lambda k, ref, p, ts: logged_evs.append((k, ref, p))
    )
    with pytest.raises(S1SendBoundaryViolation):
        guard_missing.send_quote("r4-missing", "0.0000", "0.7500")
    assert logged_evs[0][0] == "s1_send_boundary"
    assert logged_evs[0][2]["context_missing"] is True


def test_r4_c2_confirm_deadline_enforced_at_confirm_call(tmp_path, monkeypatch):
    import time as time_mod
    from journal import Q_CONFIRMED

    mono_now = [1000.0]
    monkeypatch.setattr(time_mod, "monotonic", lambda: mono_now[0])

    # 1. Delay injected AFTER _basket_state_for_rfq hook runs (> 3.0s) -> DECLINED at confirm call
    r, j, t, _, _ = _make_s1_harness(tmp_path / "post_hook")
    d = r.handle_event("rfq_created", _rfq_msg("r4-c2-late"), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE

    orig_hook = r._basket_state_for_rfq

    def _slow_hook(rfq_id, now):
        res = orig_hook(rfq_id, now)
        mono_now[0] += 3.2  # hook passed, then 3.2s elapsed before confirm_quote
        return res

    r._basket_state_for_rfq = _slow_hook
    res = r.handle_event(
        "quote_accepted",
        {"quote_id": "vq-r4-c2-late", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=mono_now[0],
    )
    assert res == "DECLINED"
    assert t.confirmed == []
    q_row = j.quote_for_rfq("r4-c2-late")
    assert q_row["state"] == Q_DECLINED
    assert q_row["note"] == "confirm_deadline_exceeded"
    ev = json.loads(
        j._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='r4-c2-late' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev["outcome"] == "decline"
    assert ev["reason"] == "confirm_deadline_exceeded"
    assert ev["anchor"] == "receipt_mono"
    assert ev["receipt_to_confirm_call_s"] >= 3.2
    j.close()

    # 2. Within-deadline acceptance -> CONFIRMED and transport called
    mono_now[0] = 2000.0
    r2, j2, t2, _, _ = _make_s1_harness(tmp_path / "ontime")
    r2.handle_event("rfq_created", _rfq_msg("r4-c2-ok"), received_ts=NOW)
    orig_hook2 = r2._basket_state_for_rfq

    def _fast_hook(rfq_id, now):
        res = orig_hook2(rfq_id, now)
        mono_now[0] += 0.5
        return res

    r2._basket_state_for_rfq = _fast_hook
    res2 = r2.handle_event(
        "quote_accepted",
        {"quote_id": "vq-r4-c2-ok", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=mono_now[0],
    )
    assert res2 == "CONFIRMED"
    assert t2.confirmed == [("vq-r4-c2-ok", "r4-c2-ok")]
    assert j2.quote_for_rfq("r4-c2-ok")["state"] == Q_CONFIRMED
    j2.close()

    # 3. Direct engine call without stashed receipt anchor fails closed (R1);
    #    stashed note_acceptance enforces receipt_mono deadline.
    mono_now[0] = 3000.0
    r3, j3, t3, _, _ = _make_s1_harness(tmp_path / "direct")
    r3.handle_event("rfq_created", _rfq_msg("r4-c2-dir-miss"), received_ts=NOW)
    res3_miss = r3.engine.on_quote_accepted("q:r4-c2-dir-miss", "no", 0.75, True, True, now=NOW)
    assert res3_miss == "DECLINED"
    assert t3.confirmed == []
    assert j3.quote_for_rfq("r4-c2-dir-miss")["note"] == "confirm_anchor_unavailable"
    ev3_miss = json.loads(
        j3._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='r4-c2-dir-miss' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev3_miss["anchor"] == "missing"

    r3.handle_event("rfq_created", _rfq_msg("r4-c2-dir"), received_ts=NOW)
    r3.engine.note_acceptance("q:r4-c2-dir", NOW, mono_now[0], handler_entry_mono=mono_now[0])
    mono_now[0] += 3.5
    res3 = r3.engine.on_quote_accepted("q:r4-c2-dir", "no", 0.75, True, True, now=NOW)
    assert res3 == "DECLINED"
    assert t3.confirmed == []
    assert j3.quote_for_rfq("r4-c2-dir")["note"] == "confirm_deadline_exceeded"
    ev3 = json.loads(
        j3._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='r4-c2-dir' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev3["anchor"] == "receipt_mono"
    j3.close()


def test_r4_c2_differential_equivalence_with_base_engine(tmp_path):
    from engine import Engine

    scenarios = [
        ("ignored", "not_sent", "no", 0.75, True, True, False),
        ("wrong_side", "sent", "yes", 0.75, True, True, False),
        ("missing_fair", "sent", "no", None, True, True, False),
        ("stale_inputs", "sent", "no", 0.75, False, True, False),
        ("bad_game", "sent", "no", 0.75, True, False, False),
        ("fair_fall", "sent", "no", 0.745, True, True, False),
        ("confirm_boom", "sent", "no", 0.75, True, True, True),
        ("clean_ok", "sent", "no", 0.75, True, True, False),
    ]
    for name, init_state, side, fair_now, fresh, game_ok, boom_confirm in scenarios:
        class _T(_FakeTransport):
            def confirm_quote(self, venue_quote_id: str, rfq_id: str):
                if boom_confirm:
                    raise RuntimeError("venue confirm error")
                super().confirm_quote(venue_quote_id, rfq_id)

        results = []
        for idx, eng_cls in enumerate((Engine, S1Engine)):
            j = Journal(str(tmp_path / f"j_{name}_{idx}.sqlite3"))
            t = _T()
            eng = eng_cls(
                j, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
                transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
            )
            if init_state == "sent":
                d = cand.Decision(
                    cand.QUOTE, cand.QUOTE, f"r-{name}", band="primary", arm="live",
                    fair_no=0.75, quote_price=0.75, tick_delta=0.0,
                    component_games=("g1", "g2"), component_id="c1",
                    event_date="2026-12-26", resolved_quantity=1.0,
                )
                j.record_decision(d, [], NOW)
                j.persist_intent(
                    quote_id=f"q:r-{name}", decision_id=f"dec:r-{name}", rfq_id=f"r-{name}",
                    price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
                    band="primary", component_id="c1", event_date="2026-12-26",
                    fair_at_submission=0.75, ts=NOW,
                )
                j.mark_sent(f"q:r-{name}", f"vq-{name}", NOW)
                if isinstance(eng, S1Engine):
                    now_m = time.monotonic()
                    eng.note_acceptance(f"q:r-{name}", NOW, now_m, handler_entry_mono=now_m)
            res = eng.on_quote_accepted(f"q:r-{name}", side, fair_now, fresh, game_ok, now=NOW)
            q_after = j.get_quote(f"q:r-{name}")
            results.append((res, q_after["state"] if q_after else None, j.killed, len(t.confirmed)))
            j.close()
        assert results[0] == results[1], f"mismatch on {name}: {results}"

    # R1 requirement: without a stashed monotonic receipt anchor, S1Engine fails closed.
    j_no_anchor = Journal(str(tmp_path / "j_no_anchor.sqlite3"))
    t_no_anchor = _FakeTransport()
    eng_no_anchor = S1Engine(
        j_no_anchor, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=t_no_anchor, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    d_na = cand.Decision(
        cand.QUOTE, cand.QUOTE, "r-no-anchor", band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=("g1", "g2"), component_id="c1",
        event_date="2026-12-26", resolved_quantity=1.0,
    )
    j_no_anchor.record_decision(d_na, [], NOW)
    j_no_anchor.persist_intent(
        quote_id="q:r-no-anchor", decision_id="dec:r-no-anchor", rfq_id="r-no-anchor",
        price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    j_no_anchor.mark_sent("q:r-no-anchor", "vq-no-anchor", NOW)
    assert eng_no_anchor.on_quote_accepted("q:r-no-anchor", "no", 0.75, True, True, now=NOW) == "DECLINED"
    assert j_no_anchor.get_quote("q:r-no-anchor")["note"] == "confirm_anchor_unavailable"
    assert t_no_anchor.confirmed == []
    j_no_anchor.close()


def test_r4_c3_kill_recovery_resolves_cancel_pending_and_send_uncertain(tmp_path):
    from journal import Q_ACKED, Q_UNSENT
    from s1_runner import SEND_UNCERTAIN_ABSENT_ROUNDS, SEND_UNCERTAIN_GRACE_S, run_kill_recovery

    def _seed_quote_state(j: Journal, rid: str, state: str, vqid: str | None, created_ts: float):
        d = cand.Decision(
            cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
            fair_no=0.75, quote_price=0.75, tick_delta=0.0,
            component_games=("g1", "g2"), component_id=f"c:{rid}",
            event_date="2026-12-26", resolved_quantity=1.0,
        )
        j.record_decision(d, [], created_ts)
        j.persist_intent(
            quote_id=f"q:{rid}", decision_id=f"dec:{rid}", rfq_id=rid,
            price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
            band="primary", component_id=f"c:{rid}", event_date="2026-12-26",
            fair_at_submission=0.75, ts=created_ts,
        )
        if state == Q_SENT and vqid:
            j.mark_sent(f"q:{rid}", vqid, created_ts)
        else:
            j.set_quote_state(f"q:{rid}", state, created_ts, venue_quote_id=vqid)

    # 1a. Cancel-pending open on venue -> delete retried in round 1, then absent -> CANCELLED
    j1 = Journal(str(tmp_path / "j1.sqlite3"))
    t1 = _FakeTransport()
    eng1 = S1Engine(
        j1, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=t1, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    _seed_quote_state(j1, "cp-1", Q_CANCEL_PENDING, "vq-cp-1", NOW)
    j1.trip_kill("test_kill", NOW)

    class _ClientCP:
        def __init__(self):
            self.calls = 0

        def get_quotes(self, status=None):
            self.calls += 1
            if self.calls == 1:
                return [{"id": "vq-cp-1", "rfq_id": "cp-1"}]
            return []

    res1 = run_kill_recovery(j1, eng1, _ClientCP(), clock=lambda: NOW + 5.0, max_rounds=5)
    assert t1.deleted == ["vq-cp-1"]
    assert j1.get_quote("q:cp-1")["state"] == Q_CANCELLED
    assert res1["unresolved"] == 0
    assert res1["escalated"] is False
    assert res1["rounds"] == 2
    j1.close()

    # 1b. Send-uncertain found open on venue during kill recovery -> deleted, held in
    #     Q_CANCEL_PENDING (never ACK-and-forget); once lookup shows not open -> Q_CANCELLED
    j1b = Journal(str(tmp_path / "j1b.sqlite3"))
    t1b = _FakeTransport()
    eng1b = S1Engine(
        j1b, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=t1b, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    _seed_quote_state(j1b, "su-found", Q_SEND_UNCERTAIN, None, NOW)
    j1b.meta_set("sends_paused", "send_uncertain")
    j1b.trip_kill("test_kill", NOW)

    class _ClientSU:
        def __init__(self):
            self.still_open = True

        def get_quotes(self, status=None):
            if self.still_open:
                return [{"id": "vq-su-1", "rfq_id": "su-found"}]
            return []

    client_su = _ClientSU()
    res1b_open = run_kill_recovery(j1b, eng1b, client_su, clock=lambda: NOW + 5.0, max_rounds=2)
    assert t1b.deleted == ["vq-su-1", "vq-su-1"]
    assert j1b.get_quote("q:su-found")["state"] == Q_CANCEL_PENDING
    assert j1b.get_quote("q:su-found")["venue_quote_id"] == "vq-su-1"
    assert j1b.meta_get("sends_paused") == "send_uncertain"
    assert res1b_open["unresolved"] == 1
    assert res1b_open["escalated"] is True

    client_su.still_open = False
    res1b_done = run_kill_recovery(j1b, eng1b, client_su, clock=lambda: NOW + 6.0, max_rounds=2)
    assert j1b.get_quote("q:su-found")["state"] == Q_CANCELLED
    assert j1b.meta_get("sends_paused") is None
    assert res1b_done["unresolved"] == 0
    assert res1b_done["escalated"] is False
    j1b.close()

    # 2. Send-uncertain absent for 2 rounds past 120s grace -> Q_UNSENT and sends resumed;
    #    within grace (<= 120s) stays Q_SEND_UNCERTAIN and escalates.
    j2 = Journal(str(tmp_path / "j2.sqlite3"))
    t2 = _FakeTransport()
    clk2 = [NOW]
    eng2 = S1Engine(
        j2, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=t2, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: clk2[0],
    )
    _seed_quote_state(j2, "su-old", Q_SEND_UNCERTAIN, None, NOW - (SEND_UNCERTAIN_GRACE_S + 10.0))
    j2.meta_set("sends_paused", "send_uncertain")
    j2.trip_kill("test_kill", NOW)

    class _EmptyClient:
        def get_quotes(self, status=None):
            return []

    # Round 1 at NOW records first_absent_ts; immediate round still within grace -> unresolved
    res2_pending = run_kill_recovery(
        j2, eng2, _EmptyClient(), clock=lambda: clk2[0], max_rounds=1
    )
    assert j2.get_quote("q:su-old")["state"] == Q_SEND_UNCERTAIN
    assert res2_pending["unresolved"] == 1

    # Round 2 past 120s grace from first_absent_ts -> Q_UNSENT and sends resumed
    clk2[0] = NOW + SEND_UNCERTAIN_GRACE_S + 1.0
    res2 = run_kill_recovery(
        j2, eng2, _EmptyClient(), clock=lambda: clk2[0], max_rounds=1
    )
    assert j2.get_quote("q:su-old")["state"] == Q_UNSENT
    assert j2.meta_get("sends_paused") is None
    assert res2["unresolved"] == 0
    assert res2["escalated"] is False
    j2.close()

    # 3. Unresolved after max_rounds -> escalated=True in returned dict and kill_recovery.json
    j3 = Journal(str(tmp_path / "j3.sqlite3"))
    t3 = _FakeTransport()
    eng3 = S1Engine(
        j3, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=t3, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    _seed_quote_state(j3, "cp-stuck", Q_CANCEL_PENDING, "vq-stuck", NOW)
    j3.trip_kill("test_kill", NOW)

    class _StuckClient:
        def get_quotes(self, status=None):
            return [{"id": "vq-stuck", "rfq_id": "cp-stuck"}]

    res3 = run_kill_recovery(j3, eng3, _StuckClient(), clock=lambda: NOW, max_rounds=3)
    assert res3["escalated"] is True
    assert res3["unresolved"] == 1
    assert res3["rounds"] == 3
    status_data = json.loads((tmp_path / "kill_recovery.json").read_text())
    assert status_data["escalated"] is True
    assert status_data["unresolved"] == 1
    j3.close()


def test_r4_c3_startup_killed_paths_run_coordinator_and_warn_unarmed(tmp_path, monkeypatch):
    # 1. Killed + --arm runs run_kill_recovery (resolving CANCEL_PENDING absent on venue)
    j_path = tmp_path / "arm_killed.sqlite3"
    j = Journal(str(j_path))
    d = cand.Decision(
        cand.QUOTE, cand.QUOTE, "r-cp-start", band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=("g1", "g2"), component_id="c1", event_date="2026-12-26", resolved_quantity=1.0,
    )
    j.record_decision(d, [], NOW)
    j.persist_intent(
        quote_id="q:r-cp-start", decision_id="dec:r-cp-start", rfq_id="r-cp-start",
        price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    j.set_quote_state("q:r-cp-start", Q_CANCEL_PENDING, NOW, venue_quote_id="vq-cp-start")
    j.meta_set("kill_recovery_absent_rounds:q:r-cp-start", "1")
    j.meta_set("kill_recovery_first_absent_ts:q:r-cp-start", str(time.time() - 200.0))
    j.trip_kill("manual_stop", NOW)
    j.close()

    class _Client:
        def get_quotes(self, status=None):
            return []

    monkeypatch.setattr(s1_runner, "load_kalshi_credentials", lambda env: ("kid", b"pem"))
    monkeypatch.setattr(s1_runner, "_build_client", lambda env, arm, k, p: (_Client(), env))
    monkeypatch.setattr(s1_runner, "KalshiRFQTransport", lambda client, rfq_meta=None: _FakeTransport())

    rc = s1_runner.main([
        "--env", "demo", "--arm", "--journal", str(j_path), "--log", str(tmp_path / "arm.log"),
    ])
    assert rc == 0
    j_chk = Journal(str(j_path))
    assert j_chk.get_quote("q:r-cp-start")["state"] == Q_CANCELLED
    j_chk.close()
    kr = json.loads((tmp_path / "kill_recovery.json").read_text())
    assert kr["unresolved"] == 0 and kr["escalated"] is False

    # 2. Killed + unarmed with reserved quote logs startup_killed_unarmed_reserved
    j2_path = tmp_path / "unarm_killed.sqlite3"
    j2 = Journal(str(j2_path))
    j2.record_decision(d, [], NOW)
    j2.persist_intent(
        quote_id="q:r-cp-start", decision_id="dec:r-cp-start", rfq_id="r-cp-start",
        price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    j2.set_quote_state("q:r-cp-start", Q_SEND_UNCERTAIN, NOW)
    j2.trip_kill("manual_stop", NOW)
    j2.close()

    log2 = tmp_path / "unarm.log"
    rc2 = s1_runner.main(["--env", "demo", "--journal", str(j2_path), "--log", str(log2)])
    assert rc2 == 0
    assert "startup_killed_unarmed_reserved" in log2.read_text()


def test_r4_l3_d4_leg_build_failed_preserves_timing_and_unknown_timing(tmp_path):
    from s1_read import compute_strata

    # 1. Recoverable timing (in control_window, 30m out): tape missing LEG1, ESPN has starts
    r, j, t, tape_path, _ = _make_s1_harness(tmp_path / "rec", tip_offset_sec=30 * 60)
    _write_tape(tape_path, NOW, include_leg1=False)
    r.tape = TapeConsensus(str(tape_path))

    s1_rid = _rfq_id_for_frozen_split("r4-d4-rec", "control")
    d = r.handle_event("rfq_created", _rfq_msg(s1_rid), received_ts=NOW)
    assert d is not None and d.action == cand.ABSTAIN and d.reason == S1_LEG_BUILD_FAILED
    assert d.component_games == ()
    dec = j.decision_for_rfq(s1_rid)
    assert len(dec["legs"]) == 2
    assert dec["legs"][0]["game_start_ts"] == pytest.approx(NOW + 30 * 60)
    evs = j._c.execute(
        "SELECT payload_json FROM events WHERE kind='s1_leg_build_failed' AND ref=?",
        (s1_rid,),
    ).fetchall()
    assert len(evs) == 1
    evp = json.loads(evs[0]["payload_json"])
    assert evp["assignment"] == "control"
    assert evp["n_legs"] == 2 and evp["n_legs_with_start"] == 2

    # 2. Unrecoverable timing (no ESPN match): lands in unknown_timing, never dropped
    r._espn_state = lambda: GameStateSnapshot(games={}, fetched_at=NOW)
    live_rid = _rfq_id_for_frozen_split("r4-d4-unk", "live")
    d_unk = r.handle_event("rfq_created", _rfq_msg(live_rid), received_ts=NOW)
    assert d_unk is not None and d_unk.reason == S1_LEG_BUILD_FAILED
    dec_unk = j.decision_for_rfq(live_rid)
    assert all(l["game_start_ts"] is None for l in dec_unk["legs"])

    clv_store = ClvStore(str(tmp_path / "rec" / "clv.sqlite3"))
    strata = compute_strata(clv_store, j)
    assert strata["leg_build_failed_decisions"] == 2
    assert strata["leg_build_failed_unknown_timing"] == 1
    bal = strata["overlap_split_balance"]
    assert bal["total"]["s1_stratum"]["decisions"] == 1
    assert bal["unknown_timing"]["control_live"]["decisions"] == 1
    clv_store.close()
    j.close()
