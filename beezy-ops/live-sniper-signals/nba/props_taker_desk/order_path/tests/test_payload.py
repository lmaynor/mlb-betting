"""Order construction from REAL desk FIRE rows: the Nov 28, 2026
replay decisions on disk (tests/fixtures/fire_rows_2026-11-28.json,
extracted verbatim from replay/replay_decisions_2026-11-28.jsonl),
plus the live replay file itself, plus a fabricated NO-side row.

Conventions under test (client.py create_order): orders speak YES
terms — buy YES is book_side "bid" at the YES price; buy NO is
book_side "ask" (sell YES) at 1 - (NO price). The dry run must
produce the fully-formed payload against a RecordingClient with
zero network capability."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import orders
import prop_executor
from config import PropExecConfig

FIXTURE = os.path.join(HERE, "fixtures", "fire_rows_2026-11-28.json")
REPLAY = os.path.join(PKG, "..", "replay",
                      "replay_decisions_2026-11-28.jsonl")


def fixture_rows():
    with open(FIXTURE) as f:
        return json.load(f)


def randle(rows):
    return next(r for r in rows if "JRANDLE" in r["ticker"])


class TestYesConstruction(unittest.TestCase):
    def setUp(self):
        self.intent = orders.intent_from_fire(randle(fixture_rows()))

    def test_intent_fields(self):
        i = self.intent
        self.assertEqual(i.ticker,
                         "KXNBAREB-26NOV28BKNCHA-BKNJRANDLE30-6")
        self.assertEqual(i.side, "yes")
        self.assertEqual(i.book_side, "bid")
        self.assertAlmostEqual(i.limit_price, 0.54)
        self.assertAlmostEqual(i.venue_price, 0.54)
        self.assertEqual(i.contracts, 18)
        self.assertAlmostEqual(i.stake_usd, 9.72)

    def test_create_kwargs(self):
        kw = orders.build_create_kwargs(self.intent)
        self.assertEqual(kw["ticker"], self.intent.ticker)
        self.assertEqual(kw["book_side"], "bid")
        self.assertEqual(kw["count"], 18.0)
        self.assertAlmostEqual(kw["price"], 0.54)
        self.assertEqual(kw["time_in_force"], "good_till_canceled")

    def test_wire_body_fixed_point(self):
        body = orders.wire_body_preview(self.intent)
        self.assertEqual(body["count"], "18.00")
        self.assertEqual(body["price"], "0.5400")
        self.assertEqual(body["side"], "bid")
        self.assertEqual(body["self_trade_prevention_type"],
                         "taker_at_cross")
        self.assertNotIn("exchange_index", body)

    def test_coid_deterministic(self):
        again = orders.intent_from_fire(randle(fixture_rows()))
        self.assertEqual(self.intent.client_order_id,
                         again.client_order_id)
        self.assertTrue(self.intent.client_order_id.startswith("kxreb-"))


class TestNoConstruction(unittest.TestCase):
    def test_buy_no_is_ask_at_complement(self):
        row = dict(randle(fixture_rows()))
        row["side"] = "no"
        row["ask_side"] = 0.46
        i = orders.intent_from_fire(row)
        self.assertEqual(i.book_side, "ask")          # sell YES ==
        self.assertAlmostEqual(i.venue_price, 0.54)   # buy NO @ 0.46
        self.assertAlmostEqual(i.limit_price, 0.46)
        self.assertAlmostEqual(i.stake_usd, 18 * 0.46)


class TestValidation(unittest.TestCase):
    def test_non_fire_refused(self):
        row = dict(randle(fixture_rows()))
        row["reason"] = "PASS_NO_EDGE"
        with self.assertRaises(orders.DecisionError):
            orders.intent_from_fire(row)

    def test_wrong_series_refused(self):
        row = dict(randle(fixture_rows()))
        row["ticker"] = "KXNBAPTS-26NOV28BKNCHA-X-6"
        with self.assertRaises(orders.DecisionError):
            orders.intent_from_fire(row)

    def test_zero_size_refused(self):
        row = dict(randle(fixture_rows()))
        row["size_contracts"] = 0
        with self.assertRaises(orders.DecisionError):
            orders.intent_from_fire(row)

    def test_bad_price_refused(self):
        row = dict(randle(fixture_rows()))
        row["ask_side"] = 1.0
        with self.assertRaises(orders.DecisionError):
            orders.intent_from_fire(row)


class TestRealReplayFile(unittest.TestCase):
    def test_all_replay_fires_parse(self):
        with open(REPLAY) as f:
            rows = [json.loads(ln) for ln in f if ln.strip()]
        fires = [r for r in rows if r.get("reason") == "FIRE"]
        self.assertEqual(len(fires), 10)
        for r in fires:
            i = orders.intent_from_fire(r)     # must not raise
            self.assertTrue(i.ticker.startswith("KXNBAREB-"))


class TestDryRun(unittest.TestCase):
    def test_dry_run_payloads_and_cap_verdicts(self):
        tmp = tempfile.mkdtemp()
        dec = os.path.join(tmp, "decisions.jsonl")
        with open(dec, "w") as f:
            for r in fixture_rows():
                f.write(json.dumps(r) + "\n")
        out = os.path.join(tmp, "dry.jsonl")
        rc = prop_executor.run_dry(dec, PropExecConfig(), out_path=out)
        self.assertEqual(rc, 0)
        recs = [json.loads(ln) for ln in open(out)]
        self.assertEqual(len(recs), 10)
        verdicts = [r["verdict"] for r in recs]
        # cap math over the real slate, in file order: Randle 9.72 OK,
        # O'Neale 10.00 OK, Porter 9.28 OK, five rows over the $10
        # per-market cap, James 8.00 OK (slate stake 37.00), Brown
        # over the per-market cap.
        self.assertEqual(verdicts.count("WOULD_SUBMIT"), 4)
        self.assertEqual(verdicts.count("REFUSED"), 6)
        for r in recs:
            if r["verdict"] == "REFUSED":
                self.assertEqual(r["reason"], "CAP_PER_MARKET_USD")
        first = recs[0]
        self.assertEqual(first["ack_order_id"], "DRY-RUN-NO-ORDER")
        self.assertEqual(first["wire_body"]["price"], "0.5400")
        self.assertEqual(first["create_order_kwargs"]["book_side"],
                         "bid")


if __name__ == "__main__":
    unittest.main()
