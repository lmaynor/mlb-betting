"""BNK-13 backfill drip runner: advances ONE bounded chunk of the plan per invocation.

Design rules (Luc, Nov 19, 2026: "backfilling all of these but very slowly",
"fine with it taking a few days"):
  * Never burst: every BettingPros request passes through a pacing wrapper that
    enforces >= 0.85 s between calls (the crawl's own shared 0.8 s discipline),
    on top of the crawl modules' own jittered page sleeps.
  * Bounded chunk: stop at whichever budget hits first (requests / units /
    wall-clock). Progress is a JSONL ledger; every unit is idempotent -- a unit
    whose partition already exists in the bucket is recorded "preexisting" and
    costs no request.
  * Blocked (401/403/CAPTCHA-shaped) stops the drip immediately and latches
    state.json status=blocked. Never retries around a block, never rotates
    identity.
  * Formats are the BNK-13 conventions, produced by the crawl modules
    themselves: props via mlb_core.odds.bettingpros_props (long format,
    Odds/bettingpros_{sport}/{slug}/{date}.parquet), games via
    mlb_core.odds.bettingpros_games (Odds/bettingpros_{sport}_games/...),
    0-row parquet = "crawled, nothing there" marker, raw never deleted.

Env (set by run_chunk.sh): GCS_BUCKET, GOOGLE_CLOUD_PROJECT,
GOOGLE_APPLICATION_CREDENTIALS, PYTHONPATH (mlb-betting-fixes checkout).
"""
from __future__ import annotations

import fcntl
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-fixes")

from mlb_core.odds import bettingpros as bp  # noqa: E402
from mlb_core.odds import bettingpros_games as bpg  # noqa: E402
from mlb_core.odds import bettingpros_props as bpp  # noqa: E402

HERE = Path(__file__).resolve().parent
PLAN = HERE / "plan_units.jsonl"
PROGRESS = HERE / "progress.jsonl"
ERRORS = HERE / "errors.jsonl"
STATE = HERE / "state.json"
LOCK = HERE / ".lock"

MAX_REQUESTS = int(os.environ.get("BNK13_MAX_REQUESTS", "150"))
MAX_UNITS = int(os.environ.get("BNK13_MAX_UNITS", "60"))
MAX_SECONDS = int(os.environ.get("BNK13_MAX_SECONDS", "480"))
PACE_SECONDS = 0.85

# ---------------------------------------------------------------------------
# Request counting + global pacing + block detection, wrapped around the one
# HTTP funnel every crawl module uses (bp.api_get).
# ---------------------------------------------------------------------------
_COUNTER = {"n": 0, "last": 0.0}
_orig_api_get = bp.api_get


class Blocked(RuntimeError):
    pass


def _is_block_text(s: str) -> bool:
    s = s.lower()
    return s.startswith(("401 ", "403 ")) or any(
        t in s for t in ("captcha", "cf-chl", "just a moment", "access denied"))


def counting_api_get(sess, path, params):
    wait = PACE_SECONDS - (time.time() - _COUNTER["last"])
    if wait > 0:
        time.sleep(wait)
    _COUNTER["n"] += 1
    try:
        out = _orig_api_get(sess, path, params)
    except RuntimeError as exc:
        if _is_block_text(str(exc)):
            raise Blocked(str(exc)[:300]) from exc
        raise
    _COUNTER["last"] = time.time()
    return out


bp.api_get = counting_api_get

# ---------------------------------------------------------------------------
# Storage: one cached bucket handle (bettingpros_games.write_day pattern --
# storage.write_parquet builds a fresh client per call).
# ---------------------------------------------------------------------------
_BUCKET = None


def bucket():
    global _BUCKET
    if _BUCKET is None:
        from mlb_core import storage
        _BUCKET = storage._gcs_client().bucket(storage._get_bucket())
    return _BUCKET


def write_frame(df, key: str) -> None:
    import io
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    bucket().blob(key).upload_from_string(buf.getvalue(), timeout=120)


def partition_exists(key: str) -> bool:
    return bucket().blob(key).exists()


def upload_ledger_copies() -> None:
    for name in ("progress.jsonl", "state.json", "plan_summary.json"):
        p = HERE / name
        if p.exists():
            bucket().blob(f"Odds/bettingpros_library_backfill/{name}").upload_from_string(
                p.read_bytes(), timeout=120)


# ---------------------------------------------------------------------------
# Game-prop flattening (games schema). Core game-odds markets go through
# bettingpros_games.build_game_rows verbatim; this covers the rest of the
# game-odds/game-props catalog. Side vocabulary mirrors the games module:
# home/away for team participants, over/under for total-shaped selections,
# otherwise the normalized selection label (yes/no etc.) -- rows are never
# dropped for an unrecognized side (incomplete is not invalid).
# ---------------------------------------------------------------------------

def _gameprop_side(sel: dict, offer: dict, ev: dict) -> str | None:
    """Event home/visitor and offer participants are team abbreviations
    (measured Nov 19, 2026: events carry home="TOR"; team-total offers carry
    participants[0].id="TOR" with over/under selections)."""
    label = (sel.get("selection") or sel.get("label") or "").strip().lower()
    team = None
    cands = []
    part = sel.get("participant")
    if isinstance(part, str):
        cands.append(part)
    parts = offer.get("participants") or []
    if parts and isinstance(parts[0], dict):
        cands.append(parts[0].get("id"))
    for cand in cands:
        if cand and cand == ev.get("home"):
            team = "home"
        elif cand and cand == ev.get("away"):
            team = "away"
    if label.startswith("over") or label == "o":
        return f"{team}_over" if team else "over"
    if label.startswith("under") or label == "u":
        return f"{team}_under" if team else "under"
    if label in ("yes", "no"):
        return label
    if team:
        return team
    return label or None


def build_gameprop_rows(slug: str, market_id: int, ds: str, offers: list, ev_map: dict) -> list[dict]:
    rows: list[dict] = []
    for o in offers:
        ev = ev_map.get(o.get("event_id"))
        if not ev:
            continue
        base = {"date": ds, "market": slug, "market_id": market_id, "event_id": o.get("event_id"),
                "scheduled": ev["scheduled"], "season_type": ev["season_type"],
                "event_status": ev["status"], "away": ev["away"], "home": ev["home"]}
        for sel in o.get("selections") or []:
            side = _gameprop_side(sel, o, ev)
            if side is None:
                continue
            op = sel.get("opening_line") or {}
            if op.get("cost") is not None and op.get("line") is not None:
                bid = op.get("book_id")
                rows.append({**base, "side": side, "line": op["line"],
                             "book_id": bid if bid is not None else -1,
                             "book": bpp.BOOK_NAMES.get(bid, f"book_{bid}"),
                             "book_kind": "open", "odds": op["cost"], "is_main": None,
                             "is_open": True, "updated": op.get("created")})
            for book in sel.get("books") or []:
                bid = book.get("id")
                for ln in book.get("lines") or []:
                    if ln.get("cost") is None or ln.get("line") is None or ln.get("is_off"):
                        continue
                    rows.append({**base, "side": side, "line": ln["line"], "book_id": bid,
                                 "book": bpp.BOOK_NAMES.get(bid, f"book_{bid}"),
                                 "book_kind": bpp.book_kind(bid), "odds": ln["cost"],
                                 "is_main": ln.get("main"), "is_open": False,
                                 "updated": ln.get("updated")})
    return rows


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------

def load_plan() -> list[dict]:
    return [json.loads(ln) for ln in PLAN.read_text().splitlines() if ln.strip()]


def load_done() -> set:
    done = set()
    if PROGRESS.exists():
        for ln in PROGRESS.read_text().splitlines():
            if ln.strip():
                r = json.loads(ln)
                done.add((r["sport"], r["family"], r["slug"], r["date"]))
    return done


def append_jsonl(path: Path, rec: dict) -> None:
    with path.open("a") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()
        os.fsync(f.fileno())


def unit_key(prefix: str, folder: str, ds: str) -> str:
    return f"{prefix}/{folder}/{ds}.parquet"


# ---------------------------------------------------------------------------
# Chunk
# ---------------------------------------------------------------------------

def run_chunk() -> int:
    t0 = time.time()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if state.get("status") == "blocked":
        print("DRIP_BLOCKED_LATCHED: state.json says blocked; not running. "
              "A human must clear state.json after review.")
        return 3
    if state.get("status") == "complete":
        print("DRIP_COMPLETE")
        return 0

    plan = load_plan()
    done = load_done()
    remaining = [u for u in plan
                 if (u["sport"], u["family"], u["slug"], u["date"]) not in done]
    if not remaining:
        state.update({"status": "complete", "updated": _now()})
        _write_state(state)
        upload_ledger_copies()
        print("DRIP_COMPLETE")
        return 0

    sessions: dict[str, object] = {}
    stats = {"units": 0, "rows": 0, "markers": 0, "preexisting": 0, "errors": 0}
    consecutive_errors = 0
    i = 0
    stop_reason = "plan position reached"
    while i < len(remaining):
        if _COUNTER["n"] >= MAX_REQUESTS:
            stop_reason = f"request budget {MAX_REQUESTS}"
            break
        if stats["units"] >= MAX_UNITS:
            stop_reason = f"unit budget {MAX_UNITS}"
            break
        if time.time() - t0 > MAX_SECONDS:
            stop_reason = f"wall-clock budget {MAX_SECONDS}s"
            break
        # group: consecutive units sharing (sport, date) share one events call
        u0 = remaining[i]
        group = []
        while (i < len(remaining) and remaining[i]["sport"] == u0["sport"]
               and remaining[i]["date"] == u0["date"]):
            group.append(remaining[i])
            i += 1
        sport, ds = u0["sport"], u0["date"]
        try:
            sess = sessions.get(sport)
            if sess is None:
                sess = sessions[sport] = bpp.make_session(sport)
            # which units in this group actually need crawling?
            need = []
            for u in group:
                key = unit_key(u["prefix"], u["folder"], ds)
                if partition_exists(key):
                    append_jsonl(PROGRESS, {**_ident(u), "rows": -1, "requests": 0,
                                            "status": "preexisting", "ts": _now()})
                    stats["preexisting"] += 1
                    stats["units"] += 1
                else:
                    need.append(u)
            if not need:
                consecutive_errors = 0
                continue
            ev_map = bpp.fetch_events_detail(sess, sport, ds)
            for u in need:
                if _COUNTER["n"] >= MAX_REQUESTS or stats["units"] >= MAX_UNITS:
                    break
                before = _COUNTER["n"]
                if u["family"] == "props":
                    offers = (bpp.fetch_offers_paged(sess, sport, u["market_id"],
                                                     list(ev_map), 0.8) if ev_map else [])
                    rows = bpp.build_prop_rows(sport, u["slug"], u["market_id"], ds,
                                               offers, ev_map)
                    write_frame(bpp.to_frame(rows), unit_key(u["prefix"], u["folder"], ds))
                elif u.get("core_label"):
                    offers = (bpg.fetch_offers(sess, sport, u["market_id"],
                                               list(ev_map), 0.8) if ev_map else [])
                    rows = bpg.build_game_rows(u["core_label"], u["market_id"], ds,
                                               offers, ev_map)
                    write_frame(bpg.to_frame(rows), unit_key(u["prefix"], u["folder"], ds))
                else:
                    offers = (bpg.fetch_offers(sess, sport, u["market_id"],
                                               list(ev_map), 0.8) if ev_map else [])
                    rows = build_gameprop_rows(u["slug"], u["market_id"], ds, offers, ev_map)
                    write_frame(bpg.to_frame(rows), unit_key(u["prefix"], u["folder"], ds))
                append_jsonl(PROGRESS, {**_ident(u), "rows": len(rows),
                                        "requests": _COUNTER["n"] - before,
                                        "status": "banked" if rows else "marker",
                                        "ts": _now()})
                stats["units"] += 1
                stats["rows"] += len(rows)
                stats["markers"] += 0 if rows else 1
            consecutive_errors = 0
        except (Blocked, bpg.Blocked) as exc:
            state.update({"status": "blocked", "blocked_at": _now(),
                          "blocked_reason": str(exc)[:300], "updated": _now()})
            _write_state(state)
            upload_ledger_copies()
            print(f"DRIP_BLOCKED: {exc}")
            return 3
        except Exception as exc:  # noqa: BLE001 -- one bad sport-day must not kill the drip
            stats["errors"] += 1
            consecutive_errors += 1
            append_jsonl(ERRORS, {"sport": sport, "date": ds, "error": str(exc)[:300],
                                  "ts": _now()})
            print(f"ERROR {sport} {ds}: {exc}", flush=True)
            if consecutive_errors >= 5:
                stop_reason = "circuit breaker: 5 consecutive sport-day errors"
                break
            time.sleep(min(60.0, 5.0 * consecutive_errors))

    done_now = len(done) + stats["units"]
    state.update({"status": "running", "updated": _now(),
                  "units_done": done_now, "units_total": len(plan),
                  "requests_total": state.get("requests_total", 0) + _COUNTER["n"],
                  "last_chunk": {**stats, "requests": _COUNTER["n"],
                                 "seconds": round(time.time() - t0, 1),
                                 "stop_reason": stop_reason}})
    _write_state(state)
    upload_ledger_copies()
    print(f"CHUNK_DONE units={stats['units']} rows={stats['rows']} "
          f"markers={stats['markers']} preexisting={stats['preexisting']} "
          f"errors={stats['errors']} requests={_COUNTER['n']} "
          f"progress={done_now}/{len(plan)} stop={stop_reason}")
    if done_now >= len(plan):
        state.update({"status": "complete", "updated": _now()})
        _write_state(state)
        upload_ledger_copies()
        print("DRIP_COMPLETE")
    return 0


def _ident(u: dict) -> dict:
    return {"sport": u["sport"], "family": u["family"], "slug": u["slug"], "date": u["date"]}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_state(state: dict) -> None:
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(STATE)


def main() -> int:
    lockf = LOCK.open("w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("DRIP_LOCKED: another chunk is running; exiting.")
        return 0
    return run_chunk()


if __name__ == "__main__":
    raise SystemExit(main())
