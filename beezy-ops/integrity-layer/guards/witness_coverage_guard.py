#!/usr/bin/env python3
"""OPS-62 witness coverage guard: INV-02 (unfiltered writer prop
coverage), INV-05 (per-game pair rejection share, panel summary),
INV-11 (consumption freshness, hourly leg). RUL-20261206.

INV-02 compares the raw BestBook stream against the writer's tape:
every event with prop lines in the raw window [now-20m, now-5m] must
have a prop row in the all-league tape within 5 minutes. This is the
guard that would have caught the Dec 6 dark games at the writer seam
instead of at the panel. INV-11 freshness runs only while a slate is
active (decisions exist for today), so an idle overnight stream does
not page. Silent on a healthy pass.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrity_common import Guard  # noqa: E402

BEEZY = os.path.expanduser("~/workspace/beezy")
EVAL_DIR = os.path.join(BEEZY, "bestbook-eval")
DESK_DIR = os.path.join(BEEZY, "live-sniper-signals", "nba",
                        "props_taker_desk")
GAME_LINE_TYPES = {"moneyline", "spread", "total", "team_total"}
ET = ZoneInfo("America/New_York")


def _line_event(line_key: str):
    """(league, date, away, home, market) from a raw price line key
    'league:YYYY-MM-DD-AWAY-HOME/market/period/...', or None."""
    try:
        head, market = line_key.split("/", 2)[0], line_key.split("/")[1]
        league, rest = head.split(":", 1)
        parts = rest.split("-")
        date = "-".join(parts[:3])
        away, home = parts[3], parts[4]
        return league, date, away, home, market
    except Exception:
        return None


def raw_prop_events(paths, lo: float, hi: float) -> dict[str, float]:
    """bb_event-style keys ('AWAYHOME' + league + date) -> first
    recv_t in [lo, hi], for events carrying at least one PROP line
    (market outside the game-line set) in raw stream records."""
    first: dict[str, float] = {}
    for path, is_gz in paths:
        try:
            f = (gzip.open(path, "rt", encoding="utf-8", errors="ignore")
                 if is_gz else open(path, encoding="utf-8", errors="ignore"))
        except OSError:
            continue
        with f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                rt = r.get("recv_t")
                if rt is None or not (lo <= rt <= hi):
                    continue
                msg = r.get("msg") or {}
                keys = []
                for p in msg.get("prices") or []:
                    if p.get("line"):
                        keys.append(p["line"])
                for l in msg.get("lines") or []:
                    if isinstance(l, dict) and l.get("line"):
                        keys.append(l["line"])
                    elif isinstance(l, str):
                        keys.append(l)
                for k in keys:
                    ev = _line_event(k)
                    if ev is None:
                        continue
                    league, date, away, home, market = ev
                    if market in GAME_LINE_TYPES:
                        continue
                    key = f"{league}:{date}:{away}{home}"
                    if key not in first or rt < first[key]:
                        first[key] = rt
    return first


def tape_file_chain(live_path: str, max_rolls: int = 3):
    """[(path, is_gz)] newest first: the live books tape, then the
    newest rolls in the same directory, capped at max_rolls.

    Rolls are `bestbook_books.jsonl.<TS>Z.jsonl[.gz]`; the timestamp
    sorts lexicographically = chronologically. When both a plain
    .jsonl and its .gz twin exist for one timestamp (the OPS-64
    repair left an uncompressed twin beside the roll), the plain
    form wins, the tape_files() convention. Returns (chain,
    truncated): truncated is True when more rolls exist beyond
    max_rolls.
    """
    chain: list[tuple[str, bool]] = []
    if os.path.exists(live_path):
        chain.append((live_path, False))
    directory = os.path.dirname(live_path) or "."
    base = os.path.basename(live_path)
    rolls: dict[str, tuple[str, bool]] = {}
    try:
        names = os.listdir(directory)
    except OSError:
        names = []
    for name in names:
        if not name.startswith(base + "."):
            continue
        rest = name[len(base) + 1:]
        is_gz = rest.endswith(".gz")
        stem = rest[:-3] if is_gz else rest
        if not stem.endswith(".jsonl"):
            continue
        ts = stem[:-len(".jsonl")]
        if ts not in rolls or not is_gz:
            rolls[ts] = (os.path.join(directory, name), is_gz)
    ordered = sorted(rolls, reverse=True)
    truncated = len(ordered) > max_rolls
    for ts in ordered[:max_rolls]:
        chain.append(rolls[ts])
    return chain, truncated


def tape_prop_events(paths, lo: float, hi: float,
                     truncated: bool = False):
    """bb_event -> earliest tape row t in [lo, hi] for PROP rows,
    over a time-bounded read of the live file plus the newest
    rolls (OPS-76, Dec 7, 2026).

    paths: [(path, is_gz)] newest first. Files are read until some
    row has t <= lo, i.e. the window start is covered, or the
    chain is exhausted. Returns (first, covered, files_read,
    earliest): covered is False only when the read stopped at the
    chain cap while older files still exist (truncated) without
    ever reaching lo — the window cannot be verified from what
    was read, so the caller must fail loud instead of reporting
    a clean pass or a spurious missing list. When the chain is
    exhausted (no more history exists), the read is complete and
    covered is True.

    This replaces the fixed 96 MB tail (OPS-62): at ~13 MB/min
    the tail covered ~7 min while the check demands coverage up
    to 25 min back, so the guard tripped on every in-window event
    on a healthy tape.
    """
    first: dict[str, float] = {}
    earliest: float | None = None
    files_read = 0
    for path, is_gz in paths:
        try:
            f = (gzip.open(path, "rt", encoding="utf-8", errors="ignore")
                 if is_gz else open(path, encoding="utf-8",
                                    errors="ignore"))
        except OSError:
            continue
        files_read += 1
        with f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                t = r.get("t")
                if not isinstance(t, (int, float)) or t < 1e9:
                    continue
                if earliest is None or t < earliest:
                    earliest = t
                if not (lo <= t <= hi):
                    continue
                if (r.get("market") or "") in GAME_LINE_TYPES:
                    continue
                ev = r.get("bb_event")
                if not ev:
                    continue
                # tape bb_event dialect: 'nba:2026-12-06-ORL-CLE'
                parts = str(ev).split(":")
                if len(parts) == 2:
                    seg = parts[1].split("-")
                    if len(seg) >= 5:
                        key = (f"{parts[0]}:{'-'.join(seg[:3])}:"
                               f"{seg[3]}{seg[4]}")
                    else:
                        key = str(ev)
                else:
                    key = str(ev)
                if key not in first or t < first[key]:
                    first[key] = t
        if earliest is not None and earliest <= lo:
            return first, True, files_read, earliest
    covered = not truncated
    return first, covered, files_read, earliest


def check_inv02(g: Guard, eval_dir: str, books_tape: str) -> None:
    now = g.now
    lo, hi = now - 20 * 60, now - 5 * 60
    sys.path.insert(0, eval_dir)
    import bestbook_query
    files = bestbook_query.tape_files()
    # the window spans at most the live file + the two newest segments
    recent = [(p, gz) for _k, p, gz in files[-3:]]
    raw = raw_prop_events(recent, lo, hi)
    # Owner ruling Dec 6, 2026: the 5-minute standard applies only to
    # games tipping within ~48 hours. Event dates are game-local dates,
    # so the in-scope window is [today, today + 2 days] in ET; anything
    # farther out is counted as out of scope, never as missing.
    today = datetime.fromtimestamp(now, ET).date()
    scoped, out_of_scope = {}, 0
    for key, first_seen in raw.items():
        try:
            ev_date = datetime.strptime(key.split(":")[1],
                                        "%Y-%m-%d").date()
        except Exception:
            scoped[key] = first_seen
            continue
        if today <= ev_date and (ev_date - today).days <= 2:
            scoped[key] = first_seen
        else:
            out_of_scope += 1
    raw = scoped
    if not raw:
        g.clean("inv02_prop_coverage")
        return
    chain, truncated = tape_file_chain(books_tape)
    tape, covered, files_read, earliest = tape_prop_events(
        chain, lo - 300, hi + 300, truncated=truncated)
    if not covered:
        # The read hit the live + 3-roll cap while older rolls
        # exist and the window start was never reached: coverage
        # cannot be verified from what was read. Fail loud on the
        # read itself, not on a missing list built from a partial
        # window (OPS-76).
        g.trip("inv02_prop_coverage",
               f"INV-02 tape read could not cover the check window "
               f"[{datetime.fromtimestamp(lo - 300, timezone.utc):%H:%M}Z, "
               f"{datetime.fromtimestamp(hi + 300, timezone.utc):%H:%M}Z]: "
               f"read {files_read} files (live + rolls) and the "
               f"earliest row "
               f"({None if earliest is None else datetime.fromtimestamp(earliest, timezone.utc):%H:%M}Z) "
               f"is still after the window start; older rolls exist "
               f"beyond the cap", page_after=2)
        return
    missing = []
    for key, first_seen in sorted(raw.items()):
        t = tape.get(key)
        if t is None or t > first_seen + 300:
            missing.append(key)
    if missing:
        g.trip("inv02_prop_coverage",
               f"INV-02 raw prop events with no tape prop row within "
               f"5 min: {len(missing)} of {len(raw)} in window "
               f"[{datetime.fromtimestamp(lo, timezone.utc):%H:%M}Z, "
               f"{datetime.fromtimestamp(hi, timezone.utc):%H:%M}Z]: "
               f"{', '.join(missing[:5])}", page_after=2)
    else:
        g.clean("inv02_prop_coverage")


def _writer_lag(eval_dir: str, raw_path: str):
    """(bytes_behind, state_age_s, lag_seconds|None). Lag seconds use
    the recorder health log's append rate (last two stats entries);
    None when no rate can be derived."""
    state_path = os.path.join(eval_dir, "bestbook_witness_state.json")
    try:
        raw_size = os.path.getsize(raw_path)
        state = json.load(open(state_path))
        pos = state.get("pos") or {}
        behind = None
        if pos.get("key") == "LIVE":
            behind = max(0, raw_size - int(pos.get("offset") or 0))
        ts = datetime.fromisoformat(state["ts"])
        state_age = time.time() - ts.timestamp()
    except Exception:
        return None, None, None
    lag_s = None
    try:
        stats = []
        with open(os.path.join(eval_dir, "bestbook_feed_health.log")) as f:
            for ln in f:
                if '"stats"' in ln:
                    stats.append(json.loads(ln))
        if len(stats) >= 2:
            a, b = stats[-2], stats[-1]
            dt = (datetime.fromisoformat(b["ts"])
                  - datetime.fromisoformat(a["ts"])).total_seconds()
            rate = (b["bytes"] - a["bytes"]) / dt if dt > 0 else 0
            if rate > 0 and behind is not None:
                lag_s = behind / rate
    except Exception:
        pass
    return behind, state_age, lag_s


def check_inv11(g: Guard, eval_dir: str, decisions_path: str,
                today: str) -> None:
    active = False
    if os.path.exists(decisions_path):
        needle = f'"date": "{today}"'
        with open(decisions_path, "rb") as f:
            f.seek(max(0, os.path.getsize(decisions_path)
                       - 64 * 1024 * 1024))
            active = needle.encode() in f.read()
    if not active:
        return  # no slate today: freshness checks stand down
    raw_path = os.path.join(eval_dir, "bestbook_stream.jsonl")
    try:
        raw_age = g.now - os.path.getmtime(raw_path)
    except OSError:
        raw_age = None
    if raw_age is None or raw_age > 120:
        g.trip("inv11_raw_age",
               f"INV-11 raw stream stale during an active slate: "
               f"age {raw_age if raw_age is None else round(raw_age)}s "
               f"(> 120s)", page_after=2)
    else:
        g.clean("inv11_raw_age")
    behind, state_age, lag_s = _writer_lag(eval_dir, raw_path)
    lagging = False
    if behind:
        if lag_s is not None:
            lagging = lag_s > 30
        else:
            lagging = state_age is not None and state_age > 30
    if lagging:
        g.trip("inv11_writer_lag",
               f"INV-11 writer cursor lagging during an active slate: "
               f"bytes_behind={behind} lag_s="
               f"{None if lag_s is None else round(lag_s, 1)} "
               f"state_age_s={None if state_age is None else round(state_age)}",
               page_after=2)
    else:
        g.clean("inv11_writer_lag")
    try:
        map_age = g.now - os.path.getmtime(
            os.path.join(eval_dir, "bestbook_mapping.json"))
    except OSError:
        map_age = None
    if map_age is None or map_age > 6 * 3600:
        g.trip("inv11_mapping_age",
               f"INV-11 mapping stale during an active slate: age "
               f"{map_age if map_age is None else round(map_age / 3600, 1)}h "
               f"(> 6h)", page_after=2)
    else:
        g.clean("inv11_mapping_age")


def check_inv05(g: Guard, desk_dir: str, today: str) -> None:
    sys.path.insert(0, desk_dir)
    try:
        import witness_guard as wg
        import witness as W
    except Exception as exc:
        g.trip("inv05_panel", f"INV-05 panel summary unavailable: {exc}",
               page_after=2)
        return
    games = wg.slate_games(today)
    if not games:
        return
    _panel, meta = W.load_bestbook_panel(set(games))
    if meta.get("source") in ("STALE_WITNESS",) or not _panel:
        return  # INV-11 / INV-04 own emptiness; pairs need a panel
    bad = []
    for game, d in (meta.get("pair_rejection_by_game") or {}).items():
        if d.get("evaluated", 0) >= 4 and d.get("share", 0.0) > 0.10:
            bad.append(f"{game} share={d['share']} "
                       f"({d['rejected']}/{d['evaluated']})")
    if bad:
        g.trip("inv05_pair_share",
               "INV-05 pair rejection share > 0.10: " + "; ".join(bad),
               page_after=2)
    else:
        g.clean("inv05_pair_share")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", type=float, default=None)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--eval-dir", default=EVAL_DIR)
    ap.add_argument("--desk-dir", default=DESK_DIR)
    ap.add_argument("--books-tape", default=os.path.join(
        BEEZY, "live-odds-measurement", "bestbook_books.jsonl"))
    ap.add_argument("--decisions", default=os.path.join(
        DESK_DIR, "shadow_decisions.jsonl"))
    ap.add_argument("--skip-panel", action="store_true",
                    help="skip the INV-05 panel summary (tests)")
    args = ap.parse_args()
    g = Guard("witness_coverage_guard", args.state_dir, args.now,
              args.dry_run)
    today = datetime.fromtimestamp(g.now, ET).strftime("%Y-%m-%d")
    check_inv02(g, args.eval_dir, args.books_tape)
    check_inv11(g, args.eval_dir, args.decisions, today)
    if not args.skip_panel:
        check_inv05(g, args.desk_dir, today)
    g.save()
    return 1 if g.trips else 0


if __name__ == "__main__":
    sys.exit(main())
