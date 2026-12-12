"""depth_bank -- Novig depth-at-price and trade-print banking for MAK-01.

Added Dec 11, 2026 (OPS-192 data-gap closure, sub-lane 2). The Dec 10
OPS-180 grade could only bracket the queue ahead of a ladder quote by
scenario, because the bank recorded the Novig touch (best bid/ask prices)
at post and nothing else: no displayed size at our price, no book levels,
no trade prints. Both missing pieces were already flowing through the
runner and being discarded:

  * Depth: the public client's get_book(market_id, depth=10) returns the
    full resting-bid ladder per outcome (price, qty) plus a book sequence
    number. runner.fetch_book kept only the best bid/ask. build_depth_row
    banks the levels around a quote on every poll the runner already
    fetches that market's book (placement + the local-shock poll), at no
    extra venue call.

  * Prints, two kinds. (a) The paper venue's fills_for(client_id) returns
    one record per executed fill against our quote (qty, cost).
    manage_resting summed them into fill_qty_units / p_fill and dropped
    the individuals; build_print_rows banks each as a trade print the
    first poll its cumulative quantity moves. (b) A market-wide prints
    feed DOES exist on the public client -- GET
    /v3/public/catalog/markets/{id}/trades returns items with tradeId,
    takeId, outcomeId, price, qty and ts (epoch ms) -- verified live
    Dec 11, 2026 (25 prints on the night's highest-volume market), but
    nothing in ev.novig.client or the runner ever called it.
    build_market_print_rows banks those prints for ladder markets,
    attributed to the resting quote on that market; the runner banks each
    tradeId once per process (the loader's last-wins dedupes a restart's
    re-bank). /activity and /history on the same path return 401
    (credentials required) and are not used.

Together these turn OPS-180's scenario bracket into a measurement:
queue ahead at join is read off the depth row at post, and depletion at
our price is read off later depth rows plus the market prints at and
through our price (and our own fill prints when the flow reaches us).

Storage style follows the stack: one compact row per (quote, book seq),
levels as [price_cents, qty] pairs capped at the fetched depth, and the
derived scalars a queue read needs precomputed on the row (qty_better,
qty_at_quote, qty_ahead_l2, depth within 1c/2c/3c of our price, touch
sizes) so a grade never re-walks levels. Loaders keep the last row per
depth_id / print_id, matching ladder_bank's last-wins convention.

Depth is measured on the PUBLIC catalog book, the same source as the
bank's existing novig_bid_at_post / novig_ask_at_post fields; our paper
orders rest on the paper sandbox and do not appear in it, so
qty_at_quote is displayed size at our price excluding our own order.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any


def _ts_from_epoch_ms(ms) -> str | None:
    try:
        return datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError):
        return None

MAX_LEVELS = 10


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _cents(price: float) -> int:
    return int(round(float(price) * 1000))  # tenth-of-a-cent grid (Novig 0.005 steps stay exact)


def _levels(pairs) -> list[list]:
    """[(Decimal price, qty)] best-first -> compact [[price_milli, qty], ...]."""
    out = []
    for price, qty in list(pairs)[:MAX_LEVELS]:
        out.append([_cents(price), int(qty)])
    return out


def build_depth_row(*, order_id: str, rung: str | None, side: str | None,
                    quote_price: float | None, book, over_id: str, under_id: str,
                    poll_ts: datetime, phase: str) -> dict[str, Any]:
    """One book_depth row for a ladder quote from a client.Book snapshot.

    side 'yes' quotes the Over outcome: our bid ladder is the Over bids and
    our asks are the complement of the Under bids (client.Book.asks). For
    'no' the roles swap. All quantities are venue units (cent-contracts,
    UNIT=100 per $1-payout unit, as in maker_venue).
    """
    if side == "no":
        own_id, other_id = under_id, over_id
    else:
        own_id, other_id = over_id, under_id
    bids = list(book.bids.get(own_id, []))[:MAX_LEVELS]
    asks = book.asks(own_id, other_id)[:MAX_LEVELS]
    bid_levels = _levels(bids)
    ask_levels = _levels(asks)

    qp_milli = _cents(quote_price) if quote_price is not None else None
    qty_better = qty_at = 0
    within = {10: 0, 20: 0, 30: 0}  # milli-price below the quote price: 1c/2c/3c bands
    if qp_milli is not None:
        for price_milli, qty in bid_levels:
            if price_milli > qp_milli:
                qty_better += qty
            elif price_milli == qp_milli:
                qty_at += qty
            else:
                for band in within:
                    if qp_milli - price_milli <= band:
                        within[band] += qty
    seq = int(getattr(book, "seq", 0) or 0)
    depth_id = f"{order_id}:{seq}" if seq else f"{order_id}:{_iso(poll_ts)}"
    return {
        "depth_id": depth_id,
        "order_id": order_id,
        "market_id": getattr(book, "market_id", None),
        "rung": rung,
        "side": side,
        "phase": phase,  # post | poll | close
        "poll_ts": _iso(poll_ts),
        "seq": seq,
        "quote_price_milli": qp_milli,
        "bid_levels": bid_levels,
        "ask_levels": ask_levels,
        "best_bid_milli": bid_levels[0][0] if bid_levels else None,
        "best_bid_qty": bid_levels[0][1] if bid_levels else None,
        "best_ask_milli": ask_levels[0][0] if ask_levels else None,
        "best_ask_qty": ask_levels[0][1] if ask_levels else None,
        # L2 queue at join (Monte rule: behind the whole level at our price):
        "qty_better": qty_better,
        "qty_at_quote": qty_at,
        "qty_ahead_l2": qty_better + qty_at,
        "qty_within_1c_below": within[10],
        "qty_within_2c_below": within[20],
        "qty_within_3c_below": within[30],
        "n_bid_levels": len(bid_levels),
        "n_ask_levels": len(ask_levels),
    }


def build_print_rows(*, order_id: str, client_id: str | None, rung: str | None,
                     fills: list[dict], detected_ts: datetime) -> list[dict[str, Any]]:
    """One trade_print row per venue fill record against our quote.

    print_id is the venue fill id when the record carries one, else a
    stable hash of (client_id, qty, cost, venue timestamps) so re-banking
    the same fill on a later poll dedupes under the loader's last-wins.
    qty is venue units; price is cost/qty when the record has no explicit
    price (the runner's own p_fill convention).
    """
    rows = []
    for f in fills:
        qty = int(f.get("qty", 0) or 0)
        if qty <= 0:
            continue
        cost = f.get("cost")
        price = f.get("price")
        if price is None and cost is not None:
            price = float(cost) / qty
        venue_ts = f.get("createdAt") or f.get("created_at") or f.get("timestamp") or f.get("ts")
        fid = f.get("id") or f.get("fillId") or f.get("fill_id")
        if not fid:
            raw = f"{client_id}|{qty}|{cost}|{venue_ts}|{f.get('orderId') or f.get('order_id')}"
            fid = "h" + hashlib.sha1(raw.encode()).hexdigest()[:16]
        rows.append({
            "print_id": f"{order_id}:{fid}",
            "order_id": order_id,
            "venue_fill_id": str(fid),
            "rung": rung,
            "ts": venue_ts or _iso(detected_ts),
            "detected_ts": _iso(detected_ts),
            "price": float(price) if price is not None else None,
            "qty_units": qty,
            "cost": float(cost) if cost is not None else None,
            "source": "venue_fill_against_our_quote",
        })
    return rows


def build_market_print_rows(*, order_id: str, rung: str | None, market_id: str,
                            our_outcome_id: str | None, trades: list[dict],
                            detected_ts: datetime) -> list[dict[str, Any]]:
    """One trade_print row per public market trade on a ladder market.

    print_id is the venue tradeId (globally unique), so the loader dedupes
    re-banked prints. outcome_side marks whether the print's outcome is the
    side our quote bids on ('our_side') or the complement ('other_side'):
    a print on our outcome at or through our quote price is flow that
    spends the queue ahead of us.
    """
    rows = []
    for t in trades:
        tid = t.get("tradeId")
        qty = int(t.get("qty", 0) or 0)
        if not tid or qty <= 0:
            continue
        oid = t.get("outcomeId")
        rows.append({
            "print_id": str(tid),
            "order_id": order_id,
            "venue_fill_id": None,
            "market_id": market_id,
            "rung": rung,
            "ts": _ts_from_epoch_ms(t.get("ts")) or _iso(detected_ts),
            "detected_ts": _iso(detected_ts),
            "price": float(t["price"]) if t.get("price") is not None else None,
            "qty_units": qty,
            "cost": None,
            "outcome_id": oid,
            "outcome_side": ("our_side" if our_outcome_id and oid == our_outcome_id
                             else "other_side" if oid else None),
            "take_id": t.get("takeId"),
            "source": "venue_public_trades",
        })
    return rows
