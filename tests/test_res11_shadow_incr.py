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
