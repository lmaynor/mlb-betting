"""Tests for consensus_tape.TapeConsensus (tmp JSONL fixtures, no network)."""

from __future__ import annotations

import json
import os

import pytest

import candidate as cand
from consensus_tape import TapeConsensus


def _row(
    tk: str | None,
    book: str,
    side: str,
    prob: float,
    t: float,
    *,
    bb_event: str = "nba:2026-12-23-CHI-MIA",
    period: str = "full",
    removed: bool = False,
    is_placeholder_cap: bool = False,
    player: str | None = None,
) -> dict:
    return {
        "tk": tk,
        "book": book,
        "side": side,
        "prob": prob,
        "t": t,
        "ingest_ts": t,
        "bb_event": bb_event,
        "period": period,
        "removed": removed,
        "is_placeholder_cap": is_placeholder_cap,
        "player": player,
    }


def _write_rows(path, rows, mode="w"):
    with open(path, mode, encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def test_devig_median_and_source_ts(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    # Hand computation:
    #   dk:  yes=0.60, no=0.45 -> 0.60 / 1.05 = 0.5714285714... (max t = 101.0)
    #   fd:  yes=0.50, no=0.50 -> 0.50 / 1.00 = 0.5000000000    (max t = 104.0)
    #   mgm: yes=0.66, no=0.44 -> 0.66 / 1.10 = 0.6000000000    (max t = 102.5)
    #   median([0.5, 0.57142857..., 0.6]) = 0.60 / 1.05
    #   source_ts = max(101.0, 104.0, 102.5) = 104.0
    rows = [
        _row("TK1", "dk", "yes", 0.60, 100.0, player="jayson tatum"),
        _row("TK1", "dk", "no", 0.45, 101.0, player="jayson tatum"),
        _row("TK1", "fd", "yes", 0.50, 104.0),
        _row("TK1", "fd", "no", 0.50, 103.0),
        _row("TK1", "mgm", "yes", 0.66, 102.0),
        _row("TK1", "mgm", "no", 0.44, 102.5),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))
    p_yes, source_ts, bb_event = tc.leg("TK1")
    assert p_yes == pytest.approx(0.60 / 1.05, abs=1e-12)
    assert source_ts == pytest.approx(104.0)
    assert bb_event == "nba:2026-12-23-CHI-MIA"
    assert tc.player_for("TK1") == "jayson tatum"


def test_exclusions_kalshi_consensus_open_placeholder_onesided_removed(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    rows = [
        # Excluded books (must never contribute):
        _row("TK", "kalshi", "yes", 0.90, 200.0),
        _row("TK", "kalshi", "no", 0.10, 200.0),
        _row("TK", "consensus", "yes", 0.90, 200.0),
        _row("TK", "consensus", "no", 0.10, 200.0),
        _row("TK", "open", "yes", 0.90, 200.0),
        _row("TK", "open", "no", 0.10, 200.0),
        # Placeholder cap excluded:
        _row("TK", "ub", "yes", 0.80, 200.0, is_placeholder_cap=True),
        _row("TK", "ub", "no", 0.25, 200.0),
        # One-sided excluded:
        _row("TK", "brs", "yes", 0.80, 200.0),
        # Non-full period excluded:
        _row("TK", "bov", "yes", 0.80, 200.0, period="1h"),
        _row("TK", "bov", "no", 0.20, 200.0, period="1h"),
        # Only one valid book -> must return None (< 2 contributing books):
        _row("TK", "dk", "yes", 0.50, 100.0),
        _row("TK", "dk", "no", 0.50, 100.0),
        # Second book gets removed on a later row -> still only 1 valid book:
        _row("TK", "fd", "yes", 0.60, 101.0),
        _row("TK", "fd", "no", 0.40, 101.0),
        _row("TK", "fd", "yes", 0.60, 102.0, removed=True),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))
    assert tc.leg("TK") is None

    # Restore fd via incremental poll -> now 2 valid books (dk=0.5, fd=0.6) -> median 0.55
    _write_rows(tape_path, [_row("TK", "fd", "yes", 0.60, 105.0)], mode="a")
    assert tc.poll() == 1
    p_yes, source_ts, _ev = tc.leg("TK")
    assert p_yes == pytest.approx(0.55, abs=1e-12)
    assert source_ts == pytest.approx(105.0)


def test_poll_incremental_and_rotation_truncation(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_rows(tape_path, [
        _row("A", "dk", "yes", 0.50, 10.0),
        _row("A", "dk", "no", 0.50, 10.0),
    ])
    tc = TapeConsensus(str(tape_path))
    assert tc.leg("A") is None
    assert tc.poll() == 0

    # Append second book; poll picks up only new bytes.
    _write_rows(tape_path, [
        _row("A", "fd", "yes", 0.60, 11.0),
        _row("A", "fd", "no", 0.40, 11.0),
    ], mode="a")
    assert tc.poll() == 2
    assert tc.leg("A")[0] == pytest.approx(0.55)

    # Rotate to a strictly shorter new segment containing only ticker B.
    # Rotation is simulated the way the producer does it -- a new file
    # atomically replacing the old (inode change). An in-place rewrite of
    # the same file is a different event with different semantics; see
    # test_poll_in_place_rewrite_resets_state below.
    rotated = tmp_path / "tape.rotated"
    _write_rows(rotated, [
        _row("B", "dk", "yes", 0.40, 20.0),
        _row("B", "dk", "no", 0.60, 20.0),
    ], mode="w")
    os.replace(rotated, tape_path)
    assert tc.poll() == 2
    # Behavior change (Dec 26, 2026, OPS-226 tape-keying build): rotation now
    # CARRIES state across the boundary instead of resetting it. The old
    # assertion `tc.leg("A") is None` encoded the reset, which unmapped every
    # slow-printing pregame ticker at each tape rotation (inventory row 4).
    # A survives the rotation with its pre-rotation consensus intact.
    assert tc.leg("A")[0] == pytest.approx(0.55)
    assert tc.leg("B") is None
    _write_rows(tape_path, [
        _row("B", "fd", "yes", 0.40, 21.0),
        _row("B", "fd", "no", 0.60, 21.0),
    ], mode="a")
    assert tc.poll() == 2
    assert tc.leg("B") == pytest.approx((0.40, 21.0, "nba:2026-12-23-CHI-MIA"))


def test_poll_in_place_rewrite_resets_state(tmp_path):
    """Gate-integrity audit decision item 3 (Dec 26, 2026): a shorter
    in-place rewrite of the same file silently mixed tape state -- the
    reader kept returning the pre-rewrite consensus, including a book the
    new file no longer contains. An in-place shrink is a content
    replacement, not a rotation: state resets and only the replacement's
    rows price. (Genuine rotation -- a new file replacing the old --
    still carries state; see the two tests above and below.)"""
    tape_path = tmp_path / "tape.jsonl"
    _write_rows(tape_path, [
        _row("A", "dk", "yes", 0.50, 10.0),
        _row("A", "dk", "no", 0.50, 10.0),
        _row("A", "fd", "yes", 0.60, 10.0),
        _row("A", "fd", "no", 0.40, 10.0),
        # Filler tickers so the original file is strictly longer in bytes
        # than the rewrite below (the shrink is what marks a replacement).
        _row("C", "dk", "yes", 0.50, 10.0),
        _row("C", "dk", "no", 0.50, 10.0),
        _row("C", "fd", "yes", 0.50, 10.0),
        _row("C", "fd", "no", 0.50, 10.0),
        _row("D", "dk", "yes", 0.50, 10.0),
        _row("D", "dk", "no", 0.50, 10.0),
        _row("D", "fd", "yes", 0.50, 10.0),
        _row("D", "fd", "no", 0.50, 10.0),
    ])
    tc = TapeConsensus(str(tape_path))
    assert tc.leg("A") is not None

    # Rewrite the SAME file in place, strictly shorter: A now has only the
    # dk book (the fd book is gone from the file), plus a complete B.
    _write_rows(tape_path, [
        _row("A", "dk", "yes", 0.70, 20.0),
        _row("A", "dk", "no", 0.30, 20.0),
        _row("B", "dk", "yes", 0.40, 20.0),
        _row("B", "dk", "no", 0.60, 20.0),
        _row("B", "fd", "yes", 0.40, 20.0),
        _row("B", "fd", "no", 0.60, 20.0),
    ], mode="w")
    assert tc.poll() == 6
    # A has one book in the replacement file: no consensus. Pre-fix, the
    # carried fd rows still produced the old two-book consensus.
    assert tc.leg("A") is None
    assert tc.leg("B") == pytest.approx((0.40, 20.0, "nba:2026-12-23-CHI-MIA"))


def test_poll_survives_inode_replacement_even_if_larger(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_rows(tape_path, [
        _row("A", "dk", "yes", 0.50, 10.0),
        _row("A", "dk", "no", 0.50, 10.0),
        _row("A", "fd", "yes", 0.50, 10.0),
        _row("A", "fd", "no", 0.50, 10.0),
    ])
    tc = TapeConsensus(str(tape_path))
    assert tc.leg("A") is not None

    new_path = tmp_path / "tape.new"
    _write_rows(new_path, [
        _row("C", "dk", "yes", 0.30, 30.0),
        _row("C", "dk", "no", 0.70, 30.0),
        _row("C", "fd", "yes", 0.30, 31.0),
        _row("C", "fd", "no", 0.70, 31.0),
        _row("D", "dk", "yes", 0.70, 32.0),
        _row("D", "dk", "no", 0.30, 32.0),
    ])
    os.replace(new_path, tape_path)
    tc.poll()
    # Behavior change (Dec 26, 2026, OPS-226 tape-keying build): inode
    # replacement no longer resets state; A's rows carry over the rotation
    # (see test_poll_incremental_and_rotation_truncation). The old assertion
    # `tc.leg("A") is None` encoded the reset behavior.
    assert tc.leg("A") == pytest.approx((0.5, 10.0, "nba:2026-12-23-CHI-MIA"))
    assert tc.leg("C")[0] == pytest.approx(0.30)


def test_fair_no_for_legs_matches_frozen_candidate(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_rows(tape_path, [
        _row("L1", "dk", "yes", 0.50, 10.0),
        _row("L1", "dk", "no", 0.50, 10.0),
        _row("L1", "fd", "yes", 0.50, 10.0),
        _row("L1", "fd", "no", 0.50, 10.0),
        _row("L2", "dk", "yes", 0.40, 10.0),
        _row("L2", "dk", "no", 0.60, 10.0),
        _row("L2", "fd", "yes", 0.40, 10.0),
        _row("L2", "fd", "no", 0.60, 10.0),
    ])
    tc = TapeConsensus(str(tape_path))
    expected = cand.consensus_no_fair([
        cand.LegInput("L1", "yes", "nba", "", 0.50, 10.0, 0.0),
        cand.LegInput("L2", "no", "nba", "", 0.40, 10.0, 0.0),
    ])
    assert tc.fair_no_for_legs([("L1", "yes"), ("L2", "no")]) == pytest.approx(expected)
    assert tc.fair_no_for_legs([("L1", "yes"), ("MISSING", "no")]) is None


def test_dfs_books_and_bad_overround_pairs_excluded(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    rows = [
        # DFS / pick'em books with both sides present and healthy sums must NOT contribute:
        _row("TK", "dkp", "yes", 0.90, 200.0),
        _row("TK", "dkp", "no", 0.12, 200.0),
        _row("TK", "fliff", "yes", 0.90, 200.0),
        _row("TK", "fliff", "no", 0.12, 200.0),
        # Broken / placeholder overround pairs must NOT contribute:
        _row("TK", "ub", "yes", 0.65, 200.0),      # sum = 1.30 (> 1.15)
        _row("TK", "ub", "no", 0.65, 200.0),
        _row("TK", "bov", "yes", 0.40, 200.0),     # sum = 0.80 (< 0.90)
        _row("TK", "bov", "no", 0.40, 200.0),
        # Two genuine sportsbooks (dk=0.50, fd=0.60 -> median 0.55, source_ts=102.0):
        _row("TK", "dk", "yes", 0.50, 100.0),
        _row("TK", "dk", "no", 0.50, 100.0),
        _row("TK", "fd", "yes", 0.60, 102.0),
        _row("TK", "fd", "no", 0.40, 101.0),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))
    p_yes, source_ts, _ev = tc.leg("TK")
    assert p_yes == pytest.approx(0.55, abs=1e-12)
    assert source_ts == pytest.approx(102.0)


def test_complement_pairing_moneyline_yes_yes(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    ev = "nba:2026-12-23-CLE-WAS"
    tk_cle = "KXNBAGAME-26DEC23CLEWAS-CLE"
    tk_was = "KXNBAGAME-26DEC23CLEWAS-WAS"
    # Hand computation for CLE (complement WAS):
    #   dk:  0.60 / (0.60 + 0.45) = 0.60 / 1.05 = 0.5714285714... (t = max(100, 102) = 102)
    #   fd:  0.50 / (0.50 + 0.50) = 0.5000000000                  (t = max(105, 101) = 105)
    #   mgm: 0.66 / (0.66 + 0.44) = 0.6000000000                  (t = max(103, 104) = 104)
    #   median(CLE) = 0.60 / 1.05, median(WAS) = 1 - 0.60 / 1.05 = 0.45 / 1.05
    #   source_ts = max(102, 105, 104) = 105.0
    rows = [
        _row(tk_cle, "dk", "yes", 0.60, 100.0, bb_event=ev),
        _row(tk_was, "dk", "yes", 0.45, 102.0, bb_event=ev),
        _row(tk_cle, "fd", "yes", 0.50, 105.0, bb_event=ev),
        _row(tk_was, "fd", "yes", 0.50, 101.0, bb_event=ev),
        _row(tk_cle, "mgm", "yes", 0.66, 103.0, bb_event=ev),
        _row(tk_was, "mgm", "yes", 0.44, 104.0, bb_event=ev),
        # Book quoting yes on T only -> must NOT contribute:
        _row(tk_cle, "brs", "yes", 0.90, 200.0, bb_event=ev),
        # Book with placeholder yes on complement -> must NOT contribute:
        _row(tk_cle, "ub", "yes", 0.90, 200.0, bb_event=ev),
        _row(tk_was, "ub", "yes", 0.12, 200.0, bb_event=ev, is_placeholder_cap=True),
        # Book with placeholder yes on T -> must NOT contribute:
        _row(tk_cle, "bov", "yes", 0.90, 200.0, bb_event=ev, is_placeholder_cap=True),
        _row(tk_was, "bov", "yes", 0.12, 200.0, bb_event=ev),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))

    cle_p, cle_ts, cle_ev = tc.leg(tk_cle)
    was_p, was_ts, was_ev = tc.leg(tk_was)
    assert cle_p == pytest.approx(0.60 / 1.05, abs=1e-12)
    assert was_p == pytest.approx(1.0 - cle_p, abs=1e-12)
    assert cle_ts == pytest.approx(105.0)
    assert was_ts == pytest.approx(105.0)
    assert cle_ev == ev
    assert was_ev == ev


def test_complement_pairing_live_tape_away_yes_home_no(tmp_path):
    # Matches observed BestBook tape: away ticker carries side='yes', home ticker side='no'.
    tape_path = tmp_path / "tape.jsonl"
    ev = "nba:2026-12-23-CHA-ORL"
    tk_cha = "KXNBAGAME-26DEC23CHAORL-CHA"
    tk_orl = "KXNBAGAME-26DEC23CHAORL-ORL"
    rows = [
        _row(tk_cha, "brs", "yes", 0.6078, 100.0, bb_event=ev),
        _row(tk_orl, "brs", "no", 0.4484, 101.0, bb_event=ev),
        _row(tk_cha, "parx", "yes", 0.6078, 102.0, bb_event=ev),
        _row(tk_orl, "parx", "no", 0.4484, 103.0, bb_event=ev),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))

    cha_p, cha_ts, cha_ev = tc.leg(tk_cha)
    orl_p, orl_ts, orl_ev = tc.leg(tk_orl)
    expected = 0.6078 / (0.6078 + 0.4484)
    assert cha_p == pytest.approx(expected, abs=1e-12)
    assert orl_p == pytest.approx(1.0 - expected, abs=1e-12)
    assert cha_ts == pytest.approx(103.0)
    assert orl_ts == pytest.approx(103.0)
    assert cha_ev == ev and orl_ev == ev


def test_direct_two_sided_preferred_over_complement(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    ev = "nba:2026-12-23-CLE-WAS"
    tk_cle = "KXNBAGAME-26DEC23CLEWAS-CLE"
    tk_was = "KXNBAGAME-26DEC23CLEWAS-WAS"
    rows = [
        # Direct two-sided on CLE yields 0.70 (source_ts = 50.0)
        _row(tk_cle, "dk", "yes", 0.70, 50.0, bb_event=ev),
        _row(tk_cle, "dk", "no", 0.30, 50.0, bb_event=ev),
        _row(tk_cle, "fd", "yes", 0.70, 50.0, bb_event=ev),
        _row(tk_cle, "fd", "no", 0.30, 50.0, bb_event=ev),
        # Complement WAS would give a different fair (0.70 / (0.70 + 0.40) = 0.6363...)
        _row(tk_was, "dk", "yes", 0.40, 60.0, bb_event=ev),
        _row(tk_was, "fd", "yes", 0.40, 60.0, bb_event=ev),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))
    p_yes, source_ts, _ev = tc.leg(tk_cle)
    assert p_yes == pytest.approx(0.70, abs=1e-12)
    assert source_ts == pytest.approx(50.0)


def test_r3_f3_leg_constituents_mixed_fresh_stale_future(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    now = 1000.0
    ev = "nba:2026-12-23-CLE-WAS"
    # 4 direct books on TK_MIX:
    #   dk: fresh both sides (0.50, t=995/990)
    #   fd: fresh both sides (0.60, t=992/991)
    #   mgm: one side stale (yes=995, no=200 -> 800s old)
    #   brs: one side future (yes=1001, no=995)
    rows = [
        _row("TK_MIX", "dk", "yes", 0.50, 995.0, bb_event=ev),
        _row("TK_MIX", "dk", "no", 0.50, 990.0, bb_event=ev),
        _row("TK_MIX", "fd", "yes", 0.60, 992.0, bb_event=ev),
        _row("TK_MIX", "fd", "no", 0.40, 991.0, bb_event=ev),
        _row("TK_MIX", "mgm", "yes", 0.90, 995.0, bb_event=ev),
        _row("TK_MIX", "mgm", "no", 0.10, 200.0, bb_event=ev),
        _row("TK_MIX", "brs", "yes", 0.90, 1001.0, bb_event=ev),
        _row("TK_MIX", "brs", "no", 0.10, 995.0, bb_event=ev),
    ]
    # Also complement-paired market with one stale side on one book:
    tk_a = "KXNBAGAME-26DEC23CLEWAS-CLE"
    tk_b = "KXNBAGAME-26DEC23CLEWAS-WAS"
    rows.extend([
        _row(tk_a, "dk", "yes", 0.60, 990.0, bb_event=ev),
        _row(tk_b, "dk", "no", 0.40, 992.0, bb_event=ev),
        _row(tk_a, "fd", "yes", 0.50, 991.0, bb_event=ev),
        _row(tk_b, "fd", "no", 0.50, 993.0, bb_event=ev),
        _row(tk_a, "mgm", "yes", 0.80, 995.0, bb_event=ev),
        _row(tk_b, "mgm", "no", 0.20, 100.0, bb_event=ev),
    ])
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))

    # Existing leg() still sees all 4 books and max ts = 1001.0 (control-arm untouched)
    _, agg_ts, _ = tc.leg("TK_MIX")
    assert agg_ts == pytest.approx(1001.0)

    cons = tc.leg_constituents("TK_MIX")
    assert cons is not None and cons["path"] == "direct" and cons["bb_event"] == ev
    by_book = {b["book"]: b for b in cons["books"]}
    assert set(by_book) == {"dk", "fd", "mgm", "brs"}
    assert by_book["mgm"]["ts_a"] == 995.0 and by_book["mgm"]["ts_b"] == 200.0

    # Qualify under 600s bound: mgm (no side 800s old) and brs (yes side future) excluded;
    # median is over dk (0.50) and fd (0.60) only -> 0.55, conservative ts = 990.0
    import statistics
    qualifying = [
        b for b in cons["books"]
        if 0.0 <= now - b["ts_a"] <= 600.0 and 0.0 <= now - b["ts_b"] <= 600.0
    ]
    assert {b["book"] for b in qualifying} == {"dk", "fd"}
    assert statistics.median(b["fair"] for b in qualifying) == pytest.approx(0.55)
    assert min(min(b["ts_a"], b["ts_b"]) for b in qualifying) == pytest.approx(990.0)

    # Complement leg_constituents
    comp_cons = tc.leg_constituents(tk_a)
    assert comp_cons is not None and comp_cons["path"] == "complement"
    qual_c = [
        b for b in comp_cons["books"]
        if 0.0 <= now - b["ts_a"] <= 600.0 and 0.0 <= now - b["ts_b"] <= 600.0
    ]
    assert {b["book"] for b in qual_c} == {"dk", "fd"}
    assert statistics.median(b["fair"] for b in qual_c) == pytest.approx(0.55)


# --- R1 (consolidated Astra, Dec 26, 2026): event identity must never mix ---
# The shared tape keys state by ticker; a reused ticker (same market on a later
# date) must not let one book's pair from event A and another book's pair from
# event B form a single consensus. Astra's prescribed measurement: replay
# reused tickers and mixed-event, out-of-order updates.

_E1 = "nba:2026-12-23-CHI-MIA"
_E2 = "nba:2026-12-26-CHI-MIA"


def test_r1fix_tape_mixed_events_across_books_rejected(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    rows = [
        _row("TKRE", "dk", "yes", 0.60, 100.0, bb_event=_E1),
        _row("TKRE", "dk", "no", 0.45, 101.0, bb_event=_E1),
        _row("TKRE", "fd", "yes", 0.50, 200.0, bb_event=_E2),
        _row("TKRE", "fd", "no", 0.50, 201.0, bb_event=_E2),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))
    assert tc.leg("TKRE") is None
    assert tc.leg_constituents("TKRE") is None


def test_r1fix_tape_split_event_within_book_excluded(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    rows = [
        # dk's two sides belong to different events: the pair is not a pair.
        _row("TKSP", "dk", "yes", 0.60, 100.0, bb_event=_E1),
        _row("TKSP", "dk", "no", 0.45, 101.0, bb_event=_E2),
        # fd and mgm are clean on E1 and must still form the consensus.
        _row("TKSP", "fd", "yes", 0.50, 102.0, bb_event=_E1),
        _row("TKSP", "fd", "no", 0.50, 103.0, bb_event=_E1),
        _row("TKSP", "mgm", "yes", 0.66, 104.0, bb_event=_E1),
        _row("TKSP", "mgm", "no", 0.44, 105.0, bb_event=_E1),
    ]
    _write_rows(tape_path, rows)
    tc = TapeConsensus(str(tape_path))
    res = tc.leg("TKSP")
    assert res is not None
    p_yes, _ts, bb_event = res
    assert bb_event == _E1
    # median over fd (0.50) and mgm (0.60) only; dk excluded.
    assert p_yes == pytest.approx(0.55)
    cons = tc.leg_constituents("TKSP")
    assert cons is not None
    assert {b["book"] for b in cons["books"]} == {"fd", "mgm"}
    assert all(b["bb_event"] == _E1 for b in cons["books"])


def test_r1fix_tape_out_of_order_replay_deterministic(tmp_path):
    rows = [
        _row("TKOO", "dk", "yes", 0.60, 100.0, bb_event=_E1),
        _row("TKOO", "dk", "no", 0.45, 101.0, bb_event=_E1),
        _row("TKOO", "fd", "yes", 0.50, 300.0, bb_event=_E2),
        _row("TKOO", "fd", "no", 0.50, 301.0, bb_event=_E2),
        _row("TKOO", "dk", "yes", 0.55, 400.0, bb_event=_E2),
        _row("TKOO", "dk", "no", 0.50, 401.0, bb_event=_E2),
        _row("TKOO", "fd", "yes", 0.52, 200.0, bb_event=_E1),
        _row("TKOO", "fd", "no", 0.48, 201.0, bb_event=_E1),
    ]
    p1 = tmp_path / "tape1.jsonl"
    p2 = tmp_path / "tape2.jsonl"
    _write_rows(p1, rows)
    _write_rows(p2, list(reversed(rows)))
    tc1 = TapeConsensus(str(p1))
    tc2 = TapeConsensus(str(p2))
    leg1 = tc1.leg("TKOO")
    leg2 = tc2.leg("TKOO")
    # Latest-per-key state is E2 for both books regardless of arrival order,
    # so both replays reconstruct the same single-event consensus.
    assert leg1 is not None and leg2 is not None
    assert leg1 == leg2
    assert leg1[2] == _E2


def test_poll_read_budget_bounds_single_call_and_drains(tmp_path):
    """Stall root fix (2026-12-31): one poll() call must never chase the
    tail of a fast-growing tape to EOF. With a small budget, each call
    ingests a bounded slice and the backlog drains across calls; the final
    consensus equals a full read."""
    tape_path = tmp_path / "tape.jsonl"
    _write_rows(tape_path, [])
    tc = TapeConsensus(str(tape_path), poll_read_budget_bytes=400)
    rows = []
    for i in range(10):
        rows.append(_row("A", "dk", "yes", 0.50, 100.0 + i))
        rows.append(_row("A", "dk", "no", 0.50, 100.0 + i))
        rows.append(_row("A", "fd", "yes", 0.60, 100.0 + i))
        rows.append(_row("A", "fd", "no", 0.40, 100.0 + i))
    _write_rows(tape_path, rows, mode="a")
    first = tc.poll()
    assert 0 < first < len(rows)
    total = first
    for _ in range(200):
        n = tc.poll()
        assert n <= first
        total += n
        if n == 0:
            break
    assert total == len(rows)
    assert tc._offset == os.path.getsize(tape_path)
    assert tc.leg("A")[0] == pytest.approx(0.55)


def test_poll_rotation_backlog_drains_across_calls(tmp_path):
    """A rotation noticed late hands poll() a large backlog in the new
    segment; with the budget it drains across calls (state carried, per
    the Dec 26 rotation semantics) instead of wedging one call."""
    tape_path = tmp_path / "tape.jsonl"
    _write_rows(tape_path, [
        _row("A", "dk", "yes", 0.50, 10.0),
        _row("A", "dk", "no", 0.50, 10.0),
    ])
    tc = TapeConsensus(str(tape_path), poll_read_budget_bytes=400)
    rotated = tmp_path / "tape.rotated"
    rows = []
    for i in range(10):
        rows.append(_row("B", "dk", "yes", 0.40, 20.0 + i))
        rows.append(_row("B", "dk", "no", 0.60, 20.0 + i))
        rows.append(_row("B", "fd", "yes", 0.40, 20.0 + i))
        rows.append(_row("B", "fd", "no", 0.60, 20.0 + i))
    _write_rows(rotated, rows, mode="w")
    os.replace(rotated, tape_path)
    first = tc.poll()
    assert 0 < first < len(rows)
    total = first
    for _ in range(200):
        n = tc.poll()
        total += n
        if n == 0:
            break
    assert total == len(rows)
    assert tc.leg("B") is not None
    assert tc.leg("B")[0] == pytest.approx(0.40)
    assert "A" in tc._by_tk  # carried state survived the rotation
