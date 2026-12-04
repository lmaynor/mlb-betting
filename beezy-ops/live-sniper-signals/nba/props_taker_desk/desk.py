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
restarts). Hard stop 2026-12-16T08:00Z (after the Dec 15 props gate).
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
import closing_snapshot as CS  # noqa: E402
import verification as V  # noqa: E402
import witness as W  # noqa: E402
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
HARD_STOP = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
KALSHI_BASE = "https://api.elections.kalshi.com/trade-api/v2"
UA_KALSHI = "Beezy Research (beezy.fyi; research@beezy.fyi)"
UA_ESPN = "beezy-props-taker-desk/0.1"  # ESPN 403s on UAs containing "@"
POLL_PACE_S = 0.25
HEARTBEAT_S = 120.0
CYCLE_SLEEP_S = 60.0
MARKETS_REFRESH_S = 1800.0
PROB_ATTEMPT_GAP_S = 3600.0

PHI_TABLE = RS.load_frozen_model_artifact(
    "/home/hatch/workspace/mlb-betting-modeling/docs/analysis/"
    "modeling_build1/rebounds_shadow_model_20261128.json")["phi_table"]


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
                             "date": et_date, "espn_id": ev.get("id")}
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
        self.prob_attempt: dict[str, float] = {}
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

    def maybe_build_probs(self, slate_dates: set[str]) -> None:
        now = time.time()
        for day in sorted(slate_dates):
            path = DESK_DIR / "probs" / f"probabilities_{day}.jsonl"
            if path.exists():
                if self.prob_source.get(day) != "validated":
                    self.probs[day] = [json.loads(l) for l in open(path)]
                    self.prob_source[day] = "validated"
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
                        # BestBook primary served nothing fresh for
                        # this player-strike: automatic fallback to
                        # the desk's previous source, the BP panel
                        # open, with the source named on the row.
                        p_mkt, wit = W.bp_open_witness(prow, strike, PHI_TABLE)
                        if wit is not None:
                            wit = {**wit, "source": "bp_panel_open_fallback"}
                        counts["witness_bp_fallback" if p_mkt is not None
                               else "witness_none"] = \
                            counts.get("witness_bp_fallback" if p_mkt is not None
                                       else "witness_none", 0) + 1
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
                            d.update({"t": time.time(),
                                      "ts": datetime.now(timezone.utc).isoformat(),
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
        return counts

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
            d["size_contracts"] = 0
            d["size_usd"] = 0.0
            return d
        if stake > room:
            ask = d["ask_side"]
            fee1 = d["fee_per_contract"]
            n = int(room // (ask + fee1)) if (ask + fee1) > 0 else 0
            if n <= 0:
                d["reason"] = "FIRE_BLOCKED_EXPOSURE"
                d["size_contracts"] = 0
                d["size_usd"] = 0.0
                return d
            from mlb.execution.kalshi.fees import taker_fee
            d["size_contracts"] = n
            d["size_usd"] = round(n * ask + taker_fee(ask, float(n), multiplier=1.0), 4)
            d["reason"] = "FIRE_CAPPED_EXPOSURE"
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
                # _kalshi_event_ticker builds the KXNBAREB form; swap
                # the series prefix for any other admitted family.
                ev_tk = RS._kalshi_event_ticker(g["date"], code[:3], code[3:])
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
        if datetime.now(timezone.utc) >= HARD_STOP:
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
