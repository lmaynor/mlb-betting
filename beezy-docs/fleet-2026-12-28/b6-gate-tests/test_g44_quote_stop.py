"""Gate 44: the frozen control's Jan 17, 2027 23:59 UTC quote stop.

PREMISE CHANGE (flagged in the report): the gate map (read at tip 2156057) found NO stop in the
control. The live branch has since moved to tip 7dad7311, whose two newest commits add a
`QuotesStopTransportGuard` in runner.py (Amendment 2026-12-27) and tests/test_control_quotes_stop.py.
This file tests the gate AS IT NOW STANDS.

Claim named by the gate: quoting stops at the preregistered instant. "Stops" is judged at the one
place money can move: the venue send. Evidence:
  1. boundary arithmetic and exact-instant behaviour of the guard;
  2. the full path (RFQ in -> real Engine -> guard -> raw transport) before, at and after the stop;
  3. static proof that the guard wraps the ONLY transport the Engine can send through, and that no
     other call site in the control can reach send_quote;
  4. residual behaviours that are NOT stops (service keeps running; final read not clamped).
"""
import ast
import glob
import json
import os
import sqlite3
from datetime import datetime, timezone

import pytest

import candidate as cand
import runner
from candidate import CandidateConfig, LegInput, RFQInput
from conftest import PKG
from engine import Engine
from journal import Journal, Q_ACKED, Q_SEND_UNCERTAIN, Q_SENT
from runner import QUOTES_STOP_TS, ControlQuotesStopped, QuotesStopTransportGuard

CFG = CandidateConfig()
STOP = datetime(2027, 1, 17, 23, 59, 0, tzinfo=timezone.utc).timestamp()


class Raw:
    def __init__(self):
        self.sent, self.deleted, self.confirmed = [], [], []
        self.last_429 = None

    def send_quote(self, rfq_id, yes_bid, no_bid):
        self.sent.append(rfq_id)
        return f"v-{rfq_id}", 20.0

    def delete_quote(self, vid):
        self.deleted.append(vid)

    def confirm_quote(self, vid, rid):
        self.confirmed.append((vid, rid))


def _live_rid(tag, i=0):
    while True:
        rid = f"{tag}-{i}"
        if cand.split_arm(rid, CFG) == "live":
            return rid
        i += 1


def _rfq(rid, now, g="X"):
    start = now + 30 * 60
    mk = lambda t, gk: LegInput(ticker=t, side="yes", sport="nba", game_key=gk, p_cons_yes=0.5,
                                source_ts=now - 0.5, game_start_ts=start, game_status="pregame")
    return RFQInput(rid, "MVE", (mk("T1", f"nba:g:{g}1"), mk("T2", f"nba:g:{g}2")), contracts=1.0)


def test_stop_constant_is_the_preregistered_instant():
    assert QUOTES_STOP_TS == STOP == 1800230340.0
    assert datetime.fromtimestamp(QUOTES_STOP_TS, timezone.utc).isoformat() == "2027-01-17T23:59:00+00:00"
    assert runner.QUOTES_STOP_UTC == "2027-01-17T23:59Z"
    print("\nSTOP: %.0f = %s" % (QUOTES_STOP_TS, datetime.fromtimestamp(QUOTES_STOP_TS, timezone.utc).isoformat()))


@pytest.mark.parametrize("dt,blocked", [(-86400, False), (-1.0, False), (-1e-6, False), (0.0, True), (1e-6, True), (1.0, True), (86400 * 30, True)])
def test_guard_boundary(dt, blocked):
    raw = Raw()
    now = [STOP + dt]
    g = QuotesStopTransportGuard(raw, clock=lambda: now[0])
    if blocked:
        with pytest.raises(ControlQuotesStopped):
            g.send_quote("r", "0.0000", "0.7500")
        assert raw.sent == []
    else:
        assert g.send_quote("r", "0.0000", "0.7500") == ("v-r", 20.0)
        assert raw.sent == ["r"]


def test_trace_full_path_before_at_after_stop(tmp_path):
    """One fresh journal per probe time (so the $2 start lock does not mask the stop), one shared
    raw venue transport behind the guard. Counts what reaches the raw transport."""
    raw = Raw()
    rows = []
    for n, (label, t) in enumerate((("T-600s", STOP - 600.0), ("T-1s", STOP - 1.0), ("T+0", STOP),
                                    ("T+1s", STOP + 1.0), ("T+1d", STOP + 86400.0))):
        clock = lambda t=t: t
        j = Journal(str(tmp_path / f"j{n}.sqlite"))
        e = Engine(j, cfg=CFG, transport=QuotesStopTransportGuard(raw, clock=clock), armed=True,
                   env={"MAK02_PARTICIPATION_ENABLED": "1"}, clock=clock)
        before = len(raw.sent)
        rid = _live_rid("fp%d" % n)
        d = e.process_rfq(_rfq(rid, t, g="L%d" % n), snapshot_ts=t, now=t)
        q = j.quote_for_rfq(rid)
        rows.append((label, d.action, d.reason, None if q is None else q["state"], len(raw.sent) - before, j.meta_get("sends_paused")))
        j.close()
    print("\nFULL PATH (probe, decision, reason, quote_state, sends_reaching_raw_transport, sends_paused):")
    for r in rows:
        print("  ", r)
    by = {r[0]: r for r in rows}
    assert by["T-600s"][4] == 1 and by["T-600s"][3] in (Q_SENT, Q_ACKED)
    assert by["T-1s"][4] == 1                      # one second before the stop still sends
    for lab in ("T+0", "T+1s", "T+1d"):
        assert by[lab][1] == cand.QUOTE            # the decision still forms
        assert by[lab][4] == 0                     # and NOTHING reaches the venue transport
        assert by[lab][3] == Q_SEND_UNCERTAIN      # reserved, fail closed
        assert by[lab][5]                          # sends paused


def _calls_named(tree, attr):
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == attr:
            out.append(n.lineno)
    return out


CONTROL_FILES = ("candidate.py", "engine.py", "risk.py", "journal.py", "settlement.py", "runner.py",
                 "kalshi_transport.py", "funnel.py", "fee_reconcile.py", "venue_reconcile.py", "admission.py",
                 "consensus_tape.py", "service_guard.py", "health_check.py", "final_read.py", "confirm_latency.py",
                 "ttl_watchdog.py", "watchdog_service_guard.py", "retention_migration.py")


def test_static_every_send_quote_call_in_control_files_is_behind_the_engine_transport():
    found = {}
    for name in CONTROL_FILES:
        p = os.path.join(PKG, name)
        if not os.path.exists(p):
            continue
        tree = ast.parse(open(p, encoding="utf-8").read())
        lines = _calls_named(tree, "send_quote")
        if lines:
            found[name] = lines
    print("\nCALL SITES of .send_quote( in control-side files: %s" % found)
    # engine.py: self.transport.send_quote ; runner.py: the guard's own delegation. Nothing else.
    assert set(found) == {"engine.py", "runner.py"}, found
    rt = ast.parse(open(os.path.join(PKG, "runner.py"), encoding="utf-8").read())
    guard_cls = [n for n in rt.body if isinstance(n, ast.ClassDef) and n.name == "QuotesStopTransportGuard"][0]
    guard_lines = set(range(guard_cls.lineno, guard_cls.end_lineno + 1))
    assert all(l in guard_lines for l in found["runner.py"]), "a send_quote call outside the guard class in runner.py"


def test_static_only_the_transport_module_posts_quotes():
    """Lower-level check: the venue POST that creates a quote exists in exactly one control-side file."""
    posts = []
    for f in sorted(glob.glob(os.path.join(PKG, "*.py"))):
        base = os.path.basename(f)
        if base.startswith(("s1_", "s2_")):
            continue
        for i, line in enumerate(open(f, encoding="utf-8"), 1):
            if '"POST"' in line and "/communications/quotes" in line:
                posts.append((base, i))
    print("\nVENUE POST /communications/quotes sites (control side): %s" % posts)
    assert {p[0] for p in posts} == {"kalshi_transport.py"}


def test_static_main_wires_the_guard_into_the_engine():
    rt = ast.parse(open(os.path.join(PKG, "runner.py"), encoding="utf-8").read())
    main = [n for n in rt.body if isinstance(n, ast.FunctionDef) and n.name == "main"][0]
    engines = [n for n in ast.walk(main) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "Engine"]
    assert len(engines) == 1
    kw = {k.arg: k.value for k in engines[0].keywords}
    assert isinstance(kw["transport"], ast.Call) and kw["transport"].func.id == "QuotesStopTransportGuard"
    # the raw transport handed to ParticipationRunner is read only for last_429 (no send path)
    src = open(os.path.join(PKG, "runner.py"), encoding="utf-8").read()
    uses = [l.strip() for l in src.splitlines() if "self.transport" in l]
    print("\nParticipationRunner uses of self.transport: %s" % uses)
    assert all("last_429" in l or "self.transport = transport" in l or "self.transport is not None" in l for l in uses)


def test_guard_does_not_block_cancels_or_confirms():
    raw = Raw()
    g = QuotesStopTransportGuard(raw, clock=lambda: STOP + 5.0)
    g.delete_quote("v1")
    g.confirm_quote("v1", "r1")
    assert raw.deleted == ["v1"] and raw.confirmed == [("v1", "r1")]


# ----------------------------------------------------------------------------- what is NOT stopped

def test_runner_keeps_deciding_after_stop_so_quote_stop_is_a_send_stop_not_a_service_stop(tmp_path):
    """Residual: after the stop the service still runs, decides, reserves exposure (SEND_UNCERTAIN) and
    journals QUOTE decisions. Only the venue send is blocked. The 5-minute guard cron therefore
    restarts a stopped service; this test shows the service-level behaviour is unchanged."""
    now = [STOP + 3600.0]
    raw = Raw()
    j = Journal(str(tmp_path / "j.sqlite"))
    e = Engine(j, cfg=CFG, transport=QuotesStopTransportGuard(raw, clock=lambda: now[0]), armed=True,
               env={"MAK02_PARTICIPATION_ENABLED": "1"}, clock=lambda: now[0])
    d = e.process_rfq(_rfq(_live_rid("post"), now[0], g="P"), snapshot_ts=now[0], now=now[0])
    assert d.action == cand.QUOTE            # decision still forms
    assert raw.sent == []                    # venue never sees it
    assert j.decision_for_rfq(d.rfq_id)["action"] == "QUOTE"
    assert j.meta_get("sends_paused")
    print("\nPOST-STOP: decision %s/%s journaled; raw sends=%d; quote state=%s; sends_paused=%s" % (
        d.action, d.reason, len(raw.sent), j.quote_for_rfq(d.rfq_id)["state"], j.meta_get("sends_paused")))
    j.close()


def test_service_guard_restarts_inactive_service_with_no_stop_awareness():
    src = open(os.path.join(PKG, "service_guard.py"), encoding="utf-8").read()
    assert "2027" not in src and "QUOTES_STOP" not in src and "stop_ts" not in src.lower()


def test_final_read_is_not_clamped_to_the_stop(tmp_path):
    """build_final_read() counts quote rows timestamped after the stop and does not flag them."""
    import final_read as fr
    p = str(tmp_path / "j.sqlite")
    j = Journal(p)
    for i, ts in enumerate((STOP - 3600.0, STOP + 3600.0)):
        qid = f"q{i}"
        dec = cand.Decision(cand.QUOTE, "QUOTE", f"r{i}", band="primary", arm="live", fair_no=0.7,
                            quote_price=0.7, resolved_quantity=1.0, component_games=("g",), component_id="c", event_date="2027-01-17")
        j.record_decision(dec, [], ts)
        j.persist_intent(quote_id=qid, decision_id=f"dec:r{i}", rfq_id=f"r{i}", price=0.7, quantity=1.0, reserved_fee=0.0147,
                         reserved_exposure=0.7147, band="primary", component_id="c", event_date="2027-01-17",
                         fair_at_submission=0.7, ts=ts)
        j.mark_sent(qid, f"v{i}", ts)
    j.close()
    out = fr.build_final_read(journal_path=p, as_of=STOP + 3 * 86400.0)
    fun = out["report"]["funnel"]
    stages = {x["stage"]: x for x in (fun["stages"] if isinstance(fun, dict) else fun)}
    sent = stages["quotes_sent"]["count"]
    print("\nFINAL READ over a journal with 1 pre-stop and 1 post-stop sent quote: quotes_sent=%s; as_of=%.0f (stop+3d)" % (sent, out["report"]["as_of_ts"]))
    assert sent == 2
    assert "post_stop" not in json.dumps(out["report"]).lower() and "after the stop" not in out["markdown"].lower()
