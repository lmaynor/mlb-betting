"""
ev.res11_shadow_incr -- Incremental scoring state & path for ev.res11_shadow.

Carries the 6-day Stage 1 derived quote frame, consensus/modal/goalie sidecars,
first-seen G6/G3 state, injury book, armed candidates, and banked trigger state
forward across 30-minute firings under RES11/shadow/state/incr/.

All persisted objects are create-only (store.write_new) and versioned.
Scoring logic (Engine.evaluate, Engine.build_triggers, guards, trigger_rows,
_bank_and_finalize) is never altered or duplicated; full-path rebuild remains
the seeder and fallback whenever invariants fail (frame slide, archive change,
out-of-order/missing snapshot, out-of-order injury report).

ARCHIVE REPUBLICATION (OPS-67 B4 redesign). The board republishes the current
and forward-day EVSweep archives on a ~30-minute cycle, so a bare fingerprint
change is the normal case, not an invariant break. When the fingerprint map
differs, validate_and_plan classifies the change at the content level before
deciding: it rebuilds the distributions from the republished archives and
compares, for every quote row already scored into the shards, the distribution
record that row resolves to under the old and new distribution sets.
  - No scored row's resolution changes: the republication is ingested; the
    firing proceeds on the new distributions (they are what the full path
    would use, and every carried row derives identically under them).
  - Some scored rows' resolutions change in a way the derivation can
    absorb -- the record persists with changed values, a record appears
    where the row had none, or a record drops out of the rebuilt set
    while the board still publishes the underlying projection (same
    player/stat/commence): those rows' snapshots are re-derived from
    their raw payloads under the new distributions and their armed
    candidates are dropped and re-evaluated, which is exact because
    Engine.evaluate is a function of the row's own derived columns plus
    distribution-independent frame context. (The drop-out case is the
    pipeline's own build filters acting on a republished row -- a moved
    line can push the recovered dispersion across the plausibility
    floor; the full path drops the record too, and re-derivation
    reproduces that exactly.)
  - Anything else -- a scored row's projection removed from the archives
    outright, an archive day vanishes, an archive is malformed, the
    cached distributions cannot be loaded, a shard cannot be read -- is
    doubt, and doubt falls back to the full reprocess exactly as before.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import math
import os
import sys
import tempfile
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats as _st

from ev import res11_pop as R
from ev import res11_shadow as SH
import run_res11_stage1 as S1

PREFIX = "RES11/shadow/state/incr"
STATE_VERSION = 1
_ET = ZoneInfo("America/New_York")
_FEED_ORDER = (("nba", "basketball_nba"), ("nhl", "icehockey_nhl"))
_FEED_TO_SPORT = {"basketball_nba": "nba", "icehockey_nhl": "nhl", "nba": "nba", "nhl": "nhl"}

_QUOTE_COLS = [
    "sport", "ts", "event_id", "commence", "et_day", "ct_day", "utc_day",
    "home", "away", "book", "stat", "player", "player_norm", "line",
    "over_am", "under_am", "age_sec", "alt", "q_over", "q_under", "hold",
    "fair_over", "mu", "disp", "family", "team_full", "p_dist_over",
    "delta_over", "delta_under", "mins_to_start", "n_peers", "n_sharp",
    "peer_med_over", "peer_mad",
]
_CONS_COLS = ["sport", "ts", "event_id", "player_norm", "stat", "line", "book", "fair_over"]
_MODAL_COLS = ["sport", "ts", "event_id", "player_norm", "stat", "modal_line"]
_GOALIE_COLS = ["ts", "event_id", "team_full", "starter"]
_CAND_COLS = [
    "sport", "ts", "event_id", "commence", "et_day", "ct_day", "utc_day",
    "home", "away", "book", "stat", "player", "player_norm", "team_full",
    "line", "side", "delta", "p_dist", "q_book", "am", "age_sec", "hold",
    "alt", "mins_to_start", "n_peers", "n_sharp_peers", "peer_med_side",
    "peer_mad", "stage_reached", "armed", "g4_evaluable",
]


# --------------------------------------------------------------------------- serialization helpers
def _df_to_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame as Parquet (pyarrow is a pinned repo dependency)."""
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    return buf.getvalue()


def _bytes_to_df(data: bytes) -> pd.DataFrame:
    return pd.read_parquet(io.BytesIO(data))


def _sidecar_key(shard_key: str, kind: str) -> str:
    base = shard_key[:-8] if shard_key.endswith(".parquet") else shard_key
    return f"{base}.{kind}.parquet"


def _dist_fp_hash(dist_fp: dict) -> str:
    canon = json.dumps(dist_fp, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(canon.encode()).hexdigest()


def _fnames_sha8(fnames: list[str]) -> str:
    joined = "\n".join(sorted(fnames))
    return hashlib.sha1(joined.encode()).hexdigest()[:8]


def _empty_df(
    cols: list[str],
    float_cols: tuple[str, ...] = (),
    int_cols: tuple[str, ...] = (),
    bool_cols: tuple[str, ...] = (),
    ts_cols: tuple[str, ...] = ("ts",),
) -> pd.DataFrame:
    df = pd.DataFrame(columns=cols)
    for c in ts_cols:
        df[c] = pd.to_datetime(df[c], utc=True)
    for c in float_cols:
        df[c] = df[c].astype("float64")
    for c in int_cols:
        df[c] = df[c].astype("int64")
    for c in bool_cols:
        df[c] = df[c].astype("bool")
    return df


def _empty_quote_df() -> pd.DataFrame:
    return _empty_df(
        _QUOTE_COLS,
        float_cols=(
            "line", "over_am", "under_am", "age_sec", "q_over", "q_under",
            "hold", "fair_over", "mu", "disp", "p_dist_over", "delta_over",
            "delta_under", "mins_to_start", "peer_med_over", "peer_mad",
        ),
        int_cols=("n_peers", "n_sharp"),
        bool_cols=("alt",),
        ts_cols=("ts", "commence"),
    )


def _empty_cons_df() -> pd.DataFrame:
    return _empty_df(_CONS_COLS, float_cols=("line", "fair_over"))


def _empty_modal_df() -> pd.DataFrame:
    return _empty_df(_MODAL_COLS, float_cols=("modal_line",))


def _empty_goalie_df() -> pd.DataFrame:
    return _empty_df(_GOALIE_COLS)


def _empty_cand_df() -> pd.DataFrame:
    return _empty_df(_CAND_COLS, bool_cols=("armed",), ts_cols=("ts", "commence"))


def _sidecar_df(rows, cols: list[str], empty_fn) -> pd.DataFrame:
    if not rows:
        return empty_fn()
    df = pd.DataFrame(rows, columns=cols)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df


def _merge_sidecar(existing_df: pd.DataFrame, new_rows, cols: list[str]) -> pd.DataFrame:
    if not new_rows:
        return existing_df
    new_df = _sidecar_df(new_rows, cols, lambda: existing_df)
    parts = [p for p in (existing_df, new_df) if len(p)]
    return pd.concat(parts, ignore_index=True)


def _build_dist_dict(dists: pd.DataFrame) -> dict:
    """Replicate Engine.__init__'s distribution lookup dictionary."""
    dist: dict = {}
    if dists is None or len(dists) == 0:
        return dist
    for rec in dists.itertuples(index=False):
        key0 = (rec.sport, rec.player_norm, rec.stat)
        for d in (rec.ct_day, rec.et_day, rec.utc_day):
            dist.setdefault(key0 + (d,), rec)
    return dist


def _dist_get(dist: dict, row):
    """Replicate Engine._dist_for(row); supports both Engine-keyed dicts and
    (sport, player_norm, stat) flat dicts, with namedtuple or dict values."""
    for d in (row.ct_day, row.et_day, row.utc_day):
        rec = dist.get((row.sport, row.player_norm, row.stat, d))
        if rec is None:
            continue
        tf = rec["team_full"] if isinstance(rec, dict) else rec.team_full
        if tf and tf not in (row.home, row.away):
            continue
        return rec
    rec = dist.get((row.sport, row.player_norm, row.stat))
    if rec is not None:
        tf = rec["team_full"] if isinstance(rec, dict) else rec.team_full
        if tf and tf not in (row.home, row.away):
            return None
        return rec
    return None


def _parse_injury_ts(val) -> datetime:
    """Parse injury report timestamp: ISO8601 (InjuryBook format) or
    '%m/%d/%Y %I:%M %p' ET wall-clock string -> UTC datetime."""
    s = str(val).strip()
    try:
        return R.utc(s)
    except ValueError:
        return datetime.strptime(s, "%m/%d/%Y %I:%M %p").replace(tzinfo=_ET).astimezone(timezone.utc)


def _archive_days_for(frame_days: list[str]) -> list[str]:
    start = date.fromisoformat(frame_days[0])
    return [(start + timedelta(days=i)).isoformat() for i in range(8)]


def _injury_days_for(frame_days: list[str]) -> list[str]:
    start = date.fromisoformat(frame_days[0])
    return [(start + timedelta(days=i)).isoformat() for i in range(7)]


# --------------------------------------------------------------------------- 1. snap_ts_of
def snap_ts_of(feed: str, day: str, fname: str) -> datetime | None:
    """Replicate res11_pop.snap_ts semantics (folder day = America/New_York date;
    HHMM from props_HHMM.json -> UTC datetime)."""
    if feed not in _FEED_TO_SPORT:
        return None
    try:
        return R.snap_ts(day, fname)
    except (ValueError, TypeError):
        return None


# --------------------------------------------------------------------------- 2. derive_snapshot
def derive_snapshot(sport: str, payload, dist: dict,
                    ts: datetime | None = None) -> tuple[pd.DataFrame, list[dict], list[dict], list[dict]]:
    """Parse one raw snapshot payload with res11_pop.parse_snapshot and compute
    all derived quote columns + peer-consensus, modal-line, and goalie sidecars
    matching scripts/run_res11_stage1.Engine._prep line for line."""
    sport = _FEED_TO_SPORT.get(sport, sport)
    if ts is None:
        if isinstance(payload, dict) and "ts" in payload:
            ts = R.utc(payload["ts"])
            payload = payload.get("events", payload.get("payload", []))
        else:
            raise ValueError("ts is required when payload is a raw event list")
    snap = R.parse_snapshot(payload, ts, sport)
    if not snap.quotes:
        return _empty_quote_df(), [], [], []

    raw_rows = []
    for q in snap.quotes:
        raw_rows.append({
            "sport": sport, "ts": ts, "event_id": q.event_id,
            "commence": q.commence, "et_day": S1.et_day(q.commence),
            "ct_day": S1.ct_day(q.commence), "utc_day": q.commence.date().isoformat(),
            "home": q.home, "away": q.away,
            "book": q.book, "stat": q.stat, "player": q.player,
            "player_norm": q.player_norm, "line": q.line,
            "over_am": q.over_am, "under_am": q.under_am,
            "age_sec": q.age_sec, "alt": q.alt_ladder,
            "q_over": q.q_over, "q_under": q.q_under, "hold": q.hold,
            "fair_over": q.fair_over(),
        })
    q = pd.DataFrame(raw_rows)
    q["ts"] = pd.to_datetime(q["ts"], utc=True)
    q["commence"] = pd.to_datetime(q["commence"], utc=True)
    q["age_sec"] = pd.to_numeric(q["age_sec"], errors="coerce").astype("float64")
    q["alt"] = q["alt"].astype("bool")

    recs = [_dist_get(dist, r) for r in q.itertuples(index=False)]
    q["mu"] = [float(r["mu"] if isinstance(r, dict) else r.mu) if r is not None else math.nan for r in recs]
    q["disp"] = [float(r["disp"] if isinstance(r, dict) else r.disp) if r is not None else math.nan for r in recs]
    q["family"] = [(r["family"] if isinstance(r, dict) else r.family) if r is not None else None for r in recs]
    q["team_full"] = [(r["team_full"] if isinstance(r, dict) else r.team_full) if r is not None else "" for r in recs]

    p_over = np.full(len(q), np.nan)
    mu_v, disp_v, line_v = q["mu"].to_numpy(), q["disp"].to_numpy(), q["line"].to_numpy()
    nbmask = (q["family"] == "negbin").to_numpy()
    if nbmask.any():
        r_ = 1.0 / disp_v[nbmask]
        p_over[nbmask] = _st.nbinom.sf(np.floor(line_v[nbmask]), r_, r_ / (r_ + mu_v[nbmask]))
    nmask = (q["family"] == "normal").to_numpy()
    if nmask.any():
        p_over[nmask] = _st.norm.sf((line_v[nmask] - mu_v[nmask]) / disp_v[nmask])
    q["p_dist_over"] = p_over
    q["delta_over"] = q["p_dist_over"] - q["q_over"]
    q["delta_under"] = (1.0 - q["p_dist_over"]) - q["q_under"]
    intline = (q["line"] % 1 == 0).to_numpy()
    nb = nbmask & intline & ~np.isnan(mu_v)
    if nb.any():
        r_ = 1.0 / disp_v[nb]
        push = _st.nbinom.pmf(line_v[nb], r_, r_ / (r_ + mu_v[nb]))
        q.loc[nb, "delta_under"] = q.loc[nb, "delta_under"].to_numpy() - push
    q["mins_to_start"] = (q["commence"] - q["ts"]).dt.total_seconds() / 60.0

    n_peers = np.zeros(len(q), dtype=int)
    n_sharp = np.zeros(len(q), dtype=int)
    peer_med = np.full(len(q), np.nan)
    peer_mad = np.full(len(q), np.nan)
    cons_rows: list[dict] = []
    grp = q.groupby(["sport", "ts", "event_id", "player_norm", "stat", "line"], sort=False)
    books_v = q["book"].to_numpy()
    fair_v = q["fair_over"].to_numpy()
    age_v = q["age_sec"].to_numpy()
    for key, idx in grp.indices.items():
        fairs_d = {}
        for i in idx:
            fairs_d[books_v[i]] = fair_v[i]
        for book, fo in fairs_d.items():
            cons_rows.append({
                "sport": key[0], "ts": key[1], "event_id": key[2],
                "player_norm": key[3], "stat": key[4], "line": float(key[5]),
                "book": book, "fair_over": float(fo),
            })
        for i in idx:
            peers = [(books_v[j], fair_v[j]) for j in idx
                     if books_v[j] != books_v[i]
                     and not (age_v[j] is not None and age_v[j] == age_v[j]
                              and age_v[j] > R.PEER_AGE_MAX_MIN * 60.0)]
            if not peers:
                continue
            fs = sorted(f for _, f in peers)
            med = float(np.median(fs))
            n_peers[i] = len(fs)
            n_sharp[i] = sum(1 for b, _ in peers if b in R.SHARP_BOOKS)
            peer_med[i] = med
            peer_mad[i] = float(np.median([abs(x - med) for x in fs]))
    q["n_peers"], q["n_sharp"] = n_peers, n_sharp
    q["peer_med_over"], q["peer_mad"] = peer_med, peer_mad

    modal_rows: list[dict] = []
    for (sp, ts_k, eid, pn, stat), sub in q.groupby(
            ["sport", "ts", "event_id", "player_norm", "stat"], sort=False):
        counts = sub.groupby("line")["book"].nunique()
        ml = max(counts.items(), key=lambda kv: (kv[1], -abs(kv[0])))[0]
        modal_rows.append({
            "sport": sp, "ts": ts_k, "event_id": eid,
            "player_norm": pn, "stat": stat, "modal_line": float(ml),
        })

    goalie_rows: list[dict] = []
    nhl_sv = q[(q["sport"] == "nhl") & (q["stat"] == "saves")]
    for (ts_k, eid, team), sub in nhl_sv.groupby(["ts", "event_id", "team_full"], sort=False):
        if not team:
            continue
        counts = sub.groupby("player_norm")["book"].nunique()
        top = counts.max()
        leaders = counts[counts == top].index.tolist()
        starter = leaders[0] if len(leaders) == 1 else None
        goalie_rows.append({
            "ts": ts_k, "event_id": eid, "team_full": team, "starter": starter,
        })

    return q[_QUOTE_COLS], cons_rows, modal_rows, goalie_rows


# --------------------------------------------------------------------------- 3. ingest_snapshot_into_state
def ingest_snapshot_into_state(store, state: dict, sport_or_feed: str, day: str,
                               fname: str, dist: dict,
                               dists_frame: pd.DataFrame | None = None,
                               shard_accum: dict | None = None) -> pd.DataFrame:
    """Read, derive, and accumulate one snapshot into state & shard accumulators.
    Caller must invoke in global build_quotes order (nba -> nhl, days asc, fnames asc)."""
    sport = _FEED_TO_SPORT[sport_or_feed]
    feed = SH.FEEDS[sport]
    if not dist and dists_frame is not None and len(dists_frame):
        dist = _build_dist_dict(dists_frame)
    ts = snap_ts_of(feed, day, fname)
    if ts is None:
        return _empty_quote_df()

    raw_bytes = store.read(f"OddsAccum/{feed}/raw/{day}/{fname}")
    try:
        payload = json.loads(raw_bytes)
    except Exception:
        return _empty_quote_df()

    rows_df, cons_rows, modal_rows, goalie_rows = derive_snapshot(sport, payload, dist, ts=ts)
    accum = shard_accum if shard_accum is not None else state.setdefault("_accum", {})
    s_acc = accum.setdefault((feed, day), {"quotes": [], "cons": [], "modal": [], "goalie": []})
    if len(rows_df):
        s_acc["quotes"].append(rows_df)
    if cons_rows:
        s_acc["cons"].extend(cons_rows)
    if modal_rows:
        s_acc["modal"].extend(modal_rows)
    if goalie_rows:
        s_acc["goalie"].extend(goalie_rows)

    firsts = state.setdefault("firsts", {"prop_first_ts": {}, "book_first_lu": {}, "goalie_first": {}})
    prop_first = firsts["prop_first_ts"]
    book_first = firsts["book_first_lu"]
    goalie_first = firsts["goalie_first"]
    ts_pd = pd.Timestamp(ts)
    ts_iso = ts_pd.isoformat()

    if len(rows_df):
        for eid, pn, stat in rows_df[["event_id", "player_norm", "stat"]].drop_duplicates().itertuples(index=False):
            k_str = f"{sport}|{eid}|{pn}|{stat}"
            if k_str not in prop_first or ts_pd < pd.Timestamp(prop_first[k_str]):
                prop_first[k_str] = ts_iso

        with_age = rows_df[rows_df["age_sec"].notna()]
        if len(with_age):
            for (eid, pn, stat, book), sub in with_age.groupby(
                    ["event_id", "player_norm", "stat", "book"], sort=False):
                k_str = f"{sport}|{eid}|{pn}|{stat}|{book}"
                if k_str not in book_first:
                    first = sub.sort_values("ts", kind="mergesort").iloc[0]
                    lu = first["ts"] - pd.to_timedelta(first["age_sec"], unit="s")
                    book_first[k_str] = lu.isoformat()

    for gr in goalie_rows:
        if gr["starter"] is not None:
            k_str = f"{gr['event_id']}|{gr['team_full']}"
            if k_str not in goalie_first:
                goalie_first[k_str] = gr["starter"]

    snap_counts = state.setdefault("snap_counts", {"nba": 0, "nhl": 0})
    snap_counts[sport] = int(snap_counts.get(sport, 0)) + 1

    wm = state.get("watermark")
    if wm is None or ts_pd > pd.Timestamp(wm):
        state["watermark"] = ts_iso

    return rows_df


# --------------------------------------------------------------------------- 4. load_state
def load_state(store) -> dict | None:
    """Load the latest versioned state JSON (max run_id in key) under PREFIX.
    Returns None when absent or unreadable."""
    try:
        keys = [k for k in store.list(f"{PREFIX}/state_")
                if k.startswith(f"{PREFIX}/state_") and k.endswith(".json.gz")
                and "/" not in k[len(PREFIX) + 1:]]
        if not keys:
            return None
        latest_key = max(keys)
        state = json.loads(gzip.decompress(store.read(latest_key)).decode())
        if not isinstance(state, dict):
            return None
        state["_state_key"] = latest_key
        return state
    except Exception:
        return None


# --------------------------------------------------------------------------- 4b. republication classification
from collections import namedtuple as _namedtuple

_ResRow = _namedtuple("_ResRow", ["sport", "player_norm", "stat", "ct_day",
                                  "et_day", "utc_day", "home", "away"])
_RES_COLS = ["sport", "ts", "player_norm", "stat", "ct_day", "et_day",
             "utc_day", "home", "away"]


def _resolved_value(dist: dict, row) -> tuple | None:
    """The distribution values a quote row derives from, or None."""
    rec = _dist_get(dist, row)
    if rec is None:
        return None
    if isinstance(rec, dict):
        return (rec["mu"], rec["disp"], rec["family"], rec["team_full"])
    return (rec.mu, rec.disp, rec.family, rec.team_full)


def _num_eq(a, b) -> bool:
    if a is None or b is None:
        return a is b
    a_nan = isinstance(a, float) and math.isnan(a)
    b_nan = isinstance(b, float) and math.isnan(b)
    if a_nan or b_nan:
        return a_nan and b_nan
    return a == b


def _values_equal(a: tuple | None, b: tuple | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return (_num_eq(a[0], b[0]) and _num_eq(a[1], b[1])
            and a[2] == b[2] and a[3] == b[3])


def _resolved_record(dist: dict, row):
    """The distribution record a scored row resolves to, or None."""
    return _dist_get(dist, row)


def _record_values(rec) -> tuple | None:
    if rec is None:
        return None
    if isinstance(rec, dict):
        return (rec["mu"], rec["disp"], rec["family"], rec["team_full"])
    return (rec.mu, rec.disp, rec.family, rec.team_full)


def _record_field(rec, name):
    if rec is None:
        return None
    if isinstance(rec, dict):
        return rec.get(name)
    return getattr(rec, name, None)


def _raw_archive_identities(archive_bytes: dict, sport: str) -> set:
    """(player_norm, stat, commence) for every projection row the board
    currently publishes for a sport, across all archive days in force.
    Distinguishes a build-filter drop (the row is still published; the
    pipeline's own filters stopped turning it into a distribution) from
    a true removal (the projection itself is gone from the archives)."""
    out: set = set()
    for _day, data in (archive_bytes.get(sport) or {}).items():
        try:
            arch = json.loads(data)
        except Exception:
            continue
        rows_obj = arch.get("rows") if isinstance(arch, dict) else None
        if not isinstance(rows_obj, dict):
            continue
        for r in rows_obj.values():
            if not isinstance(r, dict):
                continue
            pn = r.get("player_norm") or S1.norm_name(r.get("player") or "")
            if pn and r.get("stat") and r.get("commence"):
                try:
                    comm = pd.Timestamp(R.utc(r["commence"]))
                except Exception:
                    continue
                out.add((pn, r["stat"], comm))
    return out


def _dist_record_map(dists: pd.DataFrame) -> dict:
    """(sport, player_norm, stat, ct_day, et_day, utc_day) -> values, for the
    republication report's changed-record counts."""
    out: dict = {}
    if dists is None or not len(dists):
        return out
    for rec in dists.itertuples(index=False):
        out[(rec.sport, rec.player_norm, rec.stat, rec.ct_day, rec.et_day,
             rec.utc_day)] = (rec.mu, rec.disp, rec.family, rec.team_full)
    return out


def _classify_republish(store, state: dict, frame_days: list[str],
                          archive_bytes: dict, new_fp: dict, old_fp: dict):
    """Classify an archive fingerprint change at the content level.

    Returns ("fallback", "archive_changed") on any doubt, else a dict:
    {"mode": "ingest"|"rederive", "dists", "dist_meta", "changed_days",
     "records_added", "records_removed", "records_changed", "rows_checked",
     "affected_snapshots": [(sport, feed, day, fname), ...]}.
    Read-only against the store; the caller persists the new distributions.
    """
    # An archive day that was fingerprinted into state and is now gone is a
    # history removal, never an ingestible republication.
    for sport, _feed in _FEED_ORDER:
        for day in (old_fp.get(sport) or {}):
            if day not in (new_fp.get(sport) or {}):
                return ("fallback", "archive_changed")

    # The state's cached distributions are the "old" side of the comparison;
    # if they cannot be loaded there is nothing safe to compare against.
    dists_key = state.get("dists_key")
    if not dists_key:
        return ("fallback", "archive_changed")
    try:
        old_dists = _bytes_to_df(store.read(dists_key))
    except Exception:
        return ("fallback", "archive_changed")

    # Structural check on the changed archives themselves, then rebuild the
    # distributions from the republished bytes exactly as the full path does.
    changed_days: list[str] = []
    for sport, _feed in _FEED_ORDER:
        old_days = old_fp.get(sport) or {}
        for day, sha in sorted((new_fp.get(sport) or {}).items()):
            if old_days.get(day) != sha:
                changed_days.append(f"{sport}:{day}")
                try:
                    arch = json.loads(archive_bytes[sport][day])
                except Exception:
                    return ("fallback", "archive_changed")
                if not isinstance(arch, dict):
                    return ("fallback", "archive_changed")
                rows_obj = arch.get("rows")
                if rows_obj is not None and not isinstance(rows_obj, dict):
                    return ("fallback", "archive_changed")
    try:
        with tempfile.TemporaryDirectory() as td:
            for sport, _feed in _FEED_ORDER:
                os.makedirs(os.path.join(td, "evs", sport), exist_ok=True)
                for day, data in (archive_bytes.get(sport) or {}).items():
                    SH._write_local(td, f"evs/{sport}/{day}.json", data)
            new_dists, dist_meta = S1.build_distributions(td)
    except Exception:
        return ("fallback", "archive_changed")

    old_map = _dist_record_map(old_dists)
    new_map = _dist_record_map(new_dists)
    records_added = sum(1 for k in new_map if k not in old_map)
    records_removed = sum(1 for k in old_map if k not in new_map)
    records_changed = sum(1 for k in old_map
                          if k in new_map and not _values_equal(old_map[k], new_map[k]))

    old_dict = _build_dist_dict(old_dists)
    new_dict = _build_dist_dict(new_dists)

    # Compare, per scored shard row, the record it resolves to old vs new.
    # Any difference the derivation can absorb marks the row's snapshot for
    # re-derivation under the new distributions: changed values on a
    # persisting record, a record appearing where the row had none, and a
    # record dropping out of the rebuilt set while the board still
    # publishes the underlying projection (same player/stat/commence) --
    # that last class is the pipeline's own build filters acting on a
    # republished row (a moved line can push the recovered dispersion
    # across the plausibility floor), which re-derivation reproduces
    # exactly. A disappearance whose underlying projection is GONE from
    # the archives is a removal of scored history: fallback, no exceptions.
    shards_meta = state.get("shards") or {}
    affected: dict[tuple[str, str, str], tuple[str, str, str, str]] = {}
    raw_ids: dict[str, set] = {}
    rows_checked = 0
    for sport, feed in _FEED_ORDER:
        for d in frame_days:
            meta = shards_meta.get(f"{feed}|{d}") or {}
            skey = meta.get("key")
            if not skey:
                continue
            try:
                raw = store.read(skey)
                pruned = pd.read_parquet(io.BytesIO(raw), columns=_RES_COLS)
            except Exception:
                return ("fallback", "archive_changed")
            if not len(pruned):
                continue
            fname_by_ts: dict[pd.Timestamp, str] = {}
            for fn in (meta.get("fnames") or []):
                fts = snap_ts_of(feed, d, fn)
                if fts is not None:
                    fname_by_ts[pd.Timestamp(fts)] = fn
            uniq = pruned.drop_duplicates(
                subset=["ts", "sport", "player_norm", "stat", "ct_day",
                        "et_day", "utc_day", "home", "away"])
            for rec in uniq.itertuples(index=False):
                rows_checked += 1
                row = _ResRow(rec.sport, rec.player_norm, rec.stat, rec.ct_day,
                              rec.et_day, rec.utc_day, rec.home, rec.away)
                rec_old = _resolved_record(old_dict, row)
                rec_new = _resolved_record(new_dict, row)
                v_old = _record_values(rec_old)
                v_new = _record_values(rec_new)
                if _values_equal(v_old, v_new):
                    continue
                if v_old is not None and v_new is None:
                    if sport not in raw_ids:
                        raw_ids[sport] = _raw_archive_identities(
                            archive_bytes, sport)
                    try:
                        comm = pd.Timestamp(
                            _record_field(rec_old, "commence"))
                    except Exception:
                        comm = None
                    ident = (row.player_norm, row.stat, comm)
                    if comm is None or ident not in raw_ids[sport]:
                        return ("fallback", "archive_changed")
                ts_pd = pd.Timestamp(rec.ts)
                fname = fname_by_ts.get(ts_pd)
                if fname is None:
                    return ("fallback", "archive_changed")
                affected[(feed, d, fname)] = (sport, feed, d, fname)

    return {
        "mode": "rederive" if affected else "ingest",
        "dists": new_dists,
        "dist_meta": dist_meta,
        "changed_days": changed_days,
        "records_added": records_added,
        "records_removed": records_removed,
        "records_changed": records_changed,
        "rows_checked": rows_checked,
        "affected_snapshots": [affected[k] for k in sorted(affected)],
    }


# --------------------------------------------------------------------------- 5. validate_and_plan
def validate_and_plan(store, state: dict, frame_days: list[str], now_utc: datetime):
    """Validate cached incremental state against the current live bucket.
    Returns either ('fallback', reason) or a plan dict."""
    if state.get("version") != STATE_VERSION:
        return ("fallback", "bad_version")
    if state.get("frame_days") != frame_days:
        return ("fallback", "frame_slide")

    archive_days = _archive_days_for(frame_days)
    injury_days = _injury_days_for(frame_days)

    dist_fp: dict = {}
    archive_bytes: dict = {}
    mirror_counts: dict = {"read_errors": 0}
    for sport, _feed in _FEED_ORDER:
        arch_fp: dict = {}
        archive_bytes[sport] = {}
        n_arch = 0
        for day in archive_days:
            try:
                data = store.read(f"EVSweep/{sport}_props/archive/{day}.json")
            except Exception:
                continue
            arch_fp[day] = hashlib.sha1(data).hexdigest()
            archive_bytes[sport][day] = data
            n_arch += 1
        dist_fp[sport] = arch_fp
        mirror_counts[f"archives_{sport}"] = n_arch

    republish = None
    if dist_fp != state.get("dist_fp"):
        cls = _classify_republish(store, state, frame_days, archive_bytes,
                                  dist_fp, state.get("dist_fp") or {})
        if isinstance(cls, tuple):
            return cls
        republish = cls

    inj_state = state.get("injuries") or {}
    applied_max = inj_state.get("applied_max")
    applied_set = {tuple(x) for x in inj_state.get("applied_files", [])}
    has_applied_files = "applied_files" in inj_state
    injury_new_files: list[tuple[str, str]] = []
    n_inj = 0
    for day in injury_days:
        for key in store.list(f"NBA/injuries/official/{day}/"):
            fname = key.rsplit("/", 1)[-1]
            if not (fname.startswith("report_") and fname.endswith(".csv")):
                continue
            n_inj += 1
            pair = (day, fname)
            if has_applied_files:
                already = pair in applied_set
            elif applied_max is not None:
                already = [day, fname] <= list(applied_max)
            else:
                already = False
            if not already:
                if applied_max is not None and [day, fname] <= list(applied_max):
                    return ("fallback", "injury_out_of_order")
                injury_new_files.append(pair)
    injury_new_files.sort()
    mirror_counts["injury_reports"] = n_inj

    wm_raw = state.get("watermark")
    watermark_ts = pd.Timestamp(wm_raw) if wm_raw else None
    shards_meta = state.get("shards") or {}
    new_snapshots: list[tuple[str, str, str, str]] = []
    unparseable: dict[str, list[str]] = {}

    for sport, feed in _FEED_ORDER:
        n_snaps = 0
        for day in frame_days:
            sk = f"{feed}|{day}"
            known_fnames = list((shards_meta.get(sk) or {}).get("fnames") or [])
            known_set = set(known_fnames)
            present_fnames = []
            for key in store.list(f"OddsAccum/{feed}/raw/{day}/"):
                fname = key.rsplit("/", 1)[-1]
                if fname.startswith("props_") and fname.endswith(".json"):
                    present_fnames.append(fname)
            present_set = set(present_fnames)
            if not known_set.issubset(present_set):
                return ("fallback", "snapshot_missing")
            n_snaps += len(present_fnames)
            for fname in sorted(present_fnames):
                if fname in known_set:
                    continue
                ts = snap_ts_of(feed, day, fname)
                if ts is None:
                    unparseable.setdefault(sk, []).append(fname)
                    continue
                if ts > now_utc:
                    continue
                if watermark_ts is not None and pd.Timestamp(ts) <= watermark_ts:
                    return ("fallback", "snapshot_out_of_order")
                new_snapshots.append((sport, feed, day, fname))
        mirror_counts[f"snapshots_{sport}"] = n_snaps

    return {
        "new_snapshots": new_snapshots,
        "unparseable": unparseable,
        "injury_new_files": injury_new_files,
        "dist_fp": dist_fp,
        "dist_fp_hash": _dist_fp_hash(dist_fp),
        "mirror_counts": mirror_counts,
        "republish": republish,
    }


# --------------------------------------------------------------------------- 6. build_engine
def _restore_injury_book(inj_state: dict) -> S1.InjuryBook:
    inj = object.__new__(S1.InjuryBook)
    inj.series = defaultdict(list)
    inj.game_players = defaultdict(set)
    inj.player_team = {}

    for key_str, entries in (inj_state.get("series") or {}).items():
        gdate, pn = key_str.split("|", 1)
        lst = [(pd.Timestamp(ts_iso), str(status)) for ts_iso, status in entries]
        lst.sort(key=lambda x: x[0])
        inj.series[(gdate, pn)] = lst

    for gdate, players in (inj_state.get("game_players") or {}).items():
        inj.game_players[gdate] = set(players)

    for key_str, val in (inj_state.get("player_team") or {}).items():
        if "|" in key_str:
            gdate, pn = key_str.split("|", 1)
            inj.player_team[(gdate, pn)] = val
        elif isinstance(val, (list, tuple)) and len(val) == 2:
            team_code, gdate = val
            inj.player_team[(gdate, key_str)] = team_code

    inj._ts = {k: [t for t, _ in v] for k, v in inj.series.items()}
    return inj


def build_engine(q: pd.DataFrame, cons_df: pd.DataFrame | None,
                 modal_df: pd.DataFrame | None, goalie_df: pd.DataFrame | None,
                 state: dict, dists: pd.DataFrame, mpg: dict) -> S1.Engine:
    """Reconstruct an Engine instance from persisted quote/sidecar frames and
    state without running Engine._prep."""
    eng = object.__new__(S1.Engine)
    eng.q = q
    eng.outcomes = {}
    eng.mpg = mpg
    eng.starters = {}
    eng.dist = _build_dist_dict(dists)
    eng.team_map = S1.TEAM_NAME
    eng.injuries = _restore_injury_book(state.get("injuries") or {})
    eng._g2_rel_cache = {}
    eng.meta = defaultdict(int)
    eng.meta["quote_rows"] = len(q)
    eng.meta["quote_rows_with_dist"] = int(q["mu"].notna().sum()) if len(q) else 0

    cons_tmp: dict = defaultdict(lambda: defaultdict(dict))
    if cons_df is not None and len(cons_df):
        for sp, ts_k, eid, pn, stat, line, book, fair_over in zip(
            cons_df["sport"].tolist(),
            pd.to_datetime(cons_df["ts"], utc=True).tolist(),
            cons_df["event_id"].tolist(),
            cons_df["player_norm"].tolist(),
            cons_df["stat"].tolist(),
            cons_df["line"].tolist(),
            cons_df["book"].tolist(),
            cons_df["fair_over"].tolist(),
        ):
            cons_tmp[(sp, eid, pn, stat, float(line))][ts_k][book] = float(fair_over)
    eng.cons = defaultdict(list)
    for k, ts_map in cons_tmp.items():
        eng.cons[k] = sorted(ts_map.items(), key=lambda x: x[0])
    eng._cons_ts = {k: [t for t, _ in v] for k, v in eng.cons.items()}

    eng.modal = {}
    if modal_df is not None and len(modal_df):
        for sp, ts_k, eid, pn, stat, ml in zip(
            modal_df["sport"].tolist(),
            pd.to_datetime(modal_df["ts"], utc=True).tolist(),
            modal_df["event_id"].tolist(),
            modal_df["player_norm"].tolist(),
            modal_df["stat"].tolist(),
            modal_df["modal_line"].tolist(),
        ):
            eng.modal[(sp, ts_k, eid, pn, stat)] = float(ml)

    eng.goalie_cons = {}
    if goalie_df is not None and len(goalie_df):
        for ts_k, eid, team, starter in zip(
            pd.to_datetime(goalie_df["ts"], utc=True).tolist(),
            goalie_df["event_id"].tolist(),
            goalie_df["team_full"].tolist(),
            goalie_df["starter"].tolist(),
        ):
            st_val = None if (starter is None or (isinstance(starter, float) and math.isnan(starter))) else starter
            eng.goalie_cons[(ts_k, eid, team)] = st_val

    firsts = state.get("firsts") or {}
    eng.prop_first_ts = {}
    for k_str, ts_iso in (firsts.get("prop_first_ts") or {}).items():
        sp, eid, pn, stat = k_str.split("|", 3)
        eng.prop_first_ts[(sp, eid, pn, stat)] = pd.Timestamp(ts_iso)

    eng.book_first_lu = {}
    for k_str, ts_iso in (firsts.get("book_first_lu") or {}).items():
        sp, eid, pn, stat, book = k_str.split("|", 4)
        eng.book_first_lu[(sp, eid, pn, stat, book)] = pd.Timestamp(ts_iso)

    eng.goalie_first = {}
    for k_str, starter in (firsts.get("goalie_first") or {}).items():
        eid, team = k_str.split("|", 1)
        eng.goalie_first[(eid, team)] = starter

    return eng


# --------------------------------------------------------------------------- injury / dists helpers
def _merge_injury_files(store, inj_state: dict, injury_new_files: list[tuple[str, str]]) -> None:
    series = inj_state.setdefault("series", {})
    game_players = inj_state.setdefault("game_players", {})
    player_team = inj_state.setdefault("player_team", {})
    applied_files = inj_state.setdefault("applied_files", [])

    if not injury_new_files:
        return

    seen: set = set()
    for key_str, entries in series.items():
        gdate, pn = key_str.split("|", 1)
        for ts_iso, _status in entries:
            seen.add((gdate, pn, pd.Timestamp(ts_iso)))

    gp_sets: dict[str, set] = {gd: set(pns) for gd, pns in game_players.items()}
    applied_max = inj_state.get("applied_max")

    for day, fname in sorted(injury_new_files):
        raw = store.read(f"NBA/injuries/official/{day}/{fname}")
        try:
            df = pd.read_csv(io.BytesIO(raw))
        except Exception:
            applied_files.append([day, fname])
            if applied_max is None or [day, fname] > list(applied_max):
                applied_max = [day, fname]
            continue
        for rec in df.itertuples(index=False):
            ts = _parse_injury_ts(rec.report_ts_et)
            ts_pd = pd.Timestamp(ts)
            pn = S1.snorm(rec.player)
            gdate = str(rec.game_date)
            if (gdate, pn, ts_pd) in seen:
                continue
            seen.add((gdate, pn, ts_pd))
            k_str = f"{gdate}|{pn}"
            series.setdefault(k_str, []).append([ts_pd.isoformat(), str(rec.status)])
            gp_sets.setdefault(gdate, set()).add(pn)
            player_team[k_str] = "" if pd.isna(rec.team_code) else str(rec.team_code)
        applied_files.append([day, fname])
        if applied_max is None or [day, fname] > list(applied_max):
            applied_max = [day, fname]

    for k_str in series:
        series[k_str].sort(key=lambda item: (pd.Timestamp(item[0]), item[1]))
    for gd, pset in gp_sets.items():
        game_players[gd] = sorted(pset)
    inj_state["applied_max"] = applied_max


def _load_or_build_dists(store, state: dict, dist_fp_hash: str,
                         archive_days: list[str], dry_run: bool) -> tuple[pd.DataFrame, dict]:
    dfp12 = dist_fp_hash[:12]
    dists_key = state.get("dists_key") or f"{PREFIX}/dists_{dfp12}.parquet"
    if store.list(dists_key):
        try:
            dists = _bytes_to_df(store.read(dists_key))
            dist_meta = state.get("dist_meta") or {"kept": int(len(dists)), "cached": True}
            return dists, dist_meta
        except Exception:
            pass
    with tempfile.TemporaryDirectory() as td:
        for sport, _feed in _FEED_ORDER:
            os.makedirs(os.path.join(td, "evs", sport), exist_ok=True)
            for day in archive_days:
                try:
                    data = store.read(f"EVSweep/{sport}_props/archive/{day}.json")
                except Exception:
                    continue
                SH._write_local(td, f"evs/{sport}/{day}.json", data)
        dists, dist_meta = S1.build_distributions(td)
    if not dry_run:
        store.write_new(dists_key, _df_to_bytes(dists))
    return dists, dist_meta


def _splice_snapshot(df: pd.DataFrame, ts_pd: pd.Timestamp,
                     new_df: pd.DataFrame, empty_fn) -> pd.DataFrame:
    """Replace one snapshot's rows (identified by its ts) in a shard frame
    with freshly derived rows, preserving the frame's other snapshots."""
    kept = df[df["ts"] != ts_pd] if len(df) else df
    parts = [p for p in (kept, new_df) if len(p)]
    if not parts:
        return empty_fn()
    return pd.concat(parts, ignore_index=True)


# --------------------------------------------------------------------------- 7. run_incremental
def run_incremental(store, now_utc: datetime, dry_run: bool = False) -> dict | None:
    """Execute one incremental firing from banked state. Returns None if no
    state exists yet, {'incr_fallback': reason} if invariants require a full
    rebuild, or the full firing summary dict."""
    t_start = time.time()
    state = load_state(store)
    if state is None:
        return None

    run_id = now_utc.strftime("%Y%m%dT%H%M%SZ")
    et_today = now_utc.astimezone(_ET).date()
    day_td = timedelta(days=1)
    frame_days = [(et_today - 5 * day_td + i * day_td).isoformat() for i in range(6)]

    plan = validate_and_plan(store, state, frame_days, now_utc)
    if isinstance(plan, tuple) and plan[0] == "fallback":
        return {"incr_fallback": plan[1]}

    with tempfile.TemporaryDirectory() as td:
        mpg, mpg_source = SH.load_or_build_mpg(store, td, now_utc,
                                               allow_cache_write=not dry_run)

    republish = plan.get("republish")
    if republish is not None:
        # The classification already rebuilt the distributions from the
        # republished archives; persist them under the new fingerprint's key
        # so the state's dists_key (written below) resolves, then use them.
        dists, dist_meta = republish["dists"], republish["dist_meta"]
        if not dry_run:
            try:
                store.write_new(
                    f"{PREFIX}/dists_{plan['dist_fp_hash'][:12]}.parquet",
                    _df_to_bytes(dists))
            except Exception:
                pass
    else:
        dists, dist_meta = _load_or_build_dists(
            store, state, plan["dist_fp_hash"], _archive_days_for(frame_days), dry_run)
    dist_dict = _build_dist_dict(dists)

    # Load existing shards (quotes + sidecars) into memory
    shards_meta = state.get("shards") or {}
    shard_q: dict[tuple[str, str], pd.DataFrame] = {}
    shard_cons: dict[tuple[str, str], pd.DataFrame] = {}
    shard_modal: dict[tuple[str, str], pd.DataFrame] = {}
    shard_goalie: dict[tuple[str, str], pd.DataFrame] = {}
    shard_fnames: dict[tuple[str, str], list[str]] = {}

    for _sport, feed in _FEED_ORDER:
        for d in frame_days:
            sk = f"{feed}|{d}"
            meta = shards_meta.get(sk) or {}
            shard_fnames[(feed, d)] = list(meta.get("fnames") or [])
            skey = meta.get("key")
            if skey:
                shard_q[(feed, d)] = _bytes_to_df(store.read(skey))
                shard_cons[(feed, d)] = _bytes_to_df(store.read(_sidecar_key(skey, "cons")))
                shard_modal[(feed, d)] = _bytes_to_df(store.read(_sidecar_key(skey, "modal")))
                shard_goalie[(feed, d)] = _bytes_to_df(store.read(_sidecar_key(skey, "goalie")))
            else:
                shard_q[(feed, d)] = _empty_quote_df()
                shard_cons[(feed, d)] = _empty_cons_df()
                shard_modal[(feed, d)] = _empty_modal_df()
                shard_goalie[(feed, d)] = _empty_goalie_df()

    # Republication re-derivation: snapshots whose scored rows' distribution
    # VALUES changed are re-derived from their raw payloads under the new
    # distributions and spliced into their shards; their armed candidates
    # are dropped below and re-evaluated with the new snapshots' rows.
    touched_shards: set[tuple[str, str]] = set()
    rederived_parts: list[pd.DataFrame] = []
    affected_keys: set[tuple[str, pd.Timestamp]] = set()
    if republish is not None and republish["mode"] == "rederive":
        for sport, feed, d, fname in republish["affected_snapshots"]:
            ts = snap_ts_of(feed, d, fname)
            if ts is None:
                return {"incr_fallback": "archive_changed"}
            try:
                payload = json.loads(store.read(f"OddsAccum/{feed}/raw/{d}/{fname}"))
            except Exception:
                return {"incr_fallback": "archive_changed"}
            rdf, rcons, rmodal, rgoalie = derive_snapshot(
                sport, payload, dist_dict, ts=ts)
            ts_pd = pd.Timestamp(ts)
            key_pair = (feed, d)
            shard_q[key_pair] = _splice_snapshot(
                shard_q[key_pair], ts_pd, rdf, _empty_quote_df)
            shard_cons[key_pair] = _splice_snapshot(
                shard_cons[key_pair], ts_pd,
                _sidecar_df(rcons, _CONS_COLS, _empty_cons_df), _empty_cons_df)
            shard_modal[key_pair] = _splice_snapshot(
                shard_modal[key_pair], ts_pd,
                _sidecar_df(rmodal, _MODAL_COLS, _empty_modal_df), _empty_modal_df)
            shard_goalie[key_pair] = _splice_snapshot(
                shard_goalie[key_pair], ts_pd,
                _sidecar_df(rgoalie, _GOALIE_COLS, _empty_goalie_df), _empty_goalie_df)
            touched_shards.add(key_pair)
            if len(rdf):
                rederived_parts.append(rdf)
            affected_keys.add((sport, ts_pd))
    rederived_q = (pd.concat(rederived_parts, ignore_index=True)
                   if rederived_parts else _empty_quote_df())

    # Merge new injury reports into state
    inj_state = state.setdefault("injuries", {
        "applied_max": None, "applied_files": [],
        "series": {}, "game_players": {}, "player_team": {},
    })
    _merge_injury_files(store, inj_state, plan["injury_new_files"])

    # Record present-but-unparseable filenames in shard fnames so they aren't re-checked
    for sk, bad_fnames in plan["unparseable"].items():
        feed, d = sk.split("|", 1)
        shard_fnames[(feed, d)] = sorted(set(shard_fnames[(feed, d)]) | set(bad_fnames))

    # Ingest new snapshots in build_quotes order (nba -> nhl, days asc, fnames asc)
    shard_accum: dict = {}
    new_q_parts: list[pd.DataFrame] = []
    for sport, feed, d, fname in plan["new_snapshots"]:
        snap_df = ingest_snapshot_into_state(
            store, state, feed, d, fname, dist_dict, dists, shard_accum=shard_accum)
        shard_fnames[(feed, d)] = sorted(set(shard_fnames[(feed, d)]) | {fname})
        touched_shards.add((feed, d))
        if len(snap_df):
            new_q_parts.append(snap_df)

    # Merge newly-derived rows into touched shards and write versioned shards
    dfp12 = plan["dist_fp_hash"][:12]
    new_shards_meta: dict = {}
    for sport, feed in _FEED_ORDER:
        for d in frame_days:
            key_pair = (feed, d)
            sk = f"{feed}|{d}"
            fnames = sorted(shard_fnames[key_pair])
            if key_pair in touched_shards:
                acc = shard_accum.get(key_pair)
                if acc and acc["quotes"]:
                    q_parts = [p for p in (shard_q[key_pair], *acc["quotes"]) if len(p)]
                    shard_q[key_pair] = pd.concat(q_parts, ignore_index=True) if q_parts else _empty_quote_df()
                if acc:
                    shard_cons[key_pair] = _merge_sidecar(shard_cons[key_pair], acc.get("cons"), _CONS_COLS)
                    shard_modal[key_pair] = _merge_sidecar(shard_modal[key_pair], acc.get("modal"), _MODAL_COLS)
                    shard_goalie[key_pair] = _merge_sidecar(shard_goalie[key_pair], acc.get("goalie"), _GOALIE_COLS)
                sha8 = _fnames_sha8(fnames)
                skey = f"{PREFIX}/shard_{sport}_{d}_{dfp12}_{sha8}.parquet"
                if not dry_run:
                    store.write_new(skey, _df_to_bytes(shard_q[key_pair]))
                    store.write_new(_sidecar_key(skey, "cons"), _df_to_bytes(shard_cons[key_pair]))
                    store.write_new(_sidecar_key(skey, "modal"), _df_to_bytes(shard_modal[key_pair]))
                    store.write_new(_sidecar_key(skey, "goalie"), _df_to_bytes(shard_goalie[key_pair]))
                new_shards_meta[sk] = {"key": skey, "fnames": fnames}
            else:
                old_meta = shards_meta.get(sk) or {}
                new_shards_meta[sk] = {"key": old_meta.get("key"), "fnames": fnames}

    # Assemble full frame + sidecar frames in build_quotes order
    ordered_pairs = [(feed, d) for _s, feed in _FEED_ORDER for d in frame_days]
    q_nonempty = [shard_q[p] for p in ordered_pairs if len(shard_q[p])]
    full_q = pd.concat(q_nonempty, ignore_index=True) if q_nonempty else _empty_quote_df()
    c_nonempty = [shard_cons[p] for p in ordered_pairs if len(shard_cons[p])]
    full_cons = pd.concat(c_nonempty, ignore_index=True) if c_nonempty else _empty_cons_df()
    m_nonempty = [shard_modal[p] for p in ordered_pairs if len(shard_modal[p])]
    full_modal = pd.concat(m_nonempty, ignore_index=True) if m_nonempty else _empty_modal_df()
    g_nonempty = [shard_goalie[p] for p in ordered_pairs if len(shard_goalie[p])]
    full_goalie = pd.concat(g_nonempty, ignore_index=True) if g_nonempty else _empty_goalie_df()
    new_q = pd.concat(new_q_parts, ignore_index=True) if new_q_parts else _empty_quote_df()

    # Banked rows are ALWAYS restored from the banked chunks (ground truth),
    # never trusted from state: a crash between a chunk write and the state
    # write would otherwise leave the state's copy stale and the next firing
    # would re-bank triggers that are already banked. The state's cached copy
    # is kept only as a cross-check in the state blob.
    _bk, banked_rows, chunk_rows = SH._restore_bank_with_chunks(store)
    banked_rows = list(banked_rows)
    chunk_rows = dict(chunk_rows)

    summary = {
        "run_id": run_id, "ruling": SH.RULING, "variant": SH.VARIANT, "delta": SH.DELTA,
        "started_at": now_utc.isoformat(), "et_today": et_today.isoformat(),
        "frame_days": frame_days, "mirror": plan["mirror_counts"],
        "mpg_source": mpg_source, "dist_meta": dist_meta,
        "quote_rows": int(len(full_q)),
        "snapshots": dict(state.get("snap_counts") or {"nba": 0, "nhl": 0}),
        "candidates_primary_delta": 0, "funnel_primary_delta": {},
        "armed_v2": 0, "g6_vetoed": 0, "suppressed_same_episode": 0,
        "banked_new": 0, "banked_new_triggers": 0, "banked_new_g6_vetoed": 0,
        "chunk": None, "finalized": [],
        "bank_total_rows": int(len(banked_rows)),
        "dry_run": dry_run,
    }

    armed_key = state.get("armed_key")
    state_armed = _bytes_to_df(store.read(armed_key)) if armed_key else _empty_cand_df()
    if affected_keys and len(state_armed):
        # Candidates scored from re-derived snapshots under the old
        # distributions are stale; they are re-evaluated below from the
        # re-derived rows and must not survive alongside their replacements.
        keep = [(sp, pd.Timestamp(t)) not in affected_keys
                for sp, t in zip(state_armed["sport"], state_armed["ts"])]
        state_armed = state_armed[keep].reset_index(drop=True)

    if len(full_q):
        eng = build_engine(full_q, full_cons, full_modal, full_goalie, state, dists, mpg)
        cand_new = pd.DataFrame()
        eval_parts = [p for p in (new_q, rederived_q) if len(p)]
        if eval_parts:
            eng.q = (pd.concat(eval_parts, ignore_index=True)
                     if len(eval_parts) > 1 else eval_parts[0])
            cand_new = eng.evaluate()
            eng.q = full_q

        if len(cand_new):
            sub = cand_new[cand_new["delta"] >= SH.DELTA]
            summary["candidates_primary_delta"] = int(len(sub))
            summary["funnel_primary_delta"] = {
                stage: int((sub["stage_reached"] >= i).sum())
                for i, stage in enumerate(S1.Engine.FUNNEL_STAGES)
            }
            cand_armed_new = cand_new[cand_new["armed"]]
        else:
            cand_armed_new = _empty_cand_df()

        armed_parts = [p for p in (state_armed, cand_armed_new) if len(p)]
        if armed_parts:
            armed_all = pd.concat(armed_parts, ignore_index=True)
            armed_all["ts"] = pd.to_datetime(armed_all["ts"], utc=True)
            armed_all["commence"] = pd.to_datetime(armed_all["commence"], utc=True)
            armed_all = armed_all.drop_duplicates(
                subset=["sport", "ts", "event_id", "player_norm", "stat", "line", "book", "side"],
                keep="first",
            ).reset_index(drop=True)
        else:
            armed_all = _empty_cand_df()

        dser = eng.delta_series()
        trig = eng.build_triggers(armed_all, dser, SH.DELTA, SH.VARIANT) if len(armed_all) else pd.DataFrame()
        all_rows, chunk_key = SH._bank_and_finalize(
            store, eng, trig, banked_rows, now_utc, run_id, summary, dser=dser)
        if chunk_key is not None:
            chunk_rows[chunk_key] = summary["banked_new"]
    else:
        armed_all = state_armed
        all_rows = banked_rows

    state_key = f"{PREFIX}/state_{run_id}.json.gz"
    if not dry_run:
        if armed_key is None or len(new_q_parts) or len(rederived_parts):
            armed_bytes = _df_to_bytes(armed_all)
            armed_sha8 = hashlib.sha1(armed_bytes).hexdigest()[:8]
            armed_key = f"{PREFIX}/armed_{run_id}_{armed_sha8}.parquet"
            store.write_new(armed_key, armed_bytes)

        new_state = {
            "version": STATE_VERSION,
            "frame_days": frame_days,
            "dist_fp": plan["dist_fp"],
            "dist_fp_hash": plan["dist_fp_hash"],
            "dists_key": f"{PREFIX}/dists_{dfp12}.parquet",
            "dist_meta": dist_meta,
            "shards": new_shards_meta,
            "watermark": state.get("watermark"),
            "injuries": inj_state,
            "firsts": state.get("firsts"),
            "armed_key": armed_key,
            "banked": {"chunk_rows": chunk_rows, "rows": all_rows},
            "snap_counts": dict(state.get("snap_counts") or {"nba": 0, "nhl": 0}),
            "mirror_counts": plan["mirror_counts"],
        }
        state_blob = gzip.compress(
            json.dumps(new_state, default=SH._json_default, separators=(",", ":")).encode())
        store.write_new(state_key, state_blob)

    summary["elapsed_sec"] = round(time.time() - t_start, 1)
    summary["incr"] = {
        "mode": "incremental",
        "new_snapshots": len(plan["new_snapshots"]),
        "new_quote_rows": int(len(new_q)),
        "state_key": state_key if not dry_run else None,
    }
    if republish is not None:
        summary["incr"]["republish"] = {
            "mode": republish["mode"],
            "changed_days": republish["changed_days"],
            "records_added": republish["records_added"],
            "records_removed": republish["records_removed"],
            "records_changed": republish["records_changed"],
            "rows_checked": republish["rows_checked"],
            "snapshots_rederived": len(republish["affected_snapshots"]),
            "rows_rederived": int(len(rederived_q)),
        }
    if not dry_run:
        store.write_new(f"{SH.PREFIX}/runs/{run_id}.json",
                        json.dumps(summary, indent=1, default=SH._json_default).encode())
    return summary


# --------------------------------------------------------------------------- 8. seed_state
def seed_state(store, ctx: dict, run_id: str) -> bool:
    """Build and persist create-only incremental state from a full run's
    in-memory artifacts. Logs to stderr and returns False on any error."""
    try:
        eng = ctx.get("eng")
        dists = ctx.get("dists")
        dist_fp = ctx.get("dist_fp") or {}
        fnames_map = ctx.get("fnames") or {}
        frame_days = list(ctx.get("frame_days") or [])
        if not frame_days and fnames_map:
            frame_days = sorted({k.split("|", 1)[1] for k in fnames_map if "|" in k})

        dist_fp_hash = _dist_fp_hash(dist_fp)
        dfp12 = dist_fp_hash[:12]
        dists_key = f"{PREFIX}/dists_{dfp12}.parquet"
        if dists is None:
            dists = pd.DataFrame()
        store.write_new(dists_key, _df_to_bytes(dists))

        # Split eng.q and sidecars by (feed, ET folder day)
        q_groups: dict[tuple[str, str], pd.DataFrame] = {}
        cons_by_shard: dict[tuple[str, str], list[dict]] = defaultdict(list)
        modal_by_shard: dict[tuple[str, str], list[dict]] = defaultdict(list)
        goalie_by_shard: dict[tuple[str, str], list[dict]] = defaultdict(list)

        if eng is not None and len(eng.q):
            q = eng.q
            et_days = q["ts"].dt.tz_convert(_ET).dt.strftime("%Y-%m-%d")
            feeds = q["sport"].map(SH.FEEDS)
            for (feed, d), sub in q.groupby([feeds, et_days], sort=False):
                q_groups[(feed, d)] = sub[_QUOTE_COLS].reset_index(drop=True)

            for (sport, eid, pn, stat, line), series in eng.cons.items():
                feed = SH.FEEDS[sport]
                for ts_k, books_d in series:
                    d = ts_k.astimezone(_ET).date().isoformat()
                    for book, fair in books_d.items():
                        cons_by_shard[(feed, d)].append({
                            "sport": sport, "ts": ts_k, "event_id": eid,
                            "player_norm": pn, "stat": stat, "line": float(line),
                            "book": book, "fair_over": float(fair),
                        })

            for (sport, ts_k, eid, pn, stat), ml in eng.modal.items():
                feed = SH.FEEDS[sport]
                d = ts_k.astimezone(_ET).date().isoformat()
                modal_by_shard[(feed, d)].append({
                    "sport": sport, "ts": ts_k, "event_id": eid,
                    "player_norm": pn, "stat": stat, "modal_line": float(ml),
                })

            for (ts_k, eid, team_full), starter in eng.goalie_cons.items():
                d = ts_k.astimezone(_ET).date().isoformat()
                goalie_by_shard[("icehockey_nhl", d)].append({
                    "ts": ts_k, "event_id": eid, "team_full": team_full,
                    "starter": starter,
                })

        shards_meta: dict = {}
        max_ts = None
        for sport, feed in _FEED_ORDER:
            for d in frame_days:
                sk = f"{feed}|{d}"
                fnames = sorted(fnames_map.get(sk, []))
                for fn in fnames:
                    ts = snap_ts_of(feed, d, fn)
                    if ts is not None:
                        ts_pd = pd.Timestamp(ts)
                        if max_ts is None or ts_pd > max_ts:
                            max_ts = ts_pd
                sha8 = _fnames_sha8(fnames)
                shard_key = f"{PREFIX}/shard_{sport}_{d}_{dfp12}_{sha8}.parquet"
                q_df = q_groups.get((feed, d))
                if q_df is None or len(q_df) == 0:
                    q_df = _empty_quote_df()

                c_df = _sidecar_df(cons_by_shard.get((feed, d)), _CONS_COLS, _empty_cons_df)
                m_df = _sidecar_df(modal_by_shard.get((feed, d)), _MODAL_COLS, _empty_modal_df)
                g_df = _sidecar_df(goalie_by_shard.get((feed, d)), _GOALIE_COLS, _empty_goalie_df)

                store.write_new(shard_key, _df_to_bytes(q_df))
                store.write_new(_sidecar_key(shard_key, "cons"), _df_to_bytes(c_df))
                store.write_new(_sidecar_key(shard_key, "modal"), _df_to_bytes(m_df))
                store.write_new(_sidecar_key(shard_key, "goalie"), _df_to_bytes(g_df))
                shards_meta[sk] = {"key": shard_key, "fnames": fnames}

        if max_ts is None and eng is not None and len(eng.q):
            max_ts = pd.Timestamp(eng.q["ts"].max())
        watermark = max_ts.isoformat() if max_ts is not None else None

        # Firsts
        firsts = {"prop_first_ts": {}, "book_first_lu": {}, "goalie_first": {}}
        if eng is not None:
            firsts["prop_first_ts"] = {
                f"{sp}|{eid}|{pn}|{stat}": pd.Timestamp(ts_v).isoformat()
                for (sp, eid, pn, stat), ts_v in eng.prop_first_ts.items()
            }
            firsts["book_first_lu"] = {
                f"{sp}|{eid}|{pn}|{stat}|{bk}": pd.Timestamp(lu).isoformat()
                for (sp, eid, pn, stat, bk), lu in eng.book_first_lu.items()
            }
            firsts["goalie_first"] = {
                f"{eid}|{team}": starter
                for (eid, team), starter in eng.goalie_first.items()
            }

        # Injuries
        inj = ctx.get("injuries")
        inj_files = ctx.get("injury_files")
        if inj_files is None:
            inj_files = []
            for d in _injury_days_for(frame_days):
                for key in store.list(f"NBA/injuries/official/{d}/"):
                    fn = key.rsplit("/", 1)[-1]
                    if fn.startswith("report_") and fn.endswith(".csv"):
                        inj_files.append([d, fn])
        inj_files = sorted([list(x) for x in inj_files])
        applied_max = inj_files[-1] if inj_files else None

        inj_series: dict = {}
        inj_gp: dict = {}
        inj_pt: dict = {}
        if inj is not None:
            for (gdate, pn), lst in inj.series.items():
                inj_series[f"{gdate}|{pn}"] = [
                    [pd.Timestamp(ts_v).isoformat(), str(status)]
                    for ts_v, status in lst
                ]
            for gdate, pset in inj.game_players.items():
                inj_gp[gdate] = sorted(pset)
            for (gdate, pn), tc in inj.player_team.items():
                inj_pt[f"{gdate}|{pn}"] = "" if (tc is None or (isinstance(tc, float) and math.isnan(tc))) else str(tc)

        inj_state = {
            "applied_max": applied_max,
            "applied_files": inj_files,
            "series": inj_series,
            "game_players": inj_gp,
            "player_team": inj_pt,
        }

        # Armed candidates
        cand = ctx.get("cand")
        if cand is not None and len(cand):
            armed_df = cand[cand["armed"]].copy().reset_index(drop=True)
        else:
            armed_df = _empty_cand_df()
        armed_bytes = _df_to_bytes(armed_df)
        armed_sha8 = hashlib.sha1(armed_bytes).hexdigest()[:8]
        armed_key = f"{PREFIX}/armed_{run_id}_{armed_sha8}.parquet"
        store.write_new(armed_key, armed_bytes)

        state = {
            "version": STATE_VERSION,
            "frame_days": frame_days,
            "dist_fp": dist_fp,
            "dist_fp_hash": dist_fp_hash,
            "dists_key": dists_key,
            "dist_meta": ctx.get("dist_meta") or {"kept": int(len(dists))},
            "shards": shards_meta,
            "watermark": watermark,
            "injuries": inj_state,
            "firsts": firsts,
            "armed_key": armed_key,
            "banked": {
                "chunk_rows": dict(ctx.get("chunk_rows") or {}),
                "rows": list(ctx.get("banked_rows") or []),
            },
            "snap_counts": dict(ctx.get("snap_counts") or {"nba": 0, "nhl": 0}),
            "mirror_counts": dict(ctx.get("mirror_counts") or {}),
        }
        state_key = f"{PREFIX}/state_{run_id}.json.gz"
        state_blob = gzip.compress(
            json.dumps(state, default=SH._json_default, separators=(",", ":")).encode())
        store.write_new(state_key, state_blob)
        return True
    except Exception as exc:
        print(f"res11_shadow_incr.seed_state failed: {exc}", file=sys.stderr)
        return False
