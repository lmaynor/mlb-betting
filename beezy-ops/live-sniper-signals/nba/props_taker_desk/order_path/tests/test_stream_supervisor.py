"""Tests for stream_supervisor.py (OPS-87 Trim 2): the streaming
shadow must reproduce the batch path exactly — same typed feeds, same
manifest (modulo built_utc/builder), same dry-run verdicts, same
selection funnel — while submitting nothing and honoring the withhold
marker and the live-arm refusal."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import build_executor_feed as feed_mod
import stream_supervisor as ss
from config import PropExecConfig

DATE = "2026-12-04"


def make_row(*, ticker="KXNBAREB-26DEC04PHIATL-ATLLDORT0-4", date=DATE,
             side="yes", p_blend_side=0.60, canary_contracts=13,
             verified_ask=0.42, canary_cost_usd=5.46,
             player="Luguentz Dort", game="PHIATL", strike=3.5,
             ts="2026-12-04T20:00:00+00:00", outcome="VERIFIED",
             canary_refusal=None):
    return {
        "ticker": ticker, "date": date, "side": side,
        "reason": "FIRE_BLOCKED_EXPOSURE", "p_blend_side": p_blend_side,
        "player": player, "game": game, "strike": strike, "ts": ts,
        # The desk stamps this field at write time (OPS-79); an
        # explicit stamp wins over timestamp derivation, so a False
        # stamp is the production shape of a healthy row. Derivation
        # parity is covered by the real-data replay, not here.
        "reboot_window": False,
        "verification": {
            "outcome": outcome, "canary_refusal": canary_refusal,
            "verified_ask": verified_ask,
            "canary_contracts": canary_contracts,
            "canary_cost_usd": canary_cost_usd,
            "audit_id": "test-audit",
        },
    }


def write_decisions(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def batch_reference(decisions_path, date):
    counters = {"lines_scanned": 0}
    rows = list(feed_mod._iter_verified_rows(decisions_path, counters))
    _l, _p, stats = feed_mod.build_feed(rows, date)
    return stats


class StreamParityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="stream-shadow-test-")
        self.decisions = os.path.join(self.tmp, "decisions.jsonl")
        self.work = os.path.join(self.tmp, "work")

    def run_stream(self, rows, date=DATE):
        write_decisions(self.decisions, rows)
        shadow = ss.StreamShadow(self.decisions, self.work,
                                 {date}, PropExecConfig.load())
        shadow._read_new(rebuild=True)
        return shadow

    def stream_feed_rows(self, date, shard):
        name = (f"feed_live_v1_{date}.jsonl" if shard == "live"
                else f"feed_paper_v1_{date}.jsonl")
        path = os.path.join(self.work, "feeds", name)
        with open(path, encoding="utf-8") as f:
            return [json.loads(ln) for ln in f if ln.strip()]

    def test_live_row_matches_batch_and_would_submit(self):
        rows = [make_row()]
        shadow = self.run_stream(rows)
        stats = batch_reference(self.decisions, DATE)
        self.assertEqual(self.stream_feed_rows(DATE, "live"),
                         stats["typed_live"])
        self.assertEqual(self.stream_feed_rows(DATE, "paper"),
                         stats["typed_paper"])
        verdicts = shadow.verdicts[DATE]
        self.assertEqual(len(verdicts), 1)
        only = next(iter(verdicts.values()))
        self.assertEqual(only["verdict"], "WOULD_SUBMIT")
        self.assertEqual(only["ticker"], rows[0]["ticker"])

    def test_latest_verified_row_wins(self):
        early = make_row(verified_ask=0.42, canary_cost_usd=5.46,
                         ts="2026-12-04T20:00:00+00:00")
        late = make_row(verified_ask=0.40, canary_contracts=10,
                        canary_cost_usd=4.00,
                        ts="2026-12-04T21:00:00+00:00")
        shadow = self.run_stream([early, late])
        live = self.stream_feed_rows(DATE, "live")
        self.assertEqual(len(live), 1)
        self.assertEqual(live[0]["ask_side"], 0.40)
        self.assertEqual(live[0]["size_contracts"], 10)
        stats = batch_reference(self.decisions, DATE)
        self.assertEqual(live, stats["typed_live"])
        self.assertEqual(len(shadow.verdicts[DATE]), 1)

    def test_refused_and_unverified_rows_never_reach_feed(self):
        rows = [
            make_row(ticker="KXNBAREB-26DEC04PHIATL-ATLXA0-1",
                     canary_refusal="PANEL_BOOKS"),
            make_row(ticker="KXNBAREB-26DEC04PHIATL-ATLXB0-2",
                     outcome="ABORTED"),
            make_row(ticker="KXNBAREB-26DEC04PHIATL-ATLLDORT0-4"),
        ]
        self.run_stream(rows)
        live = self.stream_feed_rows(DATE, "live")
        self.assertEqual([r["ticker"] for r in live],
                         ["KXNBAREB-26DEC04PHIATL-ATLLDORT0-4"])
        stats = batch_reference(self.decisions, DATE)
        self.assertEqual(live, stats["typed_live"])

    def test_middle_shard_goes_to_paper_only(self):
        rows = [make_row(p_blend_side=0.50)]
        shadow = self.run_stream(rows)
        self.assertEqual(self.stream_feed_rows(DATE, "live"), [])
        self.assertEqual(len(self.stream_feed_rows(DATE, "paper")), 1)
        self.assertEqual(shadow.verdicts[DATE], {})

    def test_preflight_refusal_parity_over_entry_cap(self):
        # Six live rows breach max_entries_per_slate=5 at INV-07
        # pre-flight: the whole slate is refused, batch and stream
        # alike (the stream records PREFLIGHT_REFUSED, no verdicts).
        rows = [make_row(
            ticker=f"KXNBAREB-26DEC04PHIATL-ATL{i}P{i}-1",
            player=f"Player {i}") for i in range(6)]
        shadow = self.run_stream(rows)
        self.assertIn(DATE, shadow.slate_refused)
        self.assertEqual(shadow.verdicts.get(DATE), {})

    def test_preflight_refusal_over_market_cap(self):
        # 30 contracts x $0.42 = $12.60 > $10 per-market cap: INV-07
        # pre-flight refuses the whole feed before any verdict, on
        # the stream exactly as on the batch path.
        rows = [make_row(canary_contracts=30, canary_cost_usd=12.60)]
        shadow = self.run_stream(rows)
        self.assertIn(DATE, shadow.slate_refused)
        self.assertEqual(shadow.verdicts.get(DATE), {})

    def test_bad_decision_verdict(self):
        # A row pre-flight accepts (it does not check `side`) but
        # intent construction refuses: verdict REFUSED/BAD_DECISION.
        rows = [make_row(side="maybe")]
        shadow = self.run_stream(rows)
        verdicts = shadow.verdicts[DATE]
        self.assertEqual(len(verdicts), 1)
        only = next(iter(verdicts.values()))
        self.assertEqual(only["verdict"], "REFUSED")
        self.assertEqual(only["reason"], "BAD_DECISION")

    def test_withhold_marker_halts(self):
        os.makedirs(os.path.join(self.work, "feeds"), exist_ok=True)
        with open(os.path.join(self.work, "feeds",
                               f"withhold_{DATE}.json"), "w") as f:
            json.dump({"reason": "test withhold"}, f)
        shadow = self.run_stream([make_row()])
        self.assertIn(DATE, shadow.halted)
        self.assertFalse(os.path.exists(
            os.path.join(self.work, "feeds", f"feed_live_v1_{DATE}.jsonl")))

    def test_reboot_window_stamped_row_excluded(self):
        row = make_row()
        row["reboot_window"] = True
        self.run_stream([row])
        self.assertEqual(self.stream_feed_rows(DATE, "live"), [])
        stats = batch_reference(self.decisions, DATE)
        self.assertEqual(stats["typed_live"], [])
        self.assertEqual(stats["reboot_window_excluded"], 1)

    def test_snapshot_passes_real_preflight(self):
        import preflight
        self.run_stream([make_row()])
        path = os.path.join(self.work, "feeds",
                            f"feed_live_v1_{DATE}.jsonl")
        rows, manifest = preflight.load_typed_feed(
            path, DATE, PropExecConfig.load())
        self.assertEqual(len(rows), 1)
        self.assertEqual(manifest["shard"], "live")


if __name__ == "__main__":
    unittest.main()
