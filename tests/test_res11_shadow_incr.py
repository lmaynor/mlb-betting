"""RES-11 Stage 2 incremental path: qcache v2 (parquet + sha256 manifest)
round-trip and integrity, incremental-state validation, and high-water-mark
behavior of _try_prepare_incremental under the edge cases the production
firing pattern produces -- new, duplicate, out-of-order, and removed
snapshots, archive republication, and lost state (RUL-20261116)."""
import hashlib
import io
import json
import zipfile
from datetime import date

import pandas as pd
import pytest

from ev import res11_shadow as SH
from ev.novig.shadow_bank import make_store

ET_TODAY = date(2026, 12, 6)
FRAME_DAYS = [f"2026-12-0{d}" for d in range(1, 7)]
ARCHIVE_DAYS = [f"2026-12-0{d}" for d in range(1, 9)]
INJURY_DAYS = [f"2026-12-0{d}" for d in range(1, 8)]
NBA = SH.FEEDS["nba"]
NHL = SH.FEEDS["nhl"]
DAY = "2026-12-06"


def _snapshot_json(player="Alpha One", line=24.5, price=-110):
    """One minimal OddsAccum snapshot: a single event, book, and market."""
    return json.dumps([{
        "id": "evt1", "sport_key": "basketball_nba", "sport_title": "NBA",
        "commence_time": "2026-12-07T00:00:00Z",
        "home_team": "Home Team", "away_team": "Away Team",
        "bookmakers": [{
            "key": "betmgm", "title": "BetMGM",
            "last_update": "2026-12-06T15:00:00Z",
            "markets": [{
                "key": "player_points", "last_update": "2026-12-06T15:00:00Z",
                "outcomes": [
                    {"name": f"Over {player}", "description": player,
                     "price": price, "point": line},
                    {"name": f"Under {player}", "description": player,
                     "price": price, "point": line},
                ],
            }],
        }],
    }]).encode()


def _empty_snapshot_files():
    return {feed: {day: [] for day in FRAME_DAYS} for feed in SH.FEEDS.values()}


def _seed_store(tmp_path, snap_files=None, snap_bytes=None):
    """A dir store holding the given snapshots plus a valid incr state whose
    qcache was built by parsing exactly those snapshots."""
    store = make_store(f"dir:{tmp_path}")
    snap_files = snap_files or {}
    snap_bytes = snap_bytes or {}
    snapshot_files = _empty_snapshot_files()
    qcache_keys = {feed: {} for feed in SH.FEEDS.values()}
    for feed in SH.FEEDS.values():
        for day in FRAME_DAYS:
            files = sorted(snap_files.get((feed, day), []))
            by_file = {}
            for fname in files:
                raw = snap_bytes[(feed, day, fname)]
                store.write_new(f"OddsAccum/{feed}/raw/{day}/{fname}", raw)
                by_file[fname] = SH._parse_single_snapshot(
                    feed, day, fname, raw_bytes=raw)
            qcache_keys[feed][day] = SH._write_qcache(
                store, feed, day, files, by_file)
            snapshot_files[feed][day] = files
    SH._write_incr_state(store, "20261206T150700Z", ET_TODAY, FRAME_DAYS,
                         snapshot_files, qcache_keys, [], {}, "fp0")
    return store


def _prepare(store):
    return SH._try_prepare_incremental(store, ET_TODAY, FRAME_DAYS,
                                       ARCHIVE_DAYS, INJURY_DAYS)


def _advance_state(store, ctx, run_id="20261206T153700Z"):
    """Persist ctx exactly as _run_incremental does at the end of a firing."""
    for feed, day, files_sorted, by_file in ctx["pending_qcaches"]:
        SH._write_qcache(store, feed, day, files_sorted, by_file)
    SH._write_incr_state(store, run_id, ET_TODAY, FRAME_DAYS,
                         ctx["new_snapshot_files"], ctx["new_qcache_keys"],
                         ctx["injury_files_now"], ctx["archive_sha_now"], "fp0")


# ---------------------------------------------------------------- qcache v2
def _mixed_frame():
    ts = pd.Timestamp("2026-12-06T15:00:00Z")
    return pd.DataFrame({
        "sport": ["nba", "nba"],
        "event_id": ["evt1", "evt1"],
        "ts": [ts, ts + pd.Timedelta(minutes=30)],
        "player_norm": ["alpha one", "alpha one"],
        "line": [24.5, 24.5],
        "q_over": [0.5238095238095238, 0.5],
        "over_am": [-110, 100],
        "note": ["x", None],
    })


def test_qcache_parquet_roundtrip_exact(tmp_path):
    store = make_store(f"dir:{tmp_path}")
    frames = {
        "props_1000.json": _mixed_frame(),
        "props_1030.json": pd.DataFrame(),                      # no rows, no cols
        "props_1100.json": _mixed_frame().iloc[0:0].copy(),     # no rows, with cols
    }
    files = sorted(frames)
    key = SH._write_qcache(store, NBA, DAY, files, frames)
    assert key.endswith(".zip") and not key.endswith(".pkl.gz")
    back = SH._load_qcache(store, key, files)
    assert sorted(back) == files
    for fname in files:
        pd.testing.assert_frame_equal(back[fname], frames[fname], check_exact=True)


def test_qcache_integrity_tamper_detected(tmp_path):
    store = make_store(f"dir:{tmp_path}")
    frames = {"props_1000.json": _mixed_frame()}
    key = SH._write_qcache(store, NBA, DAY, ["props_1000.json"], frames)
    raw = store.read(key)
    # flip one byte inside the parquet blob region of the zip
    bad = bytearray(raw)
    bad[len(bad) // 2] ^= 0xFF
    store.put(key, bytes(bad))
    with pytest.raises(SH._IncrFallback):
        SH._load_qcache(store, key, ["props_1000.json"])


def test_qcache_integrity_wrong_sha_in_manifest(tmp_path):
    store = make_store(f"dir:{tmp_path}")
    frames = {"props_1000.json": _mixed_frame()}
    key = SH._write_qcache(store, NBA, DAY, ["props_1000.json"], frames)
    with zipfile.ZipFile(io.BytesIO(store.read(key))) as zf:
        names = zf.namelist()
        parts = {n: zf.read(n) for n in names}
    manifest = json.loads(parts["manifest.json"])
    manifest["entries"]["props_1000.json"]["sha256"] = "0" * 64
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, sort_keys=True))
        for n in names:
            if n != "manifest.json":
                zf.writestr(n, parts[n])
    store.put(key, out.getvalue())
    with pytest.raises(SH._IncrFallback):
        SH._load_qcache(store, key, ["props_1000.json"])


def test_qcache_file_list_mismatch_and_legacy_pickle_rejected(tmp_path):
    store = make_store(f"dir:{tmp_path}")
    frames = {"props_1000.json": _mixed_frame()}
    key = SH._write_qcache(store, NBA, DAY, ["props_1000.json"], frames)
    with pytest.raises(SH._IncrFallback):
        SH._load_qcache(store, key, ["props_1030.json"])
    # a round-1 style gzip-pickle object under a cache key is not trusted
    import gzip
    import pickle
    legacy = gzip.compress(pickle.dumps({"files": [], "by_file": {}}))
    store.put(key, legacy)
    with pytest.raises(SH._IncrFallback):
        SH._load_qcache(store, key, ["props_1000.json"])


# ------------------------------------------------------- state validation
def test_incr_state_validation(tmp_path):
    store = _seed_store(tmp_path)
    state = SH._load_incr_state(store, ET_TODAY, FRAME_DAYS)
    assert state is not None and state["kind"] == SH.INCR_STATE_KIND
    # wrong ET day or slid frame -> not usable
    from datetime import timedelta
    assert SH._load_incr_state(store, ET_TODAY + timedelta(days=1),
                               FRAME_DAYS) is None
    assert SH._load_incr_state(store, ET_TODAY, FRAME_DAYS[1:]) is None
    # tampered kind -> not usable
    key = max(k for k in store.list(f"{SH.PREFIX}/state/") if "/incr_" in k)
    payload = json.loads(store.read(key))
    payload["kind"] = "something_else"
    store.put(key, json.dumps(payload).encode())
    assert SH._load_incr_state(store, ET_TODAY, FRAME_DAYS) is None


def test_prepare_without_state_falls_back(tmp_path):
    store = make_store(f"dir:{tmp_path}")
    assert _prepare(store) is None


def test_prepare_missing_qcache_object_falls_back(tmp_path):
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): _snapshot_json()})
    state = SH._load_incr_state(store, ET_TODAY, FRAME_DAYS)
    qkey = state["qcache_keys"][NBA][DAY]
    (tmp_path / qkey).unlink()
    assert _prepare(store) is None


# ------------------------------------------------- high-water-mark behavior
def test_prepare_no_new_files_is_clean_noop(tmp_path):
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): _snapshot_json()})
    ctx = _prepare(store)
    assert ctx is not None
    assert ctx["n_new_files"] == 0 and ctx["n_removed_files"] == 0
    assert ctx["pending_qcaches"] == []
    assert len(ctx["quotes"]) > 0


def test_prepare_new_snapshot_parsed_and_cached(tmp_path):
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): _snapshot_json()})
    before = len(_prepare(store)["quotes"])
    store.write_new(f"OddsAccum/{NBA}/raw/{DAY}/props_1030.json",
                    _snapshot_json(player="Beta Two"))
    ctx = _prepare(store)
    assert ctx is not None and ctx["n_new_files"] == 1
    assert len(ctx["quotes"]) > before
    assert ctx["new_snapshot_files"][NBA][DAY] == [
        "props_1000.json", "props_1030.json"]
    assert ctx["new_qcache_keys"][NBA][DAY] != ctx["state"]["qcache_keys"][NBA][DAY]


def test_prepare_duplicate_snapshot_in_later_firing(tmp_path):
    """The same snapshot content re-delivered under a new timestamp in a
    LATER firing is new input: it must be parsed once, cached, and its rows
    must appear in the assembled frame exactly as a full reprocess of the
    same inputs would produce (verified row-for-row in the replay test;
    here the counts and the dedup of the firing after it)."""
    raw = _snapshot_json()
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): raw})
    base = _prepare(store)
    n_base = len(base["quotes"])
    assert n_base > 0
    store.write_new(f"OddsAccum/{NBA}/raw/{DAY}/props_1030.json", raw)
    ctx = _prepare(store)
    assert ctx is not None and ctx["n_new_files"] == 1
    assert len(ctx["quotes"]) == 2 * n_base
    # after the state advances, the duplicate is part of the watermark:
    # a third firing sees no new files and the same frame
    _advance_state(store, ctx)
    ctx2 = _prepare(store)
    assert ctx2 is not None and ctx2["n_new_files"] == 0
    assert len(ctx2["quotes"]) == 2 * n_base


def test_prepare_out_of_order_snapshot_in_later_firing(tmp_path):
    """A snapshot whose timestamp predates files already cached, arriving in
    a later firing, is still new input and must be incorporated."""
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1500.json"]},
        snap_bytes={(NBA, DAY, "props_1500.json"): _snapshot_json()})
    store.write_new(f"OddsAccum/{NBA}/raw/{DAY}/props_0930.json",
                    _snapshot_json(player="Beta Two"))
    ctx = _prepare(store)
    assert ctx is not None and ctx["n_new_files"] == 1
    assert ctx["new_snapshot_files"][NBA][DAY] == [
        "props_0930.json", "props_1500.json"]
    stamps = set(ctx["quotes"]["ts"].astype(str))
    assert any("14:30" in s for s in stamps)   # 09:30 ET in UTC


def test_prepare_removed_snapshot_dropped(tmp_path):
    raw = _snapshot_json()
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json", "props_1030.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): raw,
                    (NBA, DAY, "props_1030.json"): _snapshot_json("Beta Two")})
    (tmp_path / f"OddsAccum/{NBA}/raw/{DAY}/props_1030.json").unlink()
    ctx = _prepare(store)
    assert ctx is not None and ctx["n_removed_files"] == 1
    assert ctx["new_snapshot_files"][NBA][DAY] == ["props_1000.json"]
    assert set(ctx["quotes"]["player_norm"]) == {"alpha one"}


def test_prepare_archive_republish(tmp_path):
    """Republishing an archive with identical content is a no-op;
    republishing it with changed bytes (here: re-serialized JSON, same
    parsed content) changes its sha and must force the full path."""
    arch_key = f"EVSweep/nba_props/archive/{DAY}.json"
    arch = json.dumps([{"a": 1, "b": 2}]).encode()
    store = _seed_store(tmp_path)
    store.write_new(arch_key, arch)
    state = SH._load_incr_state(store, ET_TODAY, FRAME_DAYS)
    # re-seed the state with the archive pinned, as a full firing would
    SH._write_incr_state(store, "20261206T160700Z", ET_TODAY, FRAME_DAYS,
                         state["snapshot_files"], state["qcache_keys"], [],
                         {arch_key: hashlib.sha1(arch).hexdigest()}, "fp0")
    store.put(arch_key, arch)                       # identical republish
    assert _prepare(store) is not None
    store.put(arch_key, json.dumps([{"b": 2, "a": 1}]).encode())  # changed bytes
    assert _prepare(store) is None


def test_atomic_state_write_complete_and_no_tmp_left(tmp_path):
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): _snapshot_json()})
    state_dir = tmp_path / SH.PREFIX / "state"
    leftovers = [p.name for p in state_dir.rglob("*") if ".tmp-" in p.name]
    assert leftovers == []
    assert SH._load_incr_state(store, ET_TODAY, FRAME_DAYS) is not None


def test_truncated_newest_state_falls_back_cleanly(tmp_path):
    """The round-1 storeB incident: incr_20261207T050700Z.json truncated at
    8,207 bytes of invalid JSON forced the next firing into a full fallback.
    The fallback itself is the designed behavior -- verify it is clean (no
    exception, prepare returns None) when the newest state is truncated."""
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): _snapshot_json()})
    store.write_new(f"{SH.PREFIX}/state/incr_20261206T235900Z.json",
                    b'{"kind": "res11_incr_state_v1", "run_id": "202612')
    assert SH._load_incr_state(store, ET_TODAY, FRAME_DAYS) is None
    assert _prepare(store) is None


def test_tmp_write_leftover_ignored_by_state_listing(tmp_path):
    """A temp sibling orphaned by a crashed atomic write must never be
    mistaken for a state object."""
    store = _seed_store(
        tmp_path,
        snap_files={(NBA, DAY): ["props_1000.json"]},
        snap_bytes={(NBA, DAY, "props_1000.json"): _snapshot_json()})
    store.write_new(
        f"{SH.PREFIX}/state/incr_20261206T235900Z.json.tmp-999", b"partial")
    state = SH._load_incr_state(store, ET_TODAY, FRAME_DAYS)
    assert state is not None and state["run_id"] == "20261206T150700Z"


def test_prepare_new_archive_day_registered(tmp_path):
    store = _seed_store(tmp_path)
    arch_key = f"EVSweep/nhl_props/archive/{DAY}.json"
    store.write_new(arch_key, json.dumps([{"x": 1}]).encode())
    ctx = _prepare(store)
    assert ctx is not None and arch_key in ctx["archive_sha_now"]
