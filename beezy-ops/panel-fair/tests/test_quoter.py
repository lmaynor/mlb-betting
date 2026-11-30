#!/usr/bin/env python3
"""Tests for the Kalshi shadow quoter (paper): post/fill mechanics,
Q2 pulls (toxic, anti-steam, dark-feed), and the degradation path.

Run: ~/.build1-venv/bin/python tests/test_quoter.py
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "kalshi_shadow_quoter"))
import quoter as qmod  # noqa: E402

T0 = 1_796_100_000.0
START = T0 - 600.0                    # game already in-play
EV = "nba:2026-11-29-AAA-BBB"
LID = EV + "/moneyline/full/-/-"
TK = "KXNBAGAME-26NOV29AAABBB-AAA"
CODE = "AAABBB"

BASE_PROBS = {"kalshi": 0.60, "px": 0.61, "polymarket": 0.59,
              "pin": 0.605, "fd": 0.615, "dk": 0.595}


def price(book, side, prob, at, line=LID):
    return {"book": book, "side": side, "prob": prob, "fee": None,
            "since": int((at - 2.0) * 1000), "book_ts": None,
            "line": line}


def two_way(book, p_yes, at, over=0.05):
    return [price(book, "yes", p_yes, at),
            price(book, "no", 1.0 - p_yes + over, at)]


def snapshot_rec(at, probs=None):
    prices = []
    for book, p in (probs or BASE_PROBS).items():
        prices += two_way(book, p, at)
    line = {"id": LID, "event": EV, "type": "moneyline",
            "period": "full", "team": None, "player": None,
            "line": None, "prices": prices}
    return {"recv_t": at, "msg": {"type": "snapshot", "lines": [line],
                                  "prices": [], "removed": [],
                                  "removed_prices": []}}


def update_rec(at, probs):
    prices = []
    for book, p in probs.items():
        prices += two_way(book, p, at)
    return {"recv_t": at, "msg": {"type": "update", "lines": [],
                                  "prices": prices, "removed": [],
                                  "removed_prices": []}}


def empty_rec(at):
    return {"recv_t": at, "msg": {"type": "update", "lines": [],
                                  "prices": [], "removed": [],
                                  "removed_prices": []}}


class StubMapping:
    by_bb = {EV: {}}

    def entry(self, ev):
        return {"kalshi_event": "KXNBAGAME-26NOV29AAABBB",
                "our_code": CODE,
                "away": {"id": "AAA"}, "home": {"id": "BBB"}}

    def start_ts(self, ev):
        return START

    def resolve_with_note(self, meta, side):
        return TK, None

    def reload(self):
        pass


def make_quoter():
    events = []
    kalshi = qmod.KalshiBook()
    espn = qmod.EspnBank()
    espn.rows[CODE] = [(T0, {"kind": "scoreboard", "code": CODE,
                             "state": "post", "detail": "Final",
                             "period": 4, "clock": "0.0",
                             "as": "110", "hs": "100", "t": T0})]
    qt = qmod.ShadowQuoter(StubMapping(), kalshi, espn, events.append)
    return qt, kalshi, events


def kalshi_row(at, yb, ya):
    ob = {"yes_dollars": [[f"{yb / 100:.4f}", "1000.00"]],
          "no_dollars": [[f"{(100 - ya) / 100:.4f}", "1000.00"]]}
    return {"t": at, "tk": TK, "ob": ob}


def posts(events, rung=None, side=None):
    return [e for e in events if e["type"] == "post"
            and (rung is None or e["rung"] == rung)
            and (side is None or e["side"] == side)]


def pulls(events, reason=None):
    return [e for e in events if e["type"] == "pull"
            and (reason is None or e["reason"] == reason)]


class TestPostAndFill(unittest.TestCase):
    def setUp(self):
        self.qt, self.kalshi, self.events = make_quoter()
        self.kalshi.add_row(kalshi_row(T0 - 5, 55, 62))
        self.qt.on_record(snapshot_rec(T0))

    def test_posts_at_ladder_offsets(self):
        got = {(e["rung"], e["side"]): e["price_c"]
               for e in posts(self.events)}
        # fair ~= 58.2c: rung offsets 1/2/3c around it
        self.assertEqual(got[("rung_1c", "bid")], 57)
        self.assertEqual(got[("rung_1c", "ask")], 60)
        self.assertEqual(got[("rung_2c", "bid")], 56)
        self.assertEqual(got[("rung_3c", "ask")], 62)

    def test_trade_through_fills_and_touch_needs_two(self):
        # ask 56 trades through rung_1c bid 57 -> fill; rests at
        # rung_2c bid 56 -> touch only, no fill yet
        self.kalshi.add_row(kalshi_row(T0 + 10, 50, 56))
        self.qt._advance_snapshots(T0 + 10)
        fills = [e for e in self.events if e["type"] == "fill"]
        self.assertEqual([(f["rung"], f["side"]) for f in fills],
                         [("rung_1c", "bid")])
        # second consecutive touch at 56 fills rung_2c
        self.kalshi.add_row(kalshi_row(T0 + 20, 50, 56))
        self.qt._advance_snapshots(T0 + 20)
        fills = [e for e in self.events if e["type"] == "fill"]
        self.assertEqual(len(fills), 2)
        self.assertEqual(fills[1]["rung"], "rung_2c")

    def test_fill_grading(self):
        self.kalshi.add_row(kalshi_row(T0 + 10, 50, 56))
        self.qt._advance_snapshots(T0 + 10)
        self.kalshi.add_row(kalshi_row(T0 + 80, 60, 64))
        self.qt._advance_snapshots(T0 + 80)
        self.qt.grade_all()
        fill = self.qt.fills[0]
        self.assertEqual(fill["outcome_yes"], 1.0)       # AAA won
        self.assertAlmostEqual(fill["as60_c"], -5.0, places=2)
        self.assertAlmostEqual(fill["pnl_c"],
                               100 - 57 - qmod.maker_fee_c(57),
                               places=3)


class TestToxicPull(unittest.TestCase):
    def test_fair_crossing_pulls_bid(self):
        # A slow drift (1.2c steps, 4s apart) stays under every
        # anti-steam trigger (< 1.5c breadth, < 3.5c single tick)
        # but walks the fair through the resting bid: the toxic /
        # crossed cancel is what must fire.
        qt, _k, events = make_quoter()
        qt.on_record(snapshot_rec(T0))
        self.assertTrue(posts(events, "rung_1c", "bid"))
        probs = dict(BASE_PROBS)
        for step in range(1, 6):
            probs = {b: p - 0.012 for b, p in probs.items()}
            qt.on_record(update_rec(T0 + 4 * step, probs))
        got = pulls(events, "fair_crossed")
        self.assertTrue(any(p["side"] == "bid" for p in got), events)
        self.assertFalse(pulls(events, "anti_steam_single"))
        self.assertFalse(pulls(events, "anti_steam_breadth"))


class TestAntiSteam(unittest.TestCase):
    def test_single_book_tick_pulls_exposed_side(self):
        qt, _k, events = make_quoter()
        qt.on_record(snapshot_rec(T0))
        # px devigged prob drops ~6c in one tick: bid side exposed
        qt.on_record(update_rec(T0 + 5, {"px": 0.55}))
        got = pulls(events, "anti_steam_single")
        self.assertTrue(got)
        self.assertTrue(all(p["side"] == "bid" for p in got))
        # cooldown: an immediate benign record must not repost bids
        n_posts = len(posts(events, side="bid"))
        qt.on_record(update_rec(T0 + 7, {"dk": 0.60}))
        self.assertEqual(len(posts(events, side="bid")), n_posts)


class TestDarkFeed(unittest.TestCase):
    def test_dark_pull_and_rearm(self):
        qt, _k, events = make_quoter()
        qt.on_record(snapshot_rec(T0))
        self.assertTrue(posts(events))
        qt.tick(T0 + 6)                    # 6s silence, in-play
        self.assertTrue(pulls(events, "dark_feed"))
        self.assertTrue(any(e["type"] == "dark_pull" for e in events))
        qt.on_record(empty_rec(T0 + 20))   # feed resumes
        qt.on_record(empty_rec(T0 + 25))
        qt.on_record(empty_rec(T0 + 30))
        qt.tick(T0 + 31)                   # 11s of flow -> re-arm
        self.assertTrue(any(e["type"] == "rearm" for e in events))
        reposted = [e for e in posts(events) if e["t"] >= T0 + 31]
        self.assertTrue(reposted)          # quotes re-posted


class TestDegradation(unittest.TestCase):
    def test_two_books_widen_then_ttl_pull(self):
        qt, _k, events = make_quoter()
        qt.on_record(snapshot_rec(T0))
        self.assertTrue(posts(events))
        # refresh only px + polymarket; the rest age out (>60s)
        qt.on_record(update_rec(T0 + 65, {"px": 0.61,
                                          "polymarket": 0.59}))
        self.assertTrue(any(e["type"] == "widen" for e in events),
                        events)
        qt.on_record(empty_rec(T0 + 94))   # keep the feed alive
        qt.tick(T0 + 96)                   # past the 30s widen TTL
        self.assertTrue(pulls(events, "degrade_ttl_expired"), events)


if __name__ == "__main__":
    unittest.main(verbosity=2)
