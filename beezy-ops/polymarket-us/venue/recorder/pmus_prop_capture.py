#!/usr/bin/env python3
"""Polymarket US native player-prop orderbook capture.

Neon money plan Priority #3 step 2; OPS-217 capture-integrity fields.
Keyless public read-only capture against https://gateway.polymarket.us,
one capture pass per invocation, with no daemon loop or standing schedule.
"""
from __future__ import annotations

import argparse
import email.utils
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

# Environment quirk (this VM): the stock no_proxy contains a bracketed
# IPv6 entry that crashes httpx/requests URL parsing. Drop bracketed
# entries; harmless elsewhere.
for _var in ("no_proxy", "NO_PROXY"):
    _val = os.environ.get(_var)
    if _val and "[" in _val:
        os.environ[_var] = ",".join(p for p in _val.split(",") if "[" not in p)

import requests  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from classify import prop_scope  # noqa: E402


def _resolve_client_dir() -> str:
    """Locate the directory containing pmus_client.py in priority order."""
    candidates = []
    env_dir = os.environ.get("PMUS_CLIENT_DIR")
    if env_dir:
        candidates.append(os.path.expanduser(env_dir))
    candidates.append(os.path.normpath(
        os.path.join(HERE, "..", "..", "..", "polymarket-us-api-path", "client")
    ))
    candidates.append(os.path.expanduser(
        "~/workspace/beezy/polymarket-us-api-path/client"
    ))
    for candidate in candidates:
        if os.path.isfile(os.path.join(candidate, "pmus_client.py")):
            return candidate
    raise ImportError(
        "Could not locate pmus_client.py in $PMUS_CLIENT_DIR, repo layout, "
        "or workspace layout"
    )


_CLIENT_DIR = _resolve_client_dir()
if _CLIENT_DIR not in sys.path:
    sys.path.insert(0, _CLIENT_DIR)
import pmus_client  # noqa: E402

GATEWAY = pmus_client.PUBLIC_BASE
USER_AGENT = pmus_client.USER_AGENT
PAGE_LIMIT = 500

DEFAULT_TAPE_PATH = os.path.join(HERE, "polymarket_us_prop_books.jsonl")
DEFAULT_META_PATH = os.path.join(HERE, "polymarket_us_prop_market_meta.jsonl")
DEFAULT_LOG_PATH = os.path.join(HERE, "polymarket_us_prop_capture.log")

_FRAC_RE = re.compile(r"\.(\d{6})\d+")


class HeaderTransport:
    """Requests-based transport matching PmusClient's transport interface.

    Thread-safe for concurrent capture workers: the session and the
    last-seen Date header are thread-local, so parallel polls never
    cross-attribute a venue timestamp."""

    def __init__(self):
        self._local = threading.local()
        self.date_headers = []

    @property
    def last_date_header(self):
        return getattr(self._local, "date_header", None)

    @last_date_header.setter
    def last_date_header(self, value):
        self._local.date_header = value

    def _session(self):
        sess = getattr(self._local, "session", None)
        if sess is None:
            sess = requests.Session()
            self._local.session = sess
        return sess

    def request(self, method, url, headers=None, params=None):
        req_headers = dict(headers) if headers else {}
        req_headers.setdefault("User-Agent", USER_AGENT)
        resp = self._session().request(
            method, url, headers=req_headers, params=params, timeout=20
        )
        resp.raise_for_status()
        date_hdr = resp.headers.get("Date") or resp.headers.get("date")
        self.last_date_header = date_hdr
        self.date_headers.append(date_hdr)
        return resp.json()


def now_iso(t: float | None = None) -> str:
    """Format a Unix epoch timestamp as ISO-8601 UTC."""
    ts = time.time() if t is None else t
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def parse_iso_ms(value: str | None) -> int | None:
    """Parse an ISO-8601 string (including nanoseconds) to UTC ms epoch."""
    if not value or not isinstance(value, str):
        return None
    try:
        normalized = _FRAC_RE.sub(r".\1", value.strip())
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp() * 1000)
    except (TypeError, ValueError):
        return None


def parse_date_header_ms(value: str | None) -> int | None:
    """Parse an HTTP Date header into UTC ms epoch, or None on failure."""
    if not value or not isinstance(value, str):
        return None
    try:
        dt = email.utils.parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp() * 1000)
    except (TypeError, ValueError):
        return None


def _to_float(value) -> float | None:
    """Convert scalar value to float, returning None for missing/blank."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _unwrap_market_data(payload) -> dict:
    """Return payload['marketData'] if present, else payload (or {})."""
    if not isinstance(payload, dict):
        return {}
    if "marketData" in payload:
        inner = payload["marketData"]
        return inner if isinstance(inner, dict) else {}
    return payload


def _parse_ladder(raw_levels, descending: bool) -> list[list[float]]:
    """Parse book levels into sorted [px, qty] float pairs."""
    levels = []
    for lvl in raw_levels or []:
        if not isinstance(lvl, dict):
            continue
        px_obj = lvl.get("px")
        px_raw = px_obj.get("value") if isinstance(px_obj, dict) else px_obj
        px = _to_float(px_raw)
        qty = _to_float(lvl.get("qty"))
        if px is None or qty is None:
            continue
        levels.append([px, qty])
    levels.sort(key=lambda pair: pair[0], reverse=descending)
    return levels


def _touch_from_ladder(levels: list[list[float]]) -> tuple[float | None, float | None]:
    """Extract touch price (first element of sorted ladder) and summed qty."""
    if not levels:
        return None, None
    touch_px = levels[0][0]
    touch_qty = sum(qty for px, qty in levels if px == touch_px)
    return touch_px, touch_qty


def discover_in_scope(transport) -> list[tuple[dict, str]]:
    """Page sports markets and return in-scope (market, scope) pairs."""
    client = pmus_client.PmusClient(transport=transport)
    found = []
    seen_slugs = set()
    offset = 0

    while True:
        data = transport.request(
            "GET",
            f"{GATEWAY}/v1/markets",
            headers={"User-Agent": USER_AGENT},
            params={
                "active": "true",
                "closed": "false",
                "categories": "sports",
                "limit": PAGE_LIMIT,
                "offset": offset,
            },
        )
        markets = data.get("markets", [])
        for raw_market in markets:
            slug = raw_market.get("slug")
            if slug and slug in seen_slugs:
                continue
            scope = prop_scope(raw_market)
            if scope is None:
                continue
            if slug:
                seen_slugs.add(slug)
            market = dict(raw_market)
            if market.get("orderPriceMinTickSize") is None and slug:
                try:
                    detail = client.get_market_by_slug(slug)
                except Exception:
                    detail = None
                if isinstance(detail, dict):
                    if detail.get("orderPriceMinTickSize") is not None:
                        market["orderPriceMinTickSize"] = detail["orderPriceMinTickSize"]
                    if (
                        market.get("minimumTradeQty") is None
                        and detail.get("minimumTradeQty") is not None
                    ):
                        market["minimumTradeQty"] = detail["minimumTradeQty"]
            found.append((market, scope))
        if len(markets) < PAGE_LIMIT:
            break
        offset += PAGE_LIMIT

    return found


def build_row(
    market: dict,
    scope: str,
    bbo: dict | None,
    book: dict | None,
    exchange_ts_ms: int | None,
    ingest_t: float,
) -> dict:
    """Build a normalized prop-book tape row from market, BBO, and book."""
    bbo_data = _unwrap_market_data(bbo)
    book_data = _unwrap_market_data(book)

    bids = _parse_ladder(book_data.get("bids"), descending=True)
    offers = _parse_ladder(book_data.get("offers"), descending=False)
    has_book = bool(bids or offers)

    if has_book:
        bid, bid_size = _touch_from_ladder(bids)
        ask, ask_size = _touch_from_ladder(offers)
    else:
        bid = _to_float((bbo_data.get("bestBid") or {}).get("value"))
        ask = _to_float((bbo_data.get("bestAsk") or {}).get("value"))
        bid_size = None
        ask_size = None

    mid = (bid + ask) / 2.0 if (bid is not None and ask is not None) else None
    spread = (ask - bid) if (bid is not None and ask is not None) else None

    bid_levels = len(bids) if has_book else bbo_data.get("bidDepth")
    ask_levels = len(offers) if has_book else bbo_data.get("askDepth")
    bid_shares_total = _to_float(bbo_data.get("bidShares"))
    ask_shares_total = _to_float(bbo_data.get("askShares"))

    last = _to_float((bbo_data.get("lastTradePx") or {}).get("value"))
    oi = _to_float(bbo_data.get("openInterest"))
    state = bbo_data.get("state") or book_data.get("state")
    last_trade_ts = parse_iso_ms((bbo_data.get("lastPriceSample") or {}).get("ts"))

    return {
        "t": float(ingest_t),
        "ts": now_iso(float(ingest_t)),
        "source": "polymarket_us",
        "kind": "prop_book",
        "slug": market.get("slug"),
        "scope": scope,
        "smt": market.get("sportsMarketType"),
        "market_type": market.get("marketType"),
        "question": market.get("question"),
        "game_start": market.get("gameStartTime"),
        "tick_size": _to_float(market.get("orderPriceMinTickSize")),
        "min_qty": _to_float(market.get("minimumTradeQty")),
        "bid": bid,
        "ask": ask,
        "mid": mid,
        "spread": spread,
        "bid_size": bid_size,
        "ask_size": ask_size,
        "bid_levels": bid_levels,
        "ask_levels": ask_levels,
        "bid_shares_total": bid_shares_total,
        "ask_shares_total": ask_shares_total,
        "ob": {"bids": bids, "offers": offers},
        "last": last,
        "oi": oi,
        "state": state,
        "exchange_ts": exchange_ts_ms,
        "exchange_ts_src": "http_date",
        "quote_ts": exchange_ts_ms,
        "quote_ts_src": "http_date",
        "last_trade_ts": last_trade_ts,
        "ingest_ts": float(ingest_t),
        "recv_ts": float(ingest_t),
        "depth_unverified": bid_size is None or ask_size is None,
        "is_one_sided": (bid is None) != (ask is None),
        "is_placeholder_cap": (
            (bid is not None and bid >= 0.999)
            or (ask is not None and ask <= 0.001)
        ),
    }


def _build_meta_row(market: dict, scope: str, row: dict) -> dict:
    """Build the market metadata row corresponding to a captured book row."""
    return {
        "t": row["t"],
        "ts": row["ts"],
        "slug": market.get("slug"),
        "scope": scope,
        "smt": row["smt"],
        "question": row["question"],
        "game_start": row["game_start"],
        "tick": row["tick_size"],
        "min_qty": row["min_qty"],
    }


def run_pass(
    client,
    transport,
    tape_path,
    meta_path,
    limit=None,
    sports=None,
    pace_s=0.05,
    markets=None,
    log=print,
    workers=1,
) -> dict:
    """Execute one capture pass over in-scope prop markets and append JSONL.

    With workers > 1 the per-market fetches run on a thread pool (the
    gateway's documented limit is 25 req/s per source IP; the default
    CLI pool of 8 stays far under it). File writes stay on the calling
    thread, in completion order."""
    discovered = discover_in_scope(transport) if markets is None else list(markets)

    target = discovered
    if sports is not None:
        sports_set = set(sports)
        target = [(m, s) for m, s in target if s in sports_set]
    if limit is not None:
        target = target[:limit]

    by_scope: dict[str, int] = {}
    for _, scope in target:
        by_scope[scope] = by_scope.get(scope, 0) + 1

    for path in (tape_path, meta_path):
        parent = os.path.dirname(os.path.abspath(os.fspath(path)))
        if parent:
            os.makedirs(parent, exist_ok=True)

    written = 0
    errors = 0
    two_sided = 0
    one_sided = 0
    empty = 0
    missing_tick = 0

    def _job(item):
        market, scope = item
        slug = market.get("slug")
        ingest_t = time.time()
        bbo = client.get_bbo(slug)
        bbo_date_hdr = getattr(transport, "last_date_header", None)
        book = client.get_book(slug)
        book_date_hdr = getattr(transport, "last_date_header", None)
        exchange_ts_ms = parse_date_header_ms(book_date_hdr)
        if exchange_ts_ms is None:
            exchange_ts_ms = parse_date_header_ms(bbo_date_hdr)
        row = build_row(market, scope, bbo, book, exchange_ts_ms, ingest_t)
        if pace_s:
            time.sleep(pace_s)
        return row, _build_meta_row(market, scope, row)

    with open(tape_path, "a", encoding="utf-8") as tf, open(
        meta_path, "a", encoding="utf-8"
    ) as mf:
        def _record(result):
            nonlocal written, two_sided, one_sided, empty, missing_tick
            row, meta_row = result
            tf.write(json.dumps(row) + "\n")
            tf.flush()
            mf.write(json.dumps(meta_row) + "\n")
            mf.flush()
            written += 1
            if row["bid"] is not None and row["ask"] is not None:
                two_sided += 1
            elif row["is_one_sided"]:
                one_sided += 1
            else:
                empty += 1
            if row["tick_size"] is None:
                missing_tick += 1

        def _error(item, exc):
            nonlocal errors
            errors += 1
            if errors <= 3:
                log(f"poll error {item[0].get('slug')}: "
                    f"{type(exc).__name__}: {exc}")

        if workers and workers > 1:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futures = {ex.submit(_job, item): item for item in target}
                for fut in as_completed(futures):
                    try:
                        _record(fut.result())
                    except Exception as exc:
                        _error(futures[fut], exc)
        else:
            for item in target:
                try:
                    _record(_job(item))
                except Exception as exc:
                    _error(item, exc)

    return {
        "discovered_in_scope": len(discovered),
        "by_scope": by_scope,
        "written": written,
        "errors": errors,
        "two_sided": two_sided,
        "one_sided": one_sided,
        "empty": empty,
        "missing_tick": missing_tick,
    }


def _append_log(log_path: str, msg: str) -> None:
    with open(log_path, "a", encoding="utf-8") as lf:
        lf.write(f"{now_iso()} {msg}\n")


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Keyless one-pass Polymarket US player-prop orderbook capture."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Required: execute a single capture pass and exit.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional cap on the number of markets polled.",
    )
    parser.add_argument(
        "--sports",
        type=str,
        default=None,
        help="Optional comma-separated scopes to keep (e.g. nba,nhl).",
    )
    parser.add_argument(
        "--tape",
        type=str,
        default=DEFAULT_TAPE_PATH,
        help="Output JSONL tape path.",
    )
    parser.add_argument(
        "--meta",
        type=str,
        default=DEFAULT_META_PATH,
        help="Output JSONL market metadata path.",
    )
    parser.add_argument(
        "--pace",
        type=float,
        default=0.05,
        help="Seconds to sleep between markets (default: 0.05).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Concurrent fetch workers (default: 8; the gateway "
             "documents 25 req/s per source IP).",
    )
    return parser, parser.parse_args(argv)


def main(argv=None) -> int:
    parser, args = _parse_args(argv)
    if not args.once:
        parser.print_usage(sys.stderr)
        return 2

    sports = None
    if args.sports:
        sports = {s.strip().lower() for s in args.sports.split(",") if s.strip()}

    transport = HeaderTransport()
    client = pmus_client.PmusClient(transport=transport)

    _append_log(
        DEFAULT_LOG_PATH,
        f"start limit={args.limit} sports={sorted(sports) if sports else 'all'} "
        f"workers={args.workers}",
    )

    def _log_err(msg: str) -> None:
        _append_log(DEFAULT_LOG_PATH, msg)
        print(msg, file=sys.stderr)

    try:
        summary = run_pass(
            client=client,
            transport=transport,
            tape_path=args.tape,
            meta_path=args.meta,
            limit=args.limit,
            sports=sports,
            pace_s=args.pace,
            log=_log_err,
            workers=args.workers,
        )
    except Exception as exc:
        err_msg = f"discovery failed: {type(exc).__name__}: {exc}"
        _append_log(DEFAULT_LOG_PATH, err_msg)
        print(err_msg, file=sys.stderr)
        return 1

    _append_log(
        DEFAULT_LOG_PATH,
        (
            f"finish discovered={summary['discovered_in_scope']} "
            f"written={summary['written']} errors={summary['errors']}"
        ),
    )
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
