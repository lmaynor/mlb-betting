"""scripts/prophetx_paper_clock.py -- MAK-04 ProphetX PAPER CLOCK (live-feed, simulated fills).

Starts the Q9/Q10 paper clock Luc approved on Dec 18, 2026. The clock runs the
production `ProphetXQuoter` with `paper_clock_config` (FALLBACK window
T-60m..T-15m, snapshot cap 120s at the live-tail cadence, Q10 steam protection
armed) against the LIVE BestBook bank as it is written, with a zero-network
simulated client. It is the live counterpart of
`scripts/prophetx_paper_harness.py`: same fold (raw bank records through the
production panel-fair service), same view construction, same adverse-cross
simulated-fill proxy; the differences are the clock (wall time, not virtual),
the feed (the recorder's open stream file, tailed by fd so rotation is
lossless), and persistence (decision log, fills ledger, gate bookkeeping and a
restart state file under the clock home).

SAFETY (hard properties of this process, not configuration):
- The only client constructed is `LiveSimClient` (a `DryRunClient`). No
  ProphetX venue client is imported or constructed anywhere in this process;
  no order can reach any account. The production account is untouched.
- Flags are a LOCAL FileFlagSource under the clock home (ENABLE written by
  the runner; an operator STOP file halts quoting and cancels simulated
  resting quotes). The production GCS ENABLE/STOP gate is never read.
- Fills are simulated under the Part 3 adverse-cross proxy and are labeled
  `simulated: true` in the decision log and in the fills ledger.

SETTLEMENT GAP (stated plainly, Dec 18, 2026): the quoter-side settlement
path exists (`ProphetXQuoter.settle` / `sweep_settlements` over normalized
{external_id, settled, won} rows, `ExposureBook.settle`), but NO producer of
won/lost rows for BestBook-id game-line paper fills exists yet:
- the BestBook bank carries prices, not final scores;
- the NBA games_master carries final scores but is NBA-only, keyed by NBA
  game ids (with the provider game_day+1 dating the Novig lane documented),
  and no live NHL results master exists (the GCS skater master ends
  2026-12-03);
- paper fills are keyed by BestBook line ids (`bb:{line_id}:{side}`) with no
  crosswalk to a results source.
So fills accrue UNSETTLED in the fills ledger, with the full proposition
context captured at fill time (event, league, market type, line value, team,
outcome names, target, stake, fair) so a grader lane can settle them
retroactively without reconstruction. The gate's settled-fill count stays 0
until that grader lands; game-days and fills accrue from day one.

Run mechanism: `run_paper_clock.sh` (in the clock home) flock-guards and
supervises this script per slate; the `prophetx-paper-clock-daily` cron
starts it each morning and verifies it banked decision rows. This script
exits 0 when the slate is done, 3 when no slate is live, 1 on error;
the supervisor restarts it on error while the slate window is open
(startup rehydrates open/filled state from the runner state file).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import prophetx_paper_harness as harness  # noqa: E402  (frozen validation artifact; helpers reused, never modified)
from mlb.execution.prophetx.books import BookView, OutcomeView  # noqa: E402
from mlb.execution.prophetx.panel_fairs import BestBookPanelFairProvider  # noqa: E402
from mlb.execution.prophetx.quoter import (  # noqa: E402
    ENABLE_ENV,
    DecisionLog,
    DryRunClient,
    FileFlagSource,
    ProphetXQuoter,
    paper_clock_config,
)

BB_DIR = harness.BB_DIR
GAME_LINE_TYPES = harness.GAME_LINE_TYPES
SIM_BALANCE_USD = harness.SIM_BALANCE_USD
SIM_CANCEL_ACK_S = harness.SIM_CANCEL_ACK_S  # documented 1.2s ProphetX request pacing
EVAL_THROTTLE_S = harness.EVAL_THROTTLE_S    # 15s min between evals of one market group
POLL_CADENCE_S = 15.0                        # live tail: panel state refreshes continuously; eval throttle is the cadence
HOUSEKEEPING_EVERY_S = 60.0                  # full-group eval pass so TTL / T-15 sweeps / protection run on quiet markets
TAIL_POLL_S = 1.0
SLATE_TAIL_MIN = 45.0                        # keep running this long after the last start (fills cross pregame only; resting quotes are swept at T-15m)

_RECV_T_RE = re.compile(rb'"recv_t":\s*([0-9.]+)')


def utc_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


class LiveSimClient(DryRunClient):
    """Zero-network simulated client for the live paper clock.

    Identical accounting to the harness's SimClient; cancels sleep the
    documented 1.2s pacing interval so the quoter's wall-clock
    `cancel_ack_latency_s` measurement reads the SIMULATED pacing value
    (there is no venue; the latency substrate records the simulation's
    assumption, labeled as such in the clock file).
    """

    def cancel_order(self, order_id=None, external_id=None):
        time.sleep(SIM_CANCEL_ACK_S)
        return super().cancel_order(order_id=order_id, external_id=external_id)

    def cancel_all_orders(self, event_id=None, market_id=None):
        time.sleep(SIM_CANCEL_ACK_S)
        return super().cancel_all_orders(event_id=event_id, market_id=market_id)


class StreamTail:
    """Lossless tail of the recorder's open stream file, by file descriptor.

    The recorder appends to `bestbook_stream.jsonl` and rotates it into
    `bestbook_stream_segNNNN.jsonl(.gz)`. Holding the fd keeps reading the
    rotated inode after the rename; when the path's inode changes we drain
    the old fd to EOF before opening the new file, so no record is lost or
    read twice (a recv_t monotonic guard in the caller is the second belt).
    """

    def __init__(self, path: Path):
        self.path = path
        self._fh = open(path, "rb", buffering=0)
        self._ino = os.fstat(self._fh.fileno()).st_ino
        self._fh.seek(0, os.SEEK_END)
        self.offset = self._fh.tell()
        self._buf = b""

    def _drain(self, out: list[bytes]) -> None:
        while True:
            chunk = self._fh.read(1 << 16)
            if not chunk:
                return
            self.offset += len(chunk)
            self._buf += chunk
            while b"\n" in self._buf:
                line, self._buf = self._buf.split(b"\n", 1)
                if line.strip():
                    out.append(line)

    def read_lines(self) -> list[bytes]:
        out: list[bytes] = []
        try:
            st = os.stat(self.path)
        except OSError:
            st = None
        if st is not None and st.st_ino != self._ino:
            self._drain(out)  # finish the rotated inode first
            try:
                self._fh.close()
            except OSError:
                pass
            self._fh = open(self.path, "rb", buffering=0)
            self._ino = os.fstat(self._fh.fileno()).st_ino
            self.offset = 0
            self._buf = b""
        self._drain(out)
        return out

    def close(self) -> None:
        try:
            self._fh.close()
        except OSError:
            pass


def select_slate(mapping: dict[str, Any], leagues: set[str], now: float) -> tuple[dict[str, float], dict[str, str]]:
    """bb_event_id -> (start epoch, league) for events starting in (now, now+36h]."""
    starts: dict[str, float] = {}
    event_leagues: dict[str, str] = {}
    for entry in (mapping.get("by_our_code") or {}).values():
        if not isinstance(entry, dict):
            continue
        ev, st, lg = entry.get("bb_event_id"), entry.get("start"), entry.get("league")
        if ev and st and lg in leagues:
            ts = harness.parse_iso(st)
            if now < ts <= now + 36 * 3600:
                starts[str(ev)] = ts
                event_leagues[str(ev)] = str(lg)
    return starts, event_leagues


_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def slate_date_of(starts: dict[str, float]) -> str:
    """Modal provider date across the slate's bb_event_ids (nba:2026-12-18-CHI-SAS)."""
    dates = []
    for ev in starts:
        m = _DATE_RE.search(ev)
        if m:
            dates.append(m.group(0))
    if not dates:
        return datetime.fromtimestamp(max(starts.values()), timezone.utc).date().isoformat()
    return Counter(dates).most_common(1)[0][0]


class GateBook:
    """Gate bookkeeping (clock home/gate.json): game-days, fills, settled.

    Settled counts stay 0 until the settlement grader lands (see the module
    docstring's SETTLEMENT GAP). Day fill counts are recomputed from the
    fills ledger at finalize time so restarts cannot double-count.
    """

    def __init__(self, path: Path, ledger_path: Path):
        self.path = path
        self.ledger_path = ledger_path
        if path.exists():
            self.data = json.loads(path.read_text(encoding="utf-8"))
        else:
            self.data = {"days": [], "totals": {"game_days": 0, "fills": 0, "settled": 0}}

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=1, sort_keys=True), encoding="utf-8")

    def ensure_day(self, slate_date: str, events: list[str], log_rel: str) -> None:
        for d in self.data["days"]:
            if d["slate_date"] == slate_date:
                d["events"] = sorted(set(d.get("events", [])) | set(events))
                d["status"] = "running"
                self._save()
                return
        self.data["days"].append(
            {"slate_date": slate_date, "events": sorted(events), "fills": 0, "settled": 0,
             "decision_log": log_rel, "status": "running"}
        )
        self._save()

    def ledger_fills_for(self, slate_date: str) -> int:
        n = 0
        if self.ledger_path.exists():
            with open(self.ledger_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line and json.loads(line).get("slate_date") == slate_date:
                        n += 1
        return n

    def finalize_day(self, slate_date: str) -> None:
        fills = self.ledger_fills_for(slate_date)
        for d in self.data["days"]:
            if d["slate_date"] == slate_date:
                d["fills"] = fills
                d["status"] = "complete"
        days = self.data["days"]
        self.data["totals"] = {
            "game_days": len(days),
            "fills": sum(int(d.get("fills") or 0) for d in days),
            "settled": sum(int(d.get("settled") or 0) for d in days),
        }
        self._save()


def load_mapping(path: Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_from_cache(
    provider: BestBookPanelFairProvider,
    px_extras: dict[str, dict[str, dict[str, Any]]],
    line_ctx: dict[str, dict[str, Any]],
    events: set[str],
    cache_lines: dict[str, Any],
    recv_t: float,
) -> int:
    """Seed panel state from the witness board cache (startup warm-up).

    The live tail alone warms too slowly: poll-batch updates carry only the
    books polled in that batch, and a line's px prices may not reappear for
    a long while, while the snapshots that seed full line state scroll past
    before the follower starts. The witness's board cache holds the full
    current board (px included), so seed from it once, then let the tail
    maintain state. Returns the number of lines the panel accepted.
    """
    seeded = provider.seed_from_cache_lines(cache_lines, recv_t)
    for line in cache_lines.values():
        if not isinstance(line, dict):
            continue
        lid = line.get("id") or ""
        if not lid or (line.get("event") or "") not in events or line.get("type") not in GAME_LINE_TYPES:
            continue
        for p in line.get("prices") or []:
            if p.get("book") == "px" and p.get("side") in ("yes", "no") and p.get("prob") is not None:
                px_extras.setdefault(lid, {})[p["side"]] = {
                    "american": p.get("american"),
                    "size": p.get("size"),
                }
        outcomes = {}
        for o in line.get("outcomes") or []:
            if o.get("side") in ("yes", "no"):
                outcomes[o["side"]] = o.get("name")
        if outcomes:
            line_ctx[lid] = {"outcomes": outcomes, "line": line.get("line"),
                             "team": line.get("team"), "type": line.get("type")}
    return seeded


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clock-home", default=str(Path.home() / "workspace" / "beezy" / "prophetx-paper-clock"))
    ap.add_argument("--mapping", default=str(BB_DIR / "bestbook_mapping.json"))
    ap.add_argument("--stream", default=str(BB_DIR / "bestbook_stream.jsonl"))
    ap.add_argument("--leagues", default="nba,nhl")
    ap.add_argument("--balance", type=float, default=SIM_BALANCE_USD)
    args = ap.parse_args()

    clock_home = Path(args.clock_home)
    clock_home.mkdir(parents=True, exist_ok=True)
    (clock_home / "logs").mkdir(exist_ok=True)
    flags_dir = clock_home / "flags"
    flags_dir.mkdir(exist_ok=True)
    status_path = clock_home / "status.json"
    ledger_path = clock_home / "fills_ledger.jsonl"

    def write_status(**kw: Any) -> None:
        status = {"pid": os.getpid(), "updated_utc": utc_iso(time.time())}
        status.update(kw)
        tmp = status_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(status, indent=1, sort_keys=True), encoding="utf-8")
        tmp.replace(status_path)

    if (flags_dir / "STOP").exists():
        write_status(state="stopped_by_operator_flag")
        print("STOP flag present in clock home; not starting", file=sys.stderr)
        return 0
    (flags_dir / "ENABLE").write_text("1\n", encoding="ascii")

    now0 = time.time()
    mapping = load_mapping(Path(args.mapping))
    leagues = {s.strip() for s in args.leagues.split(",") if s.strip()}
    starts, event_leagues = select_slate(mapping, leagues, now0)
    if not starts:
        write_status(state="no_slate", leagues=sorted(leagues))
        print("no slate events in (now, now+36h]", file=sys.stderr)
        return 3
    slate_date = slate_date_of(starts)
    run_end = max(starts.values()) + SLATE_TAIL_MIN * 60.0
    events = set(starts)

    log_dir = clock_home / "logs" / slate_date
    log_dir.mkdir(parents=True, exist_ok=True)
    decision_log_path = log_dir / "decisions.jsonl"
    state_path = log_dir / "runner_state.json"

    gate = GateBook(clock_home / "gate.json", ledger_path)
    gate.ensure_day(slate_date, sorted(events), str(decision_log_path.relative_to(clock_home)))

    # Fills already banked today (restart dedupe).
    ledger_ids: set[str] = set()
    if ledger_path.exists():
        with open(ledger_path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    ledger_ids.add(json.loads(line).get("external_id"))

    # Restart hydration rows from our own state file (Precondition 4 seam).
    hydration_rows: dict[str, Any] = {"open_orders": [], "filled_unsettled": []}
    if state_path.exists():
        try:
            saved = json.loads(state_path.read_text(encoding="utf-8"))
            hydration_rows = {
                "open_orders": saved.get("open_orders") or [],
                "filled_unsettled": saved.get("filled_unsettled") or [],
            }
        except (ValueError, OSError):
            pass

    pf = harness._load_panel_fair()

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

    px_extras: dict[str, dict[str, dict[str, Any]]] = {}
    line_ctx: dict[str, dict[str, Any]] = {}
    seed_info: dict[str, Any] = {"seeded_lines": 0, "cache_built_utc": None}
    cache_path = BB_DIR / "bestbook_state_cache.json"
    if cache_path.exists():
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                cache = json.load(fh)
            built = harness.parse_iso(cache.get("built_utc") or "")
            if built and now0 - built <= 2 * 3600:
                n = seed_from_cache(provider, px_extras, line_ctx, events,
                                    cache.get("lines") or {}, built)
                seed_info = {"seeded_lines": n, "cache_built_utc": cache.get("built_utc")}
            del cache
        except (ValueError, OSError) as exc:  # noqa: BLE001 -- seeding is a warm-up, never fatal
            print(f"board cache seed skipped: {exc!r}", file=sys.stderr)

    cfg = paper_clock_config(poll_cadence_sec=POLL_CADENCE_S)
    client = LiveSimClient(balance=float(args.balance))
    decision_log = DecisionLog(path=decision_log_path)
    quoter = ProphetXQuoter(
        client,
        provider,
        FileFlagSource(flags_dir),
        decision_log,
        cfg=cfg,
        env={ENABLE_ENV: "1"},
        open_state_provider=lambda: hydration_rows,
    )
    quoter.start()

    needles = [f"{ev}/{mtype}/full".encode() for ev in events for mtype in GAME_LINE_TYPES]
    ctrl = [b'"resync"', b'"snapshot"']
    tail = StreamTail(Path(args.stream))

    last_eval: dict[tuple[str, str], float] = {}
    counts = Counter()
    last_recv_t = 0.0
    stop_requested = {"flag": False}

    def _signal_handler(signum, frame):  # noqa: ANN001
        stop_requested["flag"] = True

    signal.signal(signal.SIGTERM, _signal_handler)
    signal.signal(signal.SIGINT, _signal_handler)

    def track_line_ctx(rec: dict[str, Any]) -> None:
        msg = rec.get("msg") or {}
        if msg.get("type") not in ("snapshot", "update"):
            return
        for line in msg.get("lines") or []:
            lid = line.get("id") or ""
            if not lid:
                continue
            ev = line.get("event") or ""
            if ev not in events or line.get("type") not in GAME_LINE_TYPES:
                continue
            outcomes = {}
            for o in line.get("outcomes") or []:
                if o.get("side") in ("yes", "no"):
                    outcomes[o["side"]] = o.get("name")
            if outcomes:
                line_ctx[lid] = {
                    "outcomes": outcomes,
                    "line": line.get("line"),
                    "team": line.get("team"),
                    "type": line.get("type"),
                }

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
        sample_ts = svc.state.last_msg_t if svc.state.last_msg_t is not None else t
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
            sample_ts=float(sample_ts),
        )

    def append_fill_ledger(external_id: str, view: BookView, outcome_index: int, target: float,
                           stake: float, fair0: float, t: float) -> None:
        if external_id in ledger_ids:
            return
        ledger_ids.add(external_id)
        meta = svc.state.lines[view.market_id]["meta"]
        ctx = line_ctx.get(view.market_id, {})
        row = {
            "external_id": external_id,
            "ts": t,
            "ts_utc": utc_iso(t),
            "slate_date": slate_date,
            "event_id": view.event_id,
            "league": event_leagues.get(view.event_id),
            "market_type": view.market_name,
            "line_id": view.market_id,
            "line_value": ctx.get("line", meta.get("line")),
            "team": ctx.get("team", meta.get("team")),
            "outcome_names": ctx.get("outcomes", {}),
            "outcome_index": outcome_index,
            "filled_side": "yes" if outcome_index == 0 else "no",
            "target_prob": target,
            "stake_usd": stake,
            "fair_at_fill": fair0,
            "simulated": True,
            "settlement": "PENDING_GRADER",
        }
        with open(ledger_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")

    def check_simulated_fills(view: BookView, t: float) -> None:
        # Same deliberate introspection of quoter internals as the harness:
        # the adverse-cross proxy fills a resting simulated quote when the
        # panel fair for its side crosses below its resting target.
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
                stake = float(quoter.exposure.open_quotes.get(external_id) or 0.0)
                append_fill_ledger(external_id, view, outcome_index, float(target), stake, fair0, t)
                quoter.on_order_update(external_id, "filled", simulated=True)
                counts["fills"] += 1

    def persist_runner_state() -> None:
        rows_open = [
            {
                "external_id": ext,
                "market_id": quoter._orders_meta[ext][0],
                "outcome_index": quoter._orders_meta[ext][1],
                "stake_usd": stake,
                "ts": quoter._open_ts.get(ext),
            }
            for ext, stake in quoter.exposure.open_quotes.items()
            if ext in quoter._orders_meta
        ]
        rows_filled = [
            {"external_id": ext, "market_id": mid, "outcome_index": idx, "stake_usd": stake}
            for ext, (mid, idx, stake) in quoter.exposure.filled_unsettled.items()
        ]
        tmp = state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"open_orders": rows_open, "filled_unsettled": rows_filled}, indent=1), encoding="utf-8")
        tmp.replace(state_path)

    def evaluate_group(ev: str, mtype: str, t: float) -> None:
        view = build_view(ev, mtype, t)
        if view is None:
            return
        last_eval[(ev, mtype)] = t
        quoter.quote_cycle([view])
        counts["evals"] += 1
        check_simulated_fills(view, t)

    write_status(state="running", slate_date=slate_date, events=sorted(events),
                 run_end_utc=utc_iso(run_end), hydrated=hydration_rows, seed=seed_info)
    print(f"paper clock: slate {slate_date}, {len(events)} events, run_end {utc_iso(run_end)}, seed={seed_info}", flush=True)

    last_housekeeping = 0.0
    last_status = 0.0
    try:
        while time.time() < run_end and not stop_requested["flag"]:
            lines = tail.read_lines()
            affected_groups: set[tuple[str, str]] = set()
            # The fd tail reads each record exactly once (see StreamTail), so
            # no de-dup guard is applied; records fold in stream order.
            for raw in lines:
                m = _RECV_T_RE.search(raw[:64])
                if m is None:
                    continue
                rt = float(m.group(1))
                if rt > last_recv_t:
                    last_recv_t = rt
                svc.note_poll(rt)
                if not any(n in raw for n in needles) and not any(c in raw for c in ctrl):
                    continue
                try:
                    rec = json.loads(raw)
                except (ValueError, UnicodeDecodeError):
                    continue
                if rec.get("recv_t") is None:
                    continue
                counts["records_folded"] += 1
                affected = svc.apply_record(rec)
                harness._update_px_extras(px_extras, svc.state.lines, rec)
                track_line_ctx(rec)
                for lid in affected or []:
                    ls = svc.state.lines.get(lid)
                    if ls is not None:
                        affected_groups.add((ls["meta"]["bb_event"], ls["meta"]["market"]))
            t = time.time()
            for (ev, mtype) in sorted(affected_groups):
                if t - last_eval.get((ev, mtype), -1e18) >= EVAL_THROTTLE_S:
                    evaluate_group(ev, mtype, t)
            if t - last_housekeeping >= HOUSEKEEPING_EVERY_S:
                last_housekeeping = t
                for ev in sorted(events):
                    for mtype in GAME_LINE_TYPES:
                        evaluate_group(ev, mtype, t)
                persist_runner_state()
            if t - last_status >= 15.0:
                last_status = t
                write_status(state="running", slate_date=slate_date, events=sorted(events),
                             run_end_utc=utc_iso(run_end), counts=dict(counts),
                             last_recv_t=last_recv_t, open_quotes=len(quoter.exposure.open_quotes),
                             filled_unsettled=len(quoter.exposure.filled_unsettled))
            if not lines:
                time.sleep(TAIL_POLL_S)
    finally:
        try:
            quoter.cancel_all_open("SLATE_END" if not stop_requested["flag"] else "SIGNAL")
        except Exception:  # noqa: BLE001
            pass
        decision_log.flush()
        persist_runner_state()
        gate.finalize_day(slate_date)
        tail.close()
        write_status(state="done", slate_date=slate_date, counts=dict(counts),
                     fills_ledger_total=gate.ledger_fills_for(slate_date))
    print(f"paper clock: slate {slate_date} done; counts={dict(counts)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
