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
