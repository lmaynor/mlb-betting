#!/usr/bin/env python3
"""MOD-58 replacement: receipt-time replay (stdlib only).

Replays a capture ledger strictly by receipt time against ESPN post-game
play-by-play (the reconciliation ground truth for *what* the resulting
state of each scoring event was and *when* it occurred, from wallclock).

For each ESPN scoring event:
  - first Fox receipt and first CBS receipt whose normalized state matches
    the event's resulting state (away/home score, and period when both
    sides carry one);
  - confirmation time = max(first Fox, first CBS) -- BOTH sources are
    required (Astra ruling, section 1: Fox + CBS agreement, ESPN async
    reconciliation only). Missing either source = not confirmed;
  - prediction completion is modeled as confirmation + model latency
    (default 0.025s, the ruling's 25 ms serving budget);
  - decision ready at lag L (15 / 20) iff confirmation + latency <= event+L;
  - state error: a source that, in (event, event+20], shows a normalized
    state contradicting the event's resulting state and never matches it
    by the +20 deadline;
  - quote availability at event+L: an as-of two-sided target ask with
    size > 0 on both sides, using the latest visible row per book/side at
    the cutoff (receipt epoch `t` <= cutoff). Quotes received after the
    deadline never count; one-sided books never count.

If an event's occurrence time is only bracketed (fields
`occurrence_bracket: [lo, hi]`), readiness is reported as bounds:
R computed at hi (pessimistic) and at lo (optimistic).

Usage:
  python3 replay.py --ledger run1/capture_ledger.jsonl \
      --espn espn_pbp.jsonl --quotes quotes.jsonl --out summary.json \
      [--config slate.json] [--model-latency 0.025]
"""
import argparse, json, sys
from datetime import datetime, timezone

LAGS = (15, 20)


def parse_time(value):
    """Epoch (number / numeric string) or ISO-8601 string -> epoch float."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    try:
        return float(s)
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def parse_clock(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    try:
        return float(s)
    except ValueError:
        pass
    if ":" in s:
        m, sec = s.split(":", 1)
        try:
            return int(m) * 60 + float(sec)
        except ValueError:
            return None
    return None


def load_jsonl(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_events(path):
    """ESPN reconciliation rows: JSONL (one row per play) or a JSON list.
    Scoring events only: rows with scoringPlay true, or with resulting
    scores present when no flag exists."""
    with open(path) as f:
        text = f.read().strip()
    if text.startswith("["):
        raw = json.loads(text)
    else:
        raw = [json.loads(l) for l in text.splitlines() if l.strip()]
    events = []
    for r in raw:
        if r.get("scoringPlay") is False:
            continue
        home = r.get("home_score", r.get("homeScore"))
        away = r.get("away_score", r.get("awayScore"))
        if home is None or away is None:
            continue
        t = parse_time(r.get("wallclock", r.get("occurrence_time", r.get("event_time"))))
        bracket = r.get("occurrence_bracket") or r.get("wallclock_bracket")
        bracket = [parse_time(bracket[0]), parse_time(bracket[1])] if bracket else None
        if t is None and bracket:
            t = bracket[0]
        if t is None:
            continue
        period = r.get("period")
        if isinstance(period, dict):
            period = period.get("number")
        clock = r.get("clock")
        if isinstance(clock, dict):
            clock = clock.get("displayValue")
        events.append({
            "game_id": r.get("game_id") or r.get("gameId"),
            "bb_event": r.get("bb_event"),
            "event_time": t,
            "bracket": bracket,
            "home_score": int(home),
            "away_score": int(away),
            "period": int(period) if isinstance(period, (int, float)) or (isinstance(period, str) and period.isdigit()) else period,
            "clock_seconds": parse_clock(clock if clock is not None else r.get("clock_seconds")),
            "play_id": r.get("play_id") or r.get("id"),
        })
    return events


def state_matches(state, event):
    if not state:
        return False
    if state.get("home_score") is None or state.get("away_score") is None:
        return False
    if int(state["home_score"]) != event["home_score"] or int(state["away_score"]) != event["away_score"]:
        return False
    sp, ep = state.get("period"), event.get("period")
    if sp is not None and ep is not None:
        try:
            if int(sp) != int(ep):
                return False
        except (TypeError, ValueError):
            pass
    return True


def first_receipts(observations, event):
    """observations: ledger rows for one game, sorted by (received_at, ingest_seq).
    Returns (first_fox, first_cbs, errors:set, matched:dict)."""
    first = {"fox": None, "cbs": None}
    deadline20 = event["event_time"] + max(LAGS)
    contradiction = {"fox": False, "cbs": False}
    for row in observations:
        src = row.get("source", "")
        fam = "fox" if src.startswith("fox") else ("cbs" if src.startswith("cbs") else None)
        if fam is None or row.get("kind") == "feed_status":
            continue
        state = row.get("normalized_state") or {}
        rt = row.get("received_at")
        if rt is None:
            continue
        if first[fam] is None and state_matches(state, event):
            first[fam] = rt
        elif (first[fam] is None and event["event_time"] < rt <= deadline20
              and state.get("home_score") is not None and state.get("away_score") is not None
              and not state_matches(state, event)):
            contradiction[fam] = True
    errors = {fam for fam in ("fox", "cbs")
              if contradiction[fam] and (first[fam] is None or first[fam] > deadline20)}
    return first["fox"], first["cbs"], errors


def quote_availability(quotes_by_event, bb_event, cutoff, max_side_skew_s=2.0, max_age_s=20.0):
    """As-of two-sided target ask at `cutoff`. Returns (available, book|None).
    Latest visible row per (book, market, side) with receipt t <= cutoff;
    both sides must exist with size > 0 and 0 < prob < 1. When book_ts is
    present on both sides, the ruling's freshness/skew spirit applies:
    newest side no older than max_age_s and side skew <= max_side_skew_s."""
    rows = quotes_by_event.get(bb_event, [])
    latest = {}
    for r in rows:
        t = parse_time(r.get("t", r.get("received_at")))
        if t is None or t > cutoff:
            continue  # no parseable receipt time, or received after the deadline: never counts
        key = (r.get("book"), r.get("market"), r.get("side"))
        cur = latest.get(key)
        if cur is None or t >= cur[0]:
            latest[key] = (t, r)
    books = {}
    for (book, market, side), (t, r) in latest.items():
        books.setdefault((book, market), {})[side] = (t, r)
    for (book, market), sides in sorted(books.items(), key=lambda kv: str(kv[0])):
        if len(sides) < 2:
            continue  # one-sided: never counts
        ok = True
        book_ts = []
        for side, (t, r) in sides.items():
            size = r.get("size")
            prob = r.get("prob")
            if size is None or float(size) <= 0 or prob is None or not (0 < float(prob) < 1):
                ok = False
                break
            bt = parse_time(r.get("book_ts"))
            if bt is not None:
                book_ts.append(bt)
        if not ok:
            continue
        if len(book_ts) == len(sides) and book_ts:
            if cutoff - max(book_ts) > max_age_s:
                continue  # stale
            if max(book_ts) - min(book_ts) > max_side_skew_s:
                continue  # side skew
        return True, book
    return False, None


def replay(ledger_rows, events, quote_rows, model_latency=0.025, config_games=None):
    obs_by_game = {}
    for row in ledger_rows:
        if row.get("kind") == "feed_status":
            continue
        obs_by_game.setdefault(row.get("game_id"), []).append(row)
    for rows in obs_by_game.values():
        rows.sort(key=lambda r: (r.get("received_at", 0), r.get("ingest_seq", 0)))

    # bb_event <-> game_id mapping: config first, then ESPN rows, then ledger abbrs.
    game_to_bb = {}
    if config_games:
        for g in config_games:
            d = (g.get("tip_utc") or "")[:10]
            if g.get("away_abbr") and g.get("home_abbr") and d:
                game_to_bb[g["game_id"]] = f"nba:{d}-{g['away_abbr']}-{g['home_abbr']}"
    for e in events:
        if e.get("game_id") and e.get("bb_event"):
            game_to_bb[e["game_id"]] = e["bb_event"]
    for row in ledger_rows:
        gid = row.get("game_id")
        # ledger rows carry abbrs but not the panel date; config/espn mapping wins.
        if gid and gid not in game_to_bb and row.get("bb_event"):
            game_to_bb[gid] = row["bb_event"]
    if len(events) and len({e.get('game_id') for e in events}) == 1 and not game_to_bb:
        only = events[0].get("game_id")
        evs = {r.get("bb_event") for r in quote_rows if r.get("bb_event")}
        if len(evs) == 1:
            game_to_bb[only] = next(iter(evs))

    quotes_by_event = {}
    for r in quote_rows:
        quotes_by_event.setdefault(r.get("bb_event"), []).append(r)

    def evaluate(event, event_time):
        ev = dict(event, event_time=event_time)
        fox_t, cbs_t, errors = first_receipts(obs_by_game.get(event.get("game_id"), []), ev)
        confirmed = None
        ready = {}
        if fox_t is not None and cbs_t is not None:
            confirmed = max(fox_t, cbs_t)  # agreement: BOTH sources required
            completion = confirmed + model_latency
            for L in LAGS:
                ready[L] = completion <= event_time + L
        else:
            for L in LAGS:
                ready[L] = False
        bb = game_to_bb.get(event.get("game_id")) or event.get("bb_event")
        avail, books = {}, {}
        for L in LAGS:
            ok, book = quote_availability(quotes_by_event, bb, event_time + L)
            avail[L], books[L] = ok, book
        return {"fox_t": fox_t, "cbs_t": cbs_t, "errors": errors,
                "confirmed": confirmed, "ready": ready, "avail": avail, "books": books}

    per_event = []
    bracketed = 0
    for e in events:
        res = evaluate(e, e["event_time"])
        entry = {
            "game_id": e.get("game_id"), "play_id": e.get("play_id"),
            "event_time": e["event_time"],
            "resulting_state": [e["away_score"], e["home_score"]],
            "first_fox_receipt": res["fox_t"], "first_cbs_receipt": res["cbs_t"],
            "confirmation_time": res["confirmed"],
            "confirmation_delay_s": (res["confirmed"] - e["event_time"]) if res["confirmed"] is not None else None,
            "state_error": bool(res["errors"]),
            "state_error_sources": sorted(res["errors"]),
            "ready_15": res["ready"][15], "ready_20": res["ready"][20],
            "target_ask_available_15": res["avail"][15], "target_ask_available_20": res["avail"][20],
            "target_ask_book_15": res["books"][15], "target_ask_book_20": res["books"][20],
        }
        if e.get("bracket"):
            bracketed += 1
            lo_res = evaluate(e, e["bracket"][0])
            hi_res = evaluate(e, e["bracket"][1])
            entry["occurrence_bracket"] = e["bracket"]
            # Earlier occurrence = longer measured delay = lower readiness,
            # so the low end of the bracket gives the lower bound.
            entry["ready_bounds"] = {
                "R_15": [lo_res["ready"][15], hi_res["ready"][15]],
                "R_20": [lo_res["ready"][20], hi_res["ready"][20]],
            }
        per_event.append(entry)

    n = len(per_event)

    def share(key, rows=per_event):
        return (sum(1 for r in rows if r[key]) / len(rows)) if rows else 0.0

    per_game = {}
    for r in per_event:
        per_game.setdefault(r["game_id"], []).append(r)
    per_game_out = {}
    for gid, rows in sorted(per_game.items(), key=lambda kv: str(kv[0])):
        per_game_out[gid] = {
            "n_events": len(rows),
            "R_15": share("ready_15", rows), "R_20": share("ready_20", rows),
            "state_error_rate": share("state_error", rows),
            "target_ask_availability_15": share("target_ask_available_15", rows),
            "target_ask_availability_20": share("target_ask_available_20", rows),
            "missing_fox": sum(1 for r in rows if r["first_fox_receipt"] is None),
            "missing_cbs": sum(1 for r in rows if r["first_cbs_receipt"] is None),
        }

    summary = {
        "n_events": n,
        "model_latency_s": model_latency,
        "confirmation_policy": "fox_and_cbs_agreement; espn_async_reconciliation_only",
        "R_15": share("ready_15"),
        "R_20": share("ready_20"),
        "state_error_rate": share("state_error"),
        "target_ask_availability_15": share("target_ask_available_15"),
        "target_ask_availability_20": share("target_ask_available_20"),
        "missing_fox_count": sum(1 for r in per_event if r["first_fox_receipt"] is None),
        "missing_cbs_count": sum(1 for r in per_event if r["first_cbs_receipt"] is None),
        "per_game": per_game_out,
        "events": per_event,
    }
    if bracketed:
        lo15 = sum(1 for r in per_event if r.get("ready_bounds", {}).get("R_15", [r["ready_15"]])[0])
        hi15 = sum(1 for r in per_event if r.get("ready_bounds", {}).get("R_15", [r["ready_15"]])[1])
        lo20 = sum(1 for r in per_event if r.get("ready_bounds", {}).get("R_20", [r["ready_20"]])[0])
        hi20 = sum(1 for r in per_event if r.get("ready_bounds", {}).get("R_20", [r["ready_20"]])[1])
        summary["n_bracketed_events"] = bracketed
        summary["R_bounds"] = {
            "R_15": [lo15 / n if n else 0.0, hi15 / n if n else 0.0],
            "R_20": [lo20 / n if n else 0.0, hi20 / n if n else 0.0],
            "note": "lower bound uses the early end of the occurrence bracket (longest delay), upper bound the late end",
        }
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", action="append", required=True, help="capture ledger JSONL (repeatable)")
    ap.add_argument("--espn", required=True, help="ESPN reconciliation PBP file (JSONL or JSON list)")
    ap.add_argument("--quotes", required=True, help="BestBook panel quotes JSONL")
    ap.add_argument("--config", default=None, help="slate config JSON (for bb_event mapping)")
    ap.add_argument("--model-latency", type=float, default=0.025)
    ap.add_argument("--out", default=None, help="write summary JSON here (default stdout)")
    args = ap.parse_args(argv)

    ledger_rows = []
    for p in args.ledger:
        ledger_rows.extend(load_jsonl(p))
    events = load_events(args.espn)
    quotes = load_jsonl(args.quotes)
    config_games = None
    if args.config:
        with open(args.config) as f:
            cfg = json.load(f)
        config_games = cfg["games"] if isinstance(cfg, dict) else cfg
    summary = replay(ledger_rows, events, quotes, model_latency=args.model_latency,
                     config_games=config_games)
    text = json.dumps(summary, indent=2)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
