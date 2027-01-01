"""Anchored player-prop pricing and PROT adjustment for S2 (OPS-226).

Authority:
    ~/workspace/beezy/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md
    Addenda (a)-(d) and Questions 5-6 (Dec 27, 2026).

Changes are additive and fail-closed: any missing, ambiguous, or out-of-guard
input returns a refusal reason (or None for routine store misses) so the leg
falls back to existing behavior.
"""

from __future__ import annotations

import json
import math
import os
import unicodedata
from pathlib import Path
from typing import Any

import prop_models
from consensus_tape import _parse_event_teams

# Provenance:
# starter / bench_20plus / bench_under12 are the values on record from the
# Dec 27/28 pricing work; bench_12_20 was measured Dec 29, 2026 on the
# decision-time class basis (T2 role/expected-minutes classes, ESPN PBP bank,
# 310 games Oct 20-Dec 1 2026, n=1473, 81 events, 0.0550); the served value
# per class is the larger of the recorded and the Dec 29 measured value
# (measured: starter 0.0124, bench_20plus 0.0161, bench_under12 0.0800), the
# conservative direction for a price uplift.
P_C_TABLE: dict[str, float] = {
    "starter": 0.0160,
    "bench_20plus": 0.0288,
    "bench_12_20": 0.0550,
    "bench_under12": 0.1543,
}

PROT_CEILING = 0.08
TAIL_BAND = (0.08, 0.92)
DISTANCE_CAPS: dict[str, float] = {"reb": 3.0, "ast": 3.0, "tpm": 2.0}
WITNESS_TOL = 0.04
DIVERGENCE_FLAG = 0.10

TEAM_CODE_ALIASES: dict[str, str] = {
    "GS": "GSW",
    "NY": "NYK",
    "SA": "SAS",
    "UTAH": "UTA",
    "WSH": "WAS",
    "NO": "NOP",
    "PHO": "PHX",
}

FAMILY_BY_MARKET: dict[str, str] = {
    "player_rebounds": "reb",
    "player_assists": "ast",
    "player_threes": "tpm",
}

_NAME_SUFFIXES = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})
_VALID_MINUTES_CLASSES = frozenset({"20plus", "12_20", "under12"})
_BISECT_LO = 0.05
_BISECT_HI = 20.0
_BISECT_ITERS = 80
_BISECT_TOL = 1e-9


def canon_team(code: str) -> str:
    """Canonicalize an NBA team code using TEAM_CODE_ALIASES."""
    upper = str(code).strip().upper()
    return TEAM_CODE_ALIASES.get(upper, upper)


def surname_of(full_name: str | None) -> str:
    """Return the lowercased DUCK-02 surname identity token.

    Takes the last whitespace token after dropping trailing suffix tokens
    {"jr", "sr", "ii", "iii", "iv", "v"} (case-insensitive, stripping trailing
    periods/commas). Diacritics are stripped first (NFKD ASCII fold, the same
    fold reb_row_builder.surname and prop_forward.normalize_surname apply to
    the DUCK-02 token), so the token is identical whether a source writes the
    name with diacritics ("Dončić") or plain ASCII ("Doncic"). Folding is a
    pure function applied to both sides of every comparison through this
    function, so previously-equal pairs stay equal; two distinct players whose
    names fold to the same token collide here and fail closed at the caller's
    unique-match check, never resolve to a guess.
    """
    if not full_name:
        return ""
    folded = (
        unicodedata.normalize("NFKD", str(full_name))
        .encode("ascii", "ignore")
        .decode()
    )
    toks = [t.rstrip(".,").casefold() for t in folded.split()]
    toks = [t for t in toks if t]
    while toks and toks[-1] in _NAME_SUFFIXES:
        toks.pop()
    return toks[-1] if toks else ""


def _parse_bb_event(bb_event: str) -> tuple[str, str, str] | None:
    """Return (date, canonical_away, canonical_home) from 'nba:YYYY-MM-DD-AAA-BBB'."""
    teams = _parse_event_teams(bb_event)
    if teams is None:
        return None
    sport, rest = bb_event.split(":", 1)
    if sport.lower() != "nba":
        return None
    parts = rest.split("-")
    date_str = f"{parts[0]}-{parts[1]}-{parts[2]}"
    away, home = teams
    return date_str, canon_team(away), canon_team(home)


class PropServingStore:
    """Cached reader over per-date prop serving artifacts serving_<YYYY-MM-DD>.json."""

    def __init__(self, directory: str | os.PathLike[str]):
        self.directory = Path(os.path.expanduser(os.fspath(directory)))
        # Cache keyed by (date, file mtime)
        self._cache: dict[tuple[str, float], dict[str, Any]] = {}

    def _load_date(self, date_str: str) -> dict[str, Any] | None:
        path = self.directory / f"serving_{date_str}.json"
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return None
        cache_key = (date_str, mtime)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return None
        if not isinstance(payload, dict):
            return None
        # Drop any older mtime entries for this date to keep cache bounded.
        for k in [k for k in self._cache if k[0] == date_str]:
            del self._cache[k]
        self._cache[cache_key] = payload
        return payload

    def row_for(self, bb_event: str, surname: str, family: str) -> dict[str, Any] | None:
        """Return the serving row metadata + model_row for (bb_event, surname, family), or None."""
        parsed = _parse_bb_event(bb_event)
        if parsed is None:
            return None
        date_str, away, home = parsed
        target_surname = surname_of(surname)
        if not target_surname:
            return None
        payload = self._load_date(date_str)
        if payload is None:
            return None
        rows = payload.get("rows")
        if not isinstance(rows, list):
            return None
        game = f"{away}@{home}"
        matches = [
            r for r in rows
            if isinstance(r, dict)
            and r.get("game") == game
            and surname_of(r.get("surname")) == target_surname
        ]
        if len(matches) != 1:
            return None
        row = matches[0]
        model_row = row.get(family)
        if model_row is None:
            return None
        return {
            "model_row": model_row,
            "starter": row.get("starter"),
            "exp_minutes": row.get("exp_minutes"),
            "minutes_class": row.get("minutes_class"),
            "injury_tags": row.get("injury_tags"),
            "injuries_status": payload.get("injuries_status"),
            "states_asof": payload.get("states_asof"),
        }

    def rows_for_event(self, bb_event: str) -> list[dict[str, Any]]:
        """Return all serving rows for `bb_event` across families, with artifact metadata."""
        parsed = _parse_bb_event(bb_event)
        if parsed is None:
            return []
        date_str, away, home = parsed
        payload = self._load_date(date_str)
        if payload is None:
            return []
        rows = payload.get("rows")
        if not isinstance(rows, list):
            return []
        game = f"{away}@{home}"
        injuries_status = payload.get("injuries_status")
        states_asof = payload.get("states_asof")
        out: list[dict[str, Any]] = []
        for r in rows:
            if not isinstance(r, dict) or r.get("game") != game:
                continue
            item = dict(r)
            item.setdefault("injuries_status", injuries_status)
            item.setdefault("states_asof", states_asof)
            out.append(item)
        return out


def model_fv_price(
    family: str,
    model_row: dict[str, Any],
    params: dict[str, Any],
    demanded_line: float,
) -> tuple[dict[str, Any] | None, str | None]:
    """Unanchored model FV price for a sanctioned prop family.

    Mirrors ``anchored_price``'s return-dict shape so callers treat both uniformly.
    """
    p = prop_models.tail(family, model_row, params, float(demanded_line), scale=1.0)
    if p is None or not math.isfinite(float(p)):
        return None, "tail_guard"
    p_f = float(p)
    if p_f <= TAIL_BAND[0] or p_f >= TAIL_BAND[1]:
        return None, "tail_guard"
    return {
        "p_cons_yes": p_f,
        "scale": 1.0,
        "anchor_line": None,
        "anchor_p_mkt": None,
        "anchor_p_model": None,
        "anchor_divergence": False,
        "witness_p": None,
    }, None


def anchored_price(
    family: str,
    model_row: dict[str, Any],
    params: dict[str, Any],
    p_mkt: float,
    main_line: float,
    demanded_line: float,
    witness_p: float | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Hard-anchor a sanctioned prop distribution to p_mkt at main_line and price demanded_line.

    Returns ``(result_dict, None)`` on success or ``(None, refusal_reason)`` on refusal.
    """
    if family not in DISTANCE_CAPS:
        return None, "unsupported_family"
    p_mkt_f = float(p_mkt)
    main_f = float(main_line)
    dem_f = float(demanded_line)
    if not (math.isfinite(p_mkt_f) and math.isfinite(main_f) and math.isfinite(dem_f)):
        return None, "anchor_unreachable"

    if abs(dem_f - main_f) > DISTANCE_CAPS[family] + 1e-12:
        return None, "strike_distance"

    p_model_main = float(prop_models.tail(family, model_row, params, main_f, scale=1.0))

    lo, hi = _BISECT_LO, _BISECT_HI
    p_lo = float(prop_models.tail(family, model_row, params, main_f, scale=lo))
    p_hi = float(prop_models.tail(family, model_row, params, main_f, scale=hi))
    if not (math.isfinite(p_lo) and math.isfinite(p_hi)) or p_lo > p_hi + 1e-12:
        return None, "anchor_unreachable"
    if p_mkt_f < p_lo - _BISECT_TOL or p_mkt_f > p_hi + _BISECT_TOL:
        return None, "anchor_unreachable"

    if abs(p_lo - p_mkt_f) <= _BISECT_TOL:
        s = lo
    elif abs(p_hi - p_mkt_f) <= _BISECT_TOL:
        s = hi
    else:
        s = 0.5 * (lo + hi)
        for _ in range(_BISECT_ITERS):
            s = 0.5 * (lo + hi)
            p_mid = float(prop_models.tail(family, model_row, params, main_f, scale=s))
            if abs(p_mid - p_mkt_f) <= _BISECT_TOL:
                break
            if p_mid < p_mkt_f:
                lo = s
            else:
                hi = s

    p_anchor = float(prop_models.tail(family, model_row, params, dem_f, scale=s))
    if p_anchor < TAIL_BAND[0] or p_anchor > TAIL_BAND[1]:
        return None, "tail_guard"

    witness_f: float | None = None
    if witness_p is not None:
        witness_f = float(witness_p)
        if not math.isfinite(witness_f) or abs(p_anchor - witness_f) > WITNESS_TOL:
            return None, "witness_disagreement"

    return {
        "p_cons_yes": p_anchor,
        "scale": float(s),
        "anchor_line": main_f,
        "anchor_p_mkt": p_mkt_f,
        "anchor_p_model": p_model_main,
        "anchor_divergence": bool(abs(p_model_main - p_mkt_f) > DIVERGENCE_FLAG),
        "witness_p": witness_f,
    }, None


def prot_adjust(
    plain_fair: float,
    serving_row: dict[str, Any] | None,
) -> tuple[float, float, str] | tuple[None, str]:
    """Apply the Q5 PROT fair uplift for an eligible player.

    Returns ``(p_prot, p_c, prot_class)`` on success or ``(None, refusal)`` on refusal.
    """
    if not isinstance(serving_row, dict):
        return None, "prot_class_missing"
    starter = serving_row.get("starter")
    minutes_class = serving_row.get("minutes_class")
    if not isinstance(starter, bool) or minutes_class not in _VALID_MINUTES_CLASSES:
        return None, "prot_class_missing"
    if "injury_tags" not in serving_row or serving_row.get("injury_tags") is None:
        return None, "prot_class_unknown"
    injury_tags = serving_row["injury_tags"]
    if len(injury_tags) > 0:
        return None, "prot_injury_tag"

    prot_class = "starter" if starter else f"bench_{minutes_class}"
    p_c = P_C_TABLE[prot_class]
    if p_c > PROT_CEILING:
        return None, "prot_ceiling"
    p_prot = min(float(plain_fair) * (1.0 + p_c), 1.0 - 1e-9)
    return float(p_prot), float(p_c), prot_class
