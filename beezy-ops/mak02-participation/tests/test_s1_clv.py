"""Tests for OPS-225 S1 ClvStore, closing tracker, and CLV auto-halt."""

from __future__ import annotations

import json

import pytest

from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_clv import ClvStore
from s1_config import s1_candidate_config, s1_risk_config
from s1_engine import S1Engine
from s1_runner import S1Runner

NOW = 1798300000.0
START = NOW + 3600.0


class _FakeTransport:
    def __init__(self):
        self.deleted: list[str] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        return f"vq-{rfq_id}", 5.0

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        pass


def test_clv_store_signs_pooled_mean_and_unfilled(tmp_path):
    store = ClvStore(str(tmp_path / "s1_clv.sqlite3"))

    # Filled 2-leg print: leg1 fell 0.60 -> 0.55 (+0.05), leg2 rose 0.40 -> 0.42 (-0.02)
    # mean_leg_clv = +0.015
    store.record_print(
        rfq_id="rfq-f1",
        quote_id="q:rfq-f1",
        band="primary",
        quote_price=0.77,
        fair_no=0.76,
        reserve=0.01,
        ts=NOW,
        legs=[
            {"ticker": "L1", "side": "yes", "game_key": "g1", "start_ts": START, "p_quote": 0.60},
            {"ticker": "L2", "side": "no", "game_key": "g2", "start_ts": START, "p_quote": 0.40},
        ],
    )
    store.mark_filled("rfq-f1")
    assert len(store.open_print_legs()) == 2
    assert store.record_leg_close("rfq-f1", "L1", 0.55, closed_ts=START) is False
    assert store.record_leg_close("rfq-f1", "L2", 0.42, closed_ts=START) is True
    assert store.open_print_legs() == []

    # Second filled print with 1 leg (total 3 legs pooled): 0.50 -> 0.53 (-0.03)
    store.record_print(
        rfq_id="rfq-f2",
        quote_id="q:rfq-f2",
        band="primary",
        quote_price=0.76,
        fair_no=0.75,
        reserve=0.01,
        ts=NOW,
        legs=[
            {"ticker": "L3", "side": "yes", "game_key": "g3", "start_ts": START, "p_quote": 0.50},
        ],
    )
    store.mark_filled("rfq-f2")
    assert store.record_leg_close("rfq-f2", "L3", 0.53, closed_ts=START) is True

    # Unfilled print: 0.50 -> 0.40 (+0.10) — counts in unfilled stats, NOT in fills_clv
    store.record_print(
        rfq_id="rfq-u1",
        quote_id="q:rfq-u1",
        band="primary",
        quote_price=0.76,
        fair_no=0.75,
        reserve=0.01,
        ts=NOW,
        legs=[
            {"ticker": "L4", "side": "yes", "game_key": "g4", "start_ts": START, "p_quote": 0.50},
        ],
    )
    assert store.record_leg_close("rfq-u1", "L4", 0.40, closed_ts=START) is True

    n_fills, pooled_mean, n_legs = store.fills_clv()
    assert n_fills == 2
    assert n_legs == 3
    # (0.05 - 0.02 - 0.03) / 3 = 0.0
    assert pooled_mean == pytest.approx(0.0)

    summary = store.summary()
    assert summary["prints_recorded"] == 3
    assert summary["fills"] == 2
    assert summary["unfilled_closed"] == 1
    assert summary["fills_with_clv"] == 2
    assert summary["mean_leg_clv_fills"] == pytest.approx(0.0)
    assert summary["mean_leg_clv_unfilled"] == pytest.approx(0.10)
    store.close()


def _seed_clv_fills(store: ClvStore, count: int, clv_per_leg: float) -> None:
    p_quote = 0.50
    p_close = p_quote - clv_per_leg
    for i in range(count):
        rid = f"rfq-{i}"
        store.record_print(
            rfq_id=rid,
            quote_id=f"q:{rid}",
            band="primary",
            quote_price=0.76,
            fair_no=0.75,
            reserve=0.01,
            ts=NOW,
            legs=[
                {"ticker": f"T{i}", "side": "yes", "game_key": f"g{i}", "start_ts": START, "p_quote": p_quote},
            ],
        )
        store.mark_filled(rid)
        store.record_leg_close(rid, f"T{i}", p_close, closed_ts=START)


def _make_runner_for_clv(tmp_path, store: ClvStore, snap: GameStateSnapshot, logs: list | None = None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    tape_path = tmp_path / "tape.jsonl"
    rows = []
    for tk, p, ev in (("L1", 0.50, "nba:2026-12-26-CHI-MIA"), ("L2", 0.50, "nba:2026-12-26-POR-BOS")):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tape_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    tape = TapeConsensus(str(tape_path))
    journal = Journal(str(tmp_path / "journal.sqlite3"))
    transport = _FakeTransport()
    engine = S1Engine(
        journal, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=transport, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    runner = S1Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=lambda: snap,
        transport=transport,
        cfg=s1_candidate_config(),
        log_fn=(lambda lvl, ev, **kw: logs.append((lvl, ev, kw))) if logs is not None else None,
        clock=lambda: NOW,
        clv_store=store,
    )
    return runner, journal


def test_clv_auto_halt_thresholds(tmp_path):
    snap = GameStateSnapshot(games={}, fetched_at=NOW)

    # 19 fills at -0.02 -> no halt
    s19 = ClvStore(str(tmp_path / "clv19.sqlite3"))
    _seed_clv_fills(s19, 19, -0.02)
    r19, j19 = _make_runner_for_clv(tmp_path / "r19", s19, snap)
    r19.clv_sweep(NOW)
    assert not j19.killed
    assert r19._clv_halt_tripped is False
    j19.close()
    s19.close()

    # 20 fills at -0.014 -> no halt
    s_ok = ClvStore(str(tmp_path / "clv_ok.sqlite3"))
    _seed_clv_fills(s_ok, 20, -0.014)
    r_ok, j_ok = _make_runner_for_clv(tmp_path / "rok", s_ok, snap)
    r_ok.clv_sweep(NOW)
    assert not j_ok.killed
    assert r_ok._clv_halt_tripped is False
    j_ok.close()
    s_ok.close()

    # 20 fills at -0.02 -> trips kill and sets flag
    s20 = ClvStore(str(tmp_path / "clv20.sqlite3"))
    _seed_clv_fills(s20, 20, -0.02)
    logs: list = []
    r20, j20 = _make_runner_for_clv(tmp_path / "r20", s20, snap, logs=logs)
    r20.clv_sweep(NOW)
    assert j20.killed
    assert "S1 CLV auto-halt" in (j20.kill_reason or "")
    assert r20._clv_halt_tripped is True
    assert any(ev == "s1_clv_auto_halt" for _, ev, _ in logs)
    j20.close()
    s20.close()


def test_clv_sweep_pregame_capture_and_missing_fallback(tmp_path):
    store = ClvStore(str(tmp_path / "clv_sweep.sqlite3"))
    store.record_print(
        rfq_id="rfq-sw",
        quote_id="q:rfq-sw",
        band="primary",
        quote_price=0.76,
        fair_no=0.75,
        reserve=0.01,
        ts=NOW,
        legs=[
            {"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": START, "p_quote": 0.55},
            {"ticker": "MISS", "side": "no", "game_key": "nba:2026-12-26:POR@BOS", "start_ts": START, "p_quote": 0.45},
        ],
    )
    snap_pre = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", START, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", START, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )
    logs: list = []
    runner, journal = _make_runner_for_clv(tmp_path, store, snap_pre, logs=logs)

    # Pregame sweep captures L1 (0.50); MISS is absent from tape
    assert runner.clv_sweep(NOW + 100.0) == 0
    assert runner._clv_last_pregame["L1"] == pytest.approx(0.50)

    # Right after start (START + 60 <= START + 900): L1 closes from pregame cache, MISS stays open
    snap_in = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", START, "in", "STATUS_IN_PROGRESS", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", START, "in", "STATUS_IN_PROGRESS", "BOS", "POR"),
        },
        fetched_at=START + 60.0,
    )
    runner._espn_state = lambda: snap_in
    assert runner.clv_sweep(START + 60.0) == 1
    still_open = [leg for leg in store.open_print_legs() if leg["p_close"] is None]
    assert len(still_open) == 1
    assert still_open[0]["ticker"] == "MISS"

    # Past start + 900 with MISS still absent -> falls back to p_quote (CLV=0) with warning
    assert runner.clv_sweep(START + 901.0) == 1
    assert store.open_print_legs() == []
    assert any(ev == "s1_clv_close_missing" for _, ev, _ in logs)
    journal.close()
    store.close()
