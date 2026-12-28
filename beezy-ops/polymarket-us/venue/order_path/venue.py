"""Venue wrapper for Polymarket US — the only network-touching module
in the order path, and the only place key values are read.

Defense in depth, mirroring the Kalshi lanes:
  * submit() re-checks the triple lock and raises NotArmedError
    BEFORE the client factory is invoked — in the shipped state the
    order-capable client is never even constructed.
  * A submit is impossible without a fresh preview receipt for the
    identical request params (preview is mandatory, by construction).
  * Caps are checked (ledger.check_caps) before any venue write, and
    a pre-entry reconciliation must pass: any position or open order
    this path's ledger cannot explain halts the entry.
  * After a venue-acknowledged submit, the order is read back and
    the fill state recorded; the ledger is only mutated after the
    venue acknowledges.

Dry mode never touches this module's real client: the executor
injects RecordingClient, whose create() raises if ever called.
"""
import hashlib
import json
import math
import os
import time

from . import config as cfgmod
from .audit import audit
from .ledger import check_caps, NOT_ARMED, NO_PREVIEW, STALE_PREVIEW
from .orders import OrderRejected

PUBLIC_MARKET_URL = "https://gateway.polymarket.us/v1/market/slug/{slug}"
USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
MARKET_RECORD_UNAVAILABLE = "MARKET_RECORD_UNAVAILABLE"


class NotArmedError(Exception):
    pass


class KeysMissingError(Exception):
    pass


class MarketRecordError(Exception):
    pass


class ReconcileHalt(Exception):
    def __init__(self, report):
        super().__init__(f"reconcile halt: {report}")
        self.report = report


def _sanitize_no_proxy(env):
    """pm.py's environment quirk: the stock no_proxy on this VM
    contains a bracketed IPv6 entry that crashes httpx when the SDK
    builds its client. Sanitize in-process before construction."""
    for var in ("no_proxy", "NO_PROXY"):
        val = env.get(var)
        if val and "[" in val:
            env[var] = ",".join(p for p in val.split(",") if "[" not in p)


def market_tick(record) -> float:
    """Extract and validate orderPriceMinTickSize (str or number)."""
    if not isinstance(record, dict):
        raise MarketRecordError("market record is missing or invalid")
    raw = record.get("orderPriceMinTickSize")
    if raw is None or isinstance(raw, bool):
        raise MarketRecordError("market record missing orderPriceMinTickSize")
    try:
        tick = float(raw)
    except (TypeError, ValueError) as exc:
        raise MarketRecordError(
            f"invalid orderPriceMinTickSize: {raw!r}") from exc
    if not math.isfinite(tick) or tick <= 0:
        raise MarketRecordError(
            f"non-positive orderPriceMinTickSize: {raw!r}")
    return tick


def market_min_qty(record):
    """Return float(minimumTradeQty) from a market record, or None."""
    if not isinstance(record, dict):
        return None
    raw = record.get("minimumTradeQty")
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool):
        raise MarketRecordError(f"invalid minimumTradeQty: {raw!r}")
    try:
        return float(raw)
    except (TypeError, ValueError) as exc:
        raise MarketRecordError(
            f"invalid minimumTradeQty: {raw!r}") from exc


def fetch_market_record(slug: str) -> dict:
    """Keyless public fetch for a market record by slug."""
    import requests

    _sanitize_no_proxy(os.environ)
    url = PUBLIC_MARKET_URL.format(slug=slug)
    try:
        resp = requests.get(
            url, headers={"User-Agent": USER_AGENT}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise MarketRecordError(
            f"failed to fetch market record for {slug!r}: {exc}") from exc
    if not isinstance(data, dict):
        raise MarketRecordError(
            f"unexpected market payload for {slug!r}: {type(data).__name__}")
    market = data.get("market", data)
    if not isinstance(market, dict):
        raise MarketRecordError(
            f"unexpected market object for {slug!r}: {type(market).__name__}")
    market_tick(market)
    return market


def build_client(env=None):
    """THE single client-construction site. Reads the two key values
    from the environment and hands them to the SDK; never logs, never
    persists. Raises KeysMissingError when either is absent."""
    env = os.environ if env is None else env
    key_id = env.get(cfgmod.KEY_ID_ENV)
    secret = env.get(cfgmod.SECRET_ENV)
    if not (key_id and secret):
        raise KeysMissingError(
            f"{cfgmod.KEY_ID_ENV} / {cfgmod.SECRET_ENV} not set in the "
            "environment; keys are provisioned by the owner only.")
    _sanitize_no_proxy(os.environ)
    from polymarket_us import PolymarketUS
    return PolymarketUS(key_id=key_id, secret_key=secret)


class RecordingClient:
    """Dry-mode stand-in with no network capability. preview() echoes
    the request in the venue's response shape; create() is a tripwire
    that must never be reached in dry mode."""

    class _Orders:
        def preview(self, params):
            req = params["request"]
            return {"order": {**req, "id": "", "state": "DRY_PREVIEW",
                              "cumQuantity": 0,
                              "leavesQuantity": req["quantity"]}}

        def create(self, params):  # pragma: no cover - tripwire
            raise AssertionError("RecordingClient.create reached: "
                                 "dry mode must never submit")

        def list(self, params=None):
            return {"orders": []}

        def retrieve(self, order_id):
            return {"order": {"id": order_id, "state": "DRY"}}

    class _Portfolio:
        def positions(self, params=None):
            return {"positions": []}

    class _Account:
        def balances(self):
            return {"balances": []}

    def __init__(self):
        self.orders = self._Orders()
        self.portfolio = self._Portfolio()
        self.account = self._Account()


def _fingerprint(params) -> str:
    return hashlib.sha256(
        json.dumps(params, sort_keys=True).encode()).hexdigest()


class PMUSVenue:
    def __init__(self, cfg, ledger, audit_path, client_factory=build_client,
                 env=None, lock_path=None, kill_path=None,
                 market_fetcher=None):
        self.cfg = cfg
        self.ledger = ledger
        self.audit_path = audit_path
        self._factory = client_factory
        self._env = env
        self._lock_path = lock_path or cfgmod.LOCK_PATH
        self._kill_path = kill_path or cfgmod.KILL_PATH
        self._market_fetcher = market_fetcher or fetch_market_record
        self._client = None
        self._previews = {}   # fingerprint -> (ts, response summary)

    def _build_create_params(self, intent):
        record = self._market_fetcher(intent.market_slug)
        tick = market_tick(record)
        min_qty = market_min_qty(record)
        return intent.to_create_params(tick=tick, min_qty=min_qty)

    # ---------- client (lazy; submit() gates construction) --------
    def client(self):
        if self._client is None:
            self._client = self._factory(self._env)
        return self._client

    def inject_client(self, client):
        """Tests and dry mode inject their client here."""
        self._client = client
        return self

    # ---------- preview (mandatory before any submit) -------------
    def preview(self, intent):
        params = self._build_create_params(intent)
        resp = self.client().orders.preview({"request": params})
        order = resp.get("order", resp) if isinstance(resp, dict) else {}
        summary = {
            "marketSlug": order.get("marketSlug", intent.market_slug),
            "state": order.get("state"),
            "cumQuantity": order.get("cumQuantity"),
            "leavesQuantity": order.get("leavesQuantity"),
            "avgPx": (order.get("avgPx") or {}).get("value"),
        }
        fp = _fingerprint(params)
        self._previews[fp] = (time.time(), summary)
        audit(self.audit_path, "preview", slug=intent.market_slug,
              intent=intent.intent, price=intent.limit_price,
              qty=intent.quantity, premium_usd=intent.premium_usd,
              fee_bound_usd=intent.fee_bound_usd, fingerprint=fp,
              venue_state=summary["state"])
        return {"fingerprint": fp, "summary": summary}

    # ---------- dry verdict (no venue write, ever) ----------------
    def dry_verdict(self, intent):
        intent.validate()
        refusal = check_caps(intent, self.ledger, self.cfg,
                             cfgmod.kill_switch_active(self._kill_path))
        if refusal:
            return {"verdict": "REFUSED", "reason": refusal}
        try:
            params = self._build_create_params(intent)
        except MarketRecordError:
            return {"verdict": "REFUSED",
                    "reason": MARKET_RECORD_UNAVAILABLE}
        return {"verdict": "WOULD_SUBMIT",
                "params": params,
                "premium_usd": intent.premium_usd,
                "fee_bound_usd": intent.fee_bound_usd}

    # ---------- reconciliation (read-only) -------------------------
    def reconcile(self):
        c = self.client()
        open_orders = c.orders.list().get("orders", [])
        positions = c.portfolio.positions()
        pos_list = (positions.get("positions", [])
                    if isinstance(positions, dict) else [])
        known_ids = self.ledger.known_order_ids()
        known_slugs = self.ledger.known_slugs()
        unexplained_orders = [
            o.get("id") for o in open_orders
            if o.get("id") not in known_ids]
        unexplained_positions = []
        for p in pos_list:
            slug = p.get("marketSlug") or p.get("slug") or ""
            qty = p.get("netPositionDecimal") or p.get("quantity") or 0
            try:
                nonzero = float(qty) != 0.0
            except (TypeError, ValueError):
                nonzero = True
            if nonzero and slug not in known_slugs:
                unexplained_positions.append(slug)
        ok = not unexplained_orders and not unexplained_positions
        report = {"ok": ok,
                  "open_orders": len(open_orders),
                  "positions": len(pos_list),
                  "unexplained_orders": unexplained_orders,
                  "unexplained_positions": unexplained_positions}
        audit(self.audit_path, "reconcile", **report)
        return report

    # ---------- submit (the only write; hard-gated) ----------------
    def submit(self, intent):
        # 1. Triple lock FIRST — before the client factory can run.
        if not cfgmod.live_armed(self._env, self._lock_path):
            raise NotArmedError(
                "triple lock not satisfied "
                f"({cfgmod.LIVE_ENV}=1 + {cfgmod.PROD_ARM_ENV}=1 + "
                "LIVE.LOCK removed); submission unreachable")
        # 2. Kill switch + caps.
        refusal = check_caps(intent, self.ledger, self.cfg,
                             cfgmod.kill_switch_active(self._kill_path))
        if refusal:
            audit(self.audit_path, "refused", reason=refusal,
                  slug=intent.market_slug)
            return {"verdict": "REFUSED", "reason": refusal}
        # 3. Fetch market record and build params with its tick/min-qty.
        params = self._build_create_params(intent)
        # 4. Fresh preview of the identical params is mandatory.
        fp = _fingerprint(params)
        got = self._previews.get(fp)
        if got is None:
            audit(self.audit_path, "refused", reason=NO_PREVIEW,
                  slug=intent.market_slug)
            return {"verdict": "REFUSED", "reason": NO_PREVIEW}
        if time.time() - got[0] > self.cfg.preview_freshness_s:
            audit(self.audit_path, "refused", reason=STALE_PREVIEW,
                  slug=intent.market_slug)
            return {"verdict": "REFUSED", "reason": STALE_PREVIEW}
        # 4. Pre-entry reconciliation must pass.
        report = self.reconcile()
        if not report["ok"]:
            raise ReconcileHalt(report)
        # 5. The venue write.
        resp = self.client().orders.create(params)
        order_id = resp.get("id") if isinstance(resp, dict) else None
        if not order_id:
            raise RuntimeError(f"venue returned no order id: {resp!r}")
        self.ledger.record_submission(intent, order_id)
        audit(self.audit_path, "submit", slug=intent.market_slug,
              intent=intent.intent, price=intent.limit_price,
              qty=intent.quantity, premium_usd=intent.premium_usd,
              fee_bound_usd=intent.fee_bound_usd, order_id=order_id)
        # 6. Post-entry read-back until the IOC settles or timeout.
        deadline = time.time() + self.cfg.fill_timeout_s
        final = {}
        while True:
            got_order = self.client().orders.retrieve(order_id)
            final = got_order.get("order", got_order) \
                if isinstance(got_order, dict) else {}
            state = final.get("state", "")
            if state not in ("ORDER_STATE_PENDING_NEW",
                             "ORDER_STATE_PENDING_RISK",
                             "ORDER_STATE_NEW") \
                    or time.time() >= deadline:
                break
            time.sleep(self.cfg.fill_poll_s)
        audit(self.audit_path, "fill_read", order_id=order_id,
              state=final.get("state"),
              cum_qty=final.get("cumQuantity"),
              avg_px=(final.get("avgPx") or {}).get("value"))
        return {"verdict": "SUBMITTED", "order_id": order_id,
                "state": final.get("state"),
                "cum_qty": final.get("cumQuantity")}
