#!/usr/bin/env python3
"""OPS-87 Trim 1 — fast-cadence SHADOW desk (Dec 7, 2026).

Luc approved the build Dec 7, 2026 with the explicit shape SHADOW
FIRST. This process runs the desk's exact decision code
(desk.Desk.evaluate, desk_core, witness, verification — untouched)
on a much faster price cadence, and writes EVERYTHING to its own
shadow_fastcad/ directory: shadow books tape, shadow decisions,
shadow state, shadow verification audit, shadow log. It submits
nothing (the desk holds no credentials and calls only public GET
endpoints), and it never writes to a live path: every desk module
path global is rebound to the shadow directory before the Desk is
constructed, and verification.append_audit is wrapped to the
shadow audit file.

What changes vs the live desk (the ONLY things that change):
  1. Book polling is concurrent (a small thread pool, one session
     per worker) instead of sequential with a 0.25 s pace sleep.
     A sequential round over ~273 tickers takes ~78 s of work; the
     pool finishes a round in ~10 s at the measured ~0.4 s median
     fetch latency through the egress proxy.
  2. Each touch is stamped with its own fetch-completion time.
     The live poll stamps every touch with the poll START time, so
     book_age_s at evaluation is the whole poll duration for every
     ticker; per-fetch stamps make book_age_s the true age.
  3. The tape heartbeat is HEARTBEAT_S (default 25 s) instead of
     120 s, and the decision round repeats on a ROUND_S period
     (default 25 s) instead of the ~138 s cycle (60 s fixed sleep
     plus ~78 s of sequential poll work).

Why 25 s: the budget (KALSHI-LATENCY-BUDGET-2026-12-07.md) puts the
trim target at a 15-30 s heartbeat. At 25 s the sustained Kalshi
request rate is ~273/25 ≈ 11 fetches/s (the live desk adds ~2/s;
fetch_orderbook already backs off on 429), while a 15 s round
would push ~18/s for roughly 5 s less price age, and 30 s saves
little volume against 25 s. Expected effect: median book age at
decision from 95.5 s to roughly the half-round plus evaluation lag
(~10-15 s).

What does NOT change: probabilities are loaded read-only (the
shadow never generates, regenerates, or builds probability files —
those write into shared live directories); the two-ping/witness
rules, the BestBook panel as sole witness, the wall band, sizing,
exposure caps, cooldowns, and every integrity invariant are the
desk's own code running unmodified. The closing-snapshot hook is
disabled in shadow (it is measurement-only logging; nothing reads
it back into decisions).

The shadow stops on its own after --duration-s or when the stop
file appears; cutover to the live desk is a separate owner call.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

DESK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

import desk as desk_mod  # noqa: E402
import verification as V  # noqa: E402

SHADOW_DIR = DESK_DIR / "shadow_fastcad"
STOP_PATH = SHADOW_DIR / "STOP"

DEFAULT_HEARTBEAT_S = 25.0
DEFAULT_ROUND_S = 25.0
DEFAULT_WORKERS = 10
GAMES_CACHE_S = 60.0


def shadow_paths(base: Path = SHADOW_DIR) -> dict[str, Path]:
    return {
        "books": base / "books.jsonl",
        "decisions": base / "decisions.jsonl",
        "state": base / "state" / "desk_state.json",
        "log": base / "desk.log",
        "audit": base / "verification_audit.jsonl",
        "closing": base / "closing_snapshots.jsonl",
        "closing_state": base / "state" / "closing_tracker.json",
        "manifest": base / "manifest.json",
    }


def install_shadow_bindings(base: Path = SHADOW_DIR) -> dict[str, Path]:
    """Rebind every desk-module path global to the shadow directory
    and wrap the verification audit append to the shadow audit file.
    Must run BEFORE desk_mod.Desk() is constructed. Returns the
    shadow path map. Nothing here touches a live file."""
    paths = shadow_paths(base)
    base.mkdir(parents=True, exist_ok=True)
    (base / "state").mkdir(parents=True, exist_ok=True)
    desk_mod.BOOKS_PATH = paths["books"]
    desk_mod.DECISIONS_PATH = paths["decisions"]
    desk_mod.STATE_PATH = paths["state"]
    desk_mod.LOG_PATH = paths["log"]
    desk_mod.CLOSING_PATH = paths["closing"]
    desk_mod.CLOSING_STATE_PATH = paths["closing_state"]
    orig_append_audit = V.append_audit

    def shadow_append_audit(snapshot: dict) -> None:
        orig_append_audit(snapshot, paths["audit"])

    V.append_audit = shadow_append_audit
    return paths


class FastCadenceDesk(desk_mod.Desk):
    """desk.Desk with a concurrent, per-fetch-stamped book poll, a
    short tape heartbeat, and load-only probability handling. All
    decision logic is inherited unmodified."""

    def __init__(self, heartbeat_s: float = DEFAULT_HEARTBEAT_S,
                 workers: int = DEFAULT_WORKERS) -> None:
        super().__init__()
        # Closing-snapshot noting is measurement-only logging in the
        # live desk; the shadow keeps its files fully separate and
        # skips it (nothing reads it back into decisions).
        self.closing = None
        self.heartbeat_s = float(heartbeat_s)
        self.workers = int(workers)
        self._tls = threading.local()
        self._games_cache: tuple[float, dict] | None = None
        self.round_stats: dict = {}

    # -- probabilities: LOAD ONLY ----------------------------------
    # The live maybe_build_probs can generate live-model rows,
    # regenerate them (writes into the shared LIVE_PROBS_DIR), and
    # subprocess probabilities.py. The shadow must never write into
    # shared probability directories, so it only loads what already
    # exists, via the desk's own read-only loaders.
    def maybe_build_probs(self, slate_dates: set[str]) -> None:
        for day in sorted(slate_dates):
            path = desk_mod.DESK_DIR / "probs" / f"probabilities_{day}.jsonl"
            if path.exists():
                if self.prob_source.get(day) != "validated":
                    self.probs[day] = [json.loads(l) for l in open(path)]
                    self.prob_source[day] = "validated"
                continue
            if self._load_live_model_probs(day):
                continue
            self._load_bridge_probs(day)

    # -- book polling: concurrent, per-fetch stamps -----------------
    def _worker_session(self):
        sess = getattr(self._tls, "sess", None)
        if sess is None:
            import requests
            sess = requests.Session()
            sess.headers["User-Agent"] = desk_mod.UA_KALSHI
            self._tls.sess = sess
        return sess

    def poll_books(self, events: dict[str, str]) -> dict[str, dict]:
        """Same contract as desk.Desk.poll_books (returns the latest
        touch per ticker, appends tape rows on change + heartbeat),
        but fetches run concurrently and every touch/tape row is
        stamped with its own fetch-completion time."""
        jobs: list[tuple[str, str, dict]] = []
        for ev_tk, game in events.items():
            for m in self.markets_for(ev_tk):
                tk = m.get("ticker")
                if tk:
                    jobs.append((tk, ev_tk, game, m))

        def fetch_one(job):
            tk, ev_tk, game, m = job
            ob = desk_mod.fetch_orderbook(self._worker_session(), tk)
            return tk, ev_tk, game, m, ob, time.time()

        touches: dict[str, dict] = {}
        rows = []
        failures = 0
        if jobs:
            with ThreadPoolExecutor(max_workers=self.workers) as pool:
                results = list(pool.map(fetch_one, jobs))
        else:
            results = []
        for tk, ev_tk, game, m, ob, fetched_at in results:
            if ob is None:
                failures += 1
                continue
            yb, ya, d_yes, d_no = desk_mod.book_touch(ob)
            touch = {"yes_bid": yb, "yes_ask": ya, "d_yes": d_yes,
                     "d_no": d_no, "t": fetched_at,
                     "floor_strike": float(m.get("floor_strike") or 0),
                     "player": desk_mod.kalshi_player_name(
                         m.get("yes_sub_title")),
                     "game": game, "event": ev_tk,
                     "status": m.get("status")}
            touches[tk] = touch
            prev = self.last_book.get(tk)
            changed = (prev is None or prev["yes_bid"] != yb
                       or prev["yes_ask"] != ya or prev["d_yes"] != d_yes
                       or prev["d_no"] != d_no)
            if changed or prev is None or \
                    fetched_at - prev.get("t", 0) >= self.heartbeat_s:
                rows.append({
                    "t": fetched_at,
                    "ts": datetime.fromtimestamp(
                        fetched_at, timezone.utc).isoformat(),
                    "tk": tk, "ev": ev_tk, "game": game,
                    "player": touch["player"],
                    "floor_strike": touch["floor_strike"],
                    "ob": ob})
                self.last_book[tk] = touch
        if rows:
            with open(desk_mod.BOOKS_PATH, "a", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
        self.round_stats = {
            "jobs": len(jobs), "fetched": len(touches),
            "failures": failures, "tape_rows": len(rows)}
        return touches

    # -- cycle: the desk cycle with a 60 s ESPN games cache --------
    # (a 25 s round would otherwise hit the ESPN scoreboard 3x per
    # round; game states change on a slower clock than prices).
    def cycle(self) -> None:
        orig = desk_mod.espn_pregame_games

        def cached_games():
            now = time.time()
            if self._games_cache is not None and \
                    now - self._games_cache[0] < GAMES_CACHE_S:
                return self._games_cache[1]
            games = orig()
            self._games_cache = (now, games)
            return games

        desk_mod.espn_pregame_games = cached_games
        try:
            super().cycle()
        finally:
            desk_mod.espn_pregame_games = orig


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--heartbeat-s", type=float, default=DEFAULT_HEARTBEAT_S)
    ap.add_argument("--round-s", type=float, default=DEFAULT_ROUND_S)
    ap.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    ap.add_argument("--duration-s", type=float, default=5400.0)
    ap.add_argument("--out-dir", type=str, default=str(SHADOW_DIR))
    args = ap.parse_args()

    base = Path(args.out_dir)
    paths = install_shadow_bindings(base)
    desk = FastCadenceDesk(heartbeat_s=args.heartbeat_s,
                           workers=args.workers)
    started = time.time()
    manifest = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "heartbeat_s": args.heartbeat_s, "round_s": args.round_s,
        "workers": args.workers, "duration_s": args.duration_s,
        "live_heartbeat_s": desk_mod.HEARTBEAT_S,
        "live_cycle_sleep_s": desk_mod.CYCLE_SLEEP_S,
        "paths": {k: str(v) for k, v in paths.items()},
    }
    paths["manifest"].write_text(json.dumps(manifest, indent=1))
    desk_mod.log(f"fast-cadence shadow start; heartbeat={args.heartbeat_s}s "
                 f"round={args.round_s}s workers={args.workers} "
                 f"duration={args.duration_s}s")
    stop_path = base / "STOP"
    rounds = 0
    while True:
        if stop_path.exists():
            desk_mod.log("fast-cadence shadow: stop file seen; exiting")
            return 0
        if time.time() - started >= args.duration_s:
            desk_mod.log("fast-cadence shadow: duration reached; exiting")
            return 0
        t0 = time.time()
        try:
            desk.cycle()
        except Exception as exc:
            desk_mod.log(f"fast-cadence shadow cycle error: "
                         f"{type(exc).__name__} {exc}")
        elapsed = time.time() - t0
        rounds += 1
        desk_mod.log(f"fast-cadence round {rounds}: elapsed={elapsed:.1f}s "
                     f"stats={desk.round_stats}")
        wait = args.round_s - elapsed
        if wait > 0:
            # Sleep in short slices so a stop file is honored fast.
            end = time.time() + wait
            while time.time() < end:
                if stop_path.exists():
                    desk_mod.log("fast-cadence shadow: stop file seen; "
                                 "exiting")
                    return 0
                time.sleep(min(1.0, end - time.time()))


if __name__ == "__main__":
    raise SystemExit(main())
