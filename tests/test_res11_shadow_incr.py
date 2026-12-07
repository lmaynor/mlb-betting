"""Unit tests for ev.res11_shadow_incr (OPS-67 B4 incremental path).

The core risk of the incremental path is that its per-snapshot derivation
diverges from Engine._prep's whole-frame derivation. These tests pin the
replication on a synthetic snapshot, plus the state helpers' contracts
(snap_ts semantics, fingerprint stability, corrupt-state handling).
"""
import gzip
import json
import sys
from datetime import datetime, timezone

import pandas as pd
import pytest

sys.path.insert(0, "scripts")

from ev import res11_pop as R
from ev import res11_shadow_incr as IN
import run_res11_stage1 as S1


def _payload():
    mk = next(k for k, v in R.NBA_MARKETS.items() if v == "points")
    def book(key, ov, un, lu):
        return {"key": key, "last_update": lu, "markets": [
            {"key": mk, "last_update": lu, "outcomes": [
                {"name": "Over 14.5", "description": "Test Player",
                 "price": ov, "point": 14.5},
                {"name": "Under 14.5", "description": "Test Player",
                 "price": un, "point": 14.5}]}]}
    return [{
        "id": "evt1", "commence_time": "2026-12-06T18:00:00Z",
        "home_team": "Boston Celtics", "away_team": "Miami Heat",
        "bookmakers": [book("novig", -110, -110, "2026-12-06T17:29:00Z"),
                       book("fanduel", -115, -105, "2026-12-06T17:28:00Z")],
    }]


def _dists():
    return pd.DataFrame([{
        "sport": "nba", "player_norm": "test player", "stat": "points",
        "ct_day": "2026-12-06", "et_day": "2026-12-06", "utc_day": "2026-12-06",
        "mu": 15.2, "disp": 0.11, "family": "normal",
        "team_full": "Boston Celtics",
    }])


def test_snap_ts_of_matches_pop():
    assert IN.snap_ts_of("basketball_nba", "2026-12-06", "props_1230.json") == \
        R.snap_ts("2026-12-06", "props_1230.json")
    assert IN.snap_ts_of("basketball_nba", "2026-12-06", "game_lines_1230.json") is None


def test_fingerprints_stable():
    fp = {"nba": {"2026-12-06": "abc"}}
    assert IN._dist_fp_hash(fp) == IN._dist_fp_hash({"nba": {"2026-12-06": "abc"}})
    assert IN._dist_fp_hash(fp) != IN._dist_fp_hash({"nba": {"2026-12-06": "abd"}})
    assert IN._fnames_sha8(["b.json", "a.json"]) == IN._fnames_sha8(["a.json", "b.json"])


def test_derive_snapshot_matches_engine_prep():
    ts = datetime(2026, 12, 6, 17, 30, tzinfo=timezone.utc)
    dists = _dists()
    dist = IN._build_dist_dict(dists)
    q_inc, cons_rows, modal_rows, goalie_rows = IN.derive_snapshot(
        "nba", _payload(), dist, ts=ts)
    assert len(q_inc) == 2 and not goalie_rows

    # Reference: the same snapshot through build_quotes' row construction + _prep
    snap = R.parse_snapshot(_payload(), ts, "nba")
    rows = [{
        "sport": "nba", "ts": ts, "event_id": q.event_id, "commence": q.commence,
        "et_day": S1.et_day(q.commence), "ct_day": S1.ct_day(q.commence),
        "utc_day": q.commence.date().isoformat(), "home": q.home, "away": q.away,
        "book": q.book, "stat": q.stat, "player": q.player,
        "player_norm": q.player_norm, "line": q.line, "over_am": q.over_am,
        "under_am": q.under_am, "age_sec": q.age_sec, "alt": q.alt_ladder,
        "q_over": q.q_over, "q_under": q.q_under, "hold": q.hold,
        "fair_over": q.fair_over(),
    } for q in snap.quotes]
    eng = S1.Engine(pd.DataFrame(rows), dists, {}, {}, {}, None)
    q_ref = eng.q.reset_index(drop=True)
    q_got = q_inc.reset_index(drop=True)
    for col in ("mu", "disp", "p_dist_over", "delta_over", "delta_under",
                "mins_to_start", "n_peers", "n_sharp", "peer_med_over", "peer_mad"):
        a, b = q_ref[col], q_got[col]
        same = (a.isna() & b.isna()) | (a == b)
        assert bool(same.all()), f"column {col}: {list(a)} vs {list(b)}"
    cons_ref = {(k[0], k[1], k[2], k[3], k[4], book): fair
                for k, v in eng.cons.items() for _t, fairs in v
                for book, fair in fairs.items()}
    cons_got = {(r["sport"], r["event_id"], r["player_norm"], r["stat"], r["line"],
                 r["book"]): r["fair_over"] for r in cons_rows}
    assert cons_got == cons_ref
    assert modal_rows[0]["modal_line"] == 14.5


class _FakeStore:
    def __init__(self):
        self.objs = {}

    def list(self, prefix):
        return sorted(k for k in self.objs if k.startswith(prefix))

    def read(self, key):
        return self.objs[key]

    def write_new(self, key, data):
        assert key not in self.objs
        self.objs[key] = data

    def put(self, key, data):
        self.objs[key] = data


def test_load_state_none_and_corrupt(tmp_path):
    store = _FakeStore()
    assert IN.load_state(store) is None
    store.put(f"{IN.PREFIX}/state_20261207T000000Z.json.gz", b"not a gzip")
    assert IN.load_state(store) is None
    good = gzip.compress(json.dumps({"version": 1, "x": 2}).encode())
    store.put(f"{IN.PREFIX}/state_20261207T010000Z.json.gz", good)
    st = IN.load_state(store)
    assert st is not None and st["x"] == 2


# ---------------------------------------------------------------------------
# High-water-mark edge cases (OPS-67 B4, round 2). One named deterministic
# test per failure mode the incremental path must survive. Each drives the
# real validate_and_plan / ingest / load_state code against a fake store.
# ---------------------------------------------------------------------------

_FRAME_DAYS = ["2026-12-01", "2026-12-02", "2026-12-03",
               "2026-12-04", "2026-12-05", "2026-12-06"]
_DAY = "2026-12-06"
_FEED = "basketball_nba"


def _snap_key(fname, day=_DAY, feed=_FEED):
    return f"OddsAccum/{feed}/raw/{day}/{fname}"


def _mk_state(shards=None, watermark=None, dist_fp=None):
    return {
        "version": IN.STATE_VERSION,
        "frame_days": list(_FRAME_DAYS),
        "dist_fp": dist_fp if dist_fp is not None else {"nba": {}, "nhl": {}},
        "injuries": {"applied_max": None, "applied_files": [],
                     "series": {}, "game_players": {}, "player_team": {}},
        "shards": shards or {},
        "watermark": watermark,
        "firsts": {"prop_first_ts": {}, "book_first_lu": {}, "goalie_first": {}},
        "snap_counts": {"nba": 0, "nhl": 0},
    }


def _wm(fname, day=_DAY):
    return IN.snap_ts_of(_FEED, day, fname).isoformat()


def test_edge_restart_resumes_from_saved_state():
    """Restart: a fresh process loads the banked state and resumes; only
    snapshots banked after the saved high-water mark are planned for
    ingestion, already-ingested ones are not re-derived."""
    store = _FakeStore()
    store.put(_snap_key("props_1200.json"), b"{}")
    store.put(_snap_key("props_1230.json"), b"{}")
    state = _mk_state(
        shards={f"{_FEED}|{_DAY}": {"key": None, "fnames": ["props_1200.json"]}},
        watermark=_wm("props_1200.json"))
    store.put(f"{IN.PREFIX}/state_20261206T170000Z.json.gz",
              gzip.compress(json.dumps(state).encode()))

    loaded = IN.load_state(store)  # the "restarted" process sees only the bank
    assert loaded is not None and loaded["watermark"] == _wm("props_1200.json")
    plan = IN.validate_and_plan(store, loaded, _FRAME_DAYS,
                                datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc))
    assert isinstance(plan, dict), f"expected a plan, got {plan}"
    assert plan["new_snapshots"] == [("nba", _FEED, _DAY, "props_1230.json")]


def test_edge_gap_15h_ingests_all_missed_snapshots():
    """15-hour gap: firings were skipped for 15 hours; the next firing must
    plan every snapshot banked during the gap, in order, with no fallback."""
    store = _FakeStore()
    store.put(_snap_key("props_0000.json"), b"{}")
    missed = []
    hh, mm = 0, 30
    while (hh, mm) <= (15, 30):
        missed.append(f"props_{hh:02d}{mm:02d}.json")
        mm += 30
        if mm == 60:
            hh, mm = hh + 1, 0
    for fname in missed:
        store.put(_snap_key(fname), b"{}")
    state = _mk_state(
        shards={f"{_FEED}|{_DAY}": {"key": None, "fnames": ["props_0000.json"]}},
        watermark=_wm("props_0000.json"))
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS,
                                datetime(2026, 12, 6, 21, 0, tzinfo=timezone.utc))
    assert isinstance(plan, dict), f"expected a plan, got {plan}"
    planned = [f for (_s, _f, _d, f) in plan["new_snapshots"]]
    assert planned == missed  # all 31, ascending, none dropped, none repeated


def test_edge_duplicate_sightings_after_state_rollback():
    """Duplicate sightings via state rollback: the banked state is rolled
    back to before a snapshot was ingested, so the snapshot is planned and
    derived again. Re-derivation must be deterministic (identical rows,
    firsts, watermark, and versioned shard key), and banked rows are
    restored from the banked chunks rather than re-banked, so the bank
    holds exactly one copy: zero duplicates."""
    store = _FakeStore()
    payload = json.dumps(_payload()).encode()
    store.put(_snap_key("props_1230.json"), payload)
    dist = IN._build_dist_dict(_dists())

    def derive_fresh():
        st = _mk_state()
        accum = {}
        rows = IN.ingest_snapshot_into_state(
            store, st, _FEED, _DAY, "props_1230.json", dist, None, accum)
        return st, accum, rows

    st_a, accum_a, rows_a = derive_fresh()
    st_b, accum_b, rows_b = derive_fresh()  # rolled-back state re-derives
    assert len(rows_a) == 2
    pd.testing.assert_frame_equal(rows_a, rows_b)
    qa = pd.concat(accum_a[(_FEED, _DAY)]["quotes"], ignore_index=True)
    qb = pd.concat(accum_b[(_FEED, _DAY)]["quotes"], ignore_index=True)
    pd.testing.assert_frame_equal(qa, qb)
    assert st_a["firsts"] == st_b["firsts"]
    assert st_a["watermark"] == st_b["watermark"]
    # The versioned shard key is a pure function of the shard's fnames and
    # the distribution fingerprint, so the re-derived shard lands on the
    # same create-only key: the bank can never hold a second copy.
    assert IN._fnames_sha8(["props_1230.json"]) == IN._fnames_sha8(["props_1230.json"])
    bank = _FakeStore()
    key = f"{IN.PREFIX}/shard_nba_{_DAY}_x_{IN._fnames_sha8(['props_1230.json'])}.parquet"
    bank.write_new(key, b"shard")
    with pytest.raises(AssertionError):
        bank.write_new(key, b"shard-again")
    # The rolled-back state re-plans the snapshot; the up-to-date state does not.
    rolled = _mk_state(shards={f"{_FEED}|{_DAY}": {"key": None, "fnames": []}},
                       watermark=None)
    plan = IN.validate_and_plan(store, rolled, _FRAME_DAYS,
                                datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc))
    assert isinstance(plan, dict) and [f for *_x, f in plan["new_snapshots"]] == ["props_1230.json"]
    current = _mk_state(
        shards={f"{_FEED}|{_DAY}": {"key": None, "fnames": ["props_1230.json"]}},
        watermark=_wm("props_1230.json"))
    plan2 = IN.validate_and_plan(store, current, _FRAME_DAYS,
                                 datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc))
    assert isinstance(plan2, dict) and plan2["new_snapshots"] == []


def test_edge_corrupt_state_falls_back_to_full():
    """Corrupt state: an unreadable or wrong-version banked state must not
    be trusted. load_state returns None (so run_incremental declines and
    the caller takes the full path), and a bad version is a hard fallback."""
    now = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)
    store = _FakeStore()
    store.put(f"{IN.PREFIX}/state_20261206T170000Z.json.gz", b"not a gzip")
    assert IN.load_state(store) is None
    assert IN.run_incremental(store, now) is None

    good = gzip.compress(json.dumps(_mk_state()).encode())
    trunc = _FakeStore()
    trunc.put(f"{IN.PREFIX}/state_20261206T170000Z.json.gz", good[: len(good) // 2])
    assert IN.load_state(trunc) is None
    assert IN.run_incremental(trunc, now) is None

    badver = _mk_state()
    badver["version"] = 999
    assert IN.validate_and_plan(_FakeStore(), badver, _FRAME_DAYS, now) == \
        ("fallback", "bad_version")


def test_edge_out_of_order_snapshot_falls_back():
    """Out-of-order snapshot: a snapshot appears whose timestamp is at or
    before the high-water mark but was never ingested. The incremental
    order invariant is broken, so the guard falls back to a full rebuild
    instead of silently mis-ordering first-seen state."""
    store = _FakeStore()
    store.put(_snap_key("props_1200.json"), b"{}")
    store.put(_snap_key("props_1230.json"), b"{}")
    state = _mk_state(
        shards={f"{_FEED}|{_DAY}": {"key": None, "fnames": ["props_1230.json"]}},
        watermark=_wm("props_1230.json"))
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS,
                                datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc))
    assert plan == ("fallback", "snapshot_out_of_order")


def test_edge_archive_republish_falls_back():
    """Archive republish: an EVSweep archive already fingerprinted into
    state is republished with different bytes. The cached distributions
    no longer match the archive, so the guard falls back to a full
    rebuild rather than scoring against stale distributions."""
    import hashlib
    store = _FakeStore()
    arch_key = "EVSweep/nba_props/archive/2026-12-01.json"
    store.put(arch_key, b'{"v": 1}')
    fp = {"nba": {"2026-12-01": hashlib.sha1(b'{"v": 1}').hexdigest()}, "nhl": {}}
    state = _mk_state(dist_fp=fp)
    now = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS, now)
    assert isinstance(plan, dict), f"expected a plan, got {plan}"
    store.put(arch_key, b'{"v": 2}')  # republished under the same key
    plan2 = IN.validate_and_plan(store, state, _FRAME_DAYS, now)
    assert plan2 == ("fallback", "archive_changed")


# ---------------------------------------------------------------------------
# Archive republication classification (OPS-67 B4 redesign). The board
# republishes the current/forward archives every ~30 minutes; the guard now
# classifies the change at the content level. One named test per class:
# append-only ingest, value-change re-derivation, scored-row removal,
# malformed archive, and state loss -- plus an end-to-end parity check.
# ---------------------------------------------------------------------------

import hashlib
import os
import tempfile

from ev import res11_shadow as SH

_ARCH_DAY = "2026-12-06"
_ARCH_KEY = f"EVSweep/nba_props/archive/{_ARCH_DAY}.json"
_NOW = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)


def _arch_row(mu, p_over, player="Test Player", player_norm="test player",
              line=14.5):
    return {"stat": "points", "line": line, "p_over_model": p_over,
            "proj_mean": mu, "commence": "2026-12-06T18:00:00Z",
            "player_norm": player_norm, "player": player,
            "team": "BOS", "opp": "MIA", "nba_model": "test"}


def _archive_bytes(rows):
    return json.dumps({"engine": "test-engine", "rows": rows}).encode()


def _dists_from_archive(arch_bytes):
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "evs", "nhl"), exist_ok=True)
        SH._write_local(td, f"evs/nba/{_ARCH_DAY}.json", arch_bytes)
        dists, _meta = S1.build_distributions(td)
    return dists


def _seeded_republish_store(v1_rows=None):
    """Fake store holding one NBA snapshot, the v1 archive, the v1 dists
    parquet, and a state whose shard holds the snapshot's rows derived
    under v1 -- the minimal production-shaped fixture for republication."""
    store = _FakeStore()
    if v1_rows is None:
        v1_rows = {"k1": _arch_row(15.2, 0.52)}
    arch_v1 = _archive_bytes(v1_rows)
    store.put(_ARCH_KEY, arch_v1)
    store.put(_snap_key("props_1230.json"), json.dumps(_payload()).encode())
    dists = _dists_from_archive(arch_v1)
    # fixture sanity: every v1 archive row survives the build (the
    # record-appears fixture passes v1_rows={} and expects zero)
    assert len(dists) == len(v1_rows)
    dist = IN._build_dist_dict(dists)
    ts = IN.snap_ts_of(_FEED, _DAY, "props_1230.json")
    q, cons, modal, goalie = IN.derive_snapshot("nba", _payload(), dist, ts=ts)
    assert len(q) == 2
    fp = {"nba": {_ARCH_DAY: hashlib.sha1(arch_v1).hexdigest()}, "nhl": {}}
    dfp12 = IN._dist_fp_hash(fp)[:12]
    dists_key = f"{IN.PREFIX}/dists_{dfp12}.parquet"
    store.put(dists_key, IN._df_to_bytes(dists))
    sha8 = IN._fnames_sha8(["props_1230.json"])
    skey = f"{IN.PREFIX}/shard_nba_{_DAY}_{dfp12}_{sha8}.parquet"
    store.put(skey, IN._df_to_bytes(q))
    store.put(IN._sidecar_key(skey, "cons"),
              IN._df_to_bytes(IN._sidecar_df(cons, IN._CONS_COLS, IN._empty_cons_df)))
    store.put(IN._sidecar_key(skey, "modal"),
              IN._df_to_bytes(IN._sidecar_df(modal, IN._MODAL_COLS, IN._empty_modal_df)))
    store.put(IN._sidecar_key(skey, "goalie"),
              IN._df_to_bytes(IN._sidecar_df(goalie, IN._GOALIE_COLS, IN._empty_goalie_df)))
    state = _mk_state(
        shards={f"{_FEED}|{_DAY}": {"key": skey, "fnames": ["props_1230.json"]}},
        watermark=ts.isoformat(), dist_fp=fp)
    state["dists_key"] = dists_key
    state["snap_counts"] = {"nba": 1, "nhl": 0}
    return store, state, dists_key


def test_republish_append_only_ingested():
    """Append-only republication: the republished archive adds a
    distribution record for a player with no scored rows in the frame.
    No scored row's resolution changes, so the change is ingested and
    the firing plans normally on the new distributions."""
    store, state, _dk = _seeded_republish_store()
    v2 = _archive_bytes({
        "k1": _arch_row(15.2, 0.52),
        "k2": _arch_row(10.0, 0.52, player="Other Player",
                        player_norm="other player", line=9.5),
    })
    assert len(_dists_from_archive(v2)) == 2
    store.put(_ARCH_KEY, v2)
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS, _NOW)
    assert isinstance(plan, dict), f"expected a plan, got {plan}"
    rep = plan["republish"]
    assert rep is not None and rep["mode"] == "ingest"
    assert rep["records_added"] == 1 and rep["records_changed"] == 0
    assert rep["affected_snapshots"] == []


def test_republish_value_change_marks_snapshot_for_rederive():
    """Value republication: the republished archive changes the projection
    behind a distribution record that scored rows in the frame resolve
    to. The record persists, so the change is ingestible by re-deriving
    the affected snapshot -- the plan names it for re-derivation."""
    store, state, _dk = _seeded_republish_store()
    v2 = _archive_bytes({"k1": _arch_row(15.9, 0.55)})
    assert len(_dists_from_archive(v2)) == 1
    store.put(_ARCH_KEY, v2)
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS, _NOW)
    assert isinstance(plan, dict), f"expected a plan, got {plan}"
    rep = plan["republish"]
    assert rep is not None and rep["mode"] == "rederive"
    assert rep["records_changed"] == 1
    assert rep["affected_snapshots"] == [("nba", _FEED, _DAY, "props_1230.json")]


def test_republish_scored_row_removed_falls_back():
    """Removal republication: the republished archive deletes the
    projection that scored rows resolve to -- the row is gone from the
    archive outright, not merely filtered out of the rebuilt
    distributions. Scored history removed is the fallback class."""
    store, state, _dk = _seeded_republish_store()
    store.put(_ARCH_KEY, _archive_bytes({}))
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS, _NOW)
    assert plan == ("fallback", "archive_changed")


def test_republish_filter_drop_rederived():
    """Line-move republication (the Dec 7 Tatum case): the projection is
    still published with the same mean and tip time, but its line moved
    so the recovered dispersion falls under the plausibility floor and
    the rebuilt distributions drop the record. The full path drops it
    too, and re-derivation reproduces that exactly, so the affected
    snapshot is marked for re-derivation instead of falling back."""
    store, state, _dk = _seeded_republish_store()
    v2 = _archive_bytes({"k1": _arch_row(15.2, 0.25, line=16.5)})
    assert len(_dists_from_archive(v2)) == 0  # dropped by the floor
    store.put(_ARCH_KEY, v2)
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS, _NOW)
    assert isinstance(plan, dict), f"expected a plan, got {plan}"
    rep = plan["republish"]
    assert rep is not None and rep["mode"] == "rederive"
    assert rep["records_removed"] == 1
    assert rep["affected_snapshots"] == [("nba", _FEED, _DAY, "props_1230.json")]


def test_republish_record_appears_rederived():
    """Appear republication: the frame's scored rows had no distribution
    under v1 (the archive carried no record for the player); the
    republication adds the record. The full path would now score the
    rows with it, so the snapshot is re-derived under the new
    distributions rather than falling back."""
    store, state, _dk = _seeded_republish_store(v1_rows={})
    v2 = _archive_bytes({"k1": _arch_row(15.2, 0.52)})
    assert len(_dists_from_archive(v2)) == 1
    store.put(_ARCH_KEY, v2)
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS, _NOW)
    assert isinstance(plan, dict), f"expected a plan, got {plan}"
    rep = plan["republish"]
    assert rep is not None and rep["mode"] == "rederive"
    assert rep["records_added"] == 1
    assert rep["affected_snapshots"] == [("nba", _FEED, _DAY, "props_1230.json")]


def test_republish_malformed_archive_falls_back():
    """Malformed republication: unparseable bytes, or a schema change
    (rows no longer an object), cannot be classified -- doubt falls back."""
    store, state, _dk = _seeded_republish_store()
    store.put(_ARCH_KEY, b"{not json")
    assert IN.validate_and_plan(store, state, _FRAME_DAYS, _NOW) == \
        ("fallback", "archive_changed")
    store2, state2, _dk2 = _seeded_republish_store()
    store2.put(_ARCH_KEY, json.dumps({"rows": [1, 2, 3]}).encode())
    assert IN.validate_and_plan(store2, state2, _FRAME_DAYS, _NOW) == \
        ("fallback", "archive_changed")


def test_republish_state_loss_falls_back():
    """State loss: the republication itself is append-only and safe, but
    the state's cached distributions object is gone, so there is no old
    side to compare against. Doubt falls back; nothing is ingested."""
    store, state, dists_key = _seeded_republish_store()
    v2 = _archive_bytes({
        "k1": _arch_row(15.2, 0.52),
        "k2": _arch_row(10.0, 0.52, player="Other Player",
                        player_norm="other player", line=9.5),
    })
    store.put(_ARCH_KEY, v2)
    del store.objs[dists_key]
    plan = IN.validate_and_plan(store, state, _FRAME_DAYS, _NOW)
    assert plan == ("fallback", "archive_changed")


def test_republish_rederive_end_to_end_parity(tmp_path):
    """End to end: after a value-change republication, the incremental
    firing re-derives the affected snapshot under the new distributions
    and its outputs match a full-path firing over the same inputs."""
    store, state, _dk = _seeded_republish_store()
    # bank the state blob so run_incremental can load it, and an mpg cache
    # so neither path needs the 68MB master for this fixture
    store.put(f"{IN.PREFIX}/state_20261206T173000Z.json.gz",
              gzip.compress(json.dumps(state, default=SH._json_default).encode()))
    cache = {"built_at": "2026-12-06T17:00:00Z", "mpg": []}
    store.put(f"{SH.PREFIX}/state/mpg_cache_2026120617.json.gz",
              gzip.compress(json.dumps(cache).encode()))
    v2 = _archive_bytes({"k1": _arch_row(15.9, 0.55)})
    store.put(_ARCH_KEY, v2)

    summary = IN.run_incremental(store, _NOW)
    assert summary is not None and "incr_fallback" not in summary
    assert summary["incr"]["republish"]["mode"] == "rederive"
    assert summary["incr"]["republish"]["snapshots_rederived"] == 1

    # Reference: the same source bank through the full path (no state ->
    # SH.run takes the full reprocess, exactly as a production reseed).
    from ev.novig.shadow_bank import DirStore
    ref = DirStore(str(tmp_path))
    for key, data in store.objs.items():
        if key.startswith((f"{IN.PREFIX}/", f"{SH.PREFIX}/chunks")):
            continue  # source banks only; the reference builds its own state
        ref.put(key, data)
    ref_summary = SH.run(ref, _NOW)

    assert summary["quote_rows"] == ref_summary["quote_rows"] == 2
    assert summary["candidates_primary_delta"] == \
        ref_summary["candidates_primary_delta"]
    assert summary["funnel_primary_delta"] == ref_summary["funnel_primary_delta"]
    assert summary["banked_new"] == ref_summary["banked_new"]

    # The carried shard now derives under the NEW distribution (mu 15.9),
    # identical to the full path's reseeded shard.
    def shard_mu(st):
        loaded = IN.load_state(st)
        assert loaded is not None
        skey = loaded["shards"][f"{_FEED}|{_DAY}"]["key"]
        return float(IN._bytes_to_df(st.read(skey))["mu"].iloc[0])

    assert shard_mu(store) == shard_mu(ref) == 15.9
    new_fp = {"nba": {_ARCH_DAY: hashlib.sha1(v2).hexdigest()}, "nhl": {}}
    assert IN.load_state(store)["dist_fp"] == new_fp
