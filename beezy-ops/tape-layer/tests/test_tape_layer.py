"""Unit tests for tape_reader (tape.v1) + PriceVerdictWriter.

Run: ~/.build1-venv/bin/python -m pytest tests/test_tape_layer.py
     (or python -m unittest discover -s tests)
"""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import tape_reader as tr
from price_verdicts import PriceVerdictWriter, read_verdicts

T0 = 1796225000000  # 2026-12-02T15:23:20Z


def _write(path, rows):
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def kalshi_row(t_ms, tk, yes=None, no=None, **extra):
    row = {"t": t_ms / 1000.0,
           "ts": datetime.fromtimestamp(t_ms / 1000, tz=timezone.utc).isoformat(),
           "tk": tk,
           "ob": {"yes_dollars": yes or [], "no_dollars": no or []}}
    row.update(extra)
    return row


def bb_row(t_ms, bb_line, book, side, prob, book_ts=None):
    return {"t": t_ms / 1000.0,
            "ts": datetime.fromtimestamp(t_ms / 1000, tz=timezone.utc).isoformat(),
            "source": "bestbook", "game": None, "ev": None, "tk": None,
            "bb_event": bb_line.split("/")[0], "bb_line": bb_line,
            "book": book, "market": "player_rebounds", "period": "full",
            "team": None, "player": "jordan poole", "line": 5.5,
            "side": side, "prob": prob, "american": -110, "decimal": 1.91,
            "size": None, "fee": None, "book_ts": book_ts}


class TmpDir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.kpath = os.path.join(self.dir, "kalshi.jsonl")
        self.bpath = os.path.join(self.dir, "bestbook.jsonl")

    def reader(self, krows=None, brows=None):
        r = tr.TapeReader()
        if krows is not None:
            _write(self.kpath, krows)
            r.add_source(self.kpath, tr.TAPE_SOURCE_KALSHI)
        if brows is not None:
            _write(self.bpath, brows)
            r.add_source(self.bpath, tr.TAPE_SOURCE_BESTBOOK)
        r.refresh()
        return r


class TestKalshiHydration(TmpDir):
    def test_fresh_two_sided(self):
        r = self.reader(krows=[kalshi_row(
            T0, "KXNBAGAME-26DEC02AAABBB-AAA",
            yes=[["0.6000", "100.00"], ["0.5900", "50.00"]],
            no=[["0.3800", "200.00"], ["0.3700", "10.00"]])])
        header, rows = r.iter_latest_by_market(T0 + 1000)
        self.assertEqual(header["raw_row_count"], 1)
        self.assertEqual(header["distinct_market_key_count"], 1)
        row = rows[0]
        self.assertEqual(row["hydration_status"], "HYDRATED_FRESH")
        self.assertTrue(row["is_fresh"])
        self.assertTrue(row["is_two_sided"])
        self.assertAlmostEqual(row["yes_bid_prob"], 0.60)
        self.assertAlmostEqual(row["yes_ask_prob"], 0.62)
        self.assertAlmostEqual(row["no_bid_prob"], 0.38)
        self.assertAlmostEqual(row["no_ask_prob"], 0.40)
        self.assertAlmostEqual(row["yes_ask_depth_usd"], 200.00)
        self.assertAlmostEqual(row["no_ask_depth_usd"], 100.00)
        self.assertAlmostEqual(row["bid_ask_spread_prob"], 0.02)
        self.assertAlmostEqual(row["two_way_overround_prob"], 0.02)
        self.assertEqual(row["slate_date_et"], "2026-12-02")
        self.assertEqual(row["freshness_ttl_ms"], 30000)
        self.assertEqual(row["market_key"],
                         "nba|KXNBAGAME-26DEC02AAABBB|KXNBAGAME|AAA|NL")

    def test_one_sided(self):
        r = self.reader(krows=[kalshi_row(
            T0, "KXNBAGAME-26DEC02AAABBB-BBB",
            yes=[["0.5500", "42.00"]], no=[])])
        _, rows = r.iter_latest_by_market(T0 + 1000)
        row = rows[0]
        self.assertEqual(row["hydration_status"], "HYDRATED_ONE_SIDED")
        self.assertTrue(row["is_fresh"])
        self.assertFalse(row["is_two_sided"])
        self.assertIsNone(row["yes_ask_prob"])
        self.assertIsNone(row["yes_ask_depth_usd"])
        self.assertAlmostEqual(row["no_ask_prob"], 0.45)
        self.assertAlmostEqual(row["no_ask_depth_usd"], 42.00)

    def test_no_quote_empty_book(self):
        r = self.reader(krows=[kalshi_row(T0, "KXNBAGAME-26DEC02AAABBB-CCC")])
        _, rows = r.iter_latest_by_market(T0 + 1000)
        row = rows[0]
        self.assertEqual(row["hydration_status"], "HYDRATED_NO_QUOTE")
        self.assertFalse(row["is_fresh"])
        self.assertIsNone(row["yes_ask_prob"])
        self.assertIsNone(row["yes_bid_prob"])

    def test_stale_while_poller_alive(self):
        r = self.reader(krows=[
            kalshi_row(T0, "KXNBAGAME-26DEC02AAABBB-AAA",
                       yes=[["0.6000", "1.00"]], no=[["0.3800", "1.00"]]),
            kalshi_row(T0 + 200000, "KXNBAGAME-26DEC02AAABBB-BBB",
                       yes=[["0.5000", "1.00"]], no=[["0.4800", "1.00"]]),
        ])
        _, rows = r.iter_latest_by_market(T0 + 200000)
        by_subject = {row["market_key"].split("|")[3]: row for row in rows}
        self.assertEqual(by_subject["AAA"]["hydration_status"], "HYDRATED_STALE")
        self.assertFalse(by_subject["AAA"]["is_fresh"])
        self.assertEqual(by_subject["AAA"]["quote_age_ms"], 200000)
        self.assertEqual(by_subject["AAA"]["poller_lag_ms"], 0)
        self.assertEqual(by_subject["BBB"]["hydration_status"], "HYDRATED_FRESH")

    def test_unhydrated_poller_dead(self):
        r = self.reader(krows=[kalshi_row(
            T0, "KXNBAGAME-26DEC02AAABBB-AAA",
            yes=[["0.6000", "1.00"]], no=[["0.3800", "1.00"]])])
        _, rows = r.iter_latest_by_market(T0 + 200000)  # lag 200s > 180s dead
        row = rows[0]
        self.assertEqual(row["hydration_status"], "UNHYDRATED_TAPE")
        self.assertIsNone(row["quote_age_ms"])
        self.assertFalse(row["is_fresh"])
        # last-known prices remain attached for counterfactual logging
        self.assertAlmostEqual(row["yes_ask_prob"], 0.62)

    def test_unhydrated_catalog_market(self):
        r = self.reader(krows=[kalshi_row(
            T0, "KXNBAGAME-26DEC02AAABBB-AAA",
            yes=[["0.6000", "1.00"]], no=[["0.3800", "1.00"]])])
        catalog = [{
            "tape_source": "KALSHI_BOOKS", "venue": "kalshi",
            "market_key": "nba|KXNBAGAME-26DEC02AAABBB|KXNBAGAME|ZZZ|NL",
            "venue_market_id": "KXNBAGAME-26DEC02AAABBB-ZZZ",
            "sport": "nba", "event_id": "KXNBAGAME-26DEC02AAABBB",
            "market_family": "KXNBAGAME", "subject_id": "ZZZ",
            "line": None, "slate_date_et": "2026-12-02",
        }, {
            "tape_source": "KALSHI_BOOKS", "venue": "kalshi",
            "market_key": "nba|KXNBAGAME-26DEC02AAABBB|KXNBAGAME|AAA|NL",
            "venue_market_id": "KXNBAGAME-26DEC02AAABBB-AAA",
        }]
        _, rows = r.iter_latest_by_market(T0 + 1000, catalog=catalog)
        self.assertEqual(len(rows), 2)  # existing market not duplicated
        zzz = [row for row in rows if row["venue_market_id"].endswith("ZZZ")][0]
        self.assertEqual(zzz["hydration_status"], "UNHYDRATED_TAPE")
        self.assertIsNone(zzz["observed_ts_utc_ms"])

    def test_inplay_ttl(self):
        r = self.reader(krows=[kalshi_row(
            T0, "KXNBAGAME-26DEC02AAABBB-AAA",
            yes=[["0.6000", "1.00"]], no=[["0.3800", "1.00"]])])
        _, rows = r.iter_latest_by_market(T0 + 6000, game_phase="IN_PLAY")
        self.assertEqual(rows[0]["freshness_ttl_ms"], 5000)
        self.assertEqual(rows[0]["hydration_status"], "HYDRATED_STALE")


class TestBestBook(TmpDir):
    LINE = "nba:2026-12-02-SAC-PHX/player_rebounds/full/jordan poole/5.5"

    def test_fresh_two_asks(self):
        r = self.reader(brows=[
            bb_row(T0, self.LINE, "pin", "yes", 0.45, book_ts=T0 - 2000),
            bb_row(T0, self.LINE, "pin", "no", 0.58, book_ts=T0 - 2000),
        ])
        header, rows = r.iter_latest_by_market(T0 + 5000)
        self.assertEqual(header["raw_row_count"], 2)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["hydration_status"], "HYDRATED_FRESH")
        self.assertTrue(row["is_two_sided"])
        self.assertAlmostEqual(row["yes_ask_prob"], 0.45)
        self.assertAlmostEqual(row["no_ask_prob"], 0.58)
        self.assertIsNone(row["yes_bid_prob"])       # sportsbooks post asks only
        self.assertIsNone(row["yes_ask_depth_usd"])  # null for non-CLOB
        self.assertIsNone(row["bid_ask_spread_prob"])
        self.assertAlmostEqual(row["two_way_overround_prob"], 0.03)
        self.assertEqual(row["source_ts_utc_ms"], T0 - 2000)
        self.assertEqual(row["quote_age_ms"], 7000)
        self.assertEqual(row["freshness_ttl_ms"], 120000)
        self.assertEqual(row["slate_date_et"], "2026-12-02")
        self.assertEqual(
            row["market_key"],
            "nba|2026-12-02-SAC-PHX|player_rebounds/full|jordan poole|55")

    def test_one_sided(self):
        r = self.reader(brows=[bb_row(T0, self.LINE, "pin", "yes", 0.45)])
        _, rows = r.iter_latest_by_market(T0 + 5000)
        self.assertEqual(rows[0]["hydration_status"], "HYDRATED_ONE_SIDED")

    def test_denominator_rows_vs_markets(self):
        rows = []
        lines = [
            "nba:2026-12-02-SAC-PHX/player_rebounds/full/jordan poole/5.5",
            "nba:2026-12-02-SAC-PHX/player_rebounds/full/jordan poole/6.5",
            "nba:2026-12-02-SAC-PHX/player_points/full/jordan poole/10.5",
        ]
        # 10 physical rows over 3 distinct markets (dupes + both sides)
        for i in range(4):
            rows.append(bb_row(T0 + i * 1000, lines[0], "pin", "yes", 0.45))
        for i in range(3):
            rows.append(bb_row(T0 + i * 1000, lines[1], "pin", "no", 0.55))
        for i in range(3):
            rows.append(bb_row(T0 + i * 1000, lines[2], "pin", "yes", 0.40))
        r = self.reader(brows=rows)
        header, out = r.iter_latest_by_market(T0 + 10000)
        self.assertEqual(header["raw_row_count"], 10)
        self.assertEqual(header["distinct_market_key_count"], 3)
        self.assertEqual(len(out), 3)


class TestSlateDateET(unittest.TestCase):
    def test_late_tip_belongs_to_et_date(self):
        # 22:30 ET on Dec 1 = 03:30Z on Dec 2 (EST, UTC-5)
        tip_ms = int(datetime(2026, 12, 2, 3, 30,
                              tzinfo=timezone.utc).timestamp() * 1000)
        self.assertEqual(tr.slate_date_et_from_tip_ms(tip_ms), "2026-12-01")

    def test_dst_summer(self):
        # 22:30 ET on Jul 1 = 02:30Z on Jul 2 (EDT, UTC-4)
        tip_ms = int(datetime(2026, 7, 2, 2, 30,
                              tzinfo=timezone.utc).timestamp() * 1000)
        self.assertEqual(tr.slate_date_et_from_tip_ms(tip_ms), "2026-07-01")

    def test_midday(self):
        tip_ms = int(datetime(2026, 12, 2, 18, 0,
                              tzinfo=timezone.utc).timestamp() * 1000)
        self.assertEqual(tr.slate_date_et_from_tip_ms(tip_ms), "2026-12-02")


class TestTailingAndReplay(TmpDir):
    def test_byte_offset_tail_and_partial_line(self):
        _write(self.kpath, [
            kalshi_row(T0, "KXNBAGAME-26DEC02AAABBB-AAA",
                       yes=[["0.6000", "1.00"]], no=[["0.3800", "1.00"]]),
            kalshi_row(T0, "KXNBAGAME-26DEC02AAABBB-BBB",
                       yes=[["0.5000", "1.00"]], no=[["0.4800", "1.00"]]),
        ])
        r = tr.TapeReader()
        r.add_source(self.kpath, tr.TAPE_SOURCE_KALSHI)
        self.assertEqual(r.refresh(), 2)
        with open(self.kpath, "a") as f:
            f.write(json.dumps(kalshi_row(
                T0 + 1000, "KXNBAGAME-26DEC02AAABBB-CCC",
                yes=[["0.5000", "1.00"]], no=[["0.4800", "1.00"]])) + "\n")
            f.write('{"t": 1796225001.0, "tk": "KXNBAGAME-26DEC02AAAB')  # torn
        self.assertEqual(r.refresh(), 1)  # partial line held back
        with open(self.kpath, "a") as f:
            f.write('BB-DDD", "ob": {"yes_dollars": [], "no_dollars": []}}\n')
        self.assertEqual(r.refresh(), 1)
        header, rows = r.iter_latest_by_market(T0 + 2000)
        self.assertEqual(header["raw_row_count"], 4)
        self.assertEqual(len(rows), 4)

    def test_replay_determinism(self):
        rows_in = [
            kalshi_row(T0, "KXNBAGAME-26DEC02AAABBB-AAA",
                       yes=[["0.6000", "1.00"]], no=[["0.3800", "1.00"]]),
            kalshi_row(T0 + 1000, "KXNBAGAME-26DEC02AAABBB-AAA",
                       yes=[["0.6100", "2.00"]], no=[["0.3700", "2.00"]]),
            kalshi_row(T0 + 2000, "KXNBAGAME-26DEC02AAABBB-BBB"),
        ]
        r = self.reader(krows=rows_in)
        first = list(r.iter_events())
        second = list(r.iter_events())
        self.assertEqual(first, second)
        self.assertEqual(len(first), 3)
        self.assertEqual(first[-1]["hydration_status"], "HYDRATED_NO_QUOTE")
        h1, l1 = r.iter_latest_by_market(T0 + 3000)
        h2, l2 = r.iter_latest_by_market(T0 + 3000)
        self.assertEqual(l1, l2)
        self.assertEqual(h1, h2)


BASE_VERDICT = {
    "consumer_id": "test-consumer", "consumer_mode": "SHADOW",
    "slate_date_et": "2026-12-02",
    "market_key": "nba|KXNBAGAME-26DEC02AAABBB|KXNBAGAME|AAA|NL",
    "venue": "kalshi", "venue_market_id": "KXNBAGAME-26DEC02AAABBB-AAA",
    "side": "YES", "eval_ts_utc_ms": T0,
    "hydration_status": "HYDRATED_FRESH", "quote_age_ms": 1000,
    "freshness_ttl_ms": 30000, "used_rest_fallback": False,
}


class TestVerdictWriter(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "price_verdicts.jsonl")

    def test_data_abort_allows_null_vectors(self):
        with PriceVerdictWriter(self.path) as w:
            w.write({**BASE_VERDICT, "funnel_stage": "DATA_ABORT",
                     "verdict_code": "DATA_TAPE_UNHYDRATED"})
        out = read_verdicts(self.path)
        self.assertEqual(len(out), 1)
        self.assertIsNone(out[0]["venue_ask_prob"])
        self.assertEqual(out[0]["tape_schema_version"], "tape.v1")
        self.assertTrue(out[0]["verdict_id"])

    def test_assertion1_null_ask_rejected(self):
        with PriceVerdictWriter(self.path) as w:
            with self.assertRaises(ValueError):
                w.write({**BASE_VERDICT, "funnel_stage": "PRICE_REJECT",
                         "verdict_code": "PRICE_NO_EDGE",
                         "venue_ask_prob": None, "net_edge_prob": -0.01})
            with self.assertRaises(ValueError):
                w.write({**BASE_VERDICT, "funnel_stage": "PRICE_REJECT",
                         "verdict_code": "PRICE_NO_EDGE",
                         "venue_ask_prob": 0.62, "net_edge_prob": None})
            w.write({**BASE_VERDICT, "funnel_stage": "PRICE_REJECT",
                     "verdict_code": "PRICE_NO_EDGE",
                     "venue_ask_prob": 0.62, "net_edge_prob": -0.01})
        self.assertEqual(len(read_verdicts(self.path)), 1)

    def test_assertion2_null_ask_drift_unwritable(self):
        with PriceVerdictWriter(self.path) as w:
            with self.assertRaises(ValueError):
                w.write({**BASE_VERDICT, "funnel_stage": "GATE_BLOCK",
                         "verdict_code": "GATE_RECHECK_ASK_DRIFT",
                         "venue_ask_prob": None, "net_edge_prob": 0.03,
                         "recheck_ask_prob": 0.65})
            with self.assertRaises(ValueError):
                w.write({**BASE_VERDICT, "funnel_stage": "GATE_BLOCK",
                         "verdict_code": "GATE_RECHECK_ASK_DRIFT",
                         "venue_ask_prob": 0.62, "net_edge_prob": 0.03,
                         "recheck_ask_prob": None})
            w.write({**BASE_VERDICT, "funnel_stage": "GATE_BLOCK",
                     "verdict_code": "GATE_RECHECK_ASK_DRIFT",
                     "venue_ask_prob": 0.62, "net_edge_prob": 0.03,
                     "recheck_ask_prob": 0.65,
                     "recheck_ask_drift_prob": 0.03,
                     "used_rest_fallback": True})
        self.assertEqual(len(read_verdicts(self.path)), 1)

    def test_vocabulary_and_order_intent(self):
        with PriceVerdictWriter(self.path) as w:
            with self.assertRaises(ValueError):
                w.write({**BASE_VERDICT, "funnel_stage": "PRICE_REJECT",
                         "verdict_code": "DATA_QUOTE_STALE",
                         "venue_ask_prob": 0.62, "net_edge_prob": 0.0})
            with self.assertRaises(ValueError):
                w.write({**BASE_VERDICT, "funnel_stage": "ACTIONABLE",
                         "verdict_code": "PASS_ORDER_INTENT",
                         "venue_ask_prob": 0.62, "net_edge_prob": 0.03})
            w.write({**BASE_VERDICT, "funnel_stage": "ACTIONABLE",
                     "verdict_code": "PASS_ORDER_INTENT",
                     "venue_ask_prob": 0.62, "net_edge_prob": 0.03,
                     "quote_id": "q-123"})
            w.write({**BASE_VERDICT, "funnel_stage": "ACTIONABLE",
                     "verdict_code": "PASS_SHADOW_CANDIDATE",
                     "venue_ask_prob": 0.62, "net_edge_prob": 0.03})
        self.assertEqual(len(read_verdicts(self.path)), 2)


class TestSentinel(TmpDir):
    SENTINEL = os.path.join(os.path.dirname(__file__), "..",
                            "raw_tape_sentinel.py")
    READER = os.path.join(os.path.dirname(__file__), "..", "tape_reader.py")

    def _run_sentinel(self, kalshi_date_seg):
        _write(self.bpath, [bb_row(
            T0, "nba:2026-12-02-AAA-BBB/player_rebounds/full/jordan poole/5.5",
            "pin", "yes", 0.45)])
        _write(self.kpath, [kalshi_row(
            T0, "KXNBAGAME-%sAAABBB-AAA" % kalshi_date_seg,
            yes=[["0.6000", "1.00"]], no=[["0.3800", "1.00"]],
            ev="KXNBAGAME-%sAAABBB" % kalshi_date_seg)])
        import subprocess
        return subprocess.run(
            [sys.executable, self.SENTINEL, "--bestbook", self.bpath,
             "--kalshi", self.kpath, "--reader-cli", self.READER],
            capture_output=True, text=True, timeout=120)

    def test_sentinel_detects_one_day_shift(self):
        out = self._run_sentinel("26DEC01")
        self.assertEqual(out.returncode, 1)
        self.assertIn("TAPE_LAYER_DIVERGENCE", out.stdout)

    def test_sentinel_clean_when_dates_agree(self):
        out = self._run_sentinel("26DEC02")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertNotIn("TAPE_LAYER_DIVERGENCE", out.stdout)


if __name__ == "__main__":
    unittest.main()
