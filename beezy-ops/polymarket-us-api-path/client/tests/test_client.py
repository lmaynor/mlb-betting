#!/usr/bin/env python3
"""Offline tests for the OPS-69 Polymarket US read-only client skeleton.

All tests run against fixtures and a fake transport: no network, no real
credentials. The signing test uses a throwaway key generated in-test.
Run: ~/.build1-venv/bin/python -m pytest tests/ -q   (from client/)
"""
import base64
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                ".."))
import pmus_client as pc  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "fixtures")


def load_fixture(name):
    with open(os.path.join(FIXTURES, name)) as f:
        return json.load(f)


class FakeTransport:
    def __init__(self, payloads):
        self.payloads = payloads  # url-substring -> json payload
        self.calls = []

    def request(self, method, url, headers=None, params=None):
        self.calls.append({"method": method, "url": url,
                           "headers": headers or {}, "params": params})
        for needle, payload in self.payloads.items():
            if needle in url:
                return payload
        raise AssertionError(f"unexpected URL {url}")


def _make_test_key():
    """Deterministic throwaway Ed25519 keypair for signing tests only."""
    from cryptography.hazmat.primitives.asymmetric import ed25519

    seed = bytes(range(32))
    key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
    secret_b64 = base64.b64encode(seed + key.public_key().public_bytes_raw()).decode()
    return key, pc.Credentials(key_id="test-key-id", secret_key_b64=secret_b64)


def test_signing_headers_match_documented_scheme():
    key, creds = _make_test_key()
    ts = 1796500000000
    headers = pc.sign_headers(creds, "GET", "/v1/portfolio/positions",
                              timestamp_ms=ts)
    assert headers["X-PM-Access-Key"] == "test-key-id"
    assert headers["X-PM-Timestamp"] == str(ts)
    sig = base64.b64decode(headers["X-PM-Signature"])
    # Ed25519 verify raises on a bad signature; the message format is
    # timestamp + method + path, per the published scheme.
    key.public_key().verify(sig, f"{ts}GET/v1/portfolio/positions".encode())


def test_credential_repr_never_leaks_secret():
    _, creds = _make_test_key()
    assert creds.secret_key_b64 not in repr(creds)


def test_missing_credentials_raise(monkeypatch):
    monkeypatch.delenv(pc.KEY_ID_ENV, raising=False)
    monkeypatch.delenv(pc.SECRET_ENV, raising=False)
    with pytest.raises(pc.CredentialsMissing):
        pc.load_credentials()


def test_list_markets_parses_fixture():
    transport = FakeTransport({"/v1/markets": load_fixture("markets_list.json")})
    client = pc.PmusClient(transport=transport)
    markets = client.list_markets(limit=2)
    assert [m["slug"] for m in markets] == [
        "aec-nba-lal-bos-2026-12-08-lal",
        "aachc-ufc-lightw-2026-12-31-champ-jusgae"]
    assert transport.calls[0]["url"].startswith(pc.PUBLIC_BASE)


def test_get_market_by_slug_uses_singular_market_slug_route():
    slug = "aec-nba-lal-bos-2026-12-08-lal"
    transport = FakeTransport({
        "/v1/market/slug/": {
            "market": {"slug": slug, "question": "Lakers vs Celtics?"}
        }
    })
    client = pc.PmusClient(transport=transport)
    market = client.get_market_by_slug(slug)
    assert market == {"slug": slug, "question": "Lakers vs Celtics?"}
    assert f"/v1/market/slug/{slug}" in transport.calls[0]["url"]


def test_get_bbo_extracts_market_data():
    transport = FakeTransport({"/bbo": load_fixture("bbo.json")})
    client = pc.PmusClient(transport=transport)
    bbo = client.get_bbo("aec-nba-lal-bos-2026-12-08-lal")
    assert bbo["bestBid"]["value"] == "0.56"
    assert bbo["bestAsk"]["value"] == "0.58"


def test_get_book_returns_payload():
    transport = FakeTransport({"/book": load_fixture("book.json")})
    client = pc.PmusClient(transport=transport)
    book = client.get_book("aec-nba-lal-bos-2026-12-08-lal")
    md = book["marketData"]
    assert md["bids"][0]["px"]["value"] == "0.56"
    assert md["offers"][0]["px"]["value"] == "0.58"


def test_authenticated_read_signs_request():
    _, creds = _make_test_key()
    transport = FakeTransport({"/v1/portfolio/positions": {"positions": []}})
    client = pc.PmusClient(creds=creds, transport=transport)
    client.get_positions()
    call = transport.calls[0]
    assert call["url"].startswith(pc.AUTH_BASE)
    for header in ("X-PM-Access-Key", "X-PM-Timestamp", "X-PM-Signature"):
        assert header in call["headers"]


def test_create_order_locked_in_shipped_state(monkeypatch, tmp_path):
    # Shipped state: the real LIVE.LOCK sits beside the module.
    monkeypatch.delenv(pc.LIVE_ENV, raising=False)
    client = pc.PmusClient(transport=FakeTransport({}))
    with pytest.raises(pc.OrderPathLocked):
        client.create_order({"marketSlug": "x"})


def test_create_order_refuses_even_unlocked(tmp_path, monkeypatch):
    unlocked = tmp_path / "NO_LOCK_HERE"
    monkeypatch.setenv(pc.LIVE_ENV, "1")
    client = pc.PmusClient(transport=FakeTransport({}),
                           lock_file=str(unlocked))
    with pytest.raises(NotImplementedError):
        client.create_order({"marketSlug": "x"})


def test_lock_requires_both_conditions(tmp_path, monkeypatch):
    lock = tmp_path / "LIVE.LOCK"
    lock.write_text("locked\n")
    monkeypatch.setenv(pc.LIVE_ENV, "1")
    assert pc.orders_locked(str(lock)) is True  # file present wins
    lock.unlink()
    assert pc.orders_locked(str(lock)) is False  # flag + no file unlocks
    monkeypatch.delenv(pc.LIVE_ENV)
    assert pc.orders_locked(str(lock)) is True  # no flag re-locks
