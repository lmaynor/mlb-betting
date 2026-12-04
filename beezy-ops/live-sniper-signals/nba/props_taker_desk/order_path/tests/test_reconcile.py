"""Reconciliation + venue-truth parsing, against a fabricated
account (no network, no real client).

Reconciliation rule under test: every nonzero KXNBAREB position and
every resting KXNBAREB order must be explained by the ledger (a
ticker we submitted to / a coid we issued). Anything unexplained
halts. Non-prop positions are out of scope and ignored.

The fills check reuses the executor's strict parser shape — the
venue payload carries count_fp / yes_price_dollars /
no_price_dollars and NEITHER of the babysitter's keys (count /
yes_price); a buy-NO fill must summarize at the NO price."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import orders
import prop_venue
from config import PropExecConfig
from ledger import SlateLedger

TK_OURS = "KXNBAREB-26NOV28BKNCHA-BKNJRANDLE30-6"
TK_OTHER = "KXNBAREB-26NOV28BKNCHA-CHASJAMES4-4"


class FakeClient:
    """Fabricated venue account. Records writes; serves reads from
    the fabricated state."""

    def __init__(self, positions=None, resting=None, fills=None):
        self._positions = positions or []
        self._resting = resting or []
        self._fills = fills or []
        self.cancels = []

    def market_positions(self):
        return self._positions

    def get_orders(self, ticker=None, status=None):
        out = self._resting
        if ticker:
            out = [o for o in out if o.get("ticker") == ticker]
        return out

    def get_fills(self, ticker=None, order_id=None, min_ts=None):
        out = self._fills
        if order_id:
            out = [f for f in out if f.get("order_id") == order_id]
        return out

    def get_market(self, ticker):
        return {"exchange_index": 0}

    def cancel_order(self, order_id, ticker=None):
        self.cancels.append(order_id)
        self._resting = [o for o in self._resting
                         if o.get("order_id") != order_id]
        return {"reduced_by_fp": "0.00"}


def venue_for(client):
    return prop_venue.PropVenue(lambda rebuild=False: client,
                                PropExecConfig(), log=lambda m: None,
                                armed_check=lambda: False)


def ledger_with_our_trade():
    led = SlateLedger()
    led.record_submission(orders.intent_from_fire({
        "reason": "FIRE", "ticker": TK_OURS, "side": "yes",
        "ask_side": 0.54, "size_contracts": 18, "date": "2026-11-28"}))
    return led


class TestReconcile(unittest.TestCase):
    def test_clean_account_passes(self):
        led = ledger_with_our_trade()
        coid = next(iter(led.known_coids()))
        client = FakeClient(
            positions=[{"ticker": TK_OURS, "position_fp": "18.00"},
                       {"ticker": "KXNBAGAME-X-TOR",
                        "position_fp": "5.00"}],      # not a prop: ignored
            resting=[{"order_id": "o1", "ticker": TK_OURS,
                      "client_order_id": coid, "status": "resting"}])
        res = venue_for(client).reconcile(led)
        self.assertTrue(res.ok)
        self.assertEqual(res.unexplained_positions, {})
        self.assertEqual(res.unexplained_orders, [])

    def test_unexplained_position_halts(self):
        led = ledger_with_our_trade()
        client = FakeClient(
            positions=[{"ticker": TK_OURS, "position_fp": "18.00"},
                       {"ticker": TK_OTHER, "position_fp": "40.00"}])
        res = venue_for(client).reconcile(led)
        self.assertFalse(res.ok)
        self.assertEqual(res.unexplained_positions, {TK_OTHER: 40.0})

    def test_unexplained_resting_order_halts(self):
        led = ledger_with_our_trade()
        client = FakeClient(
            resting=[{"order_id": "oX", "ticker": TK_OTHER,
                      "client_order_id": "someone-elses-order",
                      "status": "resting"}])
        res = venue_for(client).reconcile(led)
        self.assertFalse(res.ok)
        self.assertEqual(len(res.unexplained_orders), 1)
        self.assertEqual(res.unexplained_orders[0]["order_id"], "oX")

    def test_flat_account_passes(self):
        res = venue_for(FakeClient()).reconcile(SlateLedger())
        self.assertTrue(res.ok)


class TestVenueTruthParsing(unittest.TestCase):
    FILL_NO = {"fill_id": "f1", "order_id": "o1", "ticker": TK_OURS,
               "action": "buy", "side": "no", "count_fp": "10.00",
               "yes_price_dollars": "0.5400",
               "no_price_dollars": "0.4600", "fee_cost": "0.1680",
               "ts": 1795906800, "is_taker": True}

    def test_buy_no_fill_summarizes_at_no_price(self):
        import fills as exec_fills
        parsed = exec_fills.parse_fills([self.FILL_NO])
        s = exec_fills.summarize_fills(parsed, action="buy",
                                       side="no")
        self.assertEqual(s["contracts"], 10.0)
        self.assertAlmostEqual(s["vwap"], 0.46)
        self.assertAlmostEqual(s["fees"], 0.168)

    def test_babysitter_keys_absent(self):
        self.assertNotIn("count", self.FILL_NO)
        self.assertNotIn("yes_price", self.FILL_NO)


class TestCancel(unittest.TestCase):
    def test_cancel_confirms_from_venue_reads(self):
        client = FakeClient(
            resting=[{"order_id": "o1", "ticker": TK_OURS,
                      "client_order_id": "kxreb-x",
                      "status": "resting"}])
        out = venue_for(client).cancel("o1", TK_OURS)
        self.assertEqual(client.cancels, ["o1"])
        self.assertFalse(out["still_resting"])


if __name__ == "__main__":
    unittest.main()
