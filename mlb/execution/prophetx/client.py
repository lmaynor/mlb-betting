"""mlb.execution.prophetx.client -- ProphetX partner REST client (built DARK).

Safety posture:
- `production-readonly` is the default environment; every order-submission and cancellation
  method raises `ProductionNotEnabled` BEFORE any network call when running in
  `production-readonly`.
- `production-orders` is refused at construction time with `ProductionNotEnabled` unless
  `PROPHETX_PROD_ORDERS_ARMED=1` is present in the environment.
- `sandbox` is allowed for offline/test verification with fake sessions or sandbox credentials.
- NOTE ON QUANTITY SEMANTICS: `quantity` on `submit_order` is sent as USD stake (float, venue
  minimum $1.00). This semantics comes from a third-party adapter's reading of the official
  ProphetX reference and is NOT yet sandbox-verified.
"""

from __future__ import annotations

import os
import time
from typing import Any, Mapping

import requests

PROD_BASE_URL = "https://cash.api.prophetx.co/partner"
SANDBOX_BASE_URL = "https://api.sandbox.prophetx.dev/partner"
ORDERS_ARMED_ENV = "PROPHETX_PROD_ORDERS_ARMED"
USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
VALID_ENVIRONMENTS = frozenset({"sandbox", "production-readonly", "production-orders"})

_MAX_ATTEMPTS = 4
_DEFAULT_LIST_KEYS = ("items", "results", "records", "data")


class ProductionNotEnabled(RuntimeError):
    """Raised when an armed-only environment or order action is used without enablement."""


class ProphetXAPIError(RuntimeError):
    """HTTP or transport-level error returned by the ProphetX partner API."""

    def __init__(self, status_code: int, body: str = "", method: str = "", path: str = ""):
        prefix = f"{method} {path} -> " if method or path else ""
        super().__init__(f"{prefix}HTTP {status_code}: {body[:300]}")
        self.status_code = int(status_code)
        self.body = body
        self.method = method
        self.path = path


def _extract(payload: Any, *keys: str) -> list[dict]:
    """Tolerantly extract a list of dicts from ProphetX list/envelope payloads."""
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []

    data = payload.get("data")
    if isinstance(data, list):
        return data

    search_keys = tuple(keys) + _DEFAULT_LIST_KEYS
    if isinstance(data, dict):
        for key in search_keys:
            val = data.get(key)
            if isinstance(val, list):
                return val

    for key in search_keys:
        val = payload.get(key)
        if isinstance(val, list):
            return val

    return []


class ProphetXClient:
    """Minimal ProphetX partner REST client with pacing, 429 backoff, and 401 re-login."""

    def __init__(
        self,
        access_key: str | None = None,
        secret_key: str | None = None,
        environment: str = "production-readonly",
        session: requests.Session | None = None,
        base: str | None = None,
        pace_s: float = 1.2,
        timeout: float = 30.0,
        env: Mapping[str, str] | None = None,
    ):
        environ = os.environ if env is None else env
        if environment not in VALID_ENVIRONMENTS:
            raise ProductionNotEnabled(f"unknown ProphetX environment {environment!r}")
        if environment == "production-orders" and environ.get(ORDERS_ARMED_ENV) != "1":
            raise ProductionNotEnabled(
                f"production orders refused: set {ORDERS_ARMED_ENV}=1 to arm live ordering"
            )

        default_base = SANDBOX_BASE_URL if environment == "sandbox" else PROD_BASE_URL
        self.environment = environment
        self.base = (base or default_base).rstrip("/")
        self.access_key = access_key if access_key is not None else environ.get("PROPHETX_ACCESS_KEY")
        self.secret_key = secret_key if secret_key is not None else environ.get("PROPHETX_SECRET_KEY")
        self.pace_s = float(pace_s)
        self.timeout = float(timeout)
        self._session = session if session is not None else requests.Session()
        if hasattr(self._session, "headers") and isinstance(self._session.headers, dict):
            self._session.headers["User-Agent"] = USER_AGENT
        self._token: str | None = None
        self._last_req_ts: float = 0.0

    def _pace(self) -> None:
        if self.pace_s > 0.0 and self._last_req_ts > 0.0:
            wait = self.pace_s - (time.monotonic() - self._last_req_ts)
            if wait > 0.0:
                time.sleep(wait)
        self._last_req_ts = time.monotonic()

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        auth: bool = True,
        allow_relogin: bool = True,
    ) -> Any:
        if auth and not self._token:
            self.login()

        relogin_used = False
        for attempt in range(_MAX_ATTEMPTS):
            self._pace()
            headers = {"User-Agent": USER_AGENT}
            if auth and self._token:
                headers["Authorization"] = f"Bearer {self._token}"

            resp = self._session.request(
                method,
                self.base + path,
                params=params,
                json=body,
                headers=headers,
                timeout=self.timeout,
            )
            status = int(resp.status_code)
            text = getattr(resp, "text", "") or ""

            if status == 429:
                if attempt < _MAX_ATTEMPTS - 1:
                    time.sleep(5.0 * (2 ** attempt))
                    continue
                raise ProphetXAPIError(status, text, method, path)

            if status == 401:
                if auth and allow_relogin and not relogin_used and attempt < _MAX_ATTEMPTS - 1:
                    relogin_used = True
                    self.login()
                    continue
                raise ProphetXAPIError(status, text, method, path)

            if status >= 400:
                raise ProphetXAPIError(status, text, method, path)

            content = getattr(resp, "content", None)
            if content == b"":
                return {}
            return resp.json()

        raise ProphetXAPIError(429, "max attempts exceeded", method, path)

    def login(self) -> str:
        """Authenticate via POST /auth/login and cache the Bearer access_token."""
        if not (self.access_key and self.secret_key):
            raise ProphetXAPIError(401, "missing PROPHETX_ACCESS_KEY or PROPHETX_SECRET_KEY", "POST", "/auth/login")
        payload = self._request(
            "POST",
            "/auth/login",
            body={"access_key": self.access_key, "secret_key": self.secret_key},
            auth=False,
            allow_relogin=False,
        )
        token = None
        if isinstance(payload, dict):
            data = payload.get("data")
            if isinstance(data, dict):
                token = data.get("access_token")
            if not token:
                token = payload.get("access_token")
        if not token:
            raise ProphetXAPIError(401, "missing access_token in login response", "POST", "/auth/login")
        self._token = str(token)
        return self._token

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self._request("GET", path, params=params, auth=True)

    def _post(self, path: str, body: dict[str, Any] | None = None) -> Any:
        if self.environment == "production-readonly" and path != "/auth/login":
            raise ProductionNotEnabled(
                f"POST {path} refused: client environment is 'production-readonly'"
            )
        return self._request("POST", path, body=body, auth=True)

    # ---- read endpoints ----

    def get_balance(self) -> dict[str, Any]:
        """GET /v4/mm/get_balance -> unwrapped data dict."""
        resp = self._get("/v4/mm/get_balance")
        if isinstance(resp, dict) and isinstance(resp.get("data"), dict):
            return resp["data"]
        return resp if isinstance(resp, dict) else {}

    def available_balance(self) -> float:
        """Return float(balance) from get_balance()."""
        data = self.get_balance()
        return float(data.get("balance") or 0.0)

    def get_sport_events(self, tournament_id: int | str) -> list[dict]:
        """GET /mm/get_sport_events?tournament_id= -> list ([] on 404 empty slate)."""
        try:
            resp = self._get("/mm/get_sport_events", params={"tournament_id": tournament_id})
        except ProphetXAPIError as exc:
            if exc.status_code == 404:
                return []
            raise
        return _extract(resp, "sport_events", "events")

    def get_markets(self, event_id: int | str) -> list[dict]:
        """GET /v4/mm/get_markets?event_id= -> list of market dicts."""
        resp = self._get("/v4/mm/get_markets", params={"event_id": event_id})
        return _extract(resp, "markets")

    def get_price_ladder(self) -> Any:
        """GET /v4/mm/get_price_ladder -> venue price ladder payload."""
        resp = self._get("/v4/mm/get_price_ladder")
        if isinstance(resp, dict) and "data" in resp:
            return resp["data"]
        return resp

    def get_order_history(
        self,
        days: int = 59,
        *,
        from_ts: int | None = None,
        to_ts: int | None = None,
        limit: int = 1000,
    ) -> list[dict]:
        """GET /v4/mm/get_order_history -> list of historical/open order dicts.

        The venue rejects a bare call with HTTP 400 `missing_date_range`:
        `from` (epoch seconds) is required, and the from-to span may not
        exceed 60 days (verified live Dec 13-14, 2026). The default window is
        the trailing 59 days ending now; override with `days`, explicit
        `from_ts`/`to_ts` (epoch seconds), and `limit`.
        """
        to = int(time.time()) if to_ts is None else int(to_ts)
        frm = to - int(days) * 86400 if from_ts is None else int(from_ts)
        if to - frm > 60 * 86400:
            raise ValueError(
                f"order history range {to - frm}s exceeds the venue's 60-day maximum"
            )
        if to < frm:
            raise ValueError("order history `to` precedes `from`")
        params = {"from": frm, "to": to, "limit": int(limit)}
        resp = self._get("/v4/mm/get_order_history", params=params)
        return _extract(resp, "orders", "order_history")

    def get_order(self, order_id: str) -> dict[str, Any]:
        """GET /v4/mm/get_order/{order_id} -> unwrapped order dict."""
        resp = self._get(f"/v4/mm/get_order/{order_id}")
        if isinstance(resp, dict) and isinstance(resp.get("data"), dict):
            return resp["data"]
        return resp if isinstance(resp, dict) else {}

    def get_trades(self) -> list[dict]:
        """GET /v4/mm/get_trades -> list of trade/fill dicts."""
        resp = self._get("/v4/mm/get_trades")
        return _extract(resp, "trades")

    # ---- order endpoints (refused in production-readonly) ----

    def _require_order_env(self, action: str) -> None:
        if self.environment == "production-readonly":
            raise ProductionNotEnabled(
                f"{action} refused: client environment is 'production-readonly'"
            )

    def submit_order(
        self,
        strike_id: str,
        price: int,
        quantity: float,
        external_id: str,
        order_strategy: str = "ALO",
    ) -> dict[str, Any]:
        """POST /v4/mm/submit_order individually (batch endpoints disabled on default tier).

        `quantity` is sent as USD stake (float, venue minimum $1.00); this semantics comes from
        a third-party adapter's reading of the official reference and is NOT yet sandbox-verified.
        """
        self._require_order_env("submit_order")
        body = {
            "strike_id": strike_id,
            "price": int(price),
            "quantity": float(quantity),
            "external_id": external_id,
            "order_strategy": order_strategy,
        }
        resp = self._post("/v4/mm/submit_order", body=body)
        return resp if isinstance(resp, dict) else {"data": resp}

    def cancel_order(
        self,
        order_id: str | None = None,
        external_id: str | None = None,
    ) -> dict[str, Any]:
        """POST /v4/mm/cancel_order by order_id and/or external_id."""
        self._require_order_env("cancel_order")
        body: dict[str, Any] = {}
        if order_id is not None:
            body["order_id"] = order_id
        if external_id is not None:
            body["external_id"] = external_id
        if not body:
            raise ValueError("cancel_order requires order_id or external_id")
        resp = self._post("/v4/mm/cancel_order", body=body)
        return resp if isinstance(resp, dict) else {"data": resp}

    def cancel_all_orders(
        self,
        event_id: str | int | None = None,
        market_id: str | int | None = None,
    ) -> dict[str, Any]:
        """POST /v4/mm/cancel_all_orders, optionally scoped to event_id and/or market_id."""
        self._require_order_env("cancel_all_orders")
        body: dict[str, Any] = {}
        if event_id is not None:
            body["event_id"] = event_id
        if market_id is not None:
            body["market_id"] = market_id
        resp = self._post("/v4/mm/cancel_all_orders", body=body)
        return resp if isinstance(resp, dict) else {"data": resp}
