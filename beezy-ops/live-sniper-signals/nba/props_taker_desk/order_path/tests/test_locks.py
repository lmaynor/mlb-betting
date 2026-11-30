"""The live lock: live_armed() is True ONLY when PROP_EXEC_LIVE=1
AND KALSHI_PROD_QUOTES_ARMED=1 AND LIVE.LOCK is absent. The shipped
default state (lock present in this package, no env) must be locked,
live submission must be unreachable in that state, and the CLI must
refuse live mode before constructing anything."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import config as cfgmod
import prop_venue

LOCK = os.path.join(tempfile.gettempdir(), "prop_exec_test.LIVE.LOCK")
KILL = os.path.join(tempfile.gettempdir(), "prop_exec_test.KILL")
BOTH = {"PROP_EXEC_LIVE": "1", "KALSHI_PROD_QUOTES_ARMED": "1"}


def armed(env, lock_exists):
    if lock_exists:
        open(LOCK, "w").write("x")
    elif os.path.exists(LOCK):
        os.remove(LOCK)
    return cfgmod.live_armed(env=env, lock_path=LOCK)


class TestLockTruthTable(unittest.TestCase):
    def tearDown(self):
        for p in (LOCK, KILL):
            if os.path.exists(p):
                os.remove(p)

    def test_all_three_conditions_arm(self):
        self.assertTrue(armed(BOTH, lock_exists=False))

    def test_lock_present_blocks(self):
        self.assertFalse(armed(BOTH, lock_exists=True))

    def test_no_env_blocks(self):
        self.assertFalse(armed({}, lock_exists=False))

    def test_prop_live_alone_blocks(self):
        self.assertFalse(armed({"PROP_EXEC_LIVE": "1"},
                               lock_exists=False))

    def test_quotes_armed_alone_blocks(self):
        self.assertFalse(armed({"KALSHI_PROD_QUOTES_ARMED": "1"},
                               lock_exists=False))

    def test_wrong_values_block(self):
        self.assertFalse(armed({"PROP_EXEC_LIVE": "true",
                                "KALSHI_PROD_QUOTES_ARMED": "1"},
                               lock_exists=False))
        self.assertFalse(armed({"PROP_EXEC_LIVE": "1",
                                "KALSHI_PROD_QUOTES_ARMED": "yes"},
                               lock_exists=False))

    def test_shipped_default_is_locked(self):
        # the build ships LIVE.LOCK in the order_path directory
        self.assertTrue(os.path.exists(cfgmod.LOCK_PATH))
        self.assertFalse(cfgmod.live_armed(env={}))

    def test_kill_file(self):
        self.assertFalse(cfgmod.kill_switch_active(KILL))
        open(KILL, "w").write("x")
        self.assertTrue(cfgmod.kill_switch_active(KILL))


class TestSubmissionUnreachableShipped(unittest.TestCase):
    def test_venue_submit_raises_before_any_client(self):
        def exploding_factory(rebuild=False):
            raise AssertionError("client factory must never be "
                                 "called while unarmed")
        ven = prop_venue.PropVenue(
            exploding_factory, cfgmod.PropExecConfig(),
            log=lambda m: None, armed_check=lambda: False)
        import orders
        row = {"reason": "FIRE", "ticker": "KXNBAREB-26NOV28X-Y-6",
               "side": "yes", "ask_side": 0.50, "size_contracts": 4,
               "date": "2026-11-28"}
        intent = orders.intent_from_fire(row)
        with self.assertRaises(prop_venue.NotArmedError):
            ven.submit_limit(intent)

    def test_cli_live_mode_refused_in_shipped_state(self):
        tmp = tempfile.mkdtemp()
        dec = os.path.join(tmp, "decisions.jsonl")
        with open(dec, "w") as f:
            f.write(json.dumps(
                {"reason": "FIRE", "ticker": "KXNBAREB-26NOV28X-Y-6",
                 "side": "yes", "ask_side": 0.50, "size_contracts": 4,
                 "date": "2026-11-28"}) + "\n")
        env = {k: v for k, v in os.environ.items()
               if k not in ("PROP_EXEC_LIVE",
                            "KALSHI_PROD_QUOTES_ARMED")}
        orders_f = os.path.join(PKG, "prop_exec_orders.jsonl")
        before = open(orders_f, "rb").read() \
            if os.path.exists(orders_f) else None
        r = subprocess.run(
            [sys.executable,
             os.path.join(PKG, "prop_executor.py"),
             "--decisions", dec, "--mode", "live"],
            capture_output=True, text=True, env=env, cwd=PKG)
        self.assertEqual(r.returncode, 2)
        self.assertIn("REFUSED", r.stdout)
        after = open(orders_f, "rb").read() \
            if os.path.exists(orders_f) else None
        self.assertEqual(before, after)   # nothing was recorded/sent


if __name__ == "__main__":
    unittest.main()
