#!/usr/bin/env python3
"""Closing-snapshot capture for the props taker desk — MEASUREMENT
ONLY. This module exists because the Dec 2, 2026 BAND-CLV extraction
(~/workspace/beezy/BAND-CLV-2026-12-02.md) proved the wall-step CLV
prong and the Dec 13 rebounds read ungradeable: no closing touch
exists for any evaluated market. The shared Kalshi props poller only
polls games already in play, so its tape holds zero pre-tip quotes.

The desk itself polls every listed market of every pregame game on
its own ~60s cycle (desk.poll_books, REST orderbook reads). This
tracker rides that existing cycle — no new process, no new polling:

  * desk.evaluate() notes every ticker it evaluates in a cycle
    (ticker, game, scheduled tip, audit ids from the Verification
    Layer, decision refs for FIRE-class / NEAR_MISS rows).
  * Each cycle, the tracker stores the latest poll touch for every
    noted ticker (touches only ever come from cycles where ESPN
    still reported the game "pre" — the desk polls nothing else).
  * When a tracked game leaves the pregame set (ESPN state flips
    off "pre", or the game vanishes from the scoreboard for two
    consecutive cycles), the tracker appends exactly ONE closing
    snapshot per evaluated ticker to closing_snapshots.jsonl, built
    from the last stored touch, and drops the game from tracking.

Flag rules (a snapshot is a gradeable close only when flag ==
"CLOSING"):

  lag = touch_time - scheduled_tip
  lag <= 0            -> CLOSING, basis "at_or_before_scheduled_tip":
                         a pre-tip quote predates any score by
                         construction.
  0 < lag <= GRACE_S  -> CLOSING, basis
                         "polled_while_espn_pre_within_grace": the
                         touch was polled in a cycle where ESPN
                         still reported the game "pre", so no score
                         existed per the feed (delayed-start case);
                         GRACE_S caps the residual ESPN-lag risk.
  lag > GRACE_S       -> STALE_INPLAY, basis "beyond_grace": banked
                         for diagnostics, EXCLUDED from closing use.
  no touch ever       -> NO_TOUCH, basis "no_touch_banked": the
                         market was evaluated but no poll ever
                         returned a book; prices are null.

GRACE_S = 180s (three minutes — the "few minutes" bound from the
build order). Snapshot rows are append-only; snapshot_id
(f"{ticker}@{int(tip_ts)}") is the dedupe key for graders, and the
tracker refuses to re-emit an id already present in the log (so a
lost tracker state file cannot double-bank a close).

This module never touches evaluation, sizing, floors, or the order
path. It reads touches the desk already fetched and appends to its
own log file. All tracker errors are the caller's to swallow: the
desk wraps every tracker call so a failure here can never break a
desk cycle.
"""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

GRACE_S = 180.0
ABSENT_CYCLES_TO_EMIT = 2

FLAG_CLOSING = "CLOSING"
FLAG_STALE = "STALE_INPLAY"
FLAG_NO_TOUCH = "NO_TOUCH"


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def _clean(x):
    """NaN/inf -> None (strict-JSON-safe snapshot rows)."""
    if x is None:
        return None
    try:
        xf = float(x)
    except (TypeError, ValueError):
        return x
    return xf if math.isfinite(xf) else None


def classify(touch_t: float | None, tip_ts: float) -> tuple[str, str]:
    """(flag, flag_basis) for a stored touch against the scheduled
    tip, per the rules in the module docstring."""
    if touch_t is None:
        return FLAG_NO_TOUCH, "no_touch_banked"
    lag = touch_t - tip_ts
    if lag <= 0:
        return FLAG_CLOSING, "at_or_before_scheduled_tip"
    if lag <= GRACE_S:
        return FLAG_CLOSING, "polled_while_espn_pre_within_grace"
    return FLAG_STALE, "beyond_grace_after_scheduled_tip"


class ClosingTracker:
    """Tracks evaluated tickers per game and emits one closing
    snapshot per ticker when the game leaves the pregame set."""

    def __init__(self, out_path: Path, state_path: Path | None = None):
        self.out_path = Path(out_path)
        self.state_path = Path(state_path) if state_path else None
        # game -> {"tip_ts": float, "event": str, "absent": int,
        #          "tickers": {tk: entry}}
        self.games: dict[str, dict] = {}
        self.emitted_ids: set[str] = set()
        self._load_emitted_ids()
        self.load_state()

    # -- persistence ---------------------------------------------------
    def _load_emitted_ids(self) -> None:
        if not self.out_path.exists():
            return
        try:
            with open(self.out_path, encoding="utf-8") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    sid = r.get("snapshot_id")
                    if sid:
                        self.emitted_ids.add(sid)
        except Exception:
            pass

    def load_state(self) -> None:
        if not self.state_path or not self.state_path.exists():
            return
        try:
            raw = json.loads(self.state_path.read_text())
        except Exception:
            return
        if isinstance(raw, dict):
            self.games = raw.get("games") or {}

    def save_state(self) -> None:
        if not self.state_path:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"games": self.games}))
        tmp.replace(self.state_path)

    # -- tracking --------------------------------------------------------
    def note_evaluated(self, *, game: str, event: str, tip_ts: float | None,
                       ticker: str, player: str | None, strike,
                       audit_ids=(), decision_refs=(), touch: dict | None = None,
                       now: float) -> None:
        """Record one evaluated ticker for this cycle. `touch` is the
        desk poll touch for the ticker this cycle (or None). Only the
        freshest touch is kept. Markets without a known tip cannot be
        scheduled against a close and are skipped."""
        if not game or not ticker or not tip_ts:
            return
        g = self.games.setdefault(game, {"tip_ts": float(tip_ts),
                                         "event": event, "absent": 0,
                                         "tickers": {}})
        g["absent"] = 0
        e = g["tickers"].setdefault(ticker, {
            "player": player, "strike": strike, "audit_ids": [],
            "decision_refs": [], "sides": [], "n_evaluations": 0,
            "first_evaluated_ts": now, "last_evaluated_ts": now,
            "last_touch": None})
        e["n_evaluations"] += 1
        e["last_evaluated_ts"] = now
        if player and not e.get("player"):
            e["player"] = player
        for aid in audit_ids:
            if aid and aid not in e["audit_ids"]:
                e["audit_ids"].append(aid)
        for ref in decision_refs:
            side = ref.get("side")
            if side and side not in e["sides"]:
                e["sides"].append(side)
            e["decision_refs"].append(ref)
        if touch is not None:
            lt = e.get("last_touch")
            if lt is None or float(touch.get("t", 0)) >= float(lt.get("t", 0)):
                e["last_touch"] = {
                    "t": float(touch.get("t", now)),
                    "yes_bid": _clean(touch.get("yes_bid")),
                    "yes_ask": _clean(touch.get("yes_ask")),
                    "d_yes": _clean(touch.get("d_yes")),
                    "d_no": _clean(touch.get("d_no")),
                    "status": touch.get("status"),
                    "floor_strike": _clean(touch.get("floor_strike")),
                    "player": touch.get("player") or player,
                }

    # -- emission ----------------------------------------------------------
    def _snapshot_row(self, game: str, g: dict, ticker: str, e: dict,
                      now: float) -> dict:
        tip_ts = float(g["tip_ts"])
        lt = e.get("last_touch") or {}
        touch_t = lt.get("t")
        flag, basis = classify(touch_t, tip_ts)
        yb, ya = lt.get("yes_bid"), lt.get("yes_ask")
        no_bid = (1.0 - ya) if ya is not None else None
        no_ask = (1.0 - yb) if yb is not None else None
        d_yes, d_no = lt.get("d_yes"), lt.get("d_no")
        return {
            "kind": "closing_snapshot",
            "snapshot_id": f"{ticker}@{int(tip_ts)}",
            "ticker": ticker,
            "event": g.get("event"),
            "game": game,
            "player": e.get("player") or lt.get("player"),
            "strike": e.get("strike", lt.get("floor_strike")),
            "scheduled_tip_ts": tip_ts,
            "scheduled_tip_iso": _iso(tip_ts),
            "snapshot_ts": touch_t,
            "snapshot_ts_iso": _iso(touch_t) if touch_t else None,
            "snapshot_lag_s": (round(touch_t - tip_ts, 1)
                               if touch_t is not None else None),
            "yes_bid": yb,
            "yes_ask": ya,
            "no_bid": _clean(no_bid),
            "no_ask": _clean(no_ask),
            "depth_at_yes_ask_cts": d_yes,
            "depth_at_no_ask_cts": d_no,
            "depth_at_yes_ask_usd": (_clean(d_yes * ya)
                                     if d_yes is not None and ya is not None
                                     else None),
            "depth_at_no_ask_usd": (_clean(d_no * no_ask)
                                    if d_no is not None and no_ask is not None
                                    else None),
            "market_status_at_touch": lt.get("status"),
            "source": "desk_poll_rest",
            "flag": flag,
            "flag_basis": basis,
            "grace_s": GRACE_S,
            "audit_ids": list(e.get("audit_ids") or []),
            "decision_refs": list(e.get("decision_refs") or []),
            "sides_evaluated": list(e.get("sides") or []),
            "n_evaluations": e.get("n_evaluations", 0),
            "emitted_ts": now,
            "emitted_ts_iso": _iso(now),
        }

    def emit_for_departed(self, game_states: dict[str, str | None],
                          now: float) -> list[dict]:
        """Emit snapshots for tracked games that have left the
        pregame set. `game_states` maps every game code seen this
        cycle to its ESPN state; a tracked game missing from the map
        counts as absent and emits after ABSENT_CYCLES_TO_EMIT
        consecutive absences (a single missed ESPN fetch must not
        force an early close). Returns the rows appended."""
        emitted: list[dict] = []
        for game in list(self.games):
            g = self.games[game]
            state = game_states.get(game)
            if state == "pre":
                g["absent"] = 0
                continue
            if state is None:
                g["absent"] = int(g.get("absent", 0)) + 1
                if g["absent"] < ABSENT_CYCLES_TO_EMIT:
                    continue
            rows = []
            for ticker, e in g["tickers"].items():
                row = self._snapshot_row(game, g, ticker, e, now)
                if row["snapshot_id"] in self.emitted_ids:
                    continue
                rows.append(row)
            if rows:
                with open(self.out_path, "a", encoding="utf-8") as f:
                    for row in rows:
                        f.write(json.dumps(row) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                for row in rows:
                    self.emitted_ids.add(row["snapshot_id"])
                emitted.extend(rows)
            del self.games[game]
        return emitted
