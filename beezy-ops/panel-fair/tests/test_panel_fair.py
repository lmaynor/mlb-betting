#!/usr/bin/env python3
"""Tests for panel_fair (RUL-20261129 provisional v1 maker fair).

Run: ~/.build1-venv/bin/python -m pytest tests/test_panel_fair.py
 or: ~/.build1-venv/bin/python tests/test_panel_fair.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                ".."))
import panel_fair as pf  # noqa: E402

NOW = 1_796_100_000.0          # fixed clock for every synthetic panel


def price(book, side, prob, age_s=5.0, recv_t=NOW):
    return {"book": book, "side": side, "prob": prob, "fee": None,
            "since": int((NOW - age_s) * 1000), "book_ts": None,
            "recv_t": recv_t}


def line_obj(lid, event, prices, mtype="moneyline", line_val=None):
    return {"id": lid, "event": event, "type": mtype, "period": "full",
            "team": None, "player": None, "line": line_val,
            "prices": prices}


def two_way(book, p_yes, over=0.05, age_s=5.0):
    """A book quoting both sides with the given overround, split so
    the raw implied probs are p_yes and (1 - p_yes + over)."""
    return [price(book, "yes", p_yes, age_s),
            price(book, "no", 1.0 - p_yes + over, age_s)]


LID = "nba:2026-11-30-WAS-CHA/moneyline/full/-/-"
EV = "nba:2026-11-30-WAS-CHA"


def make_service(extra_books=(), drop=(), ages=None, probs=None):
    """Panel: kalshi 0.60, px 0.61, polymarket 0.59, pin 0.605,
    fd 0.615, dk 0.595 (raw implied YES), 5% overround each."""
    ages = ages or {}
    probs = probs or {}
    base = {"kalshi": 0.60, "px": 0.61, "polymarket": 0.59,
            "pin": 0.605, "fd": 0.615, "dk": 0.595}
    prices = []
    for book, p in base.items():
        if book in drop:
            continue
        prices += two_way(book, probs.get(book, p),
                          age_s=ages.get(book, 5.0))
    for book, p in extra_books:
        prices += two_way(book, p)
    svc = pf.FairService()
    svc.state.set_line_state(line_obj(LID, EV, prices), NOW)
    svc.state.last_msg_t = NOW
    return svc


class TestPowerDevig(unittest.TestCase):
    def test_symmetric_book(self):
        p_yes, p_no, k = pf.power_devig(0.525, 0.525)
        self.assertAlmostEqual(p_yes, 0.5, places=9)
        self.assertAlmostEqual(p_yes + p_no, 1.0, places=12)

    def test_sums_to_one(self):
        for qy, qn in ((0.26, 0.79), (0.90, 0.14), (0.50, 0.55),
                       (0.05, 0.99), (0.33, 0.72)):
            p_yes, p_no, k = pf.power_devig(qy, qn)
            self.assertAlmostEqual(p_yes + p_no, 1.0, places=9)
            self.assertGreater(k, 0.0)

    def test_fair_book_k1(self):
        self.assertEqual(pf.power_devig(0.6, 0.4), (0.6, 0.4, 1.0))

    def test_unusable(self):
        self.assertIsNone(pf.power_devig(0.0, 1.05))
        self.assertIsNone(pf.power_devig(1.0, 0.05))
        self.assertIsNone(pf.power_devig(None, 0.5))

    def test_multiplicative_divergence_in_ruled_band(self):
        """The ruling: multiplicative devig overprices 20-30c dogs
        by 1.5-3.0c vs power. Demonstrated at a 26c dog / 5%
        overround: multiplicative 24.76c, power ~22.7c."""
        qy, qn = 0.26, 0.79
        m_yes, _ = pf.multiplicative_devig(qy, qn)
        p_yes, _, _ = pf.power_devig(qy, qn)
        diff_c = (m_yes - p_yes) * 100.0
        self.assertGreaterEqual(diff_c, 1.5)
        self.assertLessEqual(diff_c, 3.0)
        # and near the middle of the book the two methods agree
        # closely (the prohibition zone boundary the ruling draws):
        m2, _ = pf.multiplicative_devig(0.52, 0.53)
        p2, _, _ = pf.power_devig(0.52, 0.53)
        self.assertLess(abs(m2 - p2) * 100.0, 0.35)


class TestTiers(unittest.TestCase):
    def test_every_api_book_has_a_tier_assignment(self):
        # The 27 codes from BestBook /v1/books (2026-11-30).
        api_codes = {"dk", "dkp", "fd", "mgm", "pin", "hr", "brs",
                     "bally", "parx", "ub", "rebet", "stake", "b105",
                     "bov", "fan", "tsb", "bwy", "onyx", "bol",
                     "fliff", "pb", "s888", "kalshi", "polymarket",
                     "novig", "novigp", "px"}
        self.assertEqual(set(pf.BOOK_NAMES), api_codes)
        for code in api_codes:
            self.assertIn(pf.tier_of(code), (0, 1, 2))

    def test_named_assignments(self):
        for code in ("kalshi", "px", "polymarket", "pin"):
            self.assertEqual(pf.tier_of(code), 1, code)
            self.assertEqual(pf.tier_weight(code), 2.0, code)
        for code in ("fd", "dk"):
            self.assertEqual(pf.tier_of(code), 2, code)
            self.assertEqual(pf.tier_weight(code), 1.0, code)
        # Named Tier 3 in the ruling + everything unlisted:
        for code in ("mgm", "brs", "hr", "novig", "novigp", "dkp",
                     "fan", "b105", "onyx", "fliff"):
            self.assertEqual(pf.tier_of(code), 0, code)

    def test_unknown_code_excluded(self):
        self.assertEqual(pf.tier_of("circa"), 0)     # not on the feed
        self.assertEqual(pf.tier_of("bookmaker"), 0)
        self.assertEqual(pf.tier_of("totally_made_up"), 0)
        self.assertEqual(pf.tier_weight("totally_made_up"), 0.0)


class TestSelfExclusion(unittest.TestCase):
    def test_venue_rows_never_in_own_fair(self):
        svc = make_service()
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertTrue(f["valid"], f)
        used = {b["book"] for b in f["books_used"]}
        self.assertNotIn("kalshi", used)
        self.assertEqual(used, {"px", "polymarket", "pin", "fd", "dk"})

    def test_own_rows_cannot_move_own_fair(self):
        svc = make_service()
        before = svc.fair("kalshi", EV, LID, as_of=NOW)["prob"]
        # Kalshi's own price goes wild: fair for kalshi must not move.
        wild = make_service(probs={"kalshi": 0.97})
        after = wild.fair("kalshi", EV, LID, as_of=NOW)["prob"]
        self.assertEqual(before, after)
        # Removing kalshi's rows entirely: same fair again.
        dropped = make_service(drop=("kalshi",))
        self.assertEqual(before,
                         dropped.fair("kalshi", EV, LID, as_of=NOW)["prob"])
        # But kalshi IS an input to other venues' fairs: novig's fair
        # uses kalshi (Tier 1) and moves when kalshi's rows vanish.
        self.assertNotEqual(
            svc.fair("novig", EV, LID, as_of=NOW)["prob"],
            dropped.fair("novig", EV, LID, as_of=NOW)["prob"])
        # And novig's own rows are excluded from novig's fair:
        self.assertNotIn("novig", {b["book"] for b in
                                   svc.fair("novig", EV, LID,
                                            as_of=NOW)["books_used"]})


class TestValidityGates(unittest.TestCase):
    def test_abandoned_panel_invalid(self):
        svc = make_service(ages={"px": 2000.0, "polymarket": 2000.0,
                                 "pin": 2000.0, "fd": 2000.0, "dk": 2000.0})
        f = svc.fair("kalshi", EV, LID, as_of=NOW)   # pregame far window: 1800s
        self.assertFalse(f["valid"])
        self.assertEqual(f["reason"], "insufficient_fresh_books")
        self.assertEqual(f["n_fresh_books"], 0)

    def test_pregame_window_admits_12min_ticks(self):
        svc = make_service(ages={"px": 720.0, "polymarket": 720.0,
                                 "pin": 720.0, "fd": 720.0, "dk": 720.0})
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertTrue(f["valid"], f)

    def test_near_start_window_tightens(self):
        svc = make_service(ages={"px": 1500.0, "polymarket": 1500.0,
                                 "pin": 1500.0, "fd": 1500.0, "dk": 1500.0})
        f_far = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertTrue(f_far["valid"], f_far)
        svc.set_start(EV, NOW + 1800)   # inside T-60m: window tightens to 1200s
        f_near = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertFalse(f_near["valid"])
        self.assertEqual(f_near["n_fresh_books"], 0)

    def test_book_aged_by_fresher_side(self):
        base = {"px": 0.61, "polymarket": 0.59,
                "pin": 0.605, "fd": 0.615, "dk": 0.595}
        prices = []
        for book, p in base.items():
            prices.append(price(book, "yes", p, age_s=60.0))
            prices.append(price(book, "no", 1.0 - p + 0.05, age_s=5000.0))
        svc = pf.FairService()
        svc.state.set_line_state(line_obj(LID, EV, prices), NOW)
        svc.state.last_msg_t = NOW
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertTrue(f["valid"], f)
        books = svc.devigged_books(LID, "kalshi", NOW, "pregame")
        self.assertEqual(books["px"]["age_s"], 60.0)
        stale = make_service(ages={"px": 5000.0, "polymarket": 5000.0,
                                   "pin": 5000.0, "fd": 5000.0, "dk": 5000.0})
        f_stale = stale.fair("kalshi", EV, LID, as_of=NOW)
        self.assertFalse(f_stale["valid"])
        self.assertEqual(f_stale["reason"], "insufficient_fresh_books")

    def test_abandoned_tick_dropped_from_median(self):
        svc = make_service(ages={"pin": 3000.0}, probs={"pin": 0.90})
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertTrue(f["valid"], f)
        used = {b["book"] for b in f["books_used"]}
        self.assertNotIn("pin", used)

    def test_feed_stale_gate(self):
        svc = make_service()
        f = svc.fair("kalshi", EV, LID, as_of=NOW + 200)
        self.assertFalse(f["valid"])
        self.assertEqual(f["reason"], "feed_stale")
        self.assertGreaterEqual(f["missed_heartbeats"], 3)
        f_ok = svc.fair("kalshi", EV, LID, as_of=NOW + 60)
        self.assertTrue(f_ok["valid"], f_ok)

    def test_inplay_age_limit_is_60s(self):
        svc = make_service(ages={"px": 45.0, "polymarket": 45.0,
                                 "pin": 45.0, "fd": 45.0, "dk": 45.0})
        f = svc.fair("kalshi", EV, LID, as_of=NOW, phase="inplay")
        self.assertTrue(f["valid"], f)

    def test_too_few_books_invalid(self):
        svc = make_service(drop=("polymarket", "pin", "fd", "dk"))
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertFalse(f["valid"])
        self.assertEqual(f["reason"], "insufficient_fresh_books")

    def test_dispersed_panel_invalid(self):
        svc = make_service(probs={"px": 0.70, "polymarket": 0.50})
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertFalse(f["valid"])
        self.assertEqual(f["reason"], "dispersion_too_wide")
        self.assertGreater(f["dispersion_c"], 3.0)

    def test_overround_drop(self):
        svc = pf.FairService()
        prices = []
        for book, p in (("px", 0.61), ("polymarket", 0.59),
                        ("pin", 0.605), ("fd", 0.615)):
            prices += two_way(book, p)
        prices += two_way("dk", 0.595, over=0.09)   # 9% > 6.5% cap
        svc.state.set_line_state(line_obj(LID, EV, prices), NOW)
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertTrue(f["valid"], f)
        self.assertNotIn("dk", {b["book"] for b in f["books_used"]})
        books = svc.devigged_books(LID, "kalshi", NOW, "pregame")
        self.assertEqual(books["dk"]["reason"], "overround")

    def test_one_sided_book_never_devigs(self):
        svc = pf.FairService()
        prices = []
        for book, p in (("px", 0.61), ("polymarket", 0.59),
                        ("pin", 0.605), ("fd", 0.615), ("dk", 0.595)):
            prices += two_way(book, p)
        prices.append(price("kalshi", "yes", 0.60))   # kalshi 1-sided
        svc.state.set_line_state(line_obj(LID, EV, prices), NOW)
        books = svc.devigged_books(LID, "novig", NOW, "pregame")
        self.assertEqual(books["kalshi"]["reason"], "one_sided")

    def test_weighted_median_not_mean(self):
        # One book far away but inside the dispersion gate must not
        # drag the fair the way a mean would.
        svc = make_service(probs={"px": 0.61, "polymarket": 0.61,
                                  "pin": 0.61, "fd": 0.635,
                                  "dk": 0.635})
        f = svc.fair("kalshi", EV, LID, as_of=NOW)
        self.assertTrue(f["valid"], f)
        dev = svc.devigged_books(LID, "kalshi", NOW, "pregame")
        mean = sum(b["prob"] * b["weight"] for b in dev.values()
                   if b["eligible"]) / sum(b["weight"] for b in
                                           dev.values() if b["eligible"])
        self.assertLess(f["prob"], mean)   # median sits on the 0.61 bloc


class TestPanelStateAndReplay(unittest.TestCase):
    def _records(self):
        snap_prices = []
        for book, p in (("kalshi", 0.60), ("px", 0.61),
                        ("polymarket", 0.59), ("pin", 0.605),
                        ("fd", 0.615), ("dk", 0.595)):
            snap_prices += two_way(book, p)
        recs = [
            {"recv_t": NOW, "msg": {"type": "snapshot", "lines": [
                line_obj(LID, EV, snap_prices)], "prices": [],
                "removed": [], "removed_prices": []}},
            {"recv_t": NOW + 10, "msg": {"type": "update", "lines": [],
                "prices": [price("fd", "yes", 0.615, age_s=2.0),
                           price("fd", "no", 0.435, age_s=2.0)],
                "removed": [], "removed_prices": []}},
        ]
        # fix the update's `since` to its own recv time
        for p in recs[1]["msg"]["prices"]:
            p["since"] = int((NOW + 8) * 1000)
            p["line"] = LID
        return recs

    def test_protocol_order_and_update(self):
        svc = pf.FairService()
        for rec in self._records():
            svc.apply_record(rec)
        f = svc.fair("kalshi", EV, LID, as_of=NOW + 10)
        self.assertTrue(f["valid"], f)
        books = {b["book"]: b for b in f["books_used"]}
        self.assertAlmostEqual(books["fd"]["prob"],
                               pf.power_devig(0.615, 0.435)[0], places=5)

    def test_replay_determinism(self):
        recs = self._records()
        runs = []
        for _ in range(2):
            out = []
            for rt, f in pf.replay_fairs(recs, "kalshi"):
                out.append((rt, f["prob"], f["valid"], f["reason"]))
            runs.append(out)
        self.assertEqual(runs[0], runs[1])
        self.assertTrue(any(f[1] is not None for f in runs[0]))

    def test_resync_clears(self):
        svc = pf.FairService()
        for rec in self._records():
            svc.apply_record(rec)
        svc.apply_record({"recv_t": NOW + 20, "msg": {"type": "resync"}})
        f = svc.fair("kalshi", EV, LID, as_of=NOW + 20)
        self.assertEqual(f["reason"], "line_not_on_panel")

    def test_lines_entries_merge_poll_batches(self):
        # Measured feed behavior (2026-11-30): update `lines` entries
        # carry poll batches -- a subset of the line's books. A batch
        # must upsert its books and must NOT evict the books it did
        # not poll; only removed_prices removes a book.
        svc = pf.FairService()
        for rec in self._records():
            svc.apply_record(rec)
        batch = two_way("px", 0.615)
        for p in batch:
            p["since"] = int((NOW + 12) * 1000)
        svc.apply_record({"recv_t": NOW + 12, "msg": {
            "type": "update",
            "lines": [line_obj(LID, EV, batch)], "prices": [],
            "removed": [], "removed_prices": []}})
        f = svc.fair("kalshi", EV, LID, as_of=NOW + 12)
        self.assertTrue(f["valid"], f)
        books = {b["book"]: b for b in f["books_used"]}
        self.assertEqual(set(books),
                         {"px", "polymarket", "pin", "fd", "dk"})
        self.assertAlmostEqual(books["px"]["prob"],
                               pf.power_devig(0.615, 0.435)[0], places=5)
        # explicit removal still removes
        svc.apply_record({"recv_t": NOW + 13, "msg": {
            "type": "update", "lines": [], "prices": [], "removed": [],
            "removed_prices": [{"line": LID, "book": "pin", "side": "yes"},
                               {"line": LID, "book": "pin", "side": "no"},
                               {"line": LID, "book": "fd", "side": "yes"},
                               {"line": LID, "book": "fd", "side": "no"},
                               {"line": LID, "book": "dk", "side": "yes"},
                               {"line": LID, "book": "dk", "side": "no"}]}})
        f = svc.fair("kalshi", EV, LID, as_of=NOW + 13)
        self.assertEqual(f["reason"], "insufficient_fresh_books")


if __name__ == "__main__":
    unittest.main(verbosity=2)
