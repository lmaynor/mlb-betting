"""Canary caps: each cap refuses with its named reason, sizes are
never trimmed, and a within-caps order passes. Cap math binds
contracts x limit price (the cash the order commits)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import ledger as ledger_mod
import orders
from config import PropExecConfig
from ledger import SlateLedger, check_caps

CFG = PropExecConfig()
DATE = "2026-11-28"


def fire(contracts, ask, ticker="KXNBAREB-26NOV28BKNCHA-X-6"):
    return orders.intent_from_fire({
        "reason": "FIRE", "ticker": ticker, "side": "yes",
        "ask_side": ask, "size_contracts": contracts, "date": DATE})


def seeded(entries=0, stake=0.0, pnl=0.0):
    led = SlateLedger()
    led.state[DATE] = {"entries": entries, "stake_usd": stake,
                       "coids": [], "tickers": [], "day_pnl_usd": pnl}
    return led


class TestCaps(unittest.TestCase):
    def test_within_caps_passes(self):
        self.assertIsNone(check_caps(fire(18, 0.54), SlateLedger(),
                                     CFG, kill_active=False))

    def test_per_market_cap(self):
        # 30 x 0.50 = $15.00 > $10
        self.assertEqual(check_caps(fire(30, 0.50), SlateLedger(),
                                    CFG, kill_active=False),
                         ledger_mod.CAP_PER_MARKET_USD)

    def test_per_market_boundary_passes(self):
        # exactly $10.00 is allowed (cap is a maximum, not a target)
        self.assertIsNone(check_caps(fire(25, 0.40), SlateLedger(),
                                     CFG, kill_active=False))

    def test_entries_cap(self):
        led = seeded(entries=CFG.max_entries_per_slate, stake=5.0)
        self.assertEqual(check_caps(fire(4, 0.50), led, CFG,
                                    kill_active=False),
                         ledger_mod.CAP_ENTRIES_PER_SLATE)

    def test_slate_stake_cap(self):
        led = seeded(entries=1, stake=35.0)
        # 35.00 + 9.72 = 44.72 > 40.00
        self.assertEqual(check_caps(fire(18, 0.54), led, CFG,
                                    kill_active=False),
                         ledger_mod.CAP_SLATE_STAKE_USD)

    def test_daily_loss_halt(self):
        led = seeded(pnl=-CFG.daily_loss_halt_usd)
        self.assertEqual(check_caps(fire(4, 0.50), led, CFG,
                                    kill_active=False),
                         ledger_mod.HALT_DAILY_LOSS)

    def test_daily_loss_just_above_halt_passes(self):
        led = seeded(pnl=-CFG.daily_loss_halt_usd + 0.01)
        self.assertIsNone(check_caps(fire(4, 0.50), led, CFG,
                                     kill_active=False))

    def test_kill_switch_refuses_first(self):
        # kill outranks even a cap breach: the reason must be the kill
        self.assertEqual(check_caps(fire(30, 0.50), SlateLedger(),
                                    CFG, kill_active=True),
                         ledger_mod.KILL_SWITCH)

    def test_record_submission_accumulates(self):
        led = SlateLedger()
        led.record_submission(fire(18, 0.54))
        led.record_submission(fire(25, 0.40,
                                   ticker="KXNBAREB-26NOV28BKNCHA-Z-4"))
        d = led.day(DATE)
        self.assertEqual(d["entries"], 2)
        self.assertAlmostEqual(d["stake_usd"], 19.72)
        self.assertEqual(len(led.known_coids()), 2)
        self.assertEqual(len(led.known_tickers()), 2)


if __name__ == "__main__":
    unittest.main()
