"""OPS-62 verification battery (Dec 6, 2026).

Every invariant gets a negative test (fires on a seeded violation)
and a positive test (silent pass on a healthy input). Run with the
desk venv:  ~/.build1-venv/bin/python -m pytest test_invariants.py -q
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BEEZY = Path.home() / "workspace" / "beezy"
EVAL = BEEZY / "bestbook-eval"
DESK = BEEZY / "live-sniper-signals" / "nba" / "props_taker_desk"
ORDER = DESK / "order_path"
GUARDS = BEEZY / "integrity-layer" / "guards"
PY = sys.executable
ET = ZoneInfo("America/New_York")

sys.path.insert(0, str(EVAL))
sys.path.insert(0, str(DESK))
sys.path.insert(0, str(ORDER))
sys.path.insert(0, str(GUARDS))


def write_jsonl(path, rows):
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


class TestInv01TapeOrder(unittest.TestCase):
    """INV-01(b): tape_files() integer segment sort + assertion."""

    def test_integer_sort_and_assertion(self):
        import bestbook_query as bq
        tmp = tempfile.mkdtemp()
        old_base, old_stream = bq.BASE, bq.STREAM_PATH
        try:
            bq.BASE = tmp
            bq.STREAM_PATH = os.path.join(tmp, "bestbook_stream.jsonl")
            for n in (999, 1000, 1001):
                Path(tmp, f"bestbook_stream_seg{n}.jsonl").write_text("{}\n")
            Path(bq.STREAM_PATH).write_text("{}\n")
            keys = [k for k, _p, _g in bq.tape_files()]
            self.assertEqual(
                keys,
                ["bestbook_stream_seg999.jsonl",
                 "bestbook_stream_seg1000.jsonl",
                 "bestbook_stream_seg1001.jsonl", "LIVE"])
            # lexicographic order would have put seg1000 first
            self.assertNotEqual(keys[:3], sorted(keys[:3]))
            Path(tmp, "bestbook_stream_segABC.jsonl").write_text("{}\n")
            with self.assertRaises(ValueError):
                bq.tape_files()
        finally:
            bq.BASE, bq.STREAM_PATH = old_base, old_stream


class TestInv01RecorderHwm(unittest.TestCase):
    """INV-01(a): recorder segment HWM persisted outside the data dir."""

    def _recorder_proc(self, setup):
        code = f"""
import json, os, sys
sys.path.insert(0, {str(EVAL)!r})
import bestbook_recorder as rec
tmp = {setup!r}
rec.BASE = tmp
rec.STREAM_PATH = os.path.join(tmp, "bestbook_stream.jsonl")
rec.HEALTH_PATH = os.path.join(tmp, "health.log")
rec.SEG_HWM_PATH = os.path.join(tmp, "state", "hwm.json")
try:
    r = rec.Recorder("test-key")
    print("SEG_IDX", r.seg_idx)
    # simulate the roll race: the target segment appears after init
    target = os.path.join(tmp, f"bestbook_stream_seg{{r.seg_idx:03d}}.jsonl")
    open(target, "w").write("{{}}\\n")
    r.seg_bytes = rec.SEGMENT_BYTES
    try:
        r.maybe_roll()
        print("ROLL_OK")
    except SystemExit as e:
        print("SYSTEMEXIT", e)
except SystemExit as e:
    print("SYSTEMEXIT", e)
"""
        return subprocess.run([PY, "-c", code], capture_output=True,
                              text=True)

    def test_hwm_beats_disk_and_collision_refused(self):
        tmp = tempfile.mkdtemp()
        for n in (3, 4, 5):
            Path(tmp, f"bestbook_stream_seg{n:03d}.jsonl").write_text("{}\n")
        os.makedirs(os.path.join(tmp, "state"))
        Path(tmp, "state", "hwm.json").write_text(
            json.dumps({"hwm_index": 9}))
        out = self._recorder_proc(tmp)
        self.assertIn("SEG_IDX 10", out.stdout, out.stdout + out.stderr)
        # roll target taken after init -> fail-closed, no overwrite
        self.assertIn("SYSTEMEXIT", out.stdout, out.stdout + out.stderr)
        self.assertNotIn("ROLL_OK", out.stdout)


class TestInv03MappingGate(unittest.TestCase):
    """INV-03: match floor 0.85 + canonical dialect + keep-previous."""

    def _setup(self):
        import bestbook_query as bq
        tmp = tempfile.mkdtemp()
        self._old = (bq.MAPPING_PATH, bq.MAPPING_BUILD_STATUS_PATH,
                     bq.our_codes_from_kalshi, bq.api_get)
        bq.MAPPING_PATH = os.path.join(tmp, "bestbook_mapping.json")
        bq.MAPPING_BUILD_STATUS_PATH = os.path.join(
            tmp, "bestbook_mapping_build_status.json")
        today = datetime.now(ET)
        self.tag = today.strftime("%y%b%d").upper()
        self.date = today.strftime("%Y-%m-%d")
        return bq

    def _games(self, codes):
        return [{"league": "nba", "code": c, "kalshi_date": self.tag,
                 "kalshi_event": f"KXNBAGAME-{self.tag}{c}",
                 "tickers": [], "tickers_by_event": {}, "strikes": {}}
                for c in codes]

    def _events(self, pairs):
        return {"events": [
            {"id": f"nba:{self.date}-{a}-{h}", "date": self.date,
             "start": None, "lines": 10,
             "away": {"id": a}, "home": {"id": h}} for a, h in pairs]}

    PAIRS = [("ORL", "CLE"), ("LAL", "OKC"), ("WSH", "NY"), ("MIL", "UTA"),
             ("SAC", "DEN"), ("BOS", "ATL"), ("MIA", "IND"), ("PHX", "DAL"),
             ("HOU", "MEM"), ("CHI", "DET")]
    CODES = ["ORLCLE", "LALOKC", "WASNYK", "MILUTA", "SACDEN",
             "BOSATL", "MIAIND", "PHXDAL", "HOUMEM", "CHIDET"]

    def test_subfloor_build_keeps_previous(self):
        bq = self._setup()
        try:
            Path(bq.MAPPING_PATH).write_text(json.dumps(
                {"sentinel": "previous", "by_bb_event": {},
                 "by_our_code": {}}))
            # harvest prices 10 NBA games today; BestBook events
            # cover only 5 of them -> match rate 0.5 < 0.85 floor
            bq.our_codes_from_kalshi = lambda: (
                self._games(self.CODES),
                {"source": "test", "n_games": 10, "newest_date": self.tag})
            events = self._events(self.PAIRS[:5])
            bq.api_get = lambda p: events if "league=nba" in p else (
                {"events": []} if "events?" in p else {"lines": []})
            result = bq.build_mapping()
            self.assertEqual(result.get("sentinel"), "previous")
            status = json.load(open(bq.MAPPING_BUILD_STATUS_PATH))
            self.assertEqual(status["gate"], "kept_previous")
            self.assertAlmostEqual(status["match_rate"], 0.5)
            self.assertEqual(status["priced_nba_events"], 10)
            self.assertEqual(status["matched_nba_events"], 5)
            self.assertEqual(
                json.load(open(bq.MAPPING_PATH)).get("sentinel"),
                "previous")
        finally:
            (bq.MAPPING_PATH, bq.MAPPING_BUILD_STATUS_PATH,
             bq.our_codes_from_kalshi, bq.api_get) = self._old

    def test_healthy_build_writes(self):
        bq = self._setup()
        try:
            bq.our_codes_from_kalshi = lambda: (
                self._games(self.CODES),
                {"source": "test", "n_games": 10, "newest_date": self.tag})
            events = self._events(self.PAIRS)
            bq.api_get = lambda p: events if "league=nba" in p else (
                {"events": []} if "events?" in p else {"lines": []})
            result = bq.build_mapping()
            self.assertEqual(len(result["by_our_code"]), 10)
            status = json.load(open(bq.MAPPING_BUILD_STATUS_PATH))
            self.assertEqual(status["gate"], "pass")
            self.assertAlmostEqual(status["match_rate"], 1.0)
            self.assertTrue(os.path.exists(bq.MAPPING_PATH))
        finally:
            (bq.MAPPING_PATH, bq.MAPPING_BUILD_STATUS_PATH,
             bq.our_codes_from_kalshi, bq.api_get) = self._old

    def test_dialect_gate_function(self):
        bq = self._setup()
        games = self._games(self.CODES)
        matched = {("nba", self.tag, c) for c in self.CODES}
        mapping = {"by_bb_event": {
            "ev1": {"league": "nba", "our_code": "LAKXXX",
                    "kalshi_event": "KXNBAGAME-26DEC06LALXXX",
                    "kalshi_tickers_by_event": {},
                    "away": {"id": "LAK"}, "home": {"id": "XXX"}},
            # NFL Saints: NO is canonical on the Kalshi side; the
            # stamped code equals the harvest code -> no violation.
            "ev2": {"league": "nfl", "our_code": "NOCAR",
                    "kalshi_event": "KXNFLGAME-26DEC13NOCAR",
                    "kalshi_tickers_by_event": {},
                    "away": {"id": "NO"}, "home": {"id": "CAR"}}}}
        gate = bq._mapping_gate(games, matched, mapping)
        self.assertFalse(gate["passed"])
        self.assertEqual(gate["reason"], "canonical_dialect_violations")
        self.assertEqual(gate["n_canonical_violations"], 1)
        (bq.MAPPING_PATH, bq.MAPPING_BUILD_STATUS_PATH,
         bq.our_codes_from_kalshi, bq.api_get) = self._old


def tape_row(game, player, side, prob, t, book="kalshi"):
    return {"t": t, "ts": datetime.fromtimestamp(t, timezone.utc).isoformat(),
            "source": "bestbook", "game": game,
            "ev": f"KXNBAGAME-{game}", "tk": None,
            "bb_event": f"nba:2026-12-06-{game[:3]}-{game[3:]}",
            "bb_line": f"x/{player}", "book": book,
            "market": "player_rebounds", "period": "full", "team": None,
            "player": player, "line": 7.5, "side": side, "prob": prob,
            "american": -110, "decimal": 1.91, "size": 10.0,
            "fee": 0.001, "book_ts": int(t * 1000)}


class TestInv040511Panel(unittest.TestCase):
    """INV-04 / INV-05 / INV-11 at the panel loader seam."""

    def _setup(self, rows, raw_age_s=0, behind=0):
        import witness as W
        tmp = tempfile.mkdtemp()
        now = time.time()
        tape = os.path.join(tmp, "tape.jsonl")
        write_jsonl(tape, rows)
        os.utime(tape, (now, now))
        raw = os.path.join(tmp, "raw.jsonl")
        Path(raw).write_text("{}\n" * 10)
        os.utime(raw, (now - raw_age_s, now - raw_age_s))
        mapping = os.path.join(tmp, "mapping.json")
        Path(mapping).write_text("{}")
        os.utime(mapping, (now, now))
        state = os.path.join(tmp, "wstate.json")
        Path(state).write_text(json.dumps({
            "ts": datetime.fromtimestamp(now, timezone.utc).isoformat(),
            "pos": {"key": "LIVE",
                    "offset": os.path.getsize(raw) - behind}}))
        self._old = (W.BESTBOOK_TAPE, W.RAW_STREAM_PATH,
                     W.BESTBOOK_MAPPING, W.WRITER_STATE_PATH)
        W.BESTBOOK_TAPE = Path(tape)
        W.RAW_STREAM_PATH = Path(raw)
        W.BESTBOOK_MAPPING = Path(mapping)
        W.WRITER_STATE_PATH = Path(state)
        self.W = W
        return now

    def tearDown(self):
        W = self.W
        (W.BESTBOOK_TAPE, W.RAW_STREAM_PATH, W.BESTBOOK_MAPPING,
         W.WRITER_STATE_PATH) = self._old

    def test_dark_game_and_bad_pair(self):
        now = time.time()
        rows = [
            tape_row("AAABBB", "p one", "over", 0.55, now - 60),
            tape_row("AAABBB", "p one", "under", 0.47, now - 60),
            tape_row("CCCDDD", "p two", "over", 0.90, now - 60),
            tape_row("CCCDDD", "p two", "under", 0.70, now - 60),
        ]
        self._setup(rows)
        panel, meta = self.W.load_bestbook_panel(
            {"AAABBB", "CCCDDD", "EEEFFF"}, now=now)
        self.assertEqual(meta["dark_games"], ["EEEFFF"])
        self.assertFalse(meta["healthy"])
        self.assertEqual(meta["per_game_rows_used"]["AAABBB"], 2)
        self.assertEqual(meta["rejected_bad_pairs"], 1)
        self.assertEqual(
            meta["pair_rejection_by_game"]["CCCDDD"]["share"], 1.0)
        self.assertIn(("AAABBB", "p one"), panel)
        self.assertFalse(any(k[0] == "EEEFFF" for k in panel))

    def test_healthy_panel(self):
        now = time.time()
        rows = [tape_row("AAABBB", "p one", "over", 0.55, now - 60),
                tape_row("AAABBB", "p one", "under", 0.47, now - 60)]
        self._setup(rows)
        panel, meta = self.W.load_bestbook_panel({"AAABBB"}, now=now)
        self.assertTrue(meta["healthy"])
        self.assertEqual(meta["source"], "bestbook")
        self.assertEqual(meta["dark_games"], [])

    def test_stale_witness_blocks(self):
        now = time.time()
        rows = [tape_row("AAABBB", "p one", "over", 0.55, now - 60),
                tape_row("AAABBB", "p one", "under", 0.47, now - 60)]
        self._setup(rows, raw_age_s=3600)
        panel, meta = self.W.load_bestbook_panel({"AAABBB"}, now=now)
        self.assertEqual(panel, {})
        self.assertEqual(meta["source"], "STALE_WITNESS")
        self.assertIn("raw_stream_missing_or_stale", meta["stale_reasons"])
        self.assertFalse(meta["healthy"])

    def test_stale_pair_rejected(self):
        now = time.time()
        rows = [tape_row("AAABBB", "p one", "over", 0.55, now - 1000),
                tape_row("AAABBB", "p one", "under", 0.47, now - 1000)]
        self._setup(rows)
        panel, meta = self.W.load_bestbook_panel({"AAABBB"}, now=now)
        self.assertEqual(meta["rejected_stale_pairs"], 1)
        self.assertEqual(panel, {})


class TestPaperCapVeto(unittest.TestCase):
    """INV-06 desk leg: PAPER_CAP_VETO as a structured event."""

    def _desk(self):
        import desk
        d = object.__new__(desk.Desk)
        d.state = {"last_fire": {}}
        return desk, d

    def _row(self, size_usd):
        return {"ticker": "KXNBAREB-26DEC06X-Y-6", "side": "yes",
                "ask_side": 0.50, "fee_per_contract": 0.01,
                "size_contracts": 20, "size_usd": size_usd,
                "reason": "FIRE"}

    def test_blocked_veto_event(self):
        desk, d = self._desk()
        import desk_core
        day_cap = desk_core.DAY_CAP_FRACTION * desk_core.PAPER_BANKROLL_USD
        row = self._row(100.0)
        out = d._apply_exposure(
            row, {"kalshi_event": "EV", "native_id": "p1"}, "2026-12-06",
            {"total": day_cap + 1.0, "groups": {}}, "TK", "yes")
        self.assertEqual(out["reason"], "FIRE_BLOCKED_EXPOSURE")
        veto = out["paper_cap_veto"]
        self.assertEqual(veto["event"], "PAPER_CAP_VETO")
        self.assertFalse(veto["partial"])
        self.assertEqual(veto["scope"], "day")

    def test_capped_veto_event(self):
        desk, d = self._desk()
        import desk_core
        day_cap = desk_core.DAY_CAP_FRACTION * desk_core.PAPER_BANKROLL_USD
        row = self._row(100.0)
        out = d._apply_exposure(
            row, {"kalshi_event": "EV", "native_id": "p1"}, "2026-12-06",
            {"total": day_cap - 5.0, "groups": {}}, "TK", "yes")
        self.assertEqual(out["reason"], "FIRE_CAPPED_EXPOSURE")
        self.assertTrue(out["paper_cap_veto"]["partial"])
        self.assertGreater(out["size_contracts"], 0)


class TestInv07Preflight(unittest.TestCase):
    """INV-07: typed feed + manifest gate (unit level)."""

    def _feed(self, tmp, rows, date="2026-12-05", shard="live"):
        path = os.path.join(tmp, f"feed_{shard}_v1_{date}.jsonl")
        write_jsonl(path, rows)
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        manifest = {"schema": "prop_order_feed_v1_manifest",
                    "feed_schema": "prop_order_feed_v1",
                    "slate_date": date, "shard": shard,
                    "row_count": len(rows), "sha256": digest,
                    "built_utc": "2026-12-05T00:00:00+00:00",
                    "builder": "test"}
        Path(path + ".manifest.json").write_text(json.dumps(manifest))
        return path

    def _row(self, date="2026-12-05", **kw):
        r = {"schema": "prop_order_feed_v1", "action": "SUBMIT",
             "shard": "live", "slate_date": date,
             "ticker": "KXNBAREB-26DEC05X-Y-6", "side": "yes",
             "ask_side": 0.46, "size_contracts": 17, "size_usd": 7.82,
             "verification": {"outcome": "VERIFIED", "audit_id": "a1",
                              "canary_refusal": None,
                              "verified_ask": 0.46,
                              "canary_contracts": 17,
                              "canary_cost_usd": 7.82}}
        r.update(kw)
        return r

    def test_stale_refused_and_correct_passes(self):
        import preflight
        from config import PropExecConfig
        tmp = tempfile.mkdtemp()
        feed = self._feed(tmp, [self._row()])
        with self.assertRaises(preflight.PreflightError):
            preflight.load_typed_feed(feed, "2026-12-06", PropExecConfig())
        rows, manifest = preflight.load_typed_feed(
            feed, "2026-12-05", PropExecConfig())
        self.assertEqual(len(rows), 1)

    def test_tampered_and_raw_refused(self):
        import preflight
        from config import PropExecConfig
        tmp = tempfile.mkdtemp()
        feed = self._feed(tmp, [self._row()])
        with open(feed, "a") as f:
            f.write("\n")
        with self.assertRaises(preflight.PreflightError):
            preflight.load_typed_feed(feed, "2026-12-05", PropExecConfig())
        raw = os.path.join(tmp, "shadow_decisions.jsonl")
        Path(raw).write_text("{}\n")
        with self.assertRaises(preflight.PreflightError):
            preflight.load_typed_feed(raw, "2026-12-05", PropExecConfig())

    def test_over_cap_feed_refused(self):
        import preflight
        from config import PropExecConfig
        tmp = tempfile.mkdtemp()
        feed = self._feed(tmp, [self._row(size_contracts=100)])
        with self.assertRaises(preflight.PreflightError):
            preflight.load_typed_feed(feed, "2026-12-05", PropExecConfig())


def run_guard(args, **kw):
    return subprocess.run([PY] + args, capture_output=True, text=True, **kw)


class TestGuardsCli(unittest.TestCase):
    """Guard-level seeded tests over temp state (INV-02/06/08/09/10/03)."""

    def test_inv02_missing_then_covered(self):
        tmp = tempfile.mkdtemp()
        evaldir = os.path.join(tmp, "eval")
        os.makedirs(evaldir)
        shutil.copy(EVAL / "bestbook_query.py", evaldir)
        now = time.time()
        today = datetime.fromtimestamp(now, ET).strftime("%Y-%m-%d")
        rec = {"recv_t": now - 600, "recv_utc": "x", "msg": {
            "type": "update", "prices": [{
                "line": f"nba:{today}-ZZZ-QQQ/player_points/full/p/10.5",
                "prob": 0.5}]}}
        Path(evaldir, "bestbook_stream.jsonl").write_text(
            json.dumps(rec) + "\n")
        tape = os.path.join(tmp, "books.jsonl")
        Path(tape).write_text("")
        decisions = os.path.join(tmp, "decisions.jsonl")
        Path(decisions).write_text("")
        state = os.path.join(tmp, "state")
        cmd = [str(GUARDS / "witness_coverage_guard.py"),
               "--eval-dir", evaldir, "--books-tape", tape,
               "--decisions", decisions, "--state-dir", state,
               "--now", str(now), "--skip-panel"]
        r1 = run_guard(cmd)
        self.assertIn("INV-02", r1.stdout)
        self.assertIn("ZZZQQQ", r1.stdout)
        # cover the event in the tape -> silent
        row = {"t": now - 540, "bb_event": f"nba:{today}-ZZZ-QQQ",
               "market": "player_points"}
        write_jsonl(tape, [row])
        r2 = run_guard(cmd + ["--state-dir", os.path.join(tmp, "s2")])
        self.assertNotIn("ALERT", r2.stdout)
        self.assertNotIn("PAGE", r2.stdout)
        self.assertEqual(r2.returncode, 0)

    def test_inv02_roll_read_finds_old_event(self):
        """OPS-76 F1: an event whose tape row lives only in an older
        roll (invisible to the old 96 MB live-tail read) is found
        and the guard stays silent."""
        tmp = tempfile.mkdtemp()
        evaldir = os.path.join(tmp, "eval")
        os.makedirs(evaldir)
        shutil.copy(EVAL / "bestbook_query.py", evaldir)
        now = time.time()
        today = datetime.fromtimestamp(now, ET).strftime("%Y-%m-%d")
        rec = {"recv_t": now - 600, "recv_utc": "x", "msg": {
            "type": "update", "prices": [{
                "line": f"nba:{today}-ZZZ-QQQ/player_points/full/p/10.5",
                "prob": 0.5}]}}
        Path(evaldir, "bestbook_stream.jsonl").write_text(
            json.dumps(rec) + "\n")
        tape = os.path.join(tmp, "books.jsonl")
        # live file: only a recent filler row for another game
        write_jsonl(tape, [{"t": now - 100,
                            "bb_event": f"nba:{today}-AAA-BBB",
                            "market": "player_points"}])
        # the event's row lives only in a roll beside the live file
        roll = os.path.join(
            tmp, "books.jsonl.20261207T120000Z.jsonl.gz")
        with gzip.open(roll, "wt") as f:
            f.write(json.dumps(
                {"t": now - 540, "bb_event": f"nba:{today}-ZZZ-QQQ",
                 "market": "player_points"}) + "\n")
        decisions = os.path.join(tmp, "decisions.jsonl")
        Path(decisions).write_text("")
        cmd = [str(GUARDS / "witness_coverage_guard.py"),
               "--eval-dir", evaldir, "--books-tape", tape,
               "--decisions", decisions,
               "--state-dir", os.path.join(tmp, "state"),
               "--now", str(now), "--skip-panel"]
        r = run_guard(cmd)
        self.assertNotIn("ALERT", r.stdout, r.stdout)
        self.assertNotIn("PAGE", r.stdout, r.stdout)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_inv02_missing_still_trips_with_rolls(self):
        """OPS-76 F1: with rolls present and the window covered, a
        genuinely missing event still trips (seeded negative)."""
        tmp = tempfile.mkdtemp()
        evaldir = os.path.join(tmp, "eval")
        os.makedirs(evaldir)
        shutil.copy(EVAL / "bestbook_query.py", evaldir)
        now = time.time()
        today = datetime.fromtimestamp(now, ET).strftime("%Y-%m-%d")
        rec = {"recv_t": now - 600, "recv_utc": "x", "msg": {
            "type": "update", "prices": [{
                "line": f"nba:{today}-ZZZ-QQQ/player_points/full/p/10.5",
                "prob": 0.5}]}}
        Path(evaldir, "bestbook_stream.jsonl").write_text(
            json.dumps(rec) + "\n")
        tape = os.path.join(tmp, "books.jsonl")
        write_jsonl(tape, [{"t": now - 100,
                            "bb_event": f"nba:{today}-AAA-BBB",
                            "market": "player_points"}])
        roll = os.path.join(
            tmp, "books.jsonl.20261207T120000Z.jsonl.gz")
        with gzip.open(roll, "wt") as f:
            f.write(json.dumps(
                {"t": now - 800, "bb_event": f"nba:{today}-AAA-BBB",
                 "market": "player_points"}) + "\n")
        decisions = os.path.join(tmp, "decisions.jsonl")
        Path(decisions).write_text("")
        cmd = [str(GUARDS / "witness_coverage_guard.py"),
               "--eval-dir", evaldir, "--books-tape", tape,
               "--decisions", decisions,
               "--state-dir", os.path.join(tmp, "state"),
               "--now", str(now), "--skip-panel"]
        r = run_guard(cmd)
        self.assertIn("INV-02", r.stdout)
        self.assertIn("ZZZQQQ", r.stdout)

    def test_inv02_uncovered_window_trips(self):
        """OPS-76 F1: when live + 3 rolls still do not reach the
        window start and older rolls exist, the guard fails loud
        on the read itself instead of a partial missing list."""
        tmp = tempfile.mkdtemp()
        evaldir = os.path.join(tmp, "eval")
        os.makedirs(evaldir)
        shutil.copy(EVAL / "bestbook_query.py", evaldir)
        now = time.time()
        today = datetime.fromtimestamp(now, ET).strftime("%Y-%m-%d")
        rec = {"recv_t": now - 600, "recv_utc": "x", "msg": {
            "type": "update", "prices": [{
                "line": f"nba:{today}-ZZZ-QQQ/player_points/full/p/10.5",
                "prob": 0.5}]}}
        Path(evaldir, "bestbook_stream.jsonl").write_text(
            json.dumps(rec) + "\n")
        tape = os.path.join(tmp, "books.jsonl")
        write_jsonl(tape, [{"t": now - 100,
                            "bb_event": f"nba:{today}-AAA-BBB",
                            "market": "player_points"}])
        # four rolls, all rows recent (earliest still after the
        # window start); the event's row sits in the 4th roll,
        # beyond the live + 3-roll cap
        for i, hour in enumerate(("13", "12", "11", "10")):
            roll = os.path.join(
                tmp, f"books.jsonl.20261207T{hour}0000Z.jsonl.gz")
            with gzip.open(roll, "wt") as f:
                row = {"t": now - 800,
                       "bb_event": f"nba:{today}-AAA-BBB",
                       "market": "player_points"}
                if i == 3:
                    row = {"t": now - 540,
                           "bb_event": f"nba:{today}-ZZZ-QQQ",
                           "market": "player_points"}
                f.write(json.dumps(row) + "\n")
        decisions = os.path.join(tmp, "decisions.jsonl")
        Path(decisions).write_text("")
        cmd = [str(GUARDS / "witness_coverage_guard.py"),
               "--eval-dir", evaldir, "--books-tape", tape,
               "--decisions", decisions,
               "--state-dir", os.path.join(tmp, "state"),
               "--now", str(now), "--skip-panel"]
        r = run_guard(cmd)
        self.assertIn("INV-02", r.stdout)
        self.assertIn("could not cover", r.stdout)

    def test_inv06_trailing_heavy_trips(self):
        """OPS-76 F2: a FNW-heavy trailing hour trips even when the
        cumulative share is below the ceiling."""
        tmp = tempfile.mkdtemp()
        dec = os.path.join(tmp, "decisions.jsonl")
        # OPS-92 retime: now = 22:40Z puts the fixture rows
        # (now-1h = 21:40Z, now-5h = 17:40Z) clear of every real
        # Dec 7 reboot window under the widened [start-30m,
        # start+80m) constants; the original 14:00Z pin left the
        # 13:00Z rows inside the 11:41:22Z start's window, so the
        # guard excluded them and the trailing trip never fired.
        now = datetime(2026, 12, 7, 22, 40, tzinfo=timezone.utc)
        epoch = now.timestamp()
        iso = lambda dt: dt.isoformat()
        rows = []
        for _ in range(100):
            rows.append({"date": "2026-12-07", "reason": "NEAR_MISS",
                         "game": "G1", "ticker": "T",
                         "ts": iso(now - timedelta(hours=5))})
        for _ in range(2):
            rows.append({"date": "2026-12-07",
                         "reason": "FIRE_NO_WITNESS", "game": "G1",
                         "ticker": "T",
                         "ts": iso(now - timedelta(hours=1))})
        for _ in range(2):
            rows.append({"date": "2026-12-07", "reason": "FIRE",
                         "game": "G1", "ticker": "T",
                         "ts": iso(now - timedelta(hours=1)),
                         "verification": {"outcome": "VERIFIED"}})
        write_jsonl(dec, rows)
        r = run_guard([str(GUARDS / "decision_drift_guard.py"),
                       "--date", "2026-12-07", "--decisions", dec,
                       "--feeds-dir", os.path.join(tmp, "feeds"),
                       "--state-dir", os.path.join(tmp, "state"),
                       "--now", str(epoch)])
        self.assertIn("INV-06 FIRE_NO_WITNESS trailing-3h share",
                      r.stdout, r.stdout)

    def test_inv06_trailing_clean_silent_despite_cumulative(self):
        """OPS-76 F2: a clean trailing window stays silent even
        when the cumulative share is far above the ceiling (the
        Dec 7 restart-window case)."""
        tmp = tempfile.mkdtemp()
        dec = os.path.join(tmp, "decisions.jsonl")
        # OPS-92 retime: same pin as the heavy case above, so the
        # trailing rows (21:40Z) are counted, not reboot-excluded;
        # at the original 14:00Z pin the guard found no trailing
        # candidates and fell back to paging on the cumulative
        # share this test exists to keep silent.
        now = datetime(2026, 12, 7, 22, 40, tzinfo=timezone.utc)
        epoch = now.timestamp()
        iso = lambda dt: dt.isoformat()
        rows = []
        for _ in range(12):
            rows.append({"date": "2026-12-07",
                         "reason": "FIRE_NO_WITNESS", "game": "G1",
                         "ticker": "T",
                         "ts": iso(now - timedelta(hours=5))})
        for _ in range(12):
            rows.append({"date": "2026-12-07", "reason": "FIRE",
                         "game": "G1", "ticker": "T",
                         "ts": iso(now - timedelta(hours=5)),
                         "verification": {"outcome": "VERIFIED"}})
        for _ in range(10):
            rows.append({"date": "2026-12-07", "reason": "FIRE",
                         "game": "G1", "ticker": "T",
                         "ts": iso(now - timedelta(hours=1)),
                         "verification": {"outcome": "VERIFIED"}})
        write_jsonl(dec, rows)
        r = run_guard([str(GUARDS / "decision_drift_guard.py"),
                       "--date", "2026-12-07", "--decisions", dec,
                       "--feeds-dir", os.path.join(tmp, "feeds"),
                       "--state-dir", os.path.join(tmp, "state"),
                       "--now", str(epoch)])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "")

    def test_inv06_surge_withholds_and_veto_pages(self):
        tmp = tempfile.mkdtemp()
        dec = os.path.join(tmp, "decisions.jsonl")
        rows = []
        for day in range(1, 6):
            for i in range(2):
                rows.append({"date": f"2026-12-0{day}", "reason": "FIRE",
                             "game": "G1", "ticker": "T",
                             "verification": {"outcome": "VERIFIED"}})
        for i in range(30):
            rows.append({"date": "2026-12-06", "reason": "FIRE",
                         "game": "G1", "ticker": "T",
                         "verification": {"outcome": "VERIFIED"}})
        rows.append({"date": "2026-12-06", "reason": "FIRE_BLOCKED_EXPOSURE",
                     "game": "G1", "ticker": "T",
                     "verification": {"outcome": "VERIFIED"}})
        write_jsonl(dec, rows)
        feeds = os.path.join(tmp, "feeds")
        r = run_guard([str(GUARDS / "decision_drift_guard.py"),
                       "--date", "2026-12-06", "--decisions", dec,
                       "--feeds-dir", feeds,
                       "--state-dir", os.path.join(tmp, "state")])
        self.assertIn("PAGE:", r.stdout)
        self.assertIn("FIRE surge", r.stdout)
        self.assertIn("PAPER_CAP_VETO", r.stdout)
        self.assertTrue(os.path.exists(
            os.path.join(feeds, "withhold_2026-12-06.json")))

    def test_inv06_healthy_silent(self):
        tmp = tempfile.mkdtemp()
        dec = os.path.join(tmp, "decisions.jsonl")
        rows = [{"date": "2026-12-06", "reason": "FIRE", "game": "G1",
                 "ticker": "T", "verification": {"outcome": "VERIFIED"}},
                {"date": "2026-12-06", "reason": "NEAR_MISS",
                 "game": "G1", "ticker": "T"}]
        write_jsonl(dec, rows)
        r = run_guard([str(GUARDS / "decision_drift_guard.py"),
                       "--date", "2026-12-06", "--decisions", dec,
                       "--feeds-dir", os.path.join(tmp, "feeds"),
                       "--state-dir", os.path.join(tmp, "state")])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "")

    def test_inv08_missing_pages_and_healthy_silent(self):
        tmp = tempfile.mkdtemp()
        dec = os.path.join(tmp, "decisions.jsonl")
        write_jsonl(dec, [{"date": "2026-12-01", "ticker": "KXT-1",
                           "verification": {"outcome": "VERIFIED"}}])
        bank = os.path.join(tmp, "bank.jsonl")
        write_jsonl(bank, [{"date": "2026-12-02", "ticker": "KXT-2",
                            "outcome": "WIN"}])
        cmd = [str(GUARDS / "settlement_guard.py"), "--date", "2026-12-06",
               "--decisions", dec, "--bank", bank,
               "--state-dir", os.path.join(tmp, "state")]
        r = run_guard(cmd)
        self.assertIn("PAGE:", r.stdout)
        self.assertIn("missing settlement rows: 1", r.stdout)
        write_jsonl(bank, [{"date": "2026-12-01", "ticker": "KXT-1",
                            "outcome": "WIN"}])
        r2 = run_guard(cmd + ["--state-dir", os.path.join(tmp, "s2")])
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertEqual(r2.stdout.strip(), "")

    def test_inv09_shrink_pages(self):
        import importlib
        bg = importlib.import_module("bank_integrity_guard")
        from integrity_common import Guard
        tmp = tempfile.mkdtemp()
        bank = os.path.join(tmp, "bank.jsonl")
        write_jsonl(bank, [{"a": 1}, {"a": 2}, {"a": 3}])
        state = os.path.join(tmp, "state")
        g1 = Guard("t", state, time.time(), False)
        bg.check_bank(g1, "testbank", bank, wait_s=0)
        g1.save()
        self.assertEqual(g1.trips, [])
        write_jsonl(bank, [{"a": 1}])
        g2 = Guard("t", state, time.time(), False)
        bg.check_bank(g2, "testbank", bank, wait_s=0)
        self.assertTrue(any(t["page"] for t in g2.trips))
        self.assertIn("testbank", g2.blocked_banks())

    def test_inv10_torn_last_line(self):
        import importlib
        bg = importlib.import_module("bank_integrity_guard")
        from integrity_common import Guard
        tmp = tempfile.mkdtemp()
        bank = os.path.join(tmp, "bank.jsonl")
        Path(bank).write_text('{"a": 1}\n{"a": 2')
        g = Guard("t", os.path.join(tmp, "state"), time.time(), True)
        bg.check_bank(g, "tornbank", bank, wait_s=0)
        keys = [t["key"] for t in g.trips]
        self.assertIn("inv10_tornbank", keys)

    def test_inv03_mapping_guard_pages_on_kept_previous(self):
        tmp = tempfile.mkdtemp()
        evaldir = os.path.join(tmp, "eval")
        os.makedirs(evaldir)
        shutil.copy(EVAL / "bestbook_query.py", evaldir)
        Path(evaldir, "bestbook_mapping_build_status.json").write_text(
            json.dumps({"gate": "kept_previous", "passed": False,
                        "reason": "match_rate_0.500_below_floor",
                        "match_rate": 0.5, "priced_nba_events": 10,
                        "matched_nba_events": 5,
                        "built_utc": datetime.now(timezone.utc).isoformat()}))
        Path(evaldir, "bestbook_mapping.json").write_text(json.dumps(
            {"by_bb_event": {}}))
        r = run_guard([str(GUARDS / "mapping_guard.py"),
                       "--eval-dir", evaldir,
                       "--state-dir", os.path.join(tmp, "state")])
        self.assertIn("PAGE:", r.stdout)
        self.assertIn("INV-03", r.stdout)


class TestInv09RollAware(unittest.TestCase):
    """OPS-77: INV-09 roll-aware totals + chain continuity for the
    rolling books tapes. A normal roll must stay silent; a real gap
    or a real loss inside an archive must page and block."""

    def _rows(self, t0, n, step=1.0):
        return [{"t": t0 + i * step, "x": i} for i in range(n)]

    def _write_gz(self, path, rows):
        with gzip.open(path, "wb") as f:
            for r in rows:
                f.write((json.dumps(r) + "\n").encode())

    def _run(self, bg, state, bank):
        from integrity_common import Guard
        g = Guard("t", state, time.time(), False)
        bg.check_bank(g, "rollbank", bank, wait_s=0)
        g.save()
        return g

    def _rolled_bank(self, bg, tmp):
        """Bank with one recorded roll; live continues at the join."""
        bank = os.path.join(tmp, "bestbook_books.jsonl")
        state = os.path.join(tmp, "state")
        write_jsonl(bank, self._rows(1000.0, 10))
        g1 = self._run(bg, state, bank)
        self.assertEqual(g1.trips, [])
        self._write_gz(bank + ".20261207T010000Z.jsonl.gz",
                       self._rows(1000.0, 10))
        write_jsonl(bank, self._rows(1009.0, 5))
        g2 = self._run(bg, state, bank)
        self.assertEqual(g2.trips, [])
        return bank, state

    def test_inv09_normal_roll_does_not_trip(self):
        import importlib
        bg = importlib.import_module("bank_integrity_guard")
        tmp = tempfile.mkdtemp()
        bank, state = self._rolled_bank(bg, tmp)
        from integrity_common import Guard
        g = Guard("t", state, time.time(), True)
        self.assertNotIn("rollbank", g.blocked_banks())
        # a second roll also stays silent
        self._write_gz(bank + ".20261207T020000Z.jsonl.gz",
                       self._rows(1009.0, 5))
        write_jsonl(bank, self._rows(1013.0, 3))
        g3 = self._run(bg, state, bank)
        self.assertEqual(g3.trips, [])
        self.assertNotIn("rollbank", g3.blocked_banks())
        saved = json.loads(Path(state, "t_state.json").read_text())
        self.assertGreater(
            saved["roll"]["rollbank"]["total_bytes_hwm"], 0)

    def test_inv09_chain_gap_trips(self):
        import importlib
        bg = importlib.import_module("bank_integrity_guard")
        tmp = tempfile.mkdtemp()
        bank, state = self._rolled_bank(bg, tmp)
        # live restarts an hour past the archive's last row: real gap
        write_jsonl(bank, self._rows(4609.0, 5))
        g = self._run(bg, state, bank)
        keys = [t["key"] for t in g.trips]
        self.assertIn("inv09_rollbank", keys)
        self.assertTrue(any(t["page"] for t in g.trips))
        self.assertIn("rollbank", g.blocked_banks())

    def test_inv09_archive_rows_missing_trips(self):
        import importlib
        bg = importlib.import_module("bank_integrity_guard")
        tmp = tempfile.mkdtemp()
        bank, state = self._rolled_bank(bg, tmp)
        # second roll recorded, so the first archive is non-newest
        self._write_gz(bank + ".20261207T020000Z.jsonl.gz",
                       self._rows(1009.0, 5))
        write_jsonl(bank, self._rows(1013.0, 3))
        g = self._run(bg, state, bank)
        self.assertEqual(g.trips, [])
        # rows vanish from the oldest archive: a genuine loss
        self._write_gz(bank + ".20261207T010000Z.jsonl.gz",
                       self._rows(1000.0, 4))
        g2 = self._run(bg, state, bank)
        keys = [t["key"] for t in g2.trips]
        self.assertIn("inv09_rollbank", keys)
        self.assertTrue(any(t["page"] for t in g2.trips))
        self.assertIn("rollbank", g2.blocked_banks())


class TestRebootWindowOps81(unittest.TestCase):
    """OPS-79 built the reboot-window label on boot times (+/-5 min);
    the owner's OPS-81 ruling re-keyed it on writer/desk process
    starts, [start-5 min, start+45 min); the owner's OPS-92 ruling
    widened it to [start-30 min, start+80 min) to cover the measured
    pre-boot teardown stalls and the post-close recovery cluster.
    Labeling across desk stamp, drift guard, and executor feed."""

    def _starts_file(self, tmp, starts):
        p = os.path.join(tmp, "process_starts.jsonl")
        with open(p, "w") as f:
            for s in starts:
                f.write(json.dumps({"process": "props-taker-desk",
                                    "start_epoch": s}) + "\n")
        return p

    def test_helper_boundaries_and_missing_file(self):
        import reboot_window
        tmp = tempfile.mkdtemp()
        start = 1796640000.0  # 2026-12-07T10:00:00Z
        p = self._starts_file(tmp, [start])
        # [start-1800, start+4800): lower inclusive, upper exclusive
        self.assertTrue(reboot_window.in_reboot_window(start - 1800, p))
        self.assertFalse(reboot_window.in_reboot_window(start - 1801, p))
        self.assertTrue(reboot_window.in_reboot_window(start, p))
        self.assertTrue(reboot_window.in_reboot_window(start + 4799, p))
        self.assertFalse(reboot_window.in_reboot_window(start + 4800, p))
        self.assertFalse(reboot_window.in_reboot_window(None, p))
        # missing starts file: never raises, never flags
        self.assertFalse(reboot_window.in_reboot_window(
            start, os.path.join(tmp, "nope.jsonl")))
        # explicit flag wins; legacy rows derive from ts/t
        self.assertTrue(reboot_window.row_reboot_window(
            {"reboot_window": True, "ts": "2020-01-01T00:00:00Z"}))
        self.assertFalse(reboot_window.row_reboot_window(
            {"reboot_window": False,
             "ts": datetime.fromtimestamp(start, timezone.utc).isoformat()}))
        self.assertTrue(reboot_window.row_reboot_window(
            {"ts": datetime.fromtimestamp(start + 120,
                                          timezone.utc).isoformat()}, p))
        self.assertFalse(reboot_window.row_reboot_window(
            {"t": start + 7200}, p))

    def test_window_keys_on_process_starts_with_recovery_tail(self):
        """OPS-81/OPS-92: the window follows process starts (either
        process), not boots: a row deep in the recovery tail the
        boot window missed is flagged, and a row near no start is
        not."""
        import reboot_window
        tmp = tempfile.mkdtemp()
        s1 = 1796640000.0            # desk start 10:00:00Z
        s2 = s1 + 3 * 3600           # witness start 13:00:00Z
        p = self._starts_file(tmp, [s1, s2])
        self.assertTrue(reboot_window.in_reboot_window(s1 + 1800, p))
        self.assertTrue(reboot_window.in_reboot_window(s2 + 1800, p))
        self.assertTrue(reboot_window.in_reboot_window(s2 - 300, p))
        self.assertTrue(reboot_window.in_reboot_window(s1 + 2700, p))
        self.assertFalse(reboot_window.in_reboot_window(s1 + 4800, p))
        self.assertFalse(reboot_window.in_reboot_window(s1 - 3600, p))

    def test_window_covers_measured_teardown_and_recovery_clusters(self):
        """OPS-92: the widened edges are Dec 7, 2026's measured
        cluster positions, not round numbers. The worst pre-boot
        teardown-stall row sat 1,299 s before its governing start
        (06:42Z, ahead of the 07:03:45Z desk start) and the worst
        post-close recovery row sat 4,527 s after its governing
        start (09:02Z, after the 07:46:41Z desk start); both are
        flagged now. Two measured classes stay outside and keep
        counting: the 09:29Z scatter 2,166 s before the next start,
        and rows 4,921 s after a start (the freshest Dec 7 rows,
        past the new close)."""
        import reboot_window
        tmp = tempfile.mkdtemp()
        s = 1796640000.0             # one governing start, 10:00:00Z
        p = self._starts_file(tmp, [s])
        self.assertTrue(reboot_window.in_reboot_window(s - 1299, p))
        self.assertTrue(reboot_window.in_reboot_window(s - 1185, p))
        self.assertFalse(reboot_window.in_reboot_window(s - 2166, p))
        self.assertTrue(reboot_window.in_reboot_window(s + 4527, p))
        self.assertFalse(reboot_window.in_reboot_window(s + 4921, p))

    def _decisions(self, tmp, rows):
        dec = os.path.join(tmp, "decisions.jsonl")
        write_jsonl(dec, rows)
        return dec

    def _run_drift(self, tmp, dec, epoch):
        return run_guard([str(GUARDS / "decision_drift_guard.py"),
                          "--date", "2026-12-07", "--decisions", dec,
                          "--feeds-dir", os.path.join(tmp, "feeds"),
                          "--state-dir", os.path.join(tmp, "state"),
                          "--now", str(epoch)])

    def test_guard_trailing_excludes_reboot_fnw(self):
        """OPS-79/OPS-81: FNW rows flagged reboot_window drop out of the
        trailing denominator; a trailing window that is all
        reboot-window FNW stays silent even with a high cumulative
        share."""
        tmp = tempfile.mkdtemp()
        now = datetime(2026, 12, 7, 14, 0, tzinfo=timezone.utc)
        epoch = now.timestamp()
        iso = lambda dt: dt.isoformat()
        rows = []
        for _ in range(12):  # cumulative FNW, all in reboot windows
            rows.append({"date": "2026-12-07",
                         "reason": "FIRE_NO_WITNESS", "game": "G1",
                         "ticker": "T", "reboot_window": True,
                         "ts": iso(now - timedelta(hours=1))})
        for _ in range(10):  # clean trailing candidates
            rows.append({"date": "2026-12-07", "reason": "FIRE",
                         "game": "G1", "ticker": "T",
                         "reboot_window": False,
                         "ts": iso(now - timedelta(hours=1)),
                         "verification": {"outcome": "VERIFIED"}})
        dec = self._decisions(tmp, rows)
        r = self._run_drift(tmp, dec, epoch)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "")

    def test_guard_trailing_nonreboot_fnw_still_trips(self):
        """OPS-79: the exclusion is not a blanket amnesty — FNW
        rows outside reboot windows still trip, and the message
        labels how many reboot-window rows were excluded."""
        tmp = tempfile.mkdtemp()
        now = datetime(2026, 12, 7, 14, 0, tzinfo=timezone.utc)
        epoch = now.timestamp()
        iso = lambda dt: dt.isoformat()
        rows = []
        for _ in range(2):  # reboot-window FNW: excluded
            rows.append({"date": "2026-12-07",
                         "reason": "FIRE_NO_WITNESS", "game": "G1",
                         "ticker": "T", "reboot_window": True,
                         "ts": iso(now - timedelta(hours=1))})
        for _ in range(2):  # non-reboot FNW: trips (2/4 = 0.5)
            rows.append({"date": "2026-12-07",
                         "reason": "FIRE_NO_WITNESS", "game": "G1",
                         "ticker": "T", "reboot_window": False,
                         "ts": iso(now - timedelta(hours=1))})
        for _ in range(2):
            rows.append({"date": "2026-12-07", "reason": "FIRE",
                         "game": "G1", "ticker": "T",
                         "reboot_window": False,
                         "ts": iso(now - timedelta(hours=1)),
                         "verification": {"outcome": "VERIFIED"}})
        dec = self._decisions(tmp, rows)
        r = self._run_drift(tmp, dec, epoch)
        self.assertIn("INV-06 FIRE_NO_WITNESS trailing-3h share",
                      r.stdout, r.stdout)
        self.assertIn("2 reboot-window rows excluded", r.stdout)

    def test_feed_excludes_reboot_verified(self):
        """OPS-79/OPS-81: a VERIFIED row in a reboot window does not reach
        the executor feed (labeled in stats); an earlier healthy
        verified row for the same ticker survives."""
        from build_executor_feed import build_feed
        ver = {"outcome": "VERIFIED", "canary_refusal": None,
               "canary_contracts": 5, "verified_ask": 0.6,
               "canary_cost_usd": 3.0}
        rows = [
            {"date": "2026-12-07", "ticker": "TK-A", "side": "yes",
             "player": "P", "game": "G1", "strike": 10.5,
             "p_blend_side": 0.58, "reboot_window": False,
             "verification": dict(ver)},
            {"date": "2026-12-07", "ticker": "TK-A", "side": "yes",
             "player": "P", "game": "G1", "strike": 10.5,
             "p_blend_side": 0.62, "reboot_window": True,
             "verification": dict(ver)},
            {"date": "2026-12-07", "ticker": "TK-B", "side": "yes",
             "player": "P", "game": "G1", "strike": 11.5,
             "p_blend_side": 0.60, "reboot_window": False,
             "verification": dict(ver)},
        ]
        live, paper, stats = build_feed(rows, "2026-12-07")
        self.assertEqual(stats["matched"], 3)
        self.assertEqual(stats["reboot_window_excluded"], 1)
        self.assertEqual(sorted(r["ticker"] for r in live),
                         ["TK-A", "TK-B"])
        # TK-A trades at the healthy row's blend, not the reboot one
        tk_a = [r for r in live if r["ticker"] == "TK-A"][0]
        self.assertEqual(tk_a["p_blend_side"], 0.58)

    def test_desk_write_path_stamps_flag(self):
        """OPS-79/OPS-81 tripwire: the desk's fire-class write path stamps
        the reboot_window flag (regression guard for the desk edit)."""
        src = (DESK / "desk.py").read_text()
        self.assertIn('"reboot_window": reboot_window.in_reboot_window(now_t)',
                      src)


if __name__ == "__main__":
    unittest.main()
