"""Settlement reconstruction fixtures, as the ruling requires before launch:
a known win, a known loss, and an unresolved case -- plus cash reconciliation."""
import pytest

from journal import Journal
import settlement as st
from risk import RiskConfig, RiskGate

NOW = 1_800_000_000.0
TICKERS = ["T1", "T2"]


def _position(j, qid="a", price=0.75, fee=0.0132):
    j.persist_intent(quote_id=qid, decision_id=f"dec:{qid}", rfq_id=f"rfq:{qid}", price=price,
                     quantity=1.0, reserved_fee=fee, reserved_exposure=round(price + fee, 4),
                     band="primary", component_id=None, event_date="2026-12-24",
                     fair_at_submission=price, ts=NOW)
    pos = j.record_execution(execution_id=f"ex:{qid}", quote_id=qid, venue_execution_id=qid,
                             side="no", price=price, quantity=1.0, fee_actual=fee, ts=NOW)
    j.set_quote_state(qid, "executed", NOW)
    return pos


def test_known_win(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite"))
    pos = _position(j)
    # One leg fails on its selected side -> the basket's YES loses -> our NO wins.
    out = st.reconstruct_and_settle(j, pos, {"T1": True, "T2": False}, TICKERS, NOW)
    assert out == "no_win"
    p = j.get_position(pos)
    assert p["state"] == "settled" and p["cashflow"] == pytest.approx(0.25 - 0.0132)
    assert st.reconcile_position(j, pos, NOW) is True


def test_known_loss(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite"))
    pos = _position(j)
    # Every leg wins on its selected side -> basket YES wins -> our NO loses premium + fee.
    out = st.reconstruct_and_settle(j, pos, {"T1": True, "T2": True}, TICKERS, NOW)
    assert out == "yes_win"
    p = j.get_position(pos)
    assert p["cashflow"] == pytest.approx(-(0.75 + 0.0132))
    assert st.reconcile_position(j, pos, NOW) is True
    gate = RiskGate(j, RiskConfig())
    assert gate.settled_losses() == pytest.approx(0.7632)


def test_unresolved_case_keeps_max_loss_treatment(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite"))
    pos = _position(j)
    gate = RiskGate(j, RiskConfig())
    out = st.reconstruct_and_settle(j, pos, {"T1": True, "T2": None}, TICKERS, NOW)
    assert out == "unresolved"
    p = j.get_position(pos)
    assert p["state"] == "open" and p["cashflow"] is None
    assert gate.exposure() == pytest.approx(0.7632)        # still fully counted in E
    assert gate.settled_losses() == 0.0                    # and nothing leaks into L
    # When the last leg grades, the same position settles normally.
    out = st.reconstruct_and_settle(j, pos, {"T1": True, "T2": False}, TICKERS, NOW + 60)
    assert out == "no_win" and st.reconcile_position(j, pos, NOW + 60)


def test_reconciliation_rejects_tampered_cash(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite"))
    pos = _position(j)
    st.reconstruct_and_settle(j, pos, {"T1": True, "T2": False}, TICKERS, NOW)
    j.add_cash_event("payout_received", 0.05, pos, NOW, note="phantom credit")
    assert st.reconcile_position(j, pos, NOW) is False
    assert j.get_position(pos)["reconciled"] == 0
