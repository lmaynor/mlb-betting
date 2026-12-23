"""Risk-control fixtures: the $1 / $20 / $10 / $60 caps, the $2 start lock and its
release, wins never replenishing L, the secondary sub-envelope, premature release."""
import pytest

from journal import Journal, Q_CANCEL_PENDING, Q_CANCELLED, Q_INTENT, Q_SENT
from risk import PrematureReleaseError, RiskConfig, RiskGate
import settlement as st

NOW = 1_800_000_000.0


def _journal(tmp_path):
    return Journal(str(tmp_path / "j.sqlite"))


def _intent(j, qid, *, price=0.75, fee=0.0132, band="primary", comp=None, date="2026-12-24"):
    j.persist_intent(quote_id=qid, decision_id=f"dec:{qid}", rfq_id=f"rfq:{qid}", price=price,
                     quantity=1.0, reserved_fee=fee, reserved_exposure=round(price + fee, 4),
                     band=band, component_id=comp, event_date=date, fair_at_submission=price,
                     ts=NOW)


def test_per_quote_cap_includes_fees(tmp_path):
    j = _journal(tmp_path)
    gate = RiskGate(j, RiskConfig())
    ok, why, ml = gate.check(price=0.99, quantity=1.0, reserved_fee=0.02, band="primary",
                             games=[], players=[], component_id=None)
    assert not ok and why == "REJ_PER_QUOTE_LOSS" and ml == 1.01
    ok, _, ml = gate.check(price=0.97, quantity=1.0, reserved_fee=0.0021, band="primary",
                           games=[], players=[], component_id=None)
    assert ok and ml == 0.9721


def test_start_lock_two_dollars(tmp_path):
    j = _journal(tmp_path)
    gate = RiskGate(j, RiskConfig())
    _intent(j, "a")
    _intent(j, "b")                                    # E = 2 x 0.7632 = 1.5264 <= $2 start lock
    ok, why, _ = gate.check(price=0.75, quantity=1.0, reserved_fee=0.0132, band="primary",
                            games=[], players=[], component_id=None)
    assert not ok and why == "REJ_CONCURRENT_CAP"      # a third would make 2.2896 > 2
    assert gate.concurrent_cap() == 2.00


def test_start_lock_releases_only_after_settle_and_reconcile(tmp_path):
    j = _journal(tmp_path)
    gate = RiskGate(j, RiskConfig())
    _intent(j, "a")
    j.set_quote_state("a", Q_SENT, NOW)
    pos = j.record_execution(execution_id="ex:a", quote_id="a", venue_execution_id="v1",
                             side="no", price=0.75, quantity=1.0, fee_actual=0.0132, ts=NOW)
    j.set_quote_state("a", "executed", NOW)
    assert gate.concurrent_cap() == 2.00               # executed but not settled: still locked
    out = st.reconstruct_and_settle(j, pos, {"T1": True, "T2": False}, ["T1", "T2"], NOW)
    assert out == "no_win"
    assert gate.concurrent_cap() == 2.00               # settled but not reconciled: still locked
    assert st.reconcile_position(j, pos, NOW)
    assert gate.concurrent_cap() == 20.00              # settled AND reconciled: $20 unlocked


def test_losses_accumulate_and_wins_do_not_replenish(tmp_path):
    j = _journal(tmp_path)
    gate = RiskGate(j, RiskConfig())
    for qid, outcomes in (("a", {"T1": True, "T2": True}),      # YES wins: we lose 0.7632
                          ("b", {"T1": True, "T2": False})):    # NO wins: we gain 0.2368
        _intent(j, qid)
        pos = j.record_execution(execution_id=f"ex:{qid}", quote_id=qid, venue_execution_id=qid,
                                 side="no", price=0.75, quantity=1.0, fee_actual=0.0132, ts=NOW)
        j.set_quote_state(qid, "executed", NOW)
        st.reconstruct_and_settle(j, pos, outcomes, ["T1", "T2"], NOW)
    assert gate.settled_losses() == 0.7632             # the win did NOT offset L
    assert gate.audit_caps() == []


def test_campaign_envelope_binds(tmp_path):
    j = _journal(tmp_path)
    _intent(j, "a")
    pos = j.record_execution(execution_id="ex:a", quote_id="a", venue_execution_id="a",
                             side="no", price=0.75, quantity=1.0, fee_actual=0.0132, ts=NOW)
    j.set_quote_state("a", "executed", NOW)
    st.reconstruct_and_settle(j, pos, {"T1": True, "T2": True}, ["T1", "T2"], NOW)
    st.reconcile_position(j, pos, NOW)
    tight = RiskGate(j, RiskConfig(campaign_envelope=1.50, max_concurrent_exposure=20.0))
    ok, why, _ = tight.check(price=0.75, quantity=1.0, reserved_fee=0.0132, band="primary",
                             games=[], players=[], component_id=None)
    assert not ok and why == "REJ_CAMPAIGN_ENVELOPE"   # L 0.7632 + new 0.7632 = 1.5264 > 1.50


def test_secondary_sub_envelope_and_concurrent(tmp_path):
    j = _journal(tmp_path)
    gate = RiskGate(j, RiskConfig(max_concurrent_exposure=20.0))
    # Unlock the start lock first so the $20 cap is the operative concurrent cap.
    _intent(j, "unlock", band="primary")
    pos = j.record_execution(execution_id="ex:u", quote_id="unlock", venue_execution_id="u",
                             side="no", price=0.75, quantity=1.0, fee_actual=0.0132, ts=NOW)
    j.set_quote_state("unlock", "executed", NOW)
    st.reconstruct_and_settle(j, pos, {"T1": True, "T2": False}, ["T1", "T2"], NOW)
    st.reconcile_position(j, pos, NOW)
    for i in range(4):                                  # 4 x 0.9158 = 3.6632 <= $4 secondary concurrent
        _intent(j, f"s{i}", price=0.91, fee=0.0058, band="secondary")
    ok, why, _ = gate.check(price=0.91, quantity=1.0, reserved_fee=0.0058, band="secondary",
                            games=[], players=[], component_id=None)
    assert not ok and why == "REJ_SECONDARY_CONCURRENT"


def test_shared_component_cap(tmp_path):
    j = _journal(tmp_path)
    gate = RiskGate(j, RiskConfig(max_concurrent_exposure=20.0, campaign_envelope=600.0))
    # Fourteen intents on one component at 0.7632 each: 14 x 0.7632 = 10.6848 > $10.
    for i in range(14):
        _intent(j, f"c{i}", comp="comp:X")
    g, p, c = gate.exposure_by()
    assert c["comp:X"] == pytest.approx(14 * 0.7632, abs=1e-6)
    violations = gate.audit_caps()
    assert any("component comp:X" in v for v in violations)


def test_premature_release_trips(tmp_path):
    j = _journal(tmp_path)
    gate = RiskGate(j, RiskConfig())
    _intent(j, "a")
    q = j.get_quote("a")
    assert q["state"] == Q_INTENT
    with pytest.raises(PrematureReleaseError):
        gate.assert_release_allowed(q)
    j.set_quote_state("a", Q_CANCEL_PENDING, NOW)
    with pytest.raises(PrematureReleaseError):          # unacknowledged cancel: still reserved
        gate.assert_release_allowed(j.get_quote("a"))
    j.set_quote_state("a", Q_CANCELLED, NOW)
    assert gate.assert_release_allowed(j.get_quote("a")) == "cancel_acknowledged"
