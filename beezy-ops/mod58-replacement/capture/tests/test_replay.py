import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import replay as rp

T0 = 1_000_000.0
BB = "nba:2026-12-20-AWY-HOM"


def obs(source, at, away, home, seq, period=1):
    return {"kind": "observation", "source": source, "game_id": "g1",
            "received_at": at, "ingest_seq": seq,
            "normalized_state": {"period": period, "clock_seconds": 500.0,
                                 "away_score": away, "home_score": home,
                                 "possession": None, "ft_pending": None, "review": None}}


def event(at=T0, away=10, home=12, **kw):
    e = {"game_id": "g1", "bb_event": BB, "event_time": at, "bracket": None,
         "home_score": home, "away_score": away, "period": 1,
         "clock_seconds": 500.0, "play_id": "p1"}
    e.update(kw)
    return e


def quote(at, side, book="bookA", size=10.0, prob=0.5):
    return {"t": at, "ts": at, "bb_event": BB, "book": book, "market": "moneyline",
            "period": "full", "side": side, "prob": prob, "size": size, "book_ts": at}


def run(ledger, events, quotes):
    return rp.replay(ledger, events, quotes, model_latency=0.025)


def test_confirmation_requires_both_sources():
    # Fox matches, CBS never does -> no confirmation, no readiness.
    ledger = [obs("fox_event", T0 + 5, 10, 12, 1),
              obs("cbs_plays", T0 + 6, 8, 12, 2)]
    s = run(ledger, [event()], [])
    assert s["n_events"] == 1
    assert s["R_15"] == 0.0 and s["R_20"] == 0.0
    assert s["missing_cbs_count"] == 1 and s["missing_fox_count"] == 0
    assert s["events"][0]["confirmation_time"] is None


def test_confirmed_at_plus16_counts_for_r20_not_r15():
    ledger = [obs("fox_event", T0 + 10, 10, 12, 1),
              obs("cbs_scoreboard", T0 + 16, 10, 12, 2)]
    s = run(ledger, [event()], [])
    assert s["events"][0]["confirmation_time"] == T0 + 16
    assert s["R_20"] == 1.0
    assert s["R_15"] == 0.0


def test_confirmed_at_plus10_counts_for_both():
    ledger = [obs("fox_event", T0 + 9, 10, 12, 1),
              obs("cbs_plays", T0 + 10, 10, 12, 2)]
    s = run(ledger, [event()], [])
    assert s["R_15"] == 1.0 and s["R_20"] == 1.0


def test_contradictory_state_counts_as_error():
    # Fox shows a different resulting state after the event and never the true one.
    ledger = [obs("fox_event", T0 + 5, 10, 14, 1),
              obs("cbs_plays", T0 + 6, 10, 12, 2)]
    s = run(ledger, [event()], [])
    assert s["events"][0]["state_error"] is True
    assert s["events"][0]["state_error_sources"] == ["fox"]
    assert s["state_error_rate"] == 1.0


def test_agreeing_sources_have_no_state_error():
    ledger = [obs("fox_event", T0 + 5, 10, 12, 1),
              obs("cbs_plays", T0 + 6, 10, 12, 2)]
    s = run(ledger, [event()], [])
    assert s["state_error_rate"] == 0.0


def test_quotes_received_after_deadline_do_not_count():
    quotes = [quote(T0 + 25, "away"), quote(T0 + 25, "home")]
    s = run([], [event()], quotes)
    assert s["target_ask_availability_15"] == 0.0
    assert s["target_ask_availability_20"] == 0.0


def test_one_sided_quotes_do_not_count():
    quotes = [quote(T0 + 5, "away")]
    s = run([], [event()], quotes)
    assert s["target_ask_availability_15"] == 0.0
    assert s["target_ask_availability_20"] == 0.0


def test_two_sided_quotes_with_size_count_and_name_the_book():
    quotes = [quote(T0 + 5, "away"), quote(T0 + 6, "home")]
    s = run([], [event()], quotes)
    assert s["target_ask_availability_15"] == 1.0
    assert s["events"][0]["target_ask_book_15"] == "bookA"


def test_zero_size_side_does_not_count():
    quotes = [quote(T0 + 5, "away"), quote(T0 + 5, "home", size=0.0)]
    s = run([], [event()], quotes)
    assert s["target_ask_availability_20"] == 0.0


def test_bracketed_occurrence_reports_bounds():
    ledger = [obs("fox_event", T0 + 10, 10, 12, 1),
              obs("cbs_plays", T0 + 16, 10, 12, 2)]
    e = event(at=T0, bracket=[T0, T0 + 10])
    s = run(ledger, [e], [])
    # Against the early end confirmation lands at +16 -> ready only at 20
    # (lower bound). Against the late end (+10) it lands at +6 -> ready at 15.
    assert s["R_bounds"]["R_15"] == [0.0, 1.0]
    assert s["R_bounds"]["R_20"] == [1.0, 1.0]


def test_cli_end_to_end(tmp_path):
    ledger_p = tmp_path / "ledger.jsonl"
    ledger_p.write_text("\n".join(json.dumps(r) for r in
                        [obs("fox_event", T0 + 10, 10, 12, 1),
                         obs("cbs_plays", T0 + 12, 10, 12, 2)]) + "\n")
    espn_p = tmp_path / "espn.jsonl"
    espn_p.write_text(json.dumps({"game_id": "g1", "bb_event": BB,
                                  "wallclock": "2026-12-21T01:46:40+00:00",
                                  "awayScore": 10, "homeScore": 12, "period": 1,
                                  "clock": "8:20", "scoringPlay": True}) + "\n")
    # The wallclock here is far after the synthetic receipts, so this asserts
    # the CLI plumbing and state matching, not a realistic delay.
    quotes_p = tmp_path / "quotes.jsonl"
    quotes_p.write_text("")
    out_p = tmp_path / "summary.json"
    rc = rp.main(["--ledger", str(ledger_p), "--espn", str(espn_p),
                  "--quotes", str(quotes_p), "--out", str(out_p)])
    assert rc == 0
    s = json.loads(out_p.read_text())
    assert s["n_events"] == 1
    assert s["missing_fox_count"] == 0 and s["missing_cbs_count"] == 0
    assert s["events"][0]["confirmation_time"] == T0 + 12
