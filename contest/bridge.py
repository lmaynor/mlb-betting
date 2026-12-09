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
SESSION_ABSOLUTE_CAP_DAYS = 120
SESSION_SLIDE_WRITE_MIN_HOURS = 24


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


def mint_code(engine, user_id: str, profile: dict | None, now: datetime, nonce_hash: str | None = None) -> str:
    """Purge expired or old consumed bridge codes and insert a fresh one-time code; returns the raw code."""
    raw = new_secret()
    now_iso = iso(now)
    exp_iso = iso(now + timedelta(seconds=CODE_TTL_SECONDS))
    consumed_cutoff_iso = iso(now - timedelta(days=1))
    with engine.begin() as c:
        c.execute(
            text(
                "DELETE FROM contest_bridge_code"
                " WHERE expires_at <= :now OR (consumed_at IS NOT NULL AND consumed_at <= :cutoff)"
            ),
            {"now": now_iso, "cutoff": consumed_cutoff_iso},
        )
        c.execute(
            text("""INSERT INTO contest_bridge_code (code_hash, user_id, profile_json, created_at, expires_at, nonce_hash)
                    VALUES (:h, :u, :p, :ca, :ea, :nh)"""),
            {"h": _hash(raw), "u": user_id, "p": _profile_json(profile), "ca": now_iso, "ea": exp_iso, "nh": nonce_hash},
        )
    return raw


def exchange_code(engine, code: str, now: datetime, nonce: str | None = None) -> tuple[str, str, dict] | None:
    """Atomically burn a one-time code and, if valid, unexpired, and matching any bound nonce, issue a session token."""
    h = _hash(code)
    now_iso = iso(now)
    with engine.begin() as c:
        # Claim first in a single UPDATE so concurrent exchanges cannot both succeed and failed attempts still burn the code.
        claimed = c.execute(
            text("UPDATE contest_bridge_code SET consumed_at = :now WHERE code_hash = :h AND consumed_at IS NULL"),
            {"now": now_iso, "h": h},
        )
        if not claimed.rowcount:
            return None
        row = c.execute(
            text("SELECT user_id, profile_json, expires_at, nonce_hash FROM contest_bridge_code WHERE code_hash = :h"),
            {"h": h},
        ).first()
        if row is None:
            return None
        user_id, profile_raw, expires_at, nonce_hash = row[0], row[1], row[2], row[3]
        if parse_ts(expires_at) <= now:
            return None
        if nonce_hash is not None:
            if not nonce or _hash(nonce) != nonce_hash:
                return None
        raw_token = new_secret()
        exp_iso = iso(now + timedelta(days=SESSION_TTL_DAYS))
        c.execute(
            text("""INSERT INTO contest_bridge_session (token_hash, user_id, profile_json, created_at, last_seen_at, expires_at)
                    VALUES (:th, :u, :p, :ca, :ls, :ea)"""),
            {"th": _hash(raw_token), "u": user_id, "p": profile_raw, "ca": now_iso, "ls": now_iso, "ea": exp_iso},
        )
        return raw_token, user_id, _read_profile(profile_raw)


def validate_session(engine, token: str, now: datetime) -> tuple[str, dict] | None:
    """Validate a session token and slide its expiry window (throttled to 24h) up to the 120-day cap."""
    h = _hash(token)
    with engine.begin() as c:
        row = c.execute(
            text(
                "SELECT user_id, profile_json, created_at, last_seen_at, expires_at, revoked_at"
                " FROM contest_bridge_session WHERE token_hash = :h"
            ),
            {"h": h},
        ).first()
        if row is None:
            return None
        user_id, profile_raw, created_at, last_seen_at, expires_at, revoked_at = (
            row[0], row[1], row[2], row[3], row[4], row[5]
        )
        if revoked_at is not None:
            return None
        cap_at = parse_ts(created_at) + timedelta(days=SESSION_ABSOLUTE_CAP_DAYS)
        if cap_at <= now or parse_ts(expires_at) <= now:
            c.execute(text("DELETE FROM contest_bridge_session WHERE token_hash = :h"), {"h": h})
            return None
        # Only write the slide update once per 24 hours to avoid a DB write on every request.
        if (now - parse_ts(last_seen_at)) > timedelta(hours=SESSION_SLIDE_WRITE_MIN_HOURS):
            now_iso = iso(now)
            exp_iso = iso(min(now + timedelta(days=SESSION_TTL_DAYS), cap_at))
            c.execute(
                text("UPDATE contest_bridge_session SET last_seen_at = :ls, expires_at = :ea WHERE token_hash = :h"),
                {"ls": now_iso, "ea": exp_iso, "h": h},
            )
        return user_id, _read_profile(profile_raw)


def revoke_session(engine, token: str, now: datetime) -> bool:
    """Revoke a session token by stamping revoked_at; returns True if an active session was revoked."""
    with engine.begin() as c:
        res = c.execute(
            text("UPDATE contest_bridge_session SET revoked_at = :ra WHERE token_hash = :h AND revoked_at IS NULL"),
            {"ra": iso(now), "h": _hash(token)},
        )
        return bool(res.rowcount)


def revoke_user_sessions(engine, user_id: str, now: datetime) -> int:
    """Revoke all active sessions for a user; returns the number of sessions revoked."""
    with engine.begin() as c:
        res = c.execute(
            text("UPDATE contest_bridge_session SET revoked_at = :ra WHERE user_id = :u AND revoked_at IS NULL"),
            {"ra": iso(now), "u": user_id},
        )
        return int(res.rowcount or 0)
