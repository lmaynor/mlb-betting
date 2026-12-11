#!/usr/bin/env python3
"""First verification for the BestBook eval (Nov 29 2026, partial window).

1. From the banked stream snapshot: per-event line/book coverage for the two
   late NBA games, and BestBook's Kalshi moneyline prices.
2. Fresh REST pull of the same moneylines (books=kalshi) for a synchronized
   second sample.
3. Compare each BestBook Kalshi price against our own Kalshi book tapes
   (fastml + main) at the price's book_ts: our best YES ask at that moment,
   the age of our freshest tape row then, and when our tape next showed
   that price (our poller's arrival lag).

Kalshi tape rows are full books: yes_dollars = YES bids, no_dollars = NO
bids; best YES ask = 1 - max(NO bid price). BestBook's exchange price is
documented as "the price you can actually take", i.e. the ask, with size =
contracts available at it.
"""
import json
import os
import subprocess
import sys
import urllib.request
from bisect import bisect_right
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
NBA = os.path.expanduser("~/workspace/beezy/live-sniper-signals/nba")
EVENTS = {
    "nba:2026-11-29-LAC-GSW": {"yes_tk": "KXNBAGAME-26NOV29LACGSW-LAC",
                               "no_tk": "KXNBAGAME-26NOV29LACGSW-GSW"},
    "nba:2026-11-29-MIN-SAC": {"yes_tk": "KXNBAGAME-26NOV29MINSAC-MIN",
                               "no_tk": "KXNBAGAME-26NOV29MINSAC-SAC"},
}
TAPES = [os.path.join(NBA, "nba_kalshi_books_fastml.jsonl"),
         os.path.join(NBA, "nba_kalshi_books.jsonl")]


def load_tape(tickers):
    rows = {tk: [] for tk in tickers}
    for path in TAPES:
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                tk = r.get("tk")
                if tk in rows:
                    ob = r["ob"]
                    yes_bids = [float(p) for p, s in ob.get("yes_dollars", [])
                                if float(s) > 0]
                    no_bids = [(float(p), float(s))
                               for p, s in ob.get("no_dollars", [])
                               if float(s) > 0]
                    best_bid = max(yes_bids) if yes_bids else None
                    best_ask = (1.0 - max(p for p, _ in no_bids)) if no_bids \
                        else None
                    ask_size = None
                    if no_bids:
                        top = max(p for p, _ in no_bids)
                        ask_size = sum(s for p, s in no_bids if p == top)
                    rows[tk].append((r["t"], best_bid, best_ask, ask_size))
    for tk in rows:
        rows[tk].sort()
    return rows


def tape_at(rows, t):
    ts = [r[0] for r in rows]
    i = bisect_right(ts, t)
    before = rows[i - 1] if i > 0 else None
    after = rows[i] if i < len(rows) else None
    return before, after


def compare(bb_prices, tape):
    """bb_prices: list of dicts with side/prob/size/book_ts/since + src."""
    out = []
    for p in bb_prices:
        tk = p["ticker"]
        rows = tape[tk]
        bt = p["book_ts"] / 1000.0
        before, after = tape_at(rows, bt)
        rec = dict(p)
        if before:
            rec["tape_ts_before"] = before[0]
            rec["tape_age_s"] = round(bt - before[0], 2)
            rec["tape_bid"] = before[1]
            rec["tape_ask"] = before[2]
            rec["tape_ask_size"] = before[3]
            rec["diff_vs_ask_c"] = None if before[2] is None else \
                round((p["prob"] - before[2]) * 100, 2)
        if after:
            rec["tape_next_ts"] = after[0]
            rec["tape_next_ask"] = after[2]
        out.append(rec)
    return out


def snapshot_extract():
    """Walk the banked stream; build per-event coverage + ML kalshi prices
    from snapshot messages (first complete snapshot per event)."""
    coverage = {}
    ml_prices = []
    seen_events = set()
    with open(os.path.join(HERE, "bestbook_stream.jsonl")) as f:
        for line in f:
            rec = json.loads(line)
            msg = rec["msg"]
            if msg.get("type") != "snapshot":
                continue
            for ln in msg.get("lines") or []:
                ev = ln["event"]
                if ev not in EVENTS:
                    continue
                cov = coverage.setdefault(ev, {
                    "lines": 0, "books": Counter(), "types": Counter(),
                    "kalshi_lines": 0})
                if ev not in seen_events or True:
                    cov["lines"] += 1
                    cov["types"][ln["type"]] += 1
                    books_here = {pr["book"] for pr in ln.get("prices", [])}
                    for b in books_here:
                        cov["books"][b] += 1
                    if "kalshi" in books_here:
                        cov["kalshi_lines"] += 1
                if ln["type"] == "moneyline":
                    for pr in ln.get("prices", []):
                        if pr["book"] == "kalshi":
                            ml_prices.append({
                                "src": "snapshot",
                                "recv_utc": rec["recv_utc"],
                                "event": ev,
                                "side": pr["side"],
                                "ticker": EVENTS[ev]["yes_tk"]
                                if pr["side"] == "yes"
                                else EVENTS[ev]["no_tk"],
                                "prob": pr["prob"], "size": pr.get("size"),
                                "fee": pr.get("fee"),
                                "book_ts": pr.get("book_ts"),
                                "since": pr.get("since")})
            seen_events.update(EVENTS)
    return coverage, ml_prices


def rest_ml():
    key = subprocess.run(
        [os.path.expanduser("~/google-cloud-sdk/bin/gcloud"),
         "secrets", "versions", "access", "latest",
         "--secret=bestbook-api-key", "--project=concrete-crow-445205-m4"],
        capture_output=True, text=True).stdout.strip()
    out = []
    import time
    for ev in EVENTS:
        url = (f"https://api.bestbook.app/v1/events/{ev}/lines"
               f"?types=moneyline&books=kalshi")
        req = urllib.request.Request(
            url, headers={"Authorization": "Bearer " + key})
        t0 = time.time()
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read())
        t1 = time.time()
        for ln in data.get("lines", []):
            for pr in ln.get("prices", []):
                if pr["book"] == "kalshi":
                    out.append({
                        "src": "rest", "pull_window": [t0, t1],
                        "event": ev, "side": pr["side"],
                        "ticker": EVENTS[ev]["yes_tk"] if pr["side"] == "yes"
                        else EVENTS[ev]["no_tk"],
                        "prob": pr["prob"], "size": pr.get("size"),
                        "fee": pr.get("fee"), "book_ts": pr.get("book_ts"),
                        "since": pr.get("since")})
    return out


def main():
    tickers = [t for e in EVENTS.values() for t in e.values()]
    tape = load_tape(tickers)
    coverage, snap_prices = snapshot_extract()
    rest_prices = rest_ml()
    result = {
        "coverage": {ev: {"lines": c["lines"],
                          "n_books": len(c["books"]),
                          "books": dict(c["books"]),
                          "kalshi_lines": c["kalshi_lines"],
                          "types": dict(c["types"])}
                     for ev, c in coverage.items()},
        "snapshot_prices": compare(snap_prices, tape),
        "rest_prices": compare(rest_prices, tape),
        "tape_rows": {tk: len(v) for tk, v in tape.items()},
    }
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
