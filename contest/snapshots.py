"""Contest snapshots: a full, restorable copy of one contest's state (OPS-215).

The owner asked for a rollback capability for the bowl contest (Dec 14, 2026: "add some sort of snapshot capability in
case we need to rollback"). A snapshot is ONE JSON bundle holding every contest-scoped row needed to recreate the
contest exactly: the contest row itself (rules and switches live in its rules_json), invites, entries (balances and
boost counts), games, halftime windows, quotes, bets with their legs and stored prices, blackjack hands, the ledger,
notices, and the chat tables. Each section carries a row count and a SHA-256 over its canonical serialisation in the
bundle's manifest, and a restore refuses to touch the database unless every checksum verifies.

Two deliberate exclusions, both by design:
  * `contest_admin_log` is append-only audit (see store.log_admin): a rollback must not rewrite the record of what
    organisers did, and the restore itself appends its own row there through the normal admin-op logging.
  * the bridge tables (`contest_bridge_code` / `contest_bridge_session`) are global sign-in artefacts, not contest
    state; a restore never resurrects old sessions. Clerk participant roles are likewise not store-owned: joining
    writes the role to the user's Clerk private metadata from the Next layer. The manifest therefore RECORDS the
    role assignment the store can prove -- every entry's user id holds "participant" for this contest -- so a
    restore can be reconciled against Clerk; organiser ("admin") roles live only in Clerk and are never touched.

Storage is the project's existing one: when MLB_GCS_BUCKET is set (as on the Cloud Run services) bundles live under
contest/snapshots/<slug>/ in that bucket, the same pattern contest/parlayseed.py archives with. Otherwise bundles
live in a local directory (CONTEST_SNAPSHOT_DIR, or ./contest-snapshots). An index.json in the same prefix lists
every snapshot with its manifest counts, so the list op never has to download bundles.

Safety properties of restore (all enforced here, not by callers):
  * a fresh snapshot of the CURRENT state is taken first (labelled pre-restore) and the restore aborts if it fails,
    so a rollback is itself reversible;
  * manifest checksums and row counts are verified before anything is written;
  * the delete + reinsert runs in ONE transaction, in dependency order (participants before bets before ledger),
    so a failure anywhere leaves the contest exactly as it was;
  * the report names the before/after row count of every section it replaced.

PARTIAL bundles: a bundle marked "partial" carries only some sections (the manifest lists the missing ones). The
only producer today is the importer for the reset lane's one-off Dec 14, 2026 snapshot, which captured entries,
invites, bets, legs, blackjack and the ledger but not the slate or the rules. Restoring a partial bundle replaces
exactly the sections it carries, in the same one transaction, and its report names the sections it did NOT restore
(live rules, switches and games are left untouched). take_snapshot always produces full bundles.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy import text

from contest.store import ContestError, iso

FORMAT = "beezy-contest-snapshot/1"

# Sections in restore-insert (dependency) order. Each entry: (section name, table, scope WHERE clause over :c).
# Deletes run in the reverse of this order. contest_admin_log and the bridge tables are excluded (see docstring).
_ENTRY_IDS = "(SELECT id FROM contest_entry WHERE contest_id = :c)"
_GAME_IDS = "(SELECT id FROM contest_game WHERE contest_id = :c)"
_BET_IDS = f"(SELECT id FROM contest_bet WHERE entry_id IN {_ENTRY_IDS})"

SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("contest", "contest", "id = :c"),
    ("invites", "contest_invite", "contest_id = :c"),
    ("entries", "contest_entry", "contest_id = :c"),
    ("games", "contest_game", "contest_id = :c"),
    ("halftime", "contest_halftime", f"game_id IN {_GAME_IDS}"),
    ("quotes", "contest_quote", f"game_id IN {_GAME_IDS}"),
    ("bets", "contest_bet", f"entry_id IN {_ENTRY_IDS}"),
    ("legs", "contest_leg", f"bet_id IN {_BET_IDS}"),
    ("blackjack", "contest_blackjack", f"entry_id IN {_ENTRY_IDS}"),
    ("ledger", "contest_ledger", f"entry_id IN {_ENTRY_IDS}"),
    ("notices", "contest_notice", "contest_id = :c"),
    ("chat_messages", "contest_chat_messages", "contest_id = :c"),
    ("chat_reactions", "contest_chat_reactions",
     f"message_id IN (SELECT id FROM contest_chat_messages WHERE contest_id = :c)"),
    ("chat_read_state", "contest_chat_read_state", "contest_id = :c"),
)

# Tables whose Postgres SERIAL sequence must be advanced past the restored ids (SQLite AUTOINCREMENT tracks the
# max rowid itself). contest_admin_log is not restored, so it is not listed.
_SERIAL_TABLES = ("contest_entry", "contest_game", "contest_bet", "contest_leg", "contest_blackjack",
                  "contest_ledger", "contest_chat_messages")

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


# ------------------------------------------------------------------------------------------------------------ storage

class LocalStorage:
    """Snapshot bundles as files under a directory (dev, staging, tests)."""

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def put(self, name: str, data: bytes) -> None:
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def get(self, name: str) -> bytes | None:
        p = self.root / name
        return p.read_bytes() if p.is_file() else None

    def names(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file())


class GcsStorage:
    """Snapshot bundles in the project's GCS bucket under a key prefix (production)."""

    def __init__(self, bucket: str, prefix: str):
        self.bucket, self.prefix = bucket, prefix.strip("/")

    def _blob(self, name: str):
        from google.cloud import storage as gcs          # lazy: only the deployed services carry the client
        return gcs.Client().bucket(self.bucket).blob(f"{self.prefix}/{name}")

    def put(self, name: str, data: bytes) -> None:
        self._blob(name).upload_from_string(data, content_type="application/json")

    def get(self, name: str) -> bytes | None:
        blob = self._blob(name)
        return blob.download_as_bytes() if blob.exists() else None

    def names(self) -> list[str]:
        from google.cloud import storage as gcs
        return sorted(b.name[len(self.prefix) + 1:] for b in gcs.Client().bucket(self.bucket).list_blobs(prefix=self.prefix + "/"))


def default_storage(slug: str):
    """Where snapshots for `slug` live: GCS when the service's bucket is bound (production), else a local directory."""
    local = (os.environ.get("CONTEST_SNAPSHOT_DIR") or "").strip()
    if local:
        return LocalStorage(Path(local) / slug)
    bucket = (os.environ.get("MLB_GCS_BUCKET") or "").strip()
    if bucket:
        return GcsStorage(bucket, f"contest/snapshots/{slug}")
    return LocalStorage(Path("contest-snapshots") / slug)


# ------------------------------------------------------------------------------------------------------------ bundles

def _canonical(rows: list[dict]) -> str:
    return json.dumps(rows, sort_keys=True, separators=(",", ":"), default=str)


def _checksum(rows: list[dict]) -> str:
    return hashlib.sha256(_canonical(rows).encode("utf-8")).hexdigest()


def _snapshot_id(now: datetime, label: str) -> str:
    base = "snap-" + now.strftime("%Y%m%dT%H%M%SZ")
    slug = re.sub(r"[^a-z0-9]+", "-", (label or "").lower()).strip("-")[:40]
    return f"{base}-{slug}" if slug else base


def _read_index(storage) -> list[dict]:
    raw = storage.get("index.json")
    if raw:
        try:
            idx = json.loads(raw)
            if isinstance(idx, list):
                return idx
        except ValueError:
            pass
    return []


def _write_index(storage, entries: list[dict]) -> None:
    storage.put("index.json", json.dumps(entries, indent=1, sort_keys=True).encode("utf-8"))


def _index_entry(bundle: dict) -> dict:
    m = bundle["manifest"]
    return {"snapshot_id": bundle["snapshot_id"], "created_at": bundle["created_at"], "label": bundle["label"],
            "actor": bundle.get("actor", ""), "partial": bool(bundle.get("partial")),
            "counts": {k: v["rows"] for k, v in m["sections"].items()}}


def _register(storage, bundle: dict) -> None:
    entries = [e for e in _read_index(storage) if e.get("snapshot_id") != bundle["snapshot_id"]]
    entries.append(_index_entry(bundle))
    entries.sort(key=lambda e: (e["created_at"], e["snapshot_id"]))
    _write_index(storage, entries)


def _capture(c, contest_id: int) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for name, table, scope in SECTIONS:
        rows = c.execute(text(f"SELECT * FROM {table} WHERE {scope} ORDER BY 1, 2, 3"), {"c": contest_id}).mappings().all()
        out[name] = [dict(r) for r in rows]
    return out


def _manifest(sections: dict[str, list[dict]]) -> dict:
    entries = sections.get("entries", [])
    return {
        "sections": {name: {"rows": len(rows), "sha256": _checksum(rows)} for name, rows in sections.items()},
        # The role assignment the store can prove: membership in contest_entry IS the participant assignment.
        # Organiser roles live only in Clerk metadata (never store-owned) and are recorded as untouched.
        "clerk_roles": {str(r["user_id"]): ["participant"] for r in entries},
        "clerk_roles_note": "participant roles recorded from contest_entry membership for reconciliation; "
                            "admin roles live only in Clerk and are not captured or restored",
    }


def build_bundle(engine, contest_id: int, label: str, now: datetime, actor: str = "") -> dict:
    """Read the contest's full state into a bundle dict (no storage write). Raises NO_CONTEST for a bad id."""
    with engine.connect() as c:
        row = c.execute(text("SELECT slug FROM contest WHERE id = :c"), {"c": contest_id}).first()
        if row is None:
            raise ContestError("NO_CONTEST", f"contest {contest_id} does not exist")
        sections = _capture(c, contest_id)
    return {"format": FORMAT, "snapshot_id": _snapshot_id(now, label), "contest_id": contest_id,
            "contest_slug": row[0], "label": label or "", "actor": actor, "created_at": iso(now),
            "partial": False, "manifest": _manifest(sections), "sections": sections}


def take_snapshot(engine, contest_id: int, label: str, now: datetime, actor: str = "", storage=None) -> dict:
    """Capture the contest's state and store the bundle durably. Returns the manifest entry (id, counts, checksums)."""
    bundle = build_bundle(engine, contest_id, label, now, actor)
    storage = storage if storage is not None else default_storage(bundle["contest_slug"])
    storage.put(f"{bundle['snapshot_id']}.json", json.dumps(bundle, sort_keys=True).encode("utf-8"))
    _register(storage, bundle)
    return {"snapshot_id": bundle["snapshot_id"], "created_at": bundle["created_at"], "label": bundle["label"],
            "counts": {k: v["rows"] for k, v in bundle["manifest"]["sections"].items()},
            "checksums": {k: v["sha256"] for k, v in bundle["manifest"]["sections"].items()}}


def list_snapshots(slug: str, storage=None) -> list[dict]:
    """Every registered snapshot for the contest, oldest first: id, timestamp, label, manifest counts."""
    storage = storage if storage is not None else default_storage(slug)
    entries = _read_index(storage)
    if entries:
        return entries
    # No index (a bundle dropped in by hand): rebuild the listing from the bundles themselves.
    out = []
    for name in storage.names():
        if name.endswith(".json") and name != "index.json":
            try:
                out.append(_index_entry(json.loads(storage.get(name))))
            except (ValueError, KeyError, TypeError):
                continue
    out.sort(key=lambda e: (e["created_at"], e["snapshot_id"]))
    return out


def load_bundle(slug: str, snapshot_id: str, storage=None) -> dict:
    """Fetch a bundle and verify it: format, contest, every section's row count and checksum. Any mismatch refuses."""
    if not _ID_RE.match(snapshot_id or ""):
        raise ContestError("SNAPSHOT_NOT_FOUND", f"no snapshot {snapshot_id!r}")
    storage = storage if storage is not None else default_storage(slug)
    raw = storage.get(f"{snapshot_id}.json")
    if raw is None:
        raise ContestError("SNAPSHOT_NOT_FOUND", f"no snapshot {snapshot_id!r}")
    try:
        bundle = json.loads(raw)
    except ValueError as e:
        raise ContestError("SNAPSHOT_CORRUPT", f"snapshot {snapshot_id} is not valid JSON") from e
    if not isinstance(bundle, dict) or bundle.get("format") != FORMAT or bundle.get("contest_slug") != slug:
        raise ContestError("SNAPSHOT_CORRUPT", f"snapshot {snapshot_id} is not a {slug} bundle in the expected format")
    sections, manifest = bundle.get("sections") or {}, (bundle.get("manifest") or {}).get("sections") or {}
    for name, _table, _scope in SECTIONS:
        rows, meta = sections.get(name), manifest.get(name)
        if rows is None and meta is None:
            if bundle.get("partial"):
                continue                                           # a partial bundle simply does not carry it
            raise ContestError("SNAPSHOT_CORRUPT", f"snapshot {snapshot_id} is missing section {name}")
        if rows is None or meta is None or len(rows) != meta.get("rows") or _checksum(rows) != meta.get("sha256"):
            raise ContestError("SNAPSHOT_CORRUPT", f"snapshot {snapshot_id} section {name} fails verification")
    return bundle


def register_bundle(slug: str, raw: bytes, storage=None) -> dict:
    """Import a bundle produced elsewhere (e.g. the reset lane's one-off snapshot) into the index, in its stored
    format, after the same verification a restore runs. Returns the manifest entry it registered."""
    storage = storage if storage is not None else default_storage(slug)
    try:
        bundle = json.loads(raw)
        snapshot_id = bundle["snapshot_id"]
    except (ValueError, KeyError, TypeError) as e:
        raise ContestError("SNAPSHOT_CORRUPT", "the imported file is not a snapshot bundle") from e
    storage.put(f"{snapshot_id}.json", raw)
    verified = load_bundle(slug, snapshot_id, storage)          # raises unless every checksum verifies
    _register(storage, verified)
    return _index_entry(verified)


# ------------------------------------------------------------------------------------------------------------ restore

def _counts(c, contest_id: int) -> dict[str, int]:
    return {name: int(c.execute(text(f"SELECT COUNT(*) FROM {table} WHERE {scope}"), {"c": contest_id}).scalar_one())
            for name, table, scope in SECTIONS}


def _reset_sequences(c) -> None:
    if c.dialect.name != "postgresql":
        return
    for table in _SERIAL_TABLES:
        c.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                       f"COALESCE((SELECT MAX(id) FROM {table}), 1))"))


def restore_snapshot(engine, contest_id: int, snapshot_id: str, now: datetime, actor: str = "", storage=None) -> dict:
    """Roll the contest back to a named snapshot. Takes a pre-restore snapshot of the current state first (the
    restore aborts if that fails), verifies the bundle, then replaces every section in ONE transaction.
    Returns exactly what was replaced: before/after counts per section, plus the pre-restore snapshot's id."""
    with engine.connect() as c:
        row = c.execute(text("SELECT slug FROM contest WHERE id = :c"), {"c": contest_id}).first()
    if row is None:
        raise ContestError("NO_CONTEST", f"contest {contest_id} does not exist")
    slug = row[0]
    storage = storage if storage is not None else default_storage(slug)
    bundle = load_bundle(slug, snapshot_id, storage)                       # verifies before anything is written
    if int(bundle.get("contest_id", contest_id)) != contest_id:
        raise ContestError("SNAPSHOT_WRONG_CONTEST", f"snapshot {snapshot_id} belongs to contest {bundle.get('contest_id')}")
    pre = take_snapshot(engine, contest_id, f"pre-restore of {snapshot_id}", now, actor, storage)
    sections = bundle["sections"]
    present = [name for name, _t, _s in SECTIONS if name in sections]
    with engine.begin() as c:
        before_all = _counts(c, contest_id)
        for name, table, scope in reversed(SECTIONS):
            if name == "contest" or name not in present:
                continue                                                   # the contest row is updated in place below
            c.execute(text(f"DELETE FROM {table} WHERE {scope}"), {"c": contest_id})
        live = sections["contest"][0] if sections.get("contest") else None
        if live is not None:
            c.execute(text("""UPDATE contest SET name = :n, sport = :sp, status = :st, starts_at = :sa, ends_at = :en,
                              rules_json = :r WHERE id = :c"""),
                      {"n": live["name"], "sp": live["sport"], "st": live["status"], "sa": live["starts_at"],
                       "en": live["ends_at"], "r": live["rules_json"], "c": contest_id})
        for name, table, _scope in SECTIONS:
            if name == "contest" or name not in present:
                continue
            for r in sections[name]:
                row = dict(r)
                if "contest_id" in row:
                    row["contest_id"] = contest_id                         # sections land in the live contest
                cols = ", ".join(row)
                c.execute(text(f"INSERT INTO {table} ({cols}) VALUES ({', '.join(':' + k for k in row)})"), row)
        _reset_sequences(c)
        after_all = _counts(c, contest_id)
    missing = [name for name, _t, _s in SECTIONS if name not in present]
    return {"snapshot_id": snapshot_id, "snapshot_created_at": bundle["created_at"],
            "pre_restore_snapshot_id": pre["snapshot_id"], "partial": bool(bundle.get("partial")),
            "not_restored": missing,
            "sections": {name: {"before": before_all[name], "after": after_all[name]} for name in present}}


# ------------------------------------------------------------------------------------------------------------ import

def import_reset_snapshot(raw: bytes, storage=None) -> dict:
    """Convert the reset lane's one-off Dec 14, 2026 snapshot (its own flat format: entries / invites / bets / legs /
    blackjack / ledger plus a contest summary, at CONTEST-RESET-SNAPSHOT-2026-12-14.json) into a bundle in this
    module's format and register it. The source captured no slate, quotes or rules_json, so the bundle is PARTIAL:
    restoring it replaces exactly the sections it carries and leaves the live games and rules untouched. The
    source's contest summary rides in the manifest for reconciliation. Returns the registered index entry."""
    try:
        src = json.loads(raw)
        contest = src["contest"]
        slug, cid = str(contest["slug"]), int(contest["id"])
        created = str(src["snapshot_at"])
    except (ValueError, KeyError, TypeError) as e:
        raise ContestError("SNAPSHOT_CORRUPT", "the imported file is not a reset-lane snapshot") from e
    sections = {
        "invites": [{**r, "contest_id": cid} for r in src.get("invites", [])],
        "entries": src.get("entries", []),
        "bets": src.get("bets", []),
        "legs": src.get("legs", []),
        "blackjack": src.get("blackjack", []),
        "ledger": src.get("ledger", []),
    }
    stamp = created.replace("-", "").replace(":", "").split(".")[0]
    bundle = {"format": FORMAT, "snapshot_id": f"snap-{stamp}-pre-reset", "contest_id": cid, "contest_slug": slug,
              "label": "pre-reset test state (imported from the reset lane's one-off snapshot)", "actor": "reset-lane",
              "created_at": created, "partial": True,
              "missing_sections": [name for name, _t, _s in SECTIONS if name not in sections],
              "manifest": {**_manifest(sections), "source_contest_summary": contest,
                           "source_games_count": src.get("games_count")},
              "sections": sections}
    storage = storage if storage is not None else default_storage(slug)
    storage.put(f"{bundle['snapshot_id']}.json", json.dumps(bundle, sort_keys=True).encode("utf-8"))
    verified = load_bundle(slug, bundle["snapshot_id"], storage)          # raises unless every carried checksum verifies
    _register(storage, verified)
    return _index_entry(verified)
