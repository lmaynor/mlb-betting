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
    assert bridge_mod.revoke_session(engine, token, NOW) is True
    assert bridge_mod.validate_session(engine, token, NOW) is None
    assert bridge_mod.revoke_session(engine, token, NOW) is False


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


def test_nonce_bound_code_exchange_succeeds_and_validates(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, _ = make_app(tmp_path)
    client = app.test_client()
    headers = {"X-API-Key": KEY}
    nonce = "client-nonce-secret-123"
    nonce_hash = bridge_mod._hash(nonce)

    mint_resp = client.post(
        "/api/contest/bridge/mint",
        headers=headers,
        json={"userId": "u1", "suggestedName": "Luc", "nonceHash": nonce_hash},
    )
    assert mint_resp.status_code == 200
    code = mint_resp.get_json()["code"]

    ex_resp = client.post("/api/contest/bridge/exchange", headers=headers, json={"code": code, "nonce": nonce})
    assert ex_resp.status_code == 200
    token = ex_resp.get_json()["token"]

    val_resp = client.post("/api/contest/bridge/validate", headers=headers, json={"token": token})
    assert val_resp.status_code == 200
    assert val_resp.get_json()["userId"] == "u1"


def test_wrong_nonce_returns_401_and_burns_code(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, _ = make_app(tmp_path)
    client = app.test_client()
    headers = {"X-API-Key": KEY}
    nonce = "correct-nonce"
    nonce_hash = bridge_mod._hash(nonce)

    code = client.post(
        "/api/contest/bridge/mint",
        headers=headers,
        json={"userId": "u1", "nonceHash": nonce_hash},
    ).get_json()["code"]

    bad_resp = client.post("/api/contest/bridge/exchange", headers=headers, json={"code": code, "nonce": "wrong-nonce"})
    assert bad_resp.status_code == 401

    # Code was burned by the failed attempt, so a retry with the right nonce also fails.
    retry_resp = client.post("/api/contest/bridge/exchange", headers=headers, json={"code": code, "nonce": nonce})
    assert retry_resp.status_code == 401


def test_missing_nonce_against_nonce_bound_code_fails_and_burns(tmp_path):
    engine = _engine(tmp_path)
    nonce = "expected-nonce"
    code = bridge_mod.mint_code(engine, "u1", None, NOW, nonce_hash=bridge_mod._hash(nonce))
    assert bridge_mod.exchange_code(engine, code, NOW) is None
    assert bridge_mod.exchange_code(engine, code, NOW, nonce=nonce) is None


def test_legacy_code_without_nonce_hash_exchanges_without_nonce(tmp_path):
    engine = _engine(tmp_path)
    code = bridge_mod.mint_code(engine, "u1", {"suggestedName": "Legacy"}, NOW)
    got = bridge_mod.exchange_code(engine, code, NOW)
    assert got is not None
    token, user_id, profile = got
    assert user_id == "u1"
    assert profile == {"suggestedName": "Legacy"}
    assert bridge_mod.validate_session(engine, token, NOW) == ("u1", {"suggestedName": "Legacy"})


def test_mint_rejects_invalid_nonce_hash(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, _ = make_app(tmp_path)
    headers = {"X-API-Key": KEY}
    for bad in ("not-hex", "A" * 64, "0" * 63, 12345):
        resp = app.test_client().post(
            "/api/contest/bridge/mint",
            headers=headers,
            json={"userId": "u1", "nonceHash": bad},
        )
        assert resp.status_code == 400


def test_consumed_codes_purged_after_one_day(tmp_path):
    engine = _engine(tmp_path)
    c1 = bridge_mod.mint_code(engine, "u1", None, NOW)
    assert bridge_mod.exchange_code(engine, c1, NOW) is not None

    with engine.begin() as c:
        assert c.execute(text("SELECT consumed_at FROM contest_bridge_code WHERE code_hash = :h"), {"h": bridge_mod._hash(c1)}).first()[0] is not None
        # Push expires_at out so only the consumed_at purge rule can delete c1.
        c.execute(
            text("UPDATE contest_bridge_code SET expires_at = :ea WHERE code_hash = :h"),
            {"ea": store.iso(NOW + timedelta(days=2)), "h": bridge_mod._hash(c1)},
        )

    # Still within 1 day: retained.
    bridge_mod.mint_code(engine, "u2", None, NOW + timedelta(hours=12))
    with engine.connect() as c:
        assert c.execute(text("SELECT 1 FROM contest_bridge_code WHERE code_hash = :h"), {"h": bridge_mod._hash(c1)}).first() is not None

    # At or past 1 day: purged.
    bridge_mod.mint_code(engine, "u3", None, NOW + timedelta(days=1))
    with engine.connect() as c:
        assert c.execute(text("SELECT 1 FROM contest_bridge_code WHERE code_hash = :h"), {"h": bridge_mod._hash(c1)}).first() is None


def test_revoke_user_sessions(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, get_engine = make_app(tmp_path)
    client = app.test_client()
    headers = {"X-API-Key": KEY}

    tokens_u1 = []
    for _ in range(2):
        code = client.post("/api/contest/bridge/mint", headers=headers, json={"userId": "u1"}).get_json()["code"]
        tokens_u1.append(client.post("/api/contest/bridge/exchange", headers=headers, json={"code": code}).get_json()["token"])

    code_u2 = client.post("/api/contest/bridge/mint", headers=headers, json={"userId": "u2"}).get_json()["code"]
    token_u2 = client.post("/api/contest/bridge/exchange", headers=headers, json={"code": code_u2}).get_json()["token"]

    assert client.post("/api/contest/bridge/revoke-user", headers=headers, json={}).status_code == 400

    rev_resp = client.post("/api/contest/bridge/revoke-user", headers=headers, json={"userId": "u1"})
    assert rev_resp.status_code == 200
    assert rev_resp.get_json() == {"revoked": 2}

    for tok in tokens_u1:
        assert client.post("/api/contest/bridge/validate", headers=headers, json={"token": tok}).status_code == 401
    assert client.post("/api/contest/bridge/validate", headers=headers, json={"token": token_u2}).status_code == 200


def test_session_absolute_cap(tmp_path):
    engine = _engine(tmp_path)
    code = bridge_mod.mint_code(engine, "u1", None, NOW)
    token, _, _ = bridge_mod.exchange_code(engine, code, NOW)

    # Move created_at 121 days into the past while keeping expires_at in the future.
    past_created = store.iso(NOW - timedelta(days=121))
    future_exp = store.iso(NOW + timedelta(days=30))
    with engine.begin() as c:
        c.execute(
            text("UPDATE contest_bridge_session SET created_at = :ca, expires_at = :ea WHERE token_hash = :h"),
            {"ca": past_created, "ea": future_exp, "h": bridge_mod._hash(token)},
        )

    assert bridge_mod.validate_session(engine, token, NOW) is None
    with engine.connect() as c:
        assert c.execute(text("SELECT 1 FROM contest_bridge_session WHERE token_hash = :h"), {"h": bridge_mod._hash(token)}).first() is None


def test_session_slide_throttle_and_cap_clamp(tmp_path):
    engine = _engine(tmp_path)
    code = bridge_mod.mint_code(engine, "u1", None, NOW)
    token, _, _ = bridge_mod.exchange_code(engine, code, NOW)
    th = bridge_mod._hash(token)

    def _row():
        with engine.connect() as c:
            return c.execute(
                text("SELECT last_seen_at, expires_at FROM contest_bridge_session WHERE token_hash = :h"),
                {"h": th},
            ).first()

    initial_last_seen, initial_expires = _row()

    # 1 hour after mint: no write to last_seen_at or expires_at.
    assert bridge_mod.validate_session(engine, token, NOW + timedelta(hours=1)) == ("u1", {})
    assert _row() == (initial_last_seen, initial_expires)

    # 25 hours after mint: slides forward.
    t_25h = NOW + timedelta(hours=25)
    assert bridge_mod.validate_session(engine, token, t_25h) == ("u1", {})
    ls_25h, exp_25h = _row()
    assert ls_25h == store.iso(t_25h)
    assert exp_25h == store.iso(t_25h + timedelta(days=60))

    # Advance through day 50 to keep the 60-day idle window alive, then day 90: expires_at clamps to created_at + 120 days.
    t_50d = NOW + timedelta(days=50)
    assert bridge_mod.validate_session(engine, token, t_50d) == ("u1", {})
    t_90d = NOW + timedelta(days=90)
    assert bridge_mod.validate_session(engine, token, t_90d) == ("u1", {})
    ls_90d, exp_90d = _row()
    assert ls_90d == store.iso(t_90d)
    assert exp_90d == store.iso(NOW + timedelta(days=120))
