"""SQLite-backed IdentityStore with in-memory O(1) lookup snapshots and duplicate mint guard."""
from __future__ import annotations

import json
import sqlite3
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from mlb_core.identity.model import (
    MISS_BUCKETS,
    AliasRecord,
    PlayerRecord,
    QuarantineRecord,
    SourceKeyRecord,
    TeamAliasEntry,
    TeamRecord,
)
from mlb_core.identity.normalize import (
    collapse_spaced_initials,
    merge_single_letter_tokens,
    norm_first_last,
    norm_name,
    norm_surname,
)

BEEZY_IDENTITY_NAMESPACE = uuid.UUID("7f3d5c2a-9e4b-4b8d-a1c3-6f2e8d4c1b90")
DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "identity.sqlite"

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS players_master (
    canonical_player_id TEXT PRIMARY KEY,
    sport TEXT NOT NULL,
    canonical_name TEXT NOT NULL,
    birth_date TEXT,
    primary_league_id TEXT,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS source_key_registry (
    source TEXT NOT NULL,
    sport TEXT NOT NULL,
    source_entity_type TEXT NOT NULL,
    source_key TEXT NOT NULL,
    canonical_id TEXT NOT NULL,
    valid_from TEXT,
    valid_to TEXT,
    confidence REAL NOT NULL DEFAULT 1.0,
    provenance TEXT NOT NULL DEFAULT '',
    created_at_utc TEXT NOT NULL,
    PRIMARY KEY (source, sport, source_entity_type, source_key, canonical_id)
);

CREATE TABLE IF NOT EXISTS alias_table (
    alias_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sport TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    alias_norm TEXT NOT NULL,
    alias_kind TEXT NOT NULL,
    canonical_id TEXT NOT NULL,
    team_scope_id_nullable TEXT,
    valid_from TEXT,
    valid_to TEXT,
    approved_by TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS teams (
    canonical_team_id TEXT PRIMARY KEY,
    sport TEXT NOT NULL,
    franchise_slug TEXT NOT NULL,
    canonical_code TEXT NOT NULL,
    display_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS unmapped_quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    source TEXT NOT NULL,
    sport TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    raw_payload_json TEXT NOT NULL,
    miss_bucket TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS player_team_history (
    canonical_player_id TEXT NOT NULL,
    sport TEXT NOT NULL,
    team_id TEXT NOT NULL,
    valid_from TEXT,
    valid_to TEXT,
    PRIMARY KEY (canonical_player_id, team_id)
);

CREATE INDEX IF NOT EXISTS idx_players_sport ON players_master(sport);
CREATE INDEX IF NOT EXISTS idx_players_league_id ON players_master(sport, primary_league_id);
CREATE INDEX IF NOT EXISTS idx_source_key_lookup ON source_key_registry(source, sport, source_entity_type, source_key);
CREATE INDEX IF NOT EXISTS idx_alias_lookup ON alias_table(sport, entity_type, alias_norm);
"""


def make_canonical_player_id(sport: str, league: str, league_id: str) -> str:
    """Deterministic UUIDv5 surrogate player ID: 'pl:<sport>:<uuid5>'."""
    sp = sport.strip().lower()
    lg = league.strip().lower()
    lid = str(league_id).strip()
    seed = f"{sp}|{lg}|{lid}"
    return f"pl:{sp}:{uuid.uuid5(BEEZY_IDENTITY_NAMESPACE, seed)}"


def make_canonical_team_id(sport: str, canonical_code: str) -> str:
    """Deterministic team ID: 'tm:<sport>:<canonical_code_lower>'."""
    return f"tm:{sport.strip().lower()}:{canonical_code.strip().lower()}"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _clean_dob(dob: str | None) -> str | None:
    if dob is None:
        return None
    s = str(dob).strip()
    if not s or s.lower() in ("none", "nan", "nat"):
        return None
    return s[:10]


class IdentityStore:
    """SQLite-backed identity registry loaded into in-memory lookup dicts on construction."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        data_dir: str | Path | None = None,
        load_yaml: bool = True,
    ) -> None:
        self.db_path = str(db_path)
        self.data_dir = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=DELETE")
        self.conn.executescript(_SCHEMA_SQL)
        self.conn.commit()

        # In-memory lookup structures
        self.players: dict[str, PlayerRecord] = {}
        self._players_by_sport: dict[str, list[PlayerRecord]] = defaultdict(list)
        self._by_dob_surname: dict[tuple[str, str, str], str] = {}
        self._by_league_id: dict[tuple[str, str], str] = {}
        self._player_teams: dict[str, set[str]] = defaultdict(set)
        self._players_by_last: dict[tuple[str, str], list[str]] = defaultdict(list)
        self._player_first_last: dict[str, tuple[str, str]] = {}
        self._player_norm_name: dict[str, str] = {}

        self.source_keys: dict[tuple[str, str, str, str], list[SourceKeyRecord]] = defaultdict(list)
        self._source_key_seen: set[tuple[str, str, str, str, str]] = set()
        self._tier1_variants: dict[tuple[str, str], set[str]] = defaultdict(set)

        self.aliases: dict[tuple[str, str, str], list[AliasRecord]] = defaultdict(list)
        self._alias_seen: set[tuple[str, str, str, str, str, str | None]] = set()

        self.teams: dict[str, TeamRecord] = {}
        self._team_by_canon_code: dict[tuple[str, str], TeamRecord] = {}
        self._team_yaml_aliases: dict[tuple[str, str], list[TeamAliasEntry]] = defaultdict(list)

        self.diminutives: dict[str, set[str]] = defaultdict(set)
        self.manual_aliases: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

        if load_yaml:
            self._load_yaml_configs()
        self._load_from_sqlite()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> IdentityStore:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def commit(self) -> None:
        self.conn.commit()

    # ------------------------------------------------------------------ YAML & DB Loading
    def _load_yaml_configs(self) -> None:
        dim_path = self.data_dir / "diminutives.yaml"
        if dim_path.exists():
            data = yaml.safe_load(dim_path.read_text(encoding="utf-8")) or {}
            for pair in data.get("pairs") or []:
                if isinstance(pair, (list, tuple)) and len(pair) == 2:
                    a = str(pair[0]).strip().lower()
                    b = str(pair[1]).strip().lower()
                    if a and b:
                        self.diminutives[a].add(b)
                        self.diminutives[b].add(a)

        for teams_file in sorted(self.data_dir.glob("teams_*.yaml")):
            data = yaml.safe_load(teams_file.read_text(encoding="utf-8")) or {}
            sp = str(data.get("sport") or teams_file.stem.replace("teams_", "")).strip().lower()
            for entry in data.get("teams") or []:
                code = str(entry["canonical_code"]).strip().upper()
                cid = str(entry.get("canonical_team_id") or make_canonical_team_id(sp, code)).strip().lower()
                display = str(entry.get("display_name") or code).strip()
                trec = TeamRecord(
                    canonical_team_id=cid,
                    sport=sp,
                    franchise_slug=code.lower(),
                    canonical_code=code,
                    display_name=display,
                )
                self.teams[cid] = trec
                self._team_by_canon_code[(sp, code)] = trec
                for al in entry.get("aliases") or []:
                    acode = str(al["code"]).strip().upper()
                    asrc = str(al["source"]).strip().lower()
                    ta = TeamAliasEntry(
                        source=asrc,
                        code=acode,
                        valid_from=al.get("valid_from"),
                        valid_to=al.get("valid_to"),
                        canonical_team_id=cid,
                    )
                    self._team_yaml_aliases[(sp, acode)].append(ta)

        manual_path = self.data_dir / "manual_aliases.yaml"
        if manual_path.exists():
            data = yaml.safe_load(manual_path.read_text(encoding="utf-8")) or {}
            for item in data.get("entries") or []:
                sp = str(item["sport"]).strip().lower()
                anorm = norm_name(str(item["alias_norm"]))
                if sp and anorm and item.get("canonical_id"):
                    self.manual_aliases[(sp, anorm)].append(dict(item))

    def _index_player_memory(self, rec: PlayerRecord) -> None:
        self.players[rec.canonical_player_id] = rec
        self._players_by_sport[rec.sport].append(rec)
        if rec.primary_league_id:
            self._by_league_id[(rec.sport, rec.primary_league_id)] = rec.canonical_player_id
        n = norm_name(rec.canonical_name)
        self._player_norm_name[rec.canonical_player_id] = n
        if n:
            toks = n.split()
            surname = toks[-1]
            if rec.birth_date:
                self._by_dob_surname.setdefault((rec.sport, rec.birth_date, surname), rec.canonical_player_id)
            if len(toks) >= 2:
                self._player_first_last[rec.canonical_player_id] = (toks[0], surname)
            else:
                self._player_first_last[rec.canonical_player_id] = (n, surname)
            self._players_by_last[(rec.sport, surname)].append(rec.canonical_player_id)
            collapsed = collapse_spaced_initials(n)
            if collapsed != n:
                self._tier1_variants[(rec.sport, collapsed)].add(rec.canonical_player_id)
            merged = merge_single_letter_tokens(n)
            if merged != n:
                self._tier1_variants[(rec.sport, merged)].add(rec.canonical_player_id)

    def _index_source_key_memory(self, rec: SourceKeyRecord) -> None:
        sig = (rec.source, rec.sport, rec.source_entity_type, rec.source_key, rec.canonical_id)
        if sig in self._source_key_seen:
            return
        self._source_key_seen.add(sig)
        self.source_keys[(rec.source, rec.sport, rec.source_entity_type, rec.source_key)].append(rec)
        if rec.source == "beezy_master" and rec.source_entity_type == "player":
            collapsed = collapse_spaced_initials(rec.source_key)
            if collapsed != rec.source_key:
                self._tier1_variants[(rec.sport, collapsed)].add(rec.canonical_id)
            merged = merge_single_letter_tokens(rec.source_key)
            if merged != rec.source_key:
                self._tier1_variants[(rec.sport, merged)].add(rec.canonical_id)

    def _index_alias_memory(self, rec: AliasRecord) -> None:
        sig = (
            rec.sport,
            rec.entity_type,
            rec.alias_norm,
            rec.alias_kind,
            rec.canonical_id,
            rec.team_scope_id_nullable,
        )
        if sig in self._alias_seen:
            return
        self._alias_seen.add(sig)
        self.aliases[(rec.sport, rec.entity_type, rec.alias_norm)].append(rec)

    def _load_from_sqlite(self) -> None:
        cur = self.conn.cursor()

        for row in cur.execute(
            "SELECT canonical_player_id, sport, canonical_name, birth_date, primary_league_id, status "
            "FROM players_master ORDER BY canonical_player_id"
        ):
            rec = PlayerRecord(*row)
            self._index_player_memory(rec)

        for row in cur.execute(
            "SELECT canonical_player_id, team_id FROM player_team_history ORDER BY canonical_player_id, team_id"
        ):
            self._player_teams[row[0]].add(row[1])

        for row in cur.execute(
            "SELECT source, sport, source_entity_type, source_key, canonical_id, "
            "valid_from, valid_to, confidence, provenance, created_at_utc "
            "FROM source_key_registry ORDER BY source, sport, source_entity_type, source_key, canonical_id"
        ):
            self._index_source_key_memory(SourceKeyRecord(*row))

        for row in cur.execute(
            "SELECT alias_id, sport, entity_type, alias_norm, alias_kind, canonical_id, "
            "team_scope_id_nullable, valid_from, valid_to, approved_by "
            "FROM alias_table ORDER BY alias_id"
        ):
            self._index_alias_memory(AliasRecord(*row))

        for row in cur.execute(
            "SELECT canonical_team_id, sport, franchise_slug, canonical_code, display_name "
            "FROM teams ORDER BY canonical_team_id"
        ):
            trec = TeamRecord(*row)
            self.teams[trec.canonical_team_id] = trec
            self._team_by_canon_code[(trec.sport, trec.canonical_code.upper())] = trec

    # ------------------------------------------------------------------ Mutators
    def upsert_team(
        self,
        sport: str,
        canonical_code: str,
        display_name: str,
        *,
        franchise_slug: str | None = None,
        canonical_team_id: str | None = None,
        commit: bool = True,
    ) -> str:
        sp = sport.strip().lower()
        code = canonical_code.strip().upper()
        slug = (franchise_slug or code).strip().lower()
        cid = (canonical_team_id or make_canonical_team_id(sp, code)).strip().lower()
        self.conn.execute(
            "INSERT OR REPLACE INTO teams (canonical_team_id, sport, franchise_slug, canonical_code, display_name) "
            "VALUES (?, ?, ?, ?, ?)",
            (cid, sp, slug, code, display_name.strip()),
        )
        if commit:
            self.conn.commit()
        trec = TeamRecord(cid, sp, slug, code, display_name.strip())
        self.teams[cid] = trec
        self._team_by_canon_code[(sp, code)] = trec
        return cid

    def register_source_key(
        self,
        source: str,
        sport: str,
        source_entity_type: str,
        source_key: str,
        canonical_id: str,
        *,
        valid_from: str | None = None,
        valid_to: str | None = None,
        confidence: float = 1.0,
        provenance: str = "",
        created_at_utc: str | None = None,
        commit: bool = True,
    ) -> None:
        src = source.strip().lower()
        sp = sport.strip().lower()
        etype = source_entity_type.strip().lower()
        skey = str(source_key).strip()
        if not skey:
            return
        sig = (src, sp, etype, skey, canonical_id)
        if sig in self._source_key_seen:
            return
        ts = created_at_utc or _utc_now_iso()
        self.conn.execute(
            "INSERT OR IGNORE INTO source_key_registry "
            "(source, sport, source_entity_type, source_key, canonical_id, valid_from, valid_to, "
            "confidence, provenance, created_at_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (src, sp, etype, skey, canonical_id, valid_from, valid_to, float(confidence), provenance, ts),
        )
        if commit:
            self.conn.commit()
        self._index_source_key_memory(
            SourceKeyRecord(src, sp, etype, skey, canonical_id, valid_from, valid_to, float(confidence), provenance, ts)
        )

    def add_player_team(
        self,
        canonical_player_id: str,
        sport: str,
        team_id: str,
        *,
        valid_from: str | None = None,
        valid_to: str | None = None,
        commit: bool = True,
    ) -> None:
        sp = sport.strip().lower()
        tid = team_id.strip().lower()
        if tid in self._player_teams.get(canonical_player_id, ()):
            return
        self.conn.execute(
            "INSERT OR IGNORE INTO player_team_history (canonical_player_id, sport, team_id, valid_from, valid_to) "
            "VALUES (?, ?, ?, ?, ?)",
            (canonical_player_id, sp, tid, valid_from, valid_to),
        )
        if commit:
            self.conn.commit()
        self._player_teams[canonical_player_id].add(tid)

    def add_alias(
        self,
        sport: str,
        entity_type: str,
        alias_norm: str,
        alias_kind: str,
        canonical_id: str,
        *,
        team_scope_id_nullable: str | None = None,
        valid_from: str | None = None,
        valid_to: str | None = None,
        approved_by: str = "",
        commit: bool = True,
    ) -> int | None:
        sp = sport.strip().lower()
        etype = entity_type.strip().lower()
        anorm = norm_name(alias_norm) if etype == "player" else alias_norm.strip().upper()
        tscope = team_scope_id_nullable.strip().lower() if team_scope_id_nullable else None
        sig = (sp, etype, anorm, alias_kind, canonical_id, tscope)
        if sig in self._alias_seen or not anorm:
            return None
        cur = self.conn.execute(
            "INSERT INTO alias_table "
            "(sport, entity_type, alias_norm, alias_kind, canonical_id, team_scope_id_nullable, "
            "valid_from, valid_to, approved_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (sp, etype, anorm, alias_kind, canonical_id, tscope, valid_from, valid_to, approved_by),
        )
        if commit:
            self.conn.commit()
        rec = AliasRecord(
            cur.lastrowid,
            sp,
            etype,
            anorm,
            alias_kind,
            canonical_id,
            tscope,
            valid_from,
            valid_to,
            approved_by,
        )
        self._index_alias_memory(rec)
        return cur.lastrowid

    def mint_player(
        self,
        sport: str,
        league: str,
        league_id: str,
        canonical_name: str,
        *,
        birth_date: str | None = None,
        team_id: str | None = None,
        status: str = "active",
        source_name: str | None = None,
        external_id: str | None = None,
        provenance: str | None = None,
        created_at_utc: str | None = None,
        commit: bool = True,
    ) -> str:
        """Mint a canonical player ID from an authoritative league source, enforcing the duplicate guard:
        before minting, check (sport, birth_date, normalized_surname) and (sport, source_name, external_id);
        attach instead of duplicating."""
        sp = sport.strip().lower()
        lg = league.strip().lower()
        lid = str(league_id).strip()
        src = (source_name or lg).strip().lower()
        ext = str(external_id if external_id is not None else lid).strip()
        dob = _clean_dob(birth_date)
        surname = norm_surname(canonical_name)
        prov = provenance or lg
        ts = created_at_utc or _utc_now_iso()

        # Duplicate guard 1: (sport, source_name, external_id) and (sport, league, league_id)
        existing_cid: str | None = None
        for check_src, check_key in ((src, ext), (lg, lid)):
            hits = self.source_keys.get((check_src, sp, "player", check_key))
            if hits:
                existing_cid = hits[0].canonical_id
                break

        # Duplicate guard 2: (sport, primary_league_id)
        if existing_cid is None and lid:
            existing_cid = self._by_league_id.get((sp, lid))

        # Duplicate guard 3: (sport, birth_date, normalized_surname) when birth_date is known
        if existing_cid is None and dob and surname:
            existing_cid = self._by_dob_surname.get((sp, dob, surname))

        if existing_cid is not None:
            self.register_source_key(
                src, sp, "player", ext, existing_cid, provenance=prov, created_at_utc=ts, commit=commit
            )
            if (lg, lid) != (src, ext):
                self.register_source_key(
                    lg, sp, "player", lid, existing_cid, provenance=prov, created_at_utc=ts, commit=commit
                )
            if team_id:
                norm_tid = self.normalize_team_id_quiet(sp, team_id)
                if norm_tid:
                    self.add_player_team(existing_cid, sp, norm_tid, commit=commit)
            return existing_cid

        cid = make_canonical_player_id(sp, lg, lid)
        self.conn.execute(
            "INSERT INTO players_master "
            "(canonical_player_id, sport, canonical_name, birth_date, primary_league_id, status) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (cid, sp, canonical_name.strip(), dob, lid, status),
        )
        rec = PlayerRecord(cid, sp, canonical_name.strip(), dob, lid, status)
        self._index_player_memory(rec)

        self.register_source_key(lg, sp, "player", lid, cid, provenance=prov, created_at_utc=ts, commit=False)
        if (src, ext) != (lg, lid):
            self.register_source_key(src, sp, "player", ext, cid, provenance=prov, created_at_utc=ts, commit=False)

        n = norm_name(canonical_name)
        if n:
            self.register_source_key(
                "beezy_master", sp, "player", n, cid, provenance=prov, created_at_utc=ts, commit=False
            )

        if team_id:
            norm_tid = self.normalize_team_id_quiet(sp, team_id)
            if norm_tid:
                self.add_player_team(cid, sp, norm_tid, commit=False)

        if commit:
            self.conn.commit()
        return cid

    def write_quarantine(
        self,
        *,
        source: str,
        sport: str,
        entity_type: str,
        raw_payload: dict[str, Any],
        miss_bucket: str,
        ts_utc: str | None = None,
        commit: bool = True,
    ) -> int:
        if miss_bucket not in MISS_BUCKETS:
            raise ValueError(f"Unknown miss bucket {miss_bucket!r}")
        ts = ts_utc or _utc_now_iso()
        payload_json = json.dumps(raw_payload, sort_keys=True, ensure_ascii=True)
        cur = self.conn.execute(
            "INSERT INTO unmapped_quarantine (ts_utc, source, sport, entity_type, raw_payload_json, miss_bucket) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (ts, source.strip().lower(), sport.strip().lower(), entity_type.strip().lower(), payload_json, miss_bucket),
        )
        if commit:
            self.conn.commit()
        return int(cur.lastrowid)

    # ------------------------------------------------------------------ Query Helpers
    def player_teams(self, canonical_player_id: str) -> set[str]:
        return self._player_teams.get(canonical_player_id, set())

    def players_by_surname(self, sport: str, surname_norm: str) -> list[str]:
        return self._players_by_last.get((sport.strip().lower(), surname_norm), [])

    def player_first_last(self, canonical_player_id: str) -> tuple[str, str]:
        return self._player_first_last.get(canonical_player_id, ("", ""))

    def quarantine_rows(self) -> list[QuarantineRecord]:
        cur = self.conn.execute(
            "SELECT id, ts_utc, source, sport, entity_type, raw_payload_json, miss_bucket "
            "FROM unmapped_quarantine ORDER BY id"
        )
        return [QuarantineRecord(*row) for row in cur]

    def normalize_team_id_quiet(
        self,
        sport: str,
        raw_team: str | None,
        *,
        source: str | None = None,
        game_date: str | None = None,
    ) -> str | None:
        """Resolve a team code or canonical team ID without quarantining or counting misses."""
        if not raw_team:
            return None
        s = str(raw_team).strip()
        if not s:
            return None
        sp = sport.strip().lower()
        if s.lower().startswith("tm:"):
            return s.lower()
        code = s.upper()
        if source:
            hits = [
                r.canonical_id
                for r in self.source_keys.get((source.strip().lower(), sp, "team", code), ())
                if is_date_valid(r.valid_from, r.valid_to, game_date)
            ]
            uniq = sorted(set(hits))
            if len(uniq) == 1:
                return uniq[0]
        yaml_hits = [
            e.canonical_team_id
            for e in self._team_yaml_aliases.get((sp, code), ())
            if is_date_valid(e.valid_from, e.valid_to, game_date)
        ]
        uniq_yaml = sorted(set(yaml_hits))
        if len(uniq_yaml) == 1:
            return uniq_yaml[0]
        trec = self._team_by_canon_code.get((sp, code))
        if trec is not None:
            return trec.canonical_team_id
        return None


def is_date_valid(valid_from: str | None, valid_to: str | None, game_date: str | None) -> bool:
    """Check whether a record with [valid_from, valid_to] bounds is active on game_date
    (defaults to current UTC date when game_date is None and bounds exist)."""
    if valid_from is None and valid_to is None:
        return True
    d = str(game_date)[:10] if game_date is not None else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if valid_from is not None and d < str(valid_from)[:10]:
        return False
    if valid_to is not None and d > str(valid_to)[:10]:
        return False
    return True
