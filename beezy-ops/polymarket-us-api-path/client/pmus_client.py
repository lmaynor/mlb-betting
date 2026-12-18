#!/usr/bin/env python3
"""Polymarket US (QCX) read-only API client skeleton — OPS-69 prep.

Scope, deliberately narrow:
- Public market-data reads against the keyless gateway
  (https://gateway.polymarket.us): market list, market by slug, BBO, book.
- Authenticated READS against https://api.polymarket.us (positions,
  balances), signed with the documented Ed25519 scheme.
- Order placement is a STUB that raises. It sits behind the
  deliberate-enablement lock (LIVE.LOCK file present in this directory
  AND PMUS_API_PATH_LIVE unset => locked), and even unlocked it refuses:
  live orders are owner-run only (see ../SUBMIT-PACKAGE.md) or go through
  the OPS-27 dark wrapper at ~/workspace/polymarket-us/venue/order_path/.

Credentials are referenced by Secret Manager entry NAME only
(polymarket-us-key-id / polymarket-us-private-key). At runtime the values
are expected in the environment (POLYMARKET_KEY_ID /
POLYMARKET_SECRET_KEY), placed there by the owner's secure flow. This
module never reads credential files and never prints, logs, or persists
a credential value.

Signing scheme (Polymarket US developer docs, as published): headers
X-PM-Access-Key (Key ID), X-PM-Timestamp (milliseconds),
X-PM-Signature = base64(Ed25519_sign(timestamp + method + path)).
The secret key is base64; its first 32 decoded bytes are the Ed25519
seed. Timestamps must be within 30 seconds of server time.
"""
from __future__ import annotations

import base64
import os
import time
from dataclasses import dataclass

# Environment quirk (this VM): the stock no_proxy contains a bracketed
# IPv6 entry that crashes httpx/requests URL parsing. Drop bracketed
# entries; harmless elsewhere. Same sanitization as pm.py / OPS-27.
for _var in ("no_proxy", "NO_PROXY"):
    _val = os.environ.get(_var)
    if _val and "[" in _val:
        os.environ[_var] = ",".join(p for p in _val.split(",") if "[" not in p)

PUBLIC_BASE = "https://gateway.polymarket.us"
AUTH_BASE = "https://api.polymarket.us"
USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"

KEY_ID_ENV = "POLYMARKET_KEY_ID"
SECRET_ENV = "POLYMARKET_SECRET_KEY"
LIVE_ENV = "PMUS_API_PATH_LIVE"
LOCK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "LIVE.LOCK")


class CredentialsMissing(RuntimeError):
    """Raised when an authenticated call is attempted without credentials."""


class OrderPathLocked(RuntimeError):
    """Raised by the order stub while the deliberate-enablement lock holds."""


@dataclass(frozen=True)
class CredentialRefs:
    """Secret Manager entry NAMES — never values."""

    key_id_secret_name: str = "polymarket-us-key-id"
    private_key_secret_name: str = "polymarket-us-private-key"
    key_id_env: str = KEY_ID_ENV
    secret_env: str = SECRET_ENV


@dataclass
class Credentials:
    key_id: str
    secret_key_b64: str

    def __repr__(self) -> str:  # never leak the secret in a repr/log line
        return f"Credentials(key_id={self.key_id!r}, secret_key=<redacted>)"


def load_credentials(refs: CredentialRefs = CredentialRefs()) -> Credentials:
    """Read credential VALUES from the environment only.

    The owner's secure flow materializes the Secret Manager entries
    (named in `refs`) into these environment variables at run time.
    """
    key_id = os.environ.get(refs.key_id_env)
    secret = os.environ.get(refs.secret_env)
    if not key_id or not secret:
        raise CredentialsMissing(
            f"{refs.key_id_env} / {refs.secret_env} are not set. The owner "
            f"delivers the keys via the secure flow into Secret Manager "
            f"entries {refs.key_id_secret_name!r} / "
            f"{refs.private_key_secret_name!r}; they are never read from "
            f"files by this client."
        )
    return Credentials(key_id=key_id, secret_key_b64=secret)


def sign_headers(creds: Credentials, method: str, path: str,
                 timestamp_ms: int | None = None) -> dict:
    """Build the three documented authentication headers for one request."""
    from cryptography.hazmat.primitives.asymmetric import ed25519

    ts = str(timestamp_ms if timestamp_ms is not None
             else int(time.time() * 1000))
    seed = base64.b64decode(creds.secret_key_b64)[:32]
    key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
    message = f"{ts}{method.upper()}{path}".encode()
    signature = base64.b64encode(key.sign(message)).decode()
    return {
        "X-PM-Access-Key": creds.key_id,
        "X-PM-Timestamp": ts,
        "X-PM-Signature": signature,
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }


def orders_locked(lock_file: str = LOCK_FILE) -> bool:
    """Deliberate-enablement lock: locked unless the lock file is absent
    AND the live env flag is set. Ships locked (LIVE.LOCK present)."""
    if os.path.exists(lock_file):
        return True
    return os.environ.get(LIVE_ENV) != "1"


class _RequestsTransport:
    """Default transport (requests). Tests inject a fake with the same
    `request(method, url, headers, params)` shape."""

    def request(self, method, url, headers=None, params=None):
        import requests

        resp = requests.request(method, url, headers=headers or {},
                                params=params, timeout=20)
        resp.raise_for_status()
        return resp.json()


class PmusClient:
    def __init__(self, creds: Credentials | None = None, transport=None,
                 public_base: str = PUBLIC_BASE, auth_base: str = AUTH_BASE,
                 lock_file: str = LOCK_FILE):
        self._creds = creds
        self._transport = transport or _RequestsTransport()
        self._public_base = public_base.rstrip("/")
        self._auth_base = auth_base.rstrip("/")
        self._lock_file = lock_file

    # ---- public reads (no key) ----

    def list_markets(self, limit: int = 10, active: bool = True) -> list:
        data = self._transport.request(
            "GET", f"{self._public_base}/v1/markets",
            headers={"User-Agent": USER_AGENT},
            params={"limit": limit, "active": str(active).lower()})
        return data.get("markets", [])

    def get_market_by_slug(self, slug: str) -> dict:
        data = self._transport.request(
            "GET", f"{self._public_base}/v1/market/slug/{slug}",
            headers={"User-Agent": USER_AGENT})
        return data.get("market", data)

    def get_bbo(self, slug: str) -> dict:
        data = self._transport.request(
            "GET", f"{self._public_base}/v1/markets/{slug}/bbo",
            headers={"User-Agent": USER_AGENT})
        return data.get("marketData", data)

    def get_book(self, slug: str) -> dict:
        return self._transport.request(
            "GET", f"{self._public_base}/v1/markets/{slug}/book",
            headers={"User-Agent": USER_AGENT})

    # ---- authenticated reads (signed, read-only) ----

    def _signed_get(self, path: str) -> dict:
        creds = self._creds or load_credentials()
        headers = sign_headers(creds, "GET", path)
        return self._transport.request(
            "GET", f"{self._auth_base}{path}", headers=headers)

    def get_positions(self) -> dict:
        return self._signed_get("/v1/portfolio/positions")

    def get_balances(self) -> dict:
        return self._signed_get("/v1/portfolio/balances")

    # ---- order placement: STUB, locked by design ----

    def create_order(self, *args, **kwargs):
        if orders_locked(self._lock_file):
            raise OrderPathLocked(
                "Order placement is locked in this client (LIVE.LOCK "
                "present or PMUS_API_PATH_LIVE unset). Live Polymarket US "
                "orders are owner-run only — see ../SUBMIT-PACKAGE.md — "
                "or go through the OPS-27 dark wrapper, never this "
                "skeleton.")
        raise NotImplementedError(
            "Order placement is intentionally not implemented in the "
            "read-only client skeleton. Owner-run path: "
            "../SUBMIT-PACKAGE.md.")
