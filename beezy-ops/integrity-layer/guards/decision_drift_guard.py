#!/usr/bin/env python3
"""OPS-62 decision drift guard: INV-06 (decision-reason drift).
RUL-20261206.

Per slate, the desk's decision-reason distribution is compared
against its trailing-14-slate baseline (cold-start absolute bounds
until 5 prior slates exist):

  (a) FIRE_NO_WITNESS share of fire-class candidates > 0.05
      -> fail-loud (the witness is the canary's only price source).
  (b) FIRE count > max(25, 3x trailing P95) -> fail-CLOSED on feed
      promotion: writes feeds/withhold_<date>.json, which the
      OPS-58 builder honors by writing nothing, + Tier 2 page.
  (c) Priced games but zero executable output (no FIRE while
      candidates exist; verified fires that never became FIRE; any
      PAPER_CAP_VETO) -> PAPER_CAP_VETO pages immediately, the rest
      fail-loud.
  (d) ABORT share beyond baseline mean + 3 sigma (cold-start ceiling
      0.50) -> fail-loud.

Silent on a healthy pass.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrity_common import Guard, iso  # noqa: E402

# OPS-78: reboot-window labeling. Loaded by file path (no sys.path
# side effects); the desk stamps the flag at write time and legacy
# rows are derived from their timestamp against fleet/boots.jsonl.
_DESK_DIR = os.path.join(os.path.expanduser("~/workspace/beezy"),
                         "live-sniper-signals", "nba", "props_taker_desk")
_spec = importlib.util.spec_from_file_location(
    "reboot_window", os.path.join(_DESK_DIR, "reboot_window.py"))
reboot_window = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reboot_window)

BEEZY = os.path.expanduser("~/workspace/beezy")
DESK_DIR = os.path.join(BEEZY, "live-sniper-signals", "nba",
                        "props_taker_desk")
DECISIONS = os.path.join(DESK_DIR, "shadow_decisions.jsonl")
FEEDS_DIR = os.path.join(DESK_DIR, "order_path", "feeds")
ET = ZoneInfo("America/New_York")
FIRE_CLASS = {"FIRE", "FIRE_NO_WITNESS", "FIRE_BLOCKED_BLEND",
              "NEAR_MISS"}
BASELINE_SLATES = 14
MIN_BASELINE = 5


def _parse_ts(value):
    """Epoch seconds from an ISO-8601 ts string or a numeric t;
    None when the value is absent or unparseable."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(
                value.replace("Z", "+00:00")).timestamp()
        except Exception:
            return None
    return None


def slate_stats(path: str, trail_date: str | None = None,
                trail_now: float | None = None,
                trail_hours: float = 3.0) -> dict[str, dict]:
    """Per-date aggregates over the decisions file.

    When trail_date/trail_now are given, the target date's dict
    also carries trailing_fnw / trailing_candidates: fire-class
    rows stamped in the trailing trail_hours window
    [trail_now - trail_hours, trail_now] (OPS-76, Dec 7, 2026).
    Rows without a parseable timestamp are excluded from the
    trailing counts but still count in the cumulative share.
    """
    out: dict[str, dict] = {}
    if not os.path.exists(path):
        return out
    trail_lo = (trail_now - trail_hours * 3600
                if trail_now is not None else None)
    with open(path, encoding="utf-8", errors="ignore") as f:
        for ln in f:
            try:
                r = json.loads(ln)
            except Exception:
                continue
            d = r.get("date")
            if not d:
                continue
            s = out.setdefault(d, {
                "total": 0, "reasons": {}, "fire": 0,
                "candidates": 0, "fnw": 0, "verified_unrefused": 0,
                "paper_vetoes": 0, "aborts": 0, "games": set(),
                "trailing_fnw": 0, "trailing_candidates": 0,
                "trailing_reboot_excluded": 0, "reboot_fnw": 0})
            s["total"] += 1
            reason = r.get("reason") or ""
            s["reasons"][reason] = s["reasons"].get(reason, 0) + 1
            if reason in FIRE_CLASS:
                s["candidates"] += 1
            if reason == "FIRE":
                s["fire"] += 1
            if reason == "FIRE_NO_WITNESS":
                s["fnw"] += 1
                # Cumulative share keeps reboot-window rows visible
                # for context (OPS-78); only the trailing
                # denominator excludes them.
                if reboot_window.row_reboot_window(r):
                    s["reboot_fnw"] += 1
            if "ABORT" in reason:
                s["aborts"] += 1
            ver = (r.get("verification") or {}).get("outcome")
            if ver == "VERIFIED" and reason != "FIRE":
                s["verified_unrefused"] += 1
            if "paper_cap_veto" in r or reason == "FIRE_BLOCKED_EXPOSURE":
                s["paper_vetoes"] += 1
            if r.get("game"):
                s["games"].add(r["game"])
            if (d == trail_date and trail_lo is not None
                    and reason in FIRE_CLASS):
                ts = _parse_ts(r.get("ts"))
                if ts is None:
                    ts = _parse_ts(r.get("t"))
                if ts is not None and trail_lo <= ts <= trail_now:
                    # OPS-78: reboot-window rows are excluded from
                    # the trailing denominator (they are written
                    # while the writer is still catching up after a
                    # reboot, not while the witness is broken).
                    if reboot_window.row_reboot_window(r):
                        s["trailing_reboot_excluded"] += 1
                    else:
                        s["trailing_candidates"] += 1
                        if reason == "FIRE_NO_WITNESS":
                            s["trailing_fnw"] += 1
    return out


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    vs = sorted(values)
    return vs[max(0, math.ceil(0.95 * len(vs)) - 1)]


def evaluate(g: Guard, stats: dict[str, dict], date: str,
             feeds_dir: str) -> None:
    s = stats.get(date)
    if s is None or s["total"] == 0:
        return  # no slate (yet) today: nothing to judge
    prior_dates = sorted(d for d in stats if d < date)[-BASELINE_SLATES:]
    baseline = [stats[d] for d in prior_dates]
    full = len(baseline) >= MIN_BASELINE

    # (a) FIRE_NO_WITNESS share. The paging signal is the
    # trailing-3-hour share (OPS-76, Dec 7, 2026): the cumulative
    # share cannot forget the two writer-restart windows for ~26 h,
    # so it pages for a day after the pipeline recovers. The
    # cumulative share stays in the message for context. When the
    # trailing window holds no timestamped candidates (no recent
    # fire-class rows, or rows without timestamps), the cumulative
    # share is the fallback so a silent slate cannot hide an
    # early-day failure behind missing timestamps.
    if s["candidates"] > 0:
        share = s["fnw"] / s["candidates"]
        tfnw = s.get("trailing_fnw", 0)
        tcand = s.get("trailing_candidates", 0)
        if tcand > 0:
            tshare = tfnw / tcand
            if tshare > 0.05:
                g.trip("inv06_fnw_share",
                       f"INV-06 FIRE_NO_WITNESS trailing-3h share "
                       f"{tshare:.3f} > 0.05 on slate {date} "
                       f"({tfnw}/{tcand} fire-class candidates in "
                       f"the trailing 3h; {s.get('trailing_reboot_excluded', 0)} "
                       f"reboot-window rows excluded; cumulative "
                       f"{share:.3f} "
                       f"{s['fnw']}/{s['candidates']}, of which "
                       f"{s.get('reboot_fnw', 0)} in reboot windows)",
                       page_after=2)
            else:
                g.clean("inv06_fnw_share")
        elif share > 0.05:
            g.trip("inv06_fnw_share",
                   f"INV-06 FIRE_NO_WITNESS share {share:.3f} > 0.05 "
                   f"on slate {date} ({s['fnw']}/{s['candidates']} "
                   f"fire-class candidates, of which "
                   f"{s.get('reboot_fnw', 0)} in reboot windows; no "
                   f"timestamped candidates in the trailing 3h, "
                   f"paging on the cumulative share)", page_after=2)
        else:
            g.clean("inv06_fnw_share")

    # (b) FIRE surge -> withhold feed promotion + page
    bound = max(25.0, 3.0 * p95([b["fire"] for b in baseline])) if full \
        else 25.0
    if s["fire"] > bound:
        marker = os.path.join(feeds_dir, f"withhold_{date}.json")
        if not g.dry_run:
            os.makedirs(feeds_dir, exist_ok=True)
            tmp = marker + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"reason": "FIRE_SURGE", "date": date,
                           "fire_count": s["fire"], "bound": bound,
                           "ts": iso(g.now)}, f, indent=1)
            os.replace(tmp, marker)
        g.trip("inv06_fire_surge",
               f"INV-06 FIRE surge on slate {date}: {s['fire']} FIRE "
               f"rows > bound {bound:.0f}; feed promotion WITHHELD "
               f"({marker})", page=True)
    else:
        g.clean("inv06_fire_surge")

    # (c) priced games but no executable output
    if len(s["games"]) >= 4 and s["candidates"] >= 10 and s["fire"] == 0:
        g.trip("inv06_collapse",
               f"INV-06 slate {date}: {len(s['games'])} priced games, "
               f"{s['candidates']} fire-class candidates, zero FIRE",
               page_after=2)
    else:
        g.clean("inv06_collapse")
    if s["verified_unrefused"] > 0 and s["fire"] == 0:
        g.trip("inv06_verified_unrefused",
               f"INV-06 slate {date}: {s['verified_unrefused']} "
               f"VERIFIED fires never became FIRE and the slate has "
               f"zero FIRE rows", page_after=2)
    else:
        g.clean("inv06_verified_unrefused")
    if s["paper_vetoes"] > 0:
        g.trip("inv06_paper_veto",
               f"PAPER_CAP_VETO on slate {date}: {s['paper_vetoes']} "
               f"verified fires vetoed by the desk paper exposure cap",
               page=True)
    else:
        g.clean("inv06_paper_veto")

    # (d) abort share drift
    share = s["aborts"] / s["total"] if s["total"] else 0.0
    if full:
        shares = [b["aborts"] / b["total"] for b in baseline if b["total"]]
        mean = sum(shares) / len(shares)
        var = sum((x - mean) ** 2 for x in shares) / len(shares)
        ceiling = mean + 3 * math.sqrt(var)
    else:
        ceiling = 0.50
    if share > ceiling:
        g.trip("inv06_abort_share",
               f"INV-06 ABORT share {share:.3f} > ceiling "
               f"{ceiling:.3f} on slate {date} ({s['aborts']}/"
               f"{s['total']} rows)", page_after=2)
    else:
        g.clean("inv06_abort_share")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None)
    ap.add_argument("--now", type=float, default=None)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--decisions", default=DECISIONS)
    ap.add_argument("--feeds-dir", default=FEEDS_DIR)
    args = ap.parse_args()
    g = Guard("decision_drift_guard", args.state_dir, args.now,
              args.dry_run)
    date = args.date or datetime.fromtimestamp(g.now, ET).strftime("%Y-%m-%d")
    stats = slate_stats(args.decisions, trail_date=date,
                        trail_now=g.now)
    evaluate(g, stats, date, args.feeds_dir)
    g.save()
    return 1 if g.trips else 0


if __name__ == "__main__":
    sys.exit(main())
