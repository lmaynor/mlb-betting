"""Standalone driver simulating one supervised OPS-223 service start per invocation.

Mirrors `runner.main()`'s construction order and wiring with an injected clock and an
append-only StubTransport (no network, no credentials, no venue contact). Used by
`tests/test_control_stop_rehearsal.py` to exercise the full service stack across
pre-stop, exact-stop, post-stop, supervised-restart, mid-run transition, and
post-stop cancel-resting scenarios.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                        # noqa: E402
import manifest                                                 # noqa: E402
from consensus_tape import TapeConsensus                        # noqa: E402
from engine import ENABLE_ENV_FLAG, Engine                      # noqa: E402
from journal import Journal                                     # noqa: E402
from mlb.execution.kalshi.espn_tipoff import (                  # noqa: E402
    GameState, GameStateSnapshot,
)
from risk import RiskConfig                                     # noqa: E402
from runner import ParticipationRunner, QuotesStopTransportGuard  # noqa: E402

ET = ZoneInfo("America/New_York")


class StubTransport:
    """Append-only stub venue transport recording every call to venue_log.jsonl."""

    def __init__(self, log_path: str):
        self._log_path = log_path
        self.last_429 = None

    def _record(self, op: str, *args) -> None:
        with open(self._log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"op": op, "args": list(args)}) + "\n")
            fh.flush()

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str) -> tuple[str, float]:
        self._record("send_quote", rfq_id, yes_bid, no_bid)
        return f"vq-{rfq_id}", 5.0

    def delete_quote(self, venue_quote_id: str) -> dict:
        self._record("delete_quote", venue_quote_id)
        return {}

    def confirm_quote(self, venue_quote_id: str, rfq_id: str) -> dict:
        self._record("confirm_quote", venue_quote_id, rfq_id)
        return {}


def _phase_dates(now: float) -> tuple[float, str, str]:
    game_start = now + 1800.0
    d = datetime.fromtimestamp(game_start, ET)
    date_str = d.strftime("%Y-%m-%d")
    tick = d.strftime("%y%b").upper() + d.strftime("%d")
    return game_start, date_str, tick


def _append_tape_rows(tape_path: str, now: float) -> None:
    _game_start, date_str, _tick = _phase_dates(now)
    source_ts = now - 0.5
    rows = []
    for tk, ev in (
        ("LEG1", f"nba:{date_str}-CHI-MIA"),
        ("LEG2", f"nba:{date_str}-POR-BOS"),
    ):
        for book in ("dk", "fd"):
            rows.append({
                "tk": tk, "book": book, "side": "yes", "prob": 0.50,
                "t": source_ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
            rows.append({
                "tk": tk, "book": book, "side": "no", "prob": 0.50,
                "t": source_ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
    mode = "a" if os.path.exists(tape_path) else "w"
    with open(tape_path, mode, encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
        fh.flush()


def _espn_snapshot(now: float) -> GameStateSnapshot:
    game_start, date_str, _tick = _phase_dates(now)
    k1 = f"nba:{date_str}:CHI@MIA"
    k2 = f"nba:{date_str}:POR@BOS"
    games = {
        k1: GameState(k1, "e1", game_start, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
        k2: GameState(k2, "e2", game_start, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
    }
    return GameStateSnapshot(games=games, fetched_at=now)


def _live_rfq_id(prefix: str, cfg: cand.CandidateConfig) -> str:
    for i in range(100):
        rid = f"{prefix}-{i}"
        if cand.split_arm(rid, cfg) == "live":
            return rid
    raise RuntimeError(f"no live-arm rfq_id found for prefix {prefix!r}")


def _rfq_msg(rid: str, tick: str) -> dict:
    return {
        "id": rid,
        "market_ticker": "KXMVECROSS-TEST",
        "mve_selected_legs": [
            {"event_ticker": f"KXNBAGAME-{tick}CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": f"KXNBAGAME-{tick}PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "contracts_fp": "1.00",
        "allowed_leg_misses": 0,
    }


def _read_venue_log(log_path: str) -> tuple[int, list[str]]:
    if not os.path.exists(log_path):
        return 0, []
    sends = 0
    deletes: list[str] = []
    with open(log_path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("op") == "send_quote":
                sends += 1
            elif rec.get("op") == "delete_quote":
                args = rec.get("args") or []
                if args:
                    deletes.append(str(args[0]))
    return sends, deletes


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OPS-223 service-level QUOTES_STOP rehearsal driver")
    p.add_argument("--state-dir", required=True)
    p.add_argument("--now", type=float, required=True)
    p.add_argument("--rfq-prefix", required=True)
    p.add_argument("--result", required=True)
    p.add_argument("--cancel-resting", action="store_true")
    p.add_argument("--transition-to", type=float, default=None)
    return p


def _step_result(
    journal: Journal,
    venue_log_path: str,
    rid: str,
    decision,
    *,
    cancelled: int | None = None,
) -> dict:
    q = journal.quote_for_rfq(rid)
    venue_sends, venue_deletes = _read_venue_log(venue_log_path)
    out = {
        "rfq_id": rid,
        "action": decision.action if decision is not None else None,
        "reason": decision.reason if decision is not None else None,
        "quote_state": q["state"] if q is not None else None,
        "sends_paused": bool(journal.meta_get("sends_paused")),
        "venue_sends": venue_sends,
        "venue_deletes": venue_deletes,
    }
    if cancelled is not None:
        out["cancelled"] = cancelled
    return out


def _write_result(path: str, payload: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    state_dir = os.path.abspath(args.state_dir)
    os.makedirs(state_dir, exist_ok=True)

    # (1) Mirror runner.main() step 1: verify frozen manifest first.
    if not manifest.verify():
        sys.stderr.write("manifest.verify() failed\n")
        return 1

    journal_path = os.path.join(state_dir, "journal.sqlite3")
    venue_log_path = os.path.join(state_dir, "venue_log.jsonl")
    tape_path = os.path.join(state_dir, "tape.jsonl")

    journal = Journal(journal_path)
    stub = StubTransport(venue_log_path)
    clock_ref = [float(args.now)]

    def clock() -> float:
        return clock_ref[0]

    # Wire the stack identically to runner.main(): Engine receives the guard,
    # ParticipationRunner receives the raw transport.
    cfg = cand.CandidateConfig()
    risk_cfg = RiskConfig()
    engine = Engine(
        journal,
        cfg=cfg,
        risk_cfg=risk_cfg,
        transport=QuotesStopTransportGuard(stub, clock=clock),
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
    )

    _append_tape_rows(tape_path, clock_ref[0])
    tape = TapeConsensus(tape_path)
    tape.poll()
    snap_ref = [_espn_snapshot(clock_ref[0])]

    runner = ParticipationRunner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=lambda: snap_ref[0],
        client=None,
        transport=stub,
        clock=clock,
        funnel=None,
        fee_reconciler=None,
    )

    try:
        _gs1, _date1, tick1 = _phase_dates(clock_ref[0])
        rid1 = _live_rfq_id(args.rfq_prefix, cfg)
        dec1 = runner.handle_event("rfq_created", _rfq_msg(rid1, tick1), received_ts=clock_ref[0])

        if args.transition_to is not None:
            step1 = _step_result(journal, venue_log_path, rid1, dec1)
            step1["venue_sends_after_step1"] = step1["venue_sends"]

            new_now = float(args.transition_to)
            clock_ref[0] = new_now
            _append_tape_rows(tape_path, new_now)
            tape.poll()
            snap_ref[0] = _espn_snapshot(new_now)

            _gs2, _date2, tick2 = _phase_dates(new_now)
            rid2 = _live_rfq_id(f"{args.rfq_prefix}b", cfg)
            dec2 = runner.handle_event("rfq_created", _rfq_msg(rid2, tick2), received_ts=new_now)
            cancelled = runner.cancel_all_resting("stop_rehearsal") if args.cancel_resting else None
            step2 = _step_result(journal, venue_log_path, rid2, dec2, cancelled=cancelled)
            _write_result(args.result, {"step1": step1, "step2": step2})
        else:
            cancelled = runner.cancel_all_resting("stop_rehearsal") if args.cancel_resting else None
            payload = _step_result(journal, venue_log_path, rid1, dec1, cancelled=cancelled)
            _write_result(args.result, payload)
    finally:
        journal.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
