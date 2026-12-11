"""Kalshi venue access for the NBA executor.

Construction follows the proven Nov 29 live-session pattern
(babysit_value2.py / live_executor.py): production keys are fetched
from Secret Manager (kalshi-prod-api-key-id, kalshi-prod-private-key)
into memory at client-build time. They are never written to disk,
never logged, never placed in any file this package writes.

GEO-BLOCKS: Kalshi intermittently rejects order POSTs from this VM
with HTTP 403 ("Trading is not currently allowed in Washington...")
because the egress pool sometimes geolocates to WA. The venue layer
classifies those separately from genuine rejections and retries on a
FRESH connection (rebuilt client/session), bounded by config. A 403
fills nothing, but a retry reuses the same deterministic
client_order_id, so a retry can never double an order that secretly
landed; ambiguous outcomes are resolved by reconciling against the
venue's orders/fills, never by blind resubmission.
"""
import subprocess
import sys
import time
from dataclasses import dataclass, field

REPO_PATH = "/home/hatch/workspace/mlb-betting-combined"
GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
GCP_PROJECT = "concrete-crow-445205-m4"
SECRET_KEY_ID = "kalshi-prod-api-key-id"
SECRET_PRIVKEY = "kalshi-prod-private-key"

GEO_MARKERS = ("not currently allowed", "washington", "geographic",
               "could not be satisfied")


def _fetch_secret(name):
    r = subprocess.run([GCLOUD, "secrets", "versions", "access", "latest",
                        "--secret", name, "--project", GCP_PROJECT],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"secret fetch failed for {name}")
    return r.stdout


def build_client(env_name):
    """Build a KalshiClient for env_name (PROD_QUOTES_ENV or
    PROD_READONLY_ENV from mlb.execution.kalshi.client). Keys live only
    in this process's memory. Constructing the production-quotes client
    raises unless KALSHI_PROD_QUOTES_ARMED=1 — that refusal is a feature
    of the lock pattern, not an error to catch here."""
    if REPO_PATH not in sys.path:
        sys.path.insert(0, REPO_PATH)
    from mlb.execution.kalshi.client import KalshiClient
    key_id = _fetch_secret(SECRET_KEY_ID).decode().strip()
    pem = _fetch_secret(SECRET_PRIVKEY)
    if len(key_id) != 36:
        raise RuntimeError(f"production key id length {len(key_id)} != 36")
    return KalshiClient(env_name, key_id, pem)


def is_geo_block(exc):
    """Classify an order-POST failure as a geo-block (retry on a fresh
    connection) vs a genuine rejection (do not retry)."""
    status = getattr(exc, "status", None)
    body = (getattr(exc, "body", None) or str(exc)).lower()
    if status is not None and status != 403:
        return False
    if status is None and "403" not in str(exc):
        return False
    return any(m in body for m in GEO_MARKERS) or "<html" in body


def is_duplicate_coid(exc):
    body = (getattr(exc, "body", None) or str(exc)).lower()
    return "client_order_id" in body and ("duplicate" in body
                                          or "already" in body)


@dataclass
class SubmitResult:
    status: str            # FILLED | PARTIAL | NO_FILL | REJECTED |
                           # GEO_BLOCKED | UNKNOWN
    contracts: float = 0.0
    vwap: float = None
    fees: float = 0.0
    order_id: str = None
    geo_blocks: int = 0
    notes: list = field(default_factory=list)


class KalshiVenue:
    """Order submission + account truth, over an injected client
    factory (factory(rebuild=True) must return a client on a fresh
    session). Injection keeps this unit-testable without the venue."""

    def __init__(self, client_factory, config, log):
        self._factory = client_factory
        self.cfg = config
        self.log = log
        self._client = None
        self._shards = {}

    def client(self, rebuild=False):
        if self._client is None or rebuild:
            self._client = self._factory(rebuild)
        return self._client

    # ---------- account truth ----------
    def positions(self):
        from fills import parse_positions
        return parse_positions(self.client().market_positions())

    def position_of(self, ticker):
        return self.positions().get(ticker, 0.0)

    def balance_usd(self):
        b = self.client().get_balance()
        if b.get("balance_dollars") is not None:
            return float(b["balance_dollars"])
        if b.get("balance") is not None:
            return float(b["balance"]) / 100.0
        return None

    def fills_for_order(self, order_id):
        from fills import parse_fills
        return parse_fills(self.client().get_fills(order_id=order_id))

    def fills_for_ticker(self, ticker, min_ts=None):
        from fills import parse_fills
        return parse_fills(self.client().get_fills(ticker=ticker,
                                                   min_ts=min_ts))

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

    # ---------- submission ----------
    def submit(self, *, ticker, coid, book_side, count, price):
        """IOC order with geo-block retry + venue reconciliation.
        book_side 'bid' = buy YES; 'ask' = sell YES (we only ever trade
        YES contracts on team tickers). Returns a SubmitResult whose
        contracts/vwap/fees come from VENUE FILLS, never from the
        request."""
        if REPO_PATH not in sys.path:
            sys.path.insert(0, REPO_PATH)
        from mlb.execution.kalshi.client import KalshiAPIError
        action = "buy" if book_side == "bid" else "sell"
        order_id = None
        geo_blocks = 0
        notes = []
        attempts = 1 + int(self.cfg.geo_block_retries)
        for attempt in range(1, attempts + 1):
            client = self.client(rebuild=(attempt > 1))
            try:
                resp = client.create_order(
                    ticker=ticker, client_order_id=coid,
                    book_side=book_side, count=float(count),
                    price=float(price),
                    time_in_force="immediate_or_cancel",
                    exchange_index=self.shard_of(ticker))
                order_id = (resp.get("order") or {}).get("order_id") \
                    or resp.get("order_id")
                break
            except KalshiAPIError as e:
                if is_geo_block(e):
                    geo_blocks += 1
                    notes.append(f"attempt {attempt}: GEO_BLOCK 403")
                    self.log(f"GEO_BLOCK {ticker} attempt {attempt}: "
                             f"{str(e)[:200]}")
                    if attempt < attempts:
                        time.sleep(min(5.0 * attempt, 20.0))
                        continue
                    return SubmitResult("GEO_BLOCKED", geo_blocks=geo_blocks,
                                        notes=notes)
                if is_duplicate_coid(e):
                    notes.append(f"attempt {attempt}: duplicate coid "
                                 f"(earlier attempt landed)")
                    break
                if e.status and 400 <= e.status < 500:
                    notes.append(f"attempt {attempt}: rejected {e.status}")
                    return SubmitResult("REJECTED", geo_blocks=geo_blocks,
                                        notes=notes)
                notes.append(f"attempt {attempt}: ambiguous {e.status}; "
                             f"reconciling, not resubmitting")
                break
            except Exception as e:      # timeouts etc: ambiguous
                notes.append(f"attempt {attempt}: transport error "
                             f"{type(e).__name__}; reconciling")
                break
        # ---- reconcile from venue truth ----
        time.sleep(self.cfg.fill_read_lag_s)
        fills = []
        try:
            if order_id:
                fills = self.fills_for_order(order_id)
            else:
                o = self.find_order(coid, ticker)
                if o:
                    order_id = o.get("order_id")
                    fills = self.fills_for_order(order_id)
        except Exception as e:
            notes.append(f"fills reconcile failed: {e}")
            return SubmitResult("UNKNOWN", order_id=order_id,
                                geo_blocks=geo_blocks, notes=notes)
        from fills import summarize_fills
        s = summarize_fills(fills, action=action, side="yes")
        if s["contracts"] <= 0:
            status = "NO_FILL" if order_id else "UNKNOWN"
            return SubmitResult(status, order_id=order_id,
                                geo_blocks=geo_blocks, notes=notes)
        status = "FILLED" if s["contracts"] >= float(count) else "PARTIAL"
        return SubmitResult(status, contracts=s["contracts"],
                            vwap=s["vwap"], fees=s["fees"],
                            order_id=order_id, geo_blocks=geo_blocks,
                            notes=notes)
