"""Tests for TapeConsensus external_poll_only + TapeSnapshotService."""

from __future__ import annotations

import json
import os
import stat
import time

from consensus_tape import TapeConsensus, TapeSnapshotService

NOW = 1798667000.0
EV = "nba:2026-12-30-BOS-CHI"
EV_COMP = "nba:2026-12-30-CLE-WAS"

DIRECT_TK = "KXNBAGAME-26DEC30BOSCHI-BOS"
COMP_A_TK = "KXNBAGAME-26DEC30CLEWAS-CLE"
COMP_B_TK = "KXNBAGAME-26DEC30CLEWAS-WAS"
PROP_TK = "KXNBAPTS-26DEC30BOSCHI-BOSJTATUM0-25"


def _jsonl(rows: list[dict]) -> str:
    return "".join(json.dumps(r) + "\n" for r in rows)


def _fixture_rows(ts: float = NOW) -> list[dict]:
    rows: list[dict] = []
    # Direct two-sided moneyline leg
    for book, p in (("dk", 0.62), ("fd", 0.64), ("mgm", 0.63)):
        rows.append({
            "tk": DIRECT_TK, "book": book, "side": "yes", "prob": p, "t": ts,
            "bb_event": EV, "period": "full", "removed": False, "is_placeholder_cap": False,
        })
        rows.append({
            "tk": DIRECT_TK, "book": book, "side": "no", "prob": 1.0 - p, "t": ts,
            "bb_event": EV, "period": "full", "removed": False, "is_placeholder_cap": False,
        })
    # Complement-paired winner legs (away yes, home no)
    for book, pa in (("dk", 0.40), ("fd", 0.42), ("mgm", 0.41)):
        rows.append({
            "tk": COMP_A_TK, "book": book, "side": "yes", "prob": pa, "t": ts + 1.0,
            "bb_event": EV_COMP, "period": "full", "removed": False, "is_placeholder_cap": False,
        })
        rows.append({
            "tk": COMP_B_TK, "book": book, "side": "no", "prob": 1.0 - pa, "t": ts + 1.0,
            "bb_event": EV_COMP, "period": "full", "removed": False, "is_placeholder_cap": False,
        })
    # Tickerless player-prop leg (resolved via keying join)
    for book, p in (("dk", 0.55), ("fd", 0.57), ("mgm", 0.56)):
        rows.append({
            "tk": None, "book": book, "side": "yes", "prob": p, "t": ts + 2.0,
            "bb_event": EV, "market": "player_points", "period": "full",
            "player": "Jayson Tatum", "line": 24.5,
            "removed": False, "is_placeholder_cap": False,
        })
        rows.append({
            "tk": None, "book": book, "side": "no", "prob": 1.0 - p, "t": ts + 2.0,
            "bb_event": EV, "market": "player_points", "period": "full",
            "player": "Jayson Tatum", "line": 24.5,
            "removed": False, "is_placeholder_cap": False,
        })
    return rows


def test_lookups_before_poll_unresolved(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_fixture_rows()), encoding="utf-8")

    svc = TapeSnapshotService(str(tape_path), catalog_path=None)
    assert svc.head_ts() == 0.0
    for tk in (DIRECT_TK, COMP_A_TK, COMP_B_TK, PROP_TK):
        assert svc.leg(tk) is None
        assert svc.leg_detail(tk) is None


def test_caught_up_matches_direct_tape_consensus(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_fixture_rows()), encoding="utf-8")

    ref = TapeConsensus(str(tape_path), catalog_path=None)
    svc = TapeSnapshotService(str(tape_path), catalog_path=None)
    head = svc.caught_up()
    assert head == NOW + 2.0
    assert svc.head_ts() == NOW + 2.0

    for tk in (DIRECT_TK, COMP_A_TK, COMP_B_TK, PROP_TK):
        assert svc.leg(tk) is not None
        assert svc.leg(tk) == ref.leg(tk)
        assert svc.leg_detail(tk) == ref.leg_detail(tk)


def test_background_poller_sees_appended_lines(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_fixture_rows(NOW)), encoding="utf-8")

    svc = TapeSnapshotService(str(tape_path), poll_interval_s=0.05, catalog_path=None)
    try:
        svc.caught_up()
        svc.start()
        new_tk = "KXNBAGAME-26DEC30BOSCHI-CHI"
        assert svc.leg(new_tk) is None

        appended = []
        for book, p in (("dk", 0.35), ("fd", 0.37), ("mgm", 0.36)):
            appended.append({
                "tk": new_tk, "book": book, "side": "yes", "prob": p, "t": NOW + 10.0,
                "bb_event": EV, "period": "full", "removed": False, "is_placeholder_cap": False,
            })
            appended.append({
                "tk": new_tk, "book": book, "side": "no", "prob": 1.0 - p, "t": NOW + 10.0,
                "bb_event": EV, "period": "full", "removed": False, "is_placeholder_cap": False,
            })
        with open(tape_path, "a", encoding="utf-8") as fh:
            fh.write(_jsonl(appended))

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and svc.leg(new_tk) is None:
            time.sleep(0.05)

        res = svc.leg_detail(new_tk)
        assert res is not None
        assert res[1] == NOW + 10.0
        assert res[3] == 3
        assert svc.head_ts() == NOW + 10.0
    finally:
        svc.stop()


def test_external_poll_only_lookups_perform_zero_file_reads(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_fixture_rows()), encoding="utf-8")

    svc = TapeSnapshotService(str(tape_path), catalog_path=None)
    svc.caught_up()
    expected = {tk: svc.leg_detail(tk) for tk in (DIRECT_TK, COMP_A_TK, COMP_B_TK, PROP_TK)}
    assert all(v is not None for v in expected.values())

    orig_mode = stat.S_IMODE(os.stat(tape_path).st_mode)
    os.chmod(tape_path, 0)
    try:
        # Lookups answer strictly from in-memory state with no file reads
        for tk, exp in expected.items():
            assert svc.leg_detail(tk) == exp
            assert svc.leg(tk) == (exp[0], exp[1], exp[2])
        assert svc.leg("KXNBAGAME-26DEC30MISSING-XYZ") is None
        assert svc.leg_detail("KXNBAGAME-26DEC30MISSING-XYZ") is None
    finally:
        os.chmod(tape_path, orig_mode)
