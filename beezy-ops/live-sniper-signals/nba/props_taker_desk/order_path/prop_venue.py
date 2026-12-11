"""Kalshi venue access for the prop taker order path.

This module WRAPS the game-line executor's plumbing; it does not
fork it:

  - The client is mlb.execution.kalshi.client.KalshiClient, built by
    the executor's venue.build_client (production keys fetched from
    Secret Manager into memory at build time; never on disk, never
    logged).
  - Fill/position parsing is the executor's fills.py — the strict
    parser written after the Nov 29 babysitter flaw (contracts in
    count_fp, prices in yes_price_dollars / no_price_dollars; a
    malformed fill raises instead of silently zeroing). Venue fills
    outrank local logs everywhere in this package.
  - Geo-block / duplicate-coid classification is the executor's
    venue.is_geo_block / is_duplicate_coid, reused verbatim.

What is prop-specific here: orders are good_till_canceled LIMIT
orders at the desk's decision price (the executor's game-line flow
is IOC), they may buy the NO side (buying NO = an "ask" order, sell
YES at 1 - price), and fills are POLLED after submission rather
than read once.

Defense in depth on the lock: PropVenue refuses to submit unless
its injected armed_check() passes at submit time, so even a caller
bug cannot turn a client construction into a submission while the
owner's keys are unturned.
"""
import os
import sys
import time
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
EXECUTOR_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "executor"))
REPO_PATH = "/home/hatch/workspace/mlb-betting-combined"
for _p in (HERE, EXECUTOR_DIR, REPO_PATH):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fills as exec_fills            # executor's strict venue parser
import venue as exec_venue            # build_client + error classes
from orders import build_create_kwargs
from config import SERIES_TICKER


class NotArmedError(RuntimeError):
    pass


@dataclass
class PropSubmitResult:
    status: str            # FILLED | PARTIAL | RESTING | NO_FILL |
                           # REJECTED | GEO_BLOCKED | UNKNOWN
    contracts: float = 0.0     # from VENUE FILLS, never the request
    vwap: float = None         # of the traded side's price
    fees: float = 0.0
    order_id: str = None
    geo_blocks: int = 0
    notes: list = field(default_factory=list)


@dataclass
class ReconcileResult:
    ok: bool
    unexplained_positions: dict = field(default_factory=dict)
    unexplained_orders: list = field(default_factory=list)
    positions: dict = field(default_factory=dict)
    resting_orders: list = field(default_factory=list)


class PropVenue:
    """Order submission + account truth over an injected client
    factory (factory(rebuild=True) returns a client on a fresh
    session). Injection keeps this unit-testable without the venue,
    exactly as in the game-line executor."""

    def __init__(self, client_factory, config, log, armed_check):
        self._factory = client_factory
        self.cfg = config
        self.log = log
        self._armed_check = armed_check
        self._client = None
        self._shards = {}

    def client(self, rebuild=False):
        if self._client is None or rebuild:
            self._client = self._factory(rebuild)
        return self._client

    # ---------- account truth (read-only) ----------
    def positions(self):
        return exec_fills.parse_positions(self.client().market_positions())

    def resting_orders(self):
        return self.client().get_orders(status="resting")

    def fills_for_order(self, order_id):
        return exec_fills.parse_fills(
            self.client().get_fills(order_id=order_id))

    def fills_for_ticker(self, ticker, min_ts=None):
        return exec_fills.parse_fills(
            self.client().get_fills(ticker=ticker, min_ts=min_ts))

    def find_order(self, coid, ticker):
        for o in self.client().get_orders(ticker=ticker):
            if o.get("client_order_id") == coid:
                return o
        return None

    def shard_of(self, ticker):
        if ticker not in self._shards:
            m = self.client().get_market(ticker)
            self._shards[ticker] = int(m.get("exchange_index", 0))
        return self._shards[ticker]

    # ---------- reconciliation ----------
    def reconcile(self, ledger):
        """Read-only. Every nonzero KXNBAREB position and every
        resting KXNBAREB order on the account must be explained by
        the ledger (a ticker we submitted to, an order coid we
        issued). Anything unexplained halts entries: it means the
        account holds prop exposure this path did not create (a
        manual trade, another lane, a lost state file) and trading
        on top of it blind is how accounts get doubled positions."""
        pos = {tk: v for tk, v in self.positions().items()
               if tk.startswith(SERIES_TICKER) and v}
        resting = [o for o in self.resting_orders()
                   if (o.get("ticker") or "").startswith(SERIES_TICKER)]
        known_t = ledger.known_tickers()
        known_c = ledger.known_coids()
        unexp_pos = {tk: v for tk, v in pos.items() if tk not in known_t}
        unexp_ord = [o for o in resting
                     if o.get("client_order_id") not in known_c]
        return ReconcileResult(ok=not unexp_pos and not unexp_ord,
                               unexplained_positions=unexp_pos,
                               unexplained_orders=unexp_ord,
                               positions=pos, resting_orders=resting)

    # ---------- submission ----------
    def submit_limit(self, intent):
        """Submit the intent as a GTC limit order at the decision
        price, with the executor's geo-block discipline (fresh
        connection per retry, same deterministic coid, ambiguous
        outcomes resolved by reconciliation, never blind resubmit),
        then poll venue fills until the order fills, dies, or the
        poll window ends (RESTING). Accounting comes from venue
        fills only."""
        if not self._armed_check():
            raise NotArmedError(
                "submit refused: the prop order path is not armed "
                "(PROP_EXEC_LIVE / KALSHI_PROD_QUOTES_ARMED / "
                "LIVE.LOCK — see config.py)")
        from mlb.execution.kalshi.client import KalshiAPIError
        kwargs = build_create_kwargs(
            intent, exchange_index=self.shard_of(intent.ticker))
        order_id = None
        geo_blocks = 0
        notes = []
        attempts = 1 + int(self.cfg.geo_block_retries)
        for attempt in range(1, attempts + 1):
            client = self.client(rebuild=(attempt > 1))
            try:
                resp = client.create_order(**kwargs)
                order_id = (resp.get("order") or {}).get("order_id") \
                    or resp.get("order_id")
                break
            except KalshiAPIError as e:
                if exec_venue.is_geo_block(e):
                    geo_blocks += 1
                    notes.append(f"attempt {attempt}: GEO_BLOCK 403")
                    self.log(f"GEO_BLOCK {intent.ticker} attempt "
                             f"{attempt}: {str(e)[:200]}")
                    if attempt < attempts:
                        time.sleep(min(5.0 * attempt, 20.0))
                        continue
                    return PropSubmitResult("GEO_BLOCKED",
                                            geo_blocks=geo_blocks,
                                            notes=notes)
                if exec_venue.is_duplicate_coid(e):
                    notes.append(f"attempt {attempt}: duplicate coid "
                                 f"(earlier attempt landed)")
                    break
                if e.status and 400 <= e.status < 500:
                    notes.append(f"attempt {attempt}: rejected {e.status}")
                    return PropSubmitResult("REJECTED",
                                            geo_blocks=geo_blocks,
                                            notes=notes)
                notes.append(f"attempt {attempt}: ambiguous {e.status}; "
                             f"reconciling, not resubmitting")
                break
            except Exception as e:      # timeouts etc: ambiguous
                notes.append(f"attempt {attempt}: transport error "
                             f"{type(e).__name__}; reconciling")
                break
        if not order_id:
            o = self.find_order(intent.client_order_id, intent.ticker)
            if o:
                order_id = o.get("order_id")
        if not order_id:
            return PropSubmitResult("UNKNOWN", geo_blocks=geo_blocks,
                                    notes=notes + ["no order_id and no "
                                                   "order found by coid"])
        # ---- poll venue fills (venue truth, never the request) ----
        time.sleep(self.cfg.fill_read_lag_s)
        deadline = time.time() + float(self.cfg.fill_timeout_s)
        summary = {"contracts": 0.0, "vwap": None, "fees": 0.0, "n": 0}
        while True:
            try:
                fills = self.fills_for_order(order_id)
                summary = exec_fills.summarize_fills(
                    fills, action="buy", side=intent.side)
            except Exception as e:
                notes.append(f"fill poll failed: {e}")
                return PropSubmitResult("UNKNOWN", order_id=order_id,
                                        geo_blocks=geo_blocks,
                                        notes=notes)
            if summary["contracts"] >= float(intent.contracts):
                return PropSubmitResult(
                    "FILLED", contracts=summary["contracts"],
                    vwap=summary["vwap"], fees=summary["fees"],
                    order_id=order_id, geo_blocks=geo_blocks, notes=notes)
            o = self.find_order(intent.client_order_id, intent.ticker)
            if o is not None and o.get("status") in ("canceled",
                                                     "executed"):
                status = "PARTIAL" if summary["contracts"] > 0 \
                    else "NO_FILL"
                return PropSubmitResult(
                    status, contracts=summary["contracts"],
                    vwap=summary["vwap"], fees=summary["fees"],
                    order_id=order_id, geo_blocks=geo_blocks,
                    notes=notes + [f"order terminal ({o.get('status')})"])
            if time.time() >= deadline:
                status = "PARTIAL" if summary["contracts"] > 0 \
                    else "RESTING"
                return PropSubmitResult(
                    status, contracts=summary["contracts"],
                    vwap=summary["vwap"], fees=summary["fees"],
                    order_id=order_id, geo_blocks=geo_blocks,
                    notes=notes + [f"poll window ended ({status.lower()})"])
            time.sleep(float(self.cfg.fill_poll_s))

    def cancel(self, order_id, ticker):
        """Cancel a resting order (client.cancel_order routes via
        market_ticker, per the V2 rule documented in client.py),
        then confirm from venue reads: the order is gone from the
        resting list; any fills it gathered stand."""
        resp = self.client().cancel_order(order_id, ticker=ticker)
        time.sleep(self.cfg.fill_read_lag_s)
        still = [o for o in self.resting_orders()
                 if o.get("order_id") == order_id]
        fills = self.fills_for_order(order_id)
        return {"order_id": order_id, "cancel_response": resp,
                "still_resting": bool(still),
                "fills": exec_fills.summarize_fills(fills)}


def build_live_venue(cfg, log, armed_check):
    """Production-quotes venue (submission-capable). Constructing
    the client raises unless KALSHI_PROD_QUOTES_ARMED=1 — that
    refusal is part of the lock pattern."""
    from mlb.execution.kalshi.client import PROD_QUOTES_ENV
    return PropVenue(
        lambda rebuild=False: exec_venue.build_client(PROD_QUOTES_ENV),
        cfg, log, armed_check)


def build_readonly_venue(cfg, log):
    """Read-only venue for reconciliation (the executor's shadow
    smoke precedent): the production-readonly client refuses every
    non-GET at the request layer, so no order can leave it even by
    mistake. Its armed_check is permanently False."""
    from mlb.execution.kalshi.client import PROD_READONLY_ENV
    return PropVenue(
        lambda rebuild=False: exec_venue.build_client(PROD_READONLY_ENV),
        cfg, log, armed_check=lambda: False)
