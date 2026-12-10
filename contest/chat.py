"""Contest chat service: messages, reactions, read state, and poll reads."""
from __future__ import annotations

import os
from collections import defaultdict
from datetime import datetime, timezone

import sqlalchemy as sa
import sqlalchemy.exc as sa_exc
from sqlalchemy import text

from contest import service, store

REACTION_EMOJIS = ("🔥", "💀", "😂", "👍", "👎", "👀", "🫡", "💰")
_EMOJI_ORDER = {e: i for i, e in enumerate(REACTION_EMOJIS)}
_OFF = {"", "0", "false", "off", "no"}
_MAX_BODY_LEN = 1000


def moderation_enabled(env=os.environ) -> bool:
    return (env.get("CHAT_MODERATION_ENABLED") or "").strip().lower() not in _OFF


def _contest_id(contest) -> int:
    return int(contest["id"]) if isinstance(contest, dict) else int(contest)


def _now(now: datetime | None) -> datetime:
    return now if now is not None else datetime.now(timezone.utc)


def _validate_body(body) -> str:
    if body is None:
        cleaned = ""
    elif isinstance(body, str):
        cleaned = body.strip()
    else:
        raise service.RequestError(400, "BAD_REQUEST", "body must be a string")
    if not cleaned:
        raise service.RequestError(400, "EMPTY_BODY", "message cannot be empty")
    if len(cleaned) > _MAX_BODY_LEN:
        raise service.RequestError(400, "BODY_TOO_LONG", f"message cannot exceed {_MAX_BODY_LEN} characters")
    return cleaned


def require_member(engine, contest_id: int, user_id: str) -> dict:
    entry = store.entry_of(engine, contest_id, user_id)
    if entry is None:
        raise service.RequestError(403, "NOT_A_MEMBER", "join the contest to use chat")
    return entry


def _reactions_by_message(c, message_ids: list[int], viewer_id: str) -> dict[int, list[dict]]:
    if not message_ids:
        return {}
    stmt = text("""SELECT message_id, emoji, user_id
                   FROM contest_chat_reactions
                   WHERE message_id IN :ids""").bindparams(sa.bindparam("ids", expanding=True))
    counts: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    viewer_set: dict[int, set[str]] = defaultdict(set)
    for mid, emoji, uid in c.execute(stmt, {"ids": message_ids}).all():
        mid = int(mid)
        counts[mid][emoji] += 1
        if uid == viewer_id:
            viewer_set[mid].add(emoji)
    out: dict[int, list[dict]] = {}
    for mid in message_ids:
        c_map = counts.get(mid, {})
        v_set = viewer_set.get(mid, set())
        ordered = sorted(c_map.keys(), key=lambda e: _EMOJI_ORDER.get(e, len(REACTION_EMOJIS)))
        out[mid] = [
            {"emoji": e, "count": c_map[e], "viewer_reacted": e in v_set}
            for e in ordered
            if c_map[e] > 0
        ]
    return out


def normalize_iso(raw: str) -> str:
    """Parse an ISO-8601 timestamp (accepting trailing 'Z') and return store.iso UTC string."""
    if not isinstance(raw, str) or not raw.strip():
        raise service.RequestError(400, "BAD_REQUEST", "updated_since must be an ISO-8601 timestamp")
    s = raw.strip()
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError as e:
        raise service.RequestError(400, "BAD_REQUEST", "updated_since must be an ISO-8601 timestamp") from e
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return store.iso(dt.astimezone(timezone.utc))


def _serialise_rows(c, rows, viewer_id: str, include_deleted_flag: bool = False) -> list[dict]:
    if not rows:
        return []
    mids = [int(r[0]) for r in rows]
    rx_map = _reactions_by_message(c, mids, viewer_id)
    mod_on = moderation_enabled()
    out = []
    for r in rows:
        mid = int(r[0])
        item = {
            "id": mid,
            "user_id": r[1],
            "display_name": r[2],
            "body": r[3],
            "created_at": r[4],
            "edited_at": r[5],
            "reactions": rx_map.get(mid, []),
            "moderation_status": r[6],
            "moderation_enabled": mod_on,
        }
        if include_deleted_flag and r[7] is not None:
            item["deleted"] = True
        out.append(item)
    return out


def _load_one(c, message_id: int, viewer_id: str) -> dict:
    row = c.execute(text("""SELECT m.id, m.user_id, COALESCE(e.display_name, m.user_id),
                                   m.body, m.created_at, m.edited_at, m.moderation_status
                            FROM contest_chat_messages m
                            LEFT JOIN contest_entry e
                              ON e.contest_id = m.contest_id AND e.user_id = m.user_id
                            WHERE m.id = :id"""), {"id": message_id}).first()
    return _serialise_rows(c, [row], viewer_id)[0]


def post_message(engine, contest, user_id: str, body: str, client_nonce: str,
                 now: datetime | None = None, return_created: bool = False):
    cid = _contest_id(contest)
    cleaned = _validate_body(body)
    nonce = str(client_nonce or "").strip()
    if not nonce:
        raise service.RequestError(400, "BAD_REQUEST", "client_nonce is required")
    ts = store.iso(_now(now))

    with engine.begin() as c:
        existing = c.execute(
            text("SELECT id FROM contest_chat_messages WHERE user_id = :u AND client_nonce = :n"),
            {"u": user_id, "n": nonce},
        ).first()
        if existing is not None:
            msg = _load_one(c, int(existing[0]), user_id)
            return (msg, False) if return_created else msg

        try:
            mid = c.execute(
                text("""INSERT INTO contest_chat_messages
                        (contest_id, user_id, client_nonce, body, created_at, updated_at, moderation_status)
                        VALUES (:c, :u, :n, :b, :ts, :ts, 'unchecked')
                        RETURNING id"""),
                {"c": cid, "u": user_id, "n": nonce, "b": cleaned, "ts": ts},
            ).scalar_one()
        except sa_exc.IntegrityError:
            existing = c.execute(
                text("SELECT id FROM contest_chat_messages WHERE user_id = :u AND client_nonce = :n"),
                {"u": user_id, "n": nonce},
            ).first()
            if existing is None:
                raise
            msg = _load_one(c, int(existing[0]), user_id)
            return (msg, False) if return_created else msg

        msg = _load_one(c, int(mid), user_id)
    return (msg, True) if return_created else msg


def list_messages(engine, contest, viewer_id: str, before_id: int | None = None,
                  after_id: int | None = None, limit: int = 50) -> list[dict]:
    cid = _contest_id(contest)
    lim = max(1, min(100, int(limit)))
    base = """SELECT m.id, m.user_id, COALESCE(e.display_name, m.user_id),
                     m.body, m.created_at, m.edited_at, m.moderation_status
              FROM contest_chat_messages m
              LEFT JOIN contest_entry e
                ON e.contest_id = m.contest_id AND e.user_id = m.user_id
              WHERE m.contest_id = :c AND m.deleted_at IS NULL"""

    with engine.connect() as c:
        if after_id is not None:
            rows = c.execute(
                text(base + " AND m.id > :after ORDER BY m.id ASC LIMIT :lim"),
                {"c": cid, "after": int(after_id), "lim": lim},
            ).all()
        elif before_id is not None:
            rows = c.execute(
                text(base + " AND m.id < :before ORDER BY m.id DESC LIMIT :lim"),
                {"c": cid, "before": int(before_id), "lim": lim},
            ).all()
            rows = list(reversed(rows))
        else:
            rows = c.execute(
                text(base + " ORDER BY m.id DESC LIMIT :lim"),
                {"c": cid, "lim": lim},
            ).all()
            rows = list(reversed(rows))
        return _serialise_rows(c, rows, viewer_id)


def edit_message(engine, contest, user_id: str, message_id: int, body: str,
                 now: datetime | None = None) -> dict:
    cid = _contest_id(contest)
    cleaned = _validate_body(body)
    ts = store.iso(_now(now))

    with engine.begin() as c:
        row = c.execute(
            text("SELECT user_id, deleted_at FROM contest_chat_messages WHERE contest_id = :c AND id = :id"),
            {"c": cid, "id": int(message_id)},
        ).first()
        if row is None or row[1] is not None:
            raise service.RequestError(404, "NOT_FOUND", "message not found")
        if row[0] != user_id:
            raise service.RequestError(403, "NOT_AUTHOR", "you can only edit your own messages")
        c.execute(
            text("""UPDATE contest_chat_messages
                    SET body = :b,
                        edited_at = :ts,
                        updated_at = :ts,
                        moderation_status = 'unchecked',
                        moderation_score = NULL,
                        moderation_checked_at = NULL
                    WHERE id = :id"""),
            {"b": cleaned, "ts": ts, "id": int(message_id)},
        )
        return _load_one(c, int(message_id), user_id)


def delete_message(engine, contest, user_id: str, message_id: int, is_admin: bool,
                   now: datetime | None = None) -> dict:
    cid = _contest_id(contest)
    ts = store.iso(_now(now))

    with engine.begin() as c:
        row = c.execute(
            text("SELECT user_id, deleted_at FROM contest_chat_messages WHERE contest_id = :c AND id = :id"),
            {"c": cid, "id": int(message_id)},
        ).first()
        if row is None or row[1] is not None:
            raise service.RequestError(404, "NOT_FOUND", "message not found")
        if row[0] != user_id and not is_admin:
            raise service.RequestError(403, "NOT_AUTHOR", "only the author or an organiser can delete this message")
        c.execute(
            text("UPDATE contest_chat_messages SET deleted_at = :ts, updated_at = :ts, body = '' WHERE id = :id"),
            {"ts": ts, "id": int(message_id)},
        )
    return {"id": int(message_id), "deleted": True}


def toggle_reaction(engine, contest, user_id: str, message_id: int, emoji: str,
                    now: datetime | None = None) -> dict:
    cid = _contest_id(contest)
    if emoji not in REACTION_EMOJIS:
        raise service.RequestError(400, "BAD_EMOJI", "unsupported reaction emoji")
    ts = store.iso(_now(now))
    mid = int(message_id)

    with engine.begin() as c:
        row = c.execute(
            text("SELECT deleted_at FROM contest_chat_messages WHERE contest_id = :c AND id = :id"),
            {"c": cid, "id": mid},
        ).first()
        if row is None or row[0] is not None:
            raise service.RequestError(404, "NOT_FOUND", "message not found")
        exists = c.execute(
            text("""SELECT 1 FROM contest_chat_reactions
                    WHERE message_id = :m AND user_id = :u AND emoji = :e"""),
            {"m": mid, "u": user_id, "e": emoji},
        ).first()
        if exists is not None:
            c.execute(
                text("""DELETE FROM contest_chat_reactions
                        WHERE message_id = :m AND user_id = :u AND emoji = :e"""),
                {"m": mid, "u": user_id, "e": emoji},
            )
        else:
            c.execute(
                text("""INSERT INTO contest_chat_reactions (message_id, user_id, emoji, created_at)
                        VALUES (:m, :u, :e, :ts)"""),
                {"m": mid, "u": user_id, "e": emoji, "ts": ts},
            )
        c.execute(
            text("UPDATE contest_chat_messages SET updated_at = :ts WHERE id = :m"),
            {"ts": ts, "m": mid},
        )
        rx = _reactions_by_message(c, [mid], user_id).get(mid, [])
    return {"message_id": mid, "reactions": rx}


def mark_read(engine, contest, user_id: str, last_read_message_id: int,
              now: datetime | None = None) -> int:
    cid = _contest_id(contest)
    try:
        target = max(0, int(last_read_message_id))
    except (TypeError, ValueError) as e:
        raise service.RequestError(400, "BAD_REQUEST", "last_read_message_id must be an integer") from e
    ts = store.iso(_now(now))

    with engine.begin() as c:
        row = c.execute(
            text("SELECT last_read_message_id FROM contest_chat_read_state WHERE contest_id = :c AND user_id = :u"),
            {"c": cid, "u": user_id},
        ).first()
        if row is not None:
            new_val = max(int(row[0]), target)
            c.execute(
                text("""UPDATE contest_chat_read_state
                        SET last_read_message_id = :v, updated_at = :ts
                        WHERE contest_id = :c AND user_id = :u"""),
                {"c": cid, "u": user_id, "v": new_val, "ts": ts},
            )
        else:
            new_val = target
            c.execute(
                text("""INSERT INTO contest_chat_read_state (contest_id, user_id, last_read_message_id, updated_at)
                        VALUES (:c, :u, :v, :ts)"""),
                {"c": cid, "u": user_id, "v": new_val, "ts": ts},
            )
    return new_val


def unread_exists(engine, contest, user_id: str) -> bool:
    cid = _contest_id(contest)
    with engine.connect() as c:
        row = c.execute(
            text("""SELECT 1 FROM contest_chat_messages m
                    WHERE m.contest_id = :c
                      AND m.deleted_at IS NULL
                      AND m.user_id != :u
                      AND m.id > COALESCE(
                          (SELECT r.last_read_message_id FROM contest_chat_read_state r
                           WHERE r.contest_id = :c AND r.user_id = :u),
                          0
                      )
                    LIMIT 1"""),
            {"c": cid, "u": user_id},
        ).first()
    return row is not None


def poll_messages(engine, contest, viewer_id: str, after_id: int | None,
                  updated_since: str, limit: int = 50,
                  now: datetime | None = None) -> dict:
    """Return new messages (id > after_id) and changed messages (id <= after_id, updated > since)."""
    server_time = store.iso(_now(now))
    cid = _contest_id(contest)
    lim = max(1, min(100, int(limit)))
    after = 0 if after_id is None else int(after_id)
    since = normalize_iso(updated_since)

    with engine.connect() as c:
        new_rows = c.execute(
            text("""SELECT m.id, m.user_id, COALESCE(e.display_name, m.user_id),
                           m.body, m.created_at, m.edited_at, m.moderation_status
                    FROM contest_chat_messages m
                    LEFT JOIN contest_entry e
                      ON e.contest_id = m.contest_id AND e.user_id = m.user_id
                    WHERE m.contest_id = :c AND m.deleted_at IS NULL AND m.id > :after
                    ORDER BY m.id ASC LIMIT :lim"""),
            {"c": cid, "after": after, "lim": lim},
        ).all()
        changed_rows = c.execute(
            text("""SELECT m.id, m.user_id, COALESCE(e.display_name, m.user_id),
                           m.body, m.created_at, m.edited_at, m.moderation_status, m.deleted_at
                    FROM contest_chat_messages m
                    LEFT JOIN contest_entry e
                      ON e.contest_id = m.contest_id AND e.user_id = m.user_id
                    WHERE m.contest_id = :c
                      AND COALESCE(m.updated_at, m.edited_at, m.created_at) > :since
                      AND m.id <= :after
                    ORDER BY m.id ASC LIMIT :lim"""),
            {"c": cid, "since": since, "after": after, "lim": lim},
        ).all()
        return {
            "messages": _serialise_rows(c, new_rows, viewer_id),
            "changed": _serialise_rows(c, changed_rows, viewer_id, include_deleted_flag=True),
            "server_time": server_time,
        }


def first_unread_id(engine, contest, user_id: str) -> int | None:
    cid = _contest_id(contest)
    with engine.connect() as c:
        val = c.execute(
            text("""SELECT MIN(m.id) FROM contest_chat_messages m
                    WHERE m.contest_id = :c
                      AND m.deleted_at IS NULL
                      AND m.id > COALESCE(
                          (SELECT r.last_read_message_id FROM contest_chat_read_state r
                           WHERE r.contest_id = :c AND r.user_id = :u),
                          0
                      )"""),
            {"c": cid, "u": user_id},
        ).scalar_one()
    return int(val) if val is not None else None
