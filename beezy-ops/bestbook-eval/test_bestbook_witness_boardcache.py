"""OPS-140: the witness board survives a restart via the persisted cache.

Covers load_board_cache (round-trip restore + position rewind, stale
cache ignored, rotated-segment cache ignored, corrupt cache ignored)
and maybe_save_board_cache (cadence, empty-board skip), plus the
end-to-end property the Dec 8 stall broke: after a cache load, a price
for a held line is emitted, while a price for a line the board never
held is still dropped (the cache is what prevents that drop in
production — the drop itself is unchanged behaviour).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bestbook_query as bq  # noqa: E402
import bestbook_witness as bw  # noqa: E402


class Sink:
    def __init__(self):
        self.rows = []

    def write(self, s):
        self.rows.append(json.loads(s))
        return len(s)

    def flush(self):
        pass


def make_witness(by_bb=None):
    w = bw.Witness.__new__(bw.Witness)
    w.state = bq.BoardState()
    w.pos = None
    w.emitted = 0
    w.emitted_nba = 0
    w.seq_resets = 0
    w.resyncs = 0
    w.last_seq = None
    w.started = time.time()
    w.last_state_write = 0.0
    w.last_board_save = w.started
    w.board_cache_saved_utc = None
    w.by_bb = by_bb or {}
    w._tk_cache = {}
    w._parse_cache = {}
    w._tmpl_cache = {}
    w.stamp_parse_misses = 0
    w.out_all = Sink()
    w.out_nba = Sink()
    return w


def line_for(event, mtype="player_rebounds", player="some player",
             line=5.5, prices=None):
    return {"id": f"{event}/{mtype}/full/{player}/{line}",
            "event": event, "type": mtype, "period": "full",
            "team": None,
            "player": {"id": player}, "line": line,
            "prices": prices if prices is not None else []}


PRICE = {"book": "dk", "side": "yes", "prob": 0.52, "american": -108,
         "decimal": 1.926, "size": None, "fee": None, "book_ts": 1}


def _write_cache(tmp_path, lines, pos):
    cache = tmp_path / "bestbook_state_cache.json"
    with open(cache, "w") as f:
        json.dump({"pos": pos, "live": True, "seq": 1,
                   "built_utc": "2026-12-08T20:00:00+00:00",
                   "lines": lines}, f)
    return str(cache)


# ------------------------------------------------------------ load
def test_cache_roundtrip_restores_board_and_rewinds_pos(tmp_path,
                                                        monkeypatch):
    cache = _write_cache(
        tmp_path,
        {"nba:2026-12-08-BOS-ATL/player_rebounds/full/x/5.5":
         line_for("nba:2026-12-08-BOS-ATL", prices=[dict(PRICE)])},
        {"key": "LIVE", "offset": 1000, "records": 500})
    monkeypatch.setattr(bq, "CACHE_PATH", cache)
    w = make_witness()
    # The saved witness position is AHEAD of the cache: the cache lags
    # by up to one save interval, and loading rewinds to it.
    w.pos = {"key": "LIVE", "offset": 2000, "records": 600}
    w.load_board_cache()
    assert len(w.state.lines) == 1
    assert w.pos == {"key": "LIVE", "offset": 1000, "records": 500}


def test_stale_cache_ignored(tmp_path, monkeypatch):
    cache = _write_cache(
        tmp_path,
        {"nba:2026-12-08-BOS-ATL/player_rebounds/full/x/5.5":
         line_for("nba:2026-12-08-BOS-ATL")},
        {"key": "LIVE", "offset": 1000, "records": 500})
    old = time.time() - 2 * 3600
    os.utime(cache, (old, old))
    monkeypatch.setattr(bq, "CACHE_PATH", cache)
    w = make_witness()
    w.pos = {"key": "LIVE", "offset": 2000, "records": 600}
    w.load_board_cache()
    assert w.state.lines == {}
    assert w.pos == {"key": "LIVE", "offset": 2000, "records": 600}


def test_rotated_segment_cache_ignored(tmp_path, monkeypatch):
    cache = _write_cache(
        tmp_path,
        {"nba:2026-12-08-BOS-ATL/player_rebounds/full/x/5.5":
         line_for("nba:2026-12-08-BOS-ATL")},
        {"key": "bestbook_stream_seg9999.jsonl", "offset": 0,
         "records": 1})
    monkeypatch.setattr(bq, "CACHE_PATH", cache)
    monkeypatch.setattr(bq, "tape_files", lambda: [
        ("LIVE", "/x/bestbook_stream.jsonl", False),
        ("bestbook_stream_seg1988.jsonl", "/x/seg1988.jsonl.gz", True)])
    w = make_witness()
    w.pos = {"key": "LIVE", "offset": 2000, "records": 600}
    w.load_board_cache()
    assert w.state.lines == {}
    assert w.pos == {"key": "LIVE", "offset": 2000, "records": 600}


def test_corrupt_cache_ignored(tmp_path, monkeypatch):
    cache = tmp_path / "bestbook_state_cache.json"
    cache.write_text("{not json")
    monkeypatch.setattr(bq, "CACHE_PATH", str(cache))
    w = make_witness()
    w.pos = {"key": "LIVE", "offset": 2000, "records": 600}
    w.load_board_cache()  # must not raise
    assert w.state.lines == {}
    assert w.pos == {"key": "LIVE", "offset": 2000, "records": 600}


def test_missing_cache_is_old_behaviour(tmp_path, monkeypatch):
    monkeypatch.setattr(bq, "CACHE_PATH",
                        str(tmp_path / "does-not-exist.json"))
    w = make_witness()
    w.pos = {"key": "LIVE", "offset": 2000, "records": 600}
    w.load_board_cache()  # must not raise
    assert w.state.lines == {}
    assert w.pos == {"key": "LIVE", "offset": 2000, "records": 600}


# ------------------------------------------------------------ save
def test_save_cadence_and_empty_board_skip(tmp_path, monkeypatch):
    cache = str(tmp_path / "bestbook_state_cache.json")
    monkeypatch.setattr(bq, "CACHE_PATH", cache)
    w = make_witness()
    w.pos = {"key": "LIVE", "offset": 1000, "records": 500}
    # Empty board: never saved.
    w.last_board_save = 0.0
    w.maybe_save_board_cache()
    assert not os.path.exists(cache)
    # Non-empty board, inside the cadence: not saved.
    w.state.lines = {"l1": line_for("nba:2026-12-08-BOS-ATL")}
    w.last_board_save = time.time()
    w.maybe_save_board_cache()
    assert not os.path.exists(cache)
    # Past the cadence: saved, with the witness position attached.
    w.last_board_save = time.time() - 901
    w.maybe_save_board_cache()
    assert os.path.exists(cache)
    with open(cache) as f:
        c = json.load(f)
    assert c["pos"] == {"key": "LIVE", "offset": 1000, "records": 500}
    assert "l1" in c["lines"]
    assert w.board_cache_saved_utc is not None


def test_write_state_persists_cache_stamp(tmp_path, monkeypatch):
    cache = str(tmp_path / "bestbook_state_cache.json")
    state = str(tmp_path / "bestbook_witness_state.json")
    monkeypatch.setattr(bq, "CACHE_PATH", cache)
    monkeypatch.setattr(bw, "STATE_PATH", state)
    monkeypatch.setattr(bw, "OUT_ALL", str(tmp_path / "all.jsonl"))
    monkeypatch.setattr(bw, "OUT_NBA", str(tmp_path / "nba.jsonl"))
    w = make_witness()
    w.pos = {"key": "LIVE", "offset": 1000, "records": 500}
    w.state.lines = {"l1": line_for("nba:2026-12-08-BOS-ATL")}
    w.last_board_save = time.time() - 901
    w.write_state()
    with open(state) as f:
        s = json.load(f)
    assert s["lines_in_state"] == 1
    assert s["board_cache_saved_utc"] is not None
    assert os.path.exists(cache)


# ------------------------------------------------------------ emit
def test_cached_line_emits_unknown_line_still_drops(tmp_path, monkeypatch):
    cache = _write_cache(
        tmp_path,
        {"nba:2026-12-08-BOS-ATL/player_rebounds/full/x/5.5":
         line_for("nba:2026-12-08-BOS-ATL", player="x",
                  prices=[dict(PRICE)])},
        {"key": "LIVE", "offset": 1000, "records": 500})
    monkeypatch.setattr(bq, "CACHE_PATH", cache)
    # The game stamp's parse path needs bestbook_query._desk, which
    # the repo's bestbook_query.py predates (workspace OPS-61 state);
    # this test is about the cache/emit rule, not the stamp, so stub
    # the parse.
    monkeypatch.setattr(bw, "parse_game_code", lambda e: "BOSATL")
    w = make_witness()
    w.load_board_cache()
    assert len(w.state.lines) == 1
    changed = dict(PRICE, prob=0.53, american=-112, decimal=1.893)
    rec = {"recv_t": 1796766000.0, "recv_utc": "2026-12-08T21:00:00+00:00",
           "msg": {"type": "update",
                   "lines": [],
                   "prices": [dict(changed,
                                   line="nba:2026-12-08-BOS-ATL/"
                                   "player_rebounds/full/x/5.5")]}}
    w.process(rec)
    assert len(w.out_all.rows) == 1
    assert w.out_all.rows[0]["prob"] == 0.53
    # A price for a line the board never held is still dropped: the
    # cache is the fix, not a change to the drop rule.
    rec2 = {"recv_t": 1796766001.0, "recv_utc": "2026-12-08T21:00:01+00:00",
            "msg": {"type": "update",
                    "lines": [],
                    "prices": [dict(PRICE,
                                    line="nba:2026-12-08-BOS-ATL/"
                                    "player_rebounds/full/unknown/5.5")]}}
    w.process(rec2)
    assert len(w.out_all.rows) == 1
