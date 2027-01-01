"""
mak02-participation/consensus_tape.py -- leave-Kalshi-out de-vigged consensus from the live tape.

Reads the BestBook normalized append-only JSONL tape written by the running witness:
    ~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl

Warm-up policy:
    On construction, `TapeConsensus` warms its in-memory state from a bounded tail of the
    current live segment (default: last 320 MB, `WARM_TAIL_BYTES`). This bounds startup time
    and memory while capturing the active slate's latest quotes. Subsequent `poll()` calls
    read strictly the bytes appended since the last committed newline offset, never
    re-reading the full file. If the file's `(st_dev, st_ino)` changes (rotation / atomic
    replacement), the offset resets to 0 and the new segment is read from the start, but
    state is CARRIED OVER across the boundary (Dec 26, 2026, OPS-226 tape-keying build):
    the previous behavior zeroed the whole consensus view on every rotation, unmapping
    every slow-printing pregame ticker until the new segment happened to reprint it. Rows
    are still latest-per-key, so a ticker the new segment reprints overwrites its carried
    rows exactly as an append would. If instead the SAME file shrinks below the read
    offset, its content was replaced in place rather than rotated, and state RESETS
    before the re-read (gate-integrity audit, Dec 26, 2026, decision item 3): carrying
    state across an in-place rewrite priced books the replacement no longer contains.

Tickerless-row keying join (Dec 26, 2026, OPS-226):
    The BestBook witness attaches a Kalshi ticker (`tk`) only to full-game moneyline and
    total rows; player-prop, spread, period, and team-total rows are written with
    `tk: null` even though the lines themselves are on the tape (RFQ mapping-gaps
    inventory, RFQ-MAPPING-GAPS-2026-12-26.md rows 1 and 3). Those rows are now indexed
    under an identity key built from the row's own fields
    `(bb_event, market, period, subject, line)` -- subject is the normalized player
    name-code for props, the team for spread / team-total, empty for period totals --
    and a Kalshi ticker that no tickered row has keyed is resolved lazily, on first
    lookup, by parsing the ticker into the same identity key and claiming the keyed rows
    under that ticker. A ticker is attached ONLY on an exact, unique match: the parsed
    identity must select exactly one keyed row set, the key must not be claimed by a
    different ticker (a second claim poisons the key for both), and for player props the
    normalized name-code must select exactly one player among the event's keyed prop
    rows for that market (two players sharing a code, e.g. Amen / Ausar Thompson in one
    game, make the code's keys ambiguous, and a claim made before the second player's
    rows arrive is revoked when they do). Kalshi's parallel PROT prop series is never
    keyed: its tickers share their full identity with a plain-series twin, the estate
    defines nothing about what the variant changes, and guessing is not permitted; PROT
    lookups are counted as their own residue class and never disturb the plain twin.
    Ambiguous or unmatched tickers stay unmapped and keep failing closed; outcomes are
    counted in `keying_stats` and summarized by `keying_report()`.
    Strike conventions are venue-verified, not assumed: the Kalshi integer suffix N is
    the "N or more" threshold with floor strike N - 0.5, so the matching book line is
    N - 0.5 (props, team totals, period totals), and for spreads the book line for the
    ticker's team is -(N - 0.5). Both conventions were checked against every
    strike-bearing entry (13,838) of the estate's Kalshi catalog cache
    (`kalshi_catalog_cache.json`: ticker -> floor_strike) with zero violations; when a
    spread ticker is present in that cache its recorded floor strike wins over the
    parsed convention. Player double-double / triple-double tickers carry no strike;
    their tape identity is the 0.5 yes/no line. Families with no tape class at all
    (1H / 1Q winners, race-to-N, precise totals: the tape carries no such rows) parse to
    no candidate key and stay unmapped by construction.

State & consensus rules:
    * Keeps the latest row per `(tk, book, side)` where `tk` is non-null/non-empty and
      `period == 'full'`.
    * Excluded books: `'kalshi'`, `'consensus'`, `'open'`, and DFS/pick'em boards
      `'dkp'`, `'fliff'`, `'sleeper'`, `'underdog'`, `'prizepicks'`, `'dabble'`, `'betr'`
      (mirrors the frozen candidate's leave-Kalshi-out, DFS-excluded sportsbook
      consensus).
    * A book contributes to `ticker` iff both `'yes'` and `'no'` sides are present in
      latest state, neither row has `removed=True`, neither has `is_placeholder_cap=True`,
      both have finite `prob > 0`, and the pair's implied probabilities satisfy the
      two-sided sanity bound `0.90 <= p_yes + p_no <= 1.15` (filters placeholder and
      broken pairs).
    * Per-book de-vigged fair YES probability: `p_yes / (p_yes + p_no)`.
    * Complement pairing (winner / moneyline markets): on the BestBook tape, Kalshi
      winner markets (e.g. `KXNBAGAME-26DEC23CLEWAS-CLE` and `KXNBAGAME-26DEC23CLEWAS-WAS`)
      split the two sides of a book's moneyline quote across the two team tickers of the
      same `bb_event`, leaving each ticker single-sided. Note that on the live BestBook
      tape the away ticker carries `side='yes'` and the home ticker carries `side='no'`,
      where each row's `prob` is that team's own implied win probability. `TapeConsensus`
      indexes `bb_event -> {team_suffix -> ticker}` for tickers whose suffix after the
      last `'-'` matches one of the event's two teams. In `leg(ticker)`, the direct
      two-sided path is always preferred when it yields >= `MIN_CONTRIBUTING_BOOKS`;
      otherwise, if a complement ticker exists in the same `bb_event`, each non-excluded
      book with an active single-sided row on both tickers (`'yes'` preferred when
      present, else `'no'` when single-sided) contributes
      `p(T) / (p(T) + p(complement))` subject to the same `[0.90, 1.15]` pair-sum bound.
      `source_ts` for a pair-contributing book is `max(t(T), t(complement))`, and the
      leg's `source_ts` is the `max` over contributing books.

`source_ts` definition:
    For each leg, `source_ts` is `max` over all contributing books of
    `max(t of that book's latest yes row, t of that book's latest no row)` -- the most
    recent time any contributing price for this leg entered the tape. This is the actual
    source timestamp judged by the frozen candidate's freshness rule
    (`CandidateConfig.max_leg_input_age_sec`).
"""

from __future__ import annotations

import json
import math
import os
import re
import statistics
import threading
import unicodedata
from dataclasses import dataclass
from typing import Iterable

import candidate as cand

DEFAULT_TAPE_PATH = os.path.expanduser("~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl")
# 320 MB since 2026-12-24 (was 32 MB): the tape is multi-sport and appends
# ~1 MB/min, so a 32 MB tail covers only minutes of flow and a restarted
# runner indexed none of the next slate's NBA moneyline legs (every RFQ
# skipped UNMAPPED_LEG after the move under the ops-223-runner systemd
# service). 320 MB restores the warm state a long-lived runner accumulates
# in memory; state kept is still only the latest row per (tk, book, side).
WARM_TAIL_BYTES = 320 * 1024 * 1024
# Per-call byte budget for poll() (2026-12-31, stall root fix). poll() runs
# inside the S2 main loop every 0.25 s; before this bound, a single call
# read until EOF with no limit. The tape is a firehose (~3 MB/s, 2 GB
# segments rotating about every 11 min) and ingestion under CPU contention
# runs slower than the write rate, so one poll() call chased the tail
# forever and the loop never completed another iteration (the
# stall-without-exit wedge: journal/status/spend frozen, CPU burning, venue
# 1011 keepalive timeouts, SIGTERM unanswerable). With the budget, a call
# ingests at most this many bytes and the backlog drains across subsequent
# calls (capacity ~16 MB/s at the 0.25 s cadence, well above the firehose)
# while the loop keeps iterating between calls. Rotation backlog (a fresh
# segment noticed late) drains the same way; if the next rotation arrives
# first, the identity change abandons the stale remainder, which is the
# correct failure mode (fresh data wins).
POLL_READ_BUDGET_BYTES = 4 * 1024 * 1024
EXCLUDED_BOOKS = frozenset({
    "kalshi", "consensus", "open",
    "dkp", "fliff", "sleeper", "underdog", "prizepicks", "dabble", "betr",
})
MIN_CONTRIBUTING_BOOKS = 2
MIN_PAIR_SUM = 0.90
MAX_PAIR_SUM = 1.15

# --- Tickerless-row keying join (Dec 26, 2026, OPS-226) ---
# The estate's Kalshi catalog cache: ticker -> floor_strike, harvested from the
# venue by the BestBook mapping build. Used only to ground spread floors in
# venue metadata when the ticker is present; absence is not an error.
KEYING_CATALOG_PATH = os.path.expanduser(
    "~/workspace/beezy/bestbook-eval/kalshi_catalog_cache.json"
)
# Kalshi NBA prop series prefix (after "KXNBA", with any "PROT" suffix stripped)
# -> BestBook tape market name.
_PROP_FAMILY_MARKETS = {
    "PTS": "player_points",
    "REB": "player_rebounds",
    "AST": "player_assists",
    "3PT": "player_threes",
    "PRA": "player_points_rebounds_assists",
    "PR": "player_points_rebounds",
    "PA": "player_points_assists",
    "RA": "player_rebounds_assists",
    "STL": "player_steals",
    "BLK": "player_blocks",
    "STOCK": "player_steals_blocks",
    "2D": "player_double_double",
    "3D": "player_triple_double",
}
_PROP_MARKETS = frozenset(_PROP_FAMILY_MARKETS.values())
# Prop families whose Kalshi ticker carries no strike suffix; the tape line
# for the yes/no proposition is 0.5.
_NO_STRIKE_FAMILIES = frozenset({"2D", "3D"})
# Trailing tags Kalshi appends to a player segment when the jersey number is
# not used (observed: "DSCHRODERPG"). Longest first so "PG" wins over "G"-like
# suffixes deterministically; candidates are tried, never assumed.
_POSITION_TAGS = ("PG", "SG", "SF", "PF", "C")
_NAME_SUFFIX_TOKENS = frozenset({"JR", "SR", "II", "III", "IV", "V"})
_MONTH_NUMBER = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}
_EVENT_SEG_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})([A-Z]{6})$")
_TEAM_STRIKE_RE = re.compile(r"^([A-Z]{3})(\d+)$")


def _player_namecode(name: str | None) -> str | None:
    """Normalize a tape player name to the Kalshi player-segment name code:
    first initial + surname tokens concatenated, ASCII-folded, with generational
    suffixes (Jr / Sr / II / ...) dropped. E.g. "donovan clingan" -> "DCLINGAN",
    "nickeil alexander-walker" -> "NALEXANDERWALKER", "michael porter jr" ->
    "MPORTER". Returns None when the name cannot form a code."""
    if not name:
        return None
    folded = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    folded = folded.replace("'", "").replace(".", "").replace("-", " ")
    toks = [t for t in folded.upper().split() if t.isalpha()]
    while len(toks) > 2 and toks[-1] in _NAME_SUFFIX_TOKENS:
        toks.pop()
    if len(toks) < 2:
        return None
    return toks[0][0] + "".join(toks[1:])


def _parse_event_segment(seg: str) -> tuple[str, str, str] | None:
    """Parse a Kalshi event segment like '26DEC29LACIND' (YYMMMDD) into
    `(bb_event, away, home)` with bb_event 'nba:2026-12-29-LAC-IND'."""
    m = _EVENT_SEG_RE.match(seg or "")
    if not m:
        return None
    yy, mon, dd, teams = m.groups()
    mm = _MONTH_NUMBER.get(mon)
    if mm is None:
        return None
    away, home = teams[:3], teams[3:]
    return f"nba:20{yy}-{mm}-{dd}-{away}-{home}", away, home


def _tickerless_row_key(row: dict) -> tuple | None:
    """Identity key for a tickerless tape row, or None when the row's market
    class is not keyable. Key shape: `(bb_event, market, period, subject, line)`
    with subject the player name-code (props), the team (spread / team_total),
    or "" (period totals). NBA only: the keyed families are the ones the NBA
    RFQ flow demands; other sports' tickerless rows keep the pre-join behavior
    (dropped)."""
    bb_event = str(row.get("bb_event") or "")
    if not bb_event.startswith("nba:"):
        return None
    market = str(row.get("market") or "")
    period = str(row.get("period") or "")
    raw_line = row.get("line")
    if raw_line is None:
        return None
    try:
        line = float(raw_line)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(line):
        return None
    if market in _PROP_MARKETS:
        if period != "full":
            return None
        code = _player_namecode(row.get("player"))
        if code is None:
            return None
        return (bb_event, market, "full", code, line)
    if market == "spread" and period in ("full", "1h", "1q"):
        team = str(row.get("team") or "").upper()
        if not team:
            return None
        return (bb_event, "spread", period, team, line)
    if market == "total" and period in ("1h", "1q"):
        return (bb_event, "total", period, "", line)
    if market == "team_total" and period == "full":
        team = str(row.get("team") or "").upper()
        if not team:
            return None
        return (bb_event, "team_total", "full", team, line)
    return None


def _prop_segment_namecodes(segment: str, team: str) -> list[str]:
    """Candidate name codes for a Kalshi player segment like 'PORDCLINGAN23'
    or 'CHADSCHRODERPG': strip the team prefix, then split the trailing tag
    (jersey digits, or a position tag). Every plausible split is returned as a
    candidate; the caller requires the full resolution to be unique, so an
    over-generated candidate can only cost a match, never invent one."""
    if not segment.startswith(team):
        return []
    rest = segment[len(team):]
    if len(rest) < 3:
        return []
    out: list[str] = []
    m = re.match(r"^([A-Z]+?)(\d+)$", rest)
    if m:
        out.append(m.group(1))
    else:
        for tag in _POSITION_TAGS:
            if rest.endswith(tag) and len(rest) - len(tag) >= 3:
                out.append(rest[: -len(tag)])
        out.append(rest)
    # De-duplicate, keep order.
    seen: list[str] = []
    for c in out:
        if c not in seen:
            seen.append(c)
    return seen


def _ticker_key_candidates_inner(
    ticker: str, catalog_floors: dict[str, float]
) -> list[tuple] | None:
    """Parse a Kalshi NBA ticker into candidate identity keys (same shape as
    `_tickerless_row_key`).

    Returns None when the ticker is not an NBA keying candidate at all (other
    series, or families the witness already keys: GAME / full TOTAL), else a
    `(candidates, is_prot_variant)` pair: an empty candidate list when the
    family is keyable in principle but the tape carries no such rows (1H / 1Q
    winners, RACE, TOTALPRECISE), and otherwise the candidate keys (more than
    one only for player segments whose tag split is ambiguous; uniqueness is
    enforced by the caller against the keyed rows). `is_prot_variant` marks
    Kalshi's parallel "PROT" prop series: 98% of PROT tickers in the Dec 26
    funnel share their full identity (event, player, strike) with a plain
    series twin, and the estate contains no definition of what the variant
    changes, so PROT tickers are never keyed (counted as their own residue
    class) and never disturb the plain twin's claim."""
    parts = ticker.split("-")
    if len(parts) < 3:
        return None
    series = parts[0]
    if not series.startswith("KXNBA"):
        return None
    family = series[len("KXNBA"):]
    ev = _parse_event_segment(parts[1])
    if ev is None:
        return None
    bb_event, away, home = ev
    teams = (away, home)

    is_prot = family.endswith("PROT")
    base_family = family[:-4] if is_prot else family
    if is_prot and base_family not in _PROP_FAMILY_MARKETS:
        return None
    if base_family in _PROP_FAMILY_MARKETS:
        market = _PROP_FAMILY_MARKETS[base_family]
        if base_family in _NO_STRIKE_FAMILIES:
            if len(parts) != 3:
                return []
            line = 0.5
            segment = parts[2]
        else:
            if len(parts) != 4:
                return []
            segment = parts[2]
            try:
                strike = int(parts[3])
            except ValueError:
                return []
            line = strike - 0.5
        team = segment[:3]
        if team not in teams:
            return []
        return [
            (bb_event, market, "full", code, line)
            for code in _prop_segment_namecodes(segment, team)
        ]

    if family in ("SPREAD", "1HSPREAD", "1QSPREAD"):
        if len(parts) != 3:
            return []
        m = _TEAM_STRIKE_RE.match(parts[2])
        if not m:
            return []
        team, digits = m.group(1), m.group(2)
        if team not in teams:
            return []
        floor = catalog_floors.get(ticker)
        if floor is None:
            floor = int(digits) - 0.5
        period = {"SPREAD": "full", "1HSPREAD": "1h", "1QSPREAD": "1q"}[family]
        return [(bb_event, "spread", period, team, -float(floor))]

    if family in ("1HTOTAL", "1QTOTAL"):
        if len(parts) != 3:
            return []
        try:
            strike = int(parts[2])
        except ValueError:
            return []
        floor = catalog_floors.get(ticker)
        line = float(floor) if floor is not None else strike - 0.5
        period = "1h" if family == "1HTOTAL" else "1q"
        return [(bb_event, "total", period, "", line)]

    if family == "TEAMTOTAL":
        if len(parts) != 3:
            return []
        m = _TEAM_STRIKE_RE.match(parts[2])
        if not m:
            return []
        team, digits = m.group(1), m.group(2)
        if team not in teams:
            return []
        floor = catalog_floors.get(ticker)
        line = float(floor) if floor is not None else int(digits) - 0.5
        return [(bb_event, "team_total", "full", team, line)]

    if family in ("1H", "1Q", "RACE", "TOTALPRECISE"):
        # Keyable families with no tape class: the tape carries no period
        # moneyline, race, or precise-total rows, so there is nothing exact
        # to attach. Counted as unmatched by the caller.
        return []
    return None


def _ticker_key_candidates(
    ticker: str, catalog_floors: dict[str, float]
) -> tuple[list[tuple], bool] | None:
    """Wrapper over `_ticker_key_candidates_inner` that also reports whether
    the ticker belongs to Kalshi's parallel PROT prop series."""
    inner = _ticker_key_candidates_inner(ticker, catalog_floors)
    if inner is None:
        return None
    series = ticker.split("-", 1)[0]
    is_prot = series.startswith("KXNBA") and series[len("KXNBA"):].endswith("PROT")
    return inner, is_prot


def _parse_event_teams(bb_event: str) -> tuple[str, str] | None:
    """Extract `(AWAY, HOME)` uppercased team codes from `'nba:2026-12-23-CLE-WAS'`."""
    if not bb_event or ":" not in bb_event:
        return None
    _sport, rest = bb_event.split(":", 1)
    parts = rest.split("-")
    if len(parts) != 5:
        return None
    yyyy, mm, dd, away, home = parts
    if not (len(yyyy) == 4 and len(mm) == 2 and len(dd) == 2 and away and home):
        return None
    return away.upper(), home.upper()


def _winner_side_row(sides: dict[str, _SideRow]) -> _SideRow | None:
    """Return a single-sided winner row for complement pairing.

    Prefers `'yes'` when present; falls back to `'no'` only when `'no'` is the sole
    side stored under that ticker (as observed for home `KXNBAGAME` tickers on the
    live BestBook tape, where `prob` is still the home team's implied win probability).
    """
    y = sides.get("yes")
    if y is not None:
        return y
    return sides.get("no")


def _parse_quote_ts(raw) -> float | None:
    """Normalize a raw tape `quote_ts` to epoch seconds; None when unusable.

    Live rows carry epoch milliseconds; a value above 1e11 is treated as ms,
    a value in (1e9, 1e11] as seconds; anything else (missing, non-numeric,
    non-finite, non-positive, implausibly small) is None. Instrumentation
    only: None never excludes a row or a book anywhere.
    """
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val <= 0.0:
        return None
    if val > 1e11:
        return val / 1000.0
    if val > 1e9:
        return val
    return None


@dataclass(slots=True)
class _SideRow:
    prob: float
    t: float
    removed: bool
    is_placeholder_cap: bool
    bb_event: str
    quote_ts: float | None = None


class TapeConsensus:
    """Incremental reader over the live BestBook normalized JSONL tape."""

    def __init__(
        self,
        path: str = DEFAULT_TAPE_PATH,
        warm_tail_bytes: int = WARM_TAIL_BYTES,
        catalog_path: str | None = KEYING_CATALOG_PATH,
        external_poll_only: bool = False,
        poll_read_budget_bytes: int | None = POLL_READ_BUDGET_BYTES,
    ):
        self.path = os.path.expanduser(path)
        self.warm_tail_bytes = max(0, int(warm_tail_bytes))
        self.external_poll_only = bool(external_poll_only)
        self._lock = threading.RLock()
        self.poll_read_budget_bytes = poll_read_budget_bytes
        self._offset = 0
        self._file_id: tuple[int, int] | None = None
        self._head_ts: float = 0.0
        # ticker -> book -> side ('yes'|'no') -> _SideRow
        self._by_tk: dict[str, dict[str, dict[str, _SideRow]]] = {}
        # ticker -> latest non-empty player string
        self._player_by_tk: dict[str, str] = {}
        # bb_event -> {TEAM_SUFFIX_UPPER: ticker} for winner/moneyline complement pairing
        self._ev_team_tk: dict[str, dict[str, str]] = {}
        # ticker -> latest non-empty bb_event
        self._tk_event: dict[str, str] = {}
        # ticker -> timestamp of latest bb_event update
        self._tk_event_ts: dict[str, float] = {}
        # Keying join state (see module docstring): tickerless rows indexed by
        # identity key; a claimed key maps to its ticker, and a key claimed by
        # a second distinct ticker is poisoned for both.
        # identity key -> book -> side -> _SideRow
        self._keyed: dict[tuple, dict[str, dict[str, _SideRow]]] = {}
        # (bb_event, market, period, subject) -> distinct float line values
        # present in self._keyed. Adds-only is exact because no code path
        # removes individual keys from self._keyed (_poison_key revokes claims
        # without deleting keyed rows); _reset_state clears both. Every key
        # comes from _tickerless_row_key, which constructs a 5-tuple with a
        # finite float k[4].
        self._lines_by_prefix: dict[tuple, set[float]] = {}
        # identity key -> latest non-empty player string (prop keys only)
        self._keyed_player: dict[tuple, str] = {}
        # (bb_event, market, name-code) -> distinct tape player names; a code
        # carried by two players in one event (e.g. Amen / Ausar Thompson)
        # makes every prop key under it ambiguous.
        self._keyed_names: dict[tuple, set[str]] = {}
        # identity key -> claiming ticker
        self._key_claims: dict[tuple, str] = {}
        self._poisoned_keys: set[tuple] = set()
        # ticker -> (resolved identity key or None, keyed-rows generation at
        # resolution time). A failed (None) resolution is only valid for the
        # generation it was computed in: any newly keyed row may complete the
        # identity, so a None from an older generation is recomputed on the
        # next lookup instead of being cached for the life of the process
        # (gate-integrity audit, Dec 26, 2026, decision item 2).
        self._resolve_cache: dict[str, tuple[tuple | None, int]] = {}
        self._keyed_generation = 0
        self.keying_stats: dict[str, int] = {}
        self.keying_unmatched_examples: list[str] = []
        self.keying_ambiguous_examples: list[str] = []
        self.keying_prot_examples: list[str] = []
        # ticker -> venue floor strike from the estate's Kalshi catalog cache
        self._catalog_floors: dict[str, float] = {}
        if catalog_path:
            try:
                with open(catalog_path, "r", encoding="utf-8") as fh:
                    for entry in json.load(fh):
                        floor = entry.get("floor_strike")
                        tk = entry.get("tk")
                        if tk and floor is not None:
                            self._catalog_floors[str(tk)] = float(floor)
            except (OSError, ValueError, AttributeError):
                self._catalog_floors = {}
        if not self.external_poll_only:
            self._warm()

    def _reset_state(self) -> None:
        self._offset = 0
        self._head_ts = 0.0
        self._by_tk.clear()
        self._player_by_tk.clear()
        self._ev_team_tk.clear()
        self._tk_event.clear()
        self._tk_event_ts.clear()
        self._keyed.clear()
        self._lines_by_prefix.clear()
        self._keyed_player.clear()
        self._keyed_names.clear()
        self._key_claims.clear()
        self._poisoned_keys.clear()
        self._resolve_cache.clear()
        self.keying_stats.clear()
        self.keying_unmatched_examples.clear()
        self.keying_ambiguous_examples.clear()
        self.keying_prot_examples.clear()

    def _warm(self) -> None:
        with self._lock:
            try:
                st = os.stat(self.path)
            except OSError:
                return
            self._file_id = (st.st_dev, st.st_ino)
            start = max(0, st.st_size - self.warm_tail_bytes) if self.warm_tail_bytes > 0 else 0
            self._read_from(start, skip_first_partial=(start > 0))

    @staticmethod
    def _store_row(
        books: dict[str, dict[str, _SideRow]],
        book_s: str,
        side: str,
        *,
        prob: float,
        t: float,
        removed: bool,
        placeholder: bool,
        bb_event: str,
        quote_ts: float | None = None,
    ) -> None:
        sides = books.get(book_s)
        if sides is None:
            sides = {}
            books[book_s] = sides
        existing_row = sides.get(side)
        if existing_row is None or t >= existing_row.t:
            sides[side] = _SideRow(
                prob=prob,
                t=t,
                removed=removed,
                is_placeholder_cap=placeholder,
                bb_event=bb_event,
                quote_ts=quote_ts,
            )

    def _ingest_line(self, raw: bytes) -> bool:
        try:
            row = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            return False
        if not isinstance(row, dict):
            return False
        book = row.get("book")
        side = row.get("side")
        if not book or side not in ("yes", "no"):
            return False
        removed = bool(row.get("removed", False))
        placeholder = bool(row.get("is_placeholder_cap", False))
        raw_prob = row.get("prob")
        if raw_prob is None:
            prob = 0.0
        else:
            try:
                prob = float(raw_prob)
            except (TypeError, ValueError):
                prob = 0.0
            if not math.isfinite(prob):
                prob = 0.0
        raw_t = row.get("t")
        try:
            t = float(raw_t) if raw_t is not None else 0.0
        except (TypeError, ValueError):
            t = 0.0
        if not math.isfinite(t):
            t = 0.0
        qts = _parse_quote_ts(row.get("quote_ts"))
        bb_event = str(row.get("bb_event") or "")
        book_s = str(book).lower()
        player = row.get("player")
        player_s = str(player).strip() if player is not None else ""
        tk = row.get("tk")
        if not tk:
            # Tickerless row: keying-join index (Dec 26, 2026, OPS-226).
            # Classes the join cannot key keep the pre-join behavior: the row
            # is dropped and any leg on it fails closed as unmapped.
            key = _tickerless_row_key(row)
            if key is None:
                return False
            books = self._keyed.get(key)
            if books is None:
                books = {}
                self._keyed[key] = books
                prefix = key[:4]
                lines = self._lines_by_prefix.get(prefix)
                if lines is None:
                    self._lines_by_prefix[prefix] = {key[4]}
                else:
                    lines.add(key[4])
            self._keyed_generation += 1
            self._store_row(
                books, book_s, side,
                prob=prob, t=t, removed=removed, placeholder=placeholder,
                bb_event=bb_event, quote_ts=qts,
            )
            if player_s:
                self._keyed_player[key] = player_s
                if key[1] in _PROP_MARKETS:
                    name_slot = (key[0], key[1], key[3])
                    names = self._keyed_names.get(name_slot)
                    if names is None:
                        names = set()
                        self._keyed_names[name_slot] = names
                    names.add(player_s)
                    if len(names) > 1:
                        # Two players share this name-code in this event
                        # (e.g. Amen / Ausar Thompson): NO key under the
                        # slot can be attributed to one of them, whichever
                        # line it is on and whichever twin's rows arrived
                        # first. Poison every keyed key under the slot, not
                        # just the key this row landed on. The pre-fix check
                        # ran only when the second name was first added AND
                        # only for that row's key, so a twin whose first
                        # rows landed on a different line registered his
                        # name without poisoning the claimed line, and his
                        # later rows on the claimed line then overwrote
                        # the first twin's book slots (gate-integrity
                        # audit, Dec 26, 2026, decision item 1; Luc
                        # authorized the fix Dec 26, 20:31 CT).
                        for k in list(self._keyed):
                            if (k[0], k[1], k[3]) == name_slot and k not in self._poisoned_keys:
                                self._poison_key(k)
            stat = f"rows_keyed:{key[1]}:{key[2]}"
            self.keying_stats[stat] = self.keying_stats.get(stat, 0) + 1
            if t > self._head_ts:
                self._head_ts = t
            return True
        if row.get("period") != "full":
            return False
        tk_s = str(tk)
        books = self._by_tk.get(tk_s)
        if books is None:
            books = {}
            self._by_tk[tk_s] = books
        self._store_row(
            books, book_s, side,
            prob=prob, t=t, removed=removed, placeholder=placeholder,
            bb_event=bb_event, quote_ts=qts,
        )
        if player_s:
            self._player_by_tk[tk_s] = player_s
        if bb_event:
            prev_ev_ts = self._tk_event_ts.get(tk_s)
            if prev_ev_ts is None or t >= prev_ev_ts:
                self._tk_event[tk_s] = bb_event
                self._tk_event_ts[tk_s] = t
            teams = _parse_event_teams(bb_event)
            if teams is not None and "-" in tk_s:
                suffix = tk_s.rsplit("-", 1)[-1].upper()
                if suffix in teams:
                    ev_map = self._ev_team_tk.get(bb_event)
                    if ev_map is None:
                        ev_map = {}
                        self._ev_team_tk[bb_event] = ev_map
                    ev_map[suffix] = tk_s
        if t > self._head_ts:
            self._head_ts = t
        return True

    def _read_from(
        self,
        start_offset: int,
        *,
        skip_first_partial: bool = False,
        max_bytes: int | None = None,
    ) -> int:
        with self._lock:
            ingested = 0
            with open(self.path, "rb") as fh:
                fh.seek(start_offset)
                if skip_first_partial:
                    partial = fh.readline()
                    if not partial.endswith(b"\n"):
                        self._offset = start_offset
                        return 0
                    pos = fh.tell()
                else:
                    pos = start_offset
                while True:
                    line = fh.readline()
                    if not line:
                        break
                    if not line.endswith(b"\n"):
                        # Incomplete trailing write; wait for the next poll.
                        break
                    pos = fh.tell()
                    if self._ingest_line(line):
                        ingested += 1
                    if max_bytes is not None and pos - start_offset >= max_bytes:
                        # Per-call budget exhausted (poll path only): stop at
                        # this complete-line boundary; the next poll resumes
                        # from self._offset. See POLL_READ_BUDGET_BYTES.
                        break
                self._offset = pos
            return ingested

    def poll(self) -> int:
        """Read bytes appended since the last offset; handle truncation and rotation.

        Rotation carry-over (Dec 26, 2026, OPS-226): when the file identity
        changes (the producer rotated to a new file), the new segment is
        read from offset 0 but consensus state is NOT reset. The pre-fix
        behavior zeroed every ticker on each rotation, unmapping
        slow-printing pregame tickers until the new segment reprinted them
        (inventory row 4). Latest-per-key storage means rows the new segment
        reprints overwrite the carried rows exactly as appends would. An
        in-place shrink of the SAME file is not a rotation: it is a content
        replacement, and state resets instead (audit decision item 3).

        Per-call bound (2026-12-31, stall root fix): the read is capped at
        poll_read_budget_bytes per call (see POLL_READ_BUDGET_BYTES). The
        from-0 rotation read above is unchanged semantically; it now
        drains across as many poll() calls as it needs instead of holding
        the main loop inside one call until EOF."""
        with self._lock:
            try:
                st = os.stat(self.path)
            except OSError:
                return 0
            file_id = (st.st_dev, st.st_ino)
            if self._file_id is None:
                self._file_id = file_id
                if self.external_poll_only and self.warm_tail_bytes > 0:
                    start = max(0, st.st_size - self.warm_tail_bytes)
                    self._offset = start
                    return self._read_from(self._offset, skip_first_partial=(start > 0))
                self._offset = 0
            elif file_id != self._file_id:
                # Rotation: the producer moved on to a new file. Carry state
                # across the boundary (see the docstring above).
                self._file_id = file_id
                self._offset = 0
            elif st.st_size < self._offset:
                # In-place rewrite / truncation (gate-integrity audit, Dec 26,
                # 2026, decision item 3): the same file shrank below the read
                # offset, so the bytes previously read no longer exist at those
                # offsets -- the content was replaced, not continued. Carrying
                # state here silently mixed the replacement with the old file
                # (the reader kept returning a book the new file no longer
                # contains). Reset and re-read the replacement from the start.
                self._reset_state()
                self._offset = 0
            elif st.st_size == self._offset:
                return 0
            return self._read_from(
                self._offset,
                skip_first_partial=False,
                max_bytes=self.poll_read_budget_bytes,
            )

    def head_ts(self) -> float:
        """Return the maximum ingested row timestamp observed so far."""
        with self._lock:
            return self._head_ts

    @staticmethod
    def _aggregate_from_constituents(cons: dict | None) -> tuple[float, float, str, int] | None:
        if cons is None:
            return None
        books = cons["books"]
        fairs = [float(b["fair"]) for b in books]
        source_ts = max(max(float(b["ts_a"]), float(b["ts_b"])) for b in books)
        return float(statistics.median(fairs)), float(source_ts), str(cons["bb_event"]), len(books)

    def _direct_leg(self, ticker: str) -> tuple[float, float, str, int] | None:
        return self._aggregate_from_constituents(self._direct_constituents(ticker))

    def _complement_for(self, ticker: str) -> tuple[str, str] | None:
        bb_event = self._tk_event.get(ticker)
        if not bb_event or "-" not in ticker:
            return None
        teams = _parse_event_teams(bb_event)
        if teams is None:
            return None
        away, home = teams
        suffix = ticker.rsplit("-", 1)[-1].upper()
        if suffix == away:
            other = home
        elif suffix == home:
            other = away
        else:
            return None
        ev_map = self._ev_team_tk.get(bb_event)
        if not ev_map:
            return None
        comp = ev_map.get(other)
        if not comp or comp == ticker:
            return None
        return comp, bb_event

    def _complement_leg(self, ticker: str) -> tuple[float, float, str, int] | None:
        return self._aggregate_from_constituents(self._complement_constituents(ticker))

    # --- Tickerless-row keying join (Dec 26, 2026, OPS-226) ---

    def _bump_keying(self, stat: str) -> None:
        self.keying_stats[stat] = self.keying_stats.get(stat, 0) + 1

    @staticmethod
    def _note_keying_example(examples: list[str], ticker: str) -> None:
        if len(examples) < 25 and ticker not in examples:
            examples.append(ticker)

    def _needs_resolve(self, ticker: str) -> bool:
        """True when a lazy keying-join resolution attempt is due for
        `ticker`: never attempted, or the last attempt failed in an older
        keyed-rows generation (new rows may have completed the identity
        since; see the _resolve_cache note in __init__)."""
        if ticker in self._by_tk:
            return False
        cached = self._resolve_cache.get(ticker)
        if cached is None:
            return True
        result, gen = cached
        return result is None and gen != self._keyed_generation

    def _try_resolve(self, ticker: str) -> tuple | None:
        """Resolve `ticker` against the keyed tickerless rows (see the module
        docstring). Returns the claimed identity key on an exact unique match,
        else None; ambiguous and unmatched outcomes are counted. Successful
        resolutions are cached per ticker; a key claimed by a second distinct
        ticker is poisoned and the first claim is revoked. Failed resolutions
        are cached only for the current keyed-rows generation: a ticker first
        looked up before its tape rows arrive must resolve once they do."""
        cached = self._resolve_cache.get(ticker)
        if cached is not None:
            result, gen = cached
            if result is not None or gen == self._keyed_generation:
                return result
        result = self._resolve_uncached(ticker)
        self._resolve_cache[ticker] = (result, self._keyed_generation)
        return result

    def _poison_key(self, key: tuple) -> None:
        """Revoke any claim on `key` and bar it from future claims."""
        owner = self._key_claims.pop(key, None)
        self._poisoned_keys.add(key)
        if owner is not None:
            if self._by_tk.get(owner) is self._keyed.get(key):
                del self._by_tk[owner]
                self._tk_event.pop(owner, None)
                self._tk_event_ts.pop(owner, None)
                self._player_by_tk.pop(owner, None)
            self._resolve_cache[owner] = (None, self._keyed_generation)
        self._bump_keying("poisoned")

    def _resolve_uncached(self, ticker: str) -> tuple | None:
        parsed = _ticker_key_candidates(ticker, self._catalog_floors)
        if parsed is None:
            return None
        candidates, is_prot = parsed
        if is_prot:
            # Kalshi's parallel PROT prop series: the identity matches the
            # plain series' tape rows, but the estate defines nothing about
            # what the variant changes, so keying it would be a guess. It
            # stays unmapped as its own residue class and never claims or
            # poisons the plain twin's key.
            self._bump_keying("resolve_prot_variant")
            self._note_keying_example(self.keying_prot_examples, ticker)
            return None
        live: list[tuple] = []
        name_ambiguous = False
        for k in candidates:
            if k in self._poisoned_keys or k not in self._keyed:
                continue
            if k[1] in _PROP_MARKETS:
                names = self._keyed_names.get((k[0], k[1], k[3]), set())
                if len(names) > 1:
                    # Two players in this event share the name-code; the
                    # keyed rows cannot be attributed to one of them.
                    name_ambiguous = True
                    continue
            live.append(k)
        if len(live) != 1:
            if (
                name_ambiguous
                or len(live) > 1
                or any(k in self._poisoned_keys for k in candidates)
            ):
                self._bump_keying("resolve_ambiguous")
                self._note_keying_example(self.keying_ambiguous_examples, ticker)
            else:
                self._bump_keying("resolve_unmatched")
                self._note_keying_example(self.keying_unmatched_examples, ticker)
            return None
        key = live[0]
        owner = self._key_claims.get(key)
        if owner is not None and owner != ticker:
            # A second distinct ticker claims the same identity: neither may
            # use it. Revoke the first claim and poison the key.
            self._poison_key(key)
            self._bump_keying("resolve_ambiguous")
            self._note_keying_example(self.keying_ambiguous_examples, ticker)
            return None
        self._key_claims[key] = ticker
        self._by_tk[ticker] = self._keyed[key]
        self._tk_event[ticker] = key[0]
        latest = 0.0
        for sides in self._keyed[key].values():
            for r in sides.values():
                if r.t > latest:
                    latest = r.t
        self._tk_event_ts[ticker] = latest
        player = self._keyed_player.get(key)
        if player:
            self._player_by_tk[ticker] = player
        self._bump_keying(f"resolve_matched:{key[1]}:{key[2]}")
        return key

    def keying_report(self) -> dict:
        """Summary of keying-join outcomes: rows indexed per class, per-class
        resolution counts, and bounded ambiguous / unmatched examples."""
        with self._lock:
            rows_keyed: dict[str, int] = {}
            matched: dict[str, int] = {}
            for stat, n in sorted(self.keying_stats.items()):
                if stat.startswith("rows_keyed:"):
                    rows_keyed[stat.split(":", 1)[1]] = n
                elif stat.startswith("resolve_matched:"):
                    matched[stat.split(":", 1)[1]] = n
            return {
                "rows_keyed_by_class": rows_keyed,
                "keyed_keys": len(self._keyed),
                "claimed_keys": len(self._key_claims),
                "poisoned_keys": len(self._poisoned_keys),
                "matched_by_class": matched,
                "unmatched": self.keying_stats.get("resolve_unmatched", 0),
                "ambiguous": self.keying_stats.get("resolve_ambiguous", 0),
                "poisoned": self.keying_stats.get("poisoned", 0),
                "prot_variant_unkeyed": self.keying_stats.get("resolve_prot_variant", 0),
                "unmatched_examples": list(self.keying_unmatched_examples),
                "ambiguous_examples": list(self.keying_ambiguous_examples),
                "prot_variant_examples": list(self.keying_prot_examples),
            }

    def leg_detail(self, ticker: str) -> tuple[float, float, str, int] | None:
        """Return `(p_cons_yes, source_ts, bb_event, n_books)` for `ticker`, or `None` if
        fewer than 2 valid non-excluded books contribute. Prefers the direct two-sided form;
        falls back to complement pairing within the same `bb_event` for single-sided winner
        tickers. A ticker no tickered row has keyed gets one lazy keying-join
        resolution attempt before failing closed."""
        with self._lock:
            direct = self._direct_leg(ticker)
            if direct is not None:
                return direct
            comp = self._complement_leg(ticker)
            if comp is not None:
                return comp
            if self._needs_resolve(ticker):
                self._try_resolve(ticker)
                direct = self._direct_leg(ticker)
                if direct is not None:
                    return direct
                return self._complement_leg(ticker)
            return None

    def leg(self, ticker: str) -> tuple[float, float, str] | None:
        """Return `(p_cons_yes, source_ts, bb_event)` for `ticker`, or `None` if fewer than
        2 valid non-excluded books contribute. Prefers the direct two-sided form; falls back
        to complement pairing within the same `bb_event` for single-sided winner tickers."""
        with self._lock:
            detail = self.leg_detail(ticker)
            if detail is None:
                return None
            return detail[0], detail[1], detail[2]

    def _direct_constituents(self, ticker: str) -> dict | None:
        books = self._by_tk.get(ticker)
        if not books:
            return None
        book_rows: list[dict] = []
        events: set[str] = set()
        for book, sides in books.items():
            if book in EXCLUDED_BOOKS:
                continue
            y = sides.get("yes")
            n = sides.get("no")
            if y is None or n is None:
                continue
            if y.removed or n.removed:
                continue
            if y.is_placeholder_cap or n.is_placeholder_cap:
                continue
            if y.prob <= 0.0 or n.prob <= 0.0:
                continue
            if not y.bb_event or not n.bb_event or y.bb_event != n.bb_event:
                continue
            denom = y.prob + n.prob
            if denom < MIN_PAIR_SUM - 1e-12 or denom > MAX_PAIR_SUM + 1e-12:
                continue
            events.add(y.bb_event)
            book_rows.append({
                "book": book,
                "fair": float(y.prob / denom),
                "ts_a": float(y.t),
                "ts_b": float(n.t),
                "qts_a": y.quote_ts,
                "qts_b": n.quote_ts,
                "bb_event": y.bb_event,
            })
        if len(book_rows) < MIN_CONTRIBUTING_BOOKS or len(events) != 1:
            return None
        return {"path": "direct", "bb_event": next(iter(events)), "books": book_rows}

    def _complement_constituents(self, ticker: str) -> dict | None:
        info = self._complement_for(ticker)
        if info is None:
            return None
        comp_tk, bb_event = info
        books_t = self._by_tk.get(ticker)
        books_c = self._by_tk.get(comp_tk)
        if not books_t or not books_c:
            return None
        book_rows: list[dict] = []
        events: set[str] = set()
        for book, sides_t in books_t.items():
            if book in EXCLUDED_BOOKS:
                continue
            sides_c = books_c.get(book)
            if sides_c is None:
                continue
            row_t = _winner_side_row(sides_t)
            row_c = _winner_side_row(sides_c)
            if row_t is None or row_c is None:
                continue
            if row_t.removed or row_c.removed:
                continue
            if row_t.is_placeholder_cap or row_c.is_placeholder_cap:
                continue
            if row_t.prob <= 0.0 or row_c.prob <= 0.0:
                continue
            if not row_t.bb_event or not row_c.bb_event or row_t.bb_event != row_c.bb_event:
                continue
            denom = row_t.prob + row_c.prob
            if denom < MIN_PAIR_SUM - 1e-12 or denom > MAX_PAIR_SUM + 1e-12:
                continue
            events.add(row_t.bb_event)
            book_rows.append({
                "book": book,
                "fair": float(row_t.prob / denom),
                "ts_a": float(row_t.t),
                "ts_b": float(row_c.t),
                "qts_a": row_t.quote_ts,
                "qts_b": row_c.quote_ts,
                "bb_event": row_t.bb_event,
            })
        if len(book_rows) < MIN_CONTRIBUTING_BOOKS or len(events) != 1:
            return None
        common_event = next(iter(events))
        if common_event != bb_event:
            return None
        return {"path": "complement", "bb_event": common_event, "books": book_rows}

    def leg_constituents(self, ticker: str) -> dict | None:
        """Return constituent per-book rows for `ticker` under the existing inclusion rules:
        `{"path": "direct"|"complement", "bb_event": str, "books": [{"book": str, "fair": float, "ts_a": float, "ts_b": float}, ...]}`
        or `None` when fewer than `MIN_CONTRIBUTING_BOOKS` contribute. Purely additive.
        """
        with self._lock:
            direct = self._direct_constituents(ticker)
            if direct is not None:
                return direct
            comp = self._complement_constituents(ticker)
            if comp is not None:
                return comp
            if self._needs_resolve(ticker):
                self._try_resolve(ticker)
                direct = self._direct_constituents(ticker)
                if direct is not None:
                    return direct
                return self._complement_constituents(ticker)
            return None

    def player_for(self, ticker: str) -> str | None:
        """Return the latest non-empty player name seen for `ticker`, or `None`."""
        with self._lock:
            player = self._player_by_tk.get(ticker)
            if player is None and self._needs_resolve(ticker):
                self._try_resolve(ticker)
                player = self._player_by_tk.get(ticker)
            return player

    def ticker_game_keys(self) -> dict[str, str]:
        """Return a shallow copy of the observed `ticker -> bb_event` mapping."""
        with self._lock:
            return dict(self._tk_event)

    def fair_no_for_legs(self, leg_specs: Iterable) -> float | None:
        """Compute current consensus NO fair for a basket using `candidate.consensus_no_fair`.

        `leg_specs` yields either `(ticker, side)` 2-tuples or objects with `.ticker`/`.side`.
        Returns `None` if any leg is currently unavailable on the tape.
        """
        with self._lock:
            stubs: list[cand.LegInput] = []
            for spec in leg_specs:
                if isinstance(spec, tuple):
                    ticker, side = spec[0], spec[1]
                else:
                    ticker, side = spec.ticker, spec.side
                res = self.leg(ticker)
                if res is None:
                    return None
                p_cons_yes, source_ts, _bb_event = res
                stubs.append(cand.LegInput(
                    ticker=ticker,
                    side=str(side).lower(),
                    sport="nba",
                    game_key="",
                    p_cons_yes=p_cons_yes,
                    source_ts=source_ts,
                    game_start_ts=0.0,
                ))
            if not stubs:
                return None
            return cand.consensus_no_fair(stubs)

    def raw_books_for_ticker(self, ticker: str) -> dict | None:
        """Return the raw stored books dict (`book -> side -> _SideRow`) for `ticker`,
        or `None`. No count floor or aggregation. Mirrors `leg_constituents` by
        attempting lazy keying-join resolution when absent and `_needs_resolve`."""
        with self._lock:
            books = self._by_tk.get(ticker)
            if books is None and self._needs_resolve(ticker):
                self._try_resolve(ticker)
                books = self._by_tk.get(ticker)
            return books

    def raw_books_for_key(self, key: tuple) -> dict | None:
        """Return the raw stored books dict for keyed identity `key`, or `None`.
        Read-only: never claims or poisons any key."""
        with self._lock:
            return self._keyed.get(key)

    def freshest_book_stamp(self, ticker: str) -> float | None:
        """Return the newest raw-book side timestamp `t` for `ticker`, or `None`."""
        with self._lock:
            books = self.raw_books_for_ticker(ticker)
            if not books:
                return None
            newest: float | None = None
            for sides in books.values():
                if not isinstance(sides, dict):
                    continue
                for row in sides.values():
                    if row is None:
                        continue
                    t = float(row.t)
                    if math.isfinite(t) and (newest is None or t > newest):
                        newest = t
            return newest

    def prop_identity(self, ticker: str) -> dict | None:
        """Parse `ticker` into identity candidates and PROT flag without claiming or poisoning."""
        parsed = _ticker_key_candidates(ticker, self._catalog_floors)
        if parsed is None:
            return None
        candidates, is_prot = parsed
        return {"candidates": list(candidates), "is_prot": bool(is_prot)}

    def lines_for(self, bb_event: str, market: str, period: str, subject: str) -> list[float]:
        """Return sorted distinct line values among keyed rows matching the exact prefix."""
        prefix = (bb_event, market, period, subject)
        with self._lock:
            return sorted(self._lines_by_prefix.get(prefix, ()))

    def player_names_for_key(self, key: tuple) -> set[str]:
        """Return a copy of the distinct tape player names indexed under `(bb_event, market, name_code)`."""
        with self._lock:
            return set(self._keyed_names.get((key[0], key[1], key[3]), set()))

    def construction_plan(self, ticker: str) -> dict | None:
        """Decide whether `ticker` is eligible for game-market midpoint construction
        and describe how to fetch its demanded line and two bracket lines.

        Returns `None` when not eligible (non-eligible series, props, PROT variants,
        ambiguous parses)."""
        parts = ticker.split("-")
        if len(parts) == 3 and parts[0] == "KXNBATOTAL":
            try:
                strike = int(parts[2])
            except ValueError:
                return None
            evseg = parts[1]
            return {
                "kind": "tickered_total",
                "market": "total",
                "period": "full",
                "demanded_ticker": ticker,
                "low_ticker": f"KXNBATOTAL-{evseg}-{strike - 1}",
                "high_ticker": f"KXNBATOTAL-{evseg}-{strike + 1}",
            }

        parsed = _ticker_key_candidates(ticker, self._catalog_floors)
        if parsed is None:
            return None
        candidates, is_prot = parsed
        if is_prot or len(candidates) != 1:
            return None
        key = candidates[0]
        bb_event, market, period, subject, line = key
        if market in ("total", "team_total"):
            low_key = (bb_event, market, period, subject, line - 1.0)
            high_key = (bb_event, market, period, subject, line + 1.0)
        elif market == "spread":
            # Spread key line is -floor (threshold F = -line):
            # low bracket is threshold F - 1 (line + 1.0, higher probability),
            # high bracket is threshold F + 1 (line - 1.0, lower probability).
            low_key = (bb_event, market, period, subject, line + 1.0)
            high_key = (bb_event, market, period, subject, line - 1.0)
        else:
            return None
        return {
            "kind": "keyed",
            "market": market,
            "period": period,
            "demanded_key": key,
            "low_key": low_key,
            "high_key": high_key,
        }


class TapeSnapshotService:
    """Owns a `TapeConsensus(external_poll_only=True)` polled by a background daemon thread.

    Foreground lookups (`leg`, `leg_detail`, and delegated read methods) read strictly
    from the current in-memory consensus state under the consensus RLock and never
    trigger file I/O.
    """

    def __init__(
        self,
        path: str = DEFAULT_TAPE_PATH,
        *,
        poll_interval_s: float = 0.2,
        warm_tail_bytes: int = WARM_TAIL_BYTES,
        catalog_path: str | None = KEYING_CATALOG_PATH,
    ):
        self.poll_interval_s = max(0.01, float(poll_interval_s))
        self._consensus = TapeConsensus(
            path,
            warm_tail_bytes=warm_tail_bytes,
            catalog_path=catalog_path,
            external_poll_only=True,
        )
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def consensus(self) -> TapeConsensus:
        return self._consensus

    @property
    def path(self) -> str:
        return self._consensus.path

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="tape-snapshot-poller",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout_s: float = 5.0) -> None:
        self._stop_event.set()
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=timeout_s)
        self._thread = None

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._consensus.poll()
            except OSError:
                pass
            self._stop_event.wait(self.poll_interval_s)

    def caught_up(self) -> float:
        """Poll until the file offset stops advancing and return the head timestamp."""
        with self._consensus._lock:
            while True:
                prev_offset = self._consensus._offset
                prev_file_id = self._consensus._file_id
                self._consensus.poll()
                if (
                    self._consensus._offset == prev_offset
                    and self._consensus._file_id == prev_file_id
                ):
                    break
            return self._consensus.head_ts()

    def head_ts(self) -> float:
        return self._consensus.head_ts()

    def poll(self) -> int:
        return self._consensus.poll()

    def leg(self, ticker: str) -> tuple[float, float, str] | None:
        return self._consensus.leg(ticker)

    def leg_detail(self, ticker: str) -> tuple[float, float, str, int] | None:
        return self._consensus.leg_detail(ticker)

    def leg_constituents(self, ticker: str) -> dict | None:
        return self._consensus.leg_constituents(ticker)

    def player_for(self, ticker: str) -> str | None:
        return self._consensus.player_for(ticker)

    def ticker_game_keys(self) -> dict[str, str]:
        return self._consensus.ticker_game_keys()

    def fair_no_for_legs(self, leg_specs: Iterable) -> float | None:
        return self._consensus.fair_no_for_legs(leg_specs)

    def raw_books_for_ticker(self, ticker: str) -> dict | None:
        return self._consensus.raw_books_for_ticker(ticker)

    def raw_books_for_key(self, key: tuple) -> dict | None:
        return self._consensus.raw_books_for_key(key)

    def prop_identity(self, ticker: str) -> dict | None:
        return self._consensus.prop_identity(ticker)

    def lines_for(self, bb_event: str, market: str, period: str, subject: str) -> list[float]:
        return self._consensus.lines_for(bb_event, market, period, subject)

    def player_names_for_key(self, key: tuple) -> set[str]:
        return self._consensus.player_names_for_key(key)

    def construction_plan(self, ticker: str) -> dict | None:
        return self._consensus.construction_plan(ticker)

    def keying_report(self) -> dict:
        return self._consensus.keying_report()

    @property
    def _catalog_floors(self) -> dict[str, float]:
        return self._consensus._catalog_floors

    def __getattr__(self, name: str):
        return getattr(self._consensus, name)
