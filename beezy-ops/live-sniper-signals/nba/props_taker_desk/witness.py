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
  - NO LIVE FALLBACK (retired Dec 3, 2026, owner decision): the
    desk's previous second source, the BettingPros panel's fair open
    probability (bp_open_witness below), used to engage per
    player-strike when the BestBook panel had no fresh entry. It was
    a bridge-era artifact: in the live-model era its p_open input
    does not exist at decision time (the BP panel for a slate lands
    the day after the slate, and the live generator emits p_open as
    null on every row), so it could never engage live. The desk now
    has exactly one witness, the BestBook panel; a player-strike
    with no panel witness is refused FIRE_NO_WITNESS.
  - REPLAY: bp_open_witness only. This is the market anchor the
    shadow's own sizing uses, on historical rows that genuinely
    carry p_open. Replay is that function's only remaining caller.

BestBook `size` figures are never read here (semantics unproven; no
depth gating from them anywhere).
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

MODEL_DIR = Path("/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, str(MODEL_DIR))

from mlb_core.data.player_names import norm_name  # noqa: E402
from modeling.build1 import rebounds_shadow as RS  # noqa: E402

NBA_DIR = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba")
BESTBOOK_TAPE = NBA_DIR / "bestbook_books.jsonl"
BESTBOOK_MAPPING = Path("/home/hatch/workspace/beezy/bestbook-eval/bestbook_mapping.json")
# OPS-186 (Dec 11, 2026): raised 48 MB -> 256 MB. The byte window is
# the panel's real lookback: the loader's own rules are time-based
# (ROW_MAX_AGE_S 4h, QUOTE_MAX_AGE_S 900s), but the cursor only feeds
# it the last TAIL_BYTES of tape. Tape velocity reached ~90-155 MB/min
# on the Dec 10 slate (board ~143k lines, full multi-league board,
# 13 NBA games), so 48 MB spanned ~30-75 s of tape and any game whose
# books re-quote slower than the in-play firehose (pregame late games
# above all) fell out of the window between quotes: INV-06
# FIRE_NO_WITNESS hit 66.9% trailing-3h. 256 MB spans ~3-6 min at
# those rates. This admits nothing the loader's own staleness,
# simultaneity, and latest-per-key rules would reject; it only stops
# the byte window from silently overruling them. A time-bounded
# (latest-per-key) window is the structural cure and stays an owner
# decision; see WITNESS-FEED-FIX-2026-12-10.md.
TAIL_BYTES = 256 * 1024 * 1024

# OPS-187 (Dec 10, 2026, owner-approved): the structural cure the
# OPS-186 note pointed at. load_bestbook_panel now reads through the
# time-bounded latest-per-key panel cursor in tape_cursor.py
# (retention = ROW_MAX_AGE_S, the loader's own row-age bound), so
# the panel holds the most recent quote per key inside the loader's
# time rules regardless of tape byte velocity. TAIL_BYTES above no
# longer windows the panel: it remains the window for
# verification.build_panel_snapshots (whose as-of snapshots need
# superseded rows a latest-per-key cursor cannot serve), for the
# witness guard's default scan, and for this loader's own fallback
# path (panel cursor disabled or failed -> byte cursor -> legacy
# scan). The two figures below are the panel cursor's backstops,
# never its window: PANEL_SEED_BYTES caps how much tape a fresh
# process scans to rebuild its panel state at cold start, and
# PANEL_MAX_KEYS hard-caps the keys held (oldest-first eviction).
PANEL_SEED_BYTES = 4 * 1024 * 1024 * 1024
PANEL_MAX_KEYS = 1_500_000

# Staleness policy for the primary source. The normalized tape is
# change-only, so a quiet book's last row can legitimately be old
# pregame; the row cap is generous (4h) and exists to stop a dead
# feed's last prices anchoring decisions indefinitely. Feed darkness
# is judged on the tape file itself: the witness process appends
# throughout the day, so no append for FEED_DARK_S means dark.
ROW_MAX_AGE_S = 4 * 3600
FEED_DARK_S = 1800

# OPS-62 (Dec 6, 2026) integrity bounds for load_bestbook_panel:
#   INV-05: quote simultaneity & pre-tip/live staleness cap;
#   INV-11: upstream raw stream, mapping, and writer freshness.
QUOTE_MAX_AGE_S = 900

# OPS-214 (Dec 13, 2026, owner order "Fix it now"): held-pair
# admission bounds for the INV-06 residual class. The normalized
# tape is change-only, so a book's latest print per side IS its
# standing price until it re-quotes; thin-quoted players' books
# print a complete pair in a burst and then go quiet for 30-90
# minutes, so the fresh-pair test (gap <= 300 s, side age <=
# QUOTE_MAX_AGE_S) drops pairs that genuinely printed and still
# stand. Dec 13, 2026: 96 of 907 trailing-3h fire-class
# candidates refused FIRE_NO_WITNESS (10.6% by the drift guard's
# own method) while the refused players' books held complete,
# sane-sum pairs printed 25-90 minutes earlier (tape-verified:
# Haliburton, George, Okoro instances in the OPS-214 report).
# A pair that fails ONLY the gap or the age test is therefore
# admitted as a HELD pair while it stays inside both bounds
# below: the two prints within PAIR_HELD_GAP_S of each other,
# and the pair's completion (the later of the two prints)
# within PAIR_HELD_MAX_AGE_S of the evaluation. The prob-sum
# sanity bound (0 < tot <= 1.25) is NOT relaxed: a bad-sum pair
# is never held. Held admission is rescue-only: held pairs form
# a panel entry ONLY for a player with no fresh pair at all, so
# a held pair can never change the witness of a spot that
# already has one. Every INV-05 counter (the judged population,
# the bad / stale / time-separated counts and their shares) is
# computed exactly as before; held admissions are counted
# separately in meta['pairs_held'], per player in the panel
# composition ('n_held_pairs'), and per book in the entry's
# 'held_books'. A held pair can only add a witness whose two
# sides genuinely printed as the book's latest quotes; it never
# alters or removes a fresh witness.
PAIR_HELD_GAP_S = 900
PAIR_HELD_MAX_AGE_S = 3600
RAW_STREAM_PATH = Path("/home/hatch/workspace/beezy/bestbook-eval/bestbook_stream.jsonl")
WRITER_STATE_PATH = Path("/home/hatch/workspace/beezy/bestbook-eval/bestbook_witness_state.json")
RAW_STREAM_MAX_AGE_S = 120
MAPPING_MAX_AGE_S = 6 * 3600
WRITER_STATE_MAX_AGE_S = 30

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

# OPS-189 (Dec 10, 2026): INV-05 book classes for the recalibrated
# guard thresholds. The exchange class is the tape feeds whose two
# sides are independent legs rather than one bookmaker's two-way
# price — the venues that are exchanges by construction (Novig,
# ProphetX, Kalshi, Polymarket, under every tape code each uses)
# plus DraftKings' second feed code 'dkp', whose judged pairs fail
# the simultaneity test at >15x the regular rate (pooled 0.172 vs
# 0.010 over the Dec 9-10, 2026 slates; see
# INV05-THRESHOLD-RECALIBRATION-2026-12-10.md). Membership was set
# from measured per-code failure rates, not venue labels alone.
# Every other code is the regular class. Used ONLY for the guard's
# per-class pair counts in the panel meta; panel membership and
# pricing never read it.
EXCHANGE_BOOK_CODES = frozenset({
    "novig", "novigp", "px", "proph", "kalshi", "polymarket", "dkp",
})


def _pair_book_class(book) -> str:
    return "exchange" if book in EXCHANGE_BOOK_CODES else "regular"


def _pair_held_ok(tot: float, gap: float, t_over: float, t_under: float,
                  now: float) -> bool:
    """OPS-214: held-pair eligibility for a pair the fresh test
    rejected on the gap or the age test alone. True only when the
    pair's prob sum is sane (0 < tot <= 1.25 — a bad-sum pair is
    never held), the two prints are within PAIR_HELD_GAP_S of
    each other, and the pair completed (its later print) within
    PAIR_HELD_MAX_AGE_S of now. Both sides are the book's latest
    prints by construction (the caller pairs latest-per-key
    rows), so a held pair is the book's standing two-way price,
    never a fabricated one."""
    if tot <= 0 or tot > 1.25:
        return False
    if gap > PAIR_HELD_GAP_S:
        return False
    return now - max(t_over, t_under) <= PAIR_HELD_MAX_AGE_S


def _reprice(p_at_line: float, line: float, strike: float, phi_table: dict) -> float | None:
    try:
        return float(RS.reprice_rebounds_nbinom(float(line), float(p_at_line), float(strike), phi_table))
    except Exception:
        return None


# --- Read-time game resolution (Dec 3, 2026; extended OPS-61, -------
# --- Dec 6, 2026) ----------------------------------------------------
# The tape's game stamp is written once, from the BestBook mapping as
# it stood at write time, and the tape is change-only: an unmoved line
# is never re-stamped. Whenever the mapping lagged the board, rows
# were stamped game: null (Dec 3, 2026: the mapping's Kalshi side came
# from the expired poller meta bank, so every event coded to null;
# Dec 6, 2026: five slate games' events never entered the mapping
# while their prices flowed, starving 7,703 FIRE spots to
# FIRE_NO_WITNESS). The panel therefore resolves each row's game at
# READ time, conservatively, in this order:
#   (a) the row's stamp, with the mapping's canonical->desk alias
#       table applied to the stamp itself (a brief Dec 3 window
#       stamped Kalshi-canonical codes instead of the desk dialect);
#   (b) the CURRENT mapping's by_bb_event entry for the row's
#       bb_event (recovers rows whose event has since been matched);
#   (c) a direct parse of the bb_event id (nba:YYYY-MM-DD-AWAY-HOME),
#       with team codes normalized through the same alias convention
#       bestbook_query uses (canonicalize via ALIASES, then desk form
#       via DESK_ALIASES: WAS-NYK -> WSHNY, UTA-POR -> UTAHPOR). This
#       path needs no mapping entry at all, which is the point: it is
#       immune to mapping lag.
# The stamp WINS on conflict: if (b) or (c) resolves a stamped row to
# a different game than its stamp, the alternative resolution is
# discarded and the disagreement is counted in
# meta['rows_conflict_excluded']. An unstamped row whose (b) and (c)
# resolutions disagree is likewise excluded and counted. A row that
# resolves under no path stays excluded. The raw tape is never
# modified, and every panel filter (staleness, latest-per-key,
# pairing, devig) applies to a recovered row exactly as to a stamped
# row. Recovery is counted per path in meta
# (rows_recovered_via_mapping / rows_recovered_via_parse;
# rows_rekeyed remains their sum for the desk's older diagnostics).
_mapping_cache: tuple[float, int, dict, dict] | None = None


def _mapping_game_codes() -> tuple[dict[str, str], dict[str, str]]:
    """(bb_event -> desk game code, canonical code -> desk game code)
    from the repaired BestBook mapping, cached on the mapping file's
    mtime/size. Empty dicts when the mapping is unreadable: the panel
    then behaves exactly as before the backfill (stamped rows only)."""
    global _mapping_cache
    try:
        st = BESTBOOK_MAPPING.stat()
    except OSError:
        return {}, {}
    if (_mapping_cache is not None and _mapping_cache[0] == st.st_mtime
            and _mapping_cache[1] == st.st_size):
        return _mapping_cache[2], _mapping_cache[3]
    by_event: dict[str, str] = {}
    canonical: dict[str, str] = {}
    try:
        m = json.loads(BESTBOOK_MAPPING.read_text())
        for ev, e in (m.get("by_bb_event") or {}).items():
            if not isinstance(e, dict):
                continue
            desk = e.get("desk_code") or e.get("our_code")
            if desk:
                by_event[ev] = desk
            if e.get("our_code") and e.get("desk_code"):
                canonical[e["our_code"]] = e["desk_code"]
    except Exception:
        by_event, canonical = {}, {}
    _mapping_cache = (st.st_mtime, st.st_size, by_event, canonical)
    return by_event, canonical


# Team-code dialect normalization for the bb_event parse path, using
# bestbook_query's own tables (the Dec 3 repair's convention): a raw
# BestBook team token is first canonicalized through ALIASES
# (GS -> GSW, UTAH -> UTA), then rendered in the desk's dialect
# through DESK_ALIASES (GSW -> GS, WAS -> WSH, UTA -> UTAH). If the
# bestbook-eval import is unavailable the panel must not die with it:
# fall back to local copies of the NBA rows of both tables.
_BESTBOOK_EVAL_DIR = Path("/home/hatch/workspace/beezy/bestbook-eval")
if str(_BESTBOOK_EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(_BESTBOOK_EVAL_DIR))
try:
    from bestbook_query import ALIASES as _BQ_ALIASES  # noqa: E402
    from bestbook_query import DESK_ALIASES as _BQ_DESK_ALIASES  # noqa: E402
except Exception:  # pragma: no cover - import guard
    _BQ_ALIASES = {"nba": {"GSW": ["GS"], "NYK": ["NY"], "NOP": ["NO"],
                           "SAS": ["SA"], "UTA": ["UTAH"], "WAS": ["WSH"]}}
    _BQ_DESK_ALIASES = {"nba": {"GSW": "GS", "NYK": "NY", "NOP": "NO",
                                "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}}

# OPS-64 (Dec 6, 2026): incremental tape reads. The byte-offset
# cursor in tape_cursor.py caches the parsed candidate rows for a
# market and parses only appended bytes per call; _panel_rows falls
# back to the legacy full tail scan whenever the cursor is disabled
# (BEEZY_TAPE_CURSOR=0), unimportable, or raises. The row sequence
# either way is identical (proven by test_cursor_replay.py on the
# live tape), and every per-call filter below is unchanged.
# OPS-187 (Dec 10, 2026): _panel_rows remains the byte-window read;
# it now serves verification.build_panel_snapshots and the panel
# loader's fallback. load_bestbook_panel itself reads through
# _panel_rows_live (the time-bounded panel cursor) below.
try:
    import tape_cursor as _tape_cursor  # noqa: E402
except Exception:  # pragma: no cover - import guard
    _tape_cursor = None


def _panel_rows(market: str, tail_bytes: int) -> list[dict]:
    """Parsed candidate rows for one market from the normalized
    tape, in file order: the loaders' shared input."""
    if _tape_cursor is not None:
        try:
            return _tape_cursor.get_cursor(
                BESTBOOK_TAPE, market, tail_bytes,
                (b'"bestbook"',)).rows()
        except Exception:
            pass
    # Legacy full tail scan (the pre-OPS-64 read path, kept whole).
    size = BESTBOOK_TAPE.stat().st_size
    with open(BESTBOOK_TAPE, "rb") as f:
        f.seek(max(0, size - tail_bytes))
        chunk = f.read().decode("utf-8", "ignore")
    rows: list[dict] = []
    for line in chunk.splitlines():
        if '"bestbook"' not in line or market not in line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if isinstance(r, dict) and r.get("market") == market:
            rows.append(r)
    return rows


def _panel_rows_live(market: str, tail_bytes: int,
                     now: float) -> tuple[list[dict], str]:
    """(rows, read_mode) for load_bestbook_panel — OPS-187.

    Primary read: the time-bounded latest-per-key panel cursor
    (retention ROW_MAX_AGE_S), which returns the latest row per raw
    tape key inside the loader's own time bounds; the loader's
    construction from those rows is identical to its construction
    from a full window scan (see tape_cursor's OPS-187 note for the
    superset argument). Fallback, on the OPS-64 discipline: when the
    panel cursor is disabled (BEEZY_PANEL_CURSOR=0), unimportable,
    or raises, the byte path above serves the call and read_mode
    says so ('byte_window'), so a silent degrade is impossible to
    mistake in the panel log."""
    if _tape_cursor is not None:
        try:
            rows = _tape_cursor.get_panel_cursor(
                BESTBOOK_TAPE, market, tail_bytes, (b'"bestbook"',),
                retention_s=ROW_MAX_AGE_S,
                seed_bytes=PANEL_SEED_BYTES,
                max_keys=PANEL_MAX_KEYS).rows(now=now)
            return rows, "panel_cursor"
        except Exception:
            pass
    return _panel_rows(market, tail_bytes), "byte_window"


def _canon_team(code: str | None) -> str | None:
    """bestbook_query._norm for the NBA: raw token -> canonical code."""
    if not code:
        return code
    for canon, variants in _BQ_ALIASES.get("nba", {}).items():
        if code == canon or code in variants:
            return canon
    return code


def _desk_team(code: str | None) -> str | None:
    """bestbook_query._desk for the NBA: canonical -> desk dialect."""
    if not code:
        return code
    return _BQ_DESK_ALIASES.get("nba", {}).get(code, code)


_BB_EVENT_RE = re.compile(r"^nba:(\d{4}-\d{2}-\d{2})-([A-Za-z0-9]+)-([A-Za-z0-9]+)$")


def _parse_bb_event(ev: str | None) -> str | None:
    """Desk game code parsed straight from a BestBook event id
    (nba:YYYY-MM-DD-AWAY-HOME -> desk(AWAY)+desk(HOME)), or None when
    the id does not have exactly that shape. Only the NBA league is
    parsed: this tape and panel are NBA-only, and another league's
    codes must never resolve into an NBA desk game."""
    if not ev:
        return None
    m = _BB_EVENT_RE.match(ev.strip())
    if not m:
        return None
    return (_desk_team(_canon_team(m.group(2)))
            + _desk_team(_canon_team(m.group(3))))


def resolve_row_game(r: dict, games: set[str], by_event: dict,
                     canonical: dict) -> tuple[str | None, str | None]:
    """Resolve one tape row to a requested game at read time.

    Returns (code, path): code is the requested game the row belongs
    to (None when the row is not usable for any requested game) and
    path is 'stamp' | 'mapping' | 'parse' | 'conflict' | None.
    'conflict' is returned (with the stamp's code when the stamp names
    a requested game, else None) when a mapping/parse resolution
    disagrees with a non-null stamp, or when an unstamped row's
    mapping and parse resolutions disagree with each other; the
    caller counts it and never lets the alternative resolution move
    the row. The stamp wins: a stamped row is usable only under its
    stamp's own game (canonical alias resolved to desk form)."""
    stamp = r.get("game")
    ev = r.get("bb_event")
    via_map = by_event.get(ev) if ev else None
    via_parse = _parse_bb_event(ev)
    if stamp:
        identity = canonical.get(stamp, stamp)
        disagree = {c for c in (via_map, via_parse)
                    if c and c != identity}
        if disagree and (identity in games
                         or any(c in games for c in disagree)):
            return (identity if identity in games else None), "conflict"
        return (identity if identity in games else None), "stamp"
    cands: dict[str, str] = {}
    if via_map:
        cands.setdefault(via_map, "mapping")
    if via_parse:
        cands.setdefault(via_parse, "parse")
    if len(cands) > 1:
        if any(c in games for c in cands):
            return None, "conflict"
        return None, None
    if cands:
        code, path = next(iter(cands.items()))
        return (code if code in games else None), path
    return None, None


def load_bestbook_panel(games: set[str], market: str = "player_rebounds",
                        tail_bytes: int = TAIL_BYTES,
                        now: float | None = None,
                        first_tip_ts: float | None = None) -> tuple[dict, dict]:
    """(panel, meta) built from the freshest rows in the normalized
    BestBook tape. panel: {(game, player_norm): {'by_line': {line:
    {book: p_fair_over}}, 'books': {book: line}}}. meta names the
    outcome: {'source': 'bestbook' | 'bestbook_absent' |
    'STALE_WITNESS' | 'bestbook_dark' | 'DARK_NO_WITNESS',
    'rows_used': int, 'rows_stale_dropped': int, 'rows_rekeyed': int,
    'rows_recovered_via_mapping': int, 'rows_recovered_via_parse': int,
    'rows_conflict_excluded': int, 'tape_age_s': float | None,
    'per_game_rows_used': dict[str, int], 'dark_games': list[str],
    'rows_resolved': int, 'fallback_recovered_share': float,
    'healthy': bool, 'total_pairs_evaluated': int,
    'rejected_bad_pairs': int, 'rejected_stale_pairs': int,
    'pairs_time_separated': int, 'pairs_stale': int,
    'pair_rejection_by_game': dict[str, dict],
    'raw_stream_age_s': float | None, 'mapping_age_s': float | None,
    'writer_bytes_behind': int | None,
    'writer_state_age_s': float | None, 'stale_reasons': list[str]}.
    Each row's game is resolved at read time by resolve_row_game
    (stamp, then current mapping, then a direct bb_event parse; the
    stamp wins on conflict) — see the read-time resolution block above
    — and recoveries are counted per path (rows_rekeyed is their sum).
    An absent, stale, or dark feed yields an empty panel and the caller
    refuses the spot (no witness; the live fallback was retired Dec 3,
    2026 — see the header).

    Three in-component integrity assertions gate the panel (OPS-62,
    Dec 6, 2026):
      - INV-11 (consumption freshness): checked after the tape-exists
        check and before FEED_DARK_S/reading the tape. Flags
        raw_stream_missing_or_stale (> RAW_STREAM_MAX_AGE_S),
        mapping_stale (> MAPPING_MAX_AGE_S), or writer_lagging
        (writer_bytes_behind > 0 and writer_state_age_s >
        WRITER_STATE_MAX_AGE_S); any reason returns ({}, meta) with
        source 'STALE_WITNESS' and healthy=False.
      - INV-04 (per-game resolution truth): counts rows_resolved before
        staleness drops, computes fallback_recovered_share, counts
        per_game_rows_used and dark_games from latest keys, sets
        healthy=(len(dark_games) == 0) on every return path, and marks
        zero rows_used after reading the tape as 'DARK_NO_WITNESS'.
      - INV-05 (quote simultaneity & staleness): pairs retain (prob, t)
        per side and reject any pair with over+under > 1.25 or
        abs(t_over - t_under) > 300 (rejected_bad_pairs), or either
        side older than age_cap (QUOTE_MAX_AGE_S by default, 300s once
        within 1800s of first_tip_ts; rejected_stale_pairs). The
        per-game rejection share the coverage guard judges is taken
        only over pairs whose sides overlap in time and are both
        inside age_cap (OPS-188); time-separated and stale pairs are
        counted separately as coverage statistics
        (pairs_time_separated / pairs_stale and the per-game fields),
        because the panel cursor (OPS-187) forms pairs the old byte
        window never showed the counter. The judged counts are also
        split by book class (per-game 'by_class': regular vs
        exchange, OPS-189) because the guard's recalibrated
        thresholds judge the two classes separately; the split is
        counting only and changes no panel membership.
      - OPS-214 (Dec 13, 2026): held pairs. A pair failing ONLY
        the gap or the age test is still admitted while its two
        prints are within PAIR_HELD_GAP_S of each other and the
        pair completed within PAIR_HELD_MAX_AGE_S (see the
        constants block above for the diagnosis) — but only as a
        rescue: held pairs form an entry solely for a player
        with no fresh pair, so no existing witness changes. The
        prob-sum bound is never relaxed, and every count above
        is computed exactly as if held admission did not exist;
        held pairs are counted separately in meta['pairs_held']
        and marked in the panel composition ('n_held_pairs')
        and in the entry's 'held_books'.

    All books on the tape enter the panel, exchanges included: the
    owner-adopted weights (adopted-2026-11-29) give Kalshi and Novig
    the largest weights and the study's cross-family rule is to
    include the exchanges when they quote. (The provisional-era
    sportsbooks-only filter, which also leaked ProphetX/Novig under
    their tape codes 'px'/'novigp', was removed in the cutover.)

    Read path (OPS-187, Dec 10, 2026): rows arrive via
    _panel_rows_live — the time-bounded latest-per-key panel cursor
    (meta['panel_read'] names the path that served the call). The
    panel built is the same panel the byte window built whenever
    the window covered the retention horizon; where the two differ,
    the cursor is the one following this loader's own time rules.
    One counting consequence: rows_resolved / rows_rekeyed (and so
    fallback_recovered_share) now count the retained latest rows,
    not every row in a byte window; rows_used, per_game_rows_used,
    dark_games, and every pair count are computed from the same
    latest-per-key set as before and are unaffected in meaning."""
    import time as _time
    from datetime import datetime, timezone
    now = _time.time() if now is None else now
    req_games = sorted(games) if games else []
    meta = {
        "source": "bestbook",
        # OPS-187: which read path produced this call's rows
        # ('panel_cursor' | 'byte_window'); None on the early
        # return paths where the tape is never read.
        "panel_read": None,
        "rows_used": 0,
        "rows_stale_dropped": 0,
        "rows_rekeyed": 0,
        "rows_recovered_via_mapping": 0,
        "rows_recovered_via_parse": 0,
        "rows_conflict_excluded": 0,
        "tape_age_s": None,
        "per_game_rows_used": {g: 0 for g in req_games},
        "dark_games": list(req_games),
        "rows_resolved": 0,
        "fallback_recovered_share": 0.0,
        "healthy": False,
        "total_pairs_evaluated": 0,
        "rejected_bad_pairs": 0,
        "rejected_stale_pairs": 0,
        "pair_rejection_by_game": {
            g: {"evaluated": 0, "rejected": 0, "share": 0.0,
                "pairs_total": 0, "time_separated": 0, "stale": 0,
                "by_class": {
                    cls: {"evaluated": 0, "rejected": 0, "share": 0.0}
                    for cls in ("regular", "exchange")}}
            for g in req_games
        },
        # OPS-188 (Dec 10, 2026): slate-level coverage counts for
        # the pairs the INV-05 share no longer judges (see the
        # pairing block below).
        "pairs_time_separated": 0,
        "pairs_stale": 0,
        # OPS-214: pairs admitted only under the held-pair rule
        # (counted here and in the composition, never in the
        # INV-05 judged population above).
        "pairs_held": 0,
        "raw_stream_age_s": None,
        "mapping_age_s": None,
        "writer_bytes_behind": None,
        "writer_state_age_s": None,
        "stale_reasons": [],
        # OPS-100 (Dec 7, 2026): per-cycle panel composition for the
        # desk's panel log — {game: {player_norm: {"books": [...],
        # "n_books": int, "lines": [...], "n_pairs": int,
        # "freshest_pair_age_s": float, "stalest_pair_age_s": float}}}
        # over the pairs that SURVIVE INV-05 below. Informational
        # only; no decision path reads it.
        "panel_composition": {},
    }
    if not BESTBOOK_TAPE.exists() or not games:
        meta["source"] = "bestbook_absent"
        meta["healthy"] = False
        return {}, meta
    st = BESTBOOK_TAPE.stat()
    meta["tape_age_s"] = round(now - st.st_mtime, 1)

    # INV-11: consumption freshness (raw stream, mapping, writer lag),
    # evaluated before FEED_DARK and before reading the tape.
    raw_stream_age_s: float | None = None
    raw_size: int | None = None
    try:
        raw_st = RAW_STREAM_PATH.stat()
        raw_stream_age_s = now - raw_st.st_mtime
        raw_size = raw_st.st_size
    except OSError:
        pass
    mapping_age_s: float | None = None
    try:
        mapping_age_s = now - BESTBOOK_MAPPING.stat().st_mtime
    except OSError:
        pass
    writer_bytes_behind: int | None = None
    writer_state_age_s: float | None = None
    try:
        state = json.loads(WRITER_STATE_PATH.read_text())
    except Exception:
        state = None
    if isinstance(state, dict):
        try:
            pos = state.get("pos") or {}
            if isinstance(pos, dict) and pos.get("key") == "LIVE" and raw_size is not None:
                writer_bytes_behind = max(0, raw_size - int(pos.get("offset") or 0))
        except Exception:
            writer_bytes_behind = None
        try:
            ts_raw = state.get("ts")
            if isinstance(ts_raw, str) and ts_raw:
                dt = datetime.fromisoformat(ts_raw.strip())
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                writer_state_age_s = now - dt.timestamp()
        except Exception:
            writer_state_age_s = None
    stale_reasons: list[str] = []
    if raw_stream_age_s is None or raw_stream_age_s > RAW_STREAM_MAX_AGE_S:
        stale_reasons.append("raw_stream_missing_or_stale")
    if mapping_age_s is None or mapping_age_s > MAPPING_MAX_AGE_S:
        stale_reasons.append("mapping_stale")
    if (writer_bytes_behind not in (None, 0)
            and writer_state_age_s is not None
            and writer_state_age_s > WRITER_STATE_MAX_AGE_S):
        stale_reasons.append("writer_lagging")
    meta["raw_stream_age_s"] = raw_stream_age_s
    meta["mapping_age_s"] = mapping_age_s
    meta["writer_bytes_behind"] = writer_bytes_behind
    meta["writer_state_age_s"] = writer_state_age_s
    meta["stale_reasons"] = stale_reasons
    if stale_reasons:
        meta["source"] = "STALE_WITNESS"
        meta["healthy"] = False
        return {}, meta

    if now - st.st_mtime > FEED_DARK_S:
        meta["source"] = "bestbook_dark"
        meta["healthy"] = False
        return {}, meta
    by_event, canonical = _mapping_game_codes()
    latest: dict[tuple, dict] = {}
    rows_in, read_mode = _panel_rows_live(market, tail_bytes, now)
    meta["panel_read"] = read_mode
    for r in rows_in:
        if r.get("market") != market or r.get("period") not in ("full", None):
            continue
        game, path = resolve_row_game(r, games, by_event, canonical)
        if path == "conflict":
            meta["rows_conflict_excluded"] += 1
        if game is None:
            continue
        meta["rows_resolved"] += 1
        if path == "mapping":
            meta["rows_recovered_via_mapping"] += 1
            meta["rows_rekeyed"] += 1
        elif path == "parse":
            meta["rows_recovered_via_parse"] += 1
            meta["rows_rekeyed"] += 1
        if now - float(r.get("t") or 0) > ROW_MAX_AGE_S:
            meta["rows_stale_dropped"] += 1
            continue
        key = (game, norm_name(r.get("player") or ""), r.get("book"),
               float(r["line"]), r.get("side"))
        prev = latest.get(key)
        if prev is None or r["t"] >= prev["t"]:
            latest[key] = r
    meta["rows_used"] = len(latest)

    # INV-04: per-game resolution truth.
    per_game_counts = {g: 0 for g in req_games}
    for key in latest:
        per_game_counts[key[0]] += 1
    dark_games = [g for g in req_games if per_game_counts[g] == 0]
    meta["per_game_rows_used"] = per_game_counts
    meta["dark_games"] = dark_games
    meta["fallback_recovered_share"] = (
        round(meta["rows_rekeyed"] / meta["rows_resolved"], 6)
        if meta["rows_resolved"] else 0.0
    )
    meta["healthy"] = (len(dark_games) == 0)
    if meta["rows_used"] == 0:
        meta["source"] = "DARK_NO_WITNESS"

    # INV-05: quote simultaneity & staleness in pairing.
    age_cap = (300 if first_tip_ts is not None and now >= first_tip_ts - 1800
               else QUOTE_MAX_AGE_S)
    pairs: dict[tuple, dict[str, tuple[float, float]]] = {}
    for (game, player, book, ln, side), r in latest.items():
        # The normalized tape speaks yes/no (yes = over the line for
        # player props); the devig below speaks over/under. Before the
        # cutover this translation was missing, so no tape row ever
        # paired and the live panel was silently always empty.
        s = {"yes": "over", "over": "over",
             "no": "under", "under": "under"}.get(side or "")
        if s is None:
            continue
        pairs.setdefault((game, player, book, ln), {})[s] = (
            float(r["prob"]), float(r.get("t") or 0))
    panel: dict[tuple, dict] = {}
    composition: dict[str, dict[str, dict]] = {}
    # Per-game pair counting: [judged_evaluated, judged_rejected,
    # time_separated, stale]. OPS-188 (Dec 10, 2026): the judged
    # population — the one pair_rejection_by_game's share is taken
    # over, and the one the witness coverage guard's INV-05 0.10
    # threshold was calibrated on — is only the pairs whose two
    # sides overlap in time (within 300 s of each other) and are
    # both inside the age cap, i.e. the pairs this loader's own
    # time rules would let into the panel but for the prob-sum
    # test. Under the OPS-187 panel cursor the panel also FORMS
    # pairs from quotes far apart in time and from finished games;
    # those pairs were always unusable, but the byte window never
    # showed them to the counter, so counting them as rejections
    # paged the guard on arithmetic it was never calibrated for
    # (INV05-PAIR-REJECTION-DIAGNOSIS-2026-12-10.md). They are now
    # counted separately as coverage statistics (time_separated /
    # stale, per game and in the meta totals), never in the share.
    # Panel membership is UNCHANGED: every pair rejected below —
    # bad, stale, or time-separated — is still excluded from the
    # panel exactly as before; only the guard-facing count moved.
    pair_counts = {g: [0, 0, 0, 0] for g in req_games}
    # OPS-189: the same judged population split by book class (see
    # EXCHANGE_BOOK_CODES). Counting only — the guard judges the
    # regular class per game and the exchange class pooled across
    # the slate, because the two classes' structural failure rates
    # differ by more than an order of magnitude and no single share
    # threshold separates normal from broken for both.
    pair_class_counts = {
        g: {"regular": [0, 0], "exchange": [0, 0]} for g in req_games}
    # OPS-214: held-pair candidates per (game, player), collected
    # during the pair loop and admitted after it, rescue-only
    # (see the rescue pass below the loop).
    held_candidates: dict[tuple, list] = {}
    for (game, player, book, ln), sides in pairs.items():
        if "over" not in sides or "under" not in sides:
            continue
        p_over, t_over = sides["over"]
        p_under, t_under = sides["under"]
        tot = p_over + p_under
        meta["total_pairs_evaluated"] += 1
        gap = abs(t_over - t_under)
        stale = now - t_over > age_cap or now - t_under > age_cap
        if gap > 300:
            pair_counts[game][2] += 1
            meta["pairs_time_separated"] += 1
        elif stale:
            pair_counts[game][3] += 1
            meta["pairs_stale"] += 1
        else:
            pair_counts[game][0] += 1
            cc = pair_class_counts[game][_pair_book_class(book)]
            cc[0] += 1
            if tot > 1.25:
                pair_counts[game][1] += 1
                cc[1] += 1
        # OPS-214: the counters above and below keep their exact
        # pre-OPS-214 meaning (a held-eligible pair still counts
        # as a bad / stale rejection in rejected_* and in the
        # per-game buckets); held eligibility is tested only after
        # the rejection is counted, and only for pairs whose prob
        # sum is sane. Eligible pairs are collected as candidates
        # and admitted rescue-only after the loop. See
        # _pair_held_ok and the constants block.
        if tot > 1.25 or gap > 300:
            meta["rejected_bad_pairs"] += 1
            if _pair_held_ok(tot, gap, t_over, t_under, now):
                held_candidates.setdefault((game, player), []).append(
                    (book, ln, p_over / tot, t_over, t_under))
            continue
        if stale:
            meta["rejected_stale_pairs"] += 1
            if _pair_held_ok(tot, gap, t_over, t_under, now):
                held_candidates.setdefault((game, player), []).append(
                    (book, ln, p_over / tot, t_over, t_under))
            continue
        if tot <= 0:
            continue
        entry = panel.setdefault((game, player), {"by_line": {}, "books": {}})
        entry["by_line"].setdefault(ln, {})[book] = p_over / tot
        entry["books"][book] = ln
        # OPS-100: composition bookkeeping (see meta init). A pair's
        # freshest side age is now - max(t_over, t_under) (when the
        # pair completed); its stalest side age is now - min(...).
        comp = composition.setdefault(game, {}).setdefault(player, {
            "books": set(), "lines": set(), "n_pairs": 0, "n_held_pairs": 0,
            "freshest_pair_age_s": None, "stalest_pair_age_s": None})
        comp["books"].add(book)
        comp["lines"].add(ln)
        comp["n_pairs"] += 1
        fresh = now - max(t_over, t_under)
        stale = now - min(t_over, t_under)
        comp["freshest_pair_age_s"] = (fresh if comp["freshest_pair_age_s"]
                                       is None else
                                       min(comp["freshest_pair_age_s"], fresh))
        comp["stalest_pair_age_s"] = (stale if comp["stalest_pair_age_s"]
                                      is None else
                                      max(comp["stalest_pair_age_s"], stale))
    # OPS-214 rescue pass: held candidates form a panel entry
    # ONLY for a player the fresh pass left with no entry at all.
    # A player with any fresh pair keeps exactly their pre-OPS-214
    # entry; their held candidates are discarded uncounted.
    for (game, player), cands in held_candidates.items():
        if (game, player) in panel:
            continue
        entry = panel.setdefault((game, player),
                                 {"by_line": {}, "books": {}})
        comp = composition.setdefault(game, {}).setdefault(player, {
            "books": set(), "lines": set(), "n_pairs": 0, "n_held_pairs": 0,
            "freshest_pair_age_s": None, "stalest_pair_age_s": None})
        for book, ln, p_fair, t_over, t_under in cands:
            entry["by_line"].setdefault(ln, {})[book] = p_fair
            entry["books"][book] = ln
            entry.setdefault("held_books", set()).add(book)
            meta["pairs_held"] += 1
            comp["books"].add(book)
            comp["lines"].add(ln)
            comp["n_pairs"] += 1
            comp["n_held_pairs"] += 1
            fresh = now - max(t_over, t_under)
            stale_age = now - min(t_over, t_under)
            comp["freshest_pair_age_s"] = (
                fresh if comp["freshest_pair_age_s"] is None else
                min(comp["freshest_pair_age_s"], fresh))
            comp["stalest_pair_age_s"] = (
                stale_age if comp["stalest_pair_age_s"] is None else
                max(comp["stalest_pair_age_s"], stale_age))
    meta["panel_composition"] = {
        g: {p: {"books": sorted(c["books"]), "n_books": len(c["books"]),
                "lines": sorted(c["lines"]), "n_pairs": c["n_pairs"],
                "n_held_pairs": c["n_held_pairs"],
                "freshest_pair_age_s": (round(c["freshest_pair_age_s"], 1)
                                        if c["freshest_pair_age_s"] is not None
                                        else None),
                "stalest_pair_age_s": (round(c["stalest_pair_age_s"], 1)
                                       if c["stalest_pair_age_s"] is not None
                                       else None)}
            for p, c in players.items()}
        for g, players in composition.items()
    }
    meta["pair_rejection_by_game"] = {
        g: {
            "evaluated": ev,
            "rejected": rej,
            "share": round(rej / ev, 6) if ev else 0.0,
            "pairs_total": ev + sep + st,
            "time_separated": sep,
            "stale": st,
            "by_class": {
                cls: {
                    "evaluated": cev,
                    "rejected": crej,
                    "share": round(crej / cev, 6) if cev else 0.0,
                }
                for cls, (cev, crej) in pair_class_counts[g].items()
            },
        }
        for g, (ev, rej, sep, st) in pair_counts.items()
    }
    return panel, meta


# ------------------------------------------------------------------
# OPS-213 (Dec 13, 2026): panel name resolution comes from the master
# identity resolver (mlb_core.identity, lmaynor/mlb-betting) instead
# of the OPS-201 local first-name fallback that used to live here
# (_first_compatible_ext + the string-matching scan below it, both
# deleted). The master package is appended to mlb_core.__path__: the
# modeling checkout above owns the package's first path entry and has
# no identity submodule. The resolver runs on a per-process COPY of
# the committed identity.sqlite — resolve misses write quarantine
# rows, and the committed DB is never written by a consumer. Loaded
# lazily on first use so importing this module stays cheap.
_IDENTITY_RESOLVER = None
_IDENTITY_RESOLVE_CACHE: dict = {}


def _identity_resolver():
    global _IDENTITY_RESOLVER
    if _IDENTITY_RESOLVER is not None:
        return _IDENTITY_RESOLVER
    import shutil
    import tempfile

    import mlb_core

    root = None
    candidates = []
    env_root = os.environ.get("BEEZY_IDENTITY_REPO")
    if env_root:
        candidates.append(Path(env_root))
    candidates += [Path("/home/hatch/workspace/mlb-betting-ops213"),
                   Path("/home/hatch/workspace/mlb-betting-main")]
    for cand in candidates:
        if (cand / "mlb_core" / "identity" / "resolver.py").exists():
            root = cand
            break
    if root is None:
        raise ImportError(
            "mlb_core.identity not found in any candidate repo root")
    pkg_path = str(root / "mlb_core")
    if pkg_path not in mlb_core.__path__:
        mlb_core.__path__.append(pkg_path)
    from mlb_core.identity import IdentityResolver, IdentityStore
    from mlb_core.identity.store import DEFAULT_DB_PATH

    tmp = Path(tempfile.mkdtemp(prefix="beezy-identity-"))
    db_copy = tmp / "identity.sqlite"
    shutil.copy2(DEFAULT_DB_PATH, db_copy)
    _IDENTITY_RESOLVER = IdentityResolver(IdentityStore(db_copy))
    return _IDENTITY_RESOLVER


def _game_scope_team_ids(resolver, game: str):
    """Split a desk game stamp (OKCBKN, UTAHPOR, MILMEM) into its two
    canonical team ids: try every split and keep the one where both
    sides resolve in the master (the OPS-213 parity method)."""
    for cut in (3, 2, 4):
        a, b = game[:cut], game[cut:]
        if not a or not b:
            continue
        ra = resolver.resolve_team("bestbook", "nba", a)
        rb = resolver.resolve_team("bestbook", "nba", b)
        if ra.ok and rb.ok:
            return (ra.canonical_id, rb.canonical_id)
    return ()


def _master_player_cid(resolver, raw_name: str, scope) -> str | None:
    """Canonical id for a name via the master resolver, or None.
    Cached per (name, scope): a panel's spellings are re-asked for
    every candidate row in the game."""
    key = (raw_name, scope)
    if key not in _IDENTITY_RESOLVE_CACHE:
        r = resolver.resolve_player("bestbook", "nba", raw_name=raw_name,
                                    scope_team_ids=scope)
        _IDENTITY_RESOLVE_CACHE[key] = r.canonical_id if r.ok else None
    return _IDENTITY_RESOLVE_CACHE[key]


def panel_entry_compat(panel: dict, game: str, player_norm: str):
    """OPS-213: exact-miss fallback for panel lookups, resolved
    through the master identity resolver (mlb_core.identity).

    The panel is keyed by the tape's spelling of a player's name
    (norm_name of the BestBook row); the desk asks with the spelling
    on its candidate rows. When the two feeds use different
    first-name forms of the same player ("zachary edey" on the tape
    vs "zach edey" on the candidate), the exact lookup misses and
    the candidate is judged FIRE_NO_WITNESS even though the tape
    carries the player's prices, near-continuously, all night
    (Dec 12, 2026: this one defect was ~3/4 of the trailing-3h
    FIRE_NO_WITNESS share; the OPS-201 local fallback that first
    fixed it was replaced by this master-backed version at the
    OPS-213 cutover, after the shadow-parity gate passed with
    0 regressions / 0 false merges).

    Resolution is game-scoped and fail-closed: the entry is returned
    only when EXACTLY ONE panel key in the same game resolves to the
    same canonical player as the desk spelling; zero or ambiguous
    matches return None, so the fallback can add a witness but never
    guess between two players, and it never alters or removes an
    existing entry.
    """
    parts = (player_norm or "").split()
    if len(parts) < 2 or not panel:
        return None
    surname = parts[-1]
    resolver = _identity_resolver()
    scope = _game_scope_team_ids(resolver, game)
    query_cid = _master_player_cid(resolver, player_norm, scope)
    if query_cid is None:
        return None
    hit = None
    for (g, p), entry in panel.items():
        if g != game or p == player_norm:
            continue
        pp = (p or "").split()
        if len(pp) < 2 or pp[-1] != surname:
            continue
        if _master_player_cid(resolver, p, scope) == query_cid:
            if hit is not None:
                return None  # ambiguous: fail closed
            hit = entry
    return hit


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
        # OPS-214: books whose pair entered this entry only under
        # the held-pair rule (empty for a fully fresh witness).
        "held_books": sorted(entry.get("held_books") or []),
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
    strike (the shadow sizing's own market anchor).

    REPLAY ONLY since Dec 3, 2026: the live desk's fallback use of
    this function was retired by owner decision that day (its p_open
    input does not exist at decision time in the live-model era).
    Kept because replay's historical rows genuinely carry p_open."""
    p_open = prob_row.get("p_open")
    if p_open is None:
        return None, None
    p = _reprice(float(p_open), float(prob_row["open_line"]), strike, phi_table)
    if p is None:
        return None, None
    return p, {"n_books": prob_row.get("n_books_open"), "source": "bp_panel_open",
               "p_mkt_over_median": round(p, 6)}
