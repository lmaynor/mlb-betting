"""Tests for TapeConsensus.lines_for prefix index (OPS-226 Step 1A.2)."""

from __future__ import annotations

import json
import statistics
import time

from consensus_tape import TapeConsensus

EV_1 = "nba:2026-12-26-POR-WAS"
EV_2 = "nba:2026-12-26-DET-CHI"
EV_HOU_DET = "nba:2026-12-26-HOU-DET"


def _krow(
    book: str,
    side: str,
    prob: float,
    t: float,
    *,
    bb_event: str,
    market: str,
    period: str = "full",
    tk: str | None = None,
    player: str | None = None,
    team: str | None = None,
    line: float | None = None,
) -> dict:
    return {
        "t": t,
        "book": book,
        "market": market,
        "period": period,
        "side": side,
        "prob": prob,
        "line": line,
        "team": team,
        "player": player,
        "tk": tk,
        "bb_event": bb_event,
        "removed": False,
        "is_placeholder_cap": False,
    }


def _write_rows(path, rows, mode: str = "w") -> None:
    with open(path, mode, encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _brute_force_lines_for(
    tc: TapeConsensus, bb_event: str, market: str, period: str, subject: str
) -> list[float]:
    prefix = (bb_event, market, period, subject)
    with tc._lock:
        return sorted({float(k[4]) for k in tc._keyed if k[:4] == prefix})


def _assert_matches_scan(tc: TapeConsensus, prefixes: list[tuple[str, str, str, str]]) -> None:
    for prefix in prefixes:
        got = tc.lines_for(*prefix)
        want = _brute_force_lines_for(tc, *prefix)
        assert got == want, f"mismatch for {prefix}: got={got} want={want}"
        assert got == sorted(set(got))


def test_lines_for_matches_scan_across_polls_reset_and_rewrite(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    initial_rows = [
        # Player points with repeated lines across multiple books & sides
        _krow("dk", "yes", 0.55, 100.0, bb_event=EV_1, market="player_points", player="donovan clingan", line=14.5),
        _krow("dk", "no", 0.49, 100.0, bb_event=EV_1, market="player_points", player="donovan clingan", line=14.5),
        _krow("fd", "yes", 0.52, 101.0, bb_event=EV_1, market="player_points", player="donovan clingan", line=9.5),
        _krow("fd", "no", 0.52, 101.0, bb_event=EV_1, market="player_points", player="donovan clingan", line=9.5),
        _krow("mgm", "yes", 0.50, 102.0, bb_event=EV_1, market="player_points", player="donovan clingan", line=14.5),
        _krow("mgm", "yes", 0.40, 102.5, bb_event=EV_1, market="player_points", player="donovan clingan", line=19.5),
        # Different player on same event
        _krow("dk", "yes", 0.50, 103.0, bb_event=EV_1, market="player_points", player="jordan poole", line=22.5),
        _krow("fd", "yes", 0.48, 103.5, bb_event=EV_1, market="player_points", player="jordan poole", line=18.5),
        # Rebounds on same player
        _krow("dk", "yes", 0.51, 104.0, bb_event=EV_1, market="player_rebounds", player="donovan clingan", line=7.5),
        # Spreads (full & 1h, negative and positive lines)
        _krow("dk", "yes", 0.50, 105.0, bb_event=EV_2, market="spread", team="DET", line=-4.5),
        _krow("fd", "yes", 0.53, 105.5, bb_event=EV_2, market="spread", team="DET", line=-2.5),
        _krow("dk", "yes", 0.49, 106.0, bb_event=EV_2, market="spread", team="CHI", line=4.5),
        _krow("dk", "yes", 0.50, 106.5, bb_event=EV_2, market="spread", period="1h", team="DET", line=-1.5),
        # Period totals (empty subject)
        _krow("dk", "yes", 0.50, 107.0, bb_event=EV_2, market="total", period="1h", line=112.5),
        _krow("fd", "yes", 0.52, 107.5, bb_event=EV_2, market="total", period="1h", line=110.5),
        _krow("dk", "yes", 0.50, 108.0, bb_event=EV_2, market="total", period="1q", line=55.5),
        # Team total
        _krow("dk", "yes", 0.50, 109.0, bb_event=EV_1, market="team_total", team="POR", line=108.5),
        _krow("fd", "yes", 0.51, 109.5, bb_event=EV_1, market="team_total", team="POR", line=110.5),
        # Tickered row (must never enter _keyed or lines_for)
        _krow("dk", "yes", 0.55, 110.0, bb_event=EV_1, market="total", period="full", tk="KXNBATOTAL-26DEC26PORWAS-225", line=224.5),
    ]
    _write_rows(tape_path, initial_rows)

    prefixes = [
        (EV_1, "player_points", "full", "DCLINGAN"),
        (EV_1, "player_points", "full", "JPOOLE"),
        (EV_1, "player_rebounds", "full", "DCLINGAN"),
        (EV_2, "spread", "full", "DET"),
        (EV_2, "spread", "full", "CHI"),
        (EV_2, "spread", "1h", "DET"),
        (EV_2, "total", "1h", ""),
        (EV_2, "total", "1q", ""),
        (EV_1, "team_total", "full", "POR"),
        # Absent prefixes
        (EV_1, "total", "full", ""),
        (EV_1, "player_points", "full", "MISSING"),
        (EV_2, "player_points", "full", "DCLINGAN"),
        (EV_1, "spread", "1q", "POR"),
    ]

    tc = TapeConsensus(str(tape_path), catalog_path="")
    _assert_matches_scan(tc, prefixes)
    assert tc.lines_for(EV_1, "player_points", "full", "DCLINGAN") == [9.5, 14.5, 19.5]

    # Fresh list copy semantics: mutating the returned list must not affect index state.
    returned = tc.lines_for(EV_1, "player_points", "full", "DCLINGAN")
    returned.append(999.0)
    assert tc.lines_for(EV_1, "player_points", "full", "DCLINGAN") == [9.5, 14.5, 19.5]
    absent = tc.lines_for(EV_1, "player_points", "full", "MISSING")
    absent.append(1.5)
    assert tc.lines_for(EV_1, "player_points", "full", "MISSING") == []

    # Additional poll: new line, repeated line, and new prefix.
    new_prefix = (EV_2, "player_assists", "full", "CCUNNINGHAM")
    prefixes.append(new_prefix)
    _write_rows(
        tape_path,
        [
            _krow("brs", "yes", 0.45, 200.0, bb_event=EV_1, market="player_points", player="donovan clingan", line=11.5),
            _krow("brs", "yes", 0.50, 200.5, bb_event=EV_1, market="player_points", player="donovan clingan", line=14.5),
            _krow("dk", "yes", 0.52, 201.0, bb_event=EV_2, market="player_assists", player="cade cunningham", line=8.5),
            _krow("fd", "yes", 0.48, 201.5, bb_event=EV_2, market="player_assists", player="cade cunningham", line=6.5),
        ],
        mode="a",
    )
    assert tc.poll() == 4
    _assert_matches_scan(tc, prefixes)
    assert tc.lines_for(EV_1, "player_points", "full", "DCLINGAN") == [9.5, 11.5, 14.5, 19.5]
    assert tc.lines_for(*new_prefix) == [6.5, 8.5]

    # Explicit _reset_state clears index, and re-warm repopulates it identically.
    with tc._lock:
        tc._reset_state()
    _assert_matches_scan(tc, prefixes)
    assert all(tc.lines_for(*p) == [] for p in prefixes)
    tc._warm()
    _assert_matches_scan(tc, prefixes)
    assert tc.lines_for(EV_1, "player_points", "full", "DCLINGAN") == [9.5, 11.5, 14.5, 19.5]

    # In-place rewrite (strictly shorter file) triggers _reset_state via poll().
    _write_rows(
        tape_path,
        [
            _krow("dk", "yes", 0.50, 300.0, bb_event=EV_1, market="player_points", player="donovan clingan", line=12.5),
        ],
        mode="w",
    )
    assert tc.poll() == 1
    _assert_matches_scan(tc, prefixes)
    assert tc.lines_for(EV_1, "player_points", "full", "DCLINGAN") == [12.5]
    assert tc.lines_for(*new_prefix) == []


def test_lines_for_matches_scan_after_twin_poison_loop(tmp_path):
    """Exercise the line-650 poison loop (same name-code shared by two players)
    and confirm index/scan equality holds afterwards. _poison_key revokes claims
    without deleting keys from self._keyed, so keyed lines remain visible."""
    tape_path = tmp_path / "tape.jsonl"
    _write_rows(
        tape_path,
        [
            _krow("dk", "yes", 0.55, 100.0, bb_event=EV_HOU_DET, market="player_points", player="amen thompson", line=11.5),
            _krow("dk", "no", 0.49, 100.0, bb_event=EV_HOU_DET, market="player_points", player="amen thompson", line=11.5),
            _krow("fd", "yes", 0.52, 101.0, bb_event=EV_HOU_DET, market="player_points", player="amen thompson", line=13.5),
            _krow("fd", "no", 0.52, 101.0, bb_event=EV_HOU_DET, market="player_points", player="amen thompson", line=13.5),
            _krow("dk", "yes", 0.50, 102.0, bb_event=EV_HOU_DET, market="player_points", player="ausar thompson", line=9.5),
            _krow("fd", "yes", 0.50, 102.5, bb_event=EV_HOU_DET, market="player_points", player="ausar thompson", line=11.5),
        ],
    )
    tc = TapeConsensus(str(tape_path), catalog_path="")
    assert tc.keying_report()["poisoned_keys"] >= 2
    prefixes = [
        (EV_HOU_DET, "player_points", "full", "ATHOMPSON"),
        (EV_HOU_DET, "player_points", "full", "OTHER"),
    ]
    _assert_matches_scan(tc, prefixes)
    assert tc.lines_for(EV_HOU_DET, "player_points", "full", "ATHOMPSON") == [9.5, 11.5, 13.5]


def test_lines_for_scale_200k_keyed_rows(tmp_path):
    """Ingest >= 200k distinct keyed rows programmatically and assert median
    lines_for latency over 1,000 hot-prefix calls is well below 0.5 ms."""
    tape_path = tmp_path / "empty.jsonl"
    tape_path.write_text("", encoding="utf-8")
    tc = TapeConsensus(str(tape_path), catalog_path="", external_poll_only=True)

    # 2,000 events x 100 spread lines = 200,000 distinct keyed rows.
    for ev_idx in range(2000):
        ev = f"nba:2026-12-01-A{ev_idx:02d}-B{ev_idx:02d}"
        prefix = f'{{"t":1000.0,"book":"dk","market":"spread","period":"full","side":"yes","prob":0.5,"team":"HOM","bb_event":"{ev}","line":'
        for line_idx in range(100):
            line = -20.5 + line_idx * 0.5
            tc._ingest_line(f"{prefix}{line}}}".encode("ascii"))

    # Hot prop prefix with 50 distinct lines inserted out of order.
    hot_event = "nba:2026-12-30-LAL-BOS"
    hot_prefix_json = (
        f'{{"t":1000.0,"book":"dk","market":"player_points","period":"full",'
        f'"side":"yes","prob":0.5,"player":"jayson tatum","bb_event":"{hot_event}","line":'
    )
    expected_hot = sorted(10.5 + i * 0.5 for i in range(50))
    for i in [(k * 17) % 50 for k in range(50)]:
        line = 10.5 + i * 0.5
        tc._ingest_line(f"{hot_prefix_json}{line}}}".encode("ascii"))

    assert len(tc._keyed) >= 200_000
    assert tc.lines_for(hot_event, "player_points", "full", "JTATUM") == expected_hot

    # Time 1,000 calls for the hot prefix.
    samples_ms: list[float] = []
    for _ in range(1000):
        t0 = time.perf_counter_ns()
        res = tc.lines_for(hot_event, "player_points", "full", "JTATUM")
        dt_ms = (time.perf_counter_ns() - t0) / 1e6
        samples_ms.append(dt_ms)
        assert len(res) == 50

    med_ms = statistics.median(samples_ms)
    assert med_ms < 0.5, f"lines_for median {med_ms:.4f} ms >= 0.5 ms on {len(tc._keyed)} keyed rows"
