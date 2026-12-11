"""BestBook witness for shadow mode.

The owner direction (Nov 29, ~9:59 PM CT): shadow decisions read the
live state of the world from the BestBook feed, because BestBook's
Kalshi view reaches our disk ~1.5s after the exchange stamp while our
own fastml tape runs a 5s median cadence and the main tape ~32s.

BOUNDARIES (hard rules, from the same direction):
  - BestBook is WITNESS ONLY. Execution truth — fills, depth,
    reconciliation — always grades against Kalshi itself (our own
    Kalshi tapes in shadow/replay; the venue in live mode).
  - BestBook `size` figures are NEVER used for depth gates: their
    semantics are unverified (the eval found they do not match
    top-of-book size in either direction). Depth comes only from our
    Kalshi tape's order-book rungs.
  - The witness contributes exactly one thing: the freshest known
    Kalshi YES price for a ticker, with two timestamps — when it
    reached our disk (t_recv) and the exchange's own stamp (book_ts).

PRIMARY SOURCE: the integration lane's normalized tape
(~/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl),
which already speaks our shape: rows carry our Kalshi ticker in `tk`,
the book in `book`, the market in `market`, and the YES price for
`tk` in `prob`. We consume book == "kalshi", market == "moneyline".

FALLBACK SOURCE: the raw recorder bank (bestbook_stream.jsonl). If
the normalized tape is absent, RawBestBookWitness reconstructs the
same per-ticker price history from snapshot/update messages using the
lane's mapping file (bestbook_mapping.json). The fallback is noted in
the build report whenever it is in effect.
"""
import json
import os

BESTBOOK_DIR = os.path.expanduser("~/workspace/beezy/bestbook-eval")
NORMALIZED_TAPE = os.path.expanduser(
    "~/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl")
RAW_STREAM = os.path.join(BESTBOOK_DIR, "bestbook_stream.jsonl")
MAPPING_PATH = os.path.join(BESTBOOK_DIR, "bestbook_mapping.json")


class _PriceHistory:
    """Per-ticker list of (t_recv, price|None, book_ts_s). A None price
    is a tombstone (the price was removed / a resync invalidated it)."""

    def __init__(self):
        self.hist = {}

    def add(self, tk, t_recv, price, book_ts_s):
        lst = self.hist.setdefault(tk, [])
        lst.append((t_recv, price, book_ts_s))
        if len(lst) > 2000:
            del lst[:1000]

    def at(self, tk, t):
        """Freshest witness price at or before t:
        (price, t_recv, book_ts_s) or None."""
        lst = self.hist.get(tk) or []
        for t_recv, price, book_ts_s in reversed(lst):
            if t_recv <= t:
                if price is None:
                    return None
                return price, t_recv, book_ts_s
        return None


class NormalizedWitness(_PriceHistory):
    """Consumes the integration lane's normalized tape rows."""
    source_name = "bestbook-normalized"

    def ingest_row(self, r):
        if r.get("source") != "bestbook":
            return
        if r.get("book") != "kalshi" or r.get("market") != "moneyline":
            return
        tk = r.get("tk")
        if not tk:
            return
        book_ts = r.get("book_ts")
        book_ts_s = float(book_ts) / 1000.0 if book_ts else None
        if r.get("removed"):
            self.add(tk, r["t"], None, book_ts_s)
            return
        prob = r.get("prob")
        if prob is None:
            return
        self.add(tk, r["t"], float(prob), book_ts_s)


class RawBestBookWitness(_PriceHistory):
    """Fallback: reconstruct Kalshi moneyline prices from the raw
    recorder bank (snapshot/update messages), resolving line+side to
    our Kalshi ticker with the lane's mapping — the same rule the
    normalized witness uses (moneyline: yes = away team's ticker,
    no = home team's ticker; prob = that ticker's YES price)."""
    source_name = "bestbook-raw-fallback"

    def __init__(self, mapping_path=MAPPING_PATH):
        super().__init__()
        self.lines = {}          # bb_line_id -> line dict
        self.by_bb = {}
        if os.path.exists(mapping_path):
            with open(mapping_path) as f:
                self.by_bb = (json.load(f).get("by_bb_event") or {})

    def _resolve_tk(self, line, side):
        e = self.by_bb.get(line.get("event") or "") or {}
        if not e.get("kalshi_event") or line.get("type") != "moneyline":
            return None
        team = (e.get("away") if side == "yes" else e.get("home")) or {}
        want = (team.get("id") or "").upper()
        for tk in (e.get("kalshi_tickers_by_event")
                   or {}).get(e["kalshi_event"], []):
            if tk.rsplit("-", 1)[-1].upper() == want:
                return tk
        return None

    def _apply_price(self, rec_t, line, p):
        if p.get("book") != "kalshi":
            return
        tk = self._resolve_tk(line, p.get("side"))
        if not tk:
            return
        book_ts = p.get("book_ts")
        book_ts_s = float(book_ts) / 1000.0 if book_ts else None
        prob = p.get("prob")
        if prob is None:
            return
        self.add(tk, rec_t, float(prob), book_ts_s)

    def ingest_record(self, rec):
        msg = rec.get("msg") or {}
        rec_t = rec.get("recv_t")
        if rec_t is None:
            return
        if msg.get("type") == "resync":
            self.lines.clear()
            return
        for lid in msg.get("removed") or []:
            self.lines.pop(lid, None)
        for line in msg.get("lines") or []:
            self.lines[line["id"]] = line
            for p in line.get("prices") or []:
                self._apply_price(rec_t, line, p)
        for p in msg.get("prices") or []:
            line = self.lines.get(p.get("line"))
            if line:
                self._apply_price(rec_t, line, p)


def open_witness(prefer_normalized=True):
    """Return (witness, source_name, tape_path). The caller tails
    tape_path and feeds rows: NormalizedWitness.ingest_row for the
    normalized tape, RawBestBookWitness.ingest_record for the raw
    stream."""
    if prefer_normalized and os.path.exists(NORMALIZED_TAPE):
        return NormalizedWitness(), NormalizedWitness.source_name, \
            NORMALIZED_TAPE
    return RawBestBookWitness(), RawBestBookWitness.source_name, \
        RAW_STREAM
