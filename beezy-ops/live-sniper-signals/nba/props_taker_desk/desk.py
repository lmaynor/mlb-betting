#!/usr/bin/env python3
"""Kalshi NBA prop singles TAKER desk — SHADOW ONLY. No orders, ever:
this process holds no credentials and calls only public GET endpoints.

Loop (mirrors the fleet's capture-class processes):
  1. Discover upcoming slates from the ESPN scoreboard (pregame only)
     and build event tickers for ADMITTED families (desk_core.FAMILIES).
  2. Bank pregame books for every listed market in those events to
     props_taker_books.jsonl (rows on change + 120s heartbeat). This
     tape is the desk's own, so every future slate is replayable at
     full book granularity — the gap that forced tonight's validation
     replay onto hourly candlesticks.
  3. Probabilities: when a slate's BettingPros daily file has landed
     (it lands ~13:02Z the day AFTER the slate), build the desk
     probability file via probabilities.py. Until then the slate is
     book-banked only and decisions are produced by replay.py after
     the fact. The loop checks every cycle, so if a pregame
     probability source ever lands, live decisions flow with no core
     change.
  4. Evaluate every (player, strike, side) with a fresh book against
     desk_core.evaluate_contract; enforce group/day exposure caps and
     the refire cooldown; append FIRE-class and NEAR_MISS rows to
     shadow_decisions.jsonl plus one PASS summary row per cycle.

State persists in state/desk_state.json (exposure + cooldowns survive
restarts). No hard stop: the original 2026-12-16T08:00Z stop was carved
out by the owner on Dec 3, 2026 (OPS-42 canary carve-out); the canary
runs until the owner sets a new stop.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

DESK_DIR = Path(__file__).resolve().parent
NBA_DIR = DESK_DIR.parent
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

import desk_core  # noqa: E402
import espn_discovery  # noqa: E402
import panel_log  # noqa: E402  (OPS-100: per-cycle panel log)
import closing_snapshot as CS  # noqa: E402
import verification as V  # noqa: E402
import witness as W  # noqa: E402
import reboot_window  # noqa: E402  (OPS-79: reboot-window flag)
import canary_sizing  # noqa: E402  (order_path, via verification's path setup)
from mlb_core.data.player_names import norm_name  # noqa: E402
from modeling.build1 import rebounds_shadow as RS  # noqa: E402

BOOKS_PATH = DESK_DIR / "props_taker_books.jsonl"
DECISIONS_PATH = DESK_DIR / "shadow_decisions.jsonl"
CLOSING_PATH = DESK_DIR / "closing_snapshots.jsonl"
CLOSING_STATE_PATH = DESK_DIR / "state" / "closing_tracker.json"
LOG_PATH = DESK_DIR / "props_taker_desk.log"
STATE_PATH = DESK_DIR / "state" / "desk_state.json"
DONE_PATH = DESK_DIR / "props_taker_desk.done"
# Carve-out (owner decision, Dec 3, 2026, OPS-42): the canary's Dec 16
# hard stop is removed; HARD_STOP stays None until the owner sets a new
# stop. The Dec 13 rebounds read is the natural review point.
HARD_STOP = None
KALSHI_BASE = "https://api.elections.kalshi.com/trade-api/v2"
UA_KALSHI = "Beezy Research (beezy.fyi; research@beezy.fyi)"
UA_ESPN = "beezy-props-taker-desk/0.1"  # ESPN 403s on UAs containing "@"
POLL_PACE_S = 0.25
HEARTBEAT_S = 120.0
CYCLE_SLEEP_S = 60.0
MARKETS_REFRESH_S = 1800.0
PROB_ATTEMPT_GAP_S = 3600.0
# Canary live-model probabilities (Luc's decision, Dec 2, 2026): the
# desk's same-day probability source is OUR OWN MODEL (MOD-REB-v2 via
# the props_canary pregame generator), not the bridge and not the
# next-day panel. The validated panel keeps its exact role for
# next-morning replay and, via the canary witness grader, becomes a
# graded witness of the live rows. The bridge stays NOT ADMITTED.
CANARY_DIR = NBA_DIR / "props_canary"
LIVE_PROBS_DIR = CANARY_DIR / "live_probs"
LIVE_GENERATOR = CANARY_DIR / "pregame_generator.py"
# Pregame regeneration (owner decision Dec 4, 2026, OPS-42; see
# props_canary/PRE-GAME-REGEN-2026-12-04.md). The first-generation
# freeze documented by the race-eve check meant a slate's served
# rows never reflected news after its first generation, above all
# the official injury report. The desk now regenerates a slate
# inside the pregame window: PRIMARY trigger — a slate-dated
# official injury report banks after the latest computation was
# generated (the bank is the same one the generator reads, selected
# the same way); BACKSTOP — one regeneration inside the final
# REGEN_LEAD_S before the slate's first tip if none has happened
# and the served computation is at least REGEN_ATTEMPT_GAP_S old.
# Generation timing only: the regeneration is the same generator,
# strictly causal by its own construction, and the desk replaces
# the live file only with a verified, strictly-later computation
# (see _install_regen_rows). Nothing about pricing, sizing, caps,
# the witness, or order logic changes.
REGEN_LEAD_S = 7200.0
REGEN_ATTEMPT_GAP_S = 1800.0
REGEN_STAGING_DIR = LIVE_PROBS_DIR / "regen_staging"
INJURY_OFFICIAL_DIR = DESK_DIR / "cache" / "injuries" / "NBA" / \
    "injuries" / "official"

PHI_TABLE = RS.load_frozen_model_artifact(
    "/home/hatch/workspace/mlb-betting-modeling/docs/analysis/"
    "modeling_build1/rebounds_shadow_model_20261128.json")["phi_table"]


def _panel_cursor_snapshot() -> dict | None:
    """The witness tape cursor's state for the OPS-100 panel log:
    byte lag vs the tape file, cached/seeded row counts, cumulative
    counters. None when the cursor is unavailable (the log record
    then simply lacks the block)."""
    try:
        import tape_cursor as _tc
        return _tc.snapshot(
            W.BESTBOOK_TAPE,
            desk_core.FAMILIES["KXNBAREB"]["market_bestbook"],
            W.TAIL_BYTES, (b'"bestbook"',))
    except Exception:
        return None


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat()} {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def espn_pregame_games(days_ahead: int = 2) -> dict[str, dict]:
    """{game_code: {state, start_ts, date}} for ESPN games not yet tipped."""
    out: dict[str, dict] = {}
    # ESPN keys scoreboards to US/Eastern dates, not UTC dates: a game
    # tipping after 00:00Z sits on the prior ET date's board. Anchoring
    # the query window to the ET date (espn_discovery.query_dates)
    # keeps late games in discovery until their actual tips; a UTC
    # window dropped them at UTC rollover, hours before tip.
    for d in espn_discovery.query_dates(datetime.now(timezone.utc),
                                        days_ahead):
        try:
            r = requests.get(
                "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard",
                params={"dates": d.strftime("%Y%m%d")},
                headers={"User-Agent": UA_ESPN}, timeout=20)
            r.raise_for_status()
            data = r.json()
        except Exception:
            continue
        for ev in data.get("events") or []:
            try:
                comp = (ev.get("competitions") or [{}])[0]
                teams = {c.get("homeAway"): (c.get("team") or {}).get("abbreviation")
                         for c in comp.get("competitors") or []}
                state = ((ev.get("status") or {}).get("type") or {}).get("state")
                start = datetime.fromisoformat(str(ev.get("date")).replace("Z", "+00:00"))
                code = f"{teams.get('away')}{teams.get('home')}"
                # Slate date = US/Eastern date (BettingPros file dates
                # and Kalshi event tickers both key on it).
                from zoneinfo import ZoneInfo
                et_date = start.astimezone(ZoneInfo("America/New_York")).date().isoformat()
                out[code] = {"state": state, "start_ts": start.timestamp(),
                             "date": et_date, "espn_id": ev.get("id"),
                             "away": teams.get("away"),
                             "home": teams.get("home")}
            except Exception:
                continue
    return out


def fetch_orderbook(sess: requests.Session, ticker: str) -> dict | None:
    for attempt in range(3):
        try:
            r = sess.get(f"{KALSHI_BASE}/markets/{ticker}/orderbook", timeout=15)
            if r.status_code == 429:
                time.sleep(2.0 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json().get("orderbook_fp") or {}
        except Exception:
            time.sleep(0.5)
    return None


def kalshi_player_name(sub_title: str | None) -> str:
    """Kalshi yes_sub_title is 'Player Name: 4+' — the player is the
    part before the colon. (Without this split the desk's player
    matching can never hit: norm_name('Coby White: 4+') carries the
    strike digits. Latent until same-day bridge probabilities made
    the live loop evaluable for the first time, Nov 30, 2026.)"""
    return (sub_title or "").split(":")[0].strip()


def book_touch(ob: dict) -> tuple[float, float, float, float]:
    """(yes_bid, yes_ask, depth_at_yes_ask, depth_at_no_ask) from
    orderbook_fp resting bids (stage0_audit semantics)."""
    def best(levels):
        vals = [(float(p), float(q)) for p, q in (levels or []) if float(q) > 0]
        return max(vals) if vals else (float("nan"), 0.0)
    yb, yb_q = best(ob.get("yes_dollars"))
    nb, nb_q = best(ob.get("no_dollars"))
    yes_bid = yb if math.isfinite(yb) else float("nan")
    yes_ask = (1.0 - nb) if math.isfinite(nb) else float("nan")
    return yes_bid, yes_ask, nb_q, yb_q


class Desk:
    def __init__(self) -> None:
        self.sess = requests.Session()
        self.sess.headers["User-Agent"] = UA_KALSHI
        self.client = RS.KalshiPublicClient()
        self.markets_cache: dict[str, tuple[float, list[dict]]] = {}
        self.last_book: dict[str, dict] = {}
        self.probs: dict[str, list[dict]] = {}
        self.prob_source: dict[str, str] = {}
        self.bridge_mtime: dict[str, float] = {}
        self.live_mtime: dict[str, float] = {}
        self.live_attempt: dict[str, float] = {}
        self.prob_attempt: dict[str, float] = {}
        self.regen_attempt: dict[str, float] = {}
        self.injury_bank_cache: dict[str, tuple] = {}
        self.live_summary_cache: dict[str, tuple] = {}
        self.state = self._load_state()
        # Closing-snapshot capture (measurement only; see
        # closing_snapshot.py). Defensive: a tracker failure must
        # never take the desk down, so construction is wrapped and
        # every later call is guarded on self.closing being None.
        self._cycle_eval: dict[str, dict] = {}
        try:
            self.closing: CS.ClosingTracker | None = CS.ClosingTracker(
                CLOSING_PATH, CLOSING_STATE_PATH)
        except Exception as exc:
            self.closing = None
            log(f"closing snapshot tracker disabled: {type(exc).__name__} {exc}")

    def _load_state(self) -> dict:
        if STATE_PATH.exists():
            try:
                return json.loads(STATE_PATH.read_text())
            except Exception:
                pass
        return {"exposure": {}, "last_fire": {}}

    def _save_state(self) -> None:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state))
        tmp.replace(STATE_PATH)

    # -- probabilities ------------------------------------------------------
    def _load_bridge_probs(self, day: str) -> bool:
        """Same-day probabilities from the bridge's banked rows
        (bridge/banked/bridge_probabilities_<day>.jsonl). Per
        player-game, the LAST computation strictly before that
        game's tip — the admission test's consumption rule. Paper
        only: the bridge is an unadmitted input path until the
        Dec 1/2 verdicts, and every decision row is stamped
        prob_source='bridge' so the eras never blur."""
        bpath = DESK_DIR / "bridge" / "banked" / f"bridge_probabilities_{day}.jsonl"
        if not bpath.exists():
            return False
        try:
            mtime = bpath.stat().st_mtime
        except Exception:
            return False
        if self.prob_source.get(day) == "bridge" and \
                self.bridge_mtime.get(day) == mtime:
            return True
        best: dict[tuple, dict] = {}
        try:
            rows = [json.loads(l) for l in open(bpath)]
        except Exception:
            return False
        for r in rows:
            try:
                tip = datetime.fromisoformat(
                    str(r["tip_utc"]).replace("Z", "+00:00")).timestamp()
                comp = datetime.fromisoformat(
                    str(r["computed_utc"]).replace("Z", "+00:00")).timestamp()
            except Exception:
                continue
            if comp >= tip:
                continue  # never consume a post-tip computation
            key = (r.get("kalshi_event"), r.get("native_id"))
            cur = best.get(key)
            if cur is None or comp > cur[0]:
                best[key] = (comp, r)
        picked = [v[1] for v in best.values()]
        if not picked:
            return False
        self.probs[day] = picked
        self.prob_source[day] = "bridge"
        self.bridge_mtime[day] = mtime
        log(f"probabilities {day}: loaded {len(picked)} bridge rows "
            f"(same-day, unadmitted path; paper only)")
        return True

    def _load_live_model_probs(self, day: str) -> bool:
        """Same-day probabilities from OUR OWN MODEL: the props_canary
        pregame generator's banked rows
        (props_canary/live_probs/probabilities_live_<day>.jsonl).
        Same consumption rule as the bridge loader: per player-game,
        the LAST computation strictly before that game's tip; a
        post-tip computation is never consumed. Rows carry
        prob_source='live_model' and their own calibrated strike
        curve (desk_core consumes it via strike_probs). This is the
        desk's same-day source by Luc's Dec 2, 2026 decision; the
        validated panel remains the next-morning replay source and
        the witness the live rows are graded against."""
        lpath = LIVE_PROBS_DIR / f"probabilities_live_{day}.jsonl"
        if not lpath.exists():
            return False
        try:
            mtime = lpath.stat().st_mtime
        except Exception:
            return False
        if self.prob_source.get(day) == "live_model" and \
                self.live_mtime.get(day) == mtime:
            return True
        best: dict[tuple, dict] = {}
        try:
            rows = [json.loads(l) for l in open(lpath)]
        except Exception:
            return False
        for r in rows:
            try:
                tip = datetime.fromisoformat(
                    str(r["tip_utc"]).replace("Z", "+00:00")).timestamp()
                comp = datetime.fromisoformat(
                    str(r["computed_utc"]).replace("Z", "+00:00")).timestamp()
            except Exception:
                continue
            if comp >= tip:
                continue  # never consume a post-tip computation
            key = (r.get("kalshi_event"), r.get("native_id"))
            cur = best.get(key)
            if cur is None or comp > cur[0]:
                best[key] = (comp, r)
        picked = [v[1] for v in best.values()]
        if not picked:
            return False
        self.probs[day] = picked
        self.prob_source[day] = "live_model"
        self.live_mtime[day] = mtime
        log(f"probabilities {day}: loaded {len(picked)} live-model rows "
            f"(MOD-REB-v2 pregame generator; same-day source)")
        return True

    def _maybe_generate_live_probs(self, day: str, now: float) -> None:
        """Trigger the pregame generator for a same-day or future
        slate that has no live rows yet (throttled like the panel
        build). Past slates are never generated: their era is the
        validated replay."""
        from zoneinfo import ZoneInfo
        today_et = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
        if day < today_et:
            return
        if now - self.live_attempt.get(day, 0) < PROB_ATTEMPT_GAP_S:
            return
        self.live_attempt[day] = now
        log(f"probabilities: generating live-model rows for {day} "
            f"(pregame generator)")
        try:
            r = subprocess.run(
                [sys.executable, str(LIVE_GENERATOR), "--date", day,
                 "--live-markets"],
                capture_output=True, text=True, timeout=1800)
            tail = (r.stdout or "").strip().splitlines()[-1:] or \
                (r.stderr or "").strip().splitlines()[-1:]
            log(f"live-model {day}: rc={r.returncode} {tail}")
        except Exception as exc:
            log(f"live-model {day}: generation error "
                f"{type(exc).__name__} {exc}")

    # -- pregame regeneration (OPS-42, Dec 4, 2026) -------------------------
    def _banked_injury_ts(self, day: str) -> str | None:
        """Newest slate-dated official injury report banked for
        `day`, replicating pregame_generator.load_injury_status's
        selection exactly (bank dirs for `day` and `day`+1, rows
        whose game_date is the slate date, max report_ts_et). The
        scan is cached on the dirs' file sets, so a cycle pays for
        it only when a new report file lands."""
        import csv
        from datetime import date, timedelta
        try:
            d0 = date.fromisoformat(day)
        except Exception:
            return None
        files: list[Path] = []
        key_parts: list[tuple] = []
        for delta in (0, 1):
            ddir = INJURY_OFFICIAL_DIR / \
                (d0 + timedelta(days=delta)).isoformat()
            if not ddir.is_dir():
                continue
            for p in sorted(ddir.glob("report_*.csv")):
                try:
                    st = p.stat()
                except Exception:
                    continue
                key_parts.append((str(p), st.st_mtime, st.st_size))
                files.append(p)
        key = tuple(key_parts)
        cached = self.injury_bank_cache.get(day)
        if cached is not None and cached[0] == key:
            return cached[1]
        best: str | None = None
        for p in files:
            try:
                with open(p, newline="") as fh:
                    for row in csv.DictReader(fh):
                        if row.get("game_date") != day:
                            continue
                        ts = row.get("report_ts_et") or ""
                        if ts and (best is None or ts > best):
                            best = ts
            except Exception:
                continue
        self.injury_bank_cache[day] = (key, best)
        return best

    def _live_summary(self, day: str) -> dict:
        """The generator summary of the slate's latest computation
        (live_probs/summary_live_<day>.json), cached on mtime. The
        desk's own regen stamp lives in this file after a
        regeneration (see _install_regen_rows)."""
        spath = LIVE_PROBS_DIR / f"summary_live_{day}.json"
        try:
            mtime = spath.stat().st_mtime
        except Exception:
            return {}
        cached = self.live_summary_cache.get(day)
        if cached is not None and cached[0] == mtime:
            return cached[1]
        try:
            s = json.loads(spath.read_text())
        except Exception:
            s = {}
        self.live_summary_cache[day] = (mtime, s)
        return s

    @staticmethod
    def _row_ts(row: dict, field: str) -> float:
        try:
            return datetime.fromisoformat(
                str(row[field]).replace("Z", "+00:00")).timestamp()
        except Exception:
            return 0.0

    def _maybe_regenerate_live_probs(self, day: str, now: float) -> None:
        """Decide whether a pregame regeneration is due for a slate
        whose live rows are already loaded, and run it. Hard limits:
        today/future slates only, never at or after the slate's
        FIRST tip (a regeneration is a whole-slate computation, so
        the slate-level cutoff is the conservative reading of the
        per-game rule; the loader separately never consumes a
        computation stamped at or after a game's own tip)."""
        from zoneinfo import ZoneInfo
        rows = self.probs.get(day) or []
        if not rows:
            return
        today_et = datetime.now(
            ZoneInfo("America/New_York")).date().isoformat()
        if day < today_et:
            return
        tips = [self._row_ts(r, "tip_utc") for r in rows]
        tips = [t for t in tips if t > 0]
        if not tips:
            return
        first_tip = min(tips)
        if now >= first_tip:
            return
        if now - self.regen_attempt.get(day, 0) < REGEN_ATTEMPT_GAP_S:
            return
        summary = self._live_summary(day)
        banked_inj = self._banked_injury_ts(day)
        used_inj = summary.get("injury_report_ts")
        reason: str | None = None
        if banked_inj and banked_inj != used_inj:
            reason = (f"slate-dated injury report {banked_inj} banked "
                      f"after the latest computation (which used "
                      f"{used_inj})")
        elif not summary.get("regen"):
            latest_comp = max(
                (self._row_ts(r, "computed_utc") for r in rows),
                default=0.0)
            if now >= first_tip - REGEN_LEAD_S and \
                    now - latest_comp >= REGEN_ATTEMPT_GAP_S:
                reason = (f"backstop: inside the final "
                          f"{REGEN_LEAD_S / 3600:.0f}h before first "
                          f"tip, no regeneration yet, served "
                          f"computation is stale")
        if reason is None:
            return
        self.regen_attempt[day] = now
        self._run_pregame_regen(day, reason)

    def _run_pregame_regen(self, day: str, reason: str) -> None:
        """Run the pregame generator into a staging dir and install
        its output only if it verifies (see _install_regen_rows).
        A failed, empty, or suspect run leaves the live file
        byte-identical: the freeze is preferable to a bad swap."""
        try:
            REGEN_STAGING_DIR.mkdir(parents=True, exist_ok=True)
            for f in REGEN_STAGING_DIR.iterdir():
                if f.name.endswith(f"_{day}.json") or \
                        f.name.endswith(f"_{day}.jsonl"):
                    f.unlink()
        except Exception as exc:
            log(f"live-model {day}: regeneration staging error "
                f"{type(exc).__name__} {exc}")
            return
        log(f"probabilities {day}: pregame regeneration ({reason})")
        try:
            r = subprocess.run(
                [sys.executable, str(LIVE_GENERATOR), "--date", day,
                 "--live-markets", "--out-dir", str(REGEN_STAGING_DIR)],
                capture_output=True, text=True, timeout=1800)
        except Exception as exc:
            log(f"live-model {day}: regeneration error "
                f"{type(exc).__name__} {exc}")
            return
        spath = REGEN_STAGING_DIR / f"probabilities_live_{day}.jsonl"
        ssum = REGEN_STAGING_DIR / f"summary_live_{day}.json"
        try:
            new_rows = [json.loads(l) for l in open(spath)] \
                if spath.exists() else []
            new_summary = json.loads(ssum.read_text()) \
                if ssum.exists() else {}
        except Exception:
            new_rows, new_summary = [], {}
        if r.returncode != 0 or not new_rows:
            tail = (r.stdout or "").strip().splitlines()[-1:] or \
                (r.stderr or "").strip().splitlines()[-1:]
            log(f"live-model {day}: regeneration produced no rows "
                f"(rc={r.returncode}) {tail}; live file untouched")
            return
        self._install_regen_rows(day, new_rows, new_summary, reason)

    def _install_regen_rows(self, day: str, new_rows: list,
                            new_summary: dict, reason: str) -> bool:
        """Replace the slate's live file with a regenerated
        computation, under guards. The latest computation is
        authoritative for the whole slate — that is precisely what
        makes an injury exclusion take effect (a ruled-out player
        is absent from the new computation, and no earlier row of
        his survives to be served). Guards, all fail-closed (the
        live file stays untouched):
          - the new computation's newest stamp must be strictly
            later than the live file's (a computation is never
            overwritten by an earlier stamp);
          - the new computation must cover at least half the
            currently served player-games (a larger drop in one
            step is a suspect partial run, never an injury report);
        Dropped player-games are logged by name either way. The
        swap is atomic (tmp + replace), and the desk reloads on
        the new mtime so it serves the regenerated rows this
        cycle."""
        lpath = LIVE_PROBS_DIR / f"probabilities_live_{day}.jsonl"
        try:
            existing = [json.loads(l) for l in open(lpath)] \
                if lpath.exists() else []
        except Exception:
            existing = []
        prev_max = max((self._row_ts(r, "computed_utc")
                        for r in existing), default=0.0)
        new_max = max((self._row_ts(r, "computed_utc")
                       for r in new_rows), default=0.0)
        if new_max <= prev_max:
            log(f"live-model {day}: regeneration stamp "
                f"{datetime.fromtimestamp(new_max, timezone.utc).isoformat()} "
                f"not later than the served computation's "
                f"{datetime.fromtimestamp(prev_max, timezone.utc).isoformat()}; "
                f"live file untouched")
            return False
        served = self.probs.get(day) or []
        served_keys = {(r.get("kalshi_event"), r.get("native_id"))
                       for r in served}
        new_keys = {(r.get("kalshi_event"), r.get("native_id"))
                    for r in new_rows}
        dropped = served_keys - new_keys
        if len(new_keys) < 0.5 * max(len(served_keys), 1):
            names = sorted({str(r.get("player")) for r in served
                            if (r.get("kalshi_event"),
                                r.get("native_id")) in dropped})
            log(f"live-model {day}: regeneration covers "
                f"{len(new_keys)} of {len(served_keys)} served "
                f"player-games, below the half floor; discarded as "
                f"a suspect partial run (dropped: {names}); live "
                f"file untouched")
            return False
        tmp = lpath.with_suffix(".tmp")
        with open(tmp, "w") as fh:
            for r in new_rows:
                fh.write(json.dumps(r) + "\n")
        tmp.replace(lpath)
        prev_regen = self._live_summary(day).get("regen") or {}
        merged_summary = dict(new_summary)
        merged_summary["path"] = str(lpath)
        merged_summary["regen"] = {
            "count": int(prev_regen.get("count", 0)) + 1,
            "last_reason": reason,
            "last_at_utc": datetime.now(timezone.utc).isoformat(),
            "appended_as_replacement_rows": len(new_rows),
            "dropped_player_games": sorted(
                {str(r.get("player")) for r in served
                 if (r.get("kalshi_event"), r.get("native_id"))
                 in dropped}),
        }
        (LIVE_PROBS_DIR / f"summary_live_{day}.json").write_text(
            json.dumps(merged_summary, indent=1))
        self.live_summary_cache.pop(day, None)
        log(f"probabilities {day}: pregame regeneration installed "
            f"({len(new_rows)} rows replace {len(existing)}; "
            f"{reason})")
        self._load_live_model_probs(day)
        return True

    def maybe_build_probs(self, slate_dates: set[str]) -> None:
        now = time.time()
        for day in sorted(slate_dates):
            path = DESK_DIR / "probs" / f"probabilities_{day}.jsonl"
            if path.exists():
                if self.prob_source.get(day) != "validated":
                    self.probs[day] = [json.loads(l) for l in open(path)]
                    self.prob_source[day] = "validated"
                continue
            if self._load_live_model_probs(day):
                self._maybe_regenerate_live_probs(day, now)
                continue
            self._maybe_generate_live_probs(day, now)
            if self._load_live_model_probs(day):
                continue
            if self._load_bridge_probs(day):
                continue
            if now - self.prob_attempt.get(day, 0) < PROB_ATTEMPT_GAP_S:
                continue
            self.prob_attempt[day] = now
            log(f"probabilities: attempting build for {day} (BP file may not have landed)")
            try:
                r = subprocess.run(
                    [sys.executable, str(DESK_DIR / "probabilities.py"), "--date", day],
                    capture_output=True, text=True, timeout=1200)
                tail = (r.stdout or "").strip().splitlines()[-1:] or (r.stderr or "").strip().splitlines()[-1:]
                log(f"probabilities {day}: rc={r.returncode} {tail}")
            except Exception as exc:
                log(f"probabilities {day}: build error {type(exc).__name__} {exc}")
            if path.exists():
                self.probs[day] = [json.loads(l) for l in open(path)]

    # -- book polling ---------------------------------------------------------
    def markets_for(self, event_ticker: str) -> list[dict]:
        now = time.time()
        cached = self.markets_cache.get(event_ticker)
        if cached and now - cached[0] < MARKETS_REFRESH_S:
            return cached[1]
        try:
            mkts = self.client.get_event_markets(event_ticker)
        except Exception:
            mkts = cached[1] if cached else []
        self.markets_cache[event_ticker] = (now, mkts)
        return mkts

    def poll_books(self, events: dict[str, str]) -> dict[str, dict]:
        """events: {event_ticker: game_code}. Returns latest touches."""
        touches: dict[str, dict] = {}
        rows = []
        now = time.time()
        for ev_tk, game in events.items():
            for m in self.markets_for(ev_tk):
                tk = m.get("ticker")
                if not tk:
                    continue
                ob = fetch_orderbook(self.sess, tk)
                time.sleep(POLL_PACE_S)
                if ob is None:
                    continue
                yb, ya, d_yes, d_no = book_touch(ob)
                touch = {"yes_bid": yb, "yes_ask": ya, "d_yes": d_yes, "d_no": d_no,
                         "t": now, "floor_strike": float(m.get("floor_strike") or 0),
                         "player": kalshi_player_name(m.get("yes_sub_title")), "game": game,
                         "event": ev_tk, "status": m.get("status")}
                touches[tk] = touch
                prev = self.last_book.get(tk)
                changed = (prev is None or prev["yes_bid"] != yb or prev["yes_ask"] != ya
                           or prev["d_yes"] != d_yes or prev["d_no"] != d_no)
                if changed or now - (prev or {}).get("t", 0) >= HEARTBEAT_S or prev is None:
                    rows.append({"t": now, "ts": datetime.now(timezone.utc).isoformat(),
                                 "tk": tk, "ev": ev_tk, "game": game,
                                 "player": touch["player"],
                                 "floor_strike": touch["floor_strike"],
                                 "ob": ob})
                    self.last_book[tk] = touch
        if rows:
            with open(BOOKS_PATH, "a", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
        return touches

    # -- evaluation -----------------------------------------------------------
    def _verify_fire(self, d: dict, tk: str, touch: dict,
                     games: dict[str, dict], vctx: dict) -> tuple[str, dict]:
        """Verification Layer entry (RUL-20261130). The panel
        snapshots + feed health are built ONCE per cycle, lazily on
        the first candidate fire (fireless cycles pay nothing), and
        every verification appends its snapshot to the immutable
        audit log before the outcome is returned."""
        if not vctx:
            now_v = time.time()
            games_in_probs = set()
            for rows in self.probs.values():
                for r in rows:
                    games_in_probs.add(r["away"] + r["home"])
            market = desk_core.FAMILIES["KXNBAREB"]["market_bestbook"]
            raw_now, raw_prev, _meta = V.build_panel_snapshots(
                games_in_probs, market, now_v)
            vctx.update(raw_now=raw_now, raw_prev=raw_prev,
                        health=V.feed_health(now_v),
                        bankroll=canary_sizing.frozen_bankroll())
        game = d["game"]
        key = (game, norm_name(d["player"]))
        ginfo = games.get(game) or {}

        def fetch_book(ticker: str):
            ob = fetch_orderbook(self.sess, ticker)
            if ob is None:
                return None
            return book_touch(ob)

        outcome, snap = V.verify_candidate(
            decision=d, ticker=tk, touch=touch, fetch_book=fetch_book,
            market_status=touch.get("status"),
            tip_ts=ginfo.get("start_ts"),
            panel_now_entry=vctx["raw_now"].get(key),
            panel_prev_entry=vctx["raw_prev"].get(key),
            phi_table=PHI_TABLE,
            book_weights=desk_core.family_blend("KXNBAREB")["book_weights"],
            health=vctx["health"], bankroll=vctx["bankroll"])
        V.append_audit(snap)
        return outcome, snap

    # -- closing-snapshot noting (measurement only; no logic reads
    #    these back — they feed closing_snapshot.ClosingTracker) -------
    def _note_evaluated(self, tk: str, game: str, event: str,
                        tip_ts, player: str, strike) -> None:
        m = self._cycle_eval.setdefault(tk, {
            "game": game, "event": event, "tip_ts": tip_ts,
            "player": player, "strike": strike,
            "audit_ids": [], "decision_refs": []})
        if tip_ts and not m.get("tip_ts"):
            m["tip_ts"] = tip_ts

    def _note_audit(self, tk: str, audit_id) -> None:
        m = self._cycle_eval.get(tk)
        if m is not None and audit_id and audit_id not in m["audit_ids"]:
            m["audit_ids"].append(audit_id)

    def _note_decision(self, tk: str, d: dict) -> None:
        m = self._cycle_eval.get(tk)
        if m is not None:
            m["decision_refs"].append({
                "ts": d.get("ts"), "side": d.get("side"),
                "reason": d.get("reason")})

    def _closing_hook(self, games: dict[str, dict],
                      touches: dict[str, dict]) -> None:
        """End-of-cycle closing-snapshot step. Emits snapshots for
        games that left the pregame set, then records this cycle's
        evaluated tickers with their poll touches. Pure logging:
        nothing here feeds evaluation, sizing, or the order path."""
        if self.closing is None:
            return
        now = time.time()
        states = {c: g.get("state") for c, g in games.items()}
        emitted = self.closing.emit_for_departed(states, now)
        if emitted:
            n_close = sum(1 for r in emitted if r["flag"] == CS.FLAG_CLOSING)
            log(f"closing snapshots: emitted {len(emitted)} rows "
                f"({n_close} CLOSING, {len(emitted) - n_close} excluded)")
        for tk, m in self._cycle_eval.items():
            self.closing.note_evaluated(
                game=m["game"], event=m["event"], tip_ts=m.get("tip_ts"),
                ticker=tk, player=m.get("player"), strike=m.get("strike"),
                audit_ids=m["audit_ids"], decision_refs=m["decision_refs"],
                touch=touches.get(tk), now=now)
        # A game the desk watched pregame but never evaluated (no
        # probability rows for its slate) must not depart silently:
        # register every pregame game, then log the ones that left
        # with nothing tracked. Logging only; no decision reads this.
        for code, g in games.items():
            if g.get("state") == "pre":
                self.closing.note_game_seen(code, g.get("start_ts"))
        for code in self.closing.departed_untracked(states, now):
            log(f"closing snapshots: game {code} departed with no "
                f"evaluated tickers tracked (no probability rows); "
                f"no snapshots emitted")
        self.closing.save_state()

    def evaluate(self, touches: dict[str, dict], games: dict[str, dict]) -> dict:
        counts: dict[str, int] = {}
        vctx: dict = {}
        self._cycle_eval = {}
        if not self.probs:
            return counts
        by_event_player: dict[tuple, list] = {}
        for tk, t in touches.items():
            by_event_player.setdefault((t["event"], norm_name(t["player"])), []).append(
                (t["floor_strike"], tk, t))
        games_in_probs = set()
        for day, rows in self.probs.items():
            for r in rows:
                games_in_probs.add(r["away"] + r["home"])
        panel, panel_meta = (W.load_bestbook_panel(games_in_probs)
                             if games_in_probs else
                             ({}, {"source": "no_probs", "rows_used": 0,
                                   "rows_stale_dropped": 0, "tape_age_s": None}))
        counts[f"witness_panel_{panel_meta['source']}"] = 1
        if games_in_probs and panel_meta.get("rows_used", 0) == 0:
            # A witness panel that reads ZERO rows on a slate that
            # HAS priced games must be loud, once per slate: the
            # Dec 3, 2026 failure was a silently empty panel (source
            # marker "bestbook", rows_used 0) starving every spot to
            # FIRE_NO_WITNESS all day. Same once-only discipline as
            # the closing tracker's untracked-departure lines; the
            # warned-slate registry persists in desk state so a
            # restart does not re-report the same slate.
            slate_key = "|".join(sorted(games_in_probs))
            warned = self.state.setdefault("panel_zero_warned", [])
            if slate_key not in warned:
                warned.append(slate_key)
                del warned[:-14]   # bounded: keep the newest slates
                log(f"WITNESS PANEL EMPTY: source="
                    f"{panel_meta.get('source')} rows_used=0 "
                    f"rows_stale_dropped="
                    f"{panel_meta.get('rows_stale_dropped')} "
                    f"tape_age_s={panel_meta.get('tape_age_s')} "
                    f"slate_games={sorted(games_in_probs)} — every "
                    f"spot this slate will refuse FIRE_NO_WITNESS")
                self._save_state()
        day_key = datetime.now(timezone.utc).date().isoformat()
        exposure = self.state["exposure"].setdefault(day_key, {"groups": {}, "total": 0.0})
        fires = []
        for day, rows in self.probs.items():
            for prow in rows:
                ev_tk = prow["kalshi_event"]
                game = prow["away"] + prow["home"]
                ginfo = games.get(game)
                if ginfo and ginfo["state"] != "pre":
                    continue  # pregame only; tipped games are replay territory
                entry = panel.get((game, norm_name(prow["player"])))
                # Every listed strike for this player is evaluated: a
                # stale Kalshi price can sit anywhere on the ladder,
                # not just near the sportsbook line.
                fb = desk_core.family_blend("KXNBAREB")
                for strike, tk, t in by_event_player.get((ev_tk, norm_name(prow["player"])), []):
                    self._note_evaluated(
                        tk, game, ev_tk,
                        (games.get(game) or {}).get("start_ts"),
                        prow["player"], strike)
                    p_mkt, wit = W.witness_at_strike(entry, strike, PHI_TABLE,
                                                     book_weights=fb["book_weights"])
                    if p_mkt is None:
                        # No BestBook panel witness for this
                        # player-strike: no witness, no fire (the
                        # contract refuses as FIRE_NO_WITNESS below).
                        # The former fallback to the BettingPros
                        # panel open (bp_open_witness) was retired
                        # Dec 3, 2026 by owner decision: its p_open
                        # input does not exist at decision time in
                        # the live-model era (the BP panel for a
                        # slate lands the day after the slate, and
                        # the live generator emits p_open as null),
                        # so the branch could never engage live. It
                        # survives only in replay, whose historical
                        # rows genuinely carry p_open.
                        counts["witness_none"] = \
                            counts.get("witness_none", 0) + 1
                    else:
                        counts["witness_bestbook"] = \
                            counts.get("witness_bestbook", 0) + 1
                    for side in ("yes", "no"):
                        d = desk_core.evaluate_contract(
                            prob_row=prow, phi_table=PHI_TABLE, strike=strike, side=side,
                            yes_bid=t["yes_bid"], yes_ask=t["yes_ask"],
                            depth_side=t["d_yes"] if side == "yes" else t["d_no"],
                            book_age_s=time.time() - t["t"],
                            p_mkt_over=p_mkt, witness_summary=wit)
                        counts[d["reason"]] = counts.get(d["reason"], 0) + 1
                        if d["reason"] in ("FIRE", "FIRE_NO_WITNESS", "FIRE_BLOCKED_BLEND", "NEAR_MISS"):
                            # OPS-79/OPS-81/OPS-84: label rows written
                            # in a restart window ([start-30 min,
                            # start+80 min)
                            # around a writer/desk process start;
                            # reboot_window.py). Additive only: no
                            # reason, size, blend, or probability
                            # changes; the drift guard and feed builder
                            # exclude this class from their
                            # denominators.
                            now_t = time.time()
                            d.update({"t": now_t,
                                      "ts": datetime.now(timezone.utc).isoformat(),
                                      "reboot_window": reboot_window.in_reboot_window(now_t),
                                      "mode": "live_shadow", "date": day, "ticker": tk,
                                      "game": game, "player": prow["player"],
                                      "open_line": prow["open_line"], "p_glm": prow["p_glm"],
                                      "stack_e_fired": prow.get("stack_e_fired"),
                                      "prob_source": self.prob_source.get(day, "validated")})
                            if d["reason"] == "FIRE":
                                # Verification Layer (RUL-20261130):
                                # no candidate fire is recorded as a
                                # verified paper fire until the
                                # point-in-time recheck passes.
                                outcome, snap = self._verify_fire(
                                    d, tk, t, games, vctx)
                                self._note_audit(tk, snap.get("audit_id"))
                                counts[outcome] = counts.get(outcome, 0) + 1
                                d["verification"] = {
                                    "outcome": outcome,
                                    "audit_id": snap["audit_id"],
                                    "p_panel_side": snap.get("p_panel_side"),
                                    "verified_ask": (snap.get("verified_book") or {}).get("ask_side"),
                                    "depth_side_usd": (snap.get("verified_book") or {}).get("depth_side_usd"),
                                    "heartbeat_age_s": (snap.get("feed") or {}).get("heartbeat_age_s"),
                                    "canary_refusal": (snap.get("canary") or {}).get("refusal"),
                                    "canary_contracts": (snap.get("canary") or {}).get("contracts"),
                                    "canary_cost_usd": (snap.get("canary") or {}).get("cost_usd"),
                                }
                                if outcome == "VERIFIED":
                                    d["verified"] = True
                                    d = self._apply_exposure(d, prow, day_key, exposure, tk, side)
                                else:
                                    d["verified"] = False
                                    d["pre_verification_reason"] = "FIRE"
                                    d["paper_size_contracts"] = d["size_contracts"]
                                    d["paper_size_usd"] = d["size_usd"]
                                    d["reason"] = outcome
                                    d["size_contracts"] = 0
                                    d["size_usd"] = 0.0
                            self._note_decision(tk, d)
                            fires.append(d)
        if fires:
            with open(DECISIONS_PATH, "a", encoding="utf-8") as f:
                for d in fires:
                    f.write(json.dumps(d) + "\n")
        # OPS-100: per-cycle panel composition + tape-cursor log
        # (panel_log.py) — the instrument the OPS-98 diagnosis asked
        # for, so a panel-versus-tape divergence is diagnosable
        # while the process is alive. Pure logging: nothing reads
        # it back into evaluation, and the call is wrapped so a
        # logging failure can never break a cycle.
        try:
            panel_log.log_panel_cycle(
                panel_meta=panel_meta, panel=panel, counts=counts,
                cursor=_panel_cursor_snapshot())
        except Exception:
            pass
        return counts

    def _note_paper_veto(self, d: dict, scope: str, partial: bool,
                         room: float, stake_usd: float) -> None:
        """Structured PAPER_CAP_VETO event (OPS-62 INV-06, Dec 6,
        2026): the paper exposure cap's veto of a VERIFIED fire used
        to exist only as a rewritten reason string, invisible as an
        event (Dec 4, 2026: the $250 day cap ate the evening's
        verified canary fires and nothing logged it). The veto now
        also lands as a named field on the decision row, so the
        drift guard can count vetoes per slate, and as a log line.
        The reason/size behavior itself is unchanged."""
        d["paper_cap_veto"] = {
            "event": "PAPER_CAP_VETO", "scope": scope,
            "partial": partial, "room_usd": round(room, 4),
            "stake_usd": stake_usd,
            "ts": datetime.now(timezone.utc).isoformat()}
        log(f"PAPER_CAP_VETO ticker={d.get('ticker')} scope={scope} "
            f"partial={partial} room_usd={room:.2f} "
            f"stake_usd={stake_usd}")

    def _apply_exposure(self, d: dict, prow: dict, day_key: str,
                        exposure: dict, tk: str, side: str) -> dict:
        now = time.time()
        key = f"{tk}:{side}"
        last = self.state["last_fire"].get(key)
        if last and now - last["ts"] < desk_core.COOLDOWN_S and d["ask_side"] > last["ask"] - desk_core.REFIRE_IMPROVE:
            d["reason"] = "FIRE_SUPPRESSED_COOLDOWN"
            d["size_contracts"] = 0
            d["size_usd"] = 0.0
            return d
        group = f"{prow['kalshi_event']}:{prow['native_id']}"
        g_used = exposure["groups"].get(group, 0.0)
        g_cap = desk_core.GROUP_CAP_FRACTION * desk_core.PAPER_BANKROLL_USD
        d_cap = desk_core.DAY_CAP_FRACTION * desk_core.PAPER_BANKROLL_USD
        stake = d["size_usd"]
        room = min(g_cap - g_used, d_cap - exposure["total"])
        if room <= 0:
            d["reason"] = "FIRE_BLOCKED_EXPOSURE"
            self._note_paper_veto(
                d, "group" if (g_cap - g_used) <= (d_cap - exposure["total"])
                else "day", False, room, stake)
            d["size_contracts"] = 0
            d["size_usd"] = 0.0
            return d
        if stake > room:
            ask = d["ask_side"]
            fee1 = d["fee_per_contract"]
            n = int(room // (ask + fee1)) if (ask + fee1) > 0 else 0
            if n <= 0:
                d["reason"] = "FIRE_BLOCKED_EXPOSURE"
                self._note_paper_veto(
                    d, "group" if (g_cap - g_used) <= (d_cap - exposure["total"])
                    else "day", False, room, stake)
                d["size_contracts"] = 0
                d["size_usd"] = 0.0
                return d
            from mlb.execution.kalshi.fees import taker_fee
            d["size_contracts"] = n
            d["size_usd"] = round(n * ask + taker_fee(ask, float(n), multiplier=1.0), 4)
            d["reason"] = "FIRE_CAPPED_EXPOSURE"
            self._note_paper_veto(
                d, "group" if (g_cap - g_used) <= (d_cap - exposure["total"])
                else "day", True, room, stake)
            stake = d["size_usd"]
        exposure["groups"][group] = g_used + stake
        exposure["total"] += stake
        self.state["last_fire"][key] = {"ts": now, "ask": d["ask_side"]}
        return d

    # -- cycle ------------------------------------------------------------------
    def cycle(self) -> None:
        games = espn_pregame_games()
        pre = {c: g for c, g in games.items() if g["state"] == "pre"}
        events: dict[str, str] = {}
        slate_dates: set[str] = set()
        admitted = [s for s, cfg in desk_core.FAMILIES.items() if cfg["admitted"]]
        for code, g in pre.items():
            slate_dates.add(g["date"])
            for series in admitted:
                # Build the ticker from the game's own abbreviations,
                # NOT by splitting the desk game code: the split
                # (code[:3], code[3:]) misbuilds games whose first
                # team code is not 3 letters (ESPN "UTAHPOR" split as
                # UTA/HPOR yields ...UTAHPOR; Kalshi's ticker is
                # ...UTAPOR). Same construction family_shadow.py uses.
                ev_tk = RS._kalshi_event_ticker(g["date"], g["away"], g["home"])
                if series != "KXNBAREB":
                    ev_tk = series + ev_tk[len("KXNBAREB"):]
                events[ev_tk] = code
        self.maybe_build_probs(slate_dates)
        touches = self.poll_books(events)
        counts = self.evaluate(touches, games)
        self._save_state()
        try:
            self._closing_hook(games, touches)
        except Exception as exc:
            log(f"closing snapshot hook error: {type(exc).__name__} {exc}")
        log(f"cycle: pregame_games={len(pre)} tickers={len(touches)} "
            f"probs_slates={sorted(self.probs)} decisions={counts}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    desk = Desk()
    log(f"props taker desk start (once={args.once}); admitted="
        f"{[s for s, c in desk_core.FAMILIES.items() if c['admitted']]}")
    while True:
        if HARD_STOP is not None and datetime.now(timezone.utc) >= HARD_STOP:
            DONE_PATH.write_text(datetime.now(timezone.utc).isoformat())
            log("hard stop reached; exiting")
            return 0
        try:
            desk.cycle()
        except Exception as exc:
            log(f"cycle error: {type(exc).__name__} {exc}")
        if args.once:
            return 0
        time.sleep(CYCLE_SLEEP_S)


if __name__ == "__main__":
    raise SystemExit(main())
