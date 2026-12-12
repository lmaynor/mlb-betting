"""ladder_bank -- durable bank for the MAK-01 Novig offset ladder (paper).

Adapted from ev.novig.maker_bank (NOV-03) with its OWN prefix so the ladder never
touches the NOV-03 study bank (preregistration section 9: NOV-03, its scheduler,
config and bank stay untouched).

Chunks are banked under:
    Novig/offset_ladder/{ET day}/{run_id}_{sha8}.jsonl.gz

Kinds:
  * "quote_state": evolving record per order; loader keeps LAST occurrence per order_id.
  * "settlement":  section-(e) ledger record per filled order (ev.maker_settlement.settle_fill);
                   loader keeps LAST occurrence per order_id (T+2h pass, then T+24h re-pass).
  * "control":     runner control rows (cooldowns, halts); loader keeps LAST per "key".
  * "run":         one heartbeat/summary record per poll cycle.
  * "book_depth":  Novig book levels around a ladder quote (depth_bank.build_depth_row,
                   OPS-191 Dec 11, 2026); loader keeps LAST per "depth_id" (order_id:book seq).
  * "trade_print": one executed fill against our quote (depth_bank.build_print_rows,
                   OPS-191); loader keeps LAST per "print_id".
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any

log = logging.getLogger("ladder_bank")

PREFIX = "Novig/offset_ladder"
SCHEMA = 1
_CHUNK_RE = re.compile(rf"^{re.escape(PREFIX)}/(\d{{4}}-\d{{2}}-\d{{2}})/[^/]+\.jsonl\.gz$")
_seq_counter = 0


def et_day(now: datetime | None = None) -> str:
    from zoneinfo import ZoneInfo
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(ZoneInfo("America/New_York")).date().isoformat()


def new_run_id(now: datetime | None = None) -> str:
    global _seq_counter
    _seq_counter += 1
    base = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ") + f"-{os.getpid()}"
    return f"{base}-{_seq_counter:04d}"


DEFAULT_QUOTE_STATE: dict[str, Any] = {
    "order_id": None,
    "client_id": None,
    "intent_id": None,
    "game_key": None,
    "game_day": None,
    "league": None,               # 'NFL' | 'NHL' | 'NBA'
    "sport": None,                # lower-case league, for settle_fill
    "stat": None,
    "player_norm": None,
    "player": None,
    "line": None,
    "side": None,                 # 'yes' (Over) | 'no' (Under): the outcome we bid on
    "rung": None,                 # rung_1c | rung_2c | rung_3c | control
    "stratum": None,              # 1 | 2 | 3
    "cluster_key": None,          # "{game_key}|{league}|{stat}"
    "offset_c": None,             # effective (nominal) offset used at post (cents)
    "realized_offset_c": None,    # RUL-20261129 disclosure: (consensus - posted price) at post, cents
    "snapshot_age_sec_at_post": None,  # RUL-20261129 disclosure: consensus snapshot age at quote creation
    "snapshot_age_sec_at_fill": None,  # RUL-20261129 disclosure: consensus snapshot age when the fill was detected
    "t_post": None,
    "t_end": None,
    "quote_price": None,
    "contracts_units": None,
    "qty": None,
    "novig_bid_at_post": None,    # best bid on OUR side at post
    "novig_ask_at_post": None,    # best ask on OUR side at post
    "novig_spread_at_post": None, # over-side spread at post
    "p_cons_at_post": None,       # consensus probability of OUR side at post (anchor)
    "p_cons_over_at_post": None,  # consensus P(over) at post, for reference
    "p_blend_at_post": None,      # control only
    "fair_floor": None,           # control only
    "delta": None,                # control only
    "disp_at_post": None,
    "n_books_at_post": None,
    "snapshot_ts_at_post": None,
    "p_cons_close": None,         # side-adjusted consensus at the T-15m close capture
    "p_novig_close": None,        # side-adjusted Novig mid at the T-15m close capture
    "terminal_status": "RESTING", # RESTING | FILLED | PARTIAL | CANCELLED | EXPIRED | UNKNOWN | ERROR
    "cancel_reason": None,
    "fill_qty_units": 0.0,
    "p_fill": None,
    "t_fill": None,
    "p_cons_at_fill": None,
    "p_cons_fill_plus_5m": None,
    "p_cons_fill_plus_30m": None,
    "in_news_window": False,
    "commence": None,
    "sharp_at_post": {},
    "settlement_status": None,
    "settlement_passes": 0,
}


def new_quote_state(**kw) -> dict[str, Any]:
    rec = dict(DEFAULT_QUOTE_STATE)
    rec.update(kw)
    return rec


def _encode_chunk(run_id: str, day: str, rows: list[tuple[str, dict]]) -> tuple[str, bytes]:
    lines = [json.dumps({"hdr": {"schema": SCHEMA, "run_id": run_id, "day": day, "rows": len(rows)}}, sort_keys=True)]
    lines += [json.dumps({"t": kind, "r": rec}, sort_keys=True, default=str) for kind, rec in rows]
    raw = ("\n".join(lines) + "\n").encode("ascii", "backslashreplace")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(raw)
    sha8 = hashlib.sha1(raw).hexdigest()[:8]
    key = f"{PREFIX}/{day}/{run_id}_{sha8}.jsonl.gz"
    return key, buf.getvalue()


def bank_rows(store, rows: list[tuple[str, dict]], run_id: str | None = None, now: datetime | None = None) -> dict | None:
    if not rows:
        return None
    run_id = run_id or new_run_id(now)
    day = et_day(now)
    key, blob = _encode_chunk(run_id, day, rows)
    created = store.write_new(key, blob)
    return {"key": key, "rows": len(rows), "created": created}


def chunk_keys(store) -> list[str]:
    all_keys = store.list(f"{PREFIX}/")
    matched = [k for k in all_keys if _CHUNK_RE.match(k)]
    return sorted(matched, key=lambda k: (k.split("/")[-2], k.split("/")[-1]))


def read_chunk(store, key: str) -> list[tuple[str, dict]]:
    raw = gzip.decompress(store.read(key)).decode("ascii", "backslashreplace")
    out = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if "hdr" in obj:
            continue
        out.append((obj["t"], obj["r"]))
    return out


def _load_kind(store, kind: str, id_field: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for k in chunk_keys(store):
        for knd, rec in read_chunk(store, k):
            if knd == kind:
                rid = rec.get(id_field)
                if rid:
                    out[rid] = rec
    return out


def load_quote_states(store) -> dict[str, dict]:
    return _load_kind(store, "quote_state", "order_id")


def load_settlements(store) -> dict[str, dict]:
    return _load_kind(store, "settlement", "order_id")


def load_control(store) -> dict[str, dict]:
    return _load_kind(store, "control", "key")


def load_book_depth(store) -> dict[str, dict]:
    return _load_kind(store, "book_depth", "depth_id")


def load_trade_prints(store) -> dict[str, dict]:
    return _load_kind(store, "trade_print", "print_id")


def load_run_summaries(store) -> list[dict]:
    runs: list[dict] = []
    for k in chunk_keys(store):
        for kind, rec in read_chunk(store, k):
            if kind == "run":
                runs.append(rec)
    return runs
