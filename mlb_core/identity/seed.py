"""Deterministic CLI seeder building mlb_core/identity/data/identity.sqlite.

Usage:
    python -m mlb_core.identity.seed
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from mlb_core.identity.kalshi_codes import kalshi_player_codes
from mlb_core.identity.normalize import norm_name
from mlb_core.identity.store import (
    BEEZY_IDENTITY_NAMESPACE,
    DEFAULT_DATA_DIR,
    DEFAULT_DB_PATH,
    IdentityStore,
)

FIXED_CREATED_AT_UTC = "2026-12-13T00:00:00Z"

DEFAULT_NHL_PLAYERS_CSV = Path("/home/hatch/workspace/beezy/sog-book-channel/data/nhlroot/NHL/players_master.csv")
DEFAULT_NBA_PLAYERS_CSV = Path("/home/hatch/workspace/beezy/modeling-build1-cache/NBA/players_xwalk.csv")
DEFAULT_REGISTRY_PARQUET = Path("/home/hatch/workspace/beezy/player-registry/registry_v2.parquet")
DEFAULT_REGISTRY_PY = Path("/home/hatch/workspace/beezy/player-registry/registry.py")
DEFAULT_RERUN_COUNTS_JSON = Path(
    "/home/hatch/workspace/beezy/sog-book-channel/ops211-verification/counts_2026-12-12_rerun.json"
)


def _load_registry_aliases(registry_py: Path) -> dict[str, str]:
    spec = importlib.util.spec_from_file_location("_seed_player_registry_mod", registry_py)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {registry_py}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(getattr(mod, "ALIASES", {}))


def _load_rerun_aliases(counts_json: Path) -> list[tuple[str, str]]:
    data = json.loads(counts_json.read_text(encoding="utf-8"))
    raw_list = data.get("alias_resolutions") or data.get("join", {}).get("alias_resolutions") or []
    pairs: list[tuple[str, str]] = []
    for item in raw_list:
        if "->" not in str(item):
            continue
        left, right = str(item).split("->", 1)
        pairs.append((left.strip(), right.strip()))
    return pairs


def _clean_str(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, float) and pd.isna(val):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("none", "nan", "nat"):
        return None
    return s


def _register_player_keys(
    store: IdentityStore,
    cid: str,
    sport: str,
    league: str,
    league_id: str,
    full_name: str,
    provenance: str,
) -> None:
    store.register_source_key(
        league,
        sport,
        "player",
        league_id,
        cid,
        provenance=provenance,
        created_at_utc=FIXED_CREATED_AT_UTC,
        commit=False,
    )
    pnorm = norm_name(full_name)
    if pnorm:
        store.register_source_key(
            "beezy_master",
            sport,
            "player",
            pnorm,
            cid,
            provenance=provenance,
            created_at_utc=FIXED_CREATED_AT_UTC,
            commit=False,
        )
    for code in sorted(kalshi_player_codes(pnorm, full_name)):
        store.register_source_key(
            "kalshi",
            sport,
            "player",
            code,
            cid,
            provenance=provenance,
            created_at_utc=FIXED_CREATED_AT_UTC,
            commit=False,
        )


def build_identity_db(
    db_path: str | Path = DEFAULT_DB_PATH,
    *,
    data_dir: str | Path = DEFAULT_DATA_DIR,
    nhl_csv: Path = DEFAULT_NHL_PLAYERS_CSV,
    nba_csv: Path = DEFAULT_NBA_PLAYERS_CSV,
    registry_parquet: Path = DEFAULT_REGISTRY_PARQUET,
    registry_py: Path = DEFAULT_REGISTRY_PY,
    rerun_counts_json: Path = DEFAULT_RERUN_COUNTS_JSON,
) -> dict[str, Any]:
    """Build a fresh, deterministic identity SQLite DB from authoritative masters and YAML configs."""
    db_path = Path(db_path)
    data_dir = Path(data_dir)
    tmp_path = db_path.with_suffix(".sqlite.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    store = IdentityStore(tmp_path, data_dir=data_dir, load_yaml=True)
    skipped_aliases: list[dict[str, str]] = []
    try:
        # 1. Seed teams and team source keys from teams_<sport>.yaml in deterministic sorted order
        for teams_file in sorted(data_dir.glob("teams_*.yaml")):
            tdata = yaml.safe_load(teams_file.read_text(encoding="utf-8")) or {}
            sp = str(tdata.get("sport") or teams_file.stem.replace("teams_", "")).strip().lower()
            teams_sorted = sorted(tdata.get("teams") or [], key=lambda t: str(t["canonical_code"]))
            for entry in teams_sorted:
                code = str(entry["canonical_code"]).strip().upper()
                tid = store.upsert_team(
                    sp,
                    code,
                    str(entry.get("display_name") or code),
                    franchise_slug=code.lower(),
                    canonical_team_id=entry.get("canonical_team_id"),
                    commit=False,
                )
                aliases_sorted = sorted(
                    entry.get("aliases") or [],
                    key=lambda a: (str(a["source"]), str(a["code"]), str(a.get("valid_from") or "")),
                )
                for al in aliases_sorted:
                    store.register_source_key(
                        str(al["source"]),
                        sp,
                        "team",
                        str(al["code"]).strip().upper(),
                        tid,
                        valid_from=al.get("valid_from"),
                        valid_to=al.get("valid_to"),
                        provenance=teams_file.name,
                        created_at_utc=FIXED_CREATED_AT_UTC,
                        commit=False,
                    )

        # 2. Seed NHL players_master.csv
        nhl_df = pd.read_csv(nhl_csv)
        nhl_rows = sorted(
            nhl_df.to_dict("records"),
            key=lambda r: (str(r["player_id"]), str(r.get("full_name") or "")),
        )
        seen_league_ids: dict[str, set[str]] = defaultdict(set)
        for row in nhl_rows:
            lid = _clean_str(row.get("player_id"))
            full = _clean_str(row.get("full_name"))
            if not lid or not full:
                continue
            if isinstance(row.get("player_id"), float):
                lid = str(int(row["player_id"]))
            dob = _clean_str(row.get("birth_date"))
            raw_team = _clean_str(row.get("team"))
            tid = store.normalize_team_id_quiet("nhl", raw_team, source="nhl_api") if raw_team else None
            cid = store.mint_player(
                "nhl",
                "nhl_api",
                lid,
                full,
                birth_date=dob,
                team_id=tid,
                provenance="nhl_players_master",
                created_at_utc=FIXED_CREATED_AT_UTC,
                commit=False,
            )
            _register_player_keys(store, cid, "nhl", "nhl_api", lid, full, "nhl_players_master")
            seen_league_ids["nhl"].add(lid)

        # 3. Seed NBA players_xwalk.csv
        nba_df = pd.read_csv(nba_csv)
        nba_rows = sorted(
            nba_df.to_dict("records"),
            key=lambda r: (str(r["espn_id"]), str(r.get("full_name") or "")),
        )
        for row in nba_rows:
            lid = _clean_str(row.get("espn_id"))
            full = _clean_str(row.get("full_name"))
            if not lid or not full:
                continue
            if isinstance(row.get("espn_id"), float):
                lid = str(int(row["espn_id"]))
            raw_team = _clean_str(row.get("team"))
            tid = store.normalize_team_id_quiet("nba", raw_team, source="espn") if raw_team else None
            cid = store.mint_player(
                "nba",
                "espn",
                lid,
                full,
                birth_date=None,
                team_id=tid,
                provenance="nba_players_xwalk",
                created_at_utc=FIXED_CREATED_AT_UTC,
                commit=False,
            )
            _register_player_keys(store, cid, "nba", "espn", lid, full, "nba_players_xwalk")
            seen_league_ids["nba"].add(lid)

        # 4. Seed additional NHL/NBA players from registry_v2.parquet not already present
        reg_df = pd.read_parquet(registry_parquet)
        reg_sub = reg_df[reg_df["league"].isin(["NHL", "NBA"])].copy()
        reg_rows = sorted(
            reg_sub.to_dict("records"),
            key=lambda r: (str(r.get("league") or ""), str(r.get("source_id") or ""), str(r.get("canonical_name") or "")),
        )
        for row in reg_rows:
            sp = str(row["league"]).strip().lower()
            full = _clean_str(row.get("canonical_name"))
            if not full:
                continue
            sid = _clean_str(row.get("source_id"))
            dob = _clean_str(row.get("dob"))
            nkey = _clean_str(row.get("name_key")) or norm_name(full)
            if sid:
                lg = "nhl_api" if sp == "nhl" else "espn"
                lid = sid
            else:
                lg = "beezy_master"
                lid = str(uuid.uuid5(BEEZY_IDENTITY_NAMESPACE, f"{sp}|{nkey}|{dob or ''}"))

            if lid in seen_league_ids[sp]:
                continue

            raw_team = _clean_str(row.get("team"))
            src_hint = "nhl_api" if sp == "nhl" else "espn"
            tid = store.normalize_team_id_quiet(sp, raw_team, source=src_hint) if raw_team else None
            cid = store.mint_player(
                sp,
                lg,
                lid,
                full,
                birth_date=dob,
                team_id=tid,
                provenance="beezy_master",
                created_at_utc=FIXED_CREATED_AT_UTC,
                commit=False,
            )
            _register_player_keys(store, cid, sp, lg, lid, full, "beezy_master")
            seen_league_ids[sp].add(lid)

        # Build master norm lookup per sport for alias target resolution
        masters_by_sport_norm: dict[tuple[str, str], list[str]] = defaultdict(list)
        for cid, prec in sorted(store.players.items()):
            pnorm = norm_name(prec.canonical_name)
            if pnorm:
                masters_by_sport_norm[(prec.sport, pnorm)].append(cid)

        def _resolve_unique_master(target_norm: str, sport_filter: str | None = None) -> tuple[str | None, str | None, str]:
            sports = [sport_filter] if sport_filter else ["nhl", "nba"]
            hits: list[tuple[str, str]] = []
            for sp in sports:
                for cid in masters_by_sport_norm.get((sp, target_norm), ()):
                    hits.append((sp, cid))
            if not hits:
                return None, None, "target_not_in_masters"
            if len(hits) > 1:
                return None, None, f"target_ambiguous_count_{len(hits)}"
            return hits[0][0], hits[0][1], "ok"

        # 5a. ALIASES from player-registry/registry.py
        reg_aliases = _load_registry_aliases(registry_py)
        for raw_alias, raw_target in sorted(reg_aliases.items()):
            anorm = norm_name(raw_alias)
            tnorm = norm_name(raw_target)
            sp, cid, err = _resolve_unique_master(tnorm)
            if cid is None or sp is None:
                skipped_aliases.append(
                    {"source": "player-registry", "alias": raw_alias, "target": raw_target, "reason": err}
                )
                continue
            store.add_alias(
                sp,
                "player",
                anorm,
                "legal",
                cid,
                approved_by="player-registry v2 (2026-12-11)",
                commit=False,
            )

        # 5b. 24 alias pairs from counts_2026-12-12_rerun.json
        for raw_alias, raw_target in sorted(_load_rerun_aliases(rerun_counts_json)):
            anorm = norm_name(raw_alias)
            tnorm = norm_name(raw_target)
            sp, cid, err = _resolve_unique_master(tnorm, sport_filter="nhl")
            if cid is None or sp is None:
                skipped_aliases.append(
                    {"source": "ops211-rerun", "alias": raw_alias, "target": raw_target, "reason": err}
                )
                continue
            store.add_alias(
                sp,
                "player",
                anorm,
                "legal",
                cid,
                approved_by="OPS-211 Dec 12 rerun",
                commit=False,
            )

        # 5c. Diminutive pairs where BOTH full names exist uniquely in masters (skip otherwise)
        dim_checked = 0
        dim_added = 0
        for sp in ("nhl", "nba"):
            for (msp, pnorm), cids in sorted(masters_by_sport_norm.items()):
                if msp != sp or len(cids) != 1:
                    continue
                toks = pnorm.split()
                if len(toks) < 2:
                    continue
                first, rest = toks[0], " ".join(toks[1:])
                for alt_first in sorted(store.diminutives.get(first, ())):
                    dim_checked += 1
                    alt_full = f"{alt_first} {rest}"
                    alt_cids = masters_by_sport_norm.get((sp, alt_full), [])
                    if len(alt_cids) == 1:
                        store.add_alias(
                            sp,
                            "player",
                            alt_full,
                            "diminutive",
                            cids[0],
                            approved_by="diminutives.yaml dual-master",
                            commit=False,
                        )
                        dim_added += 1
        if dim_checked > dim_added:
            skipped_aliases.append(
                {
                    "source": "diminutives.yaml",
                    "alias": f"({dim_checked - dim_added} candidate pairs)",
                    "target": "*",
                    "reason": "counterpart_not_unique_in_masters",
                }
            )

        # 5d. Tier-3 manual source keys (manual_source_keys.yaml): human-approved
        # source-id -> canonical links that no authoritative master carries
        # (e.g. BettingPros player ids, NBA Stats person ids). The target is
        # named by canonical_id and cross-checked against the canonical row's
        # name; a missing or mismatched target is skipped and reported, never
        # minted. Mirrors the manual_aliases.yaml governance (evidence_ref +
        # approved_by are required fields of every entry).
        msk_path = data_dir / "manual_source_keys.yaml"
        if msk_path.exists():
            msk_data = yaml.safe_load(msk_path.read_text(encoding="utf-8")) or {}
            msk_entries = sorted(
                msk_data.get("entries") or [],
                key=lambda e: (
                    str(e.get("source") or ""),
                    str(e.get("sport") or ""),
                    str(e.get("source_key") or ""),
                ),
            )
            for entry in msk_entries:
                src = str(entry.get("source") or "").strip().lower()
                sp = str(entry.get("sport") or "").strip().lower()
                etype = str(entry.get("entity_type") or "player").strip().lower()
                skey = str(entry.get("source_key") or "").strip()
                cid = str(entry.get("canonical_id") or "").strip()
                cname = _clean_str(entry.get("canonical_name"))
                prec = store.players.get(cid)
                if (
                    prec is None
                    or prec.sport != sp
                    or (cname is not None and norm_name(prec.canonical_name) != norm_name(cname))
                ):
                    skipped_aliases.append(
                        {
                            "source": "manual_source_keys",
                            "alias": f"{src}:{skey}",
                            "target": cid,
                            "reason": "canonical_target_mismatch",
                        }
                    )
                    continue
                store.register_source_key(
                    src,
                    sp,
                    etype,
                    skey,
                    cid,
                    provenance="manual_source_keys.yaml",
                    created_at_utc=FIXED_CREATED_AT_UTC,
                    commit=False,
                )

        store.commit()
        counts = {
            "players_master": store.conn.execute("SELECT COUNT(*) FROM players_master").fetchone()[0],
            "player_team_history": store.conn.execute("SELECT COUNT(*) FROM player_team_history").fetchone()[0],
            "source_key_registry": store.conn.execute("SELECT COUNT(*) FROM source_key_registry").fetchone()[0],
            "alias_table": store.conn.execute("SELECT COUNT(*) FROM alias_table").fetchone()[0],
            "teams": store.conn.execute("SELECT COUNT(*) FROM teams").fetchone()[0],
            "unmapped_quarantine": store.conn.execute("SELECT COUNT(*) FROM unmapped_quarantine").fetchone()[0],
        }
    finally:
        store.close()

    os.replace(tmp_path, db_path)
    return {"db_path": str(db_path), "counts": counts, "skipped_aliases": skipped_aliases}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build mlb_core/identity/data/identity.sqlite")
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args(argv)

    summary = build_identity_db(db_path=args.db_path, data_dir=args.data_dir)
    print(f"Built identity database: {summary['db_path']}")
    print("Table counts:")
    for table, count in summary["counts"].items():
        print(f"  {table}: {count}")
    print(f"Skipped aliases ({len(summary['skipped_aliases'])} entries):")
    for item in summary["skipped_aliases"]:
        print(f"  [{item['source']}] {item['alias']!r} -> {item['target']!r}: {item['reason']}")


if __name__ == "__main__":
    main()
