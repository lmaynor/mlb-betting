"""scripts/prophetx_paper_harness.py -- MAK-04 ProphetX paper-clock dry validation harness.

Purpose:
  Drive the production `ProphetXQuoter` (mlb.execution.prophetx.quoter) over the
  banked BestBook Dec 17, 2026 tape through the production panel-fair service
  (`panel_fair.FairService`), and verify from the resulting JSONL decision log
  that the MAK-04 paper-clock substrate produces:
    - `DECISION_TICK` records with per-book ages and a designated leader
    - `QUOTED` placements
    - `RESTING_PULL` records carrying non-empty `trigger` payloads
    - Cancel events (`RESTING_PULL`, `ORDER_CLOSED` ttl_expired, `CANCEL_ALL`)
      carrying `cancel_ack_latency_s`
    - Simulated `FILLED` records labeled `simulated=True`
    - Restart-hydration parity on `ExposureBook.committed()`

Safety & assumptions:
  - ZERO venue contact: local files only (banked BestBook tape + local
    panel-fair service), an offline `DryRunClient` subclass (`SimClient`), and
    a local `FileFlagSource`.
  - All fills are simulated under an adverse-cross proxy: a resting simulated
    quote fills when the panel fair for its side crosses below its resting
    target at a later evaluation tick (Part 3 "taken" definition).
  - Balance ($200.00 USD) is a paper fixture assumption, not a live account
    balance.
  - `--config paper` runs the Q9/Q10 FALLBACK-window configuration
    (`paper_clock_config`, T-60m..T-15m with in-window steam protection);
    `--config default` runs `ProphetXQuoterConfig()` as a machinery control.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mlb.execution.prophetx.books import BookView, OutcomeView  # noqa: E402
from mlb.execution.prophetx.panel_fairs import (  # noqa: E402
    BestBookPanelFairProvider,
    _load_panel_fair,
)
from mlb.execution.prophetx.quoter import (  # noqa: E402
    ENABLE_ENV,
    DecisionLog,
    DryRunClient,
    FileFlagSource,
    ProphetXQuoter,
    ProphetXQuoterConfig,
    paper_clock_config,
)

BB_DIR = Path.home() / "workspace" / "beezy" / "bestbook-eval"
CACHE_WRITE_CADENCE_S = 900.0  # bestbook_witness BOARD_CACHE_SAVE_S
EVAL_THROTTLE_S = 15.0         # min tape seconds between evals of one market group
GAME_LINE_TYPES = ("moneyline", "spread", "total")
SIM_CANCEL_ACK_S = 1.2         # documented ProphetX request pacing; simulated venue ack latency
SIM_BALANCE_USD = 200.0        # paper fixture assumption

_RECV_T_RE = re.compile(rb'"recv_t":\s*([0-9.]+)')


class _VirtualClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


class SimClient(DryRunClient):
    """Offline DryRunClient that advances the virtual clock by SIM_CANCEL_ACK_S on cancel."""

    def __init__(self, clock: _VirtualClock, balance: float = SIM_BALANCE_USD):
        super().__init__(balance=balance)
        self._clock = clock

    def cancel_order(self, order_id=None, external_id=None):
        # The venue ack arrives after one pacing interval on the quoter clock;
        # advancing the shared virtual clock is what makes the quoter's
        # cancel_ack_latency_s measurement read 1.2s in simulation.
        self._clock.t += SIM_CANCEL_ACK_S
        return super().cancel_order(order_id=order_id, external_id=external_id)


def parse_iso(text: str) -> float:
    t = text.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    return datetime.fromisoformat(t).timestamp()


def segment_paths(t_lo: float, t_hi: float) -> list[Path]:
    """Segment files whose mtime window can intersect [t_lo, t_hi]."""
    out = []
    for p in sorted(BB_DIR.glob("bestbook_stream_seg*.jsonl*")):
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        if mt >= t_lo - 700 and mt <= t_hi + 3600:
            out.append(p)

    def segnum(p: Path) -> int:
        name = p.name
        digits = "".join(ch for ch in name.split("seg")[1].split(".")[0] if ch.isdigit())
        return int(digits) if digits else 0

    return sorted(out, key=segnum)


def _recv_t_of(raw: bytes) -> float | None:
    """Cheap recv_t extraction from the record head before full JSON parse."""
    m = _RECV_T_RE.search(raw[:64])
    return float(m.group(1)) if m else None


def iter_window_records(paths: list[Path], needles: list[bytes], t_lo: float, t_hi: float, on_any=None):
    """Yield bank records in [t_lo, t_hi] whose raw bytes mention a needle."""
    ctrl = [b'"resync"', b'"snapshot"']
    for path in paths:
        opener = gzip.open if path.suffix == ".gz" else open
        try:
            with opener(path, "rb") as fh:
                for raw in fh:
                    rt = _recv_t_of(raw)
                    if rt is None or not (t_lo <= rt <= t_hi):
                        continue
                    if on_any is not None:
                        on_any(rt)
                    if not any(n in raw for n in needles) and not any(c in raw for c in ctrl):
                        continue
                    try:
                        rec = json.loads(raw)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if rec.get("recv_t") is None:
                        continue
                    yield rec
        except (OSError, EOFError):
            continue


def _update_px_extras(
    px_extras: dict[str, dict[str, dict[str, Any]]],
    tracked_lines: dict[str, Any],
    rec: dict[str, Any],
) -> None:
    """Track px `american` and `size` alongside PanelState.

    `PanelState._price_val` keeps only `{prob, fee, since, book_ts, recv_t}`,
    stripping `american` and `size`. Mirroring resync/removed/upsert/removed_prices
    here preserves real banked `px` touch sizes for `OutcomeView.touch_qty`.
    """
    msg = rec.get("msg") or {}
    mtype = msg.get("type")
    if mtype == "resync":
        px_extras.clear()
        return
    if mtype not in ("snapshot", "update"):
        return
    for lid in msg.get("removed") or []:
        px_extras.pop(lid, None)
    for line in msg.get("lines") or []:
        lid = line.get("id") or ""
        if lid not in tracked_lines:
            continue
        for p in line.get("prices") or []:
            if p.get("book") == "px" and p.get("side") in ("yes", "no") and p.get("prob") is not None:
                px_extras.setdefault(lid, {})[p["side"]] = {
                    "american": p.get("american"),
                    "size": p.get("size"),
                }
    for p in msg.get("prices") or []:
        lid = p.get("line") or ""
        if lid in tracked_lines and p.get("book") == "px" and p.get("side") in ("yes", "no") and p.get("prob") is not None:
            px_extras.setdefault(lid, {})[p["side"]] = {
                "american": p.get("american"),
                "size": p.get("size"),
            }
    for p in msg.get("removed_prices") or []:
        if p.get("book") == "px":
            lid = p.get("line") or ""
            if lid in px_extras:
                px_extras[lid].pop(p.get("side"), None)


def _summarize_log(
    decision_log_path: Path,
    restart_log_path: Path,
    *,
    config_name: str,
    poll_cadence_sec: float,
    window_start: str,
    window_end: str,
    mapping_path: str,
    records_folded: int,
    eval_ticks: int,
    events: set[str],
    markets_seen: set[str],
    committed_before: float,
    committed_after_hydration: float,
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    if decision_log_path.exists():
        with open(decision_log_path, "r", encoding="ascii") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    records.append(json.loads(line))

    by_event: Counter[str] = Counter()
    eval_by_outcome_reason: Counter[str] = Counter()
    pull_by_reason: Counter[str] = Counter()
    closed_by_reason: Counter[str] = Counter()
    decision_ticks: list[dict[str, Any]] = []
    resting_pulls: list[dict[str, Any]] = []
    ttl_closed: list[dict[str, Any]] = []
    cancel_alls: list[dict[str, Any]] = []
    filled_records: list[dict[str, Any]] = []

    for r in records:
        ev = str(r.get("event") or "")
        by_event[ev] += 1
        if ev == "DECISION_TICK":
            decision_ticks.append(r)
        elif ev == "EVALUATION":
            outcome = str(r.get("outcome") or "")
            reason = str(r.get("reason") or "")
            key = f"{outcome}:{reason}" if reason else outcome
            eval_by_outcome_reason[key] += 1
        elif ev == "RESTING_PULL":
            resting_pulls.append(r)
            pull_by_reason[str(r.get("reason") or "")] += 1
        elif ev == "ORDER_CLOSED":
            reason = str(r.get("reason") or "")
            closed_by_reason[reason] += 1
            if reason == "ttl_expired":
                ttl_closed.append(r)
        elif ev == "CANCEL_ALL":
            cancel_alls.append(r)
        elif ev == "FILLED":
            filled_records.append(r)

    n_ticks = len(decision_ticks)
    n_with_leader = sum(1 for r in decision_ticks if r.get("leader_book") is not None)
    leader_coverage = (n_with_leader / n_ticks) if n_ticks else None

    all_pulls_have_trigger = all(
        isinstance(r.get("trigger"), dict) and len(r["trigger"]) > 0
        for r in resting_pulls
    )

    pull_ttl_records = resting_pulls + ttl_closed
    pull_ttl_have_ack = all(r.get("cancel_ack_latency_s") is not None for r in pull_ttl_records)
    cancel_all_covers = bool(cancel_alls) and all(
        isinstance(r.get("cancel_ack_latency_s"), dict)
        and len(r["cancel_ack_latency_s"]) == int(r.get("count") or 0)
        and all(v is not None for v in r["cancel_ack_latency_s"].values())
        for r in cancel_alls
    )
    all_cancels_have_ack_latency = bool(pull_ttl_have_ack and cancel_all_covers)

    fills_all_simulated = all(r.get("simulated") is True for r in filled_records)

    latencies = [
        float(r["cancel_ack_latency_s"])
        for r in pull_ttl_records
        if r.get("cancel_ack_latency_s") is not None
    ]
    ack_dist = (
        {"n": len(latencies), "min": min(latencies), "max": max(latencies)}
        if latencies
        else {"n": 0, "min": None, "max": None}
    )

    restart_hydration = {"open_orders": 0, "filled_unsettled": 0}
    if restart_log_path.exists():
        with open(restart_log_path, "r", encoding="ascii") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if rec.get("event") == "SESSION_START":
                    hyd = rec.get("hydration") or {}
                    restart_hydration = {
                        "open_orders": int(hyd.get("open_orders") or 0),
                        "filled_unsettled": int(hyd.get("filled_unsettled") or 0),
                    }

    return {
        "config": config_name,
        "poll_cadence_sec": poll_cadence_sec,
        "window": {"start": window_start, "end": window_end},
        "mapping": mapping_path,
        "records_folded": records_folded,
        "eval_ticks": eval_ticks,
        "slate_events": sorted(events),
        "markets_seen_count": len(markets_seen),
        "markets_seen": sorted(markets_seen),
        "counts": {
            "SESSION_START": by_event.get("SESSION_START", 0),
            "DECISION_TICK": by_event.get("DECISION_TICK", 0),
            "EVALUATION_total": by_event.get("EVALUATION", 0),
            "EVALUATION_by_outcome_reason_top": dict(eval_by_outcome_reason.most_common(15)),
            "QUOTED": by_event.get("QUOTED", 0),
            "RESTING_PULL": by_event.get("RESTING_PULL", 0),
            "RESTING_PULL_by_reason": dict(pull_by_reason.most_common()),
            "ORDER_CLOSED": by_event.get("ORDER_CLOSED", 0),
            "ORDER_CLOSED_by_reason": dict(closed_by_reason.most_common()),
            "CANCEL_ALL": by_event.get("CANCEL_ALL", 0),
            "FILLED": by_event.get("FILLED", 0),
            "by_event": dict(by_event),
        },
        "leader_coverage": leader_coverage,
        "validation": {
            "all_pulls_have_trigger": all_pulls_have_trigger,
            "all_cancels_have_ack_latency": all_cancels_have_ack_latency,
            "fills_all_simulated": fills_all_simulated,
            "cancel_ack_latency_s": ack_dist,
        },
        "restart_check": {
            "open_orders": restart_hydration["open_orders"],
            "filled_unsettled": restart_hydration["filled_unsettled"],
            "committed_before": committed_before,
            "committed_after_hydration": committed_after_hydration,
            "match": abs(committed_after_hydration - committed_before) <= 1e-9,
        },
        "balance_assumption_usd": SIM_BALANCE_USD,
        "balance_assumption_label": "paper fixture",
        "fill_model": (
            "adverse-cross proxy: a resting simulated quote fills when the panel fair for "
            "its side crosses below its target at a later eval tick (Part 3 'taken' definition); "
            "all fills are simulated, no venue contact"
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapping", default=str(BB_DIR / "bestbook_mapping_2026-12-17.json"))
    ap.add_argument("--window-start", default="2026-12-17T20:05:00Z")
    ap.add_argument("--window-end", default="2026-12-18T03:30:00Z")
    ap.add_argument("--leagues", default="nba,nhl")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--config", choices=("paper", "default"), default="paper")
    ap.add_argument("--poll-cadence-sec", type=float, default=900.0)
    args = ap.parse_args()

    t_lo, t_hi = parse_iso(args.window_start), parse_iso(args.window_end)
    leagues = {s.strip() for s in args.leagues.split(",") if s.strip()}

    with open(args.mapping, "r", encoding="utf-8") as fh:
        mapping = json.load(fh)
    starts: dict[str, float] = {}
    event_leagues: dict[str, str] = {}
    events: set[str] = set()
    for entry in (mapping.get("by_our_code") or {}).values():
        if not isinstance(entry, dict):
            continue
        ev, st = entry.get("bb_event_id"), entry.get("start")
        lg = entry.get("league")
        if ev and st and lg in leagues:
            ts = parse_iso(st)
            if t_lo - 4 * 3600 <= ts <= t_hi:
                starts[ev] = ts
                event_leagues[ev] = str(lg)
                events.add(ev)
    if not events:
        print("no slate events in window", file=sys.stderr)
        return 2

    pf = _load_panel_fair()

    def line_filter(meta) -> bool:
        return (
            meta.get("bb_event") in events
            and meta.get("market") in GAME_LINE_TYPES
            and meta.get("period") == "full"
            and not meta.get("player")
        )

    svc = pf.FairService(line_filter=line_filter)
    for ev, ts in starts.items():
        svc.set_start(ev, ts)

    provider = BestBookPanelFairProvider(line_filter=line_filter)
    provider.service = svc

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    flag_dir = out_dir / f"flags_{args.config}"
    flag_dir.mkdir(parents=True, exist_ok=True)
    stop_file = flag_dir / "STOP"
    if stop_file.exists():
        stop_file.unlink()
    (flag_dir / "ENABLE").write_text("1\n", encoding="ascii")
    flag_source = FileFlagSource(flag_dir)

    decision_log_path = out_dir / f"paper_decisions_{args.config}.jsonl"
    restart_log_path = out_dir / f"restart_decisions_{args.config}.jsonl"
    for p in (decision_log_path, restart_log_path):
        if p.exists():
            p.unlink()

    clock = _VirtualClock()
    clock.t = t_lo
    env = {ENABLE_ENV: "1"}
    cfg = (
        paper_clock_config(poll_cadence_sec=args.poll_cadence_sec)
        if args.config == "paper"
        else ProphetXQuoterConfig()
    )
    client = SimClient(clock, balance=SIM_BALANCE_USD)
    decision_log = DecisionLog(path=decision_log_path, clock=clock)
    quoter = ProphetXQuoter(
        client,
        provider,
        flag_source,
        decision_log,
        cfg=cfg,
        clock=clock,
        env=env,
        open_state_provider=lambda: {"open_orders": [], "filled_unsettled": []},
    )
    quoter.start()

    needles = [f"{ev}/{mtype}/full".encode() for ev in events for mtype in GAME_LINE_TYPES]
    paths = segment_paths(t_lo, t_hi)

    first_t: float | None = None
    n_records = 0
    eval_ticks = 0
    last_eval: dict[tuple[str, str], float] = {}
    markets_seen: set[str] = set()
    px_extras: dict[str, dict[str, dict[str, Any]]] = {}

    def cache_write_before(t: float) -> float:
        base = first_t if first_t is not None else t_lo
        return base + math.floor((t - base) / CACHE_WRITE_CADENCE_S) * CACHE_WRITE_CADENCE_S

    def px_mid(line_id: str) -> float | None:
        ls = svc.state.lines.get(line_id)
        if ls is None:
            return None
        py = ls["prices"].get(("px", "yes"))
        pn = ls["prices"].get(("px", "no"))
        if not py or not pn or py.get("prob") is None or pn.get("prob") is None:
            return None
        denom = py["prob"] + pn["prob"]
        if denom <= 0:
            return None
        return py["prob"] / denom

    def main_rung(event: str, mtype: str) -> str | None:
        best, best_dist = None, None
        for lid, ls in svc.state.lines.items():
            meta = ls["meta"]
            if meta["bb_event"] != event or meta["market"] != mtype:
                continue
            mid = px_mid(lid)
            if mid is None:
                continue
            dist = abs(mid - 0.5)
            if best_dist is None or dist < best_dist or (dist == best_dist and lid < best):
                best, best_dist = lid, dist
        return best

    def build_view(event: str, mtype: str, t: float) -> BookView | None:
        line_id = main_rung(event, mtype)
        if line_id is None:
            return None
        ls = svc.state.lines[line_id]
        meta = ls["meta"]
        py = ls["prices"].get(("px", "yes"))
        pn = ls["prices"].get(("px", "no"))
        if not py or not pn or py.get("prob") is None or pn.get("prob") is None:
            return None
        py_prob = float(py["prob"])
        pn_prob = float(pn["prob"])
        px_ex = px_extras.get(line_id, {})
        py_ex = px_ex.get("yes") or {}
        pn_ex = px_ex.get("no") or {}
        yes_ov = OutcomeView(
            strike_id=f"bb:{line_id}:yes",
            name="yes",
            best_prob=py_prob,
            best_price=float(py.get("american") if py.get("american") is not None else (py_ex.get("american") or 0.0)),
            touch_qty=float(py.get("size") if py.get("size") is not None else (py_ex.get("size") or 0.0)),
        )
        no_ov = OutcomeView(
            strike_id=f"bb:{line_id}:no",
            name="no",
            best_prob=pn_prob,
            best_price=float(pn.get("american") if pn.get("american") is not None else (pn_ex.get("american") or 0.0)),
            touch_qty=float(pn.get("size") if pn.get("size") is not None else (pn_ex.get("size") or 0.0)),
        )
        league = event_leagues.get(event) or (event.split(":")[0] if ":" in event else "")
        return BookView(
            event_id=event,
            event_name=event,
            tournament=league.upper(),
            tournament_id=0,
            market_id=line_id,
            market_name=mtype,
            market_type=mtype,
            category="Game Lines",
            line=meta.get("line"),
            scheduled_ts=starts[event],
            mins_to_start=(starts[event] - t) / 60.0,
            outcomes=(yes_ov, no_ov),
            spread=py_prob + pn_prob - 1.0,
            sample_ts=cache_write_before(t),
        )

    def check_simulated_fills(view: BookView, t: float) -> None:
        # Deliberately introspects quoter internals (_orders_meta, _resting, _open_ts)
        # in this offline harness to implement the Part 3 adverse-cross fill proxy.
        for external_id in list(quoter.exposure.open_quotes):
            meta = quoter._orders_meta.get(external_id)
            if meta is None or meta[0] != view.market_id:
                continue
            resting_entry = quoter._resting.get(external_id)
            if resting_entry is None:
                continue
            open_ts = quoter._open_ts.get(external_id)
            if open_ts is None or not (open_ts < t):
                continue
            detail = svc.fair("prophetx", view.event_id, view.market_id, as_of=t)
            if not detail.get("valid") or detail.get("prob") is None:
                continue
            fair0 = float(detail["prob"])
            outcome_index = meta[1]
            rq, _ = resting_entry
            side_fair = fair0 if outcome_index == 0 else (1.0 - fair0)
            target = rq.target_prob0 if outcome_index == 0 else rq.target_prob1
            if side_fair < target:
                quoter.on_order_update(external_id, "filled", simulated=True)

    for rec in iter_window_records(paths, needles, t_lo, t_hi, on_any=svc.note_poll):
        rt = float(rec["recv_t"])
        if first_t is None:
            first_t = rt
        n_records += 1
        affected = svc.apply_record(rec)
        _update_px_extras(px_extras, svc.state.lines, rec)
        groups = set()
        for lid in affected:
            ls = svc.state.lines.get(lid)
            if ls is not None:
                groups.add((ls["meta"]["bb_event"], ls["meta"]["market"]))
        clock.t = rt
        for (ev, mtype) in sorted(groups):
            if rt - last_eval.get((ev, mtype), -1e18) < EVAL_THROTTLE_S:
                continue
            last_eval[(ev, mtype)] = rt
            view = build_view(ev, mtype, rt)
            if view is None:
                continue
            markets_seen.add(view.market_id)
            quoter.quote_cycle([view])
            eval_ticks += 1
            check_simulated_fills(view, rt)

    # Capture pre-cancel exposure state for restart-hydration verification.
    committed_before = quoter.exposure.committed()
    rows_open = [
        {
            "external_id": ext,
            "market_id": quoter._orders_meta[ext][0],
            "outcome_index": quoter._orders_meta[ext][1],
            "stake_usd": stake,
            "ts": quoter._open_ts.get(ext),
        }
        for ext, stake in quoter.exposure.open_quotes.items()
    ]
    rows_filled = [
        {
            "external_id": ext,
            "market_id": mid,
            "outcome_index": idx,
            "stake_usd": stake,
        }
        for ext, (mid, idx, stake) in quoter.exposure.filled_unsettled.items()
    ]

    quoter.cancel_all_open("HARNESS_END")
    decision_log.flush()

    restart_log = DecisionLog(path=restart_log_path, clock=clock)
    quoter2 = ProphetXQuoter(
        SimClient(clock, balance=SIM_BALANCE_USD),
        provider,
        flag_source,
        restart_log,
        cfg=cfg,
        clock=clock,
        env=env,
        open_state_provider=lambda: {"open_orders": rows_open, "filled_unsettled": rows_filled},
    )
    quoter2.start()
    restart_log.flush()
    committed_after_hydration = quoter2.exposure.committed()

    summary = _summarize_log(
        decision_log_path,
        restart_log_path,
        config_name=args.config,
        poll_cadence_sec=args.poll_cadence_sec,
        window_start=args.window_start,
        window_end=args.window_end,
        mapping_path=args.mapping,
        records_folded=n_records,
        eval_ticks=eval_ticks,
        events=events,
        markets_seen=markets_seen,
        committed_before=committed_before,
        committed_after_hydration=committed_after_hydration,
    )
    summary_path = out_dir / f"paper_summary_{args.config}.json"
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
