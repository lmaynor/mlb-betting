"""Gate 36: the frozen control's price-band gate (candidate.band_for_price, reached via decide()).

Claim named by the gate: the NO quote price (nearest cent, ties down) is sorted into the primary
band (61c to 90c; 60.3c floor rounds inward to the 61c tick; exactly 0.90 primary) or the
secondary band (0.91 to 0.97), otherwise the basket abstains ABSTAIN_OUT_OF_BAND.

Evidence layers:
  1. REAL journaled basket: Dec 26 2026 rfq b6ccddb2 (three NBA legs, real p_cons_yes, real
     starts, real decision clock; values committed in the live test file
     tests/test_s2_excludes_fees_bound.py). Run through the control's own decide().
  2. Full-grid sweep of 4,950 fair values through decide() against an independent integer-cent
     reference written from the spec text (not from the code).
  3. Cross-check against the funnel's separate reimplementation (funnel.band_hypothetical).
  4. Runner-level path (tape -> ParticipationRunner -> Engine -> decide -> journal row) with
     the real leg probabilities, reading the journal decision row back.
"""
import math
import sqlite3

import pytest

import candidate as cand
import funnel
import test_runner as ctl
import test_s2_excludes_fees_bound as named
from candidate import CandidateConfig, ComponentIndex, DeliveryState, LegInput, RFQInput

CFG = CandidateConfig()
DEC_TS = named.DECISION_TS      # 1798328103.0 = 2026-12-26T23:35:03Z (the real decision clock)


def _named_legs(source_ts_override=None):
    out = []
    for l in named.NAMED_LEGS:
        out.append(LegInput(ticker=l.ticker, side=l.side, sport=l.sport, game_key=l.game_key,
                            p_cons_yes=l.p_cons_yes,
                            source_ts=l.source_ts if source_ts_override is None else source_ts_override,
                            game_start_ts=l.game_start_ts, game_status=l.game_status,
                            event_ticker=l.event_ticker))
    return tuple(out)


def _decide(legs, now=DEC_TS, contracts=1.0, rid="b6ccddb2"):
    return cand.decide(RFQInput(rid, "MVE", legs, contracts=contracts), now, CFG, ComponentIndex(), DeliveryState())


def test_trace_real_basket_b6ccddb2_reaches_band_and_prices_primary():
    legs = _named_legs(source_ts_override=DEC_TS - 1.0)   # COUNTERFACTUAL: legs 1 s old (real ages were 320-392 s)
    d = _decide(legs, rid="b6ccddb2")
    joint = 1.0
    for l in legs:
        joint *= l.p_cons_yes
    hand_fair = 1.0 - joint
    print("\nTRACE real basket rfq b6ccddb2, decision clock %.0f (2026-12-26T23:35:03Z)" % DEC_TS)
    for l in legs:
        print("  leg %s side=%s p_yes=%.16f start=%.0f minutes_out=%.2f" % (
            l.ticker, l.side, l.p_cons_yes, l.game_start_ts, (l.game_start_ts - DEC_TS) / 60.0))
    print("  hand fair_no = 1 - prod = %.16f (journal said 0.7275365)" % hand_fair)
    print("  decide(): action=%s reason=%s band=%s fair_no=%.16f quote_price=%s tick_delta=%s arm=%s" % (
        d.action, d.reason, d.band, d.fair_no, d.quote_price, d.tick_delta, d.arm))
    assert d.fair_no == pytest.approx(hand_fair, abs=1e-15)
    assert d.fair_no == pytest.approx(0.7275365244183973, abs=1e-12)     # the journal's number
    assert d.quote_price == 0.73 and d.band == "primary"
    assert funnel.band_hypothetical(d.quote_price, CFG) == "primary"


def test_trace_real_basket_with_its_real_ages_dies_before_the_band():
    """What the live path actually did with this basket: legs 392/320/320 s old -> stale, band never reached."""
    d = _decide(_named_legs())
    assert d.reason == cand.R_FRESHNESS and d.band is None and d.fair_no is None
    print("\nTRACE same basket, real ages: %s/%s band=%s fair_no=%s (band gate never reached, as journaled)" % (
        d.action, d.reason, d.band, d.fair_no))


def _ref_price_cents(k):
    """Independent spec: nearest cent of fair=k/10000, exact half-cent rounds DOWN."""
    c, r = divmod(k, 100)
    if r > 50:
        return c + 1
    return c            # r <= 50: down (r == 50 is the tie, rounds down)


def _ref_band(cents):
    if 61 <= cents <= 90:
        return "primary"
    if 91 <= cents <= 97:
        return "secondary"
    return None


def _two_leg(fair):
    # leg1 p=0.5 yes; leg2 chosen so 1 - 0.5*p2 == fair
    p2 = 2.0 * (1.0 - fair)
    start = DEC_TS + 30 * 60
    mk = lambda t, g, p: LegInput(ticker=t, side="yes", sport="nba", game_key=g, p_cons_yes=p,
                                  source_ts=DEC_TS - 0.5, game_start_ts=start, game_status="pregame")
    return (mk("T1", "nba:2026-12-26:AAA@BBB", 0.5), mk("T2", "nba:2026-12-26:CCC@DDD", p2))


def test_full_grid_decide_band_equals_independent_reference():
    bad, n_band, n_by = [], {"primary": 0, "secondary": 0, "out": 0}, {}
    for k in range(5001, 10000):              # fair 0.5001 .. 0.9999 in 0.0001 steps
        fair = k / 10000.0
        if not (0.0 < 2.0 * (1.0 - fair) < 1.0):
            continue
        d = _decide(_two_leg(fair), rid="grid-%d" % k)
        want_cents = _ref_price_cents(k)
        want_band = _ref_band(want_cents)
        got_band = d.band
        got_price_cents = None if d.quote_price is None else round(d.quote_price * 100)
        # ties (k%100==50) rounded down by spec; everything else nearest.
        if got_band != want_band or got_price_cents != want_cents:
            bad.append((k, fair, want_cents, want_band, got_price_cents, got_band, d.reason))
        n_band[want_band or "out"] += 1
    print("\nGRID fair 0.5001..0.9999 step 0.0001: n=%d reference bands %s; mismatches=%d" % (
        sum(n_band.values()), n_band, len(bad)))
    assert not bad, bad[:5]


def test_tie_and_edge_cases_through_decide():
    rows = []
    for fair, want_band, want_cents in [
        (0.604, None, 60), (0.605, None, 60), (0.6051, "primary", 61), (0.606, "primary", 61),
        (0.9049, "primary", 90), (0.905, "primary", 90), (0.9051, "secondary", 91),
        (0.9749, "secondary", 97), (0.975, "secondary", 97), (0.9751, None, 98),
    ]:
        d = _decide(_two_leg(fair), rid="edge-%s" % fair)
        rows.append((fair, d.band, d.quote_price, d.reason))
        assert d.band == want_band and round(d.quote_price * 100) == want_cents, (fair, d)
    print("\nEDGES (fair -> band, price, reason):")
    for r in rows:
        print("  %.4f -> %s, %.2f, %s" % r)


def test_funnel_reimplementation_agrees_on_every_tick():
    bad = []
    for c in range(1, 100):
        price = c / 100.0
        a = cand.band_for_price(price, CFG)
        b = funnel.band_hypothetical(price, CFG)
        b = None if b == "out" else b
        if a != b:
            bad.append((c, a, b))
    print("\nFUNNEL vs candidate.band_for_price over 99 ticks: disagreements=%d" % len(bad))
    assert not bad, bad


def test_band_gate_is_reached_only_after_quantity_gate():
    """Order claim in the gate map: band sits behind exactly-one-contract. contracts=2 never prices."""
    d = _decide(_named_legs(source_ts_override=DEC_TS - 1.0), contracts=2.0)
    assert d.reason == cand.R_QUANTITY and d.fair_no is None and d.band is None


def _runner_decide(tmp_path, p1, p2, tag):
    runner, journal, transport = ctl._make_harness(tmp_path, armed=True, tape_ts=ctl.NOW, p1=p1, p2=p2)
    rid = ctl._live_rfq_id(tag)
    d = runner.handle_event("rfq_created", ctl._rfq_msg(rid), received_ts=ctl.NOW)
    con = sqlite3.connect(str(tmp_path / "journal.sqlite3"))
    row = con.execute("select action, reason, band, fair_no, quote_price from decisions where rfq_id=?", (rid,)).fetchone()
    con.close()
    sent = list(transport.sent)
    journal.close()
    return d, row, sent, rid


def test_trace_runner_path_with_real_leg_probabilities(tmp_path):
    """Tape -> ParticipationRunner -> Engine -> decide -> journal, two real legs of b6ccddb2:
    DAL 0.572123498461233 and ORL 0.6187208083118863 -> fair_no 0.646015 -> 0.65 primary quote.
    MEM 0.7697040726633461 and DAL -> fair_no 0.559634 -> 0.56 out of band."""
    (tmp_path / "a").mkdir()
    d, row, sent, rid = _runner_decide(tmp_path / "a", 0.572123498461233, 0.6187208083118863, "rfq-b36a")
    exp = 1.0 - 0.572123498461233 * 0.6187208083118863
    print("\nTRACE runner (DAL,ORL): decisions row = %s; sent=%s" % (row, sent))
    assert row[2] == "primary" and row[4] == 0.65 and row[3] == pytest.approx(exp, abs=1e-15)
    assert sent == [(rid, "0.0000", "0.6500")]
    (tmp_path / "b").mkdir()
    d2, row2, sent2, rid2 = _runner_decide(tmp_path / "b", 0.7697040726633461, 0.572123498461233, "rfq-b36b")
    exp2 = 1.0 - 0.7697040726633461 * 0.572123498461233
    print("TRACE runner (MEM,DAL): decisions row = %s; sent=%s" % (row2, sent2))
    assert row2[1] == cand.R_BAND and row2[2] is None and row2[4] == 0.56 and row2[3] == pytest.approx(exp2, abs=1e-15)
    assert sent2 == []
