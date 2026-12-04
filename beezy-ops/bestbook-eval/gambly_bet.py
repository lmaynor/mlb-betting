#!/usr/bin/env python3
"""Gambly bet-time routing lookup — the integration seam for
BestBook best-price routing into Luc's recreational bet flow
(RUL-20261129 Rank 1; see GAMBLY-ROUTING-INTEGRATION.md).

Finding that shaped this file: there is NO slip-composition code
seam. "Gambly" appears nowhere in the beezy-vip front end or any
bet-composing code; the site's /edge slip is a localStorage tracker
of bets Luc has already taken elsewhere, and Luc composes
recreational bets by hand. So the integration is this fast bet-time
lookup, placed with the tools he already works from (next to `bbq`
in bestbook-eval/), wrapping the verified read path
(bestbook_query BoardState + best_per_side, the same primitives
gambly_route.py serves; ParlayAPI bank as fallback).

What it does, per lookup of one specific bet (game, market, side):
  - finds the best fee-adjusted price for that side across the
    BestBook panel (fee-adjusted decimal = decimal x (1 - fee) for
    fee-carrying exchange prices, raw decimal otherwise);
  - finds the price for the same side on the same line at Luc's
    default book (--book, or $GAMBLY_DEFAULT_BOOK);
  - prints both plus the gain, and appends ONE exact row to the
    routing log (~/workspace/beezy/gambly-routing-log.jsonl) — the
    hurdle evidence for line-shop value on his rec handle.

Edge definitions (fee-adjusted on both sides):
  edge_cents_per_dollar = (best_adj_dec - default_adj_dec) * 100
      extra payout, in cents, per $1 staked if the bet wins.
  edge_prob_points = (1/default_adj_dec - 1/best_adj_dec) * 100
      implied-probability points saved by taking the best price.

Switch: GAMBLY_ROUTING=off (or 0/false) disables the lookup
entirely — no output beyond a disabled notice, no log row. No
deploy needed to turn it off. Default book is never assumed
silently: with no --book and no $GAMBLY_DEFAULT_BOOK, the lookup
still serves the best price and logs the row with default_* null.

Fallback note: when BestBook cannot serve, the comparison is built
from the ParlayAPI bank with a true cross-book best (latest row per
book, then max decimal). gambly_route.parlay_routes collapses each
outcome to the freshest batch's last book instead; the log needs an
honest best, so this file computes it from the same bank. Fees are
unknown on the bank, so fee-adjusted = raw decimal there and the
row's source names the fallback.

No orders are placed, held, or submitted by this file, ever.
BestBook prices are shown to Luc only (his private execution
surface); nothing here is a subscriber display.

Usage:
  gambly_bet.py DENDET --market moneyline --side DEN --book dkp
  gambly_bet.py DENDET --market total    --side over --line 219.5 --book fan
  gambly_bet.py DENDET --market spread   --side DET --line -1.5 --book dkp
Sides: moneyline/spread take a team code (as in the event id) or
yes/no (moneyline only); total takes over/under (or yes/no).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bestbook_query as bq  # noqa: E402
import gambly_route as gr  # noqa: E402

LOG_PATH = os.path.expanduser("~/workspace/beezy/gambly-routing-log.jsonl")
GAME_LINE_TYPES = ("moneyline", "spread", "total")


def _adj(price: dict) -> float | None:
    """Fee-adjusted decimal for a BestBook price dict."""
    dec = price.get("decimal")
    if dec is None:
        return None
    fee = price.get("fee")
    return round(dec * (1 - fee), 4) if fee else dec


def _edge(default_adj: float | None, best_adj: float | None) -> tuple:
    if not default_adj or not best_adj:
        return None, None
    cents = round((best_adj - default_adj) * 100, 2)
    pts = round((1.0 / default_adj - 1.0 / best_adj) * 100, 3)
    return cents, pts


def _teams(entry: dict, ref: str) -> tuple[str | None, str | None]:
    """(away, home) team codes from the BestBook event id
    (nba:2026-11-30-DEN-DET) — yes = away, no = home (verified
    against the board: DENDET no-side median 1.8333 = home DET
    favorite; WASCHA yes +140 = away WAS underdog)."""
    evid = entry.get("bb_event_id") or ""
    tail = evid.split(":")[-1]
    parts = tail.split("-")
    if len(parts) >= 2:
        return parts[-2], parts[-1]
    return None, None


def _pick_line(lines: list[dict], market: str, side: str,
               line_val: float | None) -> tuple[dict | None, str, str | None]:
    """Choose the line object + normalized side for a primary
    lookup. Returns (line, side_raw, side_label)."""
    if market == "moneyline":
        ln = lines[0] if lines else None
        if ln is None:
            return None, "", None
        if side.lower() in ("yes", "no"):
            return ln, side.lower(), side.lower()
        return ln, "", side.upper()
    if market == "spread":
        team = side.upper()
        cands = [ln for ln in lines if (ln.get("team") or "").upper() == team]
        if line_val is not None:
            cands = [ln for ln in cands
                     if ln.get("line") is not None
                     and abs(float(ln["line"]) - line_val) < 1e-9] or cands
        if not cands:
            return None, "", None
        ln = max(cands, key=lambda x: len(x.get("prices") or []))
        return ln, "yes", f"{team} {ln.get('line'):+g}"
    if market == "total":
        s = side.lower()
        side_raw = {"over": "yes", "under": "no"}.get(s, s)
        if side_raw not in ("yes", "no"):
            return None, "", None
        cands = lines
        if line_val is not None:
            cands = [ln for ln in cands
                     if ln.get("line") is not None
                     and abs(float(ln["line"]) - line_val) < 1e-9] or cands
        if not cands:
            return None, "", None
        ln = max(cands, key=lambda x: len(x.get("prices") or []))
        return ln, side_raw, f"{'Over' if side_raw == 'yes' else 'Under'} {ln.get('line'):g}"
    return None, "", None


def primary_lookup(ref: str, market: str, side: str,
                   line_val: float | None, book: str | None) -> dict | None:
    entry = bq.resolve_game(ref)
    if not entry:
        return None
    st = bq.BoardState.load()
    evid = entry["bb_event_id"]
    lines = [ln for ln in st.lines.values()
             if ln.get("event") == evid and ln.get("type") == market
             and ln.get("period") in ("full", None)]
    if not lines:
        return None
    ln, side_raw, side_label = _pick_line(lines, market, side, line_val)
    if ln is None:
        avail = sorted({(ln2.get("team") or "") for ln2 in lines})
        return {"error": f"no {market} line matches side {side!r}",
                "available_teams": avail,
                "available_lines": sorted({ln2.get("line") for ln2 in lines
                                           if ln2.get("line") is not None})}
    if market == "moneyline" and side_raw == "":
        away, home = _teams(entry, ref)
        team = side.upper()
        if team == (away or ""):
            side_raw = "yes"
        elif team == (home or ""):
            side_raw = "no"
        else:
            return {"error": f"team {team!r} is not in this game",
                    "available_teams": [away, home]}
        side_label = team
    best_map = bq.best_per_side(ln)
    best = best_map.get(side_raw)
    if not best:
        return {"error": f"no prices on side {side_raw} for this line"}
    default = None
    if book:
        for p in ln.get("prices") or []:
            if p.get("book") == book and p.get("side") == side_raw:
                default = p
                break
    best_adj = best.get("fee_adj_decimal") or best.get("decimal")
    d_adj = _adj(default) if default else None
    cents, pts = _edge(d_adj, best_adj)
    row = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "event": entry.get("our_code") or ref,
        "bb_event_id": evid,
        "market": market,
        "line": ln.get("line"),
        "side": side_label,
        "side_raw": side_raw,
        "team": ln.get("team"),
        "default_book": book,
        "default_american": default.get("american") if default else None,
        "default_decimal": default.get("decimal") if default else None,
        "default_fee_adj_decimal": d_adj,
        "default_missing": bool(book and default is None),
        "best_book": best.get("book"),
        "best_american": best.get("american"),
        "best_decimal": best.get("decimal"),
        "best_fee": best.get("fee"),
        "best_fee_adj_decimal": best_adj,
        "edge_cents_per_dollar": cents,
        "edge_prob_points": pts,
        "n_books": best.get("n_books"),
        "source": "bestbook",
        "fallback_reason": None,
    }
    return row


def fallback_lookup(ref: str, market: str, side: str,
                    line_val: float | None, book: str | None,
                    reason: str) -> dict:
    """ParlayAPI-bank comparison: latest row per (book, outcome,
    point), true best across books at the chosen point."""
    want = gr.PARLAY_MARKET[market]
    latest: dict[tuple, dict] = {}
    if os.path.exists(gr.PARLAY_BANK):
        size = os.path.getsize(gr.PARLAY_BANK)
        with open(gr.PARLAY_BANK, "rb") as f:
            f.seek(max(0, size - gr.PARLAY_TAIL_BYTES))
            chunk = f.read().decode("utf-8", "ignore")
        for raw in chunk.splitlines():
            if '"parlayapi"' not in raw:
                continue
            try:
                r = json.loads(raw)
            except Exception:
                continue
            if r.get("game") != ref or r.get("market") != want:
                continue
            key = (r.get("book"), r.get("outcome"), r.get("point"))
            prev = latest.get(key)
            if prev is None or r["t"] >= prev["t"]:
                latest[key] = r
    outcomes = sorted({k[1] for k in latest})
    if not outcomes:
        return {"error": f"{ref} not in the ParlayAPI bank either",
                "source": "parlayapi_fallback", "fallback_reason": reason}
    # resolve the caller's side to a bank outcome label
    outcome = None
    for o in outcomes:
        if o.lower() == side.lower():
            outcome = o
            break
    if outcome is None and market == "total":
        outcome = {"over": "Over", "under": "Under"}.get(side.lower())
    if outcome is None:
        return {"error": f"side {side!r} not among bank outcomes",
                "available_outcomes": outcomes,
                "source": "parlayapi_fallback", "fallback_reason": reason}
    points = sorted({k[2] for k in latest if k[1] == outcome},
                    key=lambda x: (x is None, x))
    if line_val is not None:
        point = min(points, key=lambda x: abs((x or 0) - line_val))
    else:
        point = max(points, key=lambda pt: len(
            {k[0] for k in latest if k[1] == outcome and k[2] == pt}))
    cands = [r for (b, o, pt), r in latest.items()
             if o == outcome and pt == point]
    if not cands:
        return {"error": "no bank rows for that outcome/point",
                "source": "parlayapi_fallback", "fallback_reason": reason}
    best_r = max(cands, key=lambda r: gr._american_to_decimal(r["price_raw"]))
    best_dec = round(gr._american_to_decimal(best_r["price_raw"]), 4)
    default_r = None
    if book:
        for r in cands:
            if (r.get("book") or "").lower() == book.lower():
                default_r = r
                break
    d_dec = (round(gr._american_to_decimal(default_r["price_raw"]), 4)
             if default_r else None)
    cents, pts = _edge(d_dec, best_dec)
    side_label = (f"{outcome} {point:g}" if market == "total"
                  else outcome)
    return {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "event": ref,
        "bb_event_id": None,
        "market": market,
        "line": point,
        "side": side_label,
        "side_raw": outcome,
        "team": None,
        "default_book": book,
        "default_american": default_r.get("price_raw") if default_r else None,
        "default_decimal": d_dec,
        "default_fee_adj_decimal": d_dec,
        "default_missing": bool(book and default_r is None),
        "best_book": best_r.get("book"),
        "best_american": best_r.get("price_raw"),
        "best_decimal": best_dec,
        "best_fee": None,
        "best_fee_adj_decimal": best_dec,
        "edge_cents_per_dollar": cents,
        "edge_prob_points": pts,
        "n_books": len({r.get("book") for r in cands}),
        "source": "parlayapi_fallback",
        "fallback_reason": reason,
    }


def route_bet(ref: str, market: str, side: str,
              line_val: float | None, book: str | None) -> dict:
    dark = (not os.path.exists(gr.BB_STREAM)
            or time.time() - os.path.getmtime(gr.BB_STREAM) > gr.FEED_DARK_S)
    if not dark:
        row = primary_lookup(ref, market, side, line_val, book)
        if row is not None and "error" not in row:
            return row
        if row is not None and "error" in row:
            return row  # a real board answered; a bad side is not a fallback case
        reason = "game not on BestBook board"
    else:
        reason = "bestbook stream dark"
    return fallback_lookup(ref, market, side, line_val, book, reason)


def main(argv=None) -> int:
    if os.environ.get("GAMBLY_ROUTING", "on").lower() in ("off", "0", "false"):
        print(json.dumps({"gambly_routing": "disabled",
                          "note": "GAMBLY_ROUTING=off; no lookup, no log row"}))
        return 0
    ap = argparse.ArgumentParser(prog="gambly-bet")
    ap.add_argument("game", help="our game code (DENDET) or BestBook event id")
    ap.add_argument("--market", required=True, choices=GAME_LINE_TYPES)
    ap.add_argument("--side", required=True,
                    help="team code (moneyline/spread), over/under (total), or yes/no")
    ap.add_argument("--line", type=float, default=None,
                    help="spread/total line value; default = most-quoted line")
    ap.add_argument("--book", default=os.environ.get("GAMBLY_DEFAULT_BOOK"),
                    help="Luc's default book code for this bet "
                         "(or set GAMBLY_DEFAULT_BOOK)")
    a = ap.parse_args(argv)
    row = route_bet(a.game, a.market, a.side, a.line, a.book)
    if "error" in row:
        print(json.dumps(row, indent=1))
        return 1
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row, indent=1))
    gain = (f"+{row['edge_cents_per_dollar']:.2f}c/$ "
            f"(+{row['edge_prob_points']:.2f} prob pts)"
            if row["edge_cents_per_dollar"] is not None else "no default-book comparison")
    print(f">> {row['event']} {row['market']} {row['side']}: "
          f"best {row['best_book']} {row['best_american']} "
          f"vs default {row['default_book']} {row['default_american']} "
          f"-> {gain} [{row['source']}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
