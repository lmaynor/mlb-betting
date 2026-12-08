"""contest.bridge and /api/contest/bridge/*: one-time sign-in codes and 60-day sliding sessions."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from contest import bridge as bridge_mod, store
from contest.schema import ensure_schema
from tests._contest_engine import make_engine
from tests.test_contest_api import KEY, make_app

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def _engine(tmp_path):
    e = make_engine(tmp_path)
    ensure_schema(e)
    return e


def test_mint_exchange_validate_happy_path(tmp_path):
    engine = _engine(tmp_path)
    profile = {"suggestedName": "Luc", "emailVerified": True, "roles": {"bowls": "admin"}}
    code = bridge_mod.mint_code(engine, "u1", profile, NOW)

    with engine.connect() as c:
        code_row = c.execute(text("SELECT code_hash FROM contest_bridge_code")).first()
    assert code_row is not None
    assert code_row[0] == bridge_mod._hash(code)
    assert code not in code_row[0]

    exchanged = bridge_mod.exchange_code(engine, code, NOW)
    assert exchanged is not None
    token, user_id, got_profile = exchanged
    assert user_id == "u1"
    assert got_profile == profile

    with engine.connect() as c:
        sess_row = c.execute(text("SELECT token_hash FROM contest_bridge_session")).first()
    assert sess_row is not None
    assert sess_row[0] == bridge_mod._hash(token)
    assert token not in sess_row[0]

    validated = bridge_mod.validate_session(engine, token, NOW)
    assert validated == ("u1", profile)


def test_code_is_single_use(tmp_path):
    engine = _engine(tmp_path)
    code = bridge_mod.mint_code(engine, "u1", {"suggestedName": "Luc"}, NOW)
    assert bridge_mod.exchange_code(engine, code, NOW) is not None
    assert bridge_mod.exchange_code(engine, code, NOW) is None


def test_expired_code_is_refused_and_burned(tmp_path):
    engine = _engine(tmp_path)
    code = bridge_mod.mint_code(engine, "u1", None, NOW)
    assert bridge_mod.exchange_code(engine, code, NOW + timedelta(seconds=61)) is None
    assert bridge_mod.exchange_code(engine, code, NOW) is None


def test_unknown_code_returns_none(tmp_path):
    engine = _engine(tmp_path)
    assert bridge_mod.exchange_code(engine, "does-not-exist", NOW) is None


def test_session_slides(tmp_path):
    engine = _engine(tmp_path)
    c1 = bridge_mod.mint_code(engine, "u1", None, NOW)
    t1, _, _ = bridge_mod.exchange_code(engine, c1, NOW)
    assert bridge_mod.validate_session(engine, t1, NOW + timedelta(days=59)) == ("u1", {})
    assert bridge_mod.validate_session(engine, t1, NOW + timedelta(days=118)) == ("u1", {})

    c2 = bridge_mod.mint_code(engine, "u2", None, NOW)
    t2, _, _ = bridge_mod.exchange_code(engine, c2, NOW)
    assert bridge_mod.validate_session(engine, t2, NOW + timedelta(days=61)) is None


def test_revoke(tmp_path):
    engine = _engine(tmp_path)
    code = bridge_mod.mint_code(engine, "u1", None, NOW)
    token, _, _ = bridge_mod.exchange_code(engine, code, NOW)
    assert bridge_mod.validate_session(engine, token, NOW) == ("u1", {})
    assert bridge_mod.revoke_session(engine, token) is True
    assert bridge_mod.validate_session(engine, token, NOW) is None
    assert bridge_mod.revoke_session(engine, token) is False


def test_mint_requires_the_site_key(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, _ = make_app(tmp_path)
    client = app.test_client()
    assert client.post("/api/contest/bridge/mint", json={"userId": "u1"}).status_code == 401
    assert client.post("/api/contest/bridge/mint", headers={"X-API-Key": "wrong"}, json={"userId": "u1"}).status_code == 401


def test_mint_requires_a_user_id(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, _ = make_app(tmp_path)
    resp = app.test_client().post("/api/contest/bridge/mint", headers={"X-API-Key": KEY}, json={})
    assert resp.status_code == 400


def test_full_bridge_flow_over_http(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, _ = make_app(tmp_path)
    client = app.test_client()
    headers = {"X-API-Key": KEY}

    mint_resp = client.post(
        "/api/contest/bridge/mint",
        headers=headers,
        json={"userId": "u1", "suggestedName": "Luc", "emailVerified": True, "roles": {"bowls": "admin"}},
    )
    assert mint_resp.status_code == 200
    code = mint_resp.get_json()["code"]
    assert code

    ex_resp = client.post("/api/contest/bridge/exchange", headers=headers, json={"code": code})
    assert ex_resp.status_code == 200
    ex_body = ex_resp.get_json()
    token = ex_body["token"]
    assert ex_body["userId"] == "u1"
    assert ex_body["roles"] == {"bowls": "admin"}

    assert client.post("/api/contest/bridge/exchange", headers=headers, json={"code": code}).status_code == 401

    val_resp = client.post("/api/contest/bridge/validate", headers=headers, json={"token": token})
    assert val_resp.status_code == 200
    assert val_resp.get_json()["userId"] == "u1"

    assert client.post("/api/contest/bridge/validate", headers=headers, json={"token": "garbage"}).status_code == 401

    rev_resp = client.post("/api/contest/bridge/revoke", headers=headers, json={"token": token})
    assert rev_resp.status_code == 200
    assert rev_resp.get_json() == {"revoked": True}

    assert client.post("/api/contest/bridge/validate", headers=headers, json={"token": token}).status_code == 401


def test_bridge_routes_are_off_when_the_contest_is_off(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "off")
    app, _ = make_app(tmp_path)
    resp = app.test_client().post("/api/contest/bridge/mint", headers={"X-API-Key": KEY}, json={"userId": "u1"})
    assert resp.status_code == 404
