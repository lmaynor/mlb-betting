#!/usr/bin/env python3
"""Per-cycle witness-panel log for the props taker desk (OPS-100,
Dec 7, 2026).

Why this exists: the OPS-98 diagnosis of the Dec 7 slate's fresh
FIRE_NO_WITNESS rows localized the later bursts to the desk's
in-process panel view missing pairs the tape contained, but the
exact divergence could not be isolated after the fact — the desk
restarted, its tape-cursor state died with it, and the cycle log
recorded no panel composition. This module is the instrument that
catches the next instance while the process is alive: one bounded
JSON record per desk cycle, appended to panel_composition.jsonl in
the desk dir (so it survives desk restarts), naming

  - what the panel held: per game and player, the surviving pairs'
    books, lines, pair counts, and pair ages (from the loader's
    meta['panel_composition'], computed where the pair timestamps
    live);
  - the loader's own counters: rows used/stale-dropped, pairs
    evaluated and rejected (bad/stale), per-game rows and pair
    rejection shares;
  - the tape cursor's state: file size vs consumed end offset (the
    byte lag), cached live rows, seeded rows and the roll archives
    they came from, and the cursor's cumulative counters;
  - the cycle's decision counts, so a witness_none burst can be
    lined up against the panel record for the same cycle.

Logging only: nothing here feeds evaluation, sizing, verification,
or the order path, and the desk wraps the call so a logging failure
can never break a cycle. The file is size-bounded: at MAX_BYTES it
rolls to a single .1 backup (same one-generation discipline as the
tape's own rolls).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

DESK_DIR = Path(__file__).resolve().parent
PANEL_LOG_PATH = DESK_DIR / "panel_composition.jsonl"
MAX_BYTES = 32 * 1024 * 1024


def _composition_from_panel(panel: dict) -> dict:
    """Books/lines-only composition derived from the panel itself,
    for callers whose meta carries no panel_composition (pair ages
    exist only inside the loader)."""
    out: dict[str, dict[str, dict]] = {}
    for (game, player), entry in (panel or {}).items():
        books = sorted(entry.get("books") or {})
        lines = sorted(entry.get("by_line") or {})
        out.setdefault(game, {})[player] = {
            "books": books, "n_books": len(books), "lines": lines,
            "n_pairs": sum(len(b) for b in (entry.get("by_line") or {}).values()),
            "freshest_pair_age_s": None, "stalest_pair_age_s": None}
    return out


def build_record(panel_meta: dict, panel: dict, counts: dict,
                 cursor: dict | None, now: float | None = None) -> dict:
    """One cycle's panel record. Pure: no I/O, no mutation of its
    inputs beyond reading them."""
    meta = panel_meta or {}
    composition = meta.get("panel_composition")
    if composition is None:
        composition = _composition_from_panel(panel)
    return {
        "ts": datetime.fromtimestamp(
            now, timezone.utc).isoformat() if now is not None else
            datetime.now(timezone.utc).isoformat(),
        "source": meta.get("source"),
        "rows_used": meta.get("rows_used"),
        "rows_stale_dropped": meta.get("rows_stale_dropped"),
        "rows_resolved": meta.get("rows_resolved"),
        "rows_rekeyed": meta.get("rows_rekeyed"),
        "rows_conflict_excluded": meta.get("rows_conflict_excluded"),
        "total_pairs_evaluated": meta.get("total_pairs_evaluated"),
        "rejected_bad_pairs": meta.get("rejected_bad_pairs"),
        "rejected_stale_pairs": meta.get("rejected_stale_pairs"),
        "per_game_rows_used": meta.get("per_game_rows_used"),
        "pair_rejection_by_game": meta.get("pair_rejection_by_game"),
        "dark_games": meta.get("dark_games"),
        "composition": composition,
        "cursor": cursor,
        "counts": dict(counts or {}),
    }


def log_panel_cycle(panel_meta: dict, panel: dict, counts: dict,
                    cursor: dict | None, path: Path = PANEL_LOG_PATH,
                    now: float | None = None,
                    max_bytes: int = MAX_BYTES) -> dict:
    """Append one cycle record to the panel log, rolling the file
    to a single .1 backup first when it would exceed max_bytes.
    Returns the record written."""
    record = build_record(panel_meta, panel, counts, cursor, now=now)
    line = json.dumps(record, sort_keys=True) + "\n"
    try:
        if path.exists() and path.stat().st_size + len(line) > max_bytes:
            os.replace(path, path.with_suffix(path.suffix + ".1"))
    except OSError:
        pass
    with open(path, "a", encoding="utf-8") as f:
        f.write(line)
    return record
