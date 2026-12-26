"""Tests for OPS-225 S1 ClvStore, closing tracker, and CLV auto-halt."""

from __future__ import annotations

import json
import sqlite3

import pytest

from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_clv import CLOSE_DEADLINE_S, CLOSE_MAX_AGE_S, ClvStore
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
    assert store.record_leg_close("rfq-f1", 0, 0.55, closed_ts=START) is False
    assert store.record_leg_close("rfq-f1", 1, 0.42, closed_ts=START) is True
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
    assert store.record_leg_close("rfq-f2", 0, 0.53, closed_ts=START) is True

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
    assert store.record_leg_close("rfq-u1", 0, 0.40, closed_ts=START) is True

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
        store.record_leg_close(rid, 0, p_close, closed_ts=START)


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

    # Update tape inside CLOSE_MAX_AGE_S (60s before start) and run pregame sweep
    tape_pre = tmp_path / "tape_pre.jsonl"
    rows = []
    for tk, p, ev in (("L1", 0.50, "nba:2026-12-26-CHI-MIA"), ("L2", 0.50, "nba:2026-12-26-POR-BOS")):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": START - 60.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": START - 60.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tape_pre.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    runner.tape = TapeConsensus(str(tape_pre))

    # Pregame sweep persists close observation for L1 (0.50); MISS is absent from tape
    assert runner.clv_sweep(START - 60.0) == 0
    obs = store.get_close_observation("L1", "yes")
    assert obs is not None and obs["p_selected"] == pytest.approx(0.50)

    # Right after start: L1 closes from stored pregame obs, MISS has no_obs -> marked missing immediately (never reads post-start tape)
    snap_in = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", START, "in", "STATUS_IN_PROGRESS", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", START, "in", "STATUS_IN_PROGRESS", "BOS", "POR"),
        },
        fetched_at=START + 60.0,
    )
    runner._espn_state = lambda: snap_in
    assert runner.clv_sweep(START + 60.0) == 2
    assert store.open_print_legs() == []
    pr = store.get_print("rfq-sw")
    assert pr is not None and pr["closed"] == 1
    assert pr["legs_observed"] == 1 and pr["legs_missing"] == 1
    # Mean excludes missing leg: only L1 (0.55 - 0.50 = +0.05)
    assert pr["mean_leg_clv"] == pytest.approx(0.05)
    assert any(ev == "s1_clv_close_missing" and kw["reason"] == "no_obs" for _, ev, kw in logs)
    journal.close()
    store.close()


def test_clv_same_ticker_legs_missing_null_and_post_start_ignored(tmp_path):
    store = ClvStore(str(tmp_path / "clv_f9.sqlite3"))

    # Two legs with the SAME ticker both persist via leg_seq=0,1
    store.record_print(
        rfq_id="rfq-same",
        quote_id="q:rfq-same",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[
            {"ticker": "SAME", "side": "yes", "game_key": "g1", "start_ts": START, "p_quote": 0.60},
            {"ticker": "SAME", "side": "no", "game_key": "g2", "start_ts": START, "p_quote": 0.40},
        ],
    )
    store.mark_filled("rfq-same")
    assert len(store.open_print_legs()) == 2
    assert store.record_leg_close("rfq-same", 0, 0.50, closed_ts=START) is False
    assert store.record_missing_close("rfq-same", 1, START) is True
    p_same = store.get_print("rfq-same")
    assert p_same["legs_observed"] == 1 and p_same["legs_missing"] == 1
    assert p_same["mean_leg_clv"] == pytest.approx(0.10)

    # All legs missing -> mean_leg_clv stays NULL
    store.record_print(
        rfq_id="rfq-allmiss",
        quote_id="q:rfq-allmiss",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[
            {"ticker": "M1", "side": "yes", "game_key": "g3", "start_ts": START, "p_quote": 0.50},
        ],
    )
    store.mark_filled("rfq-allmiss")
    assert store.record_missing_close("rfq-allmiss", 0, START) is True
    p_am = store.get_print("rfq-allmiss")
    assert p_am["closed"] == 1
    assert p_am["mean_leg_clv"] is None

    acct = store.fills_accounting()
    assert acct["fills_total"] == 2
    assert acct["fills_fully_observed"] == 0
    assert acct["fills_with_missing_legs"] == 2
    assert acct["legs_total"] == 3
    assert acct["legs_observed"] == 1
    assert acct["legs_missing"] == 2
    assert acct["pooled_mean_fully_observed"] is None
    assert acct["pooled_mean_all_observed"] == pytest.approx(0.10)

    # Post-start tape values are NEVER used; obs > 900s old or > start_ts -> missing
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", START, "in", "STATUS_IN_PROGRESS", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", START, "in", "STATUS_IN_PROGRESS", "BOS", "POR"),
        },
        fetched_at=START + 10.0,
    )
    logs: list = []
    runner, journal = _make_runner_for_clv(tmp_path / "wild", store, snap, logs=logs)
    # Put wild post-start price on tape (0.99) — must be ignored once started
    wild_tape = tmp_path / "wild" / "wild_tape.jsonl"
    rows = []
    for tk, ev in (("L1", "nba:2026-12-26-CHI-MIA"), ("L2", "nba:2026-12-26-POR-BOS")):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": 0.99, "t": START + 5.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 0.01, "t": START + 5.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    wild_tape.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    runner.tape = TapeConsensus(str(wild_tape))

    # L1 has valid pregame obs (0.50 at START - 10); L2 has obs 901s before start; L3 has obs after start
    store.record_close_observation("L1", "yes", 0.48, START - 10.0, bb_event="nba:2026-12-26-CHI-MIA", capture_ts=START - 10.0)
    store.record_close_observation("L2", "yes", 0.40, START - (CLOSE_MAX_AGE_S + 1.0), bb_event="nba:2026-12-26-POR-BOS", capture_ts=START - 10.0)
    store.record_print(
        rfq_id="rfq-wild",
        quote_id="q:rfq-wild",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[
            {"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": START, "p_quote": 0.50},
            {"ticker": "L2", "side": "yes", "game_key": "nba:2026-12-26:POR@BOS", "start_ts": START, "p_quote": 0.50},
        ],
    )
    # Also test obs_after_start
    store.record_close_observation("L_AFTER", "yes", 0.40, START + 1.0, bb_event="nba:2026-12-26-CHI-MIA", capture_ts=START + 1.0)
    store.record_print(
        rfq_id="rfq-after",
        quote_id="q:rfq-after",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[
            {"ticker": "L_AFTER", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": START, "p_quote": 0.50},
        ],
    )

    runner.clv_sweep(START + 10.0)
    legs_w = store._conn.execute("SELECT leg_seq, p_close, close_obs_ts, close_status FROM clv_legs WHERE rfq_id='rfq-wild' ORDER BY leg_seq").fetchall()
    assert legs_w[0]["close_status"] == "observed"
    assert legs_w[0]["p_close"] == pytest.approx(0.48)  # NOT wild 0.99
    assert legs_w[0]["close_obs_ts"] == pytest.approx(START - 10.0)
    assert legs_w[1]["close_status"] == "missing"
    assert legs_w[1]["p_close"] is None

    leg_a = store._conn.execute("SELECT close_status FROM clv_legs WHERE rfq_id='rfq-after'").fetchone()
    assert leg_a["close_status"] == "missing"
    assert any(ev == "s1_clv_close_missing" and kw["reason"] == "obs_too_old" for _, ev, kw in logs)
    assert any(ev == "s1_clv_close_missing" and kw["reason"] == "obs_after_start" for _, ev, kw in logs)
    journal.close()
    store.close()


def test_clv_incomplete_past_deadline_non_kill_and_integrity_halt(tmp_path):
    snap = GameStateSnapshot(games={}, fetched_at=NOW)
    s_inc = ClvStore(str(tmp_path / "clv_inc.sqlite3"))
    _seed_clv_fills(s_inc, 19, 0.0)
    # 20th fill has missing close and is past deadline -> non-kill signal only (Amendment 1)
    s_inc.record_print(
        rfq_id="rfq-miss20",
        quote_id="q:rfq-miss20",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[{"ticker": "T19", "side": "yes", "game_key": "g19", "start_ts": START, "p_quote": 0.50}],
    )
    s_inc.mark_filled("rfq-miss20")
    s_inc.record_missing_close("rfq-miss20", 0, START + 100.0)

    r_inc, j_inc = _make_runner_for_clv(tmp_path / "rinc", s_inc, snap)
    r_inc.clv_sweep(START + CLOSE_DEADLINE_S + 1.0)
    assert not j_inc.killed
    assert r_inc._clv_halt_tripped is False
    assert r_inc._clv_close_incomplete is True
    inc_evs = j_inc._c.execute(
        "SELECT * FROM events WHERE kind='s1_clv_close_incomplete'"
    ).fetchall()
    assert len(inc_evs) == 1
    assert not (tmp_path / "rinc" / "clv_halt_alert.json").exists()
    j_inc.close()
    s_inc.close()

    # (c) Unreconciled journal quote older than 120s with missing decision legs -> integrity halt
    import candidate as cand
    from journal import Q_SENT
    s_rec = ClvStore(str(tmp_path / "clv_rec.sqlite3"))
    r_rec, j_rec = _make_runner_for_clv(tmp_path / "rrec", s_rec, snap)
    d_orphan = cand.Decision(
        cand.QUOTE, cand.QUOTE, "orphan-rfq", band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=("g1", "g2"), component_id="c1", event_date="2026-12-26", resolved_quantity=1.0,
    )
    j_rec.record_decision(d_orphan, [], NOW - 200.0)
    j_rec.persist_intent(
        quote_id="q:orphan-rfq", decision_id="dec:orphan-rfq", rfq_id="orphan-rfq",
        price=0.75, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.76,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW - 200.0,
    )
    j_rec.set_quote_state("q:orphan-rfq", Q_SENT, NOW - 200.0, venue_quote_id="vq-orphan")
    r_rec.clv_sweep(NOW)
    assert j_rec.killed
    assert (j_rec.kill_reason or "").startswith("integrity: clv_record_missing")
    assert (r_rec._clv_halt_reason or "").startswith("integrity: clv_record_missing")
    alert_file = tmp_path / "rrec" / "clv_halt_alert.json"
    assert alert_file.exists()
    assert json.loads(alert_file.read_text())["reason"].startswith("integrity: clv_record_missing")
    j_rec.close()
    s_rec.close()


def test_clv_store_migrates_old_schema(tmp_path):
    db_path = tmp_path / "old_clv.sqlite3"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE clv_prints (
            rfq_id TEXT PRIMARY KEY, quote_id TEXT, band TEXT, quote_price REAL,
            fair_no REAL, reserve REAL, submitted_ts REAL,
            filled INTEGER NOT NULL DEFAULT 0, closed INTEGER NOT NULL DEFAULT 0,
            mean_leg_clv REAL, closed_ts REAL
        );
        CREATE TABLE clv_legs (
            rfq_id TEXT, ticker TEXT, side TEXT, game_key TEXT, start_ts REAL,
            p_quote REAL, p_close REAL, leg_clv REAL,
            PRIMARY KEY (rfq_id, ticker)
        );
        INSERT INTO clv_prints (rfq_id, quote_id, band, quote_price, fair_no, reserve, submitted_ts, filled, closed, mean_leg_clv, closed_ts)
        VALUES ('old-1', 'q:old-1', 'primary', 0.75, 0.75, 0.0, 100.0, 1, 1, 0.02, 200.0);
        INSERT INTO clv_legs (rfq_id, ticker, side, game_key, start_ts, p_quote, p_close, leg_clv)
        VALUES ('old-1', 'T1', 'yes', 'g1', 300.0, 0.52, 0.50, 0.02);
        """
    )
    conn.commit()
    conn.close()

    store = ClvStore(str(db_path))
    cols = store._table_columns("clv_legs")
    assert {"leg_seq", "close_obs_ts", "close_status"} <= cols
    p_cols = store._table_columns("clv_prints")
    assert {"minutes_out", "legs_observed", "legs_missing", "state"} <= p_cols
    row = store._conn.execute("SELECT leg_seq, close_status FROM clv_legs WHERE rfq_id='old-1'").fetchone()
    assert row["leg_seq"] == 0 and row["close_status"] == "observed"
    store.close()


def test_r3_f3_close_missing_when_conservative_ts_too_old(tmp_path):
    # Basket-B/LAL shape: newest constituent ts is inside 900s of tip, but
    # conservative ts (stalest qualifying constituent side) is > 900s before tip.
    tip = NOW + 1500.0
    capture_now = tip - 500.0
    store = ClvStore(str(tmp_path / "clv_cons.sqlite3"))
    store.record_print(
        rfq_id="rfq-lal",
        quote_id="q:rfq-lal",
        band="primary",
        quote_price=0.76,
        fair_no=0.75,
        reserve=0.01,
        ts=NOW,
        legs=[
            {"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": tip, "p_quote": 0.55},
        ],
    )
    snap_pre = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", tip, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
        },
        fetched_at=capture_now,
    )
    logs: list = []
    runner, journal = _make_runner_for_clv(tmp_path / "lal", store, snap_pre, logs=logs)

    # At capture_now = tip - 500:
    # - dk, fd: both sides at tip - 510 (qualify under 600s)
    # - mgm: yes at tip - 505 (newest ts = 505s before tip, inside 900s!),
    #        no at tip - 950 (age at capture_now is 450s <= 600s so qualifies,
    #        but conservative ts = tip - 950 > 900s before tip!)
    tape_p = tmp_path / "lal" / "tape_lal.jsonl"
    rows = [
        {"tk": "L1", "book": "dk", "side": "yes", "prob": 0.50, "t": tip - 510.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "L1", "book": "dk", "side": "no", "prob": 0.50, "t": tip - 510.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "L1", "book": "fd", "side": "yes", "prob": 0.50, "t": tip - 510.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "L1", "book": "fd", "side": "no", "prob": 0.50, "t": tip - 510.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "L1", "book": "mgm", "side": "yes", "prob": 0.50, "t": tip - 505.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
        {"tk": "L1", "book": "mgm", "side": "no", "prob": 0.50, "t": tip - 950.0, "bb_event": "nba:2026-12-26-CHI-MIA", "period": "full", "removed": False, "is_placeholder_cap": False, "player": None},
    ]
    tape_p.write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    runner.tape = TapeConsensus(str(tape_p))

    runner.clv_sweep(capture_now)
    obs = store.get_close_observation("L1", "yes")
    assert obs is not None
    assert obs["newest_ts"] == pytest.approx(tip - 505.0)
    assert obs["conservative_ts"] == pytest.approx(tip - 950.0)
    assert obs["obs_ts"] == pytest.approx(tip - 950.0)

    # Post-tip: conservative obs_ts is 950s before tip (> CLOSE_MAX_AGE_S=900) -> missing
    snap_in = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", tip, "in", "STATUS_IN_PROGRESS", "MIA", "CHI"),
        },
        fetched_at=tip + 60.0,
    )
    runner._espn_state = lambda: snap_in
    runner.clv_sweep(tip + 60.0)
    legs = store.get_print_legs("rfq-lal")
    assert len(legs) == 1 and legs[0]["close_status"] == "missing"
    assert any(ev == "s1_clv_close_missing" and kw["reason"] == "obs_too_old" for _, ev, kw in logs)
    journal.close()
    store.close()


def test_r3_f4_void_reuse_replaces_legs_and_bumps_version(tmp_path):
    store = ClvStore(str(tmp_path / "clv_void.sqlite3"))
    store.record_print(
        rfq_id="rfq-void",
        ts=NOW,
        state="intent",
        legs=[
            {"ticker": "OLD1", "side": "yes", "game_key": "g1", "start_ts": START, "p_quote": 0.50},
            {"ticker": "OLD2", "side": "no", "game_key": "g2", "start_ts": START, "p_quote": 0.50},
        ],
    )
    assert store.get_print("rfq-void")["version"] == 1
    assert len(store.get_print_legs("rfq-void")) == 2

    store.void_print("rfq-void")
    store.record_print(
        rfq_id="rfq-void",
        ts=NOW + 10.0,
        state="intent",
        legs=[
            {"ticker": "NEW1", "side": "no", "game_key": "g3", "start_ts": START + 60.0, "p_quote": 0.62},
        ],
    )
    pr = store.get_print("rfq-void")
    assert pr["state"] == "intent"
    assert pr["version"] == 2
    legs = store.get_print_legs("rfq-void")
    assert len(legs) == 1
    assert legs[0]["ticker"] == "NEW1"
    assert legs[0]["side"] == "no"
    assert legs[0]["game_key"] == "g3"
    assert legs[0]["p_quote"] == pytest.approx(0.62)
    store.close()


def test_r3_f4_intent_print_leg_mismatch_repaired(tmp_path):
    import candidate as cand
    from journal import Q_SENT

    snap = GameStateSnapshot(games={}, fetched_at=NOW)
    store = ClvStore(str(tmp_path / "clv_rep.sqlite3"))
    runner, journal = _make_runner_for_clv(tmp_path / "rep", store, snap)

    dec = cand.Decision(
        cand.QUOTE, cand.QUOTE, "rfq-rep", band="primary", arm="live",
        fair_no=0.75, quote_price=0.74, tick_delta=-0.01,
        component_games=("g1", "g2"), component_id="c1", event_date="2026-12-26", resolved_quantity=1.0,
    )
    dec_legs = [
        {"ticker": "L1", "side": "yes", "game_key": "g1", "game_start_ts": START, "p_cons_yes": 0.50},
        {"ticker": "L2", "side": "no", "game_key": "g2", "game_start_ts": START, "p_cons_yes": 0.50},
    ]
    journal.record_decision(dec, dec_legs, NOW)
    journal.persist_intent(
        quote_id="q:rfq-rep", decision_id="dec:rfq-rep", rfq_id="rfq-rep",
        price=0.74, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.75,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    journal.set_quote_state("q:rfq-rep", Q_SENT, NOW, venue_quote_id="vq-rep")

    # Seed intent print with wrong legs
    store.record_print(
        rfq_id="rfq-rep",
        ts=NOW,
        state="intent",
        legs=[{"ticker": "WRONG", "side": "yes", "game_key": "g99", "start_ts": START, "p_quote": 0.40}],
    )

    runner.clv_sweep(NOW + 10.0)
    pr = store.get_print("rfq-rep")
    assert pr is not None and pr["state"] == "recorded"
    rebuilt = store.get_print_legs("rfq-rep")
    assert [(l["ticker"], l["side"], l["game_key"]) for l in rebuilt] == [
        ("L1", "yes", "g1"),
        ("L2", "no", "g2"),
    ]
    repaired_evs = journal._c.execute(
        "SELECT * FROM events WHERE kind='s1_clv_outbox_repaired' AND ref='rfq-rep'"
    ).fetchall()
    assert len(repaired_evs) == 1
    assert not journal.killed
    journal.close()
    store.close()


def test_r3_f4_recorded_print_leg_mismatch_flagged_not_trusted(tmp_path):
    import candidate as cand
    from journal import Q_SENT

    snap = GameStateSnapshot(games={}, fetched_at=NOW)
    store = ClvStore(str(tmp_path / "clv_mis.sqlite3"))
    runner, journal = _make_runner_for_clv(tmp_path / "mis", store, snap)

    dec = cand.Decision(
        cand.QUOTE, cand.QUOTE, "rfq-mis", band="primary", arm="live",
        fair_no=0.75, quote_price=0.74, tick_delta=-0.01,
        component_games=("g1", "g2"), component_id="c1", event_date="2026-12-26", resolved_quantity=1.0,
    )
    dec_legs = [
        {"ticker": "L1", "side": "yes", "game_key": "g1", "game_start_ts": START, "p_cons_yes": 0.50},
        {"ticker": "L2", "side": "no", "game_key": "g2", "game_start_ts": START, "p_cons_yes": 0.50},
    ]
    journal.record_decision(dec, dec_legs, NOW - 200.0)
    journal.persist_intent(
        quote_id="q:rfq-mis", decision_id="dec:rfq-mis", rfq_id="rfq-mis",
        price=0.74, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.75,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW - 200.0,
    )
    journal.set_quote_state("q:rfq-mis", Q_SENT, NOW - 200.0, venue_quote_id="vq-mis")

    # Seed recorded print with mismatched legs
    store.record_print(
        rfq_id="rfq-mis",
        quote_id="q:rfq-mis",
        band="primary",
        quote_price=0.74,
        fair_no=0.75,
        reserve=0.01,
        ts=NOW - 200.0,
        state="recorded",
        legs=[{"ticker": "WRONG", "side": "yes", "game_key": "g99", "start_ts": START, "p_quote": 0.40}],
    )

    unreconciled = runner._reconcile_clv_prints(NOW)
    assert unreconciled == ["rfq-mis"]
    assert store.get_print("rfq-mis")["state"] == "quarantined"
    mis_evs = journal._c.execute(
        "SELECT * FROM events WHERE kind='s1_clv_print_quarantined' AND ref='rfq-mis'"
    ).fetchall()
    assert len(mis_evs) == 1
    # Stored mismatched legs are not silently overwritten
    assert [l["ticker"] for l in store.get_print_legs("rfq-mis")] == ["WRONG"]
    journal.close()
    store.close()


def test_r3_f5_halt_counts_accumulated_fills_not_fully_observed(tmp_path):
    snap = GameStateSnapshot(games={}, fetched_at=NOW)
    store = ClvStore(str(tmp_path / "clv_f5.sqlite3"))

    # 12 fully observed fills at -0.02 CLV
    _seed_clv_fills(store, 12, -0.02)
    # Plus 8 partially observed fills (1 observed leg at -0.02 + 1 missing leg) -> 20 accumulated fills
    for i in range(8):
        rid = f"rfq-part-{i}"
        store.record_print(
            rfq_id=rid,
            quote_id=f"q:{rid}",
            band="primary",
            quote_price=0.76,
            fair_no=0.75,
            reserve=0.01,
            ts=NOW,
            legs=[
                {"ticker": f"PO{i}", "side": "yes", "game_key": f"gp{i}", "start_ts": START, "p_quote": 0.50},
                {"ticker": f"PM{i}", "side": "no", "game_key": f"gm{i}", "start_ts": START, "p_quote": 0.50},
            ],
        )
        store.mark_filled(rid)
        store.record_leg_close(rid, 0, 0.52, closed_ts=START)  # CLV = -0.02
        store.record_missing_close(rid, 1, START)

    acct = store.fills_accounting()
    assert acct["fills_total"] == 20
    assert acct["fills_fully_observed"] == 12
    assert acct["pooled_mean_all_observed"] == pytest.approx(-0.02)

    runner, journal = _make_runner_for_clv(tmp_path / "r_f5", store, snap)
    runner.clv_sweep(NOW)
    assert journal.killed
    assert runner._clv_halt_tripped is True
    assert "20 fills" in (journal.kill_reason or "")
    alert_file = tmp_path / "r_f5" / "clv_halt_alert.json"
    assert alert_file.exists()
    journal.close()
    store.close()


def test_r4_c4_full_payload_validation_corrupt_each_field(tmp_path):
    import candidate as cand
    from journal import Q_SENT

    snap = GameStateSnapshot(games={}, fetched_at=NOW)
    dec_legs = [
        {"ticker": "L1", "side": "yes", "game_key": "g1", "game_start_ts": START, "p_cons_yes": 0.55},
        {"ticker": "L2", "side": "no", "game_key": "g2", "game_start_ts": START + 60.0, "p_cons_yes": 0.40},
    ]
    base_print_legs = [
        {"ticker": "L1", "side": "yes", "game_key": "g1", "start_ts": START, "p_quote": 0.55},
        {"ticker": "L2", "side": "no", "game_key": "g2", "start_ts": START + 60.0, "p_quote": 0.60},
    ]

    # Exact match (within 1e-10 tolerance) passes
    assert S1Runner._legs_match_decision(
        [{"leg_seq": 0, **base_print_legs[0]}, {"leg_seq": 1, **base_print_legs[1]}],
        dec_legs,
    )

    corruptions = {
        "ticker": {"ticker": "WRONG"},
        "side": {"side": "no"},
        "game_key": {"game_key": "g_other"},
        "start_ts": {"start_ts": START + 1.0},
        "p_quote": {"p_quote": 0.55 + 1e-7},
    }
    for field, patch in corruptions.items():
        store = ClvStore(str(tmp_path / f"clv_{field}.sqlite3"))
        runner, journal = _make_runner_for_clv(tmp_path / f"r_{field}", store, snap)
        rid = f"rfq-corrupt-{field}"
        dec = cand.Decision(
            cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
            fair_no=0.75, quote_price=0.74, tick_delta=-0.01,
            component_games=("g1", "g2"), component_id="c1", event_date="2026-12-26", resolved_quantity=1.0,
        )
        journal.record_decision(dec, dec_legs, NOW - 200.0)
        journal.persist_intent(
            quote_id=f"q:{rid}", decision_id=f"dec:{rid}", rfq_id=rid,
            price=0.74, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.75,
            band="primary", component_id="c1", event_date="2026-12-26",
            fair_at_submission=0.75, ts=NOW - 200.0,
        )
        journal.set_quote_state(f"q:{rid}", Q_SENT, NOW - 200.0, venue_quote_id=f"vq-{rid}")
        corrupted_legs = [dict(base_print_legs[0]), dict(base_print_legs[1])]
        corrupted_legs[0].update(patch)
        store.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.74,
            fair_no=0.75, reserve=0.01, ts=NOW - 200.0, state="recorded", legs=corrupted_legs,
        )
        unreconciled = runner._reconcile_clv_prints(NOW)
        assert unreconciled == [rid], f"{field} corruption did not fail validation"
        assert store.get_print(rid)["state"] == "quarantined"
        journal.close()
        store.close()


def test_r4_c4_quarantined_print_excluded_everywhere_and_missing_decision(tmp_path):
    import candidate as cand
    from journal import Q_SENT
    from s1_read import build_read

    snap = GameStateSnapshot(games={}, fetched_at=NOW)
    store = ClvStore(str(tmp_path / "clv_q.sqlite3"))
    runner, journal = _make_runner_for_clv(tmp_path / "rq", store, snap)

    # Seed 20 filled mismatched recorded prints with catastrophic negative CLV (-0.10):
    # quarantine must exclude them from fills_accounting, open_print_legs, halt mean, and read.
    for i in range(20):
        rid = f"rfq-bad-{i}"
        dec = cand.Decision(
            cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
            fair_no=0.75, quote_price=0.74, tick_delta=-0.01,
            component_games=("g1", "g2"), component_id=f"c-{i}", event_date="2026-12-26", resolved_quantity=1.0,
        )
        dec_legs = [
            {"ticker": "L1", "side": "yes", "game_key": "g1", "game_start_ts": START, "p_cons_yes": 0.50},
        ]
        journal.record_decision(dec, dec_legs, NOW - 200.0)
        journal.persist_intent(
            quote_id=f"q:{rid}", decision_id=f"dec:{rid}", rfq_id=rid,
            price=0.74, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.75,
            band="primary", component_id=f"c-{i}", event_date="2026-12-26",
            fair_at_submission=0.75, ts=NOW - 200.0,
        )
        journal.set_quote_state(f"q:{rid}", Q_SENT, NOW - 200.0, venue_quote_id=f"vq-{rid}")
        pos_id = journal.record_execution(
            execution_id=f"ex:{rid}", quote_id=f"q:{rid}", venue_execution_id=f"vex:{rid}",
            side="no", price=0.74, quantity=1.0, fee_actual=0.01, ts=NOW - 190.0,
        )
        journal.set_quote_state(f"q:{rid}", "executed", NOW - 190.0)
        journal.settle_position(pos_id, "no_win", 0.25, NOW - 180.0)
        journal.mark_reconciled(pos_id, NOW - 179.0)

        # Recorded print has wrong p_quote (0.99 instead of 0.50) and is already closed at -0.10 CLV
        store.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.74,
            fair_no=0.75, reserve=0.01, ts=NOW - 200.0, state="recorded",
            legs=[{"ticker": "L1", "side": "yes", "game_key": "g1", "start_ts": START, "p_quote": 0.99}],
        )
        store.mark_filled(rid)
        store.record_leg_close(rid, 0, 1.09, closed_ts=START)

    # Also seed a recorded print with NO decision legs -> quarantined as missing_decision_evidence
    rid_nd = "rfq-nodec"
    dec_nd = cand.Decision(
        cand.QUOTE, cand.QUOTE, rid_nd, band="primary", arm="live",
        fair_no=0.75, quote_price=0.74, tick_delta=-0.01,
        component_games=("g1", "g2"), component_id="c-nd", event_date="2026-12-26", resolved_quantity=1.0,
    )
    journal.record_decision(dec_nd, [], NOW - 200.0)
    journal.persist_intent(
        quote_id=f"q:{rid_nd}", decision_id=f"dec:{rid_nd}", rfq_id=rid_nd,
        price=0.74, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.75,
        band="primary", component_id="c-nd", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW - 200.0,
    )
    journal.set_quote_state(f"q:{rid_nd}", Q_SENT, NOW - 200.0, venue_quote_id="vq-nd")
    store.record_print(
        rfq_id=rid_nd, quote_id=f"q:{rid_nd}", band="primary", quote_price=0.74,
        fair_no=0.75, reserve=0.01, ts=NOW - 200.0, state="recorded",
        legs=[{"ticker": "L1", "side": "yes", "game_key": "g1", "start_ts": START, "p_quote": 0.50}],
    )

    runner.clv_sweep(NOW)
    assert store.get_print("rfq-bad-0")["state"] == "quarantined"
    assert store.get_print(rid_nd)["state"] == "quarantined"
    assert store.get_print(rid_nd)["quarantine_reason"] == "missing_decision_evidence"

    # Excluded from close capture, accounting, CLV halt (integrity halt instead), and read
    assert store.open_print_legs() == []
    acct = store.fills_accounting()
    assert acct["fills_total"] == 0
    assert acct["pooled_mean_all_observed"] is None
    assert acct["prints_quarantined"] == 21
    assert acct["legs_quarantined"] == 21
    assert (runner._clv_halt_reason or "").startswith("integrity: clv_record_missing")

    read = build_read(store, journal, now=NOW)
    assert read["clv"]["fills_total"] == 0
    assert read["clv"]["pooled_leg_clv"] is None
    assert read["settlement"]["n_settled"] == 0
    assert read["settlement"]["n_unmatched_print"] == 20
    assert read["denominators"]["prints_quarantined"] == 21
    assert read["denominators"]["legs_quarantined"] == 21
    journal.close()
    store.close()


def test_r4_c5_event_keyed_close_observations_and_latest_capture_wins(tmp_path):
    # 1. Legacy migration: NULL bb_event row migrates under '' and never validates
    db_path = tmp_path / "legacy_obs.sqlite3"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE clv_prints (
            rfq_id TEXT PRIMARY KEY, quote_id TEXT, band TEXT, quote_price REAL,
            fair_no REAL, reserve REAL, minutes_out REAL, submitted_ts REAL,
            filled INTEGER NOT NULL DEFAULT 0, closed INTEGER NOT NULL DEFAULT 0,
            legs_observed INTEGER NOT NULL DEFAULT 0, legs_missing INTEGER NOT NULL DEFAULT 0,
            state TEXT NOT NULL DEFAULT 'recorded', version INTEGER NOT NULL DEFAULT 1,
            mean_leg_clv REAL, closed_ts REAL
        );
        CREATE TABLE clv_legs (
            rfq_id TEXT NOT NULL, leg_seq INTEGER NOT NULL, ticker TEXT NOT NULL,
            side TEXT NOT NULL, game_key TEXT NOT NULL, start_ts REAL NOT NULL,
            p_quote REAL NOT NULL, p_close REAL, leg_clv REAL,
            close_obs_ts REAL, close_status TEXT, PRIMARY KEY (rfq_id, leg_seq)
        );
        CREATE TABLE clv_close_obs (
            ticker TEXT NOT NULL, side TEXT NOT NULL, p_selected REAL NOT NULL,
            obs_ts REAL NOT NULL, bb_event TEXT, conservative_ts REAL,
            newest_ts REAL, n_books INTEGER, PRIMARY KEY (ticker, side)
        );
        INSERT INTO clv_close_obs (ticker, side, p_selected, obs_ts, bb_event)
        VALUES ('SHARED_TK', 'yes', 0.44, 1798303500.0, NULL);
        """
    )
    conn.commit()
    conn.close()

    store = ClvStore(str(db_path))
    assert store.get_close_observation_for_game("SHARED_TK", "yes", "nba:2026-12-26:CHI@MIA") is None
    assert store.has_close_observation("SHARED_TK", "yes") is True

    # 2. Two events sharing (ticker, side) keep separate closes
    store.record_close_observation(
        "SHARED_TK", "yes", 0.52, START - 50.0,
        bb_event="nba:2026-12-26-CHI-MIA", capture_ts=START - 10.0,
    )
    store.record_close_observation(
        "SHARED_TK", "yes", 0.31, START - 40.0,
        bb_event="nba:2026-12-27-CHI-MIA", capture_ts=START - 5.0,
    )
    g1_obs = store.get_close_observation_for_game("SHARED_TK", "yes", "nba:2026-12-26:CHI@MIA")
    g2_obs = store.get_close_observation_for_game("SHARED_TK", "yes", "nba:2026-12-27:CHI@MIA")
    assert g1_obs is not None and g1_obs["p_selected"] == pytest.approx(0.52)
    assert g2_obs is not None and g2_obs["p_selected"] == pytest.approx(0.31)

    # 3. Newer capture_ts with OLDER conservative obs_ts replaces stored row; older capture_ts does NOT
    store.record_close_observation(
        "SHARED_TK", "yes", 0.58, START - 120.0,
        bb_event="nba:2026-12-26-CHI-MIA", capture_ts=START - 2.0,
    )
    g1_new = store.get_close_observation_for_game("SHARED_TK", "yes", "nba:2026-12-26:CHI@MIA")
    assert g1_new is not None and g1_new["p_selected"] == pytest.approx(0.58)
    assert g1_new["obs_ts"] == pytest.approx(START - 120.0)

    store.record_close_observation(
        "SHARED_TK", "yes", 0.11, START - 5.0,
        bb_event="nba:2026-12-26-CHI-MIA", capture_ts=START - 20.0,
    )
    g1_after_stale_cap = store.get_close_observation_for_game("SHARED_TK", "yes", "nba:2026-12-26:CHI@MIA")
    assert g1_after_stale_cap["p_selected"] == pytest.approx(0.58)

    # 4. In clv_sweep, observation for a different event produces missing with reason='event_mismatch'
    store.record_close_observation(
        "OTHER_EV_TK", "yes", 0.45, START - 30.0,
        bb_event="nba:2026-12-27-POR-BOS", capture_ts=START - 10.0,
    )
    store.record_print(
        rfq_id="rfq-ev-mm", quote_id="q:rfq-ev-mm", band="primary", quote_price=0.75,
        fair_no=0.75, reserve=0.0, ts=NOW,
        legs=[
            {"ticker": "OTHER_EV_TK", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": START, "p_quote": 0.50},
        ],
    )
    snap_in = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", START, "in", "STATUS_IN_PROGRESS", "MIA", "CHI"),
        },
        fetched_at=START + 10.0,
    )
    logs: list = []
    runner, journal = _make_runner_for_clv(tmp_path / "evmm", store, snap_in, logs=logs)
    runner.clv_sweep(START + 10.0)
    legs = store.get_print_legs("rfq-ev-mm")
    assert legs[0]["close_status"] == "missing"
    assert any(ev == "s1_clv_close_missing" and kw["reason"] == "event_mismatch" for _, ev, kw in logs)
    journal.close()
    store.close()
