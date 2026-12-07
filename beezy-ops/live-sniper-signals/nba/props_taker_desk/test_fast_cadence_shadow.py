"""Tests for fast_cadence_shadow.py (OPS-87 Trim 1).

Cover the three things the shadow changes and the one thing it
must never do:
  - touches are stamped per fetch, not at poll start;
  - tape rows are written on change + the shadow heartbeat only;
  - fetch failures are counted, not fatal;
  - shadow output paths are disjoint from every live desk path.
Decision logic itself is desk.py's and is not retested here.
"""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import desk as desk_mod  # noqa: E402
import fast_cadence_shadow as FCS  # noqa: E402

OB = {"yes_dollars": [["0.40", "10"]], "no_dollars": [["0.55", "12"]]}


def _bare_desk(tmp_path, heartbeat_s=25.0):
    d = object.__new__(FCS.FastCadenceDesk)
    d.markets_cache = {}
    d.last_book = {}
    d.probs = {}
    d.prob_source = {}
    d.heartbeat_s = heartbeat_s
    d.workers = 4
    d._tls = threading.local()
    d.round_stats = {}
    d._games_cache = None
    markets = {
        "EV1": [
            {"ticker": "TK_FAST", "floor_strike": 5.5,
             "yes_sub_title": "Fast Player: 5+", "status": "active"},
            {"ticker": "TK_SLOW", "floor_strike": 7.5,
             "yes_sub_title": "Slow Player: 7+", "status": "active"},
        ]
    }
    d.markets_for = lambda ev: markets[ev]
    return d


def _patch_fetch(monkeypatch, tmp_path, delays=None, fail=()):
    delays = delays or {}

    def fake_fetch(sess, ticker):
        time.sleep(delays.get(ticker, 0.0))
        if ticker in fail:
            return None
        return OB

    monkeypatch.setattr(desk_mod, "fetch_orderbook", fake_fetch)
    books = tmp_path / "books.jsonl"
    monkeypatch.setattr(desk_mod, "BOOKS_PATH", books)
    return books


def test_touches_stamped_per_fetch(tmp_path, monkeypatch):
    books = _patch_fetch(monkeypatch, tmp_path,
                         delays={"TK_FAST": 0.02, "TK_SLOW": 0.30})
    d = _bare_desk(tmp_path)
    t0 = time.time()
    touches = d.poll_books({"EV1": "GAME1"})
    assert set(touches) == {"TK_FAST", "TK_SLOW"}
    # The slow ticker's stamp is its own completion time, clearly
    # later than the fast ticker's — under the live poll both would
    # carry the same poll-start stamp.
    assert touches["TK_SLOW"]["t"] - touches["TK_FAST"]["t"] > 0.15
    assert touches["TK_FAST"]["t"] >= t0
    rows = [json.loads(l) for l in open(books)]
    assert {r["tk"] for r in rows} == {"TK_FAST", "TK_SLOW"}
    by_tk = {r["tk"]: r for r in rows}
    assert by_tk["TK_SLOW"]["t"] == touches["TK_SLOW"]["t"]


def test_tape_change_and_heartbeat(tmp_path, monkeypatch):
    books = _patch_fetch(monkeypatch, tmp_path)
    d = _bare_desk(tmp_path, heartbeat_s=25.0)
    d.poll_books({"EV1": "GAME1"})
    assert len(open(books).readlines()) == 2
    # Unchanged books, heartbeat not reached: no new rows.
    d.poll_books({"EV1": "GAME1"})
    assert len(open(books).readlines()) == 2
    # Age one ticker past the heartbeat: exactly one heartbeat row.
    d.last_book["TK_FAST"]["t"] -= 26.0
    d.poll_books({"EV1": "GAME1"})
    rows = [json.loads(l) for l in open(books)]
    assert len(rows) == 3
    assert rows[-1]["tk"] == "TK_FAST"


def test_fetch_failure_counted_not_fatal(tmp_path, monkeypatch):
    _patch_fetch(monkeypatch, tmp_path, fail={"TK_SLOW"})
    d = _bare_desk(tmp_path)
    touches = d.poll_books({"EV1": "GAME1"})
    assert set(touches) == {"TK_FAST"}
    assert d.round_stats["failures"] == 1
    assert d.round_stats["fetched"] == 1


def test_shadow_paths_isolated_from_live():
    paths = FCS.shadow_paths()
    live = {desk_mod.BOOKS_PATH, desk_mod.DECISIONS_PATH,
            desk_mod.STATE_PATH, desk_mod.LOG_PATH}
    for p in paths.values():
        assert FCS.SHADOW_DIR in p.parents or p == FCS.SHADOW_DIR
        assert p not in live


def test_maybe_build_probs_is_load_only(tmp_path, monkeypatch):
    d = _bare_desk(tmp_path)
    calls = []
    d._load_live_model_probs = lambda day: calls.append(("live", day)) or False
    d._load_bridge_probs = lambda day: calls.append(("bridge", day)) or False
    # A day with no validated probs file on disk: the live desk
    # would try to generate/build here; the shadow only loads.
    d.maybe_build_probs({"2099-01-01"})
    assert calls == [("live", "2099-01-01"), ("bridge", "2099-01-01")]
    assert d.probs == {}
