"""Tests for R2 Fix Brief E: S1 kill recovery fail-closed, close capture_ts, halt trigger, read honesty."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

import candidate as cand
import s1_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore, FunnelWriter
from journal import (
    Journal,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_SEND_UNCERTAIN,
    Q_SENT,
    Q_UNSENT,
)
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_clv import CLOSE_MAX_AGE_S, ClvStore
from s1_config import s1_candidate_config, s1_risk_config
from s1_engine import S1Engine
from s1_read import build_read, compute_read
from s1_runner import (
    SEND_UNCERTAIN_ABSENT_ROUNDS,
    SEND_UNCERTAIN_GRACE_S,
    S1Runner,
    run_kill_recovery,
)

NOW = 1798300000.0
START = NOW + 3600.0
D1 = datetime(2026, 12, 26, 19, 0, tzinfo=cand.ET).timestamp()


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


def _seed_quote(
    j: Journal,
    rid: str,
    state: str,
    vqid: str | None,
    created_ts: float,
) -> str:
    d = cand.Decision(
        cand.QUOTE,
        cand.QUOTE,
        rid,
        band="primary",
        arm="live",
        fair_no=0.75,
        quote_price=0.74,
        tick_delta=-0.01,
        component_games=("g1", "g2"),
        component_id=f"c:{rid}",
        event_date="2026-12-26",
        resolved_quantity=1.0,
    )
    j.record_decision(d, [], created_ts)
    qid = f"q:{rid}"
    j.persist_intent(
        quote_id=qid,
        decision_id=f"dec:{rid}",
        rfq_id=rid,
        price=0.74,
        quantity=1.0,
        reserved_fee=0.01,
        reserved_exposure=0.75,
        band="primary",
        component_id=f"c:{rid}",
        event_date="2026-12-26",
        fair_at_submission=0.75,
        ts=created_ts,
    )
    if state == Q_SENT and vqid:
        j.mark_sent(qid, vqid, created_ts)
    else:
        j.set_quote_state(qid, state, created_ts, venue_quote_id=vqid)
    return qid


def _events(j: Journal, kind: str) -> list[dict]:
    with j._lock:
        rows = j._c.execute(
            "SELECT ts, ref, payload_json FROM events WHERE kind=? ORDER BY id ASC",
            (kind,),
        ).fetchall()
    return [
        {"ts": float(r["ts"]), "ref": r["ref"], "payload": json.loads(r["payload_json"])}
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Fix E1 — kill recovery fail-closed & absent-proof discipline
# ---------------------------------------------------------------------------


def test_r2fix_e1_executed_list_failure_keeps_cancel_pending(tmp_path):
    # 1. Executed-list fetch failure after successful delete + absent open listing
    #    must leave quote in Q_CANCEL_PENDING, journal kill_recovery_fetch_failed,
    #    and report unresolved > 0.
    j = Journal(str(tmp_path / "j_ex_fail.sqlite3"))
    t = _FakeTransport()
    eng = S1Engine(
        j,
        cfg=s1_candidate_config(),
        risk_cfg=s1_risk_config(),
        transport=t,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    qid = _seed_quote(j, "e1-exfail", Q_CANCEL_PENDING, "vq-exfail", NOW - 300.0)
    j.trip_kill("test_kill", NOW)

    class _ClientExecFail:
        def __init__(self):
            self.round = 0

        def get_quotes(self, status=None):
            if status == "open":
                self.round += 1
                # Round 1: open -> delete_quote succeeds & sets kill_recovery_deleted.
                # Round 2+: absent from open listing.
                if self.round == 1:
                    return [{"id": "vq-exfail", "rfq_id": "e1-exfail"}]
                return []
            if status == "executed":
                raise RuntimeError("venue executed list timeout")
            return []

    res = run_kill_recovery(j, eng, _ClientExecFail(), clock=lambda: NOW + 5.0, max_rounds=3)
    assert t.deleted == ["vq-exfail"]
    assert j.get_quote(qid)["state"] == Q_CANCEL_PENDING
    assert res["unresolved"] == 1
    assert res["escalated"] is True
    fetch_evs = _events(j, "kill_recovery_fetch_failed")
    assert any(
        ev["payload"].get("quote_id") == qid and ev["payload"].get("fetch") == "executed_list"
        for ev in fetch_evs
    )
    j.close()

    # 2. Open-list failure and per-quote lookup failure also leave quote unresolved
    #    and journal kill_recovery_fetch_failed with quote_id and which fetch failed.
    j_open = Journal(str(tmp_path / "j_open_fail.sqlite3"))
    eng_open = S1Engine(
        j_open, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=_FakeTransport(), armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    qid_open = _seed_quote(j_open, "e1-openfail", Q_CANCEL_PENDING, "vq-openfail", NOW - 300.0)
    j_open.trip_kill("test_kill", NOW)

    class _ClientOpenFail:
        def get_quotes(self, status=None):
            raise ConnectionError("open list down")

    res_open = run_kill_recovery(j_open, eng_open, _ClientOpenFail(), clock=lambda: NOW, max_rounds=1)
    assert j_open.get_quote(qid_open)["state"] == Q_CANCEL_PENDING
    assert res_open["unresolved"] == 1
    open_evs = _events(j_open, "kill_recovery_fetch_failed")
    assert any(
        ev["payload"].get("quote_id") == qid_open and ev["payload"].get("fetch") == "open_list"
        for ev in open_evs
    )
    j_open.close()

    j_lk = Journal(str(tmp_path / "j_lk_fail.sqlite3"))
    eng_lk = S1Engine(
        j_lk, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=_FakeTransport(), armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    qid_lk = _seed_quote(j_lk, "e1-lkfail", Q_CANCEL_PENDING, "vq-lkfail", NOW - 300.0)
    j_lk.trip_kill("test_kill", NOW)

    class _ClientLookupFail:
        def get_quotes(self, status=None):
            return []

        def get_quote(self, venue_quote_id):
            raise TimeoutError("per-quote lookup failed")

    res_lk = run_kill_recovery(j_lk, eng_lk, _ClientLookupFail(), clock=lambda: NOW, max_rounds=2)
    assert j_lk.get_quote(qid_lk)["state"] == Q_CANCEL_PENDING
    assert res_lk["unresolved"] == 1
    lk_evs = _events(j_lk, "kill_recovery_fetch_failed")
    assert any(
        ev["payload"].get("quote_id") == qid_lk and ev["payload"].get("fetch") == "per_quote_lookup"
        for ev in lk_evs
    )
    j_lk.close()


def test_r2fix_e1_rapid_absent_rounds_do_not_resolve(tmp_path):
    # Even when created_ts is > 120s in the past, two immediate absent rounds
    # (elapsed < 120s since first_absent_ts) must resolve NOTHING on either
    # CANCEL_PENDING (with venue_quote_id) or SEND_UNCERTAIN (without venue_quote_id).
    j = Journal(str(tmp_path / "j_rapid.sqlite3"))
    eng = S1Engine(
        j, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=_FakeTransport(), armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    old_created = NOW - (SEND_UNCERTAIN_GRACE_S + 300.0)
    qid_cp = _seed_quote(j, "rapid-cp", Q_CANCEL_PENDING, "vq-rapid-cp", old_created)
    qid_su = _seed_quote(j, "rapid-su", Q_SEND_UNCERTAIN, None, old_created)
    j.meta_set("sends_paused", "send_uncertain")
    j.trip_kill("test_kill", NOW)

    class _EmptyClient:
        def get_quotes(self, status=None):
            return []

    clk = [NOW]
    res1 = run_kill_recovery(j, eng, _EmptyClient(), clock=lambda: clk[0], max_rounds=2)
    assert j.get_quote(qid_cp)["state"] == Q_CANCEL_PENDING
    assert j.get_quote(qid_su)["state"] == Q_SEND_UNCERTAIN
    assert j.meta_get("sends_paused") == "send_uncertain"
    assert res1["unresolved"] == 2

    # Even 119s after first_absent_ts, still does not resolve
    clk[0] = NOW + SEND_UNCERTAIN_GRACE_S - 1.0
    res2 = run_kill_recovery(j, eng, _EmptyClient(), clock=lambda: clk[0], max_rounds=1)
    assert j.get_quote(qid_cp)["state"] == Q_CANCEL_PENDING
    assert j.get_quote(qid_su)["state"] == Q_SEND_UNCERTAIN
    assert res2["unresolved"] == 2
    j.close()


def test_r2fix_e1_absent_proof_resolves_after_grace(tmp_path):
    j = Journal(str(tmp_path / "j_grace.sqlite3"))
    eng = S1Engine(
        j, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=_FakeTransport(), armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    qid_cp = _seed_quote(j, "grace-cp", Q_CANCEL_PENDING, "vq-grace-cp", NOW)
    qid_su = _seed_quote(j, "grace-su", Q_SEND_UNCERTAIN, None, NOW)
    j.meta_set("sends_paused", "send_uncertain")
    j.trip_kill("test_kill", NOW)

    class _EmptyClient:
        def get_quotes(self, status=None):
            return []

    # Round 1 at NOW records first_absent_ts
    res1 = run_kill_recovery(j, eng, _EmptyClient(), clock=lambda: NOW, max_rounds=1)
    assert res1["unresolved"] == 2
    assert j.get_quote(qid_cp)["state"] == Q_CANCEL_PENDING
    assert j.get_quote(qid_su)["state"] == Q_SEND_UNCERTAIN

    # Round 2 at NOW + 120.0 + 1.0 satisfies >= 2 rounds and >= 120s elapsed
    later = NOW + SEND_UNCERTAIN_GRACE_S + 1.0
    res2 = run_kill_recovery(j, eng, _EmptyClient(), clock=lambda: later, max_rounds=1)
    assert res2["unresolved"] == 0
    assert res2["escalated"] is False
    assert j.get_quote(qid_cp)["state"] == Q_CANCELLED
    assert j.get_quote(qid_su)["state"] == Q_UNSENT
    assert j.meta_get("sends_paused") is None
    j.close()


# ---------------------------------------------------------------------------
# Fix E2 — close observations: capture_ts must be strictly pregame
# ---------------------------------------------------------------------------


def test_r2fix_e2_post_tip_capture_rejected(tmp_path):
    store = ClvStore(str(tmp_path / "clv_e2_rej.sqlite3"))
    # Capture occurs AFTER tip (START + 30.0) carrying OLD pregame constituent obs_ts (START - 20.0)
    store.record_close_observation(
        "L_POSTCAP",
        "yes",
        0.61,
        START - 20.0,
        bb_event="nba:2026-12-26-CHI-MIA",
        capture_ts=START + 30.0,
        conservative_ts=START - 20.0,
        newest_ts=START - 10.0,
        n_books=3,
    )
    assert store._is_valid_pregame_obs(
        {"obs_ts": START - 20.0, "conservative_ts": START - 20.0, "capture_ts": START + 30.0},
        START,
    ) is False
    # Missing start fails closed
    assert store._is_valid_pregame_obs(
        {"obs_ts": START - 20.0, "conservative_ts": START - 20.0, "capture_ts": START - 5.0},
        None,
    ) is False
    assert store.get_close_observation(
        "L_POSTCAP", "yes", bb_event="nba:2026-12-26-CHI-MIA", start_ts=START
    ) is None
    assert store.get_close_observation_for_game(
        "L_POSTCAP", "yes", "nba:2026-12-26:CHI@MIA", start_ts=START
    ) is None

    # End-to-end clv_sweep also rejects the post-tip capture
    store.record_print(
        rfq_id="rfq-postcap",
        quote_id="q:rfq-postcap",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[
            {
                "ticker": "L_POSTCAP",
                "side": "yes",
                "game_key": "nba:2026-12-26:CHI@MIA",
                "start_ts": START,
                "p_quote": 0.50,
            }
        ],
    )
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text("", encoding="utf-8")
    journal = Journal(str(tmp_path / "j.sqlite3"))
    eng = S1Engine(
        journal, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=_FakeTransport(), armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: START + 60.0,
    )
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState(
                "nba:2026-12-26:CHI@MIA", "e1", START, "in", "STATUS_IN_PROGRESS", "MIA", "CHI"
            )
        },
        fetched_at=START + 60.0,
    )
    logs: list = []
    runner = S1Runner(
        engine=eng,
        journal=journal,
        tape=TapeConsensus(str(tape_path)),
        espn_state=lambda: snap,
        transport=_FakeTransport(),
        cfg=s1_candidate_config(),
        log_fn=lambda lvl, ev, **kw: logs.append((lvl, ev, kw)),
        clock=lambda: START + 60.0,
        clv_store=store,
    )
    runner.clv_sweep(START + 60.0)
    legs = store.get_print_legs("rfq-postcap")
    assert legs[0]["close_status"] == "missing"
    assert any(ev == "s1_clv_close_missing" and kw["reason"] == "capture_after_start" for _, ev, kw in logs)
    journal.close()
    store.close()


def test_r2fix_e2_pregame_capture_still_selected(tmp_path):
    store = ClvStore(str(tmp_path / "clv_e2_sel.sqlite3"))
    ev = "nba:2026-12-26-CHI-MIA"
    gkey = "nba:2026-12-26:CHI@MIA"

    # Two genuine pregame captures -> latest pregame capture wins (0.48 > 0.44)
    store.record_close_observation(
        "L_SEL", "yes", 0.44, START - 100.0, bb_event=ev, capture_ts=START - 90.0
    )
    store.record_close_observation(
        "L_SEL", "yes", 0.48, START - 60.0, bb_event=ev, capture_ts=START - 10.0
    )
    # Later post-tip capture carrying old constituent timestamp must NOT outrank 0.48
    store.record_close_observation(
        "L_SEL", "yes", 0.99, START - 5.0, bb_event=ev, capture_ts=START + 15.0
    )

    obs = store.get_close_observation_for_game(
        "L_SEL", "yes", gkey, start_ts=START, max_age_s=CLOSE_MAX_AGE_S
    )
    assert obs is not None
    assert obs["p_selected"] == pytest.approx(0.48)
    assert obs["capture_ts"] == pytest.approx(START - 10.0)
    store.close()


# ---------------------------------------------------------------------------
# Fix E3 — CLV halt trigger counts accumulated journal fills
# ---------------------------------------------------------------------------


def _seed_journal_and_print_fill(
    j: Journal,
    store: ClvStore,
    idx: int,
    *,
    created_ts: float,
    quarantine: bool = False,
    missing_print: bool = False,
    leg_clv: float = -0.02,
) -> None:
    rid = f"e3-rfq-{idx}"
    dec = cand.Decision(
        cand.QUOTE,
        cand.QUOTE,
        rid,
        band="primary",
        arm="live",
        fair_no=0.75,
        quote_price=0.74,
        tick_delta=-0.01,
        component_games=(f"ga{idx}", f"gb{idx}"),
        component_id=f"c-{idx}",
        event_date="2026-12-26",
        resolved_quantity=1.0,
    )
    dec_legs = [
        {
            "ticker": f"T{idx}",
            "side": "yes",
            "game_key": f"ga{idx}",
            "game_start_ts": START,
            "p_cons_yes": 0.50,
        }
    ]
    j.record_decision(dec, dec_legs, created_ts)
    qid = f"q:{rid}"
    j.persist_intent(
        quote_id=qid,
        decision_id=f"dec:{rid}",
        rfq_id=rid,
        price=0.74,
        quantity=1.0,
        reserved_fee=0.01,
        reserved_exposure=0.75,
        band="primary",
        component_id=f"c-{idx}",
        event_date="2026-12-26",
        fair_at_submission=0.75,
        ts=created_ts,
    )
    j.set_quote_state(qid, Q_SENT, created_ts, venue_quote_id=f"vq-{rid}")
    j.record_execution(
        execution_id=f"ex:{rid}",
        quote_id=qid,
        venue_execution_id=f"vex:{rid}",
        side="no",
        price=0.74,
        quantity=1.0,
        fee_actual=0.01,
        ts=created_ts + 1.0,
    )
    j.set_quote_state(qid, "executed", created_ts + 1.0)

    if not missing_print:
        p_quote = 0.99 if quarantine else 0.50
        store.record_print(
            rfq_id=rid,
            quote_id=qid,
            band="primary",
            quote_price=0.74,
            fair_no=0.75,
            reserve=0.01,
            ts=created_ts,
            state="recorded",
            legs=[
                {
                    "ticker": f"T{idx}",
                    "side": "yes",
                    "game_key": f"ga{idx}",
                    "start_ts": START,
                    "p_quote": p_quote,
                }
            ],
        )
        store.mark_filled(rid)
        store.record_leg_close(rid, 0, 0.50 - leg_clv, closed_ts=START)


def test_r2fix_e3_halt_trigger_counts_quarantined_fills(tmp_path):
    # 1. 20 journal fills: 15 eligible with mean CLV = -0.02 < -0.015, 5 quarantined.
    #    CLV store fills_total is 15 (< 20), yet journal accumulated fills == 20 -> CLV halt fires!
    s1 = ClvStore(str(tmp_path / "clv_e3_1.sqlite3"))
    j1 = Journal(str(tmp_path / "j_e3_1.sqlite3"))
    for i in range(20):
        _seed_journal_and_print_fill(
            j1, s1, i, created_ts=NOW - 10.0, quarantine=(i >= 15), leg_clv=-0.02
        )
    tape_path = tmp_path / "tape_e3.jsonl"
    tape_path.write_text("", encoding="utf-8")
    eng1 = S1Engine(
        j1, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=_FakeTransport(), armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    snap = GameStateSnapshot(games={}, fetched_at=NOW)
    r1 = S1Runner(
        engine=eng1,
        journal=j1,
        tape=TapeConsensus(str(tape_path)),
        espn_state=lambda: snap,
        transport=_FakeTransport(),
        cfg=s1_candidate_config(),
        clock=lambda: NOW,
        clv_store=s1,
    )
    r1.clv_sweep(NOW)
    acct1 = s1.fills_accounting()
    assert acct1["fills_total"] == 15
    assert acct1["prints_quarantined"] == 5
    assert r1._clv_halt_tripped is True
    assert j1.killed is True
    assert "S1 CLV auto-halt" in (j1.kill_reason or "")
    assert "20 fills" in (j1.kill_reason or "")
    j1.close()
    s1.close()

    # 2. 20 journal fills with zero eligible prints (all 20 quarantined) ->
    #    existing clv_record_missing integrity halt fires.
    s2 = ClvStore(str(tmp_path / "clv_e3_2.sqlite3"))
    j2 = Journal(str(tmp_path / "j_e3_2.sqlite3"))
    for i in range(20):
        _seed_journal_and_print_fill(
            j2, s2, i, created_ts=NOW - 200.0, quarantine=True, leg_clv=-0.02
        )
    eng2 = S1Engine(
        j2, cfg=s1_candidate_config(), risk_cfg=s1_risk_config(),
        transport=_FakeTransport(), armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    r2 = S1Runner(
        engine=eng2,
        journal=j2,
        tape=TapeConsensus(str(tape_path)),
        espn_state=lambda: snap,
        transport=_FakeTransport(),
        cfg=s1_candidate_config(),
        clock=lambda: NOW,
        clv_store=s2,
    )
    r2.clv_sweep(NOW)
    acct2 = s2.fills_accounting()
    assert acct2["fills_total"] == 0
    assert acct2["pooled_mean_all_observed"] is None
    assert r2._clv_halt_tripped is True
    assert j2.killed is True
    assert (r2._clv_halt_reason or "").startswith("integrity: clv_record_missing")
    j2.close()
    s2.close()


# ---------------------------------------------------------------------------
# Fix E4 — read honesty: venue reconciliation & missed-confirm inconclusive
# ---------------------------------------------------------------------------


def _seed_clean_read_fixture(tmp_path):
    store = ClvStore(str(tmp_path / "clv_e4.sqlite3"))
    j = Journal(str(tmp_path / "j_e4.sqlite3"))
    f_store = FunnelStore(str(tmp_path / "f_e4.sqlite3"), defer_commits=True)
    f_writer = FunnelWriter(f_store)
    for i in range(5):
        rid = f"e4-{i}"
        games = (f"ga{i}", f"gb{i}")
        start_ts = D1 + i * 86400.0
        dec_ts = 1798200000.0 + i
        d = cand.Decision(
            cand.QUOTE,
            cand.QUOTE,
            rid,
            band="primary",
            arm="live",
            fair_no=0.70,
            quote_price=0.69,
            tick_delta=-0.01,
            component_games=games,
            component_id=f"c:{rid}",
            event_date="2026-12-26",
            resolved_quantity=1.0,
        )
        legs = [
            {
                "ticker": f"{rid}-L0",
                "side": "yes",
                "game_key": games[0],
                "start_ts": start_ts,
                "game_start_ts": start_ts,
                "p_cons_yes": 0.50,
                "p_quote": 0.50,
            }
        ]
        j.record_decision(d, legs, dec_ts)
        qid = f"q:{rid}"
        j.persist_intent(
            quote_id=qid,
            decision_id=f"dec:{rid}",
            rfq_id=rid,
            price=0.69,
            quantity=1.0,
            reserved_fee=0.01,
            reserved_exposure=0.70,
            band="primary",
            component_id=f"c:{rid}",
            event_date="2026-12-26",
            fair_at_submission=0.70,
            ts=dec_ts,
        )
        j.set_quote_state(qid, Q_SENT, dec_ts, venue_quote_id=f"vq-{rid}")
        pos_id = j.record_execution(
            execution_id=f"ex:{rid}",
            quote_id=qid,
            venue_execution_id=f"vex:{rid}",
            side="no",
            price=0.69,
            quantity=1.0,
            fee_actual=0.01,
            ts=dec_ts + 1.0,
        )
        j.set_quote_state(qid, "executed", dec_ts + 1.0)
        j.settle_position(pos_id, "no_win", 0.30, dec_ts + 10.0)
        j.mark_reconciled(pos_id, dec_ts + 11.0)
        store.record_print(
            rfq_id=rid,
            quote_id=qid,
            band="primary",
            quote_price=0.69,
            fair_no=0.70,
            reserve=0.01,
            ts=dec_ts,
            legs=legs,
            minutes_out=200.0,
        )
        store.mark_filled(rid)
        store.record_leg_close(rid, 0, 0.49, closed_ts=start_ts + 10.0)
    f_store.record_metrics(1798200000, {"expired_shed": 0, "ws_dropped": 0})
    f_store.flush()
    return store, j, f_writer


def test_r2fix_e4_integrity_inconclusive_without_venue_reconciliation(tmp_path):
    store, j, f_writer = _seed_clean_read_fixture(tmp_path)
    out = compute_read(store, j, now=D1 + 6 * 86400.0, funnel_store=f_writer)
    v = out["verdicts"]
    assert v["integrity"] == "inconclusive"
    assert v["integrity_reason"] == "venue_reconciliation_unavailable"
    assert v["integrity_details"]["reason"] == "venue_reconciliation_unavailable"
    assert v["integrity_details"]["venue_reconciliation_status"] == "unavailable"
    assert v["overall"]["integrity"] == "inconclusive"
    f_writer.close()
    j.close()
    store.close()


def test_r2fix_e4_missed_confirm_penalty_criterion_inconclusive(tmp_path):
    store, j, f_writer = _seed_clean_read_fixture(tmp_path)
    vr = {"execution_count": 5, "cash_net": 1.50}

    # With 0 proxy events -> criterion is inconclusive, proxy flag present
    out_zero = build_read(store, j, now=D1 + 6 * 86400.0, funnel_store=f_writer, venue_reconciliation=vr)
    assert out_zero["verdicts"]["missed_confirm_penalties"] == 0
    assert out_zero["verdicts"]["missed_confirm_penalties_is_proxy"] is True
    assert out_zero["verdicts"]["missed_confirm_venue_penalty_criterion"] == "inconclusive"
    assert out_zero["verdicts"]["overall"]["missed_confirm_venue_penalty_criterion"] == "inconclusive"
    assert out_zero["verdicts"]["safety"] == "met"

    # With 2 internal proxy events -> count stays 2, criterion remains inconclusive,
    # and proxy does not contribute a met/not_met venue-penalty verdict
    j.event("s1_last_look", "e4-0", {"outcome": "decline", "reason": "confirm_deadline_exceeded"}, D1)
    j.event("kill_tripped", None, {"reason": "missed confirmation on q:e4-1"}, D1 + 1.0)
    out_nonzero = build_read(store, j, now=D1 + 6 * 86400.0, funnel_store=f_writer, venue_reconciliation=vr)
    assert out_nonzero["verdicts"]["missed_confirm_penalties"] == 2
    assert out_nonzero["verdicts"]["missed_confirm_penalties_is_proxy"] is True
    assert out_nonzero["verdicts"]["missed_confirm_venue_penalty_criterion"] == "inconclusive"
    assert out_nonzero["verdicts"]["safety"] == "met"
    f_writer.close()
    j.close()
    store.close()


def test_r2fix_e4_integrity_met_with_matching_venue_reconciliation(tmp_path):
    store, j, f_writer = _seed_clean_read_fixture(tmp_path)
    # Matching venue reconciliation (5 executions, $1.50 net cash) -> integrity met
    out_ok = build_read(
        store,
        j,
        now=D1 + 6 * 86400.0,
        funnel_store=f_writer,
        venue_reconciliation={"execution_count": 5, "cash_net": 1.50},
    )
    v_ok = out_ok["verdicts"]
    assert v_ok["integrity"] == "met"
    assert v_ok["integrity_reason"] is None
    assert v_ok["integrity_details"]["venue_reconciliation_status"] == "matched"
    assert v_ok["integrity_details"]["execution_count_discrepancy"] == 0
    assert v_ok["integrity_details"]["cash_net_discrepancy"] == pytest.approx(0.0)
    assert v_ok["overall"]["integrity"] == "met"

    # Mismatched venue reconciliation -> integrity not_met with discrepancy reported
    out_bad = build_read(
        store,
        j,
        now=D1 + 6 * 86400.0,
        funnel_store=f_writer,
        venue_reconciliation={"execution_count": 6, "cash_net": 1.20},
    )
    v_bad = out_bad["verdicts"]
    assert v_bad["integrity"] == "not_met"
    assert v_bad["integrity_reason"] == "venue_reconciliation_discrepancy"
    assert v_bad["integrity_details"]["venue_reconciliation_status"] == "discrepancy"
    assert v_bad["integrity_details"]["execution_count_discrepancy"] == 1
    assert v_bad["integrity_details"]["cash_net_discrepancy"] == pytest.approx(-0.30)
    f_writer.close()
    j.close()
    store.close()
