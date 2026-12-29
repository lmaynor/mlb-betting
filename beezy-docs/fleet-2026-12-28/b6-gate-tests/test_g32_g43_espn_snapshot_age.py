"""Gates 32 (S2) and 43 (frozen control): ESPN snapshot freshness.

Claim named by the gates: legs are built from a CURRENT ESPN snapshot.

Method: the REAL EspnGameStatePoller (shipped code, fake fetcher that serves a real-format
ESPN scoreboard payload) is polled successfully once, then fails for 2 hours of poll
cycles. The REAL S2Runner and the REAL control ParticipationRunner then decide a basket
whose legs are priced off that poller's snapshot. If the gate exists, the basket abstains.
Tests marked xfail(strict) assert the gate's NAMED claim; today they fail, which is the
finding. Run with `--runxfail` to see the raw assertion failures.
"""
import json
import os
import sqlite3
from datetime import datetime, timezone

import pytest

import candidate as cand
import test_runner as ctl                       # live control harness (read-only import)
import test_s2_espn_alias_snapshot as s2h       # live S2 harness (read-only import)
from conftest import PKG
from mlb.execution.kalshi.espn_tipoff import EspnGameStatePoller, TipoffGate
from s2_decide import S2_ABSTAIN, S2_QUOTE

NOW = s2h.NOW                    # 1798300000.0 = 2026-12-26T16:26:40Z
TIP = NOW + 3600.0


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _payload(tip):
    def ev(i, home, away):
        return {"id": i, "date": _iso(tip),
                "status": {"type": {"state": "pre", "name": "STATUS_SCHEDULED"}},
                "competitions": [{"competitors": [
                    {"homeAway": "home", "team": {"abbreviation": home}},
                    {"homeAway": "away", "team": {"abbreviation": away}}]}]}
    return {"events": [ev("1", "MIA", "CHI"), ev("2", "BOS", "POR")]}


def _stale_poller(age_s=7200.0, fail_cycles=480):
    """Real poller: one good poll `age_s` before NOW, then `fail_cycles` failed polls (15 s apart)."""
    state = {"fail": False}

    def fetcher(url):
        if state["fail"]:
            raise RuntimeError("espn down")
        return _payload(TIP)

    p = EspnGameStatePoller(fetcher=fetcher, leagues=("nba",), poll_interval_sec=15.0)
    first = p.poll_once(NOW - age_s)
    assert first.fetched_at == NOW - age_s
    state["fail"] = True
    for i in range(1, fail_cycles + 1):
        p.poll_once(NOW - age_s + 15.0 * i)
    snap = p.snapshot()
    assert snap is first                       # last good snapshot served forever
    return p, snap


def _s2_decide_with(snapshot_callable, tmp_path):
    j, t, eng, runner = s2h._setup(
        tmp_path,
        tape_games=(("L1", 0.70, "nba:2026-12-26-CHI-MIA"), ("L2", 0.50, "nba:2026-12-26-POR-BOS")),
        snap_games={},
    )
    runner._espn_state = snapshot_callable
    d = runner.on_rfq_created(
        s2h._rfq("r-stale", [("KXNBAGAME-26DEC26CHIMIA", "L1"), ("KXNBAGAME-26DEC26PORBOS", "L2")]),
        received_ts=NOW)
    return d, t, j, eng


def test_poller_serves_two_hour_old_snapshot_after_480_failed_polls():
    p, snap = _stale_poller()
    assert snap.age_sec(NOW) == 7200.0
    ok, why = TipoffGate().check(("nba:2026-12-26:CHI@MIA", "nba:2026-12-26:POR@BOS"), NOW, snap)
    # The fail-closed gate class that exists in the repo WOULD refuse this snapshot:
    assert (ok, why) == (False, "GATE_SNAPSHOT_STALE")
    print("\nTRACE poller: fetched_at=%.0f age_at_NOW=%.0fs TipoffGate(180s) -> %s" % (snap.fetched_at, snap.age_sec(NOW), why))


@pytest.mark.xfail(strict=True, reason="GATE 32 FAILS: S2 leg build has no ESPN snapshot age check; "
                                       "a 7200 s old snapshot still produces a quote")
def test_g32_s2_abstains_on_stale_espn_snapshot(tmp_path):
    p, snap = _stale_poller()
    d, t, j, eng = _s2_decide_with(p.snapshot, tmp_path)
    try:
        assert d.action == S2_ABSTAIN, f"S2 decided {d.action}/{d.reason} on a {snap.age_sec(NOW):.0f}s old snapshot"
    finally:
        eng.ledger.close(); j.close()


def test_g32_trace_s2_quotes_on_stale_snapshot(tmp_path):
    """Passing test that records the observed behaviour (so the xfail above is not vacuous)."""
    p, snap = _stale_poller()
    d, t, j, eng = _s2_decide_with(p.snapshot, tmp_path)
    try:
        assert d.action == S2_QUOTE
        assert [s[0] for s in t.sent] == ["r-stale"]
        print("\nTRACE S2: snapshot age %.0fs -> decision %s/%s, transport.sent=%s" % (
            snap.age_sec(NOW), d.action, d.reason, [s[0] for s in t.sent]))
    finally:
        eng.ledger.close(); j.close()


def _control_decide_with(snapshot_callable, tmp_path):
    runner, journal, transport = ctl._make_harness(tmp_path, armed=True, tape_ts=ctl.NOW, p1=0.50, p2=0.50)
    runner._espn_state = snapshot_callable
    rid = ctl._live_rfq_id("rfq-stale")
    d = runner.handle_event("rfq_created", ctl._rfq_msg(rid), received_ts=ctl.NOW)
    return d, transport, journal, rid


def _control_stale_poller():
    """Same poller shape on the control's clock (2026-12-23T23:00Z, tips at +30 min)."""
    state = {"fail": False}
    tip = ctl.TIP

    def fetcher(url):
        if state["fail"]:
            raise RuntimeError("espn down")
        return _payload(tip)

    p = EspnGameStatePoller(fetcher=fetcher, leagues=("nba",), poll_interval_sec=15.0)
    p.poll_once(ctl.NOW - 7200.0)
    state["fail"] = True
    for i in range(1, 481):
        p.poll_once(ctl.NOW - 7200.0 + 15.0 * i)
    return p


@pytest.mark.xfail(strict=True, reason="GATE 43 FAILS: control has no ESPN snapshot age check; "
                                       "a 7200 s old snapshot still produces a quote")
def test_g43_control_abstains_on_stale_espn_snapshot(tmp_path):
    p = _control_stale_poller()
    d, transport, journal, rid = _control_decide_with(p.snapshot, tmp_path)
    try:
        assert d is not None and d.action == cand.ABSTAIN, f"control decided {getattr(d, 'action', None)}"
    finally:
        journal.close()


def test_g43_trace_control_quotes_on_stale_snapshot(tmp_path):
    p = _control_stale_poller()
    snap = p.snapshot()
    d, transport, journal, rid = _control_decide_with(p.snapshot, tmp_path)
    try:
        assert d is not None and d.action == cand.QUOTE
        assert transport.sent == [(rid, "0.0000", "0.7500")]
        print("\nTRACE control: snapshot age %.0fs -> decision %s/%s, sent=%s" % (
            snap.age_sec(ctl.NOW), d.action, d.reason, transport.sent))
    finally:
        journal.close()


def test_no_runner_reads_snapshot_age_anywhere():
    """Gate map claim: no file in the package (control, S1, S2, CLV, health, funnel) reads
    fetched_at, .age_sec(), TipoffGate or snapshot_max_age outside tests (word-boundary match,
    so max_leg_input_age_sec, which is the TAPE leg age, is not a hit)."""
    import glob
    import re
    pat = re.compile(r"\bfetched_at\b|\.age_sec\(|\bTipoffGate\b|snapshot_max_age|max_snapshot_age_sec")
    hits = []
    for f in sorted(glob.glob(os.path.join(PKG, "*.py"))):
        for i, line in enumerate(open(f, encoding="utf-8"), 1):
            if pat.search(line):
                hits.append((os.path.basename(f), i, line.strip()[:90]))
    print("\nALL hits for fetched_at/age_sec/TipoffGate/snapshot_max_age in package (non-test):", hits)
    assert hits == []


def test_journal_does_not_record_snapshot_fetch_time(tmp_path):
    """Decisions cannot be audited afterwards for snapshot age: no fetch time is written."""
    p, snap = _stale_poller()
    d, t, j, eng = _s2_decide_with(p.snapshot, tmp_path)
    try:
        path = str(tmp_path / "journal.sqlite3")
        con = sqlite3.connect(path)
        blob = json.dumps({tbl: con.execute(f"select * from {tbl}").fetchall()
                           for tbl in ("decisions", "events")}, default=str)
        con.close()
        assert "fetched" not in blob and "snapshot_age" not in blob and str(int(snap.fetched_at)) not in blob
    finally:
        eng.ledger.close(); j.close()
