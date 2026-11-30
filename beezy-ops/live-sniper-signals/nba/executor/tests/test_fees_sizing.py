"""Fee math + sizing, pinned to the paper desk's booked values from
the Nov 29, 2026 trades (nba_paper_trades.jsonl)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fees


class TestFees(unittest.TestCase):
    def test_desk_booked_entry_fees(self):
        # (contracts, price, desk entry_fee) from tonight's 8 trades
        cases = [(21, 0.47, 0.37), (14, 0.67, 0.22), (18, 0.55, 0.32),
                 (20, 0.50, 0.35), (13, 0.74, 0.18), (15, 0.64, 0.25),
                 (18, 0.55, 0.32), (16, 0.60, 0.27)]
        for c, p, want in cases:
            self.assertAlmostEqual(fees.fee_total(c, p), want, places=9,
                                   msg=f"{c}@{p}")

    def test_desk_booked_exit_fees(self):
        cases = [(21, 0.44, 0.37), (14, 0.56, 0.25), (20, 0.83, 0.20),
                 (13, 0.71, 0.19), (16, 0.42, 0.28)]
        for c, p, want in cases:
            self.assertAlmostEqual(fees.fee_total(c, p), want, places=9,
                                   msg=f"{c}@{p}")

    def test_fee_edges(self):
        self.assertEqual(fees.fee_total(0, 0.5), 0.0)
        self.assertEqual(fees.fee_total(10, 0.0), 0.0)
        self.assertEqual(fees.fee_total(10, 1.0), 0.0)
        # rounds UP to the cent: raw 0.3621 -> 0.37
        self.assertEqual(fees.fee_total(21, 0.47), 0.37)

    def test_roundtrip_fee_c(self):
        # at 47c: fee_total(1) = ceil(0.07*0.47*0.53*100)/100 = 0.02
        self.assertAlmostEqual(fees.roundtrip_fee_c(0.47), 4.0)


class TestSizing(unittest.TestCase):
    def test_desk_sizes(self):
        # desk fills: notional $10, depth >= $250 in all these cases
        self.assertEqual(fees.contracts_for(10.0, 0.47, 300.0), 21)
        self.assertEqual(fees.contracts_for(10.0, 0.67, 300.0), 14)
        self.assertEqual(fees.contracts_for(10.0, 0.74, 300.0), 13)
        self.assertEqual(fees.contracts_for(10.0, 0.60, 300.0), 16)

    def test_depth_limited(self):
        # $100 depth at 50c -> 200 contracts by depth, 20 by notional
        self.assertEqual(fees.contracts_for(10.0, 0.50, 100.0), 20)
        # $5 depth at 50c -> 10 contracts (depth binds)
        self.assertEqual(fees.contracts_for(10.0, 0.50, 5.0), 10)

    def test_cap_and_zero(self):
        self.assertEqual(
            fees.contracts_for(10.0, 0.20, 1000.0, contracts_cap=3), 3)
        self.assertEqual(fees.contracts_for(10.0, 0.0, 100.0), 0)
        self.assertEqual(fees.contracts_for(10.0, 0.50, 0.40), 0)


if __name__ == "__main__":
    unittest.main()
