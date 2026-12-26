"""
mak02-participation/consensus_tape.py -- leave-Kalshi-out de-vigged consensus from the live tape.

Reads the BestBook normalized append-only JSONL tape written by the running witness:
    ~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl

Warm-up policy:
    On construction, `TapeConsensus` warms its in-memory state from a bounded tail of the
    current live segment (default: last 320 MB, `WARM_TAIL_BYTES`). This bounds startup time
    and memory while capturing the active slate's latest quotes. Subsequent `poll()` calls
    read strictly the bytes appended since the last committed newline offset, never
    re-reading the full file. If the file shrinks (truncation) or its `(st_dev, st_ino)`
    changes (rotation / atomic replacement), the offset resets to 0 and state is rebuilt
    from the new segment.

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
import statistics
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
EXCLUDED_BOOKS = frozenset({
    "kalshi", "consensus", "open",
    "dkp", "fliff", "sleeper", "underdog", "prizepicks", "dabble", "betr",
})
MIN_CONTRIBUTING_BOOKS = 2
MIN_PAIR_SUM = 0.90
MAX_PAIR_SUM = 1.15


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


@dataclass(slots=True)
class _SideRow:
    prob: float
    t: float
    removed: bool
    is_placeholder_cap: bool
    bb_event: str


class TapeConsensus:
    """Incremental reader over the live BestBook normalized JSONL tape."""

    def __init__(self, path: str = DEFAULT_TAPE_PATH, warm_tail_bytes: int = WARM_TAIL_BYTES):
        self.path = os.path.expanduser(path)
        self.warm_tail_bytes = max(0, int(warm_tail_bytes))
        self._offset = 0
        self._file_id: tuple[int, int] | None = None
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
        self._warm()

    def _reset_state(self) -> None:
        self._offset = 0
        self._by_tk.clear()
        self._player_by_tk.clear()
        self._ev_team_tk.clear()
        self._tk_event.clear()
        self._tk_event_ts.clear()

    def _warm(self) -> None:
        try:
            st = os.stat(self.path)
        except OSError:
            return
        self._file_id = (st.st_dev, st.st_ino)
        start = max(0, st.st_size - self.warm_tail_bytes) if self.warm_tail_bytes > 0 else 0
        self._read_from(start, skip_first_partial=(start > 0))

    def _ingest_line(self, raw: bytes) -> bool:
        try:
            row = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            return False
        if not isinstance(row, dict):
            return False
        tk = row.get("tk")
        if not tk or row.get("period") != "full":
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
        bb_event = str(row.get("bb_event") or "")
        tk_s = str(tk)
        book_s = str(book).lower()
        books = self._by_tk.get(tk_s)
        if books is None:
            books = {}
            self._by_tk[tk_s] = books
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
            )
        player = row.get("player")
        if player is not None:
            player_s = str(player).strip()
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
        return True

    def _read_from(self, start_offset: int, *, skip_first_partial: bool = False) -> int:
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
            self._offset = pos
        return ingested

    def poll(self) -> int:
        """Read bytes appended since the last offset; handle truncation and rotation."""
        try:
            st = os.stat(self.path)
        except OSError:
            return 0
        file_id = (st.st_dev, st.st_ino)
        if self._file_id is None:
            self._file_id = file_id
            self._reset_state()
        elif file_id != self._file_id or st.st_size < self._offset:
            self._file_id = file_id
            self._reset_state()
        elif st.st_size == self._offset:
            return 0
        return self._read_from(self._offset, skip_first_partial=False)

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

    def leg_detail(self, ticker: str) -> tuple[float, float, str, int] | None:
        """Return `(p_cons_yes, source_ts, bb_event, n_books)` for `ticker`, or `None` if
        fewer than 2 valid non-excluded books contribute. Prefers the direct two-sided form;
        falls back to complement pairing within the same `bb_event` for single-sided winner
        tickers."""
        direct = self._direct_leg(ticker)
        if direct is not None:
            return direct
        return self._complement_leg(ticker)

    def leg(self, ticker: str) -> tuple[float, float, str] | None:
        """Return `(p_cons_yes, source_ts, bb_event)` for `ticker`, or `None` if fewer than
        2 valid non-excluded books contribute. Prefers the direct two-sided form; falls back
        to complement pairing within the same `bb_event` for single-sided winner tickers."""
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
        direct = self._direct_constituents(ticker)
        if direct is not None:
            return direct
        return self._complement_constituents(ticker)

    def player_for(self, ticker: str) -> str | None:
        """Return the latest non-empty player name seen for `ticker`, or `None`."""
        return self._player_by_tk.get(ticker)

    def ticker_game_keys(self) -> dict[str, str]:
        """Return a shallow copy of the observed `ticker -> bb_event` mapping."""
        return dict(self._tk_event)

    def fair_no_for_legs(self, leg_specs: Iterable) -> float | None:
        """Compute current consensus NO fair for a basket using `candidate.consensus_no_fair`.

        `leg_specs` yields either `(ticker, side)` 2-tuples or objects with `.ticker`/`.side`.
        Returns `None` if any leg is currently unavailable on the tape.
        """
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
