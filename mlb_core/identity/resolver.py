"""Master fail-closed player and team identity resolver (spec section 4A)."""
from __future__ import annotations

from collections.abc import Iterable

from mlb_core.identity.funnel import MissCounter
from mlb_core.identity.model import ResolutionResult
from mlb_core.identity.normalize import (
    collapse_spaced_initials,
    norm_name,
    split_team_tail,
    tier1_variant_keys,
)
from mlb_core.identity.store import DEFAULT_DB_PATH, IdentityStore, is_date_valid


def _first_compatible(a: str, b: str, diminutives: dict[str, set[str]]) -> bool:
    """Tier-2 deterministic first-name compatibility (no fuzzy/edit distance):
    1. exact equality
    2. diminutives.yaml in either direction
    3. one first name is a prefix of the other with min length 3
    4. shared prefix of at least 3 chars
    """
    if not a or not b:
        return False
    if a == b:
        return True
    if b in diminutives.get(a, ()) or a in diminutives.get(b, ()):
        return True
    if len(a) >= 3 and len(b) >= 3:
        if a.startswith(b) or b.startswith(a):
            return True
        if a[:3] == b[:3]:
            return True
    return False


class IdentityResolver:
    """Fail-closed deterministic resolver backed by an IdentityStore."""

    def __init__(self, store: IdentityStore, *, miss_counter: MissCounter | None = None) -> None:
        self.store = store
        self.miss_counter = miss_counter if miss_counter is not None else MissCounter()

    def _normalize_team_hint(
        self, source: str, sport: str, raw_team: str | None, game_date: str | None
    ) -> str | None:
        if raw_team is None:
            return None
        s = str(raw_team).strip()
        if not s:
            return None
        resolved = self.store.normalize_team_id_quiet(sport, s, source=source, game_date=game_date)
        return resolved if resolved is not None else f"__unknown__:{s.upper()}"

    def _filter_candidates(
        self,
        cands: list[str],
        resolved_team: str | None,
        scope_set: set[str] | None,
    ) -> tuple[list[str], bool]:
        """Filter candidate player IDs by team_id or scope_team_ids.
        Returns (filtered_sorted_unique_cands, saw_team_mismatch)."""
        uniq = sorted(set(cands))
        if not uniq:
            return [], False

        if resolved_team is not None:
            matched = [cid for cid in uniq if resolved_team in self.store.player_teams(cid)]
            if matched:
                return matched, False
            if any(self.store.player_teams(cid) for cid in uniq):
                return [], True
            return uniq, False

        if scope_set:
            narrowed = [cid for cid in uniq if self.store.player_teams(cid) & scope_set]
            if narrowed:
                return narrowed, False

        return uniq, False

    def _fail_player(
        self,
        *,
        source: str,
        sport: str,
        reason: str,
        raw_payload: dict,
        candidates: tuple[str, ...] = (),
    ) -> ResolutionResult:
        self.store.write_quarantine(
            source=source,
            sport=sport,
            entity_type="player",
            raw_payload=raw_payload,
            miss_bucket=reason,
        )
        self.miss_counter.increment(reason)
        return ResolutionResult(
            ok=False,
            canonical_id=None,
            reason=reason,
            tier="NONE",
            candidates=candidates,
        )

    def resolve_team(
        self,
        source: str,
        sport: str,
        raw_team: str,
        *,
        game_date: str | None = None,
    ) -> ResolutionResult:
        """Resolve a raw team code to a canonical_team_id, failing closed on unknown/invalid-date codes."""
        src = (source or "").strip().lower()
        sp = (sport or "").strip().lower()
        code = (raw_team or "").strip().upper()
        payload = {"raw_team": raw_team, "game_date": game_date}

        if not sp or not code:
            self.store.write_quarantine(
                source=src, sport=sp, entity_type="team", raw_payload=payload, miss_bucket="UNMAPPED_TEAM_CODE"
            )
            self.miss_counter.increment("UNMAPPED_TEAM_CODE")
            return ResolutionResult(ok=False, canonical_id=None, reason="UNMAPPED_TEAM_CODE", tier="NONE")

        # (1) source_key_registry (source, sport, 'team', code) with date validity
        reg_hits = sorted(
            {
                r.canonical_id
                for r in self.store.source_keys.get((src, sp, "team", code), ())
                if is_date_valid(r.valid_from, r.valid_to, game_date)
            }
        )
        if len(reg_hits) == 1:
            return ResolutionResult(ok=True, canonical_id=reg_hits[0], reason="OK", tier="REGISTRY_ID")
        if len(reg_hits) > 1:
            self.store.write_quarantine(
                source=src, sport=sp, entity_type="team", raw_payload=payload, miss_bucket="UNMAPPED_TEAM_CODE"
            )
            self.miss_counter.increment("UNMAPPED_TEAM_CODE")
            return ResolutionResult(
                ok=False,
                canonical_id=None,
                reason="UNMAPPED_TEAM_CODE",
                tier="NONE",
                candidates=tuple(reg_hits),
            )

        # (2) teams_<sport>.yaml entries (any source, date-bounded)
        yaml_hits = sorted(
            {
                e.canonical_team_id
                for e in self.store._team_yaml_aliases.get((sp, code), ())
                if is_date_valid(e.valid_from, e.valid_to, game_date)
            }
        )
        if len(yaml_hits) == 1:
            return ResolutionResult(ok=True, canonical_id=yaml_hits[0], reason="OK", tier="TEAM_CODE")

        # (3) canonical code for the sport
        trec = self.store._team_by_canon_code.get((sp, code))
        if trec is not None:
            return ResolutionResult(ok=True, canonical_id=trec.canonical_team_id, reason="OK", tier="TEAM_CODE")

        # (4) miss -> quarantine + MissCounter
        self.store.write_quarantine(
            source=src, sport=sp, entity_type="team", raw_payload=payload, miss_bucket="UNMAPPED_TEAM_CODE"
        )
        self.miss_counter.increment("UNMAPPED_TEAM_CODE")
        return ResolutionResult(ok=False, canonical_id=None, reason="UNMAPPED_TEAM_CODE", tier="NONE")

    def resolve_player(
        self,
        source: str,
        sport: str,
        *,
        source_player_id: str | None = None,
        raw_name: str | None = None,
        team_id: str | None = None,
        game_date: str | None = None,
        scope_team_ids: Iterable[str] | None = None,
    ) -> ResolutionResult:
        """Resolve a player strictly by tiered deterministic lookups; fail closed on 0 or >= 2 candidates."""
        src = (source or "").strip().lower()
        sp = (sport or "").strip().lower()
        clean_name, tail_team = split_team_tail(raw_name or "")
        effective_raw_team = team_id if team_id is not None else tail_team
        resolved_team = self._normalize_team_hint(src, sp, effective_raw_team, game_date)

        scope_set: set[str] | None = None
        if scope_team_ids is not None:
            resolved_scope = set()
            for t in scope_team_ids:
                rt = self._normalize_team_hint(src, sp, t, game_date)
                if rt is not None:
                    resolved_scope.add(rt)
            if resolved_scope:
                scope_set = resolved_scope

        payload = {
            "source_player_id": source_player_id,
            "raw_name": raw_name,
            "team_id": team_id,
            "game_date": game_date,
            "scope_team_ids": list(scope_team_ids) if scope_team_ids is not None else None,
        }
        saw_team_mismatch = False

        # (1) Exact source_key_registry hit on (source, sport, source_player_id) within validity
        if source_player_id is not None and str(source_player_id).strip() != "":
            spid = str(source_player_id).strip()
            id_hits = sorted(
                {
                    r.canonical_id
                    for r in self.store.source_keys.get((src, sp, "player", spid), ())
                    if is_date_valid(r.valid_from, r.valid_to, game_date)
                }
            )
            if len(id_hits) == 1 and src != "kalshi":
                return ResolutionResult(ok=True, canonical_id=id_hits[0], reason="OK", tier="REGISTRY_ID")
            if id_hits:
                filtered, mismatch = self._filter_candidates(id_hits, resolved_team, scope_set)
                if len(filtered) == 1:
                    return ResolutionResult(ok=True, canonical_id=filtered[0], reason="OK", tier="REGISTRY_ID")
                if len(filtered) >= 2:
                    return self._fail_player(
                        source=src,
                        sport=sp,
                        reason="AMBIGUOUS_PLAYER_MULTI_MATCH",
                        raw_payload=payload,
                        candidates=tuple(filtered),
                    )
                if mismatch:
                    saw_team_mismatch = True

        norm = norm_name(clean_name)
        if norm:
            # (2a) Exact registry hit on (beezy_master, sport, norm_name(raw_name))
            master_hits = sorted(
                {
                    r.canonical_id
                    for r in self.store.source_keys.get(("beezy_master", sp, "player", norm), ())
                    if is_date_valid(r.valid_from, r.valid_to, game_date)
                }
            )
            if master_hits:
                filtered, mismatch = self._filter_candidates(master_hits, resolved_team, scope_set)
                if len(filtered) == 1:
                    return ResolutionResult(ok=True, canonical_id=filtered[0], reason="OK", tier="REGISTRY_ID")
                if len(filtered) >= 2:
                    return self._fail_player(
                        source=src,
                        sport=sp,
                        reason="AMBIGUOUS_PLAYER_MULTI_MATCH",
                        raw_payload=payload,
                        candidates=tuple(filtered),
                    )
                if mismatch:
                    saw_team_mismatch = True

            # (2b) Lossless Tier-1 variant keys (e.g., spaced-initial collapsed)
            var_hits_set: set[str] = set()
            for vk in tier1_variant_keys(clean_name):
                for r in self.store.source_keys.get(("beezy_master", sp, "player", vk), ()):
                    if is_date_valid(r.valid_from, r.valid_to, game_date):
                        var_hits_set.add(r.canonical_id)
                var_hits_set.update(self.store._tier1_variants.get((sp, vk), ()))
            var_hits_set.update(self.store._tier1_variants.get((sp, norm), ()))
            if var_hits_set:
                filtered, mismatch = self._filter_candidates(sorted(var_hits_set), resolved_team, scope_set)
                if len(filtered) == 1:
                    return ResolutionResult(ok=True, canonical_id=filtered[0], reason="OK", tier="SCOPED_ALIAS")
                if len(filtered) >= 2:
                    return self._fail_player(
                        source=src,
                        sport=sp,
                        reason="AMBIGUOUS_PLAYER_MULTI_MATCH",
                        raw_payload=payload,
                        candidates=tuple(filtered),
                    )
                if mismatch:
                    saw_team_mismatch = True

            # (3) Full-name alias_table hit (plus manual_aliases.yaml)
            alias_keys = [norm]
            collapsed = collapse_spaced_initials(norm)
            if collapsed and collapsed != norm:
                alias_keys.append(collapsed)

            alias_hits_set: set[str] = set()
            for ak in alias_keys:
                for rec in self.store.aliases.get((sp, "player", ak), ()):
                    if not is_date_valid(rec.valid_from, rec.valid_to, game_date):
                        continue
                    if rec.team_scope_id_nullable is not None:
                        if resolved_team is not None and rec.team_scope_id_nullable != resolved_team:
                            continue
                        if resolved_team is None and scope_set and rec.team_scope_id_nullable not in scope_set:
                            continue
                        if resolved_team is None and not scope_set:
                            continue
                    alias_hits_set.add(rec.canonical_id)
                for m_item in self.store.manual_aliases.get((sp, ak), ()):
                    alias_hits_set.add(str(m_item["canonical_id"]))

            if alias_hits_set:
                filtered, mismatch = self._filter_candidates(sorted(alias_hits_set), resolved_team, scope_set)
                if len(filtered) == 1:
                    return ResolutionResult(ok=True, canonical_id=filtered[0], reason="OK", tier="SCOPED_ALIAS")
                if len(filtered) >= 2:
                    return self._fail_player(
                        source=src,
                        sport=sp,
                        reason="AMBIGUOUS_PLAYER_MULTI_MATCH",
                        raw_payload=payload,
                        candidates=tuple(filtered),
                    )
                if mismatch:
                    saw_team_mismatch = True

            # (4) Tier-2 scoped diminutive: surname exact + first-name compatible
            toks = norm.split()
            if len(toks) >= 2:
                q_first, q_last = toks[0], toks[-1]
                compat_cids: list[str] = []
                for cid in self.store.players_by_surname(sp, q_last):
                    p_first, _ = self.store.player_first_last(cid)
                    if _first_compatible(q_first, p_first, self.store.diminutives):
                        compat_cids.append(cid)
                if compat_cids:
                    filtered, mismatch = self._filter_candidates(compat_cids, resolved_team, scope_set)
                    if len(filtered) == 1:
                        return ResolutionResult(ok=True, canonical_id=filtered[0], reason="OK", tier="SCOPED_ALIAS")
                    if len(filtered) >= 2:
                        return self._fail_player(
                            source=src,
                            sport=sp,
                            reason="AMBIGUOUS_PLAYER_MULTI_MATCH",
                            raw_payload=payload,
                            candidates=tuple(filtered),
                        )
                    if mismatch:
                        saw_team_mismatch = True

        # (5) Miss -> TEAM_MISMATCH or UNMAPPED_PLAYER_NO_CANDIDATE
        reason = "TEAM_MISMATCH" if saw_team_mismatch else "UNMAPPED_PLAYER_NO_CANDIDATE"
        return self._fail_player(source=src, sport=sp, reason=reason, raw_payload=payload, candidates=())


_DEFAULT_RESOLVER: IdentityResolver | None = None


def get_default_resolver() -> IdentityResolver:
    """Lazily instantiate the module-level IdentityResolver from data/identity.sqlite."""
    global _DEFAULT_RESOLVER
    if _DEFAULT_RESOLVER is None:
        if not DEFAULT_DB_PATH.exists():
            raise FileNotFoundError(
                f"Identity database not found at {DEFAULT_DB_PATH}. Run `python -m mlb_core.identity.seed` first."
            )
        _DEFAULT_RESOLVER = IdentityResolver(IdentityStore(DEFAULT_DB_PATH))
    return _DEFAULT_RESOLVER


def reset_default_resolver() -> None:
    """Close and clear the cached default resolver (for tests or after re-seeding)."""
    global _DEFAULT_RESOLVER
    if _DEFAULT_RESOLVER is not None:
        _DEFAULT_RESOLVER.store.close()
        _DEFAULT_RESOLVER = None


def resolve_player(
    source: str,
    sport: str,
    *,
    source_player_id: str | None = None,
    raw_name: str | None = None,
    team_id: str | None = None,
    game_date: str | None = None,
    scope_team_ids: Iterable[str] | None = None,
) -> ResolutionResult:
    """Resolve a player using the lazily loaded default IdentityStore."""
    return get_default_resolver().resolve_player(
        source,
        sport,
        source_player_id=source_player_id,
        raw_name=raw_name,
        team_id=team_id,
        game_date=game_date,
        scope_team_ids=scope_team_ids,
    )


def resolve_team(
    source: str,
    sport: str,
    raw_team: str,
    *,
    game_date: str | None = None,
) -> ResolutionResult:
    """Resolve a team code using the lazily loaded default IdentityStore."""
    return get_default_resolver().resolve_team(source, sport, raw_team, game_date=game_date)
