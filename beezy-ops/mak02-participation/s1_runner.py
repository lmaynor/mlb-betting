"""
OPS-225 S1 wide-window runner (`S1Runner` + `main()`).

Runs as a separate process with its own state dir (`~/workspace/beezy/mak02-participation-s1`),
own journal, own funnel, own CLV store, own status/log files, and own kill switch.
Never opens or writes to the control arm's state directory.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import queue
import signal
import sys
import threading
import time
from dataclasses import asdict

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                           # noqa: E402
import manifest                                                    # noqa: E402
from admission import DeadlineEventQueue, GameScheduleCache        # noqa: E402
from consensus_tape import DEFAULT_TAPE_PATH, TapeConsensus        # noqa: E402
from engine import ENABLE_ENV_FLAG                                 # noqa: E402
from fee_reconcile import FeeReconciler                            # noqa: E402
from funnel import FunnelStore, FunnelWriter                       # noqa: E402
from journal import (                                              # noqa: E402
    Journal, Q_ACKED, Q_SEND_UNCERTAIN, Q_SENT,
)
from kalshi_transport import KalshiRFQTransport                    # noqa: E402
from mlb.execution.kalshi.client import (                          # noqa: E402
    PROD_QUOTES_ARM_ENV, load_private_key,
)
from mlb.execution.kalshi.espn_tipoff import EspnGameStatePoller    # noqa: E402
from mlb.execution.kalshi.rfq_client import KalshiRFQStream        # noqa: E402
from risk import RiskGate                                          # noqa: E402
from runner import (                                               # noqa: E402
    COUNTER_LOG_INTERVAL_S, DRAIN_MAX_EVENTS, ENGINE_TICK_INTERVAL_S,
    ESPN_POLL_INTERVAL_S, FAIR_SWEEP_INTERVAL_S, FEE_RECONCILE_INTERVAL_S,
    FUNNEL_FLUSH_INTERVAL_S, JsonLineLogger, KnownRFQSet, MetricsRecorder,
    ParticipationRunner, REST_RECONCILE_INTERVAL_S, RateLimitStop,
    SCHED_CACHE_REFRESH_INTERVAL_S, STATUS_INTERVAL_S, TAPE_POLL_INTERVAL_S,
    WS_EVENT_QUEUE_MAXSIZE, WSEventPrefilter, _RESTING_STATES,
    _build_client, bb_event_to_game_key, build_schedule_mapping,
    fetch_espn_json, flush_prefilter_minutes, map_espn_status,
    parse_rfq_msg, write_status_file,
)
from s1_clv import ClvStore                                        # noqa: E402
from s1_config import (                                            # noqa: E402
    FROZEN_CFG, QUOTES_STOP_TS, S1_CANDIDATE_ID, S1_STATE_DIR,
    control_window, reserve_cents, s1_candidate_config, s1_risk_config,
)
from s1_decide import max_loss_at                                  # noqa: E402
from s1_engine import S1Engine                                     # noqa: E402
from secrets_loader import load_kalshi_credentials                 # noqa: E402

S1_CONTROL_PRIORITY = "S1_CONTROL_PRIORITY"
S1_BOOK_COUNT = "S1_BOOK_COUNT"
S1_GAME_CUMULATIVE_CAP = "S1_GAME_CUMULATIVE_CAP"
S1_QUOTES_STOPPED = "S1_QUOTES_STOPPED"

CLV_SWEEP_INTERVAL_S = 15.0
DEFAULT_S1_JOURNAL_PATH = os.path.expanduser(os.path.join(S1_STATE_DIR, "journal.sqlite3"))


def game_cumulative_totals(journal: Journal, risk_gate: RiskGate) -> dict[str, float]:
    """Return `{game_key: settled_losses + current_exposure}` per game."""
    exp_by_game, _, _ = risk_gate.exposure_by()
    totals: dict[str, float] = {g: float(v) for g, v in exp_by_game.items()}
    decisions: dict[str, dict] = {}
    for pos in journal.positions(state="settled"):
        cf = pos.get("cashflow")
        if cf is None or cf >= 0:
            continue
        loss = max(0.0, -float(cf))
        q = journal.get_quote(pos["quote_id"]) or {}
        dec_id = q.get("decision_id")
        if not dec_id:
            continue
        dec = decisions.get(dec_id)
        if dec is None:
            dec = journal.decision_by_id(dec_id) or {}
            decisions[dec_id] = dec
        for g in dec.get("games") or []:
            totals[g] = totals.get(g, 0.0) + loss
    return {g: round(v, 4) for g, v in totals.items()}


class S1Runner(ParticipationRunner):
    """ParticipationRunner subclass enforcing OPS-225 S1 gates, last-look, and CLV tracking."""

    def __init__(self, *args, clv_store: ClvStore | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.clv_store = clv_store
        self._clv_last_pregame: dict[str, float] = {}
        self._clv_halt_tripped = False

    def _build_leg_inputs_with_books(
        self,
        raw_legs: list[dict],
        snap,
    ) -> tuple[list[cand.LegInput], list[int]] | None:
        leg_inputs: list[cand.LegInput] = []
        n_books_list: list[int] = []
        for raw_leg in raw_legs:
            ticker = raw_leg["market_ticker"]
            side = raw_leg["side"]
            detail = self.tape.leg_detail(ticker)
            if detail is None:
                return None
            p_cons_yes, source_ts, bb_event, n_books = detail
            game_key = bb_event_to_game_key(bb_event)
            if not game_key:
                return None
            gs = snap.games.get(game_key) if snap is not None else None
            if gs is None:
                return None
            leg_inputs.append(cand.LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=p_cons_yes,
                source_ts=source_ts,
                game_start_ts=gs.start_ts,
                game_status=map_espn_status(gs.state),
                player_norm=self.tape.player_for(ticker),
                event_ticker=raw_leg["event_ticker"] or None,
            ))
            n_books_list.append(int(n_books))
        return leg_inputs, n_books_list

    def _record_s1_abstain(
        self,
        *,
        parsed: dict,
        raw_legs: list[dict],
        snap,
        received_ts: float | None,
        entry_ts: float,
        latency_base: float,
        admission: dict | None,
        leg_inputs: list[cand.LegInput],
        decision: cand.Decision,
    ) -> cand.Decision:
        rfq_id = parsed["rfq_id"]
        self.counters["rfqs_seen"] += 1
        self._cache_rfq(parsed)
        if self.known_rfqs is not None:
            self.known_rfqs.add(rfq_id)
        self._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base,
            admission=admission,
        )
        now = self._clock()
        self.journal.record_decision(decision, [asdict(l) for l in leg_inputs], now)
        self._funnel_finish(
            rfq_id,
            {"check": "s1_gate", "result": decision.reason},
            decision=decision,
            started=latency_base,
        )
        if self.metrics is not None:
            deadline = (
                min(l.game_start_ts for l in leg_inputs) - self.cfg.timing_min_minutes * 60.0
                if leg_inputs
                else (admission or {}).get("deadline")
            )
            self.metrics.record_decision(rfq_id, now, deadline)
        self._log("debug", "rfq_decision", rfq_id=rfq_id, action=decision.action, reason=decision.reason)
        return decision

    def on_rfq_created(
        self,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
    ) -> cand.Decision | None:
        parsed = parse_rfq_msg(msg)
        if parsed is None:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)
        raw_legs = parsed["legs"]
        if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        rfq_id = parsed["rfq_id"]
        if self.journal.decision_for_rfq(rfq_id) is not None:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        entry_ts = self._clock()
        latency_base = entry_ts if received_ts is None else received_ts
        snap = self._espn_state()

        if entry_ts > QUOTES_STOP_TS:
            built = self._build_leg_inputs_with_books(raw_legs, snap)
            leg_inputs = built[0] if built is not None else []
            games = tuple(sorted({l.game_key for l in leg_inputs}))
            d = cand.Decision(cand.ABSTAIN, S1_QUOTES_STOPPED, rfq_id, component_games=games)
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=leg_inputs,
                decision=d,
            )

        if self.fee_reconciler is not None and self.fee_reconciler.paused:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        built = self._build_leg_inputs_with_books(raw_legs, snap)
        if built is None:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)
        leg_inputs, n_books_list = built

        if self.journal.killed:
            return super().on_rfq_created(msg, received_ts=received_ts, admission=admission)

        games = tuple(sorted({l.game_key for l in leg_inputs}))

        # 4a. Book count gate (>= 3 active books per leg).
        if any(nb < 3 for nb in n_books_list):
            d = cand.Decision(cand.ABSTAIN, S1_BOOK_COUNT, rfq_id, component_games=games)
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=leg_inputs,
                decision=d,
            )

        # 4b. Control priority inside the frozen 10-60m window when frozen split assigns live.
        earliest_start = min(l.game_start_ts for l in leg_inputs)
        minutes_out = (earliest_start - entry_ts) / 60.0
        if control_window(minutes_out) and cand.split_arm(rfq_id, FROZEN_CFG) == "live":
            d = cand.Decision(cand.ABSTAIN, S1_CONTROL_PRIORITY, rfq_id, component_games=games)
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=leg_inputs,
                decision=d,
            )

        # 4c. Cumulative per-game cap ($5 settled losses + open/reserved exposure + new quote).
        fair = cand.consensus_no_fair(leg_inputs)
        base_price = cand.nearest_tick_ties_down(fair, self.cfg.tick)
        if 119.0 < minutes_out <= 121.0:
            reserve = max(reserve_cents(fair, 118.0), reserve_cents(fair, 122.0))
        else:
            reserve = reserve_cents(fair, minutes_out)
        send_price = round(base_price + reserve, 4)
        ml = max_loss_at(send_price, 1.0, self.cfg)
        totals = game_cumulative_totals(self.journal, self.engine.risk)
        if any(totals.get(g, 0.0) + ml > 5.00 + 1e-9 for g in games):
            band = cand.band_for_price(base_price, self.cfg)
            tick_delta = round(base_price - fair, 4)
            d = cand.Decision(
                cand.ABSTAIN,
                S1_GAME_CUMULATIVE_CAP,
                rfq_id,
                band=band,
                fair_no=fair,
                quote_price=send_price,
                tick_delta=tick_delta,
                component_games=games,
            )
            return self._record_s1_abstain(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=leg_inputs,
                decision=d,
            )

        # 5. All arm checks pass -> run frozen engine via super().
        decision = super().on_rfq_created(msg, received_ts=received_ts, admission=admission)
        if self.clv_store is not None:
            q = self.journal.quote_for_rfq(rfq_id)
            if q is not None and q["state"] in (Q_SENT, Q_ACKED, Q_SEND_UNCERTAIN):
                try:
                    dec_row = self.journal.decision_for_rfq(rfq_id)
                    dec_legs = dec_row["legs"]
                    clv_legs = []
                    for leg in dec_legs:
                        side = str(leg["side"]).lower()
                        p_yes = float(leg["p_cons_yes"])
                        p_quote = p_yes if side == "yes" else (1.0 - p_yes)
                        clv_legs.append({
                            "ticker": leg["ticker"],
                            "side": side,
                            "game_key": leg["game_key"],
                            "start_ts": float(leg["game_start_ts"]),
                            "p_quote": p_quote,
                        })
                    dec_ts = float(dec_row["ts"])
                    dec_earliest = min(float(l["game_start_ts"]) for l in dec_legs)
                    dec_minutes_out = (dec_earliest - dec_ts) / 60.0
                    fair_no = float(dec_row["fair_no"])
                    rec_reserve = reserve_cents(fair_no, dec_minutes_out)
                    self.clv_store.record_print(
                        rfq_id=rfq_id,
                        quote_id=q["quote_id"],
                        band=q["band"],
                        quote_price=float(q["price"]),
                        fair_no=fair_no,
                        reserve=rec_reserve,
                        ts=dec_ts,
                        legs=clv_legs,
                    )
                except Exception as exc:  # noqa: BLE001 -- fail closed on S1 only
                    self._log(
                        "error",
                        "s1_clv_record_failed",
                        rfq_id=rfq_id,
                        error_type=type(exc).__name__,
                        detail=str(exc)[:200],
                    )
                    self.engine.kill(f"s1_clv_record_failed: {type(exc).__name__}: {exc}")
        return decision

    def _basket_state_for_rfq(self, rfq_id: str, now: float) -> tuple[float | None, bool, bool]:
        fair_now, inputs_fresh, game_ok = super()._basket_state_for_rfq(rfq_id, now)
        specs = self._leg_specs_for_rfq(rfq_id)
        decision = self.journal.decision_for_rfq(rfq_id)
        if not specs or decision is None or not decision.get("legs"):
            return fair_now, inputs_fresh, game_ok

        sub_probs: dict[str, tuple[str, float]] = {}
        for leg in decision["legs"]:
            tk = str(leg.get("ticker") or "")
            if tk:
                sub_probs[tk] = (str(leg.get("side") or "").lower(), float(leg["p_cons_yes"]))

        for ticker, _spec_side, _gk in specs:
            current = self.tape.leg(ticker)
            if current is None:
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {"outcome": "decline", "reason": "leg_market_gone", "ticker": ticker},
                    now,
                )
                return None, False, False
            sub_info = sub_probs.get(ticker)
            if sub_info is None:
                continue
            side, sub_p_yes = sub_info
            cur_p_yes = float(current[0])
            sub_sel = sub_p_yes if side == "yes" else (1.0 - sub_p_yes)
            cur_sel = cur_p_yes if side == "yes" else (1.0 - cur_p_yes)
            if cur_sel - sub_sel > 0.015 + 1e-9:
                self.journal.event(
                    "s1_last_look",
                    rfq_id,
                    {
                        "outcome": "decline",
                        "reason": "leg_adverse_move",
                        "ticker": ticker,
                        "move": round(cur_sel - sub_sel, 4),
                    },
                    now,
                )
                return fair_now, False, game_ok
        return fair_now, inputs_fresh, game_ok

    def _sync_clv_fills(self) -> None:
        """Mark CLV prints filled for every journal position (idempotent).

        Needed because executions reach positions by more than one path:
        `deliver_execution` (WS / REST reconcile) and the base class's
        `fee_reconcile_sweep`, which calls `engine.on_execution` directly
        and never passes through `deliver_execution`. Syncing from the
        journal (the source of truth) covers every path.
        """
        if self.clv_store is None:
            return
        for p in self.journal.positions():
            q = self.journal.get_quote(p["quote_id"])
            if q is not None:
                self.clv_store.mark_filled(q["rfq_id"])

    def deliver_execution(
        self,
        quote_row: dict,
        fields: tuple[str, str, float, float, float | None],
        now: float,
        source: str,
    ) -> str:
        res = super().deliver_execution(quote_row, fields, now, source)
        self._sync_clv_fills()
        return res

    def fee_reconcile_sweep(self, now: float | None = None) -> int:
        n = super().fee_reconcile_sweep(now)
        self._sync_clv_fills()
        return n

    def clv_sweep(self, now: float | None = None) -> int:
        """Capture pregame closing probs, close started legs, and enforce CLV auto-halt."""
        if self.clv_store is None:
            return 0
        now = self._clock() if now is None else now
        self._sync_clv_fills()
        snap = self._espn_state()
        legs_closed = 0

        for leg in self.clv_store.open_print_legs():
            if leg.get("p_close") is not None:
                continue
            rfq_id = leg["rfq_id"]
            ticker = leg["ticker"]
            side = str(leg["side"]).lower()
            game_key = leg["game_key"]
            start_ts = float(leg["start_ts"])
            p_quote = float(leg["p_quote"])
            game = snap.games.get(game_key) if snap is not None else None
            started = (game is not None and str(game.state).lower() != "pre") or now >= start_ts

            if not started:
                tape_res = self.tape.leg(ticker)
                if tape_res is not None:
                    p_yes = float(tape_res[0])
                    self._clv_last_pregame[ticker] = p_yes if side == "yes" else (1.0 - p_yes)
                continue

            p_close = self._clv_last_pregame.get(ticker)
            if p_close is None:
                tape_res = self.tape.leg(ticker)
                if now - start_ts <= 900.0:
                    if tape_res is not None:
                        p_yes = float(tape_res[0])
                        p_close = p_yes if side == "yes" else (1.0 - p_yes)
                elif tape_res is None:
                    self._log(
                        "warning",
                        "s1_clv_close_missing",
                        rfq_id=rfq_id,
                        ticker=ticker,
                        game_key=game_key,
                        start_ts=start_ts,
                    )
                    p_close = p_quote
                else:
                    # Game is >15m past start and no pregame close was captured;
                    # do not use live in-game tape odds as a closing line.
                    self._log(
                        "warning",
                        "s1_clv_close_missing",
                        rfq_id=rfq_id,
                        ticker=ticker,
                        game_key=game_key,
                        start_ts=start_ts,
                    )
                    p_close = p_quote

            if p_close is not None:
                self.clv_store.record_leg_close(rfq_id, ticker, p_close, closed_ts=now)
                legs_closed += 1

        n_fills, mean_leg_clv, _ = self.clv_store.fills_clv()
        if (
            not self._clv_halt_tripped
            and n_fills >= 20
            and mean_leg_clv is not None
            and mean_leg_clv < -0.015
        ):
            self._clv_halt_tripped = True
            self._log(
                "error",
                "s1_clv_auto_halt",
                n_fills=n_fills,
                mean_leg_clv=round(mean_leg_clv, 6),
            )
            self.engine.kill(
                f"S1 CLV auto-halt: {n_fills} fills, mean leg CLV {mean_leg_clv:.4f} < -0.015",
                now=now,
            )

        return legs_closed


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Live runner for OPS-225 S1 wide-window arm")
    p.add_argument("--env", choices=("production", "demo"), required=True,
                   help="Kalshi environment (required).")
    p.add_argument("--arm", action="store_true",
                   help="Arm live quote sending; omit for observation mode.")
    p.add_argument("--journal", default=DEFAULT_S1_JOURNAL_PATH,
                   help="SQLite journal path (outside repo, S1 state dir).")
    p.add_argument("--funnel", default=None,
                   help="Shadow SQLite funnel path (default: funnel.sqlite3 next to journal).")
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH,
                   help="BestBook live normalized JSONL tape path.")
    p.add_argument("--log", default=None,
                   help="JSONL runner log path (default: runner.log next to journal).")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    journal_path = os.path.expanduser(args.journal)
    journal_dir = os.path.dirname(os.path.abspath(journal_path))
    funnel_path = os.path.expanduser(args.funnel) if args.funnel else os.path.join(
        journal_dir, "funnel.sqlite3"
    )
    clv_path = os.path.join(journal_dir, "s1_clv.sqlite3")
    status_path = os.path.join(journal_dir, "runner_status.json")
    tape_path = os.path.expanduser(args.tape)
    log_path = os.path.expanduser(args.log) if args.log else os.path.join(
        journal_dir, "runner.log"
    )
    os.makedirs(journal_dir, exist_ok=True)
    log_stream = open(os.devnull, "w", encoding="utf-8") if log_path else None
    logger = JsonLineLogger(log_path, stream=log_stream)

    # (1) Verify frozen manifest before anything else.
    if not manifest.verify():
        logger.log("error", "manifest_failed", message="MANIFEST DRIFT")
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 1

    # (2) Load credentials into memory only.
    try:
        key_id, pem_bytes = load_kalshi_credentials(args.env)
    except Exception as exc:  # noqa: BLE001
        logger.log("error", "credentials_failed", env=args.env, error_type=type(exc).__name__)
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 1

    # Open journal and check kill switch BEFORE arming.
    journal = Journal(journal_path)
    if journal.killed:
        logger.log(
            "warning", "journal_killed",
            env=args.env, journal=journal_path, reason=journal.kill_reason,
        )
        journal.close()
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 0

    # (3) Set arm flags ONLY when explicitly armed.
    if args.env == "production" and args.arm:
        os.environ[PROD_QUOTES_ARM_ENV] = "1"
        os.environ[ENABLE_ENV_FLAG] = "1"
    elif args.env == "demo" and args.arm:
        os.environ[ENABLE_ENV_FLAG] = "1"

    # (4) Construct client, transport, S1Engine, tape, ESPN poller, CLV store.
    client, ws_env = _build_client(args.env, bool(args.arm), key_id, pem_bytes)
    rfq_cache: dict[str, dict] = {}
    transport = KalshiRFQTransport(client, rfq_meta=rfq_cache.get)
    cfg = s1_candidate_config()
    risk_cfg = s1_risk_config()
    engine = S1Engine(
        journal,
        cfg=cfg,
        risk_cfg=risk_cfg,
        transport=transport,
        armed=bool(args.arm),
        env=os.environ,
    )

    tape = TapeConsensus(tape_path)
    espn = EspnGameStatePoller(
        leagues=("nba",),
        poll_interval_sec=ESPN_POLL_INTERVAL_S,
        fetcher=fetch_espn_json,
    )
    espn.poll_once()
    espn.start()

    funnel: FunnelWriter | None = None
    try:
        funnel_store = FunnelStore(funnel_path, defer_commits=True)
        funnel = FunnelWriter(funnel_store)
    except Exception as exc:  # noqa: BLE001
        logger.log("warning", "funnel_disabled", op="init", error_type=type(exc).__name__, detail=str(exc)[:200])
        funnel = None

    clv_store = ClvStore(clv_path)
    fee_reconciler = FeeReconciler(journal, cfg)
    known_rfqs = KnownRFQSet()
    for q in journal.quotes_in(_RESTING_STATES):
        if q.get("rfq_id"):
            known_rfqs.add(str(q["rfq_id"]))
    metrics = MetricsRecorder()
    schedule_cache = GameScheduleCache()
    schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))

    runner = S1Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=espn.snapshot,
        client=client,
        transport=transport,
        rfq_cache=rfq_cache,
        cfg=cfg,
        log_fn=logger.log,
        funnel=funnel,
        fee_reconciler=fee_reconciler,
        known_rfqs=known_rfqs,
        metrics=metrics,
        funnel_retention=True,
        clv_store=clv_store,
    )

    # (6) Startup summary.
    logger.log(
        "info", "startup",
        arm="ops225_s1",
        env=args.env,
        mode="armed" if engine.armed else "observation",
        journal=journal_path,
        tape=tape_path,
        clv_store=clv_path,
        manifest="OK",
        candidate_config=cfg.as_dict(),
        risk_config=risk_cfg.as_dict(),
    )

    ev_queue = DeadlineEventQueue(maxsize=WS_EVENT_QUEUE_MAXSIZE)
    prefilter = WSEventPrefilter(
        ev_queue,
        known_rfqs,
        log_fn=logger.log,
        schedule_cache=schedule_cache,
        admission_cfg=cfg,
    )
    private_key = load_private_key(pem_bytes)
    stream = KalshiRFQStream(ws_env, key_id, private_key, prefilter)

    def _ws_thread_main() -> None:
        try:
            asyncio.run(stream.run())
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "ws_thread_exit", error_type=type(exc).__name__)

    ws_thread = threading.Thread(target=_ws_thread_main, name="kalshi-rfq-ws", daemon=True)
    ws_thread.start()

    stop_requested = False

    def _handle_signal(_signum, _frame) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGTERM, _handle_signal)

    now = time.time()
    next_tape = now + TAPE_POLL_INTERVAL_S
    next_tick = now + ENGINE_TICK_INTERVAL_S
    next_fair = now + FAIR_SWEEP_INTERVAL_S
    next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S
    next_reconcile = now + REST_RECONCILE_INTERVAL_S
    next_clv_sweep = now + CLV_SWEEP_INTERVAL_S
    next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S
    next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S
    next_status = now + STATUS_INTERVAL_S
    next_counters = now + COUNTER_LOG_INTERVAL_S
    funnel_flush_enabled = funnel is not None
    status_enabled = True
    last_expired_shed = 0
    exit_code = 0

    def _drain_metrics_and_persist(cur_now: float, *, include_partial: bool) -> None:
        nonlocal last_expired_shed
        cur_shed = ev_queue.expired_shed
        delta = cur_shed - last_expired_shed
        last_expired_shed = cur_shed
        if delta > 0:
            metrics.record_expired(delta)
        before_minute = None if include_partial else (int(cur_now // 60) * 60)
        adm_counts = prefilter.drain_admission_counts(before_minute=before_minute)
        for m_ts, counts in sorted(adm_counts.items()):
            metrics.record_admission_counts(m_ts, counts)
        if funnel_flush_enabled and runner._funnel_enabled and funnel is not None:
            metric_minutes = metrics.drain_minutes(before_minute=before_minute)
            for m_ts, payload in sorted(metric_minutes.items()):
                funnel.record_metrics(m_ts, payload)

    try:
        while not stop_requested:
            try:
                typ, msg, recv_ts, meta = ev_queue.get(timeout=0.02)
                runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
                drained = 0
                while not stop_requested and drained < DRAIN_MAX_EVENTS:
                    try:
                        typ, msg, recv_ts, meta = ev_queue.get(timeout=0)
                    except queue.Empty:
                        break
                    runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
                    drained += 1
            except queue.Empty:
                pass

            now = time.time()
            if now >= next_tape:
                tape.poll()
                next_tape = now + TAPE_POLL_INTERVAL_S
            if now >= next_sched_cache:
                schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))
                next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S
            if now >= next_tick:
                engine.tick(now)
                runner._check_429()
                next_tick = now + ENGINE_TICK_INTERVAL_S
            if now >= next_fair:
                runner.fair_update_sweep(now)
                runner.funnel_sweep(now)
                next_fair = now + FAIR_SWEEP_INTERVAL_S
            if now >= next_fee_reconcile:
                runner.fee_reconcile_sweep(now)
                next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S
            if now >= next_reconcile:
                runner.reconcile_rest(now, ws_connects=stream.connects)
                next_reconcile = now + REST_RECONCILE_INTERVAL_S
            if now >= next_clv_sweep:
                runner.clv_sweep(now)
                next_clv_sweep = now + CLV_SWEEP_INTERVAL_S
            if funnel_flush_enabled and runner._funnel_enabled and now >= next_funnel_flush:
                funnel_flush_enabled = flush_prefilter_minutes(
                    prefilter, funnel, now=now, include_partial=False, log_fn=logger.log,
                )
                _drain_metrics_and_persist(now, include_partial=False)
                next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S
            if funnel_flush_enabled:
                runner.flush_funnel()
            if status_enabled and now >= next_status:
                try:
                    write_status_file(status_path, {
                        "ts": round(now, 4),
                        "arm": "ops225_s1",
                        "candidate_id": S1_CANDIDATE_ID,
                        "env": args.env,
                        "mode": "armed" if engine.armed else "observation",
                        "pid": os.getpid(),
                        "ws_connects": stream.connects,
                        "decisions_total": journal.count_decisions(),
                        "quotes_sent": runner.counters["quotes_sent"],
                        "executions": runner.counters["executions"],
                        "rfqs_seen": runner.counters["rfqs_seen"],
                        "queue_depth": ev_queue.qsize(),
                        "ws_dropped": prefilter.total_dropped,
                        "ws_ignored_created": prefilter.ignored_created,
                        "settling": metrics.snapshot(),
                        "clv": clv_store.summary(),
                        "clv_halt_tripped": runner._clv_halt_tripped,
                        "killed": journal.killed,
                        "kill_reason": journal.kill_reason,
                    })
                except Exception as exc:  # noqa: BLE001
                    status_enabled = False
                    logger.log(
                        "warning", "status_file_disabled",
                        error_type=type(exc).__name__, detail=str(exc)[:200],
                    )
                next_status = now + STATUS_INTERVAL_S
            if now >= next_counters:
                runner.log_counters(ws_connects=stream.connects)
                next_counters = now + COUNTER_LOG_INTERVAL_S
    except RateLimitStop:
        exit_code = 2
        try:
            engine.kill("kalshi_429")
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "kill_error", error_type=type(exc).__name__)
    except KeyboardInterrupt:
        stop_requested = True
    finally:
        try:
            if stop_requested:
                n = runner.cancel_all_resting("runner_shutdown")
                logger.log("info", "shutdown_cancel_sweep", cancelled=n)
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "shutdown_cancel_error", error_type=type(exc).__name__)
        stream.stop()
        espn.stop()
        end_now = time.time()
        _drain_metrics_and_persist(end_now, include_partial=True)
        if funnel_flush_enabled and runner._funnel_enabled and funnel is not None:
            funnel_flush_enabled = flush_prefilter_minutes(
                prefilter, funnel, now=end_now, include_partial=True, log_fn=logger.log,
            )
        if funnel_flush_enabled:
            runner.flush_funnel()
        if funnel is not None:
            try:
                funnel.close()
            except Exception as exc:  # noqa: BLE001
                logger.log("warning", "funnel_close_error", error_type=type(exc).__name__)
        clv_store.close()
        journal.close()
        logger.log("info", "shutdown", exit_code=exit_code, ws_connects=stream.connects, **runner.counters)
        logger.close()
        if log_stream is not None:
            log_stream.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
