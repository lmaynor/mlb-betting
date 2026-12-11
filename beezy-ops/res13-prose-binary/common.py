"""Common utilities and constants for RES-13 grading harness.
"""

from __future__ import annotations

import math
import unicodedata
from typing import Any, Optional


KEYWORDS: list[str] = [
    "questionable",
    "doubtful",
    "probable",
    "will play",
    "will not play",
    "ruled out",
    "out for",
    "sidelined",
    "available",
    "expected to",
    "set to",
    "likely to",
    "game-time",
    "game time",
    "sit",
    "rest",
    "return",
    "cleared",
    "inactive",
    "uncertain",
    "miss",
]

_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}


def norm_name(s: Optional[str]) -> str:
    """Normalize a player name per SPEC.md:

    lowercase, strip accents (NFKD->ascii), remove '.' and \"'\",
    hyphens->space, drop suffix tokens (jr, sr, ii, iii, iv), collapse whitespace.
    """
    if not s or not isinstance(s, str):
        return ""
    # Strip accents NFKD -> ascii
    text = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("utf-8")
    text = text.lower()
    # Remove . and '
    text = text.replace(".", "").replace("'", "")
    # Hyphens -> space
    text = text.replace("-", " ")
    # Drop suffix tokens
    tokens = [t for t in text.split() if t not in _SUFFIXES]
    return " ".join(tokens)


def is_availability_relevant(headline: Optional[str], body: Optional[str]) -> bool:
    """Check if headline or body contains any availability keyword substring."""
    text = f"{headline or ''} {body or ''}".lower()
    return any(k in text for k in KEYWORDS)


def minutes_to_float(x: Any) -> float:
    """Parse box-score minutes to float minutes:

    Strings like '13:06' -> mm + ss/60.
    Numbers -> float.
    NaN / None / empty / DNP -> 0.0.
    """
    if x is None:
        return 0.0
    if isinstance(x, (int, float)):
        if math.isnan(x):
            return 0.0
        return float(x)
    s = str(x).strip()
    if not s or s.lower() == "nan":
        return 0.0
    if ":" in s:
        parts = s.split(":")
        try:
            mm = float(parts[0])
            ss = float(parts[1]) if len(parts) > 1 else 0.0
            return mm + ss / 60.0
        except (ValueError, TypeError):
            return 0.0
    try:
        val = float(s)
        return 0.0 if math.isnan(val) else val
    except (ValueError, TypeError):
        return 0.0
