#!/usr/bin/env python3
"""BestBook witness panel for the props taker desk.

Witness only (doctrine): the sportsbook panel never enters the model.
It supplies (a) the market probability the model probability is blended
with for sizing, and (b) the witness summary logged with every decision.

Source hierarchy (consumer cutover, Nov 30, 2026 — see
~/workspace/beezy/bestbook-eval/CUTOVER.md):
  - PRIMARY (live): BestBook, via the integration lane's normalized
    tape (~/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl),
    rows in OUR shape (game code, player, book, line, side, raw implied
    prob). Per book and line the two sides are devigged
    (p_fair = imp_over / (imp_over + imp_under)); each book's fair prob
    at ITS line is repriced to the Kalshi strike through the same
    NegBin machinery the model uses (that repricing is arithmetic on
    the market's own anchor, not a model input); the panel value is
    the weighted mean across books under the owner-adopted
    blend_weights.json (the median is still reported for comparison).
  - FALLBACK (live): the desk's previous source, the BettingPros
    panel's fair open probability (bp_open_witness below), engaged
    automatically per player-strike when the BestBook panel has no
    fresh entry — BestBook tape absent, feed dark (tape not appended
    within FEED_DARK_S), or every row for the player older than
    ROW_MAX_AGE_S. Every decision's witness summary names the source
    that served it ("bestbook" or "bp_panel_open_fallback"), and the
    desk's cycle counts log the split.
  - REPLAY: bp_open_witness only. This is the market anchor the
    shadow's own sizing uses, so replay witness and live fallback are
    the same construction on the data each era actually has.

BestBook `size` figures are never read here (semantics unproven; no
depth gating from them anywhere).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

MODEL_DIR = Path("/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, str(MODEL_DIR))

from mlb_core.data.player_names import norm_name  # noqa: E402
from modeling.build1 import rebounds_shadow as RS  # noqa: E402

NBA_DIR = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba")
BESTBOOK_TAPE = NBA_DIR / "bestbook_books.jsonl"
TAIL_BYTES = 48 * 1024 * 1024

# Staleness policy for the primary source. The normalized tape is
# change-only, so a quiet book's last row can legitimately be old
# pregame; the row cap is generous (4h) and exists to stop a dead
# feed's last prices anchoring decisions indefinitely. Feed darkness
# is judged on the tape file itself: the witness process appends
# throughout the day, so no append for FEED_DARK_S means dark.
ROW_MAX_AGE_S = 4 * 3600
FEED_DARK_S = 1800

# BestBook tape book codes -> the book names used as keys in
# blend_weights.json (owner-adopted set, version adopted-2026-11-29).
# The tape speaks venue ids (dkp, fan, px, ...); the adopted weights
# speak names (DraftKings, FanDuel, ProphetX, ...). Before this map
# existed, every tape book missed the weights table and fell through
# to the uniform default, so the adopted weights were inert live.
# Books absent from a family's adopted table carry no weight in the
# weighted mean (the adopted blend renormalizes over its own books);
# they still appear in the summary's book list and median.
BOOK_WEIGHT_NAMES = {
    "dk": "DraftKings", "dkp": "DraftKings",
    "fd": "FanDuel", "fan": "FanDuel",
    "hr": "Hard Rock",
    "px": "ProphetX", "proph": "ProphetX",
    "kalshi": "Kalshi",
    "novig": "Novig", "novigp": "Novig",
    "polymarket": "Polymarket",
    "mgm": "BetMGM", "pin": "Pinnacle",
    "czr": "Caesars", "caesars": "Caesars",
    "b365": "bet365", "bet365": "bet365",
    "fliff": "Fliff", "sleeper": "Sleeper",
    "pb": "PropBuilder", "rebet": "Rebet",
    "tsb": "theScore Bet", "brs": "BetRivers",
}


def _reprice(p_at_line: float, line: float, strike: float, phi_table: dict) -> float | None:
    try:
        return float(RS.reprice_rebounds_nbinom(float(line), float(p_at_line), float(strike), phi_table))
    except Exception:
        return None


def load_bestbook_panel(games: set[str], market: str = "player_rebounds",
                        tail_bytes: int = TAIL_BYTES,
                        now: float | None = None) -> tuple[dict, dict]:
    """(panel, meta) built from the freshest rows in the normalized
    BestBook tape. panel: {(game, player_norm): {'by_line': {line:
    {book: p_fair_over}}, 'books': {book: line}}}. meta names the
    outcome: {'source': 'bestbook' | 'bestbook_absent' |
    'bestbook_dark', 'rows_used': int, 'rows_stale_dropped': int,
    'tape_age_s': float | None}. An absent or dark feed yields an
    empty panel and the caller falls back per player-strike.

    All books on the tape enter the panel, exchanges included: the
    owner-adopted weights (adopted-2026-11-29) give Kalshi and Novig
    the largest weights and the study's cross-family rule is to
    include the exchanges when they quote. (The provisional-era
    sportsbooks-only filter, which also leaked ProphetX/Novig under
    their tape codes 'px'/'novigp', was removed in the cutover.)"""
    import time as _time
    now = _time.time() if now is None else now
    meta = {"source": "bestbook", "rows_used": 0,
            "rows_stale_dropped": 0, "tape_age_s": None}
    if not BESTBOOK_TAPE.exists() or not games:
        meta["source"] = "bestbook_absent"
        return {}, meta
    st = BESTBOOK_TAPE.stat()
    meta["tape_age_s"] = round(now - st.st_mtime, 1)
    if now - st.st_mtime > FEED_DARK_S:
        meta["source"] = "bestbook_dark"
        return {}, meta
    size = st.st_size
    with open(BESTBOOK_TAPE, "rb") as f:
        f.seek(max(0, size - tail_bytes))
        chunk = f.read().decode("utf-8", "ignore")
    latest: dict[tuple, dict] = {}
    for line in chunk.splitlines():
        if '"bestbook"' not in line or market not in line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("market") != market or r.get("period") not in ("full", None):
            continue
        if r.get("game") not in games:
            continue
        if now - float(r.get("t") or 0) > ROW_MAX_AGE_S:
            meta["rows_stale_dropped"] += 1
            continue
        key = (r["game"], norm_name(r.get("player") or ""), r.get("book"),
               float(r["line"]), r.get("side"))
        prev = latest.get(key)
        if prev is None or r["t"] >= prev["t"]:
            latest[key] = r
    meta["rows_used"] = len(latest)
    pairs: dict[tuple, dict[str, float]] = {}
    for (game, player, book, ln, side), r in latest.items():
        # The normalized tape speaks yes/no (yes = over the line for
        # player props); the devig below speaks over/under. Before the
        # cutover this translation was missing, so no tape row ever
        # paired and the live panel was silently always empty.
        s = {"yes": "over", "over": "over",
             "no": "under", "under": "under"}.get(side or "")
        if s is None:
            continue
        pairs.setdefault((game, player, book, ln), {})[s] = float(r["prob"])
    panel: dict[tuple, dict] = {}
    for (game, player, book, ln), sides in pairs.items():
        if "over" not in sides or "under" not in sides:
            continue
        tot = sides["over"] + sides["under"]
        if tot <= 0:
            continue
        entry = panel.setdefault((game, player), {"by_line": {}, "books": {}})
        entry["by_line"].setdefault(ln, {})[book] = sides["over"] / tot
        entry["books"][book] = ln
    return panel, meta


def witness_at_strike(entry: dict | None, strike: float, phi_table: dict,
                      book_weights: dict | None = None) -> tuple[float | None, dict | None]:
    """Weighted mean of per-book repriced fair P(over strike) + summary.

    Weights come from blend_weights.json (owner-adopted set, per
    family, keyed by book NAME). Tape book codes are resolved to
    names through BOOK_WEIGHT_NAMES before lookup; a book with no
    entry in the family's adopted table carries zero weight in the
    mean (the adopted blend renormalizes over its own books) but
    still counts in the median and the summary's book list. If no
    quoting book carries weight, the mean falls back to the median.
    The summary names its source: 'bestbook'."""
    if not entry:
        return None, None
    weights = book_weights or {"default": 1.0}
    per_book: dict[str, float] = {}
    for ln, books in entry["by_line"].items():
        for book, p_fair in books.items():
            p = _reprice(p_fair, ln, strike, phi_table)
            if p is not None and math.isfinite(p):
                per_book[book] = p
    if not per_book:
        return None, None
    vals = sorted(per_book.values())
    n = len(vals)
    med = vals[n // 2] if n % 2 else 0.5 * (vals[n // 2 - 1] + vals[n // 2])
    wsum = 0.0
    psum = 0.0
    weighted_books: list[str] = []
    for book, p in per_book.items():
        name = BOOK_WEIGHT_NAMES.get((book or "").lower(), book)
        w = float(weights.get(name, weights.get("default", 0.0)))
        if w > 0:
            weighted_books.append(name)
            wsum += w
            psum += w * p
    wmean = psum / wsum if wsum > 0 else med
    summary = {
        "source": "bestbook",
        "n_books": n,
        "p_mkt_over": round(wmean, 6),
        "p_mkt_over_median": round(med, 6),
        "p_mkt_over_min": round(vals[0], 6),
        "p_mkt_over_max": round(vals[-1], 6),
        "books": sorted(per_book),
        "weighted_books": sorted(set(weighted_books)),
    }
    return wmean, summary


def bp_open_witness(prob_row: dict, strike: float, phi_table: dict) -> tuple[float | None, dict | None]:
    """Replay witness: the BP panel's fair open prob repriced to the
    strike (the shadow sizing's own market anchor)."""
    p_open = prob_row.get("p_open")
    if p_open is None:
        return None, None
    p = _reprice(float(p_open), float(prob_row["open_line"]), strike, phi_table)
    if p is None:
        return None, None
    return p, {"n_books": prob_row.get("n_books_open"), "source": "bp_panel_open",
               "p_mkt_over_median": round(p, 6)}
