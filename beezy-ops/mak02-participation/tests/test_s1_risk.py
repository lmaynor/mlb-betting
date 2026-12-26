"""Tests for OPS-225 S1 conservative fee accounting and S1RiskGate (F3)."""

from __future__ import annotations

import pytest

import candidate as cand
from journal import Journal, Q_CANCELLED, Q_EXPIRED, Q_SENT, Q_UNSENT
from s1_config import s1_risk_config
from s1_risk import S1RiskGate

NOW = 1798300000.0


def _seed_quote(
    j: Journal,
    rid: str,
    *,
    games: tuple[str, ...],
    players: tuple[str, ...] = (),
    component_id: str = "comp:1",
    event_date: str = "2026-12-26",
    band: str = "primary",
    price: float = 0.86,
    qty: float = 1.0,
    reserved_fee: float = 0.0085,
    state: str = Q_SENT,
):
    d = cand.Decision(
        cand.QUOTE,
        cand.QUOTE,
        rid,
        band=band,
        arm="live",
        fair_no=price,
        quote_price=price,
        tick_delta=0.0,
        component_games=games,
        component_id=component_id,
        event_date=event_date,
        resolved_quantity=qty,
    )
    legs = [{"player_norm": pl} for pl in players]
    j.record_decision(d, legs, NOW)
    qid = f"q:{rid}"
    j.persist_intent(
        quote_id=qid,
        decision_id=f"dec:{rid}",
        rfq_id=rid,
        price=price,
        quantity=qty,
        reserved_fee=reserved_fee,
        reserved_exposure=round(price * qty + reserved_fee, 4),
        band=band,
        component_id=component_id,
        event_date=event_date,
        fair_at_submission=price,
        ts=NOW,
    )
    if state != "intent":
        j.set_quote_state(qid, state, NOW, venue_quote_id=f"vq-{rid}")
    return qid


def test_conservative_fee_accounting_open_positions(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    gate = S1RiskGate(j, s1_risk_config())

    # Open position with fee_actual=None retains reserved_fee (0.86 + 0.0085 = 0.8685)
    qid1 = _seed_quote(
        j, "r1", games=("g1", "g2"), players=("p1",), component_id="c1",
        band="secondary", price=0.86, qty=1.0, reserved_fee=0.0085, state=Q_SENT,
    )
    j.record_execution(
        execution_id="ex1", quote_id=qid1, venue_execution_id="ve1",
        side="no", price=0.86, quantity=1.0, fee_actual=None, ts=NOW,
    )
    j.set_quote_state(qid1, "executed", NOW)

    assert gate.exposure() == pytest.approx(0.8685)
    assert gate.secondary_exposure() == pytest.approx(0.8685)
    gmap, pmap, cmap = gate.exposure_by()
    assert gmap["g1"] == pytest.approx(0.8685)
    assert pmap["p1"] == pytest.approx(0.8685)
    assert cmap["c1"] == pytest.approx(0.8685)

    # fee_actual below reserved_fee still uses reserved_fee
    qid2 = _seed_quote(
        j, "r2", games=("g3", "g4"), component_id="c2",
        band="primary", price=0.80, qty=1.0, reserved_fee=0.0112, state=Q_SENT,
    )
    j.record_execution(
        execution_id="ex2", quote_id=qid2, venue_execution_id="ve2",
        side="no", price=0.80, quantity=1.0, fee_actual=0.0050, ts=NOW,
    )
    j.set_quote_state(qid2, "executed", NOW)
    assert gate.exposure() == pytest.approx(0.8685 + 0.8112)

    # fee_actual above reserved_fee uses fee_actual
    qid3 = _seed_quote(
        j, "r3", games=("g5", "g6"), component_id="c3",
        band="primary", price=0.75, qty=1.0, reserved_fee=0.0100, state=Q_SENT,
    )
    j.record_execution(
        execution_id="ex3", quote_id=qid3, venue_execution_id="ve3",
        side="no", price=0.75, quantity=1.0, fee_actual=0.0150, ts=NOW,
    )
    j.set_quote_state(qid3, "executed", NOW)
    assert gate.exposure() == pytest.approx(0.8685 + 0.8112 + 0.7650)
    j.close()


def test_cumulative_committed_counts_wins_cancels_excludes_unsent(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    gate = S1RiskGate(j, s1_risk_config())

    # Unlock $2 start lock via a settled+reconciled WINNING quote on g_win ($0.90)
    qid_win = _seed_quote(
        j, "r-win", games=("g_target", "g_other1"), component_id="c_win",
        price=0.89, qty=1.0, reserved_fee=0.01, state=Q_SENT,
    )
    pos_id = j.record_execution(
        execution_id="ex-win", quote_id=qid_win, venue_execution_id="vw",
        side="no", price=0.89, quantity=1.0, fee_actual=0.01, ts=NOW,
    )
    j.set_quote_state(qid_win, "executed", NOW)
    j.settle_position(pos_id, "no_win", 0.10, NOW)
    j.mark_reconciled(pos_id, NOW)

    # Add cancelled ($1.80) and expired ($1.80) quotes touching g_target -> total committed = 4.50
    _seed_quote(
        j, "r-can", games=("g_target", "g_other2"), component_id="c_can",
        price=0.90, qty=2.0, reserved_fee=0.0, state=Q_CANCELLED,
    )
    _seed_quote(
        j, "r-exp", games=("g_target", "g_other3"), component_id="c_exp",
        price=0.90, qty=2.0, reserved_fee=0.0, state=Q_EXPIRED,
    )
    # Q_UNSENT must NOT be counted
    _seed_quote(
        j, "r-unsent", games=("g_target", "g_other4"), component_id="c_unsent",
        price=0.90, qty=1.0, reserved_fee=0.0, state=Q_UNSENT,
    )

    cum = gate.cumulative_committed_by_game()
    assert cum["g_target"] == pytest.approx(4.50)

    # Next 0.70 quote on g_target pushes 4.50 + 0.70 = 5.20 > 5.00 -> REJ_GAME_CUMULATIVE_CAP
    ok, why, _ = gate.check(
        price=0.69, quantity=1.0, reserved_fee=0.01, band="primary",
        games=["g_target", "g_fresh"], players=[], component_id="c_new",
    )
    assert not ok
    assert why == "REJ_GAME_CUMULATIVE_CAP"
    j.close()


def test_concurrent_game_cap_5_vs_player_cap_10(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    gate = S1RiskGate(j, s1_risk_config())

    # Unlock start lock on unrelated games
    qid_u = _seed_quote(j, "r-unlock", games=("gu1", "gu2"), component_id="cu", price=0.50, reserved_fee=0.0, state=Q_SENT)
    pid_u = j.record_execution(
        execution_id="ex-u", quote_id=qid_u, venue_execution_id="vu",
        side="no", price=0.50, quantity=1.0, fee_actual=0.0, ts=NOW,
    )
    j.set_quote_state(qid_u, "executed", NOW)
    j.settle_position(pid_u, "no_win", 0.50, NOW)
    j.mark_reconciled(pid_u, NOW)

    # $7.00 open exposure on player "lebron" across distinct games (each game <= $3.50)
    for idx in range(7):
        _seed_quote(
            j, f"r-pl-{idx}",
            games=(f"ga-{idx}", f"gb-{idx}"),
            players=("lebron",),
            component_id=f"c-pl-{idx}",
            price=0.90,
            qty=1.0,
            reserved_fee=0.10,
            state=Q_SENT,
        )
    # Adding 8th $0.90 quote for "lebron" on fresh games passes ($8.00 <= $10 shared cap)
    ok_pl, why_pl, _ = gate.check(
        price=0.90, quantity=1.0, reserved_fee=0.10, band="primary",
        games=["ga-new", "gb-new"], players=["lebron"], component_id="c-pl-new",
    )
    assert ok_pl and why_pl == ""

    # Meanwhile, $4.50 concurrent on g_hot rejects another $0.70 quote with REJ_GAME_CONCURRENT_CAP
    for idx in range(5):
        _seed_quote(
            j, f"r-ghot-{idx}",
            games=("g_hot", f"g_opp_{idx}"),
            component_id=f"c-hot-{idx}",
            price=0.90,
            qty=1.0,
            reserved_fee=0.0,
            state=Q_SENT,
        )
    ok_g, why_g, _ = gate.check(
        price=0.70, quantity=1.0, reserved_fee=0.0, band="primary",
        games=["g_hot", "g_opp_new"], players=[], component_id="c-hot-new",
    )
    assert not ok_g
    assert why_g == "REJ_GAME_CONCURRENT_CAP"
    j.close()


def test_active_slate_gate_and_audit_caps(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    current_slate = "2026-12-27"
    gate = S1RiskGate(j, s1_risk_config(), slate_provider=lambda: current_slate)

    # Resting quote on 2026-12-26 blocks 2026-12-27
    qid1 = _seed_quote(
        j, "r-slate1", games=("g1", "g2"), component_id="c1",
        event_date="2026-12-26", price=0.80, reserved_fee=0.01, state=Q_SENT,
    )
    ok, why, _ = gate.check(
        price=0.80, quantity=1.0, reserved_fee=0.01, band="primary",
        games=["g3", "g4"], players=[], component_id="c2",
    )
    assert not ok
    assert why == "REJ_SLATE_ACTIVE"

    # Once terminal (cancelled), 2026-12-27 is allowed
    j.set_quote_state(qid1, Q_CANCELLED, NOW)
    ok2, why2, _ = gate.check(
        price=0.80, quantity=1.0, reserved_fee=0.01, band="primary",
        games=["g3", "g4"], players=[], component_id="c2",
    )
    assert ok2 and why2 == ""

    # audit_caps flags open position exceeding max_loss_per_quote (naming position and quote)
    qid_bad = _seed_quote(
        j, "r-badpos", games=("g5", "g6"), component_id="c_bad",
        event_date="2026-12-27", price=0.95, qty=1.0, reserved_fee=0.06, state=Q_SENT,
    )
    pos_bad = j.record_execution(
        execution_id="ex-bad", quote_id=qid_bad, venue_execution_id="vb",
        side="no", price=0.95, quantity=1.0, fee_actual=0.06, ts=NOW,
    )
    j.set_quote_state(qid_bad, "executed", NOW)
    violations = gate.audit_caps()
    assert any(pos_bad in v and qid_bad in v for v in violations)
    j.close()
