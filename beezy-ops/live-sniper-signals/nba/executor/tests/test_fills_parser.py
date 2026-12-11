"""Fills/positions parser — including the regression test for the
Nov 29 babysitter flaw.

REGRESSION: babysit_value2.py read fl.get("count") and
fl.get("yes_price") from venue fills. The venue sends NEITHER field
(contracts are in count_fp, prices in yes_price_dollars /
no_price_dollars), so every fill parsed as 0 contracts and two exits
that had filled — ARI 92 @ 20c and SF 48 @ 59c — were logged
SELL_BLOCKED. The fixture payload reproduces the venue's shape (and
deliberately omits the babysitter's keys); the parser must recover
the true contracts/prices/fees from it, and must RAISE rather than
silently zero on a malformed fill.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fills

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "fixtures", "fills_payload.json")


def load_fixture():
    with open(FIXTURE) as f:
        return json.load(f)["fills"]


class TestBabysitterRegression(unittest.TestCase):
    def test_fixture_has_no_babysitter_keys(self):
        for raw in load_fixture():
            self.assertNotIn("count", raw)
            self.assertNotIn("yes_price", raw)

    def test_sell_fills_recovered(self):
        parsed = fills.parse_fills(load_fixture())
        s = fills.summarize_fills(parsed, action="sell", side="yes")
        self.assertEqual(s["contracts"], 48.0)          # SF exit size
        self.assertAlmostEqual(s["vwap"], 0.59, places=9)
        self.assertAlmostEqual(s["fees"], 0.8128, places=9)

    def test_buy_fill_recovered(self):
        parsed = fills.parse_fills(load_fixture())
        s = fills.summarize_fills(parsed, action="buy", side="yes")
        self.assertEqual(s["contracts"], 92.0)          # ARI entry size
        self.assertAlmostEqual(s["vwap"], 0.20, places=9)
        self.assertAlmostEqual(s["fees"], 1.0304, places=9)

    def test_babysitters_parser_would_have_zeroed(self):
        # demonstrate the original bug against the same payload
        for raw in load_fixture():
            self.assertEqual(float(raw.get("count") or 0), 0.0)
            self.assertEqual(float(raw.get("yes_price")
                                   or raw.get("price") or 0), 0.0)


class TestStrictness(unittest.TestCase):
    def test_missing_count_fp_raises(self):
        raw = dict(load_fixture()[0])
        del raw["count_fp"]
        with self.assertRaises(fills.FillParseError):
            fills.parse_fill(raw)

    def test_missing_price_raises(self):
        raw = dict(load_fixture()[0])
        del raw["yes_price_dollars"]
        with self.assertRaises(fills.FillParseError):
            fills.parse_fill(raw)

    def test_no_side_price(self):
        raw = dict(load_fixture()[0])
        raw["side"] = "no"
        f = fills.parse_fill(raw)
        self.assertAlmostEqual(f.price, 0.41, places=9)


class TestPositions(unittest.TestCase):
    def test_position_fp(self):
        pos = fills.parse_positions([
            {"ticker": "KXNBAGAME-X-TOR", "position_fp": "21.00"},
            {"ticker": "KXNBAGAME-X-DEN", "position_fp": "-5.00"},
            {"ticker": "KXNBAGAME-X-NOP", "position_fp": "0.00"}])
        self.assertEqual(pos["KXNBAGAME-X-TOR"], 21.0)
        self.assertEqual(pos["KXNBAGAME-X-DEN"], -5.0)
        self.assertEqual(pos["KXNBAGAME-X-NOP"], 0.0)

    def test_position_fallback_and_bad(self):
        self.assertEqual(
            fills.parse_positions([{"ticker": "T", "position": 3}])["T"],
            3.0)
        with self.assertRaises(fills.FillParseError):
            fills.parse_positions([{"ticker": "T",
                                    "position_fp": "abc"}])


if __name__ == "__main__":
    unittest.main()
