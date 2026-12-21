"""scripts/prophetx_crosswalk.py -- MAK-04 ProphetX <-> BestBook crosswalk build.

READ-ONLY live pull: constructs ProphetXClient in `production-readonly`
(order methods raise before any network call in that environment) and
uses only get_sport_events / get_markets. Credentials come from the
PROPHETX_ACCESS_KEY / PROPHETX_SECRET_KEY environment variables (the
runner sources them from GCP Secret Manager at runtime; values are
never printed or written). The Market Data API key is NOT used.

Event matching is governed by mlb.execution.prophetx.crosswalk:
canonical team names + start tolerance from bestbook_mapping_<date>.json;
market matching checks the candidate BestBook line ids against the ids
actually banked in the board cache (bestbook_state_cache.json), read by
streaming regex scan (the cache is ~200MB; it is never fully parsed).

Outputs (data, kept out of git): <out-dir>/crosswalk.json and
<out-dir>/summary.json with matched/missed counts by reason.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mlb.execution.prophetx.books import TOURNAMENTS, parse_ts, views_from_markets  # noqa: E402
from mlb.execution.prophetx.client import ProphetXClient  # noqa: E402
from mlb.execution.prophetx.crosswalk import (  # noqa: E402
    load_canonical_events,
    match_market_line,
    match_px_event,
)

BB_DIR = Path.home() / "workspace" / "beezy" / "bestbook-eval"

_TYPE_ALIASES = (
    ("moneyline", ("moneyline", "money line", "match odds", "ml")),
    ("spread", ("spread", "handicap", "puck line", "run line", "point spread")),
    ("total", ("total", "over/under", "over under", "o/u", "totals")),
)


def normalize_px_type(view) -> str | None:
    raw = f"{view.market_type} {view.market_name}".lower()
    for canon, aliases in _TYPE_ALIASES:
        if any(a in raw for a in aliases):
            return canon
    return None


def cache_line_ids(cache_path: Path, bb_events: list[str]) -> dict[str, set[str]]:
    """Stream-scan the board cache for banked line ids of the given events."""
    out: dict[str, set[str]] = {ev: set() for ev in bb_events}
    if not bb_events:
        return out
    pattern = re.compile(rb'"((?:' + b"|".join(re.escape(e.encode()) for e in bb_events) + rb')/[^"]+)"')
    overlap = 8192
    tail = b""
    with open(cache_path, "rb") as fh:
        while True:
            chunk = fh.read(8 * 1024 * 1024)
            if not chunk:
                break
            buf = tail + chunk
            for m in pattern.finditer(buf):
                lid = m.group(1).decode("utf-8", "replace")
                ev = lid.split("/")[0]
                if ev in out:
                    out[ev].add(lid)
            tail = buf[-overlap:]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapping-dates", default="2026-12-17,2026-12-18")
    ap.add_argument("--tournaments", default=",".join(str(t) for t in TOURNAMENTS))
    ap.add_argument("--cache", default=str(BB_DIR / "bestbook_state_cache.json"))
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    if not (os.environ.get("PROPHETX_ACCESS_KEY") and os.environ.get("PROPHETX_SECRET_KEY")):
        print("PROPHETX_ACCESS_KEY / PROPHETX_SECRET_KEY not in env; refusing to run", file=sys.stderr)
        return 2

    mapping_paths = [BB_DIR / f"bestbook_mapping_{d.strip()}.json" for d in args.mapping_dates.split(",") if d.strip()]
    canonical = load_canonical_events(mapping_paths)
    print(f"canonical events loaded: {len(canonical)} from {[p.name for p in mapping_paths]}")

    client = ProphetXClient(environment="production-readonly")
    now = time.time()

    events_out: list[dict] = []
    summary = {
        "px_events": 0, "events_matched": 0, "event_miss_reasons": {},
        "px_markets": 0, "markets_matched": 0, "market_miss_reasons": {},
        "per_tournament": {},
    }

    raw_events: list[tuple[int, dict]] = []
    for tid in [int(t) for t in args.tournaments.split(",") if t.strip()]:
        evs = client.get_sport_events(tid)
        summary["per_tournament"][str(tid)] = {"tournament": TOURNAMENTS.get(tid, str(tid)), "px_events": len(evs)}
        for ev in evs:
            raw_events.append((tid, ev))
    summary["px_events"] = len(raw_events)

    matched_bb_events: list[str] = []
    staged: list[dict] = []
    for tid, ev in raw_events:
        event_id = str(ev.get("event_id") or ev.get("id") or "")
        name = str(ev.get("name") or ev.get("event_name") or ev.get("display_name") or "")
        sched_dt = parse_ts(ev.get("scheduled") or ev.get("scheduled_utc"))
        sched_ts = sched_dt.timestamp() if sched_dt is not None else None
        match = match_px_event(name, sched_ts, canonical)
        row = {
            "px_event_id": event_id, "px_event_name": name, "px_tournament_id": tid,
            "px_tournament": TOURNAMENTS.get(tid, str(tid)),
            "px_scheduled_ts": sched_ts, "status": match.status, "reason": match.reason,
            "canonical_code": match.canonical.code if match.canonical else None,
            "bb_event_id": match.canonical.bb_event_id if match.canonical else None,
            "markets": [],
        }
        if match.status == "matched":
            summary["events_matched"] += 1
            matched_bb_events.append(match.canonical.bb_event_id)
        else:
            summary["event_miss_reasons"][match.reason] = summary["event_miss_reasons"].get(match.reason, 0) + 1
        staged.append((row, ev, match))

    line_ids_by_event = cache_line_ids(Path(args.cache), sorted(set(matched_bb_events)))
    summary["events_with_banked_lines"] = sum(1 for v in line_ids_by_event.values() if v)

    for row, ev, match in staged:
        if match.status == "matched":
            markets = client.get_markets(row["px_event_id"])
            raw_by_id = {str(m.get("id") or m.get("market_id") or ""): m for m in markets if isinstance(m, dict)}
            views = views_from_markets(ev, markets, now=now)
            ev_line_ids = line_ids_by_event.get(match.canonical.bb_event_id, set())
            for view in views:
                summary["px_markets"] += 1
                mtype = normalize_px_type(view)
                mrow = {
                    "px_market_id": view.market_id, "px_market_name": view.market_name,
                    "px_market_type_raw": view.market_type, "type": mtype, "line": view.line,
                    "bb_line_ids": [], "matched": False, "reason": "",
                    "outcomes": [
                        {"name": o.name, "strike_id": o.strike_id} for o in view.outcomes
                    ],
                }
                if mtype is None:
                    mrow["reason"] = "px_type_unmapped"
                elif not ev_line_ids:
                    mrow["reason"] = "event_not_in_cache"
                else:
                    hits, reason = match_market_line(mtype, view.line, ev_line_ids)
                    mrow["bb_line_ids"] = hits
                    mrow["matched"] = bool(hits)
                    mrow["reason"] = reason
                if mrow["matched"]:
                    summary["markets_matched"] += 1
                else:
                    summary["market_miss_reasons"][mrow["reason"]] = summary["market_miss_reasons"].get(mrow["reason"], 0) + 1
                row["markets"].append(mrow)
        events_out.append(row)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "crosswalk.json", "w", encoding="utf-8") as fh:
        json.dump({"built_ts": now, "events": events_out}, fh, indent=1)
    with open(out_dir / "summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
