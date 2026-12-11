"""BettingPros library v1 — manifest-driven reader.

Loads daily BettingPros parquet series from the GCS bucket
``concrete-crow-445205-m4-mlb-data`` (prefixes ``Odds/bettingpros_{sport}/``
for props, ``Odds/bettingpros_{sport}_games/`` for game markets), governed by
``manifest.json`` in this directory, which classifies every series as CORE,
FIX, or EXCLUDED per the Nov 27, 2026 library profile
(``~/workspace/beezy/bettingpros-library-profile-2026-11-27.md``).

Usage::

    from reader import list_series, load
    list_series()                      # every series entry in the manifest
    list_series(status="CORE")         # filtered
    df = load("nba/props/points", "2026-11-01", "2026-11-26")
    df = load("nhl/games/puck-line")   # full span, folders already unified

PLAYER IDENTITY — READ THIS BEFORE JOINING ANYTHING:
    The ``team`` column in the source files is the player's *current* team,
    not his team on the game date (Kevin Durant's rows for a Nov 2021 Nets
    game carry team=HOU). This reader never joins on ``team``, and neither
    should you: drop it from any point-in-time feature. Player identity is
    keyed on ``player_id``, which is stable across eras (Connor McDavid is
    16664 in both Jan 2023 and Nov 2026). The ``player`` name string is
    display-only — it carries suffixes (e.g. "Patrick Mahomes II") and is
    not a join key either.

Repairs applied at read time (from the profile's Fix list):
    (a) NHL puck line is one market (market_id 195) split across two
        folders: ``spread/`` through 2026-11-18 and ``puck-line/`` from
        2026-11-19. The manifest lists both as sources of the single
        series ``nhl/games/puck-line``; load() unions them at the seam
        and relabels the ``market`` column to "puck-line".
    (b) Feed-glitch odds: rows with ``odds`` below -100,000 are dropped
        (13 known rows at -10,000,000 / -200,000 in NCAAB moneyline
        2026-11-03; genuine extremes such as -50,000 are kept).
    (c) NHL blocked shots: files exist from 2022-10-01 but content is
        mostly zero-row markers before 2026. load() returns no pre-2026
        rows for ``nhl/props/blocked-shots`` (manifest read restriction).
    (d) EXCLUDED series (always-empty markets, coin toss, draft-special
        placeholders, futures prefixes) raise ExcludedSeriesError.

Credentials: standard Google ADC — set GOOGLE_APPLICATION_CREDENTIALS or
run where a default service account exists. Nothing here writes to the
bucket; exclusion is by manifest, source data is never modified.

Requires: pandas, pyarrow, google-cloud-storage.
"""

from __future__ import annotations

import io
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd
from google.cloud import storage

__all__ = ["list_series", "load", "ExcludedSeriesError", "UnknownSeriesError"]

_HERE = Path(__file__).resolve().parent
_MANIFEST_PATH = _HERE / "manifest.json"
_PROJECT = "concrete-crow-445205-m4"
_GLITCH_ODDS_FLOOR = -100_000  # drop rows with odds below this (feed glitches)
_DATE_FILE_RE = re.compile(r"/(\d{4}-\d{2}-\d{2})\.parquet$")


class ExcludedSeriesError(ValueError):
    """Raised when load() is asked for a series the manifest excludes."""


class UnknownSeriesError(KeyError):
    """Raised when load() is asked for a series id not in the manifest."""


def _manifest() -> dict:
    with open(_MANIFEST_PATH) as f:
        return json.load(f)


def _entries() -> dict:
    return {s["id"]: s for s in _manifest()["series"]}


def list_series(status: str | None = None, sport: str | None = None) -> list[dict]:
    """Return manifest entries (dicts) for the library's series.

    ``status`` filters to one of "CORE", "FIX", "EXCLUDED"; ``sport``
    filters case-insensitively (e.g. "NBA"). With no filters, returns
    every series in the manifest, EXCLUDED ones included — exclusion is
    enforced by load(), not by hiding the entry.
    """
    out = []
    for s in _manifest()["series"]:
        if status is not None and s["status"] != status:
            continue
        if sport is not None and s["sport"].lower() != sport.lower():
            continue
        out.append(dict(s))
    return out


def _norm_date(d) -> str | None:
    if d is None:
        return None
    if isinstance(d, date):
        return d.isoformat()
    return str(d)[:10]


def _read_source(bucket, source: dict, start: str, end: str) -> pd.DataFrame:
    """Read one (prefix, folder) source's daily parquets within [start, end],
    further clamped by the source's own from/to bounds if present."""
    lo = max(start, source.get("from") or start)
    hi = min(end, source.get("to") or end)
    if lo > hi:
        return pd.DataFrame()
    prefix = f"{source['prefix']}/{source['folder']}/"
    frames = []
    for blob in bucket.list_blobs(prefix=prefix):
        m = _DATE_FILE_RE.search(blob.name)
        if not m or not (lo <= m.group(1) <= hi):
            continue
        frames.append(pd.read_parquet(io.BytesIO(blob.download_as_bytes())))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def load(series: str, start=None, end=None) -> pd.DataFrame:
    """Load one series as a DataFrame of daily-panel rows.

    ``series`` is a manifest id such as "nba/props/points",
    "nhl/games/puck-line" or "nhl/props/blocked-shots". ``start``/``end``
    are "YYYY-MM-DD" strings or dates; defaults are the series' full
    manifest span. Repairs (a)-(c) from the module docstring are applied.
    Raises UnknownSeriesError for an id not in the manifest and
    ExcludedSeriesError for an EXCLUDED series.
    """
    entries = _entries()
    if series not in entries:
        raise UnknownSeriesError(
            f"{series!r} is not in the library v1 manifest; "
            f"see list_series() for valid ids"
        )
    entry = entries[series]
    if entry["status"] == "EXCLUDED":
        raise ExcludedSeriesError(
            f"{series!r} is EXCLUDED from library v1: {entry.get('reason', '')}"
        )

    start = _norm_date(start) or entry["date_start"]
    end = _norm_date(end) or entry["date_end"]
    # Read-time restriction (repair (c)): e.g. blocked shots serves no
    # pre-2026 rows even when the caller asks for the full span.
    restriction = entry.get("read_restriction") or {}
    if restriction.get("earliest_date"):
        start = max(start, restriction["earliest_date"])

    bucket = storage.Client(project=_PROJECT).bucket(_manifest()["bucket"])
    frames = [
        _read_source(bucket, src, start, end) for src in entry["sources"]
    ]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)

    # Repair (a) completion: the puck line's legacy folder labels its rows
    # 'spread'; relabel to the one market name and drop any seam duplicates.
    if entry.get("relabel_market_to") and "market" in df.columns:
        df = df.drop_duplicates().reset_index(drop=True)
        df["market"] = entry["relabel_market_to"]

    # Repair (b): feed-glitch odds filter, applied to every series.
    if "odds" in df.columns:
        df = df[~(df["odds"] < _GLITCH_ODDS_FLOOR)]

    # Repair (c) enforcement on the frame itself (belt and braces with the
    # file-selection clamp above, in case a file's internal dates stray).
    if restriction.get("earliest_date") and "date" in df.columns:
        df = df[df["date"].astype(str).str[:10] >= restriction["earliest_date"]]

    if "date" in df.columns:
        df = df.sort_values("date").reset_index(drop=True)
    return df
