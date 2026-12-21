"""mlb.execution.prophetx.freshness -- Hybrid two-layer freshness policy for ProphetX quoting.

Source policy: PROPHETX-FRESHNESS-NOTEBOOKLM-RULING-2026-12-13.

Safety posture:
- Pure policy module: performs zero network I/O, places zero orders, and holds no mutable
  external state.
- Callers pass immutable `FairObservation` and `RestingQuote` snapshots and enforce
  per-game in-play timeouts (`inplay_per_game_timeout_sec = 30.0`) via per-game
  `stream_last_ts` where available (a single `FairObservation` carries one stream
  timestamp).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from mlb.execution.prophetx.fees import fee_per_payout

REGIME_PREGAME = "pregame"
REGIME_INPLAY = "inplay"
REGIME_CLOSE_BUFFER = "close_buffer"

_LEADER_BOOKS = frozenset({"fd", "pin"})


@dataclass(frozen=True)
class FreshnessConfig:
    """Ruled thresholds for hybrid two-layer entry and resting-quote freshness."""

    pregame_fair_max_age_sec: float = 180.0
    pregame_snapshot_max_age_sec: float = 960.0
    pregame_stream_silence_kill_sec: float = 15.0
    bank_heartbeat_kill_sec: float = 960.0
    close_buffer_min: float = 15.0
    inplay_fair_max_age_sec: float = 15.0
    inplay_global_silence_kill_sec: float = 5.0
    inplay_per_game_timeout_sec: float = 30.0
    drift_pull_pregame: float = 0.010
    drift_pull_inplay: float = 0.015
    edge_buffer_floor_pregame: float = 0.005
    edge_buffer_floor_inplay: float = 0.010
    leader_single_tick_pregame: float = 0.025
    leader_single_tick_inplay: float = 0.035
    multi_book_move: float = 0.015
    multi_book_window_sec: float = 3.0
    multi_book_min_books: int = 2
    quorum_min_books: int = 3
    dispersion_max_pregame: float = 0.040
    dispersion_max_inplay: float = 0.060
    protect_window_min: float | None = None
    protect_fair_jump: float = 0.015
    protect_fair_jump_window_sec: float = 60.0
    protect_leader_jump: float = 0.020


@dataclass(frozen=True)
class BookTick:
    """Single peer book observation contributing to a panel fair."""

    book: str
    prob: float
    tick_ts: float
    tier: int
    weight: float


@dataclass(frozen=True)
class BookMove:
    """Recent signed probability move on a peer book."""

    book: str
    delta: float
    ts: float


@dataclass(frozen=True)
class FairObservation:
    """Immutable snapshot of panel fair inputs and feed health at evaluation time."""

    fair_prob0: float | None
    eval_ts: float
    snapshot_ts: float
    latest_book_tick_ts: float | None
    books: tuple[BookTick, ...]
    n_fresh_books: int
    dispersion_c: float | None
    stream_last_ts: float | None
    bank_last_write_ts: float | None
    mins_to_start: float | None
    started: bool
    clock_stopped: bool = False
    direct_stream: bool = False
    recent_moves: tuple[BookMove, ...] = ()

    @property
    def fair_age_sec(self) -> float | None:
        if self.latest_book_tick_ts is None:
            return None
        return self.eval_ts - self.latest_book_tick_ts

    @property
    def snapshot_age_sec(self) -> float:
        return self.eval_ts - self.snapshot_ts


@dataclass(frozen=True)
class RestingQuote:
    """Metadata captured when a quote pair was placed, used for delta checks."""

    market_id: str
    event_id: str
    fair_prob0_at_quote: float
    target_prob0: float
    target_prob1: float
    quoted_ts: float
    regime: str


@dataclass(frozen=True)
class EntryDecision:
    """Result of evaluating whether a market is fresh enough to enter."""

    allowed: bool
    reason: str
    regime: str


@dataclass(frozen=True)
class RestingDecision:
    """Action for an already-resting quote: HOLD, PULL, or REPRICE."""

    action: str
    reason: str
    details: dict[str, Any] = field(default_factory=dict)


def _is_valid_prob(p: float | None) -> bool:
    if p is None:
        return False
    val = float(p)
    return not math.isnan(val) and (0.0 < val < 1.0)


def _is_leader_book(tick: BookTick) -> bool:
    if tick.book == "px":
        return False
    return tick.tier == 1 or tick.book in _LEADER_BOOKS


def designated_leader(obs: FairObservation) -> BookTick | None:
    """The designated leader book of a panel fair (Q10 logging/protection precondition).

    DESIGNATION RULE: among the observation's quorum books (px excluded -- a
    venue never leads its own fair), the leader is the book whose mid changed
    most recently (max tick_ts = the last change to the mid). Ties break by
    lower tier number (sharper class first), then higher weight, then book
    code ascending, so the designation is deterministic for a given
    observation. Returns None when the observation carries no eligible book.
    """
    eligible = [b for b in obs.books if b.book != "px"]
    if not eligible:
        return None
    return min(eligible, key=lambda b: (-b.tick_ts, b.tier, -b.weight, b.book))


class FreshnessPolicy:
    """Hybrid two-layer freshness policy for entry gating and resting-quote management."""

    def __init__(self, cfg: FreshnessConfig | None = None) -> None:
        self.cfg = cfg if cfg is not None else FreshnessConfig()

    def regime_of(self, obs: FairObservation) -> str:
        """Classify observation into pregame, close_buffer, or inplay."""
        if obs.started:
            return REGIME_INPLAY
        if obs.mins_to_start is not None and 0.0 <= obs.mins_to_start < self.cfg.close_buffer_min:
            return REGIME_CLOSE_BUFFER
        return REGIME_PREGAME

    def _heartbeat_dead(self, obs: FairObservation, regime: str) -> str | None:
        if obs.direct_stream:
            limit = (
                self.cfg.inplay_global_silence_kill_sec
                if regime == REGIME_INPLAY
                else self.cfg.pregame_stream_silence_kill_sec
            )
            if obs.stream_last_ts is None or (obs.eval_ts - obs.stream_last_ts) > limit:
                return "HEARTBEAT_DEAD"
            return None
        if obs.bank_last_write_ts is None or (obs.eval_ts - obs.bank_last_write_ts) > self.cfg.bank_heartbeat_kill_sec:
            return "BANK_HEARTBEAT_DEAD"
        return None

    def _dispersion_wide(self, obs: FairObservation, regime: str) -> bool:
        if obs.dispersion_c is None:
            return False
        cap = self.cfg.dispersion_max_inplay if regime == REGIME_INPLAY else self.cfg.dispersion_max_pregame
        return (obs.dispersion_c / 100.0) > cap

    def _multi_book_velocity(self, moves: tuple[BookMove, ...]) -> bool:
        qualifying = sorted(
            (m for m in moves if abs(m.delta) >= self.cfg.multi_book_move),
            key=lambda m: m.ts,
        )
        if not qualifying:
            return False
        counts: dict[str, int] = {}
        left = 0
        for m in qualifying:
            counts[m.book] = counts.get(m.book, 0) + 1
            while m.ts - qualifying[left].ts > self.cfg.multi_book_window_sec:
                left_book = qualifying[left].book
                counts[left_book] -= 1
                if counts[left_book] == 0:
                    del counts[left_book]
                left += 1
            if len(counts) >= self.cfg.multi_book_min_books:
                return True
        return False

    def evaluate_entry(self, obs: FairObservation) -> EntryDecision:
        """Evaluate whether a fresh entry quote is allowed (first failure wins)."""
        regime = self.regime_of(obs)

        if not _is_valid_prob(obs.fair_prob0):
            return EntryDecision(False, "FAIR_MISSING", regime)

        if regime == REGIME_CLOSE_BUFFER:
            return EntryDecision(False, "INSIDE_CLOSE_BUFFER", regime)

        if regime == REGIME_INPLAY and not obs.direct_stream and not obs.clock_stopped:
            return EntryDecision(False, "INPLAY_NEEDS_DIRECT_STREAM", regime)

        hb_reason = self._heartbeat_dead(obs, regime)
        if hb_reason is not None:
            return EntryDecision(False, hb_reason, regime)

        if regime == REGIME_INPLAY:
            if obs.snapshot_age_sec > self.cfg.inplay_fair_max_age_sec:
                return EntryDecision(False, "STALE_SNAPSHOT", regime)
        else:
            if obs.snapshot_age_sec > self.cfg.pregame_snapshot_max_age_sec:
                return EntryDecision(False, "STALE_SNAPSHOT", regime)
            fair_age = obs.fair_age_sec
            if fair_age is None:
                return EntryDecision(False, "FAIR_AGE_UNKNOWN", regime)
            if fair_age > self.cfg.pregame_fair_max_age_sec:
                return EntryDecision(False, "STALE_FAIR", regime)

        if obs.n_fresh_books < self.cfg.quorum_min_books:
            return EntryDecision(False, "QUORUM_LOST", regime)

        if self._dispersion_wide(obs, regime):
            return EntryDecision(False, "DISPERSION_WIDE", regime)

        return EntryDecision(True, "", regime)

    def evaluate_resting(
        self,
        quoted: RestingQuote,
        quoted_obs: FairObservation,
        current: FairObservation,
    ) -> RestingDecision:
        """Evaluate a resting quote against current conditions (first trigger wins)."""
        regime = self.regime_of(current)

        if not _is_valid_prob(current.fair_prob0):
            return RestingDecision("PULL", "FAIR_MISSING", {"fair_prob0": None})

        hb_reason = self._heartbeat_dead(current, regime)
        if hb_reason is not None:
            if current.direct_stream:
                limit_s = (
                    self.cfg.inplay_global_silence_kill_sec
                    if regime == REGIME_INPLAY
                    else self.cfg.pregame_stream_silence_kill_sec
                )
                stream_age_s = (
                    (current.eval_ts - current.stream_last_ts)
                    if current.stream_last_ts is not None
                    else None
                )
                hb_details: dict[str, Any] = {"stream_age_s": stream_age_s, "limit_s": limit_s}
            else:
                bank_age_s = (
                    (current.eval_ts - current.bank_last_write_ts)
                    if current.bank_last_write_ts is not None
                    else None
                )
                hb_details = {"bank_age_s": bank_age_s, "limit_s": self.cfg.bank_heartbeat_kill_sec}
            return RestingDecision("PULL", hb_reason, hb_details)

        if regime == REGIME_INPLAY and quoted.regime != REGIME_INPLAY:
            return RestingDecision(
                "PULL",
                "REGIME_CHANGE",
                {"from_regime": quoted.regime, "to_regime": regime},
            )
        if regime == REGIME_CLOSE_BUFFER:
            return RestingDecision(
                "PULL",
                "T15_SWEEP",
                {
                    "regime": regime,
                    "mins_to_start": current.mins_to_start,
                    "close_buffer_min": self.cfg.close_buffer_min,
                },
            )

        if current.n_fresh_books < self.cfg.quorum_min_books:
            return RestingDecision(
                "PULL",
                "QUORUM_LOST",
                {
                    "n_fresh_books": current.n_fresh_books,
                    "quorum_min_books": self.cfg.quorum_min_books,
                },
            )
        if self._dispersion_wide(current, regime):
            cap = (
                self.cfg.dispersion_max_inplay
                if regime == REGIME_INPLAY
                else self.cfg.dispersion_max_pregame
            )
            return RestingDecision(
                "PULL",
                "DISPERSION_WIDE",
                {
                    "dispersion_c": current.dispersion_c,
                    "cap_c": cap * 100.0,
                },
            )

        fair0 = float(current.fair_prob0)  # validated above

        if (
            self.cfg.protect_window_min is not None
            and current.mins_to_start is not None
            and current.mins_to_start <= self.cfg.protect_window_min
            and regime == REGIME_PREGAME
        ):
            # Q10 in-window steam protection (paper clock, FALLBACK T-60m window):
            # inside the final window, cancel -- never widen, never reprice -- when
            # the fair jumps >= protect_fair_jump within
            # protect_fair_jump_window_sec of the quote-time observation, or the
            # designated leader sits >= protect_leader_jump ahead of the quorum fair.
            dt = current.eval_ts - quoted_obs.eval_ts
            if (
                dt <= self.cfg.protect_fair_jump_window_sec
                and abs(fair0 - quoted.fair_prob0_at_quote) >= self.cfg.protect_fair_jump
            ):
                return RestingDecision(
                    "PULL",
                    "FAIR_JUMP_PROTECTION",
                    {
                        "delta_fair_c": (fair0 - quoted.fair_prob0_at_quote) * 100.0,
                        "window_s": dt,
                        "threshold_c": self.cfg.protect_fair_jump * 100.0,
                    },
                )
            leader = designated_leader(current)
            if leader is not None and abs(leader.prob - fair0) >= self.cfg.protect_leader_jump:
                return RestingDecision(
                    "PULL",
                    "LEADER_AHEAD_PROTECTION",
                    {
                        "leader_book": leader.book,
                        "leader_prob": leader.prob,
                        "fair_prob0": fair0,
                        "gap_c": abs(leader.prob - fair0) * 100.0,
                        "threshold_c": self.cfg.protect_leader_jump * 100.0,
                    },
                )

        leader_thresh = (
            self.cfg.leader_single_tick_inplay
            if regime == REGIME_INPLAY
            else self.cfg.leader_single_tick_pregame
        )
        quoted_books = {b.book: b for b in quoted_obs.books}
        for tick in current.books:
            if not _is_leader_book(tick):
                continue
            prev = quoted_books.get(tick.book)
            if prev is not None and tick.tick_ts > prev.tick_ts and abs(tick.prob - prev.prob) >= leader_thresh:
                return RestingDecision(
                    "PULL",
                    "LEADER_VELOCITY",
                    {
                        "book": tick.book,
                        "delta_c": abs(tick.prob - prev.prob) * 100.0,
                        "threshold_c": leader_thresh * 100.0,
                    },
                )

        if self._multi_book_velocity(current.recent_moves):
            return RestingDecision(
                "PULL",
                "LEADER_VELOCITY_MULTI",
                {
                    "threshold_c": self.cfg.multi_book_move * 100.0,
                    "window_sec": self.cfg.multi_book_window_sec,
                    "min_books": self.cfg.multi_book_min_books,
                },
            )

        drift_thresh = self.cfg.drift_pull_inplay if regime == REGIME_INPLAY else self.cfg.drift_pull_pregame
        if abs(fair0 - quoted.fair_prob0_at_quote) >= drift_thresh:
            return RestingDecision(
                "REPRICE",
                "FAIR_DRIFT",
                {
                    "delta_fair_c": (fair0 - quoted.fair_prob0_at_quote) * 100.0,
                    "threshold_c": drift_thresh * 100.0,
                },
            )

        edge_floor = (
            self.cfg.edge_buffer_floor_inplay
            if regime == REGIME_INPLAY
            else self.cfg.edge_buffer_floor_pregame
        )
        buffer0 = fair0 - quoted.target_prob0 - fee_per_payout(quoted.target_prob0, "maker")
        buffer1 = (1.0 - fair0) - quoted.target_prob1 - fee_per_payout(quoted.target_prob1, "maker")
        if min(buffer0, buffer1) < edge_floor:
            return RestingDecision(
                "PULL",
                "EDGE_BUFFER",
                {
                    "buffer0_c": buffer0 * 100.0,
                    "buffer1_c": buffer1 * 100.0,
                    "floor_c": edge_floor * 100.0,
                },
            )

        return RestingDecision("HOLD", "")

    def sweep_due(self, obs: FairObservation) -> bool:
        """True when a market quoted pregame must be swept (close buffer or started)."""
        regime = self.regime_of(obs)
        return regime == REGIME_CLOSE_BUFFER or obs.started
