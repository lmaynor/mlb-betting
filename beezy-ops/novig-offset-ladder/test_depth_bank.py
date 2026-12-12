"""Tests for depth_bank (OPS-191): depth-at-price rows and trade prints."""
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.expanduser("~/workspace/mlb-betting-mak03"))

import depth_bank as db
from ev.novig.client import Book

NOW = datetime(2026, 12, 11, 18, 0, tzinfo=timezone.utc)


def make_book():
    # Over bids: 0.50 x100, 0.48 x41 (our quote price), 0.47 x13, 0.45 x203
    # Under bids: 0.49 x77, 0.51 x5  -> Over asks: 0.51 x77, 0.49 x5 (cheapest first after sort in asks())
    orders = {
        "over1": [{"price": "0.50", "qty": 100}, {"price": "0.48", "qty": 41},
                  {"price": "0.47", "qty": 13}, {"price": "0.45", "qty": 203}],
        "under1": [{"price": "0.49", "qty": 77}, {"price": "0.51", "qty": 5}],
    }
    return Book.from_response({"marketId": "m1", "orders": orders, "seq": 42}, NOW.timestamp())


def test_depth_row_queue_ahead_at_quote_price():
    row = db.build_depth_row(order_id="o1", rung="rung_2c", side="yes", quote_price=0.48,
                             book=make_book(), over_id="over1", under_id="under1",
                             poll_ts=NOW, phase="post")
    assert row["qty_better"] == 100          # only the 0.50 level rests above our 0.48
    assert row["qty_at_quote"] == 41         # displayed size at our exact price
    assert row["qty_ahead_l2"] == 141        # Monte L2: behind the whole level
    assert row["best_bid_milli"] == 500 and row["best_bid_qty"] == 100
    assert row["seq"] == 42 and row["depth_id"] == "o1:42"
    assert row["market_id"] == "m1" and row["phase"] == "post"


def test_depth_row_below_bands_and_asks():
    row = db.build_depth_row(order_id="o1", rung="rung_2c", side="yes", quote_price=0.48,
                             book=make_book(), over_id="over1", under_id="under1",
                             poll_ts=NOW, phase="poll")
    # below our price: 0.47 (13) is within 1c; 0.45 (203) joins at 3c band only
    assert row["qty_within_1c_below"] == 13
    assert row["qty_within_2c_below"] == 13
    assert row["qty_within_3c_below"] == 216
    # asks are complements of Under bids, cheapest first: 1-0.51=0.49 x5, 1-0.49=0.51 x77
    assert row["best_ask_milli"] == 490 and row["best_ask_qty"] == 5
    assert row["n_bid_levels"] == 4 and row["n_ask_levels"] == 2


def test_depth_row_no_side_swaps_outcomes():
    row = db.build_depth_row(order_id="o2", rung="rung_1c", side="no", quote_price=0.49,
                             book=make_book(), over_id="over1", under_id="under1",
                             poll_ts=NOW, phase="post")
    # our ladder is now the Under bids: 0.51 x5 above our 0.49, 0.49 x77 at it
    assert row["qty_better"] == 5 and row["qty_at_quote"] == 77 and row["qty_ahead_l2"] == 82


def test_depth_row_empty_book_and_no_quote_price():
    book = Book.from_response({"marketId": "m2", "orders": {}, "seq": 0}, NOW.timestamp())
    row = db.build_depth_row(order_id="o3", rung=None, side="yes", quote_price=None,
                             book=book, over_id="a", under_id="b", poll_ts=NOW, phase="poll")
    assert row["qty_ahead_l2"] == 0 and row["best_bid_milli"] is None
    assert row["depth_id"].startswith("o3:2026-12-11")  # seq 0 falls back to timestamp id


def test_print_rows_from_venue_fills():
    fills = [{"id": "f1", "qty": 500, "cost": 240.0, "createdAt": "2026-12-11T18:01:00Z"},
             {"qty": 300, "cost": 144.0},
             {"qty": 0, "cost": 0.0}]
    rows = db.build_print_rows(order_id="o1", client_id="c1", rung="rung_2c",
                               fills=fills, detected_ts=NOW)
    assert len(rows) == 2  # zero-qty record dropped
    assert rows[0]["print_id"] == "o1:f1" and rows[0]["price"] == 0.48
    assert rows[0]["ts"] == "2026-12-11T18:01:00Z"
    assert rows[1]["venue_fill_id"].startswith("h") and rows[1]["qty_units"] == 300
    assert rows[1]["ts"] == rows[1]["detected_ts"]  # no venue ts -> detection time, labeled


def test_market_print_rows_from_public_trades():
    trades = [{"tradeId": "t1", "takeId": "k1", "outcomeId": "over1", "price": "0.415",
               "qty": 7597, "ts": 1797039635177},
              {"tradeId": "t2", "takeId": "k2", "outcomeId": "under1", "price": "0.58",
               "qty": 100, "ts": 1797039636000},
              {"tradeId": "", "qty": 5, "ts": 1797039636000}]
    rows = db.build_market_print_rows(order_id="o1", rung="rung_1c", market_id="m1",
                                      our_outcome_id="over1", trades=trades, detected_ts=NOW)
    assert len(rows) == 2  # id-less trade dropped
    assert rows[0]["print_id"] == "t1" and rows[0]["price"] == 0.415
    assert rows[0]["outcome_side"] == "our_side" and rows[1]["outcome_side"] == "other_side"
    assert rows[0]["ts"].startswith("2026-12-1") and rows[0]["source"] == "venue_public_trades"


def test_print_rows_stable_ids_for_dedupe():
    fills = [{"qty": 300, "cost": 144.0}]
    a = db.build_print_rows(order_id="o1", client_id="c1", rung=None, fills=fills, detected_ts=NOW)
    b = db.build_print_rows(order_id="o1", client_id="c1", rung=None, fills=fills, detected_ts=NOW)
    assert a[0]["print_id"] == b[0]["print_id"]
