"""Engine mechanics fixtures: dark-by-default send path, persist-before-send ordering,
uncertain sends, ack pause, last-look, cancellation evidence, and every stop detector."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

import candidate as cand
from candidate import CandidateConfig, LegInput, RFQInput
from engine import DisabledTransport, Engine, TransportDisabled
from journal import Journal, Q_CANCELLED, Q_CANCEL_PENDING, Q_CONFIRMED, Q_DECLINED, Q_EXECUTED, Q_INTENT, Q_SEND_UNCERTAIN, Q_SENT
from risk import PrematureReleaseError

ET = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 24, 19, 0, tzinfo=ET).timestamp()
START = NOW + 30 * 60
GK = {"g1": "nba:2026-12-24:AAA@BBB", "g2": "nba:2026-12-24:CCC@DDD"}


def leg(ticker, game, p=0.5):
    return LegInput(ticker=ticker, side="yes", sport="nba", game_key=GK[game], p_cons_yes=p,
                    source_ts=NOW - 0.5, game_start_ts=START, game_status="pregame")


def rfq(rid, p=0.5):
    return RFQInput(rfq_id=rid, market_ticker="MVE-TEST",
                    legs=(leg("T1", "g1", p), leg("T2", "g2", p)), contracts=1.0)


def live_rid(i=0):
    """An rfq_id the frozen hash assigns to the live arm."""
    rid = f"live-{i}"
    while cand.split_arm(rid, CandidateConfig()) != "live":
        i += 1
        rid = f"live-{i}"
    return rid


class FakeTransport:
    """Fixture venue. Asserts the persist-before-send ordering from inside the send."""

    def __init__(self, journal, ack_ms=40.0, fail_send=False):
        self.journal, self.ack_ms, self.fail_send = journal, ack_ms, fail_send
        self.sent, self.deleted, self.confirmed = [], [], []
        self.persisted_before_send = None

    def send_quote(self, rfq_id, yes_bid, no_bid):
        row = self.journal.quote_for_rfq(rfq_id)
        self.persisted_before_send = bool(row and row["state"] == Q_INTENT
                                          and row["price"] == float(no_bid))
        if self.fail_send:
            raise ConnectionError("ambiguous send failure")
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"venue-{rfq_id}", self.ack_ms

    def delete_quote(self, venue_quote_id):
        self.deleted.append(venue_quote_id)
        return {}

    def confirm_quote(self, venue_quote_id, rfq_id):
        self.confirmed.append((venue_quote_id, rfq_id))
        return {}


def dark_engine(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite"))
    return Engine(j), j


def armed_engine(tmp_path, **tkw):
    j = Journal(str(tmp_path / "j.sqlite"))
    t = FakeTransport(j, **tkw)
    e = Engine(j, transport=t, armed=True, env={"MAK02_PARTICIPATION_ENABLED": "1"})
    assert e.armed
    return e, j, t


# ---- the dark build ---------------------------------------------------------------------------------
def test_dark_build_never_sends(tmp_path):
    e, j = dark_engine(tmp_path)
    assert isinstance(e.transport, DisabledTransport)
    with pytest.raises(TransportDisabled):
        e.transport.send_quote("x", "0.0000", "0.7500")
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    assert d.action == cand.QUOTE
    q = j.quote_for_rfq(d.rfq_id)
    assert q["state"] == Q_INTENT and "held_dark" in (q["note"] or "")
    assert e.risk.exposure() == pytest.approx(0.7632)      # the reservation is real even in the dark


def test_triple_lock_all_three_required(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite"))
    t = FakeTransport(j)
    assert not Engine(j, transport=t, armed=True, env={}).armed            # no env flag
    assert not Engine(j, transport=t, armed=False,
                      env={"MAK02_PARTICIPATION_ENABLED": "1"}).armed      # not armed at construction
    assert not Engine(j, armed=True, env={"MAK02_PARTICIPATION_ENABLED": "1"}).armed  # no transport


def test_duplicate_rfq_gets_one_response(tmp_path):
    e, j = dark_engine(tmp_path)
    r = rfq(live_rid())
    e.process_rfq(r, snapshot_ts=NOW - 0.1, now=NOW)
    d2 = e.process_rfq(r, snapshot_ts=NOW - 0.1, now=NOW)
    assert d2.rfq_id == r.rfq_id
    assert len(j.quotes_in((Q_INTENT,))) == 1


def test_component_bridge_abstains_after_first_selection(tmp_path):
    e, j = dark_engine(tmp_path)
    e.process_rfq(rfq(live_rid(0)), snapshot_ts=NOW - 0.1, now=NOW)
    legs = (leg("T1", "g1"), LegInput(ticker="T3", side="yes", sport="nba",
                                      game_key="nba:2026-12-24:EEE@FFF", p_cons_yes=0.5,
                                      source_ts=NOW - 0.5, game_start_ts=START,
                                      game_status="pregame"))
    d = e.process_rfq(RFQInput(rfq_id=live_rid(100), market_ticker="MVE-TEST", legs=legs,
                               contracts=1.0), snapshot_ts=NOW - 0.1, now=NOW)
    assert d.reason == cand.R_COMPONENT_BRIDGE


# ---- armed path: ordering, uncertainty, ack -------------------------------------------------------------
def test_persist_before_send_and_happy_path(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    assert t.persisted_before_send is True                 # intent row existed, committed, at send time
    q = j.quote_for_rfq(d.rfq_id)
    assert q["state"] == "acked" and t.sent[0][1] == "0.0000"   # NO-only: yes_bid is always zero
    out = e.on_quote_accepted(q["quote_id"], "no", fair_now=0.75, inputs_fresh=True,
                              game_ok=True, now=NOW + 1)
    assert out == "CONFIRMED" and j.get_quote(q["quote_id"])["state"] == Q_CONFIRMED
    pos = e.on_execution(q["quote_id"], "vexec-1", "no", 0.75, 1.0, 0.0132, now=NOW + 2)
    assert pos.startswith("pos:") and j.get_quote(q["quote_id"])["state"] == Q_EXECUTED
    assert not j.killed


def test_uncertain_send_stays_reserved_and_pauses(tmp_path):
    e, j, t = armed_engine(tmp_path, fail_send=True)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    q = j.quote_for_rfq(d.rfq_id)
    assert q["state"] == Q_SEND_UNCERTAIN
    assert e.risk.exposure() == pytest.approx(0.7632)      # uncertain sends remain reserved
    assert j.meta_get("sends_paused")
    assert e.resume_sends(now=NOW) is False                # cannot resume while uncertain


def test_slow_ack_pauses_sends(tmp_path):
    e, j, t = armed_engine(tmp_path, ack_ms=600.0)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    q = j.quote_for_rfq(d.rfq_id)
    assert q["state"] == Q_SENT                            # sent, ack unresolved past 500 ms
    assert j.meta_get("sends_paused")


def test_stale_snapshot_aborts_before_send(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 1.0, now=NOW)   # 1000 ms > 250 ms budget
    q = j.quote_for_rfq(d.rfq_id)
    assert q["state"] == "unsent" and t.sent == []
    assert e.risk.exposure() == 0.0                        # never sent: no venue exposure exists


# ---- last look + stops --------------------------------------------------------------------------------------
def test_last_look_declines_on_fair_fall(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    q = j.quote_for_rfq(d.rfq_id)
    out = e.on_quote_accepted(q["quote_id"], "no", fair_now=0.74, inputs_fresh=True,
                              game_ok=True, now=NOW + 1)   # fair fell 1c from the 0.75 submission
    assert out == "DECLINED" and j.get_quote(q["quote_id"])["state"] == Q_DECLINED
    assert e.risk.exposure() == 0.0


def test_wrong_side_acceptance_trips(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    q = j.quote_for_rfq(d.rfq_id)
    out = e.on_quote_accepted(q["quote_id"], "yes", fair_now=0.75, inputs_fresh=True,
                              game_ok=True, now=NOW + 1)
    assert out == "STOP_WRONG_SIDE" and j.killed


def _confirmed_quote(e, j):
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    q = j.quote_for_rfq(d.rfq_id)
    e.on_quote_accepted(q["quote_id"], "no", fair_now=0.75, inputs_fresh=True, game_ok=True, now=NOW + 1)
    return q


def test_wrong_side_execution_trips(tmp_path):
    e, j, t = armed_engine(tmp_path)
    q = _confirmed_quote(e, j)
    out = e.on_execution(q["quote_id"], "vx", "yes", 0.75, 1.0, 0.0132, now=NOW + 2)
    assert out == "STOP_WRONG_SIDE" and j.killed


def test_unexplained_quantity_trips(tmp_path):
    e, j, t = armed_engine(tmp_path)
    q = _confirmed_quote(e, j)
    out = e.on_execution(q["quote_id"], "vx", "no", 0.75, 2.0, 0.0132, now=NOW + 2)
    assert out == "STOP_UNEXPLAINED_QUANTITY" and j.killed


def test_fee_breach_and_unreported_trip(tmp_path):
    e, j, t = armed_engine(tmp_path)
    q = _confirmed_quote(e, j)
    out = e.on_execution(q["quote_id"], "vx", "no", 0.75, 1.0, 0.05, now=NOW + 2)
    assert out == "STOP_FEE_BREACH" and j.killed

    sub = tmp_path / "second"
    sub.mkdir()
    e2, j2, _ = armed_engine(sub)
    q2 = _confirmed_quote(e2, j2)
    out2 = e2.on_execution(q2["quote_id"], "vy", "no", 0.75, 1.0, None, now=NOW + 2)
    assert out2 == "STOP_FEE_UNREPORTED" and j2.killed


def test_cap_breach_detector_trips_on_execution(tmp_path):
    e, j, t = armed_engine(tmp_path)
    q = _confirmed_quote(e, j)
    # Inject two foreign reservations directly into the journal (a bug's-eye view):
    # E becomes 0.7632 (ours, now a position) + 2 x 0.99 > the $2 start lock.
    for i in range(2):
        j.persist_intent(quote_id=f"inj{i}", decision_id=f"dec:inj{i}", rfq_id=f"inj{i}",
                         price=0.98, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.99,
                         band="primary", component_id=None, event_date="2026-12-24",
                         fair_at_submission=0.98, ts=NOW)
    out = e.on_execution(q["quote_id"], "vx", "no", 0.75, 1.0, 0.0132, now=NOW + 2)
    assert out == "STOP_CAP_BREACH" and j.killed


def test_premature_release_trips_through_engine(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    q = j.quote_for_rfq(d.rfq_id)
    with pytest.raises(PrematureReleaseError):
        e.try_release(q["quote_id"])
    assert j.killed


# ---- cancellation evidence --------------------------------------------------------------------------------------
def test_cancel_lifecycle_and_unacked_cancel_stays_reserved(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    q = j.quote_for_rfq(d.rfq_id)
    assert e.tick(now=NOW + 11) == ["CANCEL_PENDING"]      # 10 s lifetime reached
    assert j.get_quote(q["quote_id"])["state"] == Q_CANCEL_PENDING
    assert e.risk.exposure() == pytest.approx(0.7632)      # unacknowledged: fully reserved
    assert e.on_cancel_ack(q["quote_id"], now=NOW + 12) == "CANCELLED"
    assert j.get_quote(q["quote_id"])["state"] == Q_CANCELLED
    assert e.risk.exposure() == 0.0
    assert e.try_release(q["quote_id"]) == "cancel_acknowledged"


def test_fair_fall_cancels_resting_quote(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    assert e.on_fair_update(d.rfq_id, 0.749, now=NOW + 1) == "HELD"
    assert e.on_fair_update(d.rfq_id, 0.744, now=NOW + 2) == "CANCEL_PENDING"


def test_kill_cancels_resting_and_blocks_new(tmp_path):
    e, j, t = armed_engine(tmp_path)
    d = e.process_rfq(rfq(live_rid()), snapshot_ts=NOW - 0.1, now=NOW)
    assert e.kill("fixture kill", now=NOW + 1) == 1
    assert j.get_quote(j.quote_for_rfq(d.rfq_id)["quote_id"])["state"] == Q_CANCEL_PENDING
    d2 = e.process_rfq(rfq(live_rid(500)), snapshot_ts=NOW - 0.1, now=NOW + 2)
    assert d2.reason == cand.R_KILLED


def test_participation_failure_stop(tmp_path):
    e, j = dark_engine(tmp_path)
    rid_i = 0
    for n in range(199):
        rid = live_rid(rid_i)
        rid_i = int(rid.split("-")[1]) + 1
        d = e.process_rfq(rfq(rid), snapshot_ts=NOW - 0.1, now=NOW)
        assert d.action == cand.QUOTE
        # Expire each quote so the $2 start lock frees headroom for the next response.
        assert e.on_rfq_deleted(rid, now=NOW + 1) == "EXPIRED"
    assert not j.killed
    rid = live_rid(rid_i)                                    # the 200th valid primary response
    e.process_rfq(rfq(rid), snapshot_ts=NOW - 0.1, now=NOW)
    assert j.killed and "participation failure" in (j.kill_reason or "")
