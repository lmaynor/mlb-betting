"""The live lock: config.live_armed() is True ONLY when NBA_EXEC_LIVE=1
AND KALSHI_PROD_QUOTES_ARMED=1 AND LIVE.LOCK is absent. The shipped
default state (lock present, no env) must be locked."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfgmod

LOCK = os.path.join(tempfile.gettempdir(), "nba_exec_test.LIVE.LOCK")
KILL = os.path.join(tempfile.gettempdir(), "nba_exec_test.KILL")
BOTH = {"NBA_EXEC_LIVE": "1", "KALSHI_PROD_QUOTES_ARMED": "1"}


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

    def test_exec_live_alone_blocks(self):
        self.assertFalse(armed({"NBA_EXEC_LIVE": "1"}, lock_exists=False))

    def test_quotes_armed_alone_blocks(self):
        self.assertFalse(armed({"KALSHI_PROD_QUOTES_ARMED": "1"},
                               lock_exists=False))

    def test_wrong_values_block(self):
        self.assertFalse(armed({"NBA_EXEC_LIVE": "true",
                                "KALSHI_PROD_QUOTES_ARMED": "1"},
                               lock_exists=False))
        self.assertFalse(armed({"NBA_EXEC_LIVE": "1",
                                "KALSHI_PROD_QUOTES_ARMED": "yes"},
                               lock_exists=False))

    def test_shipped_default_is_locked(self):
        # the build ships LIVE.LOCK in the executor directory
        self.assertTrue(os.path.exists(cfgmod.LOCK_PATH))
        self.assertFalse(cfgmod.live_armed(env={}))


class TestKillSwitch(unittest.TestCase):
    def tearDown(self):
        if os.path.exists(KILL):
            os.remove(KILL)

    def test_kill_file(self):
        self.assertFalse(cfgmod.kill_switch_active(KILL))
        open(KILL, "w").write("x")
        self.assertTrue(cfgmod.kill_switch_active(KILL))


class TestParityConfig(unittest.TestCase):
    def test_parity_load_disables_live_only_rules(self):
        import json
        p = os.path.join(tempfile.gettempdir(), "nba_exec_test_cfg.json")
        with open(p, "w") as f:
            json.dump({"parity_mode": True}, f)
        try:
            cfg = cfgmod.ExecutorConfig.load(p)
        finally:
            os.remove(p)
        self.assertTrue(cfg.parity_mode)
        self.assertFalse(cfg.adverse_stop_enabled)
        self.assertFalse(cfg.canary_enabled)
        self.assertGreaterEqual(cfg.max_entries_per_day, 10 ** 9)


if __name__ == "__main__":
    unittest.main()
