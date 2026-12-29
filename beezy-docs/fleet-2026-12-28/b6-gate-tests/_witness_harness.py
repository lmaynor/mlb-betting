"""Drive the REAL reference witness (beezy-docs/witness-src/reference/bestbook_witness.py,
the Python reference of the live Rust witness) in-process on a synthetic BestBook stream, with
no files, network or mapping build. Returns the tape rows it emits.

Only construction is bypassed (Witness.__init__ opens files and kicks off a mapping build);
every method that stamps a row (process, _process, flush_all, emit_price, resolve_tk) is the
shipped code."""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.normpath(os.path.join(HERE, "..", "..", "witness-src", "reference"))
if REF not in sys.path:
    sys.path.insert(0, REF)
import bestbook_witness as bw  # noqa: E402

BB_EVENT = "nba:2026-12-26-DET-CHI"
TOTAL_TK = "KXNBATOTAL-26DEC26DETCHI-223"
LINE_ID = BB_EVENT + "/total/full/222.5"


def make_witness():
    w = object.__new__(bw.Witness)
    w.state = bw.bq.BoardState()
    w.pos = None
    w.emitted = 0
    w.emitted_nba = 0
    w.seq_resets = 0
    w.resyncs = 0
    w.last_seq = None
    w.by_bb = {BB_EVENT: {
        "kalshi_event": "KXNBATOTAL-26DEC26DETCHI",
        "kalshi_tickers_by_event": {"KXNBATOTAL-26DEC26DETCHI": [TOTAL_TK]},
        "kalshi_strikes": {TOTAL_TK: 222.5},
        "away": {"id": "DET"}, "home": {"id": "CHI"}, "league": "nba",
        "desk_code": "DETCHI",
    }}
    w._tk_cache = {}
    w._parse_cache = {}
    w._tmpl_cache = {}
    w.stamp_parse_misses = 0
    w.out_all = io.StringIO()
    w.out_nba = io.StringIO()
    return w


def line_def():
    return {"id": LINE_ID, "event": BB_EVENT, "type": "total", "period": "full",
            "team": None, "player": None, "line": 222.5, "prices": []}


def price(book, side, prob, since_ms, book_ts=None):
    return {"line": LINE_ID, "book": book, "side": side, "prob": prob,
            "american": None, "decimal": None, "fee": None, "size": None,
            "since": since_ms, "book_ts": book_ts}


def feed(w, rec):
    w.process(rec)


def rows(w):
    return [json.loads(x) for x in w.out_all.getvalue().splitlines() if x.strip()]
