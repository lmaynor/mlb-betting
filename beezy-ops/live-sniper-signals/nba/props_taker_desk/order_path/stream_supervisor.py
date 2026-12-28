#!/usr/bin/env python3
"""OPS-87 Trim 2 — streaming executor feed supervisor (SHADOW ONLY).

WHY THIS EXISTS (KALSHI-LATENCY-BUDGET-2026-12-07.md, trim 2): the
canary executor consumes a dated typed feed
(``feeds/feed_live_v1_<date>.jsonl``) that a human builds in a batch
per slate by running ``build_executor_feed.py``. The machine time in
the whole path is ~1.5 s; the batch build + manual executor run adds
an operator-timed gap that was hours on Dec 4. This supervisor removes
that seam: it tails the desk's ``shadow_decisions.jsonl`` as rows are
written, keeps the exact candidate pool the batch builder would see,
and re-runs the builder's own ``build_feed`` on every arrival, writing
the typed feed + manifest continuously instead of once per slate.

THE INTEGRITY CONTRACT IS PRESERVED IN SUBSTANCE, BY CONSTRUCTION:
  - The supervisor emits only typed ``prop_order_feed_v1`` rows with
    an adjacent manifest, produced by ``build_executor_feed.build_feed``
    itself (same filter, same reboot-window exclusion, same dedupe,
    same sharding) — never a parallel reimplementation of the rules.
  - The OPS-62 INV-07 pre-flight hard gate still runs: every snapshot
    is loaded through ``preflight.load_typed_feed`` (via the executor's
    own ``run_dry``) before any verdict is recorded. A snapshot that
    fails pre-flight yields a PREFLIGHT_REFUSED slate verdict, exactly
    as the batch path refuses.
  - The feed withhold marker and the INV-09 bank-block check are
    honored with the same semantics as the batch builder (withhold is
    checked in BOTH the production feeds dir and this supervisor's own
    feed dir; the bank block is checked whenever the production
    decisions file is the input).
  - The dated typed feed file is still produced — as the audit record
    of what streamed, rewritten atomically as rows are consumed, not
    as a precondition an operator has to build by hand.

SHADOW GUARANTEE: this process submits NOTHING. Its only executor
entry point is ``prop_executor.run_dry``, which builds order payloads
against a RecordingClient that has no network capability. It never
imports ``prop_venue``, never constructs a venue client, and refuses
to start at all if the live arm is present in its environment
(``config.live_armed()``). All of its state and output live under its
own work dir (default ``stream_shadow/`` beside this file); it reads
the decisions file and guard state read-only and writes nothing
outside the work dir.

Modes:
  tail   : catch up over the existing decisions file, then follow it
           live until --max-runtime-s elapses or a STOP file appears
           in the work dir. This is the shadow run.
  replay : process a decisions file once, rebuilding + evaluating on
           every candidate arrival for one --date, then exit. Used
           for parity verification against the batch path on banked
           slates; replay timings are processing times, not live gaps.

Usage:
  python3 stream_supervisor.py --mode tail [--dates D1,D2]
      [--max-runtime-s 2700] [--poll-s 0.25]
  python3 stream_supervisor.py --mode replay --date YYYY-MM-DD
      [--decisions PATH] [--work-dir DIR]
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_executor_feed as feed_mod
import config as cfg_mod
import prop_executor
from config import PropExecConfig

ET_TZ = ZoneInfo("America/New_York")
DEFAULT_WORK_DIR = os.path.join(HERE, "stream_shadow")
PROD_FEEDS_DIR = feed_mod.DEFAULT_OUT_DIR
GUARD_STATE_PATH = os.path.expanduser(
    "~/workspace/beezy/integrity-layer/state/"
    "bank_integrity_guard_state.json")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_write(path: str, data: bytes) -> None:
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def write_snapshot(out_dir: str, rows: list[dict], *, date: str,
                   shard: str) -> dict:
    """Write one typed feed + manifest, same shape the batch builder
    writes (only ``builder`` and ``built_utc`` differ). Returns the
    manifest dict."""
    name = (f"feed_live_v1_{date}.jsonl" if shard == "live"
            else f"feed_paper_v1_{date}.jsonl")
    path = os.path.join(out_dir, name)
    body = b"".join((json.dumps(r) + "\n").encode("utf-8") for r in rows)
    _atomic_write(path, body)
    manifest = {
        "schema": "prop_order_feed_v1_manifest",
        "feed_schema": "prop_order_feed_v1",
        "slate_date": date,
        "shard": shard,
        "row_count": len(rows),
        "sha256": hashlib.sha256(body).hexdigest(),
        "built_utc": now_iso(),
        "builder": "stream_supervisor.py",
    }
    _atomic_write(path + ".manifest.json",
                  (json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    return manifest


def _pool_filter(row, counters: dict) -> bool:
    """Time-invariant half of build_feed's first loop: everything
    except the reboot-window check (which is time-varying — boots can
    be recorded late — and is therefore left to build_feed itself at
    snapshot time). Mirrors the batch counting: ``matched`` is counted
    before the ticker-validity check, exactly as the builder does."""
    if not isinstance(row, dict):
        return False
    ver = row.get("verification")
    if not isinstance(ver, dict):
        return False
    if ver.get("outcome") != "VERIFIED":
        return False
    if ver.get("canary_refusal") is not None:
        return False
    counters["matched"] += 1
    ticker = row.get("ticker")
    if not isinstance(ticker, str) or not ticker:
        counters["pool_invalid"] += 1
        return False
    return True


class StreamShadow:
    def __init__(self, decisions_path: str, work_dir: str,
                 dates: set[str], cfg: PropExecConfig):
        self.decisions_path = decisions_path
        self.work_dir = work_dir
        self.feeds_dir = os.path.join(work_dir, "feeds")
        self.tmp_dir = os.path.join(work_dir, "tmp")
        self.dates = dates
        self.cfg = cfg
        self.pools: dict[str, list[dict]] = {d: [] for d in dates}
        self.counters: dict[str, dict] = {
            d: {"matched": 0, "pool_invalid": 0} for d in dates}
        self.verdicts: dict[str, dict] = {}       # date -> verdict map
        self.slate_refused: dict[str, str] = {}   # date -> preflight msg
        self.first_would_submit: dict[str, dict] = {}  # coid -> record
        self.offset = 0
        self.halted: dict[str, str] = {}          # date -> halt reason
        os.makedirs(self.feeds_dir, exist_ok=True)
        os.makedirs(self.tmp_dir, exist_ok=True)
        self.journal_path = os.path.join(work_dir, "journal.jsonl")

    # ---------- journaling ----------
    def journal(self, kind: str, **fields) -> None:
        rec = {"kind": kind, "ts_utc": now_iso(), **fields}
        with open(self.journal_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    # ---------- gates honored from the batch path ----------
    def _withhold_reason(self, date: str) -> str | None:
        for d in (PROD_FEEDS_DIR, self.feeds_dir):
            marker = feed_mod.feed_withheld(d, date)
            if marker is not None:
                return f"withhold marker in {d}: {marker.get('reason')}"
        return None

    def _bank_blocked(self) -> bool:
        if os.path.realpath(self.decisions_path) != os.path.realpath(
                feed_mod.DEFAULT_DECISIONS_PATH):
            return False
        try:
            with open(GUARD_STATE_PATH, encoding="utf-8") as f:
                blocked = json.load(f).get("blocked") or []
        except Exception:
            return False
        return "shadow_decisions" in blocked

    # ---------- row intake ----------
    def process_row(self, row, observed_at: float, *,
                    rebuild: bool = True) -> None:
        date = row.get("date") if isinstance(row, dict) else None
        if date not in self.dates:
            return
        if not _pool_filter(row, self.counters[date]):
            return
        self.pools[date].append(row)
        if rebuild:
            self.rebuild_date(date, trigger_row=row,
                              observed_at=observed_at)

    # ---------- snapshot + evaluation ----------
    def rebuild_date(self, date: str, *, trigger_row=None,
                     observed_at: float | None = None) -> None:
        if date in self.halted:
            return
        reason = self._withhold_reason(date)
        if reason is not None:
            self.halted[date] = reason
            self.journal("HALTED", date=date, reason=reason)
            return
        if self._bank_blocked():
            self.halted[date] = "INV-09 bank block (shadow_decisions)"
            self.journal("HALTED", date=date,
                         reason=self.halted[date])
            return

        t0 = time.time()
        _live, _paper, stats = feed_mod.build_feed(self.pools[date], date)
        typed_live = stats["typed_live"]
        typed_paper = stats["typed_paper"]
        live_manifest = write_snapshot(
            self.feeds_dir, typed_live, date=date, shard="live")
        write_snapshot(self.feeds_dir, typed_paper, date=date,
                       shard="paper")
        funnel = {
            "matched": self.counters[date]["matched"],
            "deduped": stats["deduped"],
            "invalid": (self.counters[date]["pool_invalid"]
                        + stats["invalid"]),
            "excluded": stats["excluded"],
            "reboot_window_excluded": stats["reboot_window_excluded"],
            "live": stats["live"],
            "paper": stats["paper"],
        }
        self.journal(
            "FEED_UPDATED", date=date, funnel=funnel,
            live_sha256=live_manifest["sha256"],
            trigger_ticker=(trigger_row or {}).get("ticker"),
            trigger_source_ts=(trigger_row or {}).get("ts"))
        self._evaluate(date, observed_at=observed_at, t0=t0,
                       trigger_row=trigger_row)

    def _evaluate(self, date: str, *, observed_at: float | None,
                  t0: float, trigger_row=None) -> None:
        feed_path = os.path.join(self.feeds_dir,
                                 f"feed_live_v1_{date}.jsonl")
        tmp_out = os.path.join(
            self.tmp_dir, f"dry_{date}_{int(time.time()*1000)}.jsonl")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = prop_executor.run_dry(feed_path, self.cfg,
                                       out_path=tmp_out, run_date=date)
        eval_at = time.time()
        summary = buf.getvalue().strip()
        if rc != 0:
            msg = summary or f"run_dry rc={rc}"
            if self.slate_refused.get(date) != msg:
                self.journal("PREFLIGHT_REFUSED", date=date, detail=msg)
            self.slate_refused[date] = msg
            if self.verdicts.get(date):
                self.journal("VERDICTS_CLEARED", date=date,
                             reason="preflight_refused")
            self.verdicts[date] = {}
            return
        self.slate_refused.pop(date, None)

        rows = []
        if os.path.exists(tmp_out):
            with open(tmp_out, encoding="utf-8") as f:
                rows = [json.loads(ln) for ln in f if ln.strip()]
            os.remove(tmp_out)
        # Persist the latest evaluation verbatim (minus timestamps)
        # as the parity artifact for this date.
        final_path = os.path.join(self.work_dir, f"final_dry_{date}.jsonl")
        with open(final_path, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")

        trig_ts = (trigger_row or {}).get("ts")
        trig_epoch = None
        if isinstance(trig_ts, str):
            try:
                trig_epoch = datetime.fromisoformat(
                    trig_ts.replace("Z", "+00:00")).timestamp()
            except ValueError:
                trig_epoch = None
        new_map: dict[str, dict] = {}
        for r in rows:
            key = r.get("client_order_id") or f"ticker:{r.get('ticker')}"
            new_map[key] = {
                "ticker": r.get("ticker"),
                "verdict": r.get("verdict"),
                "reason": r.get("reason"),
                "client_order_id": r.get("client_order_id"),
                "stake_usd": r.get("stake_usd"),
            }
        old_map = self.verdicts.get(date, {})
        for key, v in new_map.items():
            if old_map.get(key) != v:
                self.journal(
                    "VERDICT", date=date, key=key, **v,
                    trigger_source_ts=trig_ts,
                    observed_to_eval_s=(
                        round(eval_at - observed_at, 3)
                        if observed_at else None),
                    eval_wall_s=round(eval_at - t0, 3))
            if (v["verdict"] == "WOULD_SUBMIT"
                    and key not in self.first_would_submit):
                self.first_would_submit[key] = {
                    "date": date, "ticker": v["ticker"],
                    "first_eval_utc": datetime.fromtimestamp(
                        eval_at, timezone.utc).isoformat(),
                    "decision_ts": trig_ts,
                    "observed_at_epoch": observed_at,
                    "observed_to_eval_s": (
                        round(eval_at - observed_at, 3)
                        if observed_at else None),
                    "desk_ts_to_eval_s": (
                        round(eval_at - trig_epoch, 3)
                        if trig_epoch else None),
                }
                self.journal(
                    "FIRST_WOULD_SUBMIT", date=date,
                    ticker=v["ticker"], client_order_id=key,
                    decision_ts=trig_ts,
                    observed_to_eval_s=(
                        round(eval_at - observed_at, 3)
                        if observed_at else None),
                    desk_ts_to_eval_s=(
                        round(eval_at - trig_epoch, 3)
                        if trig_epoch else None))
        for key in old_map:
            if key not in new_map:
                self.journal("VERDICT_REMOVED", date=date, key=key,
                             was=old_map[key])
        self.verdicts[date] = new_map

    # ---------- file tailing ----------
    def _read_new(self, *, rebuild: bool) -> int:
        """Read decisions appended since self.offset. Returns the
        number of complete lines consumed. Partial trailing lines are
        held for the next pass, exactly as a tail -f must."""
        try:
            size = os.path.getsize(self.decisions_path)
        except OSError:
            return 0
        if size < self.offset:      # truncated/rotated: fail closed
            self.journal("DECISIONS_SHRANK", size=size,
                         offset=self.offset)
            self.offset = size
            return 0
        if size == self.offset:
            return 0
        consumed = 0
        with open(self.decisions_path, "rb") as f:
            f.seek(self.offset)
            while True:
                line_start = f.tell()
                raw = f.readline()
                if not raw:
                    break
                if not raw.endswith(b"\n"):
                    break       # partial line: hold for the next pass
                self.offset = f.tell()
                consumed += 1
                line = raw.decode("utf-8", errors="replace")
                if "VERIFIED" not in line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                self.process_row(row, time.time(), rebuild=rebuild)
        return consumed

    def catch_up(self) -> None:
        self._read_new(rebuild=False)
        # Emit a snapshot for every tracked date, even an empty one:
        # the batch path's artifact set has a (possibly empty) feed +
        # manifest per built slate, and the stream's should too, so
        # "no feed file" never has to be interpreted downstream.
        for date in sorted(self.dates):
            self.rebuild_date(date)
        self.journal("CATCHUP_COMPLETE", offset=self.offset,
                     pools={d: len(self.pools[d]) for d in self.dates})

    # ---------- state persistence (tail mode resume) ----------
    def save_state(self) -> None:
        state = {
            "decisions_path": self.decisions_path,
            "offset": self.offset,
            "pools": self.pools,
            "counters": self.counters,
            "first_would_submit": self.first_would_submit,
        }
        _atomic_write(os.path.join(self.work_dir, "state.json"),
                      json.dumps(state).encode("utf-8"))

    def load_state(self) -> bool:
        path = os.path.join(self.work_dir, "state.json")
        if not os.path.exists(path):
            return False
        try:
            with open(path, encoding="utf-8") as f:
                state = json.load(f)
        except (OSError, json.JSONDecodeError):
            return False
        if state.get("decisions_path") != self.decisions_path:
            return False
        self.offset = state.get("offset", 0)
        for d, rows in (state.get("pools") or {}).items():
            if d in self.pools:
                self.pools[d] = rows
        for d, c in (state.get("counters") or {}).items():
            if d in self.counters:
                self.counters[d] = c
        self.first_would_submit = state.get("first_would_submit") or {}
        return True


def _default_tail_dates() -> set[str]:
    today = datetime.now(ET_TZ).date()
    return {today.strftime("%Y-%m-%d"),
            (today + timedelta(days=1)).strftime("%Y-%m-%d")}


def run_tail(args) -> int:
    dates = (set(args.dates.split(",")) if args.dates
             else _default_tail_dates())
    shadow = StreamShadow(args.decisions, args.work_dir, dates,
                          PropExecConfig.load())
    resumed = shadow.load_state()
    shadow.journal("START", mode="tail", dates=sorted(dates),
                   resumed=resumed, decisions=args.decisions)
    if not resumed:
        shadow.catch_up()
    else:
        for date in sorted(dates):
            shadow.rebuild_date(date)
    shadow.save_state()
    stop_file = os.path.join(args.work_dir, "STOP")
    deadline = time.time() + args.max_runtime_s
    while time.time() < deadline:
        if os.path.exists(stop_file):
            shadow.journal("STOPPED", reason="STOP file")
            break
        n = shadow._read_new(rebuild=True)
        if n:
            shadow.save_state()
        time.sleep(args.poll_s)
    else:
        shadow.journal("STOPPED", reason="max_runtime")
    shadow.journal("END", mode="tail",
                   first_would_submit=shadow.first_would_submit)
    return 0


def run_replay(args) -> int:
    dates = {args.date}
    shadow = StreamShadow(args.decisions, args.work_dir, dates,
                          PropExecConfig.load())
    shadow.journal("START", mode="replay", dates=[args.date],
                   decisions=args.decisions)
    shadow._read_new(rebuild=True)
    shadow.journal("END", mode="replay",
                   pools={d: len(shadow.pools[d]) for d in dates},
                   verdicts=shadow.verdicts,
                   first_would_submit=shadow.first_would_submit)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["tail", "replay"], required=True)
    ap.add_argument("--date", help="slate date (replay mode)")
    ap.add_argument("--dates", help="comma-separated slate dates "
                                    "(tail mode; default today+tomorrow ET)")
    ap.add_argument("--decisions", default=feed_mod.DEFAULT_DECISIONS_PATH)
    ap.add_argument("--work-dir", default=DEFAULT_WORK_DIR)
    ap.add_argument("--max-runtime-s", type=int, default=2700)
    ap.add_argument("--poll-s", type=float, default=0.25)
    args = ap.parse_args(argv)

    if cfg_mod.live_armed():
        print("REFUSED: live arm present in this environment "
              "(PROP_EXEC_LIVE / KALSHI_PROD_QUOTES_ARMED / LIVE.LOCK). "
              "The streaming shadow never runs armed. Nothing started.",
              file=sys.stderr)
        return 2
    if args.mode == "replay" and not args.date:
        print("REFUSED: replay mode requires --date", file=sys.stderr)
        return 2
    if not os.path.exists(args.decisions):
        print(f"ERROR: decisions file not found: {args.decisions}",
              file=sys.stderr)
        return 2
    if args.mode == "tail":
        return run_tail(args)
    return run_replay(args)


if __name__ == "__main__":
    sys.exit(main())
