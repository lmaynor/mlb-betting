"""Engine gate + stop tests against the real engine API
(ingest_book_row / on_signal / check_pending_fill via book rows),
on the TapeBackend (desk-mirror semantics)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfgmod
from backends import TapeBackend
from engine import Engine
from fair import FairQuote, FairSource

T0 = 1_700_000_000.0
EV = "KXNBAGAME-26NOV29TEST"
TK = EV + "-AAA"
GAMES = {"G1": {"code": "TEST", "ev": EV, "home": "AAA", "away": "BBB"}}


class StubFair(FairSource):
    """Fixed-fair source: every qualifying play quotes `fair`."""
    name = "stub"

    def __init__(self, fair=0.60):
        self._fair = fair

    def evaluate(self, ctx):
        return FairQuote(side="home", fair=self._fair, dwp_c=10.0,
                         wp_pre=0.50,
                         wp_post=0.60 if self._fair else 0.50)

    def anchor_of(self, gid, side):
        return 0.50


def book(t, yb=0.46, ysz=600, nb=0.53, nsz=600):
    """Book row in Kalshi tape shape. YES ask = 1 - best NO bid;
    ask rung contracts = size at the best NO bid rung."""
    return {"series": "KXNBAGAME", "tk": TK, "t": t,
            "ob": {"yes_dollars": [[yb, ysz]],
                   "no_dollars": [[nb, nsz]]}}


def play(pid, t):
    return {"play_id": pid, "t": t, "clock": "6:00", "type": "Jump Shot",
            "text": "stub play"}


class Harness:
    def __init__(self, parity=True, fair=0.60, witness=None, **cfgkw):
        cfg = cfgmod.ExecutorConfig(**cfgkw)
        if parity:
            cfg.adverse_stop_enabled = False
            cfg.canary_enabled = False
            cfg.max_entries_per_day = 10 ** 9
            cfg.daily_loss_halt_usd = 10 ** 9
        cfg.parity_mode = parity
        self.records = []
        self.eng = Engine(
            GAMES, StubFair(fair), cfg, TapeBackend(),
            lambda kind, row: self.records.append((kind, row)),
            lambda *a: None,
            now_fn=lambda: T0, session_start=T0 - 1000,
            witness=witness)
        self.g = self.eng.games["G1"]

    def signal(self, pid, t, fair=0.60):
        q = FairQuote(side="home", fair=fair, dwp_c=10.0,
                      wp_pre=0.50, wp_post=0.60)
        self.eng.on_signal(self.g, play(pid, t), 3, q)

    def enter_and_fill(self, pid, t):
        self.eng.ingest_book_row(book(t))
        self.signal(pid, t)
        self.eng.ingest_book_row(book(t + 3))

    def trades(self):
        return [r for k, r in self.records if k == "trade"]

    def skips(self):
        out = {}
        for k, r in self.records:
            if k == "signal" and r.get("decision") == "SKIP":
                out[r["reason"]] = out.get(r["reason"], 0) + 1
        return out


class TestGates(unittest.TestCase):
    def test_price_band(self):
        h = Harness()
        h.eng.ingest_book_row(book(T0, yb=0.93, nb=0.05))  # ask 0.95
        h.signal("p1", T0)
        self.assertEqual(h.skips().get("PRICE_BAND"), 1)

    def test_depth(self):
        h = Harness()
        h.eng.ingest_book_row(book(T0, nsz=10))  # depth 0.47*10 = $4.70
        h.signal("p1", T0)
        self.assertEqual(h.skips().get("DEPTH"), 1)

    def test_not_stale(self):
        h = Harness()
        # ask = 1-0.41 = 0.59, only 1c under the 0.60 fair
        h.eng.ingest_book_row(book(T0, yb=0.58, nb=0.41, nsz=1000))
        h.signal("p1", T0)
        self.assertEqual(h.skips().get("NOT_STALE"), 1)

    def test_no_book(self):
        h = Harness()
        h.signal("p1", T0)
        self.assertEqual(h.skips().get("NO_BOOK"), 1)

    def test_no_anchor(self):
        h = Harness()
        h.eng.ingest_book_row(book(T0))
        h.signal("p1", T0, fair=None)
        self.assertEqual(h.skips().get("NO_ANCHOR"), 1)

    def test_fill_pending_then_position_open(self):
        h = Harness()
        h.eng.ingest_book_row(book(T0))
        h.signal("p1", T0)
        h.signal("p2", T0 + 1)          # fill still pending
        self.assertEqual(h.skips().get("FILL_PENDING"), 1)
        h.eng.ingest_book_row(book(T0 + 3))   # fills p1
        self.assertIn("G1", h.eng.positions)
        h.signal("p3", T0 + 4)
        self.assertEqual(h.skips().get("POSITION_OPEN"), 1)

    def test_max_per_game(self):
        h = Harness()
        for i in range(3):
            t = T0 + i * 1000
            h.enter_and_fill(f"p{i}", t)
            h.eng.ingest_book_row(book(t + 200, yb=0.44, nb=0.55))
            self.assertNotIn("G1", h.eng.positions)
        h.eng.ingest_book_row(book(T0 + 3000))
        h.signal("p4", T0 + 3000)
        self.assertEqual(h.skips().get("MAX_PER_GAME"), 1)

    def test_day_cap_live_config(self):
        h = Harness(parity=False, max_entries_per_day=1)
        h.enter_and_fill("p1", T0)
        h.eng.ingest_book_row(book(T0 + 200, yb=0.44, nb=0.55))
        h.eng.ingest_book_row(book(T0 + 1000))
        h.signal("p2", T0 + 1000)
        self.assertEqual(h.skips().get("DAY_CAP"), 1)


class TestStopsAndFills(unittest.TestCase):
    def test_time_stop_pnl(self):
        h = Harness()
        h.enter_and_fill("p1", T0)
        pos = h.eng.positions["G1"]
        self.assertEqual(pos["contracts"], 21)
        self.assertAlmostEqual(pos["entry_price"], 0.47, places=9)
        h.eng.ingest_book_row(book(T0 + 3 + 121, yb=0.44, nb=0.55))
        tr = h.trades()[0]
        self.assertEqual(tr["exit_kind"], "TIME_STOP")
        # 21*(0.44-0.47) - 0.37 entry fee - 0.37 exit fee = -1.37
        self.assertAlmostEqual(tr["pnl_usd"], -1.37, places=4)
        self.assertEqual(h.eng.counters["exits_time_stop"], 1)

    def test_no_fill_converged(self):
        h = Harness()
        h.eng.ingest_book_row(book(T0))
        h.signal("p1", T0)
        # at +3s the ask has converged to the fair (0.60)
        h.eng.ingest_book_row(book(T0 + 3, yb=0.59, nb=0.40))
        self.assertEqual(h.eng.counters["no_fill_converged"], 1)
        self.assertNotIn("G1", h.eng.positions)
        self.assertEqual(h.trades(), [])

    def test_adverse_stop_live_only(self):
        # parity: no adverse stop (the desk never had one)
        h = Harness(parity=True)
        h.enter_and_fill("p1", T0)
        h.eng.ingest_book_row(book(T0 + 33, yb=0.36, nb=0.63))
        self.assertIn("G1", h.eng.positions)
        # live config: bid 0.36 vs entry 0.47 = -11c <= -8c -> stop
        h2 = Harness(parity=False)
        h2.enter_and_fill("p1", T0)
        h2.eng.ingest_book_row(book(T0 + 33, yb=0.36, nb=0.63))
        tr = h2.trades()[0]
        self.assertEqual(tr["exit_kind"], "ADVERSE_STOP")
        self.assertEqual(h2.eng.counters["exits_adverse_stop"], 1)

    def test_settlement(self):
        h = Harness()
        h.enter_and_fill("p1", T0)
        h.eng.ingest_espn_row({"gid": "G1", "kind": "scoreboard",
                               "state": "post", "hs": 110, "as": 100,
                               "t": T0 + 3000})
        tr = h.trades()[0]
        self.assertEqual(tr["exit_kind"], "SETTLEMENT")
        # 21*(1.00-0.47) - 0.37 = 10.76
        self.assertAlmostEqual(tr["pnl_usd"], 10.76, places=4)


class FakeWitness:
    def __init__(self, price, t_recv):
        self._price = price
        self._t_recv = t_recv

    def at(self, tk, t):
        return (self._price, self._t_recv, self._t_recv - 0.1)

    def ingest_record(self, r):
        pass


class TestWitness(unittest.TestCase):
    def test_witness_veto(self):
        # tape says TAKEN (ask 0.47 vs fair 0.60); the fresher
        # witness already shows the ask at the fair -> veto
        w = FakeWitness(0.60, T0 + 0.5)
        h = Harness(witness=w)
        h.eng.cfg.shadow_witness = True
        h.eng.ingest_book_row(book(T0))
        h.signal("p1", T0 + 1)
        self.assertEqual(h.skips().get("WITNESS_VETO"), 1)
        self.assertEqual(h.eng.counters.get("witness_vetoes"), 1)
        views = [r for k, r in h.records
                 if k == "signal" and r.get("kind") == "witness_view"]
        self.assertEqual(len(views), 1)
        self.assertEqual(views[0]["tape"]["decision"], "TAKEN")
        self.assertEqual(views[0]["witness"]["decision"], "SKIP")
        self.assertTrue(views[0]["changed"])

    def test_witness_promote(self):
        # tape ask 0.59 is NOT_STALE; fresher witness shows 0.47
        w = FakeWitness(0.47, T0 + 0.5)
        h = Harness(witness=w)
        h.eng.cfg.shadow_witness = True
        h.eng.ingest_book_row(book(T0, yb=0.58, nb=0.41, nsz=1000))
        h.signal("p1", T0 + 1)
        self.assertEqual(h.eng.counters.get("witness_promotes"), 1)
        self.assertEqual(len(h.eng.pending), 1)   # entry proceeded

    def test_witness_stale_does_not_govern(self):
        # witness older than the tape touch: tape governs, no veto
        w = FakeWitness(0.60, T0 - 10)
        h = Harness(witness=w)
        h.eng.cfg.shadow_witness = True
        h.eng.ingest_book_row(book(T0))
        h.signal("p1", T0 + 1)
        self.assertEqual(len(h.eng.pending), 1)
        self.assertNotIn("WITNESS_VETO", h.skips())


if __name__ == "__main__":
    unittest.main()
