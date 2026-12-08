"""One-time sign-in bridge codes and 60-day sliding sessions for the standalone contest app.

Pure storage/token layer (no Flask, no HTTP, no service imports). Only SHA-256 hashes of codes and session tokens are stored.
"""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from contest.slips import parse_ts
from contest.store import iso

CODE_TTL_SECONDS = 60
SESSION_TTL_DAYS = 60


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def _profile_json(profile: dict | None) -> str | None:
    if profile is None:
        return None
    return json.dumps(profile)


def _read_profile(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def mint_code(engine, user_id: str, profile: dict | None, now: datetime) -> str:
    """Purge expired bridge codes and insert a fresh one-time code; returns the raw code."""
    raw = new_secret()
    now_iso = iso(now)
    exp_iso = iso(now + timedelta(seconds=CODE_TTL_SECONDS))
    with engine.begin() as c:
        c.execute(text("DELETE FROM contest_bridge_code WHERE expires_at <= :now"), {"now": now_iso})
        c.execute(
            text("""INSERT INTO contest_bridge_code (code_hash, user_id, profile_json, created_at, expires_at)
                    VALUES (:h, :u, :p, :ca, :ea)"""),
            {"h": _hash(raw), "u": user_id, "p": _profile_json(profile), "ca": now_iso, "ea": exp_iso},
        )
    return raw


def exchange_code(engine, code: str, now: datetime) -> tuple[str, str, dict] | None:
    """Burn a one-time code and, if valid and unexpired, issue a 60-day sliding session token."""
    h = _hash(code)
    with engine.begin() as c:
        sql = "SELECT user_id, profile_json, expires_at FROM contest_bridge_code WHERE code_hash = :h"
        if c.dialect.name != "sqlite":
            sql += " FOR UPDATE"
        row = c.execute(text(sql), {"h": h}).first()
        if row is None:
            return None
        user_id, profile_raw, expires_at = row[0], row[1], row[2]
        c.execute(text("DELETE FROM contest_bridge_code WHERE code_hash = :h"), {"h": h})
        if parse_ts(expires_at) <= now:
            return None
        raw_token = new_secret()
        now_iso = iso(now)
        exp_iso = iso(now + timedelta(days=SESSION_TTL_DAYS))
        c.execute(
            text("""INSERT INTO contest_bridge_session (token_hash, user_id, profile_json, created_at, last_seen_at, expires_at)
                    VALUES (:th, :u, :p, :ca, :ls, :ea)"""),
            {"th": _hash(raw_token), "u": user_id, "p": profile_raw, "ca": now_iso, "ls": now_iso, "ea": exp_iso},
        )
        return raw_token, user_id, _read_profile(profile_raw)


def validate_session(engine, token: str, now: datetime) -> tuple[str, dict] | None:
    """Validate a session token and slide its 60-day expiry window on hit; delete if expired."""
    h = _hash(token)
    with engine.begin() as c:
        row = c.execute(
            text("SELECT user_id, profile_json, expires_at FROM contest_bridge_session WHERE token_hash = :h"),
            {"h": h},
        ).first()
        if row is None:
            return None
        user_id, profile_raw, expires_at = row[0], row[1], row[2]
        if parse_ts(expires_at) <= now:
            c.execute(text("DELETE FROM contest_bridge_session WHERE token_hash = :h"), {"h": h})
            return None
        now_iso = iso(now)
        exp_iso = iso(now + timedelta(days=SESSION_TTL_DAYS))
        c.execute(
            text("UPDATE contest_bridge_session SET last_seen_at = :ls, expires_at = :ea WHERE token_hash = :h"),
            {"ls": now_iso, "ea": exp_iso, "h": h},
        )
        return user_id, _read_profile(profile_raw)


def revoke_session(engine, token: str) -> bool:
    """Revoke a session token; returns True if a matching session was deleted."""
    with engine.begin() as c:
        res = c.execute(text("DELETE FROM contest_bridge_session WHERE token_hash = :h"), {"h": _hash(token)})
        return bool(res.rowcount)
