"""OPS-223 Amendment 2026-12-27 (Luc-authorized): the frozen control's Jan 17 quote stop.

Gate-map row 44: S1 and S2 enforce their 2027-01-17T23:59Z quotes-stop in code; the
frozen control had no stop anywhere in its send path, so a guard-restarted runner
would have kept transmitting past the frozen stop. The amendment mirrors the S1/S2
mechanism -- a transport guard that re-reads the clock at the send boundary and
raises at/after the stop -- in runner.py (no frozen-six file changes).

These tests prove: a decision that would otherwise transmit at a post-stop timestamp
is refused (the venue never sees it; the frozen engine's fail-closed SEND_UNCERTAIN +
send pause is the intended outcome), and a pre-stop decision still transmits.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

import candidate as cand
from candidate import CandidateConfig, LegInput, RFQInput
from engine import Engine
from journal import Journal, Q_ACKED, Q_SEND_UNCERTAIN, Q_SENT
from runner import QUOTES_STOP_TS, ControlQuotesStopped, QuotesStopTransportGuard

ET = ZoneInfo("America/New_York")


class RecordingTransport:
    """Fixture venue: records every call, never fails."""

    def __init__(self, ack_ms=40.0):
        self.ack_ms = ack_ms
        self.sent, self.deleted, self.confirmed = [], [], []
        self.last_429 = None

    def send_quote(self, rfq_id, yes_bid, no_bid):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"venue-{rfq_id}", self.ack_ms

    def delete_quote(self, venue_quote_id):
        self.deleted.append(venue_quote_id)
        return {}

    def confirm_quote(self, venue_quote_id, rfq_id):
        self.confirmed.append((venue_quote_id, rfq_id))
        return {}


def _live_rid(i=0):
    rid = f"live-{i}"
    while cand.split_arm(rid, CandidateConfig()) != "live":
        i += 1
        rid = f"live-{i}"
    return rid


def _rfq_at(rid, now):
    """A two-leg cross-game RFQ that decides QUOTE at decision time `now`:
    legs fresh (0.5 s old), both games 30 min out (inside the 10-60 min window)."""
    start = now + 30 * 60
    date = datetime.fromtimestamp(start, ET).strftime("%Y-%m-%d")
    legs = (
        LegInput(ticker="T1", side="yes", sport="nba",
                 game_key=f"nba:{date}:AAA@BBB", p_cons_yes=0.5,
                 source_ts=now - 0.5, game_start_ts=start, game_status="pregame"),
        LegInput(ticker="T2", side="yes", sport="nba",
                 game_key=f"nba:{date}:CCC@DDD", p_cons_yes=0.5,
                 source_ts=now - 0.5, game_start_ts=start, game_status="pregame"),
    )
    return RFQInput(rfq_id=rid, market_ticker="MVE-TEST", legs=legs, contracts=1.0)


def _armed_engine(tmp_path, transport, clock):
    j = Journal(str(tmp_path / "j.sqlite"))
    e = Engine(j, transport=transport, armed=True,
               env={"MAK02_PARTICIPATION_ENABLED": "1"}, clock=clock)
    assert e.armed
    return e, j


def test_guard_boundary_exact_stop():
    now_ref = [QUOTES_STOP_TS - 1.0]
    raw = RecordingTransport()
    guard = QuotesStopTransportGuard(raw, clock=lambda: now_ref[0])
    # One second before the stop: transmits.
    assert guard.send_quote("r1", "0.0000", "0.7500") == ("venue-r1", 40.0)
    # At the exact stop instant: refused, venue never sees it.
    now_ref[0] = QUOTES_STOP_TS
    with pytest.raises(ControlQuotesStopped):
        guard.send_quote("r2", "0.0000", "0.7500")
    assert len(raw.sent) == 1
    # Cancels/confirms of pre-stop quotes still pass through after the stop:
    # the stop blocks new transmissions only.
    guard.delete_quote("venue-r1")
    guard.confirm_quote("venue-r1", "r1")
    assert raw.deleted == ["venue-r1"]
    assert raw.confirmed == [("venue-r1", "r1")]


def test_engine_sends_pre_stop_and_refuses_post_stop(tmp_path):
    now_ref = [QUOTES_STOP_TS - 3600.0]
    clock = lambda: now_ref[0]  # noqa: E731 -- one mutable clock for engine + guard
    raw = RecordingTransport()
    guard = QuotesStopTransportGuard(raw, clock=clock)
    e, j = _armed_engine(tmp_path, guard, clock)

    # Pre-stop: the decision transmits through the guard.
    now = now_ref[0]
    d = e.process_rfq(_rfq_at(_live_rid(0), now), snapshot_ts=now, now=now)
    assert d.action == cand.QUOTE
    assert len(raw.sent) == 1
    q = j.quote_for_rfq(d.rfq_id)
    assert q["state"] in (Q_SENT, Q_ACKED)

    # Post-stop: the same shape of decision is refused at the send boundary.
    now_ref[0] = QUOTES_STOP_TS + 3600.0
    now = now_ref[0]
    rid = _live_rid(100)
    d2 = e.process_rfq(_rfq_at(rid, now), snapshot_ts=now, now=now)
    assert d2.action == cand.QUOTE  # the decision itself still forms...
    assert len(raw.sent) == 1       # ...but nothing new reaches the venue
    q2 = j.quote_for_rfq(rid)
    assert q2["state"] == Q_SEND_UNCERTAIN          # fail-closed, stays reserved
    assert j.meta_get("sends_paused")               # and sends pause, per the frozen engine
    j.close()


def test_unguarded_engine_would_transmit_post_stop(tmp_path):
    """Control case: without the guard, the identical post-stop decision DOES
    transmit -- proving the guarded refusal above is the stop working, not the
    decision failing for some other reason."""
    now = QUOTES_STOP_TS + 3600.0
    raw = RecordingTransport()
    e, j = _armed_engine(tmp_path, raw, clock=lambda: now)
    rid = _live_rid(200)
    d = e.process_rfq(_rfq_at(rid, now), snapshot_ts=now, now=now)
    assert d.action == cand.QUOTE
    assert len(raw.sent) == 1
    j.close()
