"""contest.chat and chat API routes over SQLite."""
from datetime import datetime, timedelta, timezone

import pytest
from flask import Flask, jsonify
from sqlalchemy import text

from contest import chat, store
from contest.api import register_contest_api
from contest.ratelimit import RateLimiter
from contest.rules import ContestRules
from contest.schema import ensure_schema
from tests._contest_engine import make_engine

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KEY = "site-key"


def make_chat_app(tmp_path, clock=None, limits=None):
    engine = make_engine(tmp_path)
    app = Flask("chat_test")

    def auth(req):
        return None if req.headers.get("X-API-Key") == KEY else (jsonify({"error": "Unauthorized"}), 401)

    def sched(req):
        return None if req.headers.get("Authorization") == "Bearer ok" else (jsonify({"error": "no"}), 401)

    rl = RateLimiter(limits, clock) if (clock is not None or limits is not None) else RateLimiter()
    register_contest_api(app, lambda: engine, auth, sched, rl)
    ensure_schema(engine)
    cid = store.create_contest(engine, "bowls", "Bowl Bankroll", ContestRules(sport="ncaaf"), NOW)
    store.create_invite(engine, cid, "WELCOME", 10, NOW)
    return app, engine, cid


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    app, engine, cid = make_chat_app(tmp_path)
    c = app.test_client()
    # Join u1 and u2; leave u3 as a non-member
    assert c.post("/api/contest/bowls/join", json={"inviteCode": "WELCOME", "displayName": "Alice"},
                  headers={"X-API-Key": KEY, "X-Contest-User": "u1"}).status_code == 200
    assert c.post("/api/contest/bowls/join", json={"inviteCode": "WELCOME", "displayName": "Bob"},
                  headers={"X-API-Key": KEY, "X-Contest-User": "u2"}).status_code == 200
    return c, engine, cid


def _h(uid: str, admin: bool = False) -> dict:
    h = {"X-API-Key": KEY, "X-Contest-User": uid}
    if admin:
        h["X-Contest-Admin"] = "1"
    return h


def test_member_can_post_and_list_and_non_member_gets_403(env):
    c, _, _ = env
    assert c.get("/api/contest/bowls/chat/messages", headers=_h("u3")).status_code == 403
    r = c.post("/api/contest/bowls/chat/messages", json={"body": "hi", "client_nonce": "n1"}, headers=_h("u3"))
    assert r.status_code == 403 and r.json["error"]["code"] == "NOT_A_MEMBER"

    p = c.post("/api/contest/bowls/chat/messages", json={"body": "  hello world  ", "client_nonce": "n1"}, headers=_h("u1"))
    assert p.status_code == 201
    msg = p.json["message"]
    assert msg["user_id"] == "u1" and msg["display_name"] == "Alice" and msg["body"] == "hello world"
    assert msg["edited_at"] is None and msg["reactions"] == []

    lst = c.get("/api/contest/bowls/chat/messages", headers=_h("u2"))
    assert lst.status_code == 200
    assert len(lst.json["messages"]) == 1
    assert lst.json["messages"][0]["id"] == msg["id"]


def test_post_is_idempotent_on_client_nonce(env):
    c, _, _ = env
    r1 = c.post("/api/contest/bowls/chat/messages", json={"body": "first", "client_nonce": "same-nonce"}, headers=_h("u1"))
    r2 = c.post("/api/contest/bowls/chat/messages", json={"body": "first", "client_nonce": "same-nonce"}, headers=_h("u1"))
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.json["message"]["id"] == r2.json["message"]["id"]
    msgs = c.get("/api/contest/bowls/chat/messages", headers=_h("u1")).json["messages"]
    assert len(msgs) == 1


def test_body_validation_empty_and_too_long(env):
    c, _, _ = env
    r_empty = c.post("/api/contest/bowls/chat/messages", json={"body": "   \n\t ", "client_nonce": "n1"}, headers=_h("u1"))
    assert r_empty.status_code == 400 and r_empty.json["error"]["code"] == "EMPTY_BODY"

    r_long = c.post("/api/contest/bowls/chat/messages", json={"body": "x" * 1001, "client_nonce": "n2"}, headers=_h("u1"))
    assert r_long.status_code == 400 and r_long.json["error"]["code"] == "BODY_TOO_LONG"

    r_ok = c.post("/api/contest/bowls/chat/messages", json={"body": "x" * 1000, "client_nonce": "n3"}, headers=_h("u1"))
    assert r_ok.status_code == 201


def test_edit_by_author_and_non_author(env):
    c, _, _ = env
    mid = c.post("/api/contest/bowls/chat/messages", json={"body": "orig", "client_nonce": "n1"}, headers=_h("u1")).json["message"]["id"]

    bad = c.patch(f"/api/contest/bowls/chat/messages/{mid}", json={"body": "hijack"}, headers=_h("u2"))
    assert bad.status_code == 403 and bad.json["error"]["code"] == "NOT_AUTHOR"

    ok = c.patch(f"/api/contest/bowls/chat/messages/{mid}", json={"body": "edited"}, headers=_h("u1"))
    assert ok.status_code == 200
    assert ok.json["message"]["body"] == "edited" and ok.json["message"]["edited_at"] is not None


def test_delete_by_author_admin_and_unrelated_member(env):
    c, _, _ = env
    m1 = c.post("/api/contest/bowls/chat/messages", json={"body": "u1 msg", "client_nonce": "n1"}, headers=_h("u1")).json["message"]["id"]
    m2 = c.post("/api/contest/bowls/chat/messages", json={"body": "u1 msg 2", "client_nonce": "n2"}, headers=_h("u1")).json["message"]["id"]

    # Unrelated member cannot delete
    assert c.delete(f"/api/contest/bowls/chat/messages/{m1}", headers=_h("u2")).status_code == 403

    # Author can delete
    d1 = c.delete(f"/api/contest/bowls/chat/messages/{m1}", headers=_h("u1"))
    assert d1.status_code == 200 and d1.json == {"id": m1, "deleted": True}

    # Organiser (X-Contest-Admin: 1) can delete another user's message
    d2 = c.delete(f"/api/contest/bowls/chat/messages/{m2}", headers=_h("u2", admin=True))
    assert d2.status_code == 200 and d2.json == {"id": m2, "deleted": True}

    # Deleted messages disappear from list
    assert c.get("/api/contest/bowls/chat/messages", headers=_h("u1")).json["messages"] == []


def test_reactions_toggle_allowlist_and_ordering(env):
    c, _, _ = env
    mid = c.post("/api/contest/bowls/chat/messages", json={"body": "react to me", "client_nonce": "n1"}, headers=_h("u1")).json["message"]["id"]

    bad = c.post(f"/api/contest/bowls/chat/messages/{mid}/reactions", json={"emoji": "🎉"}, headers=_h("u2"))
    assert bad.status_code == 400 and bad.json["error"]["code"] == "BAD_EMOJI"

    # Toggle on 💰 then 🔥 -> returned in REACTION_EMOJIS order (🔥 before 💰)
    c.post(f"/api/contest/bowls/chat/messages/{mid}/reactions", json={"emoji": "💰"}, headers=_h("u2"))
    r = c.post(f"/api/contest/bowls/chat/messages/{mid}/reactions", json={"emoji": "🔥"}, headers=_h("u2"))
    assert r.status_code == 200
    assert r.json["message_id"] == mid
    assert r.json["reactions"] == [
        {"emoji": "🔥", "count": 1, "viewer_reacted": True},
        {"emoji": "💰", "count": 1, "viewer_reacted": True},
    ]

    # Toggle 🔥 off
    r2 = c.post(f"/api/contest/bowls/chat/messages/{mid}/reactions", json={"emoji": "🔥"}, headers=_h("u2"))
    assert r2.status_code == 200
    assert r2.json["reactions"] == [{"emoji": "💰", "count": 1, "viewer_reacted": True}]


def test_read_state_unread_and_monotonic(env):
    c, _, _ = env
    # Before any messages, unread is false for u2 and u3 (non-member)
    assert c.get("/api/contest/bowls/feed", headers=_h("u2")).json["chat"] == {"unread": False}
    assert c.get("/api/contest/bowls/feed", headers=_h("u3")).json["chat"] == {"unread": False}

    m1 = c.post("/api/contest/bowls/chat/messages", json={"body": "one", "client_nonce": "n1"}, headers=_h("u1")).json["message"]["id"]
    m2 = c.post("/api/contest/bowls/chat/messages", json={"body": "two", "client_nonce": "n2"}, headers=_h("u1")).json["message"]["id"]

    # u1 posted them, so u1 has no unread from others; u2 has unread=True and first_unread_id=m1
    assert c.get("/api/contest/bowls/feed", headers=_h("u1")).json["chat"] == {"unread": False}
    assert c.get("/api/contest/bowls/feed", headers=_h("u2")).json["chat"] == {"unread": True}
    assert c.get("/api/contest/bowls/chat/messages", headers=_h("u2")).json["first_unread_id"] == m1

    # Mark read up to m2 -> unread becomes False, first_unread_id becomes None
    r_read = c.post("/api/contest/bowls/chat/read", json={"last_read_message_id": m2}, headers=_h("u2"))
    assert r_read.status_code == 200 and r_read.json == {"last_read_message_id": m2}
    assert c.get("/api/contest/bowls/feed", headers=_h("u2")).json["chat"] == {"unread": False}
    assert c.get("/api/contest/bowls/chat/messages", headers=_h("u2")).json["first_unread_id"] is None

    # Mark read never moves backwards
    r_back = c.post("/api/contest/bowls/chat/read", json={"last_read_message_id": m1}, headers=_h("u2"))
    assert r_back.status_code == 200 and r_back.json == {"last_read_message_id": m2}


def test_rate_limit_chat_post_uses_injectable_clock(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTEST_ENABLED", "1")
    clock = {"t": 100.0}
    app, _, _ = make_chat_app(tmp_path, clock=lambda: clock["t"])
    c = app.test_client()
    assert c.post("/api/contest/bowls/join", json={"inviteCode": "WELCOME", "displayName": "Alice"}, headers=_h("u1")).status_code == 200

    for i in range(5):
        r = c.post("/api/contest/bowls/chat/messages", json={"body": f"m{i}", "client_nonce": f"n{i}"}, headers=_h("u1"))
        assert r.status_code == 201

    r6 = c.post("/api/contest/bowls/chat/messages", json={"body": "m5", "client_nonce": "n5"}, headers=_h("u1"))
    assert r6.status_code == 429 and r6.json["error"]["code"] == "RATE_LIMITED"

    clock["t"] = 111.0
    r7 = c.post("/api/contest/bowls/chat/messages", json={"body": "m6", "client_nonce": "n6"}, headers=_h("u1"))
    assert r7.status_code == 201


def test_moderation_fields_and_flag(env):
    c, engine, _ = env
    assert chat.moderation_enabled({}) is False
    assert chat.moderation_enabled({"CHAT_MODERATION_ENABLED": "false"}) is False
    assert chat.moderation_enabled({"CHAT_MODERATION_ENABLED": "1"}) is True

    mid = c.post("/api/contest/bowls/chat/messages", json={"body": "hello", "client_nonce": "n1"}, headers=_h("u1")).json["message"]["id"]
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT moderation_status, moderation_score, moderation_checked_at FROM contest_chat_messages WHERE id = :id"),
            {"id": mid},
        ).first()
    assert row == ("unchecked", None, None)


def test_display_name_reflects_rename(env):
    c, _, _ = env
    c.post("/api/contest/bowls/chat/messages", json={"body": "before rename", "client_nonce": "n1"}, headers=_h("u1"))
    assert c.post("/api/contest/bowls/rename", json={"displayName": "AliceRenamed"}, headers=_h("u1")).status_code == 200

    msgs = c.get("/api/contest/bowls/chat/messages", headers=_h("u2")).json["messages"]
    assert msgs[0]["display_name"] == "AliceRenamed"


def test_pagination_before_after(env):
    c, _, _ = env
    ids = [
        c.post("/api/contest/bowls/chat/messages", json={"body": f"msg {i}", "client_nonce": f"p{i}"}, headers=_h("u1")).json["message"]["id"]
        for i in range(4)
    ]
    before = c.get(f"/api/contest/bowls/chat/messages?before_id={ids[3]}&limit=2", headers=_h("u1")).json["messages"]
    assert [m["id"] for m in before] == [ids[1], ids[2]]

    after = c.get(f"/api/contest/bowls/chat/messages?after_id={ids[0]}&limit=2", headers=_h("u1")).json["messages"]
    assert [m["id"] for m in after] == [ids[1], ids[2]]


def test_stream_route_is_gone(env):
    c, _, _ = env
    r = c.get("/api/contest/bowls/chat/stream", headers=_h("u1"))
    assert r.status_code == 404


def test_poll_updated_since_surfaces_edit_delete_and_reaction(env):
    c, engine, _ = env
    m1 = c.post("/api/contest/bowls/chat/messages", json={"body": "one", "client_nonce": "m1"}, headers=_h("u1")).json["message"]["id"]
    m2 = c.post("/api/contest/bowls/chat/messages", json={"body": "two", "client_nonce": "m2"}, headers=_h("u1")).json["message"]["id"]
    m3 = c.post("/api/contest/bowls/chat/messages", json={"body": "three", "client_nonce": "m3"}, headers=_h("u1")).json["message"]["id"]

    base = c.get("/api/contest/bowls/chat/messages", headers=_h("u2"))
    assert base.status_code == 200
    assert base.json["changed"] == []
    assert isinstance(base.json["server_time"], str) and base.json["server_time"].endswith("+00:00")
    after_id = max(m["id"] for m in base.json["messages"])
    assert after_id == m3

    # Invalid updated_since -> 400 BAD_REQUEST
    bad = c.get("/api/contest/bowls/chat/messages?updated_since=not-a-timestamp", headers=_h("u2"))
    assert bad.status_code == 400 and bad.json["error"]["code"] == "BAD_REQUEST"

    # Push the three rows back 1h so a baseline poll at now-30m returns changed=[]
    now_utc = datetime.now(timezone.utc)
    past_1h = store.iso(now_utc - timedelta(hours=1))
    since_30m = store.iso(now_utc - timedelta(minutes=30))
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE contest_chat_messages SET created_at = :ts, updated_at = :ts"),
            {"ts": past_1h},
        )

    clean = c.get("/api/contest/bowls/chat/messages", query_string={"after_id": after_id, "updated_since": since_30m}, headers=_h("u2"))
    assert clean.status_code == 200
    assert clean.json["messages"] == []
    assert clean.json["changed"] == []

    # Mutate m1 (edit), m2 (delete), m3 (reaction)
    assert c.patch(f"/api/contest/bowls/chat/messages/{m1}", json={"body": "one edited"}, headers=_h("u1")).status_code == 200
    assert c.delete(f"/api/contest/bowls/chat/messages/{m2}", headers=_h("u1")).status_code == 200
    assert c.post(f"/api/contest/bowls/chat/messages/{m3}/reactions", json={"emoji": "🔥"}, headers=_h("u2")).status_code == 200

    polled = c.get("/api/contest/bowls/chat/messages", query_string={"after_id": after_id, "updated_since": since_30m}, headers=_h("u2"))
    assert polled.status_code == 200
    assert polled.json["messages"] == []
    by_id = {m["id"]: m for m in polled.json["changed"]}
    assert set(by_id.keys()) == {m1, m2, m3}
    assert by_id[m1]["body"] == "one edited" and by_id[m1]["edited_at"] is not None
    assert "deleted" not in by_id[m1]
    assert by_id[m2]["deleted"] is True and by_id[m2]["body"] == ""
    assert by_id[m3]["reactions"] == [{"emoji": "🔥", "count": 1, "viewer_reacted": True}]
    assert "deleted" not in by_id[m3]

    # Use future +1min cursor for deterministic no-replay assertion (avoids same-second boundary flakiness)
    future_cursor = store.iso(datetime.now(timezone.utc) + timedelta(minutes=1))
    no_replay = c.get("/api/contest/bowls/chat/messages", query_string={"after_id": after_id, "updated_since": future_cursor}, headers=_h("u2"))
    assert no_replay.status_code == 200
    assert no_replay.json["changed"] == []

    # Plain GET still returns surviving messages plus changed=[] and server_time
    plain = c.get("/api/contest/bowls/chat/messages", headers=_h("u2"))
    assert plain.status_code == 200
    assert [m["id"] for m in plain.json["messages"]] == [m1, m3]
    assert plain.json["changed"] == []
    assert isinstance(plain.json["server_time"], str)
