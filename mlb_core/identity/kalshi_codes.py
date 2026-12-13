"""Kalshi player-code derivation copied in behavior from ev/kalshi_props.py::kalshi_player_codes."""
from __future__ import annotations

import re

from mlb_core.identity.normalize import norm_name

_GENERATIONAL = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})


def kalshi_player_codes(player_norm: str, display: str | None = None) -> set[str]:
    """Every plausible Kalshi player code (lowercase, jersey excluded) for a sportsbook player:
    first initial + surname letters.
    Variants: the accent-folded name (player_norm), the name with non-ASCII letters DROPPED
    (Kalshi: Nygard -> 'nygrd'), and each with the generational suffix appended when the display
    name carries one. Hyphens/apostrophes vanish ('gilgeousalexander')."""
    out: set[str] = set()
    names = [(player_norm or "").split()]
    if display:
        raw = re.sub(r"\([A-Za-z]{2,4}\)\s*$", "", display).replace("'", "").replace("\u2019", "").replace(".", "")
        toks = [re.sub(r"[^A-Za-z]", "", t) for t in re.split(r"[\s-]+", raw) if t]
        names.append([t.lower() for t in toks if t])
    for toks in names:
        suffix = [t for t in toks if t in _GENERATIONAL]
        core = [t for t in toks if t not in _GENERATIONAL]
        if len(core) < 2:
            continue
        for k in (1, 2):
            if k < len(core):
                base = core[0][0] + "".join(core[k:])
                out.add(base)
                if suffix:
                    out.add(base + "".join(suffix))
    return {c for c in out if len(c) >= 2}


def derive_kalshi_codes(full_name: str) -> list[str]:
    """Sorted deterministic list of Kalshi player codes for a player's full display name."""
    return sorted(kalshi_player_codes(norm_name(full_name), full_name))
