"""Gate 40: the frozen control's dollar caps ($1 per quote, $20 concurrent with $2 start lock,
$10 shared per game/player/component, $60 campaign envelope, secondary $4 / $10).

Claim named by the gate: Astra's caps are enforced atomically before any quote reserves exposure,
and recomputed from the journal. The gate map said the caps had never bound and that the tests
only cover part of them (no engine-level REJ_ reason, no check()-level shared-cap test).

Method: REPLAY, not live. The real Engine.process_rfq (frozen engine.py + risk.py + candidate.py)
runs end to end on a temp journal with the frozen configs, unarmed (dark send path), on baskets
built from real-shaped inputs. Each cap is driven until it binds and the rejection reason and
dollar arithmetic are compared to a by-hand calculation. This proves the cap CODE on inputs that
reach it through the real decision path. It does NOT prove a live bind (none has happened).
"""
import json
import os
import threading

import pytest

import candidate as cand
import manifest
import settlement as st
from candidate import CandidateConfig, LegInput, RFQInput
from conftest import PKG
from engine import Engine
from journal import Journal
from risk import RiskConfig, RiskGate

CFG = CandidateConfig()
DAY0 = 1798300000.0          # a clock value; days are shifted by 86400 s where a second date is needed
FEE65 = cand.fee_max(1.0, 0.65, CFG)          # 0.016
FEE90 = cand.fee_max(1.0, 0.90, CFG)          # 0.0063
FEE97 = cand.fee_max(1.0, 0.97, CFG)          # 0.0021
FEE61 = cand.fee_max(1.0, 0.61, CFG)


def _live_rid(tag, i):
    n = 0
    while True:
        rid = f"{tag}-{i}-{n}"
        if cand.split_arm(rid, CFG) == "live":
            return rid
        n += 1


def _legs(games, ps, now, players=None):
    start = now + 30 * 60
    out = []
    for k, (g, p) in enumerate(zip(games, ps)):
        out.append(LegInput(ticker=f"T-{g}", side="yes", sport="nba", game_key=g, p_cons_yes=p,
                            source_ts=now - 0.5, game_start_ts=start, game_status="pregame",
                            player_norm=(players[k] if players else None)))
    return tuple(out)


def _fresh(tmp_path, name="j.sqlite"):
    j = Journal(str(tmp_path / name))
    e = Engine(j, cfg=CFG, risk_cfg=RiskConfig(), armed=False, clock=lambda: DAY0)
    return e, j


def _rejects(j):
    rows = j._c.execute("select ref, payload_json from events where kind='quote_gate_rejected'").fetchall()
    return [(r["ref"], json.loads(r["payload_json"])["reason"]) for r in rows]


def _basket(e, tag, i, games, ps, now=DAY0, players=None):
    rid = _live_rid(tag, i)
    rfq = RFQInput(rid, "MVE", _legs(games, ps, now, players), contracts=1.0)
    return e.process_rfq(rfq, snapshot_ts=now, now=now)


def G(n):
    return f"nba:2026-12-26:A{n}@B{n}"


# p pairs that price at a given NO fair: leg1 = 0.5, leg2 = 2*(1-fair)
P65 = [0.5, 0.70]       # fair 0.65
P90 = [0.5, 0.20]       # fair 0.90
P97 = [0.5, 0.06]       # fair 0.97
P61 = [0.5, 0.78]       # fair 0.61


def _unlock(e, j, now=DAY0):
    """Real flow to a settled AND reconciled position: admit, execute, settle, reconcile."""
    games = ["nba:2026-12-26:U1@U2", "nba:2026-12-26:U3@U4"]
    d = _basket(e, "unlock", 0, games, P65, now)
    assert d.action == cand.QUOTE, d
    qid = f"q:{d.rfq_id}"
    pos = e.on_execution(qid, "venue-ex-unlock", "no", d.quote_price, 1.0, cand.fee_max(1.0, d.quote_price, CFG), now)
    assert isinstance(pos, str) and pos.startswith("pos:"), pos
    return pos, [f"T-{g}" for g in games]


def _settle_and_reconcile(j, pos, tickers, now=DAY0, reconcile=True):
    out = st.reconstruct_and_settle(j, pos, {t: True for t in tickers[:1]} | {tickers[1]: False}, tickers, now)
    assert out in ("no_win", "no_loss"), out
    if reconcile:
        assert st.reconcile_position(j, pos, now)


# ----------------------------------------------------------------------------- configs

def test_live_config_equals_frozen_manifest_and_manifest_verifies():
    doc = json.load(open(os.path.join(PKG, "manifest.json"), encoding="utf-8"))
    assert RiskConfig().as_dict() == doc["payload"]["risk_config"]
    assert CandidateConfig().as_dict() == doc["payload"]["candidate_config"]
    assert manifest.verify() is True
    print("\nRISK CONFIG (frozen, equals manifest.json): %s" % RiskConfig().as_dict())


# ----------------------------------------------------------------------------- $1 per quote

def test_per_quote_cap_boundary_and_it_cannot_bind_for_this_candidate(tmp_path):
    worst = max((c / 100.0 + cand.fee_max(1.0, c / 100.0, CFG), c) for c in range(61, 98))
    print("\n$1 PER QUOTE: max over band ticks 61c..97c of price+fee_max = %.4f at %dc" % (worst[0], worst[1]))
    assert round(worst[0], 4) == 0.9721 and worst[1] == 97
    j = Journal(str(tmp_path / "pq.sqlite"))
    gate = RiskGate(j, RiskConfig())
    kw = dict(quantity=1.0, band="primary", games=[], players=[], component_id=None)
    assert gate.check(price=0.97, reserved_fee=0.0021, **kw)[:2] == (True, "")           # 0.9721
    assert gate.check(price=0.99, reserved_fee=0.01, **kw)[:2] == (True, "")             # exactly 1.0000 allowed
    ok, why, ml = gate.check(price=0.99, reserved_fee=0.0101, **kw)                       # 1.0001 refused
    assert (ok, why) == (False, "REJ_PER_QUOTE_LOSS") and ml == 1.0001
    # and decide() cannot emit a price above 0.97 at all (grid shown in test_g36_band)


# ----------------------------------------------------------------------------- $2 start lock and $20

def test_start_lock_binds_on_the_fourth_quote_then_releases_only_after_settle_and_reconcile(tmp_path):
    e, j = _fresh(tmp_path)
    ds = [_basket(e, "lock", i, [G(2 * i), G(2 * i + 1)], P65) for i in range(3)]
    assert [d.action for d in ds] == [cand.QUOTE] * 3, [(d.action, d.reason) for d in ds]
    gate = e.risk
    E3 = gate.exposure()
    print("\n$2 LOCK: three 65c quotes reserved, E=%.4f (3 x (0.65+%.4f)); cap=%.2f" % (E3, FEE65, gate.concurrent_cap()))
    assert E3 == pytest.approx(3 * (0.65 + FEE65), abs=1e-9) and E3 <= 2.0
    d4 = _basket(e, "lock", 3, [G(6), G(7)], P65)
    assert (d4.action, d4.reason) == (cand.ABSTAIN, "REJ_CONCURRENT_CAP")
    assert _rejects(j) == [(d4.rfq_id, "REJ_CONCURRENT_CAP")]
    print("$2 LOCK: 4th quote -> %s/%s (would be E=%.4f > 2.00)" % (d4.action, d4.reason, E3 + 0.65 + FEE65))
    # --- real flow: execute quote 1, settle, reconcile
    qid = f"q:{ds[0].rfq_id}"
    pos = e.on_execution(qid, "vex1", "no", 0.65, 1.0, FEE65, DAY0)
    assert gate.concurrent_cap() == 2.0
    tickers = [f"T-{G(0)}", f"T-{G(1)}"]
    out = st.reconstruct_and_settle(j, pos, {tickers[0]: True, tickers[1]: False}, tickers, DAY0)
    assert out == "no_win" and gate.concurrent_cap() == 2.0       # settled but NOT reconciled: still $2
    print("$2 LOCK: executed -> cap %.2f ; settled(not reconciled) -> cap %.2f" % (2.0, gate.concurrent_cap()))
    assert st.reconcile_position(j, pos, DAY0)
    assert gate.concurrent_cap() == 20.0
    print("$2 LOCK: settled AND reconciled -> cap %.2f" % gate.concurrent_cap())
    d5 = _basket(e, "lock", 4, [G(8), G(9)], P65)
    assert d5.action == cand.QUOTE                                 # the same basket the lock refused is now admitted
    assert gate.audit_caps() == []
    j.close()


def test_concurrent_20_dollar_cap_binds_after_unlock(tmp_path):
    """After the lock releases, E climbs to the $20 cap: 30 quotes at 65c = 19.98 (admitted), the 31st
    would make 20.646 > 20 -> REJ_CONCURRENT_CAP. Two ET dates (15 each) so the per-date execution cap
    (20) and per-component cap (10) are not what stops it."""
    e, j = _fresh(tmp_path)
    _settle_and_reconcile(j, *_unlock(e, j))
    n = 0
    for day in (0, 1):
        now = DAY0 + 86400.0 * day
        for k in range(15):
            d = _basket(e, "c20", n, [G(500 + 2 * n), G(501 + 2 * n)], P65, now=now)
            assert d.action == cand.QUOTE, (day, k, d.action, d.reason)
            n += 1
    E = e.risk.exposure()
    assert E == pytest.approx(30 * (0.65 + FEE65), abs=1e-9)
    d31 = _basket(e, "c20", n, [G(500 + 2 * n), G(501 + 2 * n)], P65, now=DAY0 + 86400.0)
    print("\n$20 CONCURRENT: 30 quotes reserved E=%.4f; 31st (would be %.4f) -> %s/%s" % (
        E, E + 0.65 + FEE65, d31.action, d31.reason))
    assert (d31.action, d31.reason) == (cand.ABSTAIN, "REJ_CONCURRENT_CAP")
    assert e.risk.audit_caps() == []
    j.close()


# ----------------------------------------------------------------------------- shared caps

def _drive_component_to_ten_primaries_at_90c(e, j, games, tag):
    for i in range(10):
        d = _basket(e, tag, i, games, P90)
        assert d.action == cand.QUOTE, (i, d.action, d.reason)


def test_shared_game_cap_binds_in_a_mixed_band_component_and_primary_only_cannot_reach_it(tmp_path):
    e, j = _fresh(tmp_path)
    _unlock_pos = _unlock(e, j)
    _settle_and_reconcile(j, *_unlock_pos)
    games = [G(20), G(21)]
    _drive_component_to_ten_primaries_at_90c(e, j, games, "sg")
    per = round(0.90 + FEE90, 4)
    expected = round(10 * per, 4)
    gm, pm, cm = e.risk.exposure_by()
    print("\nSHARED GAME: 10 primary quotes @90c, per-quote max loss %.4f, game exposure %.4f (cap 10.00)" % (per, gm[games[0]]))
    assert gm[games[0]] == pytest.approx(expected, abs=1e-9) and expected < 10.0
    # 11th primary on the component: candidate's own 10-per-component cap fires first, never a REJ_SHARED_*.
    d11 = _basket(e, "sg", 10, games, P90)
    assert (d11.action, d11.reason) == (cand.ABSTAIN, cand.R_COMPONENT_CAP)
    # secondary quote at 97c on the same games: 9.063 + 0.9721 = 10.0351 > 10.00
    ds = _basket(e, "sg-sec", 0, games, P97)
    print("SHARED GAME: secondary 97c quote on same component -> %s/%s (%.4f + 0.9721 = %.4f > 10.00)" % (
        ds.action, ds.reason, expected, expected + 0.9721))
    assert (ds.action, ds.reason) == (cand.ABSTAIN, "REJ_SHARED_GAME_CAP")
    assert (ds.rfq_id, "REJ_SHARED_GAME_CAP") in _rejects(j)
    assert e.risk.audit_caps() == []
    j.close()


def test_shared_component_cap_binds_alone_when_no_single_game_exceeds_it(tmp_path):
    e, j = _fresh(tmp_path)
    _settle_and_reconcile(j, *_unlock(e, j))
    A, B, C = G(30), G(31), G(32)
    d0 = _basket(e, "sc", 0, [A, B, C], [0.5, 0.5, 0.4])          # 3-leg basket establishes component {A,B,C}; joint 0.1 -> fair 0.90
    assert (d0.action, d0.band, d0.quote_price) == (cand.QUOTE, "primary", 0.90), d0
    pairs = [[A, B], [B, C], [A, C]]
    for i in range(9):
        d = _basket(e, "sc", i + 1, pairs[i % 3], P90)
        assert d.action == cand.QUOTE, (i, d.action, d.reason)
    gm, pm, cm = e.risk.exposure_by()
    comp = max(cm.values())
    print("\nSHARED COMPONENT: 10 primary quotes in one component, component exposure %.4f, games %s" % (
        comp, {k[-6:]: round(v, 4) for k, v in gm.items() if k in (A, B, C)}))
    assert comp == pytest.approx(10 * round(0.90 + FEE90, 4), abs=1e-9)
    assert max(gm[A], gm[B], gm[C]) < 10.0 - 0.9721              # no single game can absorb the next secondary quote's breach
    ds = _basket(e, "sc-sec", 0, [A, B], P97)
    print("SHARED COMPONENT: secondary 97c quote -> %s/%s" % (ds.action, ds.reason))
    assert (ds.action, ds.reason) == (cand.ABSTAIN, "REJ_SHARED_COMPONENT_CAP")
    j.close()


def test_shared_player_cap_binds(tmp_path):
    """MECHANISM replay: the same player_norm placed on a leg of every basket (real data would put a
    player in one game only; the cap code just sums per player)."""
    e, j = _fresh(tmp_path)
    _settle_and_reconcile(j, *_unlock(e, j))
    A, B, C = G(40), G(41), G(42)
    d0 = _basket(e, "sp", 0, [A, B, C], [0.5, 0.5, 0.4], players=["pl x", None, None])
    assert d0.action == cand.QUOTE
    pairs = [[A, B], [B, C], [A, C]]
    for i in range(9):
        g = pairs[i % 3]
        pl = ["pl x"] + [None] * (len(g) - 1)
        d = _basket(e, "sp", i + 1, g, P90, players=pl)
        assert d.action == cand.QUOTE, (i, d.action, d.reason)
    ds = _basket(e, "sp-sec", 0, [A, B], P97, players=["pl x", None])
    print("\nSHARED PLAYER: secondary 97c quote with 'pl x' -> %s/%s" % (ds.action, ds.reason))
    assert ds.action == cand.ABSTAIN and ds.reason in ("REJ_SHARED_PLAYER_CAP", "REJ_SHARED_COMPONENT_CAP")
    # isolate the player check at the gate itself (component/game caps not in play):
    ok, why, _ = e.risk.check(price=0.97, quantity=1.0, reserved_fee=FEE97, band="primary",
                              games=[G(99)], players=["pl x"], component_id=None)
    assert (ok, why) == (False, "REJ_SHARED_PLAYER_CAP")
    j.close()


# ----------------------------------------------------------------------------- $60 envelope

def _book_settled_loss(j, n, cashflow, reconcile_first, ts=DAY0):
    qid = f"envq-{n}"
    pos = j.record_execution(execution_id=f"envex-{n}", quote_id=qid, venue_execution_id=f"v{n}", side="no",
                             price=0.75, quantity=1.0, fee_actual=0.0132, ts=ts)
    j.settle_position(pos, "no_loss", cashflow, ts)
    if reconcile_first:
        j.mark_reconciled(pos, ts)


@pytest.mark.parametrize("settled_loss_total,expect_admit", [(59.30, True), (59.40, False)])
def test_envelope_60_arithmetic_at_the_boundary(tmp_path, settled_loss_total, expect_admit):
    """L + E + new max loss <= 60. New 65c quote max loss = 0.666. 59.30 + 0.666 = 59.966 (admit);
    59.40 + 0.666 = 60.066 (reject). L is booked as settled negative cashflows, one reconciled
    so the $2 lock is off and the envelope, not the lock, is what is tested."""
    e, j = _fresh(tmp_path)
    n = 0
    remaining = round(settled_loss_total, 4)
    while remaining > 0:
        c = min(0.76, remaining)
        _book_settled_loss(j, n, -round(c, 4), reconcile_first=(n == 0))
        remaining = round(remaining - c, 4)
        n += 1
    assert e.risk.settled_losses() == pytest.approx(settled_loss_total, abs=1e-9)
    d = _basket(e, "env", 0, [G(50), G(51)], P65)
    print("\nENVELOPE: L=%.2f (%d settled losses) + new max loss %.3f = %.3f -> %s/%s" % (
        settled_loss_total, n, 0.65 + FEE65, settled_loss_total + 0.65 + FEE65, d.action, d.reason))
    if expect_admit:
        assert d.action == cand.QUOTE
    else:
        assert (d.action, d.reason) == (cand.ABSTAIN, "REJ_CAMPAIGN_ENVELOPE")
    j.close()


# ----------------------------------------------------------------------------- secondary caps

def test_secondary_concurrent_4_dollars_binds_on_fifth_secondary_quote(tmp_path):
    e, j = _fresh(tmp_path)
    _settle_and_reconcile(j, *_unlock(e, j))
    # Enough primary responses that the 20% secondary SHARE rule is not what binds: 2 dates x 12 primaries.
    n = 0
    for day in (0, 1):
        now = DAY0 + 86400.0 * day
        for k in range(12):
            d = _basket(e, "p61", n, [G(100 + 2 * n), G(101 + 2 * n)], P61, now=now)
            assert d.action == cand.QUOTE, (day, k, d.action, d.reason)
            n += 1
    sec = []
    for i in range(5):
        now = DAY0
        sec.append(_basket(e, "s97", i, [G(300 + 2 * i), G(301 + 2 * i)], P97, now=now))
    print("\nSECONDARY $4: 24 primary 61c quotes reserved; secondary 97c results: %s" % [(d.action, d.reason) for d in sec])
    assert [d.action for d in sec[:4]] == [cand.QUOTE] * 4
    assert (sec[4].action, sec[4].reason) == (cand.ABSTAIN, "REJ_SECONDARY_CONCURRENT")
    assert e.risk.secondary_exposure() == pytest.approx(4 * round(0.97 + FEE97, 4), abs=1e-9)
    assert e.risk.audit_caps() == []
    j.close()


@pytest.mark.parametrize("sec_loss_total,expect_admit", [(9.00, True), (9.10, False)])
def test_secondary_sub_envelope_10_dollars_at_the_boundary(tmp_path, sec_loss_total, expect_admit):
    """Secondary L + E + new <= 10. New 97c quote max loss = 0.9721. 9.00 + 0.9721 = 9.9721 (admit);
    9.10 + 0.9721 = 10.0721 (reject). L_s is booked as settled negative cashflows on SECONDARY-band
    quotes; one position reconciled so the $2 lock is off."""
    e, j = _fresh(tmp_path)
    n, remaining = 0, round(sec_loss_total, 4)
    while remaining > 0:
        c = min(0.9, remaining)
        qid = f"secq-{n}"
        j.persist_intent(quote_id=qid, decision_id=f"dec:{qid}", rfq_id=f"rfq:{qid}", price=0.97, quantity=1.0,
                         reserved_fee=FEE97, reserved_exposure=round(0.97 + FEE97, 4), band="secondary",
                         component_id=None, event_date="2026-12-26", fair_at_submission=0.97, ts=DAY0)
        pos = j.record_execution(execution_id=f"secex-{n}", quote_id=qid, venue_execution_id=f"sv{n}", side="no",
                                 price=0.97, quantity=1.0, fee_actual=FEE97, ts=DAY0)
        j.set_quote_state(qid, "executed", DAY0)
        j.settle_position(pos, "no_loss", -round(c, 4), DAY0)
        if n == 0:
            j.mark_reconciled(pos, DAY0)
        remaining = round(remaining - c, 4)
        n += 1
    assert e.risk.secondary_losses() == pytest.approx(sec_loss_total, abs=1e-9)
    # check()-level: the engine's separate 20% secondary-share rule would bind first at this many
    # secondary responses, so the cap itself is exercised at the gate, on journal state built above.
    ok, why, ml = e.risk.check(price=0.97, quantity=1.0, reserved_fee=FEE97, band="secondary",
                               games=[G(450), G(451)], players=[], component_id=None)
    d = type("D", (), {"action": cand.QUOTE if ok else cand.ABSTAIN, "reason": why or "QUOTE"})
    print("\nSECONDARY SUB-ENVELOPE (RiskGate.check): L_s=%.2f + new %.4f = %.4f -> %s %s" % (
        sec_loss_total, ml, sec_loss_total + ml, d.action, d.reason))
    if expect_admit:
        assert d.action == cand.QUOTE
    else:
        assert (d.action, d.reason) == (cand.ABSTAIN, "REJ_SECONDARY_ENVELOPE")
    j.close()


# ----------------------------------------------------------------------------- atomicity

def test_concurrent_decisions_cannot_share_headroom(tmp_path):
    """8 threads race 8 distinct, individually admissible 65c baskets against the $2 start lock
    (room for exactly 3). 20 trials: exactly 3 quotes reserved every time, E <= 2.0."""
    results = []
    for trial in range(20):
        e, j = _fresh(tmp_path, f"race{trial}.sqlite")
        out = [None] * 8

        def work(i, e=e, out=out, trial=trial):
            out[i] = _basket(e, f"race{trial}", i, [G(60 + 2 * i), G(61 + 2 * i)], P65).action

        ts = [threading.Thread(target=work, args=(i,)) for i in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        reserved = len(j.quotes_in(("intent",)))
        results.append((reserved, round(e.risk.exposure(), 4), sorted(out).count(cand.QUOTE)))
        j.close()
    print("\nATOMICITY (reserved quotes, E, QUOTE returns) over 20 trials: %s" % sorted(set(results)))
    assert all(r[0] == 3 and r[1] <= 2.0 and r[2] == 3 for r in results), results
