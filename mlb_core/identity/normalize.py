"""Deterministic name normalization and Tier-1 lossless variant key generators.

norm_name() is behavior-identical to mlb_core/data/player_names.py::norm_name.
No fuzzy matching or edit-distance logic exists anywhere in this module.
"""
from __future__ import annotations

import re
import unicodedata

_SUFFIX_TOKENS = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})
_TEAM_TAIL = re.compile(r"\s*\(([A-Za-z]{2,4})\)\s*$")


def norm_name(name: str) -> str:
    """'Ja'Marr Chase Jr.' -> 'jamarr chase'. Accent-fold, punctuation out, generational suffix out."""
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'`]", "", s)
    s = re.sub(r"[-_]", " ", s)
    toks = [t for t in re.sub(r"[^a-z0-9 ]", " ", s).split() if t not in _SUFFIX_TOKENS]
    return " ".join(toks)


def norm_name_with_suffix(name: str) -> str:
    """Like norm_name(), preserving generational suffixes (jr, sr, ii, iii, iv, v)."""
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'`]", "", s)
    s = re.sub(r"[-_]", " ", s)
    toks = re.sub(r"[^a-z0-9 ]", " ", s).split()
    return " ".join(toks)


def strip_suffix_tokens(norm: str) -> str:
    """Remove generational suffix tokens from an already-tokenized/normalized string."""
    return " ".join(t for t in (norm or "").split() if t not in _SUFFIX_TOKENS)


def collapse_spaced_initials(norm: str) -> str:
    """Collapse consecutive single-letter tokens: 'r j hampton' -> 'rj hampton'."""
    toks = (norm or "").split()
    out: list[str] = []
    run = ""
    for t in toks:
        if len(t) == 1 and t.isalpha():
            run += t
            continue
        if run:
            out.append(run)
            run = ""
        out.append(t)
    if run:
        out.append(run)
    return " ".join(out)


def merge_single_letter_tokens(norm: str) -> str:
    """Merge each single-letter token into the FOLLOWING token: 'ryan o reilly' -> 'ryan oreilly'.

    The inverse apostrophe dialect: sources that space an apostrophe
    ('O Reilly', 'D Astous') vs sources that drop it ('Oreilly', 'Dastous')
    must converge on one key. A trailing single-letter token is left as is.
    This is a lossless Tier-1 form: it is only ever used as an additional
    lookup key, and the resolver fails closed if the merged form collides
    across distinct canonical ids."""
    toks = (norm or "").split()
    out: list[str] = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if len(t) == 1 and t.isalpha() and i + 1 < len(toks):
            out.append(t + toks[i + 1])
            i += 2
            continue
        out.append(t)
        i += 1
    return " ".join(out)


def split_team_tail(raw: str) -> tuple[str, str | None]:
    """'Alex Ovechkin (WSH)' -> ('Alex Ovechkin', 'WSH'); no suffix -> (raw, None)."""
    raw = (raw or "").strip()
    m = _TEAM_TAIL.search(raw)
    return (raw[: m.start()].strip(), m.group(1).upper()) if m else (raw, None)


def norm_surname(name: str) -> str:
    """Normalized surname (last token of norm_name)."""
    toks = norm_name(name).split()
    return toks[-1] if toks else ""


def norm_first_last(name: str) -> tuple[str, str]:
    """Return (first_token, last_token) from norm_name(); ('', '') if < 2 tokens."""
    toks = norm_name(name).split()
    if len(toks) < 2:
        return ("", "")
    return toks[0], toks[-1]


def tier1_variant_keys(raw_name: str) -> list[str]:
    """Deterministic Tier-1 lossless variant keys distinct from norm_name(raw_name).

    Includes:
    - spaced-initial-collapsed form ('r j hampton' -> 'rj hampton')
    - suffix-stripped form when raw_name had a trailing team tail or apostrophe/dot spacing
    """
    cleaned, _ = split_team_tail(raw_name)
    base = norm_name(cleaned)
    if not base:
        return []
    seen = {base}
    variants: list[str] = []

    collapsed = collapse_spaced_initials(base)
    if collapsed and collapsed not in seen:
        seen.add(collapsed)
        variants.append(collapsed)

    # Apostrophe/dot-to-space variant then initial collapse (e.g., "P.J. Tucker" -> "p j tucker" -> "pj tucker")
    spaced = unicodedata.normalize("NFKD", cleaned or "").encode("ascii", "ignore").decode().lower()
    spaced = re.sub(r"[.'`\-_]", " ", spaced)
    spaced_toks = [t for t in re.sub(r"[^a-z0-9 ]", " ", spaced).split() if t not in _SUFFIX_TOKENS]
    spaced_norm = " ".join(spaced_toks)
    if spaced_norm and spaced_norm not in seen:
        seen.add(spaced_norm)
        variants.append(spaced_norm)
    spaced_collapsed = collapse_spaced_initials(spaced_norm)
    if spaced_collapsed and spaced_collapsed not in seen:
        seen.add(spaced_collapsed)
        variants.append(spaced_collapsed)

    # Single-letter-token merged forms ('ryan o reilly' -> 'ryan oreilly'),
    # for both the base norm and the apostrophe-spaced norm.
    for form in (base, spaced_norm):
        merged = merge_single_letter_tokens(form)
        if merged and merged not in seen:
            seen.add(merged)
            variants.append(merged)

    return variants
