"""Offline tests for mlb.execution.prophetx.paper_grader and scripts/prophetx_paper_grader.py."""

from __future__ import annotations

import csv
import importlib.util
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from mlb.execution.prophetx.paper_grader import (
    FILL_WINDOW_ANCHOR_OFFSET_S,
    grade,
    grade_paper_clock,
    parse_utc_iso,
    summarize_stage1_decisions,
    update_gate_stage1,
)

_CLI_SPEC = importlib.util.spec_from_file_location(
    "prophetx_paper_grader_cli",
    Path(__file__).resolve().parents[1] / "scripts" / "prophetx_paper_grader.py",
)
cli = importlib.util.module_from_spec(_CLI_SPEC)
sys.modules["prophetx_paper_grader_cli"] = cli
_CLI_SPEC.loader.exec_module(cli)


def _make_fill(
    *,
    external_id: str = "ext-1",
    ts: float = 1_797_635_400.0,
    slate_date: str = "2026-12-18",
    event_id: str = "nba:2026-12-18-CHI-SAS",
    league: str = "nba",
    market_type: str = "spread",
    line_id: str | None = None,
    line_value: float | None = -13.0,
    team: str | None = "SAS",
    outcome_names: dict[str, str] | None = None,
    outcome_index: int = 0,
    filled_side: str = "yes",
    settlement: str = "PENDING_GRADER",
) -> dict:
    if line_id is None:
        if market_type == "moneyline":
            line_id = f"{event_id}/moneyline/full/-/-"
        elif market_type == "total":
            line_id = f"{event_id}/total/full/-/{line_value}"
        else:
            line_id = f"{event_id}/{market_type}/full/{team}/{line_value}"
    if outcome_names is None:
        if market_type == "moneyline":
            outcome_names = {"yes": "CHI", "no": "SAS"}
        elif market_type == "total":
            outcome_names = {"yes": f"Over {line_value}", "no": f"Under {line_value}"}
        else:
            outcome_names = {"yes": "SAS -13", "no": "CHI +13"}
    return {
        "external_id": external_id,
        "ts": ts,
        "ts_utc": datetime.fromtimestamp(ts, timezone.utc).isoformat(),
        "slate_date": slate_date,
        "event_id": event_id,
        "league": league,
        "market_type": market_type,
        "line_id": line_id,
        "line_value": line_value,
        "team": team,
        "outcome_names": outcome_names,
        "outcome_index": outcome_index,
        "filled_side": filled_side,
        "target_prob": 0.52,
        "stake_usd": 20.0,
        "fair_at_fill": 0.50,
        "simulated": True,
        "settlement": settlement,
    }


def _write_nba_fixtures(
    data_dir: Path,
    master_rows: list[dict],
    sched_rows: list[dict],
) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = ["game_id", "date", "status", "away_abbr", "home_abbr", "away_points", "home_points"]
    with open(data_dir / "games_master.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for r in master_rows:
            w.writerow(r)
    if sched_rows:
        df = pd.DataFrame(sched_rows)
    else:
        df = pd.DataFrame(
            columns=["game_date", "date", "away_abbreviation", "home_abbreviation", "away_score", "home_score"]
        )
    df.to_parquet(data_dir / "nba_schedule_2027.parquet", index=False)
    return data_dir


def _write_mapping(path: Path, entries: dict[str, dict]) -> Path:
    path.write_text(json.dumps({"by_our_code": entries}), encoding="utf-8")
    return path


def _write_ledger(clock_home: Path, rows: list[dict]) -> Path:
    p = clock_home / "fills_ledger.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return p


# --- Pure grading math tests ---

def test_grade_moneyline_win_loss_and_tie():
    ml_yes = _make_fill(market_type="moneyline", line_value=None, team=None, filled_side="yes", outcome_index=0)
    ml_no = _make_fill(market_type="moneyline", line_value=None, team=None, filled_side="no", outcome_index=1)
    assert grade(ml_yes, "CHI", "SA", 110, 105) is True
    assert grade(ml_yes, "CHI", "SA", 100, 105) is False
    assert grade(ml_no, "CHI", "SA", 100, 105) is True
    assert grade(ml_no, "CHI", "SA", 110, 105) is False
    assert grade(ml_yes, "CHI", "SA", 100, 100) is None


def test_grade_spread_yes_no_win_loss_and_push():
    sp_yes = _make_fill(market_type="spread", team="SAS", line_value=-13.0, filled_side="yes", outcome_index=0)
    sp_no = _make_fill(market_type="spread", team="SAS", line_value=-13.0, filled_side="no", outcome_index=1)
    # SAS wins by 15 -> yes covers -13, no loses +13
    assert grade(sp_yes, "CHI", "SA", 100, 115) is True
    assert grade(sp_no, "CHI", "SA", 100, 115) is False
    # SAS wins by 10 -> yes loses -13, no wins +13
    assert grade(sp_yes, "CHI", "SA", 100, 110) is False
    assert grade(sp_no, "CHI", "SA", 100, 110) is True
    # SAS wins by 13 -> push -> void (None) on both sides
    assert grade(sp_yes, "CHI", "SA", 100, 113) is None
    assert grade(sp_no, "CHI", "SA", 100, 113) is None


def test_grade_total_over_under_win_loss_and_push():
    tot_over = _make_fill(market_type="total", team=None, line_value=226.5, filled_side="yes", outcome_index=0)
    tot_under = _make_fill(market_type="total", team=None, line_value=226.5, filled_side="no", outcome_index=1)
    assert grade(tot_over, "CHI", "SA", 115, 112) is True    # 227 > 226.5
    assert grade(tot_under, "CHI", "SA", 115, 112) is False
    assert grade(tot_over, "CHI", "SA", 113, 113) is False   # 226 < 226.5
    assert grade(tot_under, "CHI", "SA", 113, 113) is True

    tot_push_o = _make_fill(market_type="total", team=None, line_value=226.0, filled_side="yes", outcome_index=0)
    tot_push_u = _make_fill(market_type="total", team=None, line_value=226.0, filled_side="no", outcome_index=1)
    assert grade(tot_push_o, "CHI", "SA", 113, 113) is None
    assert grade(tot_push_u, "CHI", "SA", 113, 113) is None


# --- End-to-end NBA +1-dating, identity, misses, idempotency, gate, event_starts ---

def test_nba_plus1_dating_and_settlement_row_shape(tmp_path):
    # Commence 2026-12-18T00:10Z (Dec 17 19:10 ET), master row dated 2026-12-18,
    # schedule game_date=2026-12-17 with bridged start 2026-12-18T00:00Z.
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            {
                "game_id": "nba-g1",
                "date": "2026-12-18",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "115",
            }
        ],
        sched_rows=[
            {
                "game_date": date(2026, 12, 17),
                "date": "2026-12-18T00:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 100,
                "home_score": 115,
            }
        ],
    )
    mapping_path = _write_mapping(
        tmp_path / "mapping.json",
        {
            "CHISAS": {
                "bb_event_id": "nba:2026-12-18-CHI-SAS",
                "start": "2026-12-18T00:10:00Z",
                "league": "nba",
            }
        },
    )
    fill_win = _make_fill(external_id="f-win", market_type="spread", team="SAS", line_value=-13.0, filled_side="yes", outcome_index=0)
    fill_push = _make_fill(
        external_id="f-push",
        market_type="spread",
        team="SAS",
        line_value=-15.0,
        outcome_names={"yes": "SAS -15", "no": "CHI +15"},
        filled_side="yes",
        outcome_index=0,
    )
    _write_ledger(clock_home, [fill_win, fill_push])

    now_ts = parse_utc_iso("2026-12-18T06:00:00Z")
    res = grade_paper_clock(clock_home, mapping_path, nba_dir, now=now_ts)
    assert res["settled_new"] == 2
    assert res["settled_total"] == 2
    assert res["pending_unsettled"] == 0
    assert res["misses"] == {}
    assert res["line"] == "ProphetX grader 2026-12-18: settled 2 new (2 total), 0 pending, 0 misses"

    rows = [json.loads(line) for line in (clock_home / "settlements.jsonl").read_text().splitlines()]
    assert len(rows) == 2
    r0, r1 = rows
    assert r0["external_id"] == "f-win"
    assert r0["settled"] is True
    assert r0["won"] is True
    assert r0["result"] == "won"
    assert r0["source"] == "nba_games_master"
    assert r0["source_game_id"] == "nba-g1"
    assert r0["commence_source"] == "mapping"
    assert r0["final_score"] == {"away_team": "CHI", "home_team": "SA", "away": 100, "home": 115}

    assert r1["external_id"] == "f-push"
    assert r1["settled"] is True
    assert r1["won"] is None
    assert r1["result"] == "void"


def test_identity_mismatches_fail_closed(tmp_path):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            {
                "game_id": "nba-g1",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "115",
            }
        ],
        sched_rows=[
            {
                "game_date": date(2026, 12, 18),
                "date": "2026-12-19T01:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 100,
                "home_score": 115,
            }
        ],
    )
    mapping_path = _write_mapping(
        tmp_path / "mapping.json",
        {"CHISAS": {"bb_event_id": "nba:2026-12-18-CHI-SAS", "start": "2026-12-19T01:00:00Z"}},
    )
    bad_spread_line = _make_fill(
        external_id="bad-sp-line",
        market_type="spread",
        team="SAS",
        line_value=-13.0,
        outcome_names={"yes": "SAS -12", "no": "CHI +12"},
    )
    bad_ml_pair = _make_fill(
        external_id="bad-ml-pair",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "CHI", "no": "LAL"},
    )
    bad_ml_swap = _make_fill(
        external_id="bad-ml-swap",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "SAS", "no": "CHI"},
    )
    bad_total_label = _make_fill(
        external_id="bad-tot",
        market_type="total",
        team=None,
        line_value=226.5,
        outcome_names={"yes": "Over 225.5", "no": "Under 226.5"},
    )
    _write_ledger(clock_home, [bad_spread_line, bad_ml_pair, bad_ml_swap, bad_total_label])

    res = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert res["settled_new"] == 0
    assert res["pending_unsettled"] == 4
    assert res["misses"] == {"identity_unverifiable": 4}
    assert not (clock_home / "settlements.jsonl").exists()


def test_ambiguous_and_no_final_and_missing_pair_misses(tmp_path):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            # Two Final CHI @ SA games within 6h of 2026-12-19T01:00Z -> ambiguous
            {
                "game_id": "g-dup-1",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "110",
            },
            {
                "game_id": "g-dup-2",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "105",
                "home_points": "115",
            },
            # LAL @ MIN only In Progress -> no_final_in_window
            {
                "game_id": "g-live",
                "date": "2026-12-19",
                "status": "In Progress",
                "away_abbr": "LAL",
                "home_abbr": "MIN",
                "away_points": "50",
                "home_points": "52",
            },
        ],
        sched_rows=[
            {
                "game_date": date(2026, 12, 18),
                "date": "2026-12-19T00:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 100,
                "home_score": 110,
            },
            {
                "game_date": date(2026, 12, 18),
                "date": "2026-12-19T03:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 105,
                "home_score": 115,
            },
        ],
    )
    mapping_path = _write_mapping(
        tmp_path / "mapping.json",
        {
            "CHISAS": {"bb_event_id": "nba:2026-12-18-CHI-SAS", "start": "2026-12-19T01:00:00Z"},
            "LALMIN": {"bb_event_id": "nba:2026-12-18-LAL-MIN", "start": "2026-12-19T01:00:00Z"},
            "BOSNYK": {"bb_event_id": "nba:2026-12-18-BOS-NYK", "start": "2026-12-19T01:00:00Z"},
        },
    )
    f_ambig = _make_fill(external_id="f-ambig", event_id="nba:2026-12-18-CHI-SAS", market_type="moneyline", team=None, line_value=None, outcome_names={"yes": "CHI", "no": "SAS"})
    f_nofin = _make_fill(external_id="f-nofin", event_id="nba:2026-12-18-LAL-MIN", market_type="moneyline", team=None, line_value=None, outcome_names={"yes": "LAL", "no": "MIN"})
    f_nopair = _make_fill(external_id="f-nopair", event_id="nba:2026-12-18-BOS-NYK", market_type="moneyline", team=None, line_value=None, outcome_names={"yes": "BOS", "no": "NYK"})
    f_period = _make_fill(external_id="f-q1", line_id="nba:2026-12-18-CHI-SAS/spread/q1/SAS/-13")
    f_unsup = _make_fill(external_id="f-nfl", event_id="nfl:2026-12-18-BUF-MIA", league="nfl", line_id="nfl:2026-12-18-BUF-MIA/spread/full/BUF/-3", team="BUF", line_value=-3.0, outcome_names={"yes": "BUF -3", "no": "MIA +3"})
    _write_ledger(clock_home, [f_ambig, f_nofin, f_nopair, f_period, f_unsup])

    res = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert res["settled_new"] == 0
    assert res["pending_unsettled"] == 5
    assert res["misses"] == {
        "ambiguous_candidates": 1,
        "no_final_in_window": 1,
        "not_full_game": 1,
        "pair_not_in_master": 1,
        "unsupported_market": 1,
    }


def test_nhl_stub_fetcher_off_fut_and_fetch_failure(tmp_path):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    mapping_path = _write_mapping(
        tmp_path / "mapping.json",
        {
            "NJWAS": {"bb_event_id": "nhl:2026-12-18-NJ-WAS", "start": "2026-12-19T00:00:00Z"},
            "CARCOL": {"bb_event_id": "nhl:2026-12-18-CAR-COL", "start": "2026-12-19T02:00:00Z"},
        },
    )
    f_nhl_win = _make_fill(
        external_id="nhl-1",
        event_id="nhl:2026-12-18-NJ-WAS",
        league="nhl",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "NJ", "no": "WAS"},
        filled_side="yes",
        outcome_index=0,
    )
    f_nhl_fut = _make_fill(
        external_id="nhl-2",
        event_id="nhl:2026-12-18-CAR-COL",
        league="nhl",
        market_type="total",
        team=None,
        line_value=6.5,
        outcome_names={"yes": "Over 6.5", "no": "Under 6.5"},
        filled_side="no",
        outcome_index=1,
    )
    _write_ledger(clock_home, [f_nhl_win, f_nhl_fut])

    calls: list[str] = []

    def stub_fetcher(date_str: str) -> dict:
        calls.append(date_str)
        if date_str == "2026-12-18":
            return {
                "games": [
                    {
                        "id": 2026020500,
                        "gameState": "OFF",
                        "startTimeUTC": "2026-12-19T00:00:00Z",
                        "awayTeam": {"abbrev": "NJD", "score": 3},
                        "homeTeam": {"abbrev": "WSH", "score": 2},
                    },
                    {
                        "id": 2026020501,
                        "gameState": "FUT",
                        "startTimeUTC": "2026-12-19T02:00:00Z",
                        "awayTeam": {"abbrev": "CAR", "score": 0},
                        "homeTeam": {"abbrev": "COL", "score": 0},
                    },
                ]
            }
        return {"games": []}

    res = grade_paper_clock(
        clock_home,
        mapping_path,
        tmp_path / "unused_nba",
        now=parse_utc_iso("2026-12-19T05:00:00Z"),
        nhl_fetcher=stub_fetcher,
    )
    assert res["settled_new"] == 1
    assert res["pending_unsettled"] == 1
    assert res["misses"] == {"no_final_in_window": 1}
    # Cached per date within the run: 2026-12-18 ET -> {2026-12-17, 2026-12-18, 2026-12-19}
    assert len(calls) == len(set(calls))

    srow = json.loads((clock_home / "settlements.jsonl").read_text().strip())
    assert srow["external_id"] == "nhl-1"
    assert srow["won"] is True
    assert srow["source"] == "nhl_api"
    assert srow["source_game_id"] == "2026020500"

    # Second run where fetcher fails on the remaining pending NHL fill -> nhl_fetch_failed
    def failing_fetcher(date_str: str) -> dict:
        raise RuntimeError("boom")

    res2 = grade_paper_clock(
        clock_home,
        mapping_path,
        tmp_path / "unused_nba",
        now=parse_utc_iso("2026-12-19T06:00:00Z"),
        nhl_fetcher=failing_fetcher,
    )
    assert res2["settled_new"] == 0
    assert res2["misses"] == {"nhl_fetch_failed": 1}


def test_idempotency_and_skip_non_pending_fills(tmp_path):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            {
                "game_id": "g1",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "115",
            }
        ],
        sched_rows=[
            {
                "game_date": date(2026, 12, 18),
                "date": "2026-12-19T01:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 100,
                "home_score": 115,
            }
        ],
    )
    mapping_path = _write_mapping(
        tmp_path / "mapping.json",
        {"CHISAS": {"bb_event_id": "nba:2026-12-18-CHI-SAS", "start": "2026-12-19T01:00:00Z"}},
    )
    f_pending = _make_fill(external_id="f-1", market_type="moneyline", team=None, line_value=None, outcome_names={"yes": "CHI", "no": "SAS"}, filled_side="no", outcome_index=1)
    f_done = _make_fill(external_id="f-2", market_type="moneyline", team=None, line_value=None, outcome_names={"yes": "CHI", "no": "SAS"}, filled_side="yes", outcome_index=0, settlement="ALREADY_SETTLED")
    _write_ledger(clock_home, [f_pending, f_done])

    res1 = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert res1["settled_new"] == 1
    assert res1["settled_total"] == 1
    first_bytes = (clock_home / "settlements.jsonl").read_bytes()

    res2 = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T07:00:00Z"))
    assert res2["settled_new"] == 0
    assert res2["settled_total"] == 1
    assert res2["pending_unsettled"] == 0
    assert (clock_home / "settlements.jsonl").read_bytes() == first_bytes


def test_gate_updates_only_complete_days_and_counts_gate_pending(tmp_path):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            {
                "game_id": "g17",
                "date": "2026-12-18",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "115",
            },
            {
                "game_id": "g18",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "LAL",
                "home_abbr": "MIN",
                "away_points": "112",
                "home_points": "108",
            },
        ],
        sched_rows=[
            {
                "game_date": date(2026, 12, 17),
                "date": "2026-12-18T01:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 100,
                "home_score": 115,
            },
            {
                "game_date": date(2026, 12, 18),
                "date": "2026-12-19T01:00Z",
                "away_abbreviation": "LAL",
                "home_abbreviation": "MIN",
                "away_score": 112,
                "home_score": 108,
            },
        ],
    )
    mapping_path = _write_mapping(
        tmp_path / "mapping.json",
        {
            "CHISAS": {"bb_event_id": "nba:2026-12-17-CHI-SAS", "start": "2026-12-18T01:00:00Z"},
            "LALMIN": {"bb_event_id": "nba:2026-12-18-LAL-MIN", "start": "2026-12-19T01:00:00Z"},
        },
    )
    gate_path = clock_home / "gate.json"
    gate_path.write_text(
        json.dumps(
            {
                "days": [
                    {
                        "slate_date": "2026-12-17",
                        "events": ["nba:2026-12-17-CHI-SAS"],
                        "fills": 1,
                        "settled": 0,
                        "status": "complete",
                    },
                    {
                        "slate_date": "2026-12-18",
                        "events": ["nba:2026-12-18-LAL-MIN"],
                        "fills": 1,
                        "settled": 0,
                        "status": "running",
                    },
                ],
                "totals": {"game_days": 2, "fills": 2, "settled": 0},
            }
        )
    )
    f_17 = _make_fill(
        external_id="f17",
        slate_date="2026-12-17",
        event_id="nba:2026-12-17-CHI-SAS",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "CHI", "no": "SAS"},
        filled_side="no",
        outcome_index=1,
    )
    f_18 = _make_fill(
        external_id="f18",
        slate_date="2026-12-18",
        event_id="nba:2026-12-18-LAL-MIN",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "LAL", "no": "MIN"},
        filled_side="yes",
        outcome_index=0,
    )
    _write_ledger(clock_home, [f_17, f_18])

    res = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert res["settled_new"] == 2
    assert res["gate_pending"] == 1

    gate_after = json.loads(gate_path.read_text())
    assert gate_after["days"][0]["settled"] == 1   # complete day updated
    assert gate_after["days"][1]["settled"] == 0   # running day untouched
    assert gate_after["totals"] == {"game_days": 2, "fills": 2, "settled": 1}


def test_event_starts_maintenance_merges_and_keeps_first_on_conflict(tmp_path):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    starts_path = clock_home / "event_starts.json"
    starts_path.write_text(json.dumps({"nba:2026-12-18-CHI-SAS": "2026-12-19T01:00:00Z"}))

    gate_path = clock_home / "gate.json"
    gate_path.write_text(
        json.dumps(
            {
                "days": [
                    {
                        "slate_date": "2026-12-18",
                        "events": ["nba:2026-12-18-CHI-SAS", "nba:2026-12-18-LAL-MIN"],
                        "fills": 0,
                        "settled": 0,
                        "status": "running",
                    }
                ],
                "totals": {"game_days": 1, "fills": 0, "settled": 0},
            }
        )
    )
    mapping_path = _write_mapping(
        tmp_path / "mapping.json",
        {
            "CHISAS": {"bb_event_id": "nba:2026-12-18-CHI-SAS", "start": "2026-12-19T01:30:00Z"},  # conflict
            "LALMIN": {"bb_event_id": "nba:2026-12-18-LAL-MIN", "start": "2026-12-19T02:00:00Z"},  # new
            "UNREL": {"bb_event_id": "nba:2026-12-18-BOS-NYK", "start": "2026-12-19T00:30:00Z"},   # not in gate/ledger
        },
    )

    res = grade_paper_clock(clock_home, mapping_path, tmp_path / "nba", now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert res["settled_new"] == 0
    assert res["event_starts_warnings"] == 1

    saved_starts = json.loads(starts_path.read_text())
    assert saved_starts == {
        "nba:2026-12-18-CHI-SAS": "2026-12-19T01:00:00Z",  # kept first
        "nba:2026-12-18-LAL-MIN": "2026-12-19T02:00:00Z",  # merged new
    }


def test_anchor_fallback_and_runner_state_prune_and_dry_run(tmp_path):
    clock_home = tmp_path / "clock"
    log_dir = clock_home / "logs" / "2026-12-18"
    log_dir.mkdir(parents=True)
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            {
                "game_id": "g1",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "115",
            }
        ],
        sched_rows=[
            {
                "game_date": date(2026, 12, 18),
                "date": "2026-12-19T01:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 100,
                "home_score": 115,
            }
        ],
    )
    # Empty mapping -> forces fill_window_anchor fallback (fill_ts + 37.5m = 2026-12-19T01:00Z)
    mapping_path = _write_mapping(tmp_path / "mapping.json", {})
    fill_ts = parse_utc_iso("2026-12-19T01:00:00Z") - FILL_WINDOW_ANCHOR_OFFSET_S
    f_anchor = _make_fill(
        external_id="f-anchor",
        ts=fill_ts,
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "CHI", "no": "SAS"},
        filled_side="no",
        outcome_index=1,
    )
    _write_ledger(clock_home, [f_anchor])

    state_path = log_dir / "runner_state.json"
    state_path.write_text(
        json.dumps(
            {
                "open_orders": [{"external_id": "open-1"}],
                "filled_unsettled": [
                    {"external_id": "f-anchor", "market_id": "m1", "outcome_index": 1, "stake_usd": 20.0},
                    {"external_id": "other-pending", "market_id": "m2", "outcome_index": 0, "stake_usd": 10.0},
                ],
            }
        )
    )

    # Dry-run writes nothing
    dry = grade_paper_clock(clock_home, mapping_path, nba_dir, dry_run=True, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert dry["settled_new"] == 1
    assert not (clock_home / "settlements.jsonl").exists()
    assert not (clock_home / "grader_last_run.json").exists()

    # Live run with follower alive (current PID + state="running") skips prune
    (clock_home / "status.json").write_text(json.dumps({"pid": os.getpid(), "state": "running"}))
    res_alive = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert res_alive["follower_alive"] is True
    assert res_alive["pruned_state_entries"] == 0
    assert len(json.loads(state_path.read_text())["filled_unsettled"]) == 2
    srow = json.loads((clock_home / "settlements.jsonl").read_text().strip())
    assert srow["commence_source"] == "fill_window_anchor"

    # Follower done -> prunes settled external_id while preserving open_orders and other pending
    (clock_home / "status.json").write_text(json.dumps({"pid": os.getpid(), "state": "done"}))
    res_done = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:05:00Z"))
    assert res_done["follower_alive"] is False
    assert res_done["pruned_state_entries"] == 1
    state_after = json.loads(state_path.read_text())
    assert state_after["open_orders"] == [{"external_id": "open-1"}]
    assert [r["external_id"] for r in state_after["filled_unsettled"]] == ["other-pending"]


def test_cli_missing_ledger_exits_zero_and_hard_error_exits_one(tmp_path, capsys):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    rc = cli.main(
        [
            "--clock-home", str(clock_home),
            "--mapping", str(tmp_path / "missing_mapping.json"),
            "--nba-data-dir", str(tmp_path / "missing_nba"),
            "--now", str(parse_utc_iso("2026-12-18T12:00:00Z")),
        ]
    )
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert out == "ProphetX grader 2026-12-18: settled 0 new (0 total), 0 pending, 0 misses"

    # Corrupt fills_ledger.jsonl triggers hard error -> exit 1
    (clock_home / "fills_ledger.jsonl").write_text("{not-json\n")
    rc_err = cli.main(["--clock-home", str(clock_home)])
    assert rc_err == 1


def test_no_commence_and_snapshot_precedence_and_bridge_fail_closed(tmp_path):
    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            {
                "game_id": "g1",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "115",
            }
        ],
        sched_rows=[],
    )
    # Corrupt schedule parquet -> bridge raises and fails closed (no starts -> no_final_in_window)
    (nba_dir / "nba_schedule_2027.parquet").write_bytes(b"not-a-parquet")
    (clock_home / "event_starts.json").write_text(
        json.dumps({"nba:2026-12-18-CHI-SAS": "2026-12-19T01:00:00Z"})
    )
    mapping_path = _write_mapping(tmp_path / "mapping.json", {})

    f_no_ts = _make_fill(
        external_id="f-nocomm",
        event_id="nba:2026-12-18-LAL-MIN",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "LAL", "no": "MIN"},
    )
    f_no_ts["ts"] = None
    f_bridge_fail = _make_fill(
        external_id="f-bridge",
        event_id="nba:2026-12-18-CHI-SAS",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "CHI", "no": "SAS"},
    )
    _write_ledger(clock_home, [f_no_ts, f_bridge_fail])

    res = grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    assert res["settled_new"] == 0
    assert res["misses"] == {"no_commence": 1, "no_final_in_window": 1}


def test_nhl_transport_retries_transient_failures(monkeypatch):
    """The default fetcher retries transient transport errors (measured on this
    VM: bare urllib reads through the egress proxy truncate; requests succeeds)."""
    import requests

    from mlb.execution.prophetx import paper_grader

    calls = {"n": 0}

    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"games": []}

    def flaky_get(url, headers=None, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise requests.ConnectionError("truncated read")
        return _Resp()

    monkeypatch.setattr(requests, "get", flaky_get)
    monkeypatch.setattr(paper_grader.time, "sleep", lambda _s: None)
    assert paper_grader.fetch_nhl_scoreboard("2026-12-17") == {"games": []}
    assert calls["n"] == 2


def test_quoter_sweep_settlements_consumes_grader_output(tmp_path):
    from mlb.execution.prophetx.fairs import BookMidFairProvider
    from mlb.execution.prophetx.quoter import DecisionLog, DryRunClient, FileFlagSource, ProphetXQuoter

    clock_home = tmp_path / "clock"
    clock_home.mkdir()
    nba_dir = _write_nba_fixtures(
        tmp_path / "nba",
        master_rows=[
            {
                "game_id": "g1",
                "date": "2026-12-19",
                "status": "Final",
                "away_abbr": "CHI",
                "home_abbr": "SA",
                "away_points": "100",
                "home_points": "115",
            }
        ],
        sched_rows=[
            {
                "game_date": date(2026, 12, 18),
                "date": "2026-12-19T01:00Z",
                "away_abbreviation": "CHI",
                "home_abbreviation": "SAS",
                "away_score": 100,
                "home_score": 115,
            }
        ],
    )
    (clock_home / "event_starts.json").write_text(
        json.dumps({"nba:2026-12-18-CHI-SAS": "2026-12-19T01:00:00Z"})
    )
    mapping_path = _write_mapping(tmp_path / "mapping.json", {})
    fill = _make_fill(
        external_id="px-fill-1",
        market_type="moneyline",
        team=None,
        line_value=None,
        outcome_names={"yes": "CHI", "no": "SAS"},
        filled_side="no",
        outcome_index=1,
    )
    _write_ledger(clock_home, [fill])

    grade_paper_clock(clock_home, mapping_path, nba_dir, now=parse_utc_iso("2026-12-19T06:00:00Z"))
    srows = [json.loads(line) for line in (clock_home / "settlements.jsonl").read_text().splitlines()]
    assert srows[0]["commence_source"] == "snapshot"

    flags_dir = tmp_path / "flags"
    flags_dir.mkdir()
    quoter = ProphetXQuoter(
        DryRunClient(balance=100.0),
        BookMidFairProvider(),
        FileFlagSource(flags_dir),
        DecisionLog(path=tmp_path / "decisions.jsonl"),
        open_state_provider=lambda: {
            "open_orders": [],
            "filled_unsettled": [
                {"external_id": "px-fill-1", "market_id": fill["line_id"], "outcome_index": 1, "stake_usd": 20.0}
            ],
        },
    )
    quoter.start()
    swept = quoter.sweep_settlements(srows)
    assert swept == ["px-fill-1"]
    assert "px-fill-1" not in quoter.exposure.filled_unsettled



def test_stage1_summary_counts_ticks_waterfall_pairs_and_labels_fills():
    rows = [
        {"event": "SESSION_START", "outcome": "SESSION_START"},
        {"event": "DECISION_TICK", "outcome": "DECISION_TICK", "fair_prob0": 0.52},
        {"event": "DECISION_TICK", "outcome": "DECISION_TICK", "fair_prob0": None},
        {"event": "DECISION_TICK", "outcome": "DECISION_TICK", "fair_prob0": 0.47},
        {"event": "DECISION_TICK", "outcome": "DECISION_TICK", "fair_prob0": None},
        {"event": "EVALUATION", "outcome": "SKIPPED", "reason": "TOO_EARLY"},
        {"event": "EVALUATION", "outcome": "SKIPPED", "reason": "TOO_EARLY"},
        {"event": "EVALUATION", "outcome": "SKIPPED", "reason": "NO_FAIR"},
        {
            "event": "QUOTED",
            "outcome": "QUOTED",
            "market_id": "m1",
            "outcome_index": 0,
        },
        {
            "event": "QUOTED",
            "outcome": "QUOTED",
            "market_id": "m1",
            "outcome_index": 1,
        },
        {
            "event": "QUOTED",
            "outcome": "QUOTED",
            "market_id": "m2",
            "outcome_index": 0,
        },
        {"event": "FILLED", "outcome": "FILLED", "market_id": "m1"},
        {"event": "CANCEL_ALL", "outcome": "CANCEL_ALL", "reason": "SIGNAL"},
    ]
    s = summarize_stage1_decisions(rows)
    assert s["decision_ticks"] == 4
    assert s["fair_available_ticks"] == 2
    assert s["fair_available_share"] == 0.5
    assert s["admission_waterfall"] == {
        "FILLED": 1,
        "QUOTED": 3,
        "SKIPPED:NO_FAIR": 1,
        "SKIPPED:TOO_EARLY": 2,
    }
    assert s["quotes_admitted_sides"] == 3
    assert s["executable_pairs_admitted"] == 1
    assert s["proxy_fills"] == 1
    assert "NOT execution evidence" in s["proxy_fills_label"]


def test_stage1_summary_empty_log_is_all_zero():
    s = summarize_stage1_decisions([])
    assert s["decision_ticks"] == 0
    assert s["fair_available_share"] is None
    assert s["executable_pairs_admitted"] == 0
    assert s["proxy_fills"] == 0


def test_update_gate_stage1_attaches_summary_and_is_idempotent(tmp_path):
    clock_home = tmp_path / "clock"
    log_dir = clock_home / "logs" / "2026-12-18"
    log_dir.mkdir(parents=True)
    rows = [
        {"event": "DECISION_TICK", "outcome": "DECISION_TICK", "fair_prob0": 0.5},
        {"event": "EVALUATION", "outcome": "SKIPPED", "reason": "TOO_EARLY"},
    ]
    (log_dir / "decisions.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    gate_path = clock_home / "gate.json"
    gate = {"days": [{"slate_date": "2026-12-18", "status": "running", "settled": 0}]}
    gate_path.write_text(json.dumps(gate), encoding="utf-8")

    out = update_gate_stage1(gate_path, clock_home)
    assert out["2026-12-18"]["decision_ticks"] == 1
    written = json.loads(gate_path.read_text(encoding="utf-8"))
    assert written["days"][0]["stage1"]["fair_available_share"] == 1.0
    assert written["days"][0]["settled"] == 0

    first = gate_path.read_text(encoding="utf-8")
    update_gate_stage1(gate_path, clock_home)
    assert gate_path.read_text(encoding="utf-8") == first
