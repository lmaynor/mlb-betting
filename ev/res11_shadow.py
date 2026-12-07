"""
ev.res11_shadow -- RES-11 Stage 2: forward live shadow logger for the intraday
distribution-pop screen (RUL-20261116-intraday-pop-approach), VARIANT 2.

WHAT IT DOES. One firing rebuilds the Stage 1 replay frame for the current
window from the live banks -- OddsAccum raw snapshots (the same DEC-08
accumulator stream Stage 1 replayed), the EVSweep production-board archives
(the frozen distributions), the official NBA injury reports, and the NBA
box-score master (the G2 rotation input) -- runs the Stage 1 engine
(scripts/run_res11_stage1.py, imported unchanged) at the primary delta
0.045 with the 2-snapshot persistence rule as the firing rule, and banks
every NEW trigger to

    RES11/shadow/chunks/{run_id}-{sha8}.jsonl.gz     (create-only, append-only)
    RES11/shadow/runs/{run_id}.json                  (per-firing summary)
    RES11/shadow/finalized/{ET day}.jsonl.gz         (closes + fill linkage)
    RES11/shadow/state/mpg_cache_{hour}.json.gz      (derived G2 input cache)
    RES11/shadow/state/qcache/{feed}/{day}-{sha12}.zip  (derived quote cache:
        one zip per (feed, day) holding a JSON manifest plus one parquet blob
        per snapshot file, each blob sha256-pinned in the manifest; replaces
        the round-1 gzip-pickle cache, which required unpickling derived data
        on every read)
    RES11/shadow/state/incr_{run_id}.json            (incremental firing state)

G6 (stale opener) is a HARD VETO in shadow, per the ruling (it was flag-only
in the Stage 1 replay): a trigger whose G6 flag evaluates True is banked
with disposition "g6_vetoed" and is not a shadow trigger; the row is kept so
the veto itself stays auditable. G7 window tags are recorded, not gated.

Each trigger row carries the full guard-funnel state (the Stage 1 funnel is a
strict chain, so `funnel_stage_reached` plus the stage list is the complete
per-stage record), the frozen distribution (mu / dispersion / family /
P_dist), the target book's two-way quote, every active peer's de-vigged fair
at first sighting, and the t0 consensus. The finalize step (same firing, for
the two prior ET days) attaches the closing consensus (Stage 1's
leave-target-out last-pre-commence definition) and the next-snapshot fill
observation the Stage 2 drift bars need, so the Dec 13, 2026 judgment
computes closing price-ratio CLV, retention, drift, settled ROI and
calibration straight from the bank plus the outcome masters.

WHY REBUILD-PER-FIRING. The bank is the only state. Every firing recomputes
the frame from the raw banks and banks only trigger keys not already banked
(natural key: sport|event|player|stat|line|book|side|t0). Trigger
qualification is backward-looking (variant-2 confirmation, G4 velocity, the
re-arm scan's effect on later triggers), so a trigger banked from a partial
frame stays valid as the frame grows, and a later firing reproduces the same
t0 for the same key. Nothing depends on process memory, so the logger
survives VM reboots and Cloud Run task restarts by construction; durability
is verified by NEW banked rows, never by process existence.

ISOLATION (ruling section 5). Read-only against OddsAccum / EVSweep /
NBA injuries / NBA master; writes only under RES11/. No order path, no venue
calls, no contact with AUT-01 or PRD-04 jobs, windows, tapes or schedulers.

KILL SWITCH. Banking requires RES11_SHADOW_ARMED=1 in the job environment
(set only by deploy/setup_res11_shadow.sh). Without it the module exits 3
before touching the bank. Pausing the scheduler also disarms collection.

FRAME. Snapshots: ET days [today-5 .. today] (a game's pre-commence
snapshots live in the commence-day and prior folders; the extra days keep
G6 first-seen state and the re-arm series whole). Archives span the whole
frame plus 2 days forward, [today-5 .. today+2] -- an invariant, not a
tuning choice: the engine's distribution day-fallback (ct -> et -> utc)
matches a quote to the next game's distribution when the true one is
absent, so every game whose snapshots are in frame must have its archive
in the set (verified live in testing: a slid-out archive produced phantom
triggers priced off the following game's distribution). Injury folders
span the frame's game days plus one, [today-5 .. today+1], for the same
reason: the injury book is keyed by game date, and a game whose folder
slid out silently loses its G2 veto (also verified in testing). One disclosed
approximation vs the Stage 1 replay: G6 "first seen" is frame-relative; a
prop first posted more than 5 days before its game day would carry
frame-first state instead of true-first state. Props post 1-2 days out in
practice, and Stage 1 found the flag firing on 1 of 429 triggers. The
sliding frame has one more guard: a recomputed trigger that is the same
pop episode as an already-banked one (no reprice back inside the delta
between the two sightings -- the Stage 1 re-arm condition) is suppressed
rather than banked twice under a later t0 (see same_episode()).

Usage:  python -m ev.res11_shadow [--store gcs|gcloud|dir:PATH] [--bucket B]
        [--now ISO8601] [--dry-run]
        (--dry-run computes and prints the summary but banks nothing; the
        arm check is skipped only when --store is a dir: store)
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

_ET = ZoneInfo("America/New_York")

# The Stage 1 engine lives in scripts/run_res11_stage1.py (not a package);
# put the repo root and scripts/ on sys.path and import it unchanged.
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
for _p in (_ROOT, os.path.join(_ROOT, "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd  # noqa: E402

from ev import res11_pop as R  # noqa: E402
import run_res11_stage1 as S1  # noqa: E402
from ev.novig.shadow_bank import make_store  # noqa: E402

PREFIX = "RES11/shadow"
RULING = "RUL-20261116-intraday-pop-approach"
DELTA = R.PRIMARY_DELTA                    # 0.045, the ruling's primary operating point
VARIANT = 2                                # 2-snapshot persistence is the firing rule
ARM_ENV = "RES11_SHADOW_ARMED"
FEEDS = {"nba": "basketball_nba", "nhl": "icehockey_nhl"}   # sport -> OddsAccum feed key
MPG_CACHE_MAX_AGE = timedelta(hours=12)


# --------------------------------------------------------------------------- small helpers
def _write_local(root: str, rel: str, data: bytes) -> None:
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def _json_default(o):
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, (bool,)):
        return o
    try:
        import numpy as np
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
    except Exception:
        pass
    return str(o)


def natural_key(row: dict) -> str:
    """Dedup identity of a banked trigger (first-banked wins; append-only bank)."""
    return "|".join([row["sport"], row["event_id"], row["player_norm"], row["stat"],
                     f"{float(row['line']):.2f}", row["book"], row["side"], row["ts"]])


def base_key(row: dict) -> str:
    """The natural key without t0: one pop episode's identity across firings."""
    return "|".join([row["sport"], row["event_id"], row["player_norm"], row["stat"],
                     f"{float(row['line']):.2f}", row["book"], row["side"]])


def same_episode(dser: dict, cand: dict, banked: dict) -> bool:
    """True when a recomputed trigger is the same pop episode as an already
    banked one, not a genuine re-arm. The frame slides daily, so a pop whose
    first sighting slides out of the frame reappears with a later t0; banking
    it again would double-count one pop. A genuine re-arm (Stage 1 dedupe
    semantics) requires the book to reprice back inside the delta between
    episodes, so: same episode iff the frame's delta series for the key shows
    NO dip below the firing delta between the two sightings. A dip hidden
    before the frame start would require the whole first episode to predate
    the frame (props post 1-2 days out; the frame spans 6), so the rule is
    conservative in the right direction."""
    series = dser.get((cand["sport"], cand["event_id"], cand["player_norm"],
                       cand["stat"], float(cand["line"]), cand["book"],
                       cand["side"]), [])
    t_lo = min(pd.Timestamp(cand["ts"]), pd.Timestamp(banked["ts"]))
    t_hi = max(pd.Timestamp(cand["ts"]), pd.Timestamp(banked["ts"]))
    return not any(d < DELTA for ts, d in series if t_lo < ts < t_hi)


def disposition_for(g6) -> str:
    """G6 is a hard veto in shadow: only a positively-evaluated flag vetoes.
    An unevaluable flag (None) does not veto -- the same treatment the replay
    gave it (counted separately, never silently converted into a veto)."""
    return "g6_vetoed" if g6 is True else "trigger"


# --------------------------------------------------------------------------- mirror (live banks -> Stage 1 layout)
def build_mirror(store, root: str, frame_days, archive_days, injury_days) -> dict:
    """Download the live banks into the local layout the Stage 1 builders read.
    Source keys are the production bucket layout; missing days/files are
    skipped (off-days and not-yet-published archives are normal)."""
    counts: dict = {"read_errors": 0}
    for sport, feed in FEEDS.items():
        n = 0
        for day in frame_days:
            for key in store.list(f"OddsAccum/{feed}/raw/{day}/"):
                name = key.rsplit("/", 1)[-1]
                if name.startswith("props_") and name.endswith(".json"):
                    try:
                        _write_local(root, f"oddsaccum/{feed}_raw/{day}/{name}",
                                     store.read(key))
                        n += 1
                    except Exception:
                        counts["read_errors"] += 1
        counts[f"snapshots_{sport}"] = n
        os.makedirs(os.path.join(root, "oddsaccum", f"{feed}_raw"), exist_ok=True)
        n_arch = 0
        for day in archive_days:
            try:
                data = store.read(f"EVSweep/{sport}_props/archive/{day}.json")
            except Exception:
                continue
            _write_local(root, f"evs/{sport}/{day}.json", data)
            n_arch += 1
        counts[f"archives_{sport}"] = n_arch
        os.makedirs(os.path.join(root, "evs", sport), exist_ok=True)
    n_inj = 0
    for day in injury_days:
        for key in store.list(f"NBA/injuries/official/{day}/"):
            name = key.rsplit("/", 1)[-1]
            if name.startswith("report_") and name.endswith(".csv"):
                try:
                    _write_local(root, f"injuries/{day}/{name}", store.read(key))
                    n_inj += 1
                except Exception:
                    counts["read_errors"] += 1
    counts["injury_reports"] = n_inj
    os.makedirs(os.path.join(root, "injuries"), exist_ok=True)
    os.makedirs(os.path.join(root, "masters"), exist_ok=True)
    return counts


# --------------------------------------------------------------------------- G2 rotation input (mpg), cached in the bank
def build_mpg_by_norm(masters_dir: str) -> dict:
    """Minutes-per-game before each game date, keyed (player_norm, game_date).

    The accumulation is exactly run_res11_stage1.build_outcomes' (master-to-date
    mean of minutes over prior game dates, per player), minus the outcome maps
    the shadow never uses -- settlement belongs to the Dec 13 judgment, which
    reads the masters itself. Column subset differs from the driver's only in
    dropping columns the accumulation never touches."""
    nba = pd.read_csv(os.path.join(masters_dir, "nba_boxscores.csv"),
                      usecols=["date", "player_id", "name", "played", "minutes"])
    nba = nba[nba["played"].fillna(0).astype(float) > 0]
    nba["player_norm"] = nba["name"].map(S1.snorm)
    nba["mins_num"] = nba["minutes"].map(S1._minutes)
    g = nba.sort_values("date").groupby(["player_id", "date"], as_index=False).agg(
        mins=("mins_num", "sum"))
    nba_mpg: dict = {}
    for pid, sub in g.groupby("player_id"):
        prior_m, prior_n = 0.0, 0
        for rec in sub.itertuples(index=False):
            if prior_n > 0:
                nba_mpg[(pid, rec.date)] = prior_m / prior_n
            prior_m += float(rec.mins or 0.0)
            prior_n += 1
    pid_norm = dict(zip(nba["player_id"], nba["player_norm"]))
    return {(pid_norm.get(pid, ""), day): v for (pid, day), v in nba_mpg.items()}


def load_or_build_mpg(store, root: str, now_utc: datetime,
                      allow_cache_write: bool = True) -> tuple[dict, str]:
    """The mpg table rebuilt from the 68MB master at most twice a day; the
    derived table is cached in the bank (create-only, hour-stamped) so a
    firing after a restart reuses it. Staleness is immaterial: G2's rotation
    test is a >= 15 mpg threshold."""
    for key in sorted(store.list(f"{PREFIX}/state/"), reverse=True):
        if "/mpg_cache_" not in key:
            continue
        try:
            payload = json.loads(gzip.decompress(store.read(key)))
            if now_utc - datetime.fromisoformat(payload["built_at"]) < MPG_CACHE_MAX_AGE:
                mpg = {(pn, day): float(v) for pn, day, v in payload["mpg"]}
                return mpg, f"cache:{key.rsplit('/', 1)[-1]}"
        except Exception:
            continue
    _write_local(root, "masters/nba_boxscores.csv", store.read("NBA/player_boxscores_master.csv"))
    mpg = build_mpg_by_norm(os.path.join(root, "masters"))
    payload = {"built_at": now_utc.isoformat(),
               "mpg": [[pn, day, v] for (pn, day), v in mpg.items()]}
    if allow_cache_write:
        blob = gzip.compress(json.dumps(payload).encode())
        name = f"mpg_cache_{now_utc.strftime('%Y%m%d%H')}.json.gz"
        store.write_new(f"{PREFIX}/state/{name}", blob)
    return mpg, "built"


# --------------------------------------------------------------------------- bank restore / write
def restore_bank(store) -> tuple[set, list]:
    keys: set = set()
    rows: list = []
    for key in store.list(f"{PREFIX}/chunks/"):
        if not key.endswith(".jsonl.gz"):
            continue
        for line in gzip.decompress(store.read(key)).decode().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            keys.add(natural_key(row))
            rows.append(row)
    return keys, rows


def write_chunk(store, rows: list, run_id: str) -> str:
    body = "".join(json.dumps(r, default=_json_default, sort_keys=True) + "\n" for r in rows)
    blob = gzip.compress(body.encode())
    sha8 = hashlib.sha1(blob).hexdigest()[:8]
    key = f"{PREFIX}/chunks/{run_id}-{sha8}.jsonl.gz"
    if not store.write_new(key, blob):
        raise RuntimeError(f"chunk name collision on {key} (same run id, different content)")
    return key


# --------------------------------------------------------------------------- trigger rows
def trigger_rows(eng, trig: pd.DataFrame, run_id: str, banked_at: datetime) -> list:
    """Banked form of the variant-2 trigger set: full candidate context, the
    frozen distribution, peer quotes at first sighting, G6 disposition, G7 tag."""
    q = eng.q
    qkey = {}
    for r in q.itertuples(index=False):
        qkey[(r.sport, r.ts, r.event_id, r.player_norm, r.stat, round(float(r.line), 2),
              r.book)] = r
    rows = []
    for rec in trig.itertuples(index=False):
        qr = qkey.get((rec.sport, rec.ts, rec.event_id, rec.player_norm, rec.stat,
                       round(float(rec.line), 2), rec.book))
        # active peers at t0 (leave-target-out de-vigged fairs), from the engine's
        # consensus series at the trigger's own snapshot
        peers: dict = {}
        series = eng.cons.get((rec.sport, rec.event_id, rec.player_norm, rec.stat,
                               rec.line), [])
        for ts_i, books in series:
            if ts_i == rec.ts:
                peers = {b: float(f) for b, f in books.items() if b != rec.book}
                break
        g6 = S1.g6_flag(eng, rec)
        rows.append({
            "ruling": RULING, "variant": VARIANT, "delta": DELTA,
            "run_id": run_id, "banked_at": banked_at.isoformat(),
            "sport": rec.sport, "ts": _json_default(rec.ts),
            "event_id": rec.event_id, "commence": _json_default(rec.commence),
            "et_day": rec.et_day, "ct_day": rec.ct_day,
            "home": rec.home, "away": rec.away, "book": rec.book,
            "stat": rec.stat, "player": rec.player, "player_norm": rec.player_norm,
            "team_full": rec.team_full, "line": float(rec.line), "side": rec.side,
            "delta_pop": float(rec.delta), "p_dist": float(rec.p_dist),
            "q_book": float(rec.q_book), "am": float(rec.am),
            "over_am": (float(qr.over_am) if qr is not None else None),
            "under_am": (float(qr.under_am) if qr is not None else None),
            "mu": (float(qr.mu) if qr is not None and qr.mu == qr.mu else None),
            "disp": (float(qr.disp) if qr is not None and qr.disp == qr.disp else None),
            "family": (qr.family if qr is not None else None),
            "p_dist_over": (float(qr.p_dist_over)
                            if qr is not None and qr.p_dist_over == qr.p_dist_over else None),
            "age_sec": (float(rec.age_sec) if rec.age_sec is not None else None),
            "hold": float(rec.hold), "alt_ladder": bool(rec.alt),
            "mins_to_start": float(rec.mins_to_start),
            "n_peers": int(rec.n_peers), "n_sharp_peers": int(rec.n_sharp_peers),
            "peer_med_side": (float(rec.peer_med_side)
                              if rec.peer_med_side is not None else None),
            "peer_mad": (float(rec.peer_mad)
                         if rec.peer_mad is not None and rec.peer_mad == rec.peer_mad else None),
            "peers_at_t0": peers,
            "funnel_stage_reached": int(rec.stage_reached),
            "funnel_stages": list(S1.Engine.FUNNEL_STAGES),
            "g4_evaluable": (None if rec.g4_evaluable is None else bool(rec.g4_evaluable)),
            "g6_flag": g6, "g7_tag": S1.window_tag(rec),
            "disposition": disposition_for(g6),
        })
    return rows


# --------------------------------------------------------------------------- finalize (closes + fill linkage)
def filled_next(eng, sport: str, event_id: str, ts, player_norm: str, stat: str,
                line: float, book: str, side: str) -> dict:
    """Next-snapshot fill observation: the first snapshot after t0 in which the
    event appears; whether the target book still quotes the same line two-sided
    there, and at what price. (The quotes frame holds two-sided cells only, so
    presence at the line IS a two-sided quote.)"""
    q = eng.q
    sub = q[(q["sport"] == sport) & (q["event_id"] == event_id)]
    later = sorted({t for t in sub["ts"] if t > ts})
    if not later:
        return {"next_snap_ts": None, "filled_next": None,
                "q_book_next": None, "am_next": None}
    nts = later[0]
    cell = sub[(sub["ts"] == nts) & (sub["player_norm"] == player_norm)
               & (sub["stat"] == stat) & (sub["line"] == line)
               & (sub["book"] == book)]
    if not len(cell):
        return {"next_snap_ts": _json_default(nts), "filled_next": False,
                "q_book_next": None, "am_next": None}
    r0 = cell.iloc[0]
    return {"next_snap_ts": _json_default(nts), "filled_next": True,
            "q_book_next": float(r0["q_over"] if side == "over" else r0["q_under"]),
            "am_next": float(r0["over_am"] if side == "over" else r0["under_am"])}


def finalize_day(store, eng, banked_rows: list, et_day: str, run_id: str,
                 now_utc: datetime, dry_run: bool) -> str | None:
    """Attach closing consensus + fill linkage to one ET day's triggers and
    bank the enriched day file (create-only). Returns the key, or None when
    there is nothing to do yet (no triggers, games not all commenced, or the
    day is already finalized)."""
    key = f"{PREFIX}/finalized/{et_day}.jsonl.gz"
    if store.list(key):
        return None
    trig = [r for r in banked_rows
            if r["et_day"] == et_day and r["disposition"] == "trigger"]
    if not trig:
        return None
    if any(datetime.fromisoformat(r["commence"]) >= now_utc - timedelta(minutes=15)
           for r in trig):
        return None                                    # a game has not tipped yet
    df = pd.DataFrame(trig)
    df["ts"] = pd.to_datetime(df["ts"])
    df["commence"] = pd.to_datetime(df["commence"])
    closed = eng.attach_close(df)          # row order/index preserved from df
    out = []
    for i in range(len(closed)):
        crow = closed.iloc[i]
        enriched = dict(trig[i])
        pc = crow["p_cons_close"]
        enriched["p_cons_close"] = None if pc is None or pc != pc else float(pc)
        enriched.update(filled_next(eng, crow["sport"], crow["event_id"], crow["ts"],
                                    crow["player_norm"], crow["stat"],
                                    float(crow["line"]), crow["book"], crow["side"]))
        enriched["finalized_at"] = now_utc.isoformat()
        enriched["finalized_run_id"] = run_id
        out.append(enriched)
    if dry_run:
        return f"{key} (dry-run, {len(out)} rows)"
    body = "".join(json.dumps(r, default=_json_default, sort_keys=True) + "\n" for r in out)
    if not store.write_new(key, gzip.compress(body.encode())):
        return None                                    # a concurrent firing won
    return key


# --------------------------------------------------------------------------- incremental state & quote cache
INCR_STATE_KIND = "res11_incr_state_v1"


class _IncrFallback(Exception):
    """Signal that incremental state or cache cannot be trusted; fall back to full."""


def _mpg_fingerprint(mpg: dict) -> str:
    """Deterministic sha1 fingerprint of the (player_norm, game_date) -> mpg table."""
    rows = sorted([pn, day, v] for (pn, day), v in mpg.items())
    return hashlib.sha1(json.dumps(rows, default=str).encode()).hexdigest()


QCACHE_KIND = "res11_qcache_v2"


def _qcache_key(feed: str, day: str, files_sorted: list[str]) -> str:
    sha12 = hashlib.sha1("\n".join(files_sorted).encode()).hexdigest()[:12]
    return f"{PREFIX}/state/qcache/{feed}/{day}-{sha12}.zip"


def _parse_single_snapshot(feed: str, day: str, fname: str, *,
                           src_path: str | None = None,
                           raw_bytes: bytes | None = None) -> pd.DataFrame:
    """Parse one OddsAccum snapshot via a one-file mini mirror so each DataFrame
    is identical to S1.build_quotes output (including empty sibling feed dir)."""
    with tempfile.TemporaryDirectory() as mini:
        for f in FEEDS.values():
            os.makedirs(os.path.join(mini, "oddsaccum", f"{f}_raw"), exist_ok=True)
        day_dir = os.path.join(mini, "oddsaccum", f"{feed}_raw", day)
        os.makedirs(day_dir, exist_ok=True)
        dst = os.path.join(day_dir, fname)
        if src_path is not None:
            os.symlink(src_path, dst)
        elif raw_bytes is not None:
            with open(dst, "wb") as fh:
                fh.write(raw_bytes)
        else:
            raise ValueError("either src_path or raw_bytes must be provided")
        df, _ = S1.build_quotes(mini)
        return df


def _write_new_atomic(store, key: str, data: bytes) -> bool:
    """Create-only write that never leaves a truncated object behind.

    Root cause of the round-1 storeB incident: DirStore.write_new creates
    the target file and streams the bytes in place, so when the writer died
    mid-write (VM reboot), incr_20261207T050700Z.json was left truncated at
    8,207 bytes of invalid JSON and the next firing had to fall back to a
    full reprocess. For a DirStore this writes a temp sibling and
    os.replace()s it into place: a crash leaves at most the temp file,
    which the state listing ignores (it only accepts *.json), and the
    previous complete state stays readable. Object stores (GCS) put an
    object atomically in a single request, so the plain create-only write
    is already atomic there and is used unchanged."""
    path_of = getattr(store, "_p", None)
    if path_of is None:
        return store.write_new(key, data)
    if store.list(key):
        return False
    path = path_of(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    return True


def _write_qcache(store, feed: str, day: str, files_sorted: list[str],
                  by_file: dict) -> str:
    """Write one (feed, day) quote cache as a zip: a JSON manifest plus one
    parquet blob per non-empty snapshot file. The manifest pins every blob's
    sha256 and row count, so a reader can verify integrity before trusting a
    single row (see _load_qcache). Empty frames are recorded in the manifest
    by column list only; they contribute no rows at concat time."""
    key = _qcache_key(feed, day, files_sorted)
    entries: dict = {}
    blobs: dict = {}
    for i, fname in enumerate(files_sorted):
        df = by_file[fname]
        meta = {"rows": int(len(df)), "columns": [str(c) for c in df.columns],
                "entry": None, "sha256": None}
        if not len(df):
            # an empty frame's only content is its schema; pin the dtypes so
            # the round-trip is exact, not just column-deep
            meta["dtypes"] = {str(c): str(df[c].dtype) for c in df.columns}
        if len(df):
            buf = io.BytesIO()
            df.to_parquet(buf, engine="pyarrow")
            raw = buf.getvalue()
            meta["entry"] = f"f{i}.parquet"
            meta["sha256"] = hashlib.sha256(raw).hexdigest()
            blobs[meta["entry"]] = raw
        entries[fname] = meta
    manifest = {"kind": QCACHE_KIND, "files": files_sorted, "entries": entries}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, sort_keys=True))
        for name in sorted(blobs):
            zf.writestr(name, blobs[name])
    _write_new_atomic(store, key, out.getvalue())
    return key


def _load_qcache(store, key: str, expected_files: list[str]) -> dict:
    """Read and verify one (feed, day) qcache object; raise _IncrFallback on
    any mismatch. Verification, in order: zip parses, manifest kind matches,
    manifest file list equals the state's expected list, every non-empty
    file's parquet blob matches its pinned sha256 and row count, and every
    frame carries the key columns the incremental path relies on."""
    try:
        with zipfile.ZipFile(io.BytesIO(store.read(key))) as zf:
            manifest = json.loads(zf.read("manifest.json"))
            blobs = {name: zf.read(name) for name in zf.namelist()
                     if name != "manifest.json"}
    except Exception as exc:
        raise _IncrFallback(f"qcache read failed for {key}: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("kind") != QCACHE_KIND:
        raise _IncrFallback(f"qcache manifest kind mismatch for {key}")
    files = manifest.get("files")
    entries = manifest.get("entries")
    if (not isinstance(files, list) or not isinstance(entries, dict)
            or files != expected_files or set(files) != set(entries.keys())):
        raise _IncrFallback(f"qcache file list mismatch for {key}")
    by_file: dict = {}
    for fname in files:
        meta = entries[fname]
        if not isinstance(meta, dict) or not isinstance(meta.get("rows"), int):
            raise _IncrFallback(f"qcache entry malformed for {key}:{fname}")
        if meta["rows"] == 0:
            cols = meta.get("columns") or None
            empty = pd.DataFrame(columns=cols)
            dtypes = meta.get("dtypes")
            if dtypes:
                try:
                    empty = empty.astype(dtypes)
                except Exception as exc:
                    raise _IncrFallback(
                        f"qcache empty-frame dtypes bad for {key}:{fname}") from exc
            by_file[fname] = empty
            continue
        raw = blobs.get(meta.get("entry") or "")
        if raw is None:
            raise _IncrFallback(f"qcache blob missing for {key}:{fname}")
        if hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
            raise _IncrFallback(f"qcache sha256 mismatch for {key}:{fname}")
        try:
            df = pd.read_parquet(io.BytesIO(raw), engine="pyarrow")
        except Exception as exc:
            raise _IncrFallback(f"qcache parquet unreadable for {key}:{fname}: {exc}") from exc
        if len(df) != meta["rows"]:
            raise _IncrFallback(f"qcache row count mismatch for {key}:{fname}")
        if "sport" not in df.columns or "event_id" not in df.columns:
            raise _IncrFallback(f"qcache DataFrame missing key columns for {key}")
        by_file[fname] = df
    return by_file


def _load_incr_state(store, et_today, frame_days: list[str]) -> dict | None:
    """Load the latest incremental state object and validate its schema and window."""
    try:
        keys = [k for k in store.list(f"{PREFIX}/state/")
                if "/incr_" in k and k.endswith(".json")]
        if not keys:
            return None
        state = json.loads(store.read(max(keys)))
    except Exception:
        return None
    if not isinstance(state, dict):
        return None
    if state.get("kind") != INCR_STATE_KIND:
        return None
    if state.get("et_today") != et_today.isoformat():
        return None
    if state.get("frame_days") != frame_days:
        return None
    snap_files = state.get("snapshot_files")
    qcache_keys = state.get("qcache_keys")
    inj_files = state.get("injury_files")
    arch_sha = state.get("archive_sha")
    mpg_fp = state.get("mpg_fp")
    if (not isinstance(snap_files, dict) or not isinstance(qcache_keys, dict)
            or not isinstance(inj_files, list) or not isinstance(arch_sha, dict)
            or not isinstance(mpg_fp, str)):
        return None
    if not all(isinstance(k, str) for k in inj_files):
        return None
    if not all(isinstance(k, str) and isinstance(v, str) for k, v in arch_sha.items()):
        return None
    for feed in FEEDS.values():
        sf_feed = snap_files.get(feed)
        qk_feed = qcache_keys.get(feed)
        if not isinstance(sf_feed, dict) or not isinstance(qk_feed, dict):
            return None
        for day in frame_days:
            files = sf_feed.get(day)
            qkey = qk_feed.get(day)
            if (not isinstance(files, list) or not all(isinstance(f, str) for f in files)
                    or files != sorted(files) or not isinstance(qkey, str) or not qkey):
                return None
    return state


def _write_incr_state(store, run_id: str, et_today, frame_days: list[str],
                      snapshot_files: dict, qcache_keys: dict,
                      injury_files: list[str], archive_sha: dict,
                      mpg_fp: str) -> str:
    state = {
        "kind": INCR_STATE_KIND,
        "run_id": run_id,
        "et_today": et_today.isoformat(),
        "frame_days": frame_days,
        "snapshot_files": snapshot_files,
        "qcache_keys": qcache_keys,
        "injury_files": sorted(injury_files),
        "archive_sha": archive_sha,
        "mpg_fp": mpg_fp,
    }
    key = f"{PREFIX}/state/incr_{run_id}.json"
    _write_new_atomic(store, key, json.dumps(state, indent=1, sort_keys=True).encode())
    return key


def _populate_state_from_mirror(store, root: str, run_id: str, et_today,
                                frame_days: list[str], archive_days: list[str],
                                injury_days: list[str], mpg: dict) -> None:
    """Populate qcache for every (feed, day) from an already-downloaded mirror
    directory (no re-downloads) and write the incremental state."""
    snapshot_files: dict = {}
    qcache_keys: dict = {}
    for feed in FEEDS.values():
        snapshot_files[feed] = {}
        qcache_keys[feed] = {}
        for day in sorted(frame_days):
            day_dir = os.path.join(root, "oddsaccum", f"{feed}_raw", day)
            if os.path.isdir(day_dir):
                files = sorted(
                    f for f in os.listdir(day_dir)
                    if f.startswith("props_") and f.endswith(".json")
                )
            else:
                files = []
            by_file = {
                fname: _parse_single_snapshot(
                    feed, day, fname, src_path=os.path.join(day_dir, fname)
                )
                for fname in files
            }
            qkey = _write_qcache(store, feed, day, files, by_file)
            snapshot_files[feed][day] = files
            qcache_keys[feed][day] = qkey

    archive_sha: dict = {}
    for sport in FEEDS:
        for day in archive_days:
            arch_path = os.path.join(root, "evs", sport, f"{day}.json")
            if os.path.exists(arch_path):
                with open(arch_path, "rb") as fh:
                    archive_sha[f"EVSweep/{sport}_props/archive/{day}.json"] = (
                        hashlib.sha1(fh.read()).hexdigest()
                    )

    injury_files: list[str] = []
    for day in injury_days:
        inj_dir = os.path.join(root, "injuries", day)
        if os.path.isdir(inj_dir):
            for fname in sorted(os.listdir(inj_dir)):
                if fname.startswith("report_") and fname.endswith(".csv"):
                    injury_files.append(f"NBA/injuries/official/{day}/{fname}")
    injury_files.sort()

    _write_incr_state(
        store, run_id, et_today, frame_days, snapshot_files, qcache_keys,
        injury_files, archive_sha, _mpg_fingerprint(mpg),
    )


def _needs_finalize(store, banked_rows: list, et_day: str, now_utc: datetime) -> bool:
    """Pre-check matching finalize_day's gates so incremental runs avoid building
    a full Engine when there is nothing ready to finalize."""
    key = f"{PREFIX}/finalized/{et_day}.jsonl.gz"
    if store.list(key):
        return False
    trig = [r for r in banked_rows
            if r["et_day"] == et_day and r["disposition"] == "trigger"]
    if not trig:
        return False
    if any(datetime.fromisoformat(r["commence"]) >= now_utc - timedelta(minutes=15)
           for r in trig):
        return False
    return True


def _score_and_bank(store, quotes_df: pd.DataFrame, dists: pd.DataFrame,
                    mpg: dict, injuries, banked_keys: set, banked_rows: list,
                    run_id: str, now_utc: datetime, dry_run: bool):
    """Run S1.Engine on quotes_df, dedup against banked triggers, and write chunk."""
    rows, new_rows, chunk_key = [], [], None
    funnel, n_cand_primary, n_suppressed = {}, 0, 0
    eng = S1.Engine(quotes_df, dists, {}, mpg, {}, injuries)
    cand = eng.evaluate()
    dser = eng.delta_series()
    if len(cand):
        trig = eng.build_triggers(cand, dser, DELTA, VARIANT)
        rows = trigger_rows(eng, trig, run_id, now_utc)
        sub = cand[cand["delta"] >= DELTA]
        n_cand_primary = int(len(sub))
        for i, stage in enumerate(S1.Engine.FUNNEL_STAGES):
            funnel[stage] = int((sub["stage_reached"] >= i).sum())
    banked_base: dict = {}
    for r in banked_rows:
        banked_base.setdefault(base_key(r), []).append(r)
    for r in rows:
        if natural_key(r) in banked_keys:
            continue
        if any(same_episode(dser, r, p)
               for p in banked_base.get(base_key(r), [])):
            n_suppressed += 1
            continue
        new_rows.append(r)
    if new_rows and not dry_run:
        chunk_key = write_chunk(store, new_rows, run_id)
    return eng, rows, new_rows, chunk_key, funnel, n_cand_primary, n_suppressed


def _try_prepare_incremental(store, et_today, frame_days: list[str],
                             archive_days: list[str], injury_days: list[str]) -> dict | None:
    """Validate incremental state, list inputs, update quotes from qcache, and
    return the prepared context. Any state/cache error or inconsistency returns
    None so the caller falls back to the full path before anything is banked."""
    try:
        state = _load_incr_state(store, et_today, frame_days)
        if state is None:
            return None

        # List snapshot files per (feed, day) and injury files for injury_days.
        snapshot_files_now: dict = {}
        for feed in FEEDS.values():
            snapshot_files_now[feed] = {}
            for day in sorted(frame_days):
                files = []
                for key in store.list(f"OddsAccum/{feed}/raw/{day}/"):
                    name = key.rsplit("/", 1)[-1]
                    if name.startswith("props_") and name.endswith(".json"):
                        files.append(name)
                snapshot_files_now[feed][day] = sorted(files)

        injury_files_now: list[str] = []
        for day in injury_days:
            for key in store.list(f"NBA/injuries/official/{day}/"):
                name = key.rsplit("/", 1)[-1]
                if name.startswith("report_") and name.endswith(".csv"):
                    injury_files_now.append(key)
        injury_files_now.sort()

        # Read and hash archives; an existing archive changing sha invalidates incremental.
        archive_bytes: dict = {}
        archive_sha_now: dict = {}
        for sport in FEEDS:
            for day in archive_days:
                key = f"EVSweep/{sport}_props/archive/{day}.json"
                try:
                    data = store.read(key)
                except Exception:
                    continue
                archive_bytes[(sport, day)] = data
                archive_sha_now[key] = hashlib.sha1(data).hexdigest()

        for key, prev_sha in state["archive_sha"].items():
            if archive_sha_now.get(key) != prev_sha:
                raise _IncrFallback(f"archive sha changed or missing: {key}")

        # Assemble quotes frame from qcache + parse only new snapshot files.
        affected_events: set = set()
        new_snapshot_files: dict = {}
        new_qcache_keys: dict = {}
        pending_qcaches: list = []
        quote_parts: list = []
        n_new_files = 0
        n_removed_files = 0

        for feed in FEEDS.values():
            new_snapshot_files[feed] = {}
            new_qcache_keys[feed] = {}
            for day in sorted(frame_days):
                cached_files = state["snapshot_files"][feed][day]
                by_file = dict(_load_qcache(store, state["qcache_keys"][feed][day],
                                            cached_files))
                files_now = snapshot_files_now[feed][day]
                cached_set = set(cached_files)
                now_set = set(files_now)
                removed_files = sorted(cached_set - now_set)
                new_files = sorted(now_set - cached_set)

                for fname in removed_files:
                    df_rem = by_file.pop(fname)
                    if len(df_rem):
                        affected_events.update(zip(df_rem["sport"], df_rem["event_id"]))
                    n_removed_files += 1

                for fname in new_files:
                    raw = store.read(f"OddsAccum/{feed}/raw/{day}/{fname}")
                    df_new = _parse_single_snapshot(feed, day, fname, raw_bytes=raw)
                    if len(df_new):
                        affected_events.update(zip(df_new["sport"], df_new["event_id"]))
                    by_file[fname] = df_new
                    n_new_files += 1

                if new_files or removed_files:
                    files_sorted = sorted(by_file.keys())
                    qkey = _qcache_key(feed, day, files_sorted)
                    pending_qcaches.append((feed, day, files_sorted, by_file))
                    new_snapshot_files[feed][day] = files_sorted
                    new_qcache_keys[feed][day] = qkey
                else:
                    new_snapshot_files[feed][day] = cached_files
                    new_qcache_keys[feed][day] = state["qcache_keys"][feed][day]

                for fname in new_snapshot_files[feed][day]:
                    df = by_file[fname]
                    if len(df):
                        quote_parts.append(df)

        quotes = pd.concat(quote_parts, ignore_index=True) if quote_parts else pd.DataFrame()
        return {
            "state": state,
            "archive_bytes": archive_bytes,
            "archive_sha_now": archive_sha_now,
            "injury_files_now": injury_files_now,
            "quotes": quotes,
            "affected_events": affected_events,
            "new_snapshot_files": new_snapshot_files,
            "new_qcache_keys": new_qcache_keys,
            "pending_qcaches": pending_qcaches,
            "n_new_files": n_new_files,
            "n_removed_files": n_removed_files,
        }
    except Exception:
        return None


def _build_incremental_mirror(store, root: str, archive_days: list[str],
                              archive_bytes: dict,
                              injury_files_now: list[str]) -> tuple[dict, list[str]]:
    """Build mirror for archives and injuries without downloading snapshot files."""
    counts: dict = {"read_errors": 0}
    for sport, feed in FEEDS.items():
        counts[f"snapshots_{sport}"] = 0
        os.makedirs(os.path.join(root, "oddsaccum", f"{feed}_raw"), exist_ok=True)
        n_arch = 0
        for day in archive_days:
            data = archive_bytes.get((sport, day))
            if data is not None:
                _write_local(root, f"evs/{sport}/{day}.json", data)
                n_arch += 1
        counts[f"archives_{sport}"] = n_arch
        os.makedirs(os.path.join(root, "evs", sport), exist_ok=True)

    n_inj = 0
    injury_files_written: list[str] = []
    for key in injury_files_now:
        _, _, _, day, name = key.split("/", 4)
        try:
            _write_local(root, f"injuries/{day}/{name}", store.read(key))
            n_inj += 1
            injury_files_written.append(key)
        except Exception:
            counts["read_errors"] += 1
    counts["injury_reports"] = n_inj
    os.makedirs(os.path.join(root, "injuries"), exist_ok=True)
    os.makedirs(os.path.join(root, "masters"), exist_ok=True)
    return counts, sorted(injury_files_written)


def _run_incremental(store, ctx: dict, run_id: str, now_utc: datetime, et_today,
                     frame_days: list[str], archive_days: list[str],
                     t_start: float) -> dict:
    """Execute the incremental scoring path using pre-validated qcache quotes."""
    state = ctx["state"]
    quotes = ctx["quotes"]
    affected_events = set(ctx["affected_events"])
    day = timedelta(days=1)

    with tempfile.TemporaryDirectory() as td:
        counts, injury_files_written = _build_incremental_mirror(
            store, td, archive_days, ctx["archive_bytes"], ctx["injury_files_now"]
        )
        mpg, mpg_source = load_or_build_mpg(store, td, now_utc, allow_cache_write=True)
        mpg_fp = _mpg_fingerprint(mpg)
        dists, dist_meta = S1.build_distributions(td)
        injuries = S1.InjuryBook(td)

    # Invalidations from newly arrived injuries, new archive days, or changed mpg.
    if len(quotes):
        added_inj_days = {
            k.rsplit("/", 2)[-2]
            for k in (set(injury_files_written) - set(state["injury_files"]))
        }
        if added_inj_days:
            mask = (quotes["sport"] == "nba") & quotes["et_day"].isin(added_inj_days)
            affected_events.update(
                zip(quotes.loc[mask, "sport"], quotes.loc[mask, "event_id"])
            )

        new_arch_keys = set(ctx["archive_sha_now"].keys()) - set(state["archive_sha"].keys())
        new_arch_days = {
            k.rsplit("/", 1)[-1].removesuffix(".json") for k in new_arch_keys
        }
        if new_arch_days:
            mask = (
                quotes["ct_day"].isin(new_arch_days)
                | quotes["et_day"].isin(new_arch_days)
                | quotes["utc_day"].isin(new_arch_days)
            )
            affected_events.update(
                zip(quotes.loc[mask, "sport"], quotes.loc[mask, "event_id"])
            )

        if mpg_fp != state["mpg_fp"]:
            mask = quotes["sport"] == "nba"
            affected_events.update(
                zip(quotes.loc[mask, "sport"], quotes.loc[mask, "event_id"])
            )

    if affected_events and len(quotes):
        mask = [
            (sp, eid) in affected_events
            for sp, eid in zip(quotes["sport"], quotes["event_id"])
        ]
        quotes_sub = quotes.loc[mask].copy()
    else:
        quotes_sub = quotes.iloc[0:0].copy()

    banked_keys, banked_rows = restore_bank(store)
    rows, new_rows, chunk_key, finalized = [], [], None, []
    funnel, n_cand_primary, n_suppressed = {}, 0, 0
    if affected_events and len(quotes_sub):
        (_, rows, new_rows, chunk_key, funnel,
         n_cand_primary, n_suppressed) = _score_and_bank(
            store, quotes_sub, dists, mpg, injuries, banked_keys, banked_rows,
            run_id, now_utc, dry_run=False,
        )

    all_rows = banked_rows + new_rows
    if len(quotes):
        finalize_days = ((et_today - 2 * day).isoformat(), (et_today - day).isoformat())
        need_finalize = [
            fd for fd in finalize_days if _needs_finalize(store, all_rows, fd, now_utc)
        ]
        if need_finalize:
            eng_full = S1.Engine(quotes.copy(), dists, {}, mpg, {}, injuries)
            for fd in need_finalize:
                res = finalize_day(store, eng_full, all_rows, fd, run_id,
                                   now_utc, dry_run=False)
                if res:
                    finalized.append(res)

    for feed, qday, files_sorted, by_file in ctx["pending_qcaches"]:
        _write_qcache(store, feed, qday, files_sorted, by_file)

    summary = {
        "mode": "incremental",
        "run_id": run_id, "ruling": RULING, "variant": VARIANT, "delta": DELTA,
        "started_at": now_utc.isoformat(), "et_today": et_today.isoformat(),
        "frame_days": frame_days, "mirror": counts, "mpg_source": mpg_source,
        "dist_meta": dist_meta,
        "quote_rows": int(len(quotes)),
        "quote_rows_scored": int(len(quotes_sub)),
        "events_scored": int(len(affected_events)),
        "new_snapshot_files": int(ctx["n_new_files"]),
        "removed_snapshot_files": int(ctx["n_removed_files"]),
        "snapshots": {
            sport: sum(len(ctx["new_snapshot_files"][feed][d]) for d in frame_days)
            for sport, feed in FEEDS.items()
        },
        "candidates_primary_delta": n_cand_primary,
        "funnel_primary_delta": funnel,
        "armed_v2": int(len(rows)),
        "g6_vetoed": int(sum(1 for r in rows if r["disposition"] == "g6_vetoed")),
        "suppressed_same_episode": n_suppressed,
        "banked_new": int(len(new_rows)),
        "banked_new_triggers": int(sum(1 for r in new_rows
                                       if r["disposition"] == "trigger")),
        "banked_new_g6_vetoed": int(sum(1 for r in new_rows
                                        if r["disposition"] == "g6_vetoed")),
        "chunk": chunk_key, "finalized": finalized,
        "bank_total_rows": int(len(banked_rows) + len(new_rows)),
        "dry_run": False,
        "elapsed_sec": round(time.time() - t_start, 1),
    }
    store.write_new(f"{PREFIX}/runs/{run_id}.json",
                    json.dumps(summary, indent=1, default=_json_default).encode())
    _write_incr_state(
        store, run_id, et_today, frame_days, ctx["new_snapshot_files"],
        ctx["new_qcache_keys"], injury_files_written, ctx["archive_sha_now"], mpg_fp,
    )
    return summary


def _run_full(store, run_id: str, now_utc: datetime, et_today,
              frame_days: list[str], archive_days: list[str],
              injury_days: list[str], t_start: float, dry_run: bool) -> dict:
    """Existing full-reprocess path; populates qcache and incr state when not dry-run."""
    day = timedelta(days=1)
    with tempfile.TemporaryDirectory() as td:
        counts = build_mirror(store, td, frame_days, archive_days, injury_days)
        mpg, mpg_source = load_or_build_mpg(store, td, now_utc,
                                            allow_cache_write=not dry_run)
        dists, dist_meta = S1.build_distributions(td)
        quotes, inv = S1.build_quotes(td)
        injuries = S1.InjuryBook(td)

        banked_keys, banked_rows = restore_bank(store)
        rows, new_rows, chunk_key, finalized = [], [], None, []
        funnel, n_cand_primary, n_suppressed = {}, 0, 0
        if len(quotes):
            (eng, rows, new_rows, chunk_key, funnel,
             n_cand_primary, n_suppressed) = _score_and_bank(
                store, quotes, dists, mpg, injuries, banked_keys, banked_rows,
                run_id, now_utc, dry_run,
            )
            # Finalize only on a healthy frame: an empty-feed firing must not
            # stamp a day finalized with no closes behind it.
            all_rows = banked_rows + new_rows
            for fd in ((et_today - 2 * day).isoformat(), (et_today - day).isoformat()):
                res = finalize_day(store, eng, all_rows, fd, run_id, now_utc, dry_run)
                if res:
                    finalized.append(res)

        if not dry_run:
            _populate_state_from_mirror(
                store, td, run_id, et_today, frame_days, archive_days,
                injury_days, mpg,
            )

        summary = {
            "mode": "full",
            "run_id": run_id, "ruling": RULING, "variant": VARIANT, "delta": DELTA,
            "started_at": now_utc.isoformat(), "et_today": et_today.isoformat(),
            "frame_days": frame_days, "mirror": counts, "mpg_source": mpg_source,
            "dist_meta": dist_meta,
            "quote_rows": int(len(quotes)), "snapshots": inv["snapshots"],
            "candidates_primary_delta": n_cand_primary,
            "funnel_primary_delta": funnel,
            "armed_v2": int(len(rows)),
            "g6_vetoed": int(sum(1 for r in rows if r["disposition"] == "g6_vetoed")),
            "suppressed_same_episode": n_suppressed,
            "banked_new": int(len(new_rows)),
            "banked_new_triggers": int(sum(1 for r in new_rows
                                           if r["disposition"] == "trigger")),
            "banked_new_g6_vetoed": int(sum(1 for r in new_rows
                                            if r["disposition"] == "g6_vetoed")),
            "chunk": chunk_key, "finalized": finalized,
            "bank_total_rows": int(len(banked_rows) + len(new_rows)),
            "dry_run": dry_run,
            "elapsed_sec": round(time.time() - t_start, 1),
        }
        if not dry_run:
            store.write_new(f"{PREFIX}/runs/{run_id}.json",
                            json.dumps(summary, indent=1, default=_json_default).encode())
        return summary


# --------------------------------------------------------------------------- one firing
def run(store, now_utc: datetime, dry_run: bool = False) -> dict:
    t_start = time.time()
    run_id = now_utc.strftime("%Y%m%dT%H%M%SZ")
    et_today = now_utc.astimezone(_ET).date()
    day = timedelta(days=1)
    frame_days = [(et_today - 5 * day + i * day).isoformat() for i in range(6)]
    # Archives span the whole snapshot frame (plus 2 days forward): the
    # engine's distribution day-fallback (ct -> et -> utc) will match a quote
    # to the NEXT game's distribution if the true one is absent, so every
    # game whose snapshots are in frame must have its archive in the set.
    archive_days = [(et_today - 5 * day + i * day).isoformat() for i in range(8)]
    # Injury folders span the frame's game days plus one: the injury book is
    # keyed by GAME date, so a game in frame whose folder slid out would
    # silently lose its G2 veto (verified in testing: 4 phantom triggers).
    injury_days = [(et_today - 5 * day + i * day).isoformat() for i in range(7)]

    if not dry_run:
        incr_ctx = _try_prepare_incremental(
            store, et_today, frame_days, archive_days, injury_days
        )
        if incr_ctx is not None:
            return _run_incremental(
                store, incr_ctx, run_id, now_utc, et_today, frame_days,
                archive_days, t_start,
            )

    return _run_full(
        store, run_id, now_utc, et_today, frame_days, archive_days,
        injury_days, t_start, dry_run,
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="gcs", help="gcs | gcloud | dir:PATH")
    ap.add_argument("--bucket", default=None)
    ap.add_argument("--now", default=None, help="ISO8601 override (testing)")
    ap.add_argument("--dry-run", action="store_true",
                    help="compute + print the summary; bank nothing")
    args = ap.parse_args(argv)
    if not args.dry_run and os.environ.get(ARM_ENV) != "1":
        print(f"res11_shadow: not armed ({ARM_ENV} != 1); exiting without banking")
        return 3
    store = make_store(args.store, args.bucket)
    now = (datetime.fromisoformat(args.now.replace("Z", "+00:00"))
           if args.now else datetime.now(timezone.utc))
    summary = run(store, now, dry_run=args.dry_run)
    print(json.dumps(summary, indent=1, default=_json_default))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
