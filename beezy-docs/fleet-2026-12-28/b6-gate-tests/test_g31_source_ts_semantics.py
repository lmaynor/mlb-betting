"""Gate 31: what `source_ts` means, and therefore what every staleness gate measures.

Chain traced end to end with REAL code at every link:
  1. the reference witness (shipped code) emits tape rows from a BestBook stream: `t` is the
     raw record's receive time `recv_t`; `quote_ts` carries the book's own `since`;
  2. the live reader (consensus_tape.TapeConsensus) turns rows into a leg with `source_ts`;
  3. the frozen control's 2.0 s freshness check (candidate.decide) and S2's 600 s book
     qualification (S2Runner._qualify_constituents) judge that `source_ts`.

Scenario (all numbers are inputs below, nothing is measured from the VM):
  A quote whose book timestamp (`since`) is 3 hours older than T0 is printed at T0, the
  witness resyncs 3 hours later, and the same quote is re-emitted. At the check, the book's
  own stamp is about 6 hours old. Question: does the gate see 6 hours, or 1 second?
"""
import glob
import json
import os

import pytest

import _witness_harness as wh
import candidate as cand
import consensus_tape as ct
from conftest import PKG

T0 = 1798300000.0                   # epoch seconds, 2026-12-26 ~16:26Z (an input, not measured)
SINCE_MS = int((T0 - 3 * 3600) * 1000)   # the book last moved 3 hours before T0
BOOKS = ("dk", "fd", "mgm")


def _snapshot_rec(recv_t, seq, with_line=True):
    prices = []
    for b in BOOKS:
        prices.append(wh.price(b, "yes", 0.55, SINCE_MS))
        prices.append(wh.price(b, "no", 0.47, SINCE_MS))
    msg = {"type": "snapshot", "seq": seq, "live": True, "prices": prices}
    if with_line:
        msg["lines"] = [wh.line_def()]
    return {"recv_t": recv_t, "recv_utc": "x", "msg": msg}


def _write(tmp_path, rows):
    p = tmp_path / "tape.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return str(p)


def _legs(now, lag=1.0):
    return [
        cand.LegInput(ticker=wh.TOTAL_TK, side="yes", sport="nba", game_key="nba:2026-12-26:DET@CHI",
                      p_cons_yes=0.5, source_ts=now, game_start_ts=now + 1800.0),
        cand.LegInput(ticker="OTHER", side="yes", sport="nba", game_key="nba:2026-12-26:AAA@BBB",
                      p_cons_yes=0.5, source_ts=now, game_start_ts=now + 1800.0),
    ]


def test_witness_stamps_t_as_receive_time_and_quote_ts_as_since_on_reprint(tmp_path):
    w = wh.make_witness()
    wh.feed(w, _snapshot_rec(T0, 1))                                  # first print
    wh.feed(w, {"recv_t": T0 + 10800.0, "recv_utc": "x", "msg": {"type": "resync", "seq": 2}})
    wh.feed(w, _snapshot_rec(T0 + 10801.0, 3))                        # reprint, same `since`
    r = wh.rows(w)
    first = [x for x in r if x["t"] == T0 and not x.get("removed")]
    removals = [x for x in r if x.get("removed")]
    reprint = [x for x in r if x["t"] == T0 + 10801.0 and not x.get("removed")]
    assert len(first) == 6 and len(removals) == 6 and len(reprint) == 6
    for x in first + reprint:
        assert x["quote_ts"] == SINCE_MS and x["quote_ts_src"] == "since"
        assert x["ingest_ts"] == x["t"]            # ingest_ts is the same number as t
        assert x["tk"] == wh.TOTAL_TK
    # The whole point: on the reprint, t jumped 3 hours but quote_ts did not.
    assert reprint[0]["t"] - first[0]["t"] == 10801.0
    assert reprint[0]["quote_ts"] == first[0]["quote_ts"]
    print("\nTRACE witness rows (t, quote_ts/1000, removed):")
    for x in (first[0], removals[0], reprint[0]):
        print("  t=%.1f quote_ts_s=%.1f src=%s removed=%s book=%s side=%s" % (
            x["t"], x["quote_ts"] / 1000.0, x["quote_ts_src"], x.get("removed", False), x["book"], x["side"]))


def test_reprinted_old_quote_passes_control_2s_and_s2_600s_gates(tmp_path):
    w = wh.make_witness()
    wh.feed(w, _snapshot_rec(T0, 1))
    wh.feed(w, {"recv_t": T0 + 10800.0, "recv_utc": "x", "msg": {"type": "resync", "seq": 2}})
    wh.feed(w, _snapshot_rec(T0 + 10801.0, 3))
    tape = ct.TapeConsensus(_write(tmp_path, wh.rows(w)))
    p_yes, source_ts, bb_event = tape.leg(wh.TOTAL_TK)
    assert source_ts == T0 + 10801.0          # the reader took t, not quote_ts
    now = T0 + 10802.0
    book_age_s = now - SINCE_MS / 1000.0
    assert book_age_s > 10800                  # the books' own stamp is >3h old
    # frozen control: identical decide() freshness rule on the leg the reader produced
    legs = _legs(now)
    legs[0] = cand.LegInput(**{**legs[0].__dict__, "source_ts": source_ts})
    legs[1] = cand.LegInput(**{**legs[1].__dict__, "source_ts": now - 0.5})
    rfq = cand.RFQInput("r1", "M", tuple(legs), contracts=1.0)
    d = cand.decide(rfq, now, cand.CandidateConfig(), cand.ComponentIndex(), cand.DeliveryState())
    assert d.reason != cand.R_FRESHNESS, d
    print("\nTRACE control: source_ts=%.1f now=%.1f gate_age=%.1fs book_age(since)=%.0fs decision=%s/%s" % (
        source_ts, now, now - source_ts, book_age_s, d.action, d.reason))
    # S2: per-book qualification at 600 s uses the same t
    cons = tape.leg_constituents(wh.TOTAL_TK)
    ages = sorted({round(now - float(b["ts_a"]), 1) for b in cons["books"]} |
                  {round(now - float(b["ts_b"]), 1) for b in cons["books"]})
    assert ages == [1.0]
    assert all(0.0 <= now - float(b["ts_a"]) <= 600.0 for b in cons["books"])
    print("TRACE S2: per-book gate ages (s) = %s vs bound 600; book_age(since)=%.0fs" % (ages, book_age_s))


def test_quiet_but_standing_quote_looks_old_and_fails_closed(tmp_path):
    w = wh.make_witness()
    wh.feed(w, _snapshot_rec(T0, 1))                   # printed once, never changes again
    tape = ct.TapeConsensus(_write(tmp_path, wh.rows(w)))
    _, source_ts, _ = tape.leg(wh.TOTAL_TK)
    assert source_ts == T0
    now = T0 + 1500.0                                   # 25 minutes later, quote still standing
    assert now - source_ts > 600.0 and now - source_ts > 2.0
    print("\nTRACE quiet: gate_age=%.0fs (control bound 2s, S2 bound 600s): both would abstain STALE" % (now - source_ts))


def test_reader_ignores_quote_ts_book_ts_ingest_ts_everywhere():
    """No non-test file of the live package reads these book-side fields (gate map claim)."""
    names = ("quote_ts", "book_ts", "ingest_ts")
    hits = []
    for f in glob.glob(os.path.join(PKG, "*.py")):
        for i, line in enumerate(open(f, encoding="utf-8"), 1):
            if any(n in line for n in names):
                hits.append((os.path.basename(f), i, line.strip()[:100]))
    # docstring/comment mentions are allowed; code reads are not. Show every hit.
    code_hits = [h for h in hits if not h[2].lstrip().startswith(('#', '"', "'", '*', '-'))]
    print("\nALL mentions of quote_ts/book_ts/ingest_ts in live package (non-test):", len(hits))
    for h in hits:
        print("  ", h)
    assert not any(('.get("quote_ts")' in h[2] or '["quote_ts"]' in h[2] or '.get("book_ts")' in h[2]
                    or '.get("ingest_ts")' in h[2]) for h in hits)


def test_comment_claims_source_ts_is_the_actual_source_timestamp():
    """Documentation-vs-behaviour check: the module docstring calls t 'the actual source timestamp'.
    The traced chain above shows it is the witness RECEIVE time. Recorded here as an assertion on
    the text so a future docstring fix flips this test (it is a finding, not a pass)."""
    src = " ".join(open(ct.__file__, encoding="utf-8").read().split())
    assert "the most recent time any contributing price for this leg entered the tape" in src
    assert "This is the actual source timestamp" in src
