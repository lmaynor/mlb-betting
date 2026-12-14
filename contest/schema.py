"""DDL for the contest tables. Postgres in prod (pg8000), SQLite in tests -- the same dialect switch BetTracker uses.

Money columns are BIGINT cents. Timestamps are ISO-8601 UTC TEXT (repo convention). `contest_ledger` is append-only and is the audit
trail: `contest_entry.balance_cents` is a cached running total that `store.reconcile` checks against the ledger sum.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy import text

from contest.rules import ContestRules

_PK = "{PK}"

TABLES = [
    f"""CREATE TABLE IF NOT EXISTS contest (
        id            {_PK},
        slug          TEXT NOT NULL UNIQUE,
        name          TEXT NOT NULL,
        sport         TEXT NOT NULL,
        status        TEXT NOT NULL DEFAULT 'open',
        starts_at     TEXT,
        ends_at       TEXT,
        rules_json    TEXT NOT NULL,
        created_at    TEXT NOT NULL
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_invite (
        code          TEXT PRIMARY KEY,
        contest_id    INTEGER NOT NULL,
        max_uses      INTEGER NOT NULL DEFAULT 1,
        uses          INTEGER NOT NULL DEFAULT 0,
        created_at    TEXT NOT NULL
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_entry (
        id            {_PK},
        contest_id    INTEGER NOT NULL,
        user_id       TEXT NOT NULL,
        display_name  TEXT NOT NULL,
        name_key      TEXT NOT NULL,
        name_changes  INTEGER NOT NULL DEFAULT 0,
        balance_cents BIGINT NOT NULL DEFAULT 0,
        status        TEXT NOT NULL DEFAULT 'active',
        joined_at     TEXT NOT NULL,
        eliminated_at TEXT,
        boosts_remaining INTEGER,
        UNIQUE (contest_id, user_id),
        UNIQUE (contest_id, name_key)
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_game (
        id            {_PK},
        contest_id    INTEGER NOT NULL,
        sport         TEXT NOT NULL,
        espn_event_id TEXT NOT NULL,
        bp_key        TEXT,
        away_team     TEXT,
        home_team     TEXT,
        commence_time TEXT NOT NULL,
        round_label   TEXT,
        status        TEXT NOT NULL DEFAULT 'scheduled',
        home_score    INTEGER,
        away_score    INTEGER,
        teams_json    TEXT,
        state_json    TEXT,
        UNIQUE (contest_id, espn_event_id)
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_halftime (
        game_id       INTEGER PRIMARY KEY,
        state         TEXT NOT NULL,
        first_seen    TEXT NOT NULL,
        opened_at     TEXT,
        closed_at     TEXT,
        close_reason  TEXT,
        home_score    INTEGER,
        away_score    INTEGER,
        polls         INTEGER NOT NULL DEFAULT 1
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_notice (
        contest_id    INTEGER NOT NULL,
        key           TEXT NOT NULL,
        sent_at       TEXT NOT NULL,
        PRIMARY KEY (contest_id, key)
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_admin_log (
        id            {_PK},
        contest_id    INTEGER NOT NULL,
        ts            TEXT NOT NULL,
        actor         TEXT NOT NULL,
        action        TEXT NOT NULL,
        detail_json   TEXT
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_quote (
        game_id       INTEGER NOT NULL,
        market        TEXT NOT NULL,
        side          TEXT NOT NULL,
        line          DOUBLE PRECISION,
        price         INTEGER NOT NULL,
        fetched_at    TEXT NOT NULL,
        source        TEXT,
        PRIMARY KEY (game_id, market, side)
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_bet (
        id              {_PK},
        entry_id        INTEGER NOT NULL,
        kind            TEXT NOT NULL,
        stake_cents     BIGINT NOT NULL,
        payout_cents    BIGINT,
        status          TEXT NOT NULL DEFAULT 'pending',
        teaser_points   DOUBLE PRECISION NOT NULL DEFAULT 0,
        idempotency_key TEXT NOT NULL,
        phase           TEXT NOT NULL DEFAULT 'pregame',
        group_id        TEXT,
        ticket_price    INTEGER,
        group_model     TEXT,
        boost_bp        INTEGER NOT NULL DEFAULT 0,
        boosted_payout_cents BIGINT,
        placed_at       TEXT NOT NULL,
        settled_at      TEXT,
        UNIQUE (entry_id, idempotency_key)
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_leg (
        id               {_PK},
        bet_id           INTEGER NOT NULL,
        game_id          INTEGER NOT NULL,
        market           TEXT NOT NULL,
        side             TEXT NOT NULL,
        line             DOUBLE PRECISION,
        price            INTEGER NOT NULL,
        quote_fetched_at TEXT,
        result           TEXT,
        graded_at        TEXT
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_blackjack (
        id                    {_PK},
        entry_id              INTEGER NOT NULL,
        status                TEXT NOT NULL DEFAULT 'open',
        stake_cents           BIGINT NOT NULL,
        state_json            TEXT NOT NULL,
        bankroll_before_cents BIGINT NOT NULL,
        outcome               TEXT,
        payout_cents          BIGINT,
        credited_cents        BIGINT,
        created_at            TEXT NOT NULL,
        settled_at            TEXT
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_ledger (
        id                  {_PK},
        entry_id            INTEGER NOT NULL,
        ts                  TEXT NOT NULL,
        kind                TEXT NOT NULL,
        amount_cents        BIGINT NOT NULL,
        bet_id              INTEGER,
        balance_after_cents BIGINT NOT NULL,
        note                TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS contest_bridge_code (
        code_hash           TEXT PRIMARY KEY,
        user_id             TEXT NOT NULL,
        profile_json        TEXT,
        created_at          TEXT NOT NULL,
        expires_at          TEXT NOT NULL,
        nonce_hash          TEXT,
        consumed_at         TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS contest_bridge_session (
        token_hash          TEXT PRIMARY KEY,
        user_id             TEXT NOT NULL,
        profile_json        TEXT,
        created_at          TEXT NOT NULL,
        last_seen_at        TEXT NOT NULL,
        expires_at          TEXT NOT NULL,
        revoked_at          TEXT
    )""",
    f"""CREATE TABLE IF NOT EXISTS contest_chat_messages (
        id                    {_PK},
        contest_id            INTEGER NOT NULL,
        user_id               TEXT NOT NULL,
        client_nonce          TEXT NOT NULL,
        body                  TEXT NOT NULL,
        created_at            TEXT NOT NULL,
        edited_at             TEXT,
        deleted_at            TEXT,
        updated_at            TEXT,
        moderation_status     TEXT NOT NULL DEFAULT 'unchecked',
        moderation_score      REAL,
        moderation_checked_at TEXT,
        UNIQUE (user_id, client_nonce)
    )""",
    """CREATE TABLE IF NOT EXISTS contest_chat_reactions (
        message_id            INTEGER NOT NULL,
        user_id               TEXT NOT NULL,
        emoji                 TEXT NOT NULL,
        created_at            TEXT NOT NULL,
        PRIMARY KEY (message_id, user_id, emoji)
    )""",
    """CREATE TABLE IF NOT EXISTS contest_chat_read_state (
        contest_id            INTEGER NOT NULL,
        user_id               TEXT NOT NULL,
        last_read_message_id  INTEGER NOT NULL DEFAULT 0,
        updated_at            TEXT NOT NULL,
        PRIMARY KEY (contest_id, user_id)
    )""",
    """CREATE TABLE IF NOT EXISTS contest_pass_state (
        contest_id    INTEGER NOT NULL,
        pass_kind     TEXT NOT NULL,
        last_run_at   TEXT,
        tier          TEXT,
        updated_at    TEXT NOT NULL,
        PRIMARY KEY (contest_id, pass_kind)
    )""",
]

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_contest_leg_game ON contest_leg (game_id)",
    "CREATE INDEX IF NOT EXISTS idx_contest_leg_bet ON contest_leg (bet_id)",
    "CREATE INDEX IF NOT EXISTS idx_contest_bet_entry ON contest_bet (entry_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_contest_bet_group ON contest_bet (entry_id, group_id)",
    "CREATE INDEX IF NOT EXISTS idx_contest_ledger_entry ON contest_ledger (entry_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_contest_blackjack_one_open ON contest_blackjack (entry_id) WHERE status = 'open'",
    "CREATE INDEX IF NOT EXISTS idx_contest_game_contest ON contest_game (contest_id, commence_time)",
    # API audit 2026-12-01: these three reads had no index on their filter column at all (full scans).
    "CREATE INDEX IF NOT EXISTS idx_contest_invite_contest ON contest_invite (contest_id, created_at, code)",
    "CREATE INDEX IF NOT EXISTS idx_contest_admin_log_contest ON contest_admin_log (contest_id, id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_contest_bet_entry_settled ON contest_bet (entry_id, settled_at, id)",
    "CREATE INDEX IF NOT EXISTS idx_contest_bridge_session_user ON contest_bridge_session (user_id)",
    "CREATE INDEX IF NOT EXISTS idx_contest_chat_messages_contest ON contest_chat_messages (contest_id, created_at DESC, id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_contest_chat_messages_updated ON contest_chat_messages (contest_id, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_contest_chat_messages_moderation ON contest_chat_messages (moderation_status) WHERE moderation_status = 'unchecked'",
]


def ddl(dialect: str) -> list[str]:
    pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if dialect == "sqlite" else "SERIAL PRIMARY KEY"
    return [t.replace(_PK, pk) for t in TABLES] + INDEXES


_ADDED_COLUMNS = (
    ("contest_entry", "boosts_remaining", "INTEGER"),
    ("contest_bet", "boost_bp", "INTEGER NOT NULL DEFAULT 0"),
    ("contest_bet", "boosted_payout_cents", "BIGINT"),
    ("contest_bet", "group_model", "TEXT"),
    ("contest_bridge_code", "nonce_hash", "TEXT"),
    ("contest_bridge_code", "consumed_at", "TEXT"),
    ("contest_bridge_session", "revoked_at", "TEXT"),
    ("contest_chat_messages", "updated_at", "TEXT"),
)


def _columns(c, table: str) -> set[str]:
    if c.dialect.name == "sqlite":
        return {row[1] for row in c.execute(text(f"PRAGMA table_info({table})")).all()}
    return {row[0] for row in c.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name = :t AND table_schema = current_schema()"), {"t": table}).all()}


def ensure_schema(engine: sa.engine.Engine) -> None:
    """Create every table and index if missing. Idempotent; safe at every start-up."""
    pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if engine.dialect.name == "sqlite" else "SERIAL PRIMARY KEY"
    with engine.begin() as c:
        for stmt in TABLES:
            c.execute(text(stmt.replace(_PK, pk)))
        cols_cache: dict[str, set[str]] = {}
        for table, col, col_ddl in _ADDED_COLUMNS:
            cols = cols_cache.setdefault(table, _columns(c, table))
            if col not in cols:
                c.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_ddl}"))
                cols.add(col)
        for stmt in INDEXES:
            c.execute(text(stmt))
        for cid, raw_rules in c.execute(text("SELECT id, rules_json FROM contest")).all():
            grant = ContestRules.from_json(raw_rules).profit_boosts_per_player
            c.execute(text("UPDATE contest_entry SET boosts_remaining = :g WHERE contest_id = :c AND boosts_remaining IS NULL"),
                      {"g": grant, "c": cid})
        c.execute(text("UPDATE contest_chat_messages SET updated_at = COALESCE(edited_at, created_at) WHERE updated_at IS NULL"))
