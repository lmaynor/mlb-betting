#!/usr/bin/env python3
"""Extract permanent CBB closing lines from the BestBook normalized tape.

Built Nov 29, 2026 under the owner's keep-only-what-testing-needs policy:
the normalized tape is firehose and ages out (see
fleet/bestbook_retention.py), but CBB closing lines are a permanent
benchmark bank. This extractor distills them daily:

  For every CBB event dated <date> it writes, per book / market / side,
  two rows to bestbook_closes.jsonl (append-only, PERMANENT, excluded
  from retention):
    kind="at_tip"  the last quote received at or before tip
    kind="final"   the last quote received before the tape ends
  A quote whose last state was pulled carries "removed": true with the
  pulled quote's last values.

RES-52 extension (Dec 7, 2026, owner direction: "Start the opener
banking now"): the same scan also tracks, for spread and total
full-game markets, the EARLIEST quote received at or before tip per
book / market / side, and appends those rows (kind="open") to the
companion bank bestbook_openers.jsonl (append-only, PERMANENT,
excluded from retention by the same never-matched construction as the
closes bank). The opener bank is never overwritten: a key already
banked is skipped on every later run, whatever the tape then shows.
Opener rows are banked only for event dates on or after
OPENER_BANKING_START (the day the banking went live); earlier dates
are the pre-registration's excluded population and are never
backfilled (RES-52-MODERATE-DOG-FORWARD-PREREG-2026-12-07.md).

Tip times and team names come from the BestBook event mapping
(bestbook-eval/bestbook_mapping*.json, all dated snapshots merged, since
finished events drop off the live mapping on rebuild). Events missing
from every mapping get final rows only, with tip_utc null and team
names parsed from the event id.

Source tape: live-odds-measurement/bestbook_books.jsonl rolls + active
file (the NBA-only tape in live-sniper-signals/nba carries no CBB).

Append mode refuses (exit 2, NOT_READY) while any of the date's games
could still be live (now < latest tip + 3h), so a premature run can
never write pre-tip quotes into the permanent bank as closes. A date
already present in the bank is skipped unless --force (which rewrites
that date's rows).

Usage:
  extract_bestbook_closes.py                 # yesterday (America/Chicago)
  extract_bestbook_closes.py --date 2026-11-30
  extract_bestbook_closes.py --date 2026-11-30 --dry-run
"""
import glob, gzip, json, os, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HOME = os.path.expanduser("~")
TAPE_DIR = os.path.join(HOME, "workspace/beezy/live-odds-measurement")
EVAL_DIR = os.path.join(HOME, "workspace/beezy/bestbook-eval")
OUT = os.path.join(HOME, "workspace/beezy/cbb/benchmark/bestbook_closes.jsonl")
OPEN_OUT = os.path.join(HOME, "workspace/beezy/cbb/benchmark/bestbook_openers.jsonl")
CT = ZoneInfo("America/Chicago")

# RES-52 opener banking: markets/period banked as openers, and the first
# event date in the forward population. Dates before the start are never
# backfilled (pre-registration, RES-52, Dec 7, 2026).
OPENER_MARKETS = {"spread", "total"}
OPENER_PERIOD = "full"
OPENER_BANKING_START = "2026-12-07"


def load_event_meta():
    meta = {}
    for path in sorted(glob.glob(os.path.join(EVAL_DIR, "bestbook_mapping*.json"))):
        try:
            with open(path) as f:
                m = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        for ev, v in (m.get("by_bb_event") or {}).items():
            if v.get("league") == "cbb":
                meta[ev] = v
    return meta


def parse_tip(v):
    s = (v or {}).get("start")
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def tape_files():
    rolls = sorted(glob.glob(os.path.join(TAPE_DIR, "bestbook_books.jsonl.*.jsonl.gz")))
    active = os.path.join(TAPE_DIR, "bestbook_books.jsonl")
    return rolls + ([active] if os.path.exists(active) else [])


def scan(date_str, meta):
    """Return ({key: {'at_tip': row|None, 'final': row|None}}, events, first).

    `first` is the RES-52 opener tracking: for spread/total full-game
    keys, the earliest row received at or before tip (earliest overall
    when the event has no known tip), keyed exactly like the closes.
    """
    needle = f'"bb_event": "cbb:{date_str}-'
    state = {}   # key -> last row overall (receive order)
    at_tip = {}  # key -> last row with t <= tip
    first = {}   # opener-eligible key -> earliest row (see docstring)
    events = set()
    for path in tape_files():
        opener = gzip.open if path.endswith(".gz") else open
        with opener(path, "rt", errors="replace") as f:
            for line in f:
                if needle not in line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ev = r.get("bb_event") or ""
                events.add(ev)
                key = (ev, r.get("book"), r.get("market"), r.get("period"),
                       r.get("team"), r.get("player"), r.get("side"))
                state[key] = r
                tip = parse_tip(meta.get(ev))
                t = r.get("t") or 0
                if tip is not None and t <= tip:
                    at_tip[key] = r
                if (r.get("market") in OPENER_MARKETS
                        and r.get("period") == OPENER_PERIOD
                        and r.get("player") is None
                        and (tip is None or t <= tip)):
                    prev = first.get(key)
                    if prev is None or t < (prev.get("t") or 0):
                        first[key] = r
    out = {}
    for key, row in state.items():
        out[key] = {"final": row, "at_tip": at_tip.get(key)}
    return out, events, first


def out_row(key, src, kind, meta):
    ev, book, market, period, team, player, side = key
    v = meta.get(ev) or {}
    away, home = v.get("away") or {}, v.get("home") or {}
    if not away and "-" in ev:
        parts = ev.split(":", 1)[1].split("-")
        away, home = {"id": parts[-2] if len(parts) >= 2 else None}, \
                     {"id": parts[-1] if parts else None}
    tip = parse_tip(v)
    return {
        "event": ev,
        "event_date": ev.split(":")[1].rsplit("-", 2)[0] if ":" in ev else None,
        "away": away.get("name"), "home": home.get("name"),
        "away_id": away.get("id"), "home_id": home.get("id"),
        "tip_utc": datetime.fromtimestamp(tip, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if tip else None,
        "book": book, "market": market, "period": period, "team": team,
        "player": player, "side": side,
        "line": src.get("line"), "prob": src.get("prob"),
        "american": src.get("american"), "decimal": src.get("decimal"),
        "size": src.get("size"), "book_ts": src.get("book_ts"),
        "ts": src.get("ts"), "t": src.get("t"),
        "kind": kind, "removed": bool(src.get("removed")),
    }


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    force = "--force" in args
    date_str = None
    if "--date" in args:
        date_str = args[args.index("--date") + 1]
    if not date_str:
        date_str = (datetime.now(CT) - timedelta(days=1)).strftime("%Y-%m-%d")

    meta = load_event_meta()
    closes, events, first = scan(date_str, meta)
    rows = []
    for key in sorted(closes, key=lambda k: tuple(str(x) for x in k)):
        if closes[key]["at_tip"] is not None:
            rows.append(out_row(key, closes[key]["at_tip"], "at_tip", meta))
        rows.append(out_row(key, closes[key]["final"], "final", meta))
    n_tip = sum(1 for r in rows if r["kind"] == "at_tip")
    print(f"cbb closes {date_str}: {len(events)} event(s), {len(rows)} row(s) "
          f"({n_tip} at_tip, {len(rows) - n_tip} final)")

    open_rows = [out_row(key, first[key], "open", meta)
                 for key in sorted(first, key=lambda k: tuple(str(x) for x in k))]
    n_open_events = len({r["event"] for r in open_rows})
    print(f"cbb openers {date_str}: {n_open_events} event(s), "
          f"{len(open_rows)} earliest-quote row(s) (spread/total, full game)")

    if dry:
        if date_str < OPENER_BANKING_START:
            print(f"note: {date_str} predates opener banking start "
                  f"{OPENER_BANKING_START}; these rows are measurement "
                  f"only and would NOT be banked")
        print("dry-run: nothing written")
        return 0

    # Completeness guard: never bank closes for games that may be live.
    now = datetime.now(timezone.utc).timestamp()
    tips = [parse_tip(meta.get(ev)) for ev in events]
    tips = [t for t in tips if t]
    if tips and now < max(tips) + 3 * 3600 and not force:
        print(f"NOT_READY: latest tip {datetime.fromtimestamp(max(tips), tz=timezone.utc)} "
              f"+ 3h has not passed; refusing to bank closes for {date_str}")
        return 2

    existing = []
    if os.path.exists(OUT):
        with open(OUT) as f:
            existing = [json.loads(l) for l in f if l.strip()]
    if any(r.get("event_date") == date_str for r in existing) and not force:
        print(f"skip: {date_str} already present in {OUT} (use --force to rewrite)")
    else:
        if force:
            existing = [r for r in existing if r.get("event_date") != date_str]
            with open(OUT, "w") as f:
                for r in existing:
                    f.write(json.dumps(r) + "\n")
        with open(OUT, "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        print(f"appended {len(rows)} row(s) to {OUT}")

    # RES-52 opener banking: append-only, never overwritten. Runs even
    # when the closes for this date were already banked (skip above),
    # but never for dates before the banking start (no backfill).
    if date_str < OPENER_BANKING_START:
        print(f"openers: {date_str} predates banking start "
              f"{OPENER_BANKING_START}; not banked (no backfill, RES-52)")
    else:
        banked_keys = set()
        if os.path.exists(OPEN_OUT):
            with open(OPEN_OUT) as f:
                for l in f:
                    if l.strip():
                        r = json.loads(l)
                        banked_keys.add((r.get("event"), r.get("book"),
                                         r.get("market"), r.get("period"),
                                         r.get("team"), r.get("player"),
                                         r.get("side")))
        new_rows = [r for r in open_rows
                    if (r["event"], r["book"], r["market"], r["period"],
                        r["team"], r["player"], r["side"]) not in banked_keys]
        with open(OPEN_OUT, "a") as f:
            for r in new_rows:
                f.write(json.dumps(r) + "\n")
        print(f"openers: appended {len(new_rows)} new row(s) to {OPEN_OUT} "
              f"({len(open_rows) - len(new_rows)} already banked, kept as-is)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
