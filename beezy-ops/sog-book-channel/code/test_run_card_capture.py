"""Unit tests for capture, alias join, and verify-on-hit fixes in run_card.py."""
from __future__ import annotations

import gzip
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_card  # noqa: E402


def _make_print(
    player: str,
    *,
    date: str = "2026-12-12",
    away: str = "MTL",
    home: str = "CBJ",
    line: float = 3.5,
    book: str = "pb",
    side: str = "yes",
    prob: float = 0.3846,
    american: int = 160,
    decimal: float = 2.6,
    ts: str = "2026-12-12T14:40:00+00:00",
    market: str = "player_shots_on_goal",
    period: str = "full",
    removed: bool = False,
) -> dict:
    rec = {
        "ts": ts,
        "bb_event": f"nhl:{date}-{away}-{home}",
        "book": book,
        "market": market,
        "period": period,
        "team": None,
        "player": player,
        "line": line,
        "side": side,
        "prob": prob,
        "american": american,
        "decimal": decimal,
    }
    if removed:
        rec["removed"] = True
    return rec


def _make_probs_row(
    player: str,
    team: str,
    opp: str,
    event_key: str,
    line: float,
    p_over: float = 0.45,
) -> dict:
    return {
        "player": player,
        "player_norm": run_card.norm_name(player),
        "team": team,
        "opp": opp,
        "is_home": True,
        "game_id": 2026020500,
        "event_key": event_key,
        "mu": 2.8,
        "line": line,
        "p_over": p_over,
    }


def _check_join_invariant(counts: dict) -> None:
    total = (
        counts["join_exact_lines"]
        + counts["join_alias_resolved_lines"]
        + counts["join_failed_no_model_player"]
        + counts["join_failed_alias_ambiguous"]
        + counts["join_failed_alias_no_match"]
        + counts["join_failed_line_not_priced"]
    )
    assert counts["tape_player_lines_seen"] == total


def test_alias_resolution_and_classifications():
    ek = run_card.event_key("MTL", "CBJ")
    probs = pd.DataFrame([
        _make_probs_row("Zach Werenski", "CBJ", "MTL", ek, 2.5),
        _make_probs_row("Zach Werenski", "CBJ", "MTL", ek, 3.5),
        _make_probs_row("Cole Caufield", "MTL", "CBJ", ek, 2.5),
        _make_probs_row("Nate MacKinnon", "CBJ", "MTL", ek, 3.5),
        _make_probs_row("Jaden Schwartz", "CBJ", "MTL", ek, 1.5),
        _make_probs_row("Jacob Schwartz", "CBJ", "MTL", ek, 1.5),
        _make_probs_row("Ryan Strome", "MTL", "CBJ", ek, 1.5),
    ])

    tape_rows = [
        # Exact match
        _make_print("Cole Caufield", line=2.5, book="fd", side="yes"),
        _make_print("Cole Caufield", line=2.5, book="pb", side="no"),
        # Alias match: "zachary werenski" -> "zach werenski"
        _make_print("Zachary Werenski", line=3.5, book="pb", side="yes"),
        # Alias shared prefix >= 3: "nathan macKinnon" -> "nate mackinnon"
        _make_print("Nathan MacKinnon", line=3.5, book="fd", side="yes"),
        # Alias resolved player, but unpriced line (7.5 not in probs)
        _make_print("Zachary Werenski", line=7.5, book="pb", side="yes"),
        # Exact player, but unpriced line (7.5 not in probs)
        _make_print("Cole Caufield", line=7.5, book="fd", side="yes"),
        # Fragmentary first name: "Ja Schwartz" — under the old
        # OPS-201 local scan this was ambiguous between Jaden and
        # Jacob Schwartz; under the OPS-213 master resolver a
        # two-letter first-name fragment resolves to no canonical
        # player, so the line classifies as alias_no_match (the
        # ambiguous bucket now fires on a master ambiguity verdict
        # or two model spellings collapsing to one canonical id)
        _make_print("Ja Schwartz", line=1.5, book="fd", side="yes"),
        # Surname present ("Strome") but first name incompatible ("Zach" vs "Ryan")
        _make_print("Zach Strome", line=1.5, book="fd", side="yes"),
        # No model player shares surname ("Hughes") -> feeds unpriced_with_lines
        _make_print("Quinn Hughes", line=2.5, book="fd", side="yes"),
    ]
    tape_df = pd.DataFrame(tape_rows)

    joined, jcounts, tape_names_by_model = run_card.resolve_tape_player_lines(
        tape_df, probs
    )

    _check_join_invariant(jcounts)
    assert jcounts["tape_player_lines_seen"] == 8
    assert jcounts["join_exact_lines"] == 1
    assert jcounts["join_alias_resolved_lines"] == 2
    assert jcounts["join_failed_line_not_priced"] == 2
    assert jcounts["join_failed_alias_ambiguous"] == 0
    assert jcounts["join_failed_alias_no_match"] == 2
    assert jcounts["join_failed_no_model_player"] == 1

    assert "zachary werenski -> zach werenski" in jcounts["alias_resolutions"]
    assert "nathan mackinnon -> nate mackinnon" in jcounts["alias_resolutions"]
    assert jcounts["unpriced_with_lines"] == ["Quinn Hughes"]

    # Alias-resolved print carries the model's player name/team
    werenski_rows = joined[joined["model_player_norm"] == "zach werenski"]
    assert len(werenski_rows) == 1
    assert werenski_rows.iloc[0]["player_model"] == "Zach Werenski"
    assert werenski_rows.iloc[0]["team_model"] == "CBJ"
    assert tape_names_by_model["zach werenski"] == {"zachary werenski"}


def test_merged_banked_snapshot_and_single_file_mode(tmp_path: Path):
    date = "2026-12-12"

    # Older chunk (< 2026-12-11T00:00:00Z): must be ignored
    old_chunk = tmp_path / "bestbook_books.jsonl.20261210T235959Z.jsonl.gz"
    with gzip.open(old_chunk, "wt", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Old Chunk Player", line=1.5, book="fd", side="yes",
            ts="2026-12-10T23:50:00+00:00",
        )) + "\n")

    # In-window chunk (>= 2026-12-11T00:00:00Z): must be read
    in_chunk = tmp_path / "bestbook_books.jsonl.20261212T120000Z.jsonl.gz"
    with gzip.open(in_chunk, "wt", encoding="utf-8") as f:
        # Superseded by live file (newer ts)
        f.write(json.dumps(_make_print(
            "Zachary Werenski", line=3.5, book="pb", side="yes",
            decimal=2.4, ts="2026-12-12T11:50:00+00:00",
        )) + "\n")
        # Kept only from chunk (didn't reappear in live file)
        f.write(json.dumps(_make_print(
            "Lane Hutson", line=2.5, book="bov", side="yes",
            decimal=3.2, ts="2026-12-12T11:55:00+00:00",
        )) + "\n")
        # Market that gets removed in live file
        f.write(json.dumps(_make_print(
            "Removed Player", line=2.5, book="fd", side="yes",
            decimal=2.1, ts="2026-12-12T11:56:00+00:00",
        )) + "\n")
        # Placeholder dropped
        f.write(json.dumps(_make_print(
            "Placeholder High", line=2.5, book="fd", side="yes",
            prob=0.9995, ts="2026-12-12T11:57:00+00:00",
        )) + "\n")
        # Non-full period ignored
        f.write(json.dumps(_make_print(
            "First Period Only", line=1.5, book="fd", side="yes",
            period="1st", ts="2026-12-12T11:58:00+00:00",
        )) + "\n")

    # Live file
    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        # Newer print for Zachary Werenski wins
        f.write(json.dumps(_make_print(
            "Zachary Werenski", line=3.5, book="pb", side="yes",
            decimal=2.6, ts="2026-12-12T14:40:00+00:00",
        )) + "\n")
        # Removal supersedes earlier print for Removed Player
        f.write(json.dumps(_make_print(
            "Removed Player", line=2.5, book="fd", side="yes",
            decimal=2.1, ts="2026-12-12T14:41:00+00:00", removed=True,
        )) + "\n")
        # Placeholder prob <= 0.001 dropped
        f.write(json.dumps(_make_print(
            "Placeholder Low", line=2.5, book="fd", side="yes",
            prob=0.0005, ts="2026-12-12T14:42:00+00:00",
        )) + "\n")
        # Print after tape-until cutoff for cutoff test
        f.write(json.dumps(_make_print(
            "Late Print", line=2.5, book="fd", side="yes",
            decimal=2.2, ts="2026-12-12T15:00:00+00:00",
        )) + "\n")

    # Merged snapshot without cutoff
    live, counts = run_card.banked_snapshot(date, tape_dir=tmp_path)
    assert counts["snapshot_source"] == "merged"
    assert counts["snapshot_chunks_read"] == 1
    assert counts["snapshot_chunks_failed"] == 0
    assert counts["tape_lines_unparseable"] == 0
    assert counts["placeholder_dropped"] == 2
    assert counts["removed_keys"] == 1
    assert counts["live_prints"] == 3

    by_player = {r["player"]: r for r in live}
    assert set(by_player.keys()) == {
        "Zachary Werenski", "Lane Hutson", "Late Print"
    }
    assert by_player["Zachary Werenski"]["decimal"] == pytest.approx(2.6)
    assert by_player["Lane Hutson"]["decimal"] == pytest.approx(3.2)

    # Merged snapshot with --tape-until ignores Late Print
    live_cut, counts_cut = run_card.banked_snapshot(
        date, tape_dir=tmp_path, tape_until="2026-12-12T14:45:00Z"
    )
    assert counts_cut["live_prints"] == 2
    assert {r["player"] for r in live_cut} == {
        "Zachary Werenski", "Lane Hutson"
    }

    # Single-file mode unchanged
    single, scounts = run_card.tape_snapshot(date, tape_path=live_file)
    assert scounts["snapshot_source"] == "file"
    assert scounts["snapshot_chunks_read"] == 0
    assert scounts["snapshot_chunks_failed"] == 0
    assert scounts["tape_lines_unparseable"] == 0
    assert scounts["removed_keys"] == 1
    assert scounts["placeholder_dropped"] == 1
    assert scounts["live_prints"] == 2


class _FakeParlayVerifier:
    """In-memory fake ParlayAPI verifier (no network, no API key)."""

    def __init__(self, responses: dict[str, dict | None] | None = None,
                 raise_for: set[str] | None = None):
        self.responses = responses or {}
        self.raise_for = raise_for or set()
        self.calls_burned = 0
        self.called_events: list[str] = []
        self.last_error: str | None = None

    @staticmethod
    def book_key(tape_book: str) -> str | None:
        return run_card.PARLAY_BOOK_KEYS.get(tape_book)

    def get_event_props(self, event_key_str: str) -> dict | None:
        self.calls_burned += 1
        self.called_events.append(event_key_str)
        if event_key_str in self.raise_for:
            raise RuntimeError(f"boom for {event_key_str}")
        resp = self.responses.get(event_key_str)
        if resp is None:
            self.last_error = f"No fake response for {event_key_str}"
        return resp


def _check_verify_accounting(vcounts: dict, expected_cleared_floor: int = 0) -> None:
    expected_top = {
        "verify_on_hit",
        "verify_checked",
        "verify_kept",
        "verify_kept_confirmed_tape",
        "verify_kept_confirmed_tape_only",
        "verify_kept_confirmed_api",
        "verify_api_calls_burned",
        "verify_dropped_total",
        "verify_drop_price_moved",
        "verify_drop_off_board",
        "verify_drop_tape_silent",
        "verify_drop_no_recent_print",
        "verify_drop_api_moved",
        "verify_drop_api_missing",
        "verify_drop_api_stale",
        "verify_drop_coverage_gap",
        "verify_diag_absent_4m_present_20m",
        "verify_dropped",
        "verify_funnel",
    }
    assert expected_top.issubset(vcounts.keys())

    bucket_sum = (
        vcounts["verify_drop_price_moved"]
        + vcounts["verify_drop_off_board"]
        + vcounts["verify_drop_tape_silent"]
        + vcounts["verify_drop_no_recent_print"]
        + vcounts["verify_drop_api_moved"]
        + vcounts["verify_drop_api_missing"]
        + vcounts["verify_drop_api_stale"]
        + vcounts["verify_drop_coverage_gap"]
    )
    assert vcounts["verify_dropped_total"] == bucket_sum
    assert vcounts["verify_kept"] == (
        vcounts["verify_kept_confirmed_tape"]
        + vcounts["verify_kept_confirmed_tape_only"]
        + vcounts["verify_kept_confirmed_api"]
    )
    assert vcounts["verify_kept"] + vcounts["verify_dropped_total"] == vcounts["verify_checked"]
    assert len(vcounts["verify_dropped"]) == vcounts["verify_dropped_total"]

    expected_funnel = {
        "cleared_floor": expected_cleared_floor,
        "verify_checked": vcounts["verify_checked"],
        "kept": vcounts["verify_kept"],
        "kept_confirmed_tape": vcounts["verify_kept_confirmed_tape"],
        "kept_confirmed_tape_only": vcounts["verify_kept_confirmed_tape_only"],
        "kept_confirmed_api": vcounts["verify_kept_confirmed_api"],
        "api_calls_burned": vcounts["verify_api_calls_burned"],
        "dropped_total": vcounts["verify_dropped_total"],
        "price_moved": vcounts["verify_drop_price_moved"],
        "off_board": vcounts["verify_drop_off_board"],
        "tape_silent": vcounts["verify_drop_tape_silent"],
        "no_recent_print": vcounts["verify_drop_no_recent_print"],
        "api_moved": vcounts["verify_drop_api_moved"],
        "api_missing": vcounts["verify_drop_api_missing"],
        "api_stale": vcounts["verify_drop_api_stale"],
        "coverage_gap": vcounts["verify_drop_coverage_gap"],
        "diag_absent_4m_present_20m": vcounts["verify_diag_absent_4m_present_20m"],
    }
    assert vcounts["verify_funnel"] == expected_funnel


def _make_card_row(
    player: str,
    *,
    team: str = "MTL",
    opp: str = "CBJ",
    line: float = 3.5,
    side: str = "Over",
    book: str = "fd",
    american: int = 160,
    decimal: float = 2.6,
    print_ts: str = "2026-12-12T14:40:00+00:00",
    ev_pct: float = 10.0,
) -> dict:
    return {
        "player": player,
        "team": team,
        "opp": opp,
        "line": line,
        "event_key": run_card.event_key(team, opp),
        "side": side,
        "book": book,
        "american": american,
        "decimal": decimal,
        "p_ours": 0.45,
        "consensus": 0.40,
        "p_blend": 0.41,
        "gap_pp": 3.5,
        "ev_pct": ev_pct,
        "stake_units": 1.5,
        "excluded_novig": False,
        "clears_floor": True,
        "print_ts": print_ts,
        "print_age_min": 2.0,
    }


def test_verify_on_hit_behaviors(tmp_path: Path):
    date = "2026-12-12"
    ek = run_card.event_key("MTL", "CBJ")
    now_dt = datetime(2026, 12, 12, 14, 45, 0, tzinfo=timezone.utc)

    # Build candidate rows and pass through dedupe_card_rows
    cand = pd.DataFrame([
        # Row 1: Zach Werenski tied at fd and pb (+160, dec 2.6); fd will move, pb stays
        _make_card_row(
            "Zach Werenski", team="CBJ", opp="MTL", line=3.5, side="Over",
            book="fd", american=160, decimal=2.6,
            print_ts="2026-12-12T14:40:00+00:00", ev_pct=9.7,
        ),
        _make_card_row(
            "Zach Werenski", team="CBJ", opp="MTL", line=3.5, side="Over",
            book="pb", american=160, decimal=2.6,
            print_ts="2026-12-12T14:41:00+00:00", ev_pct=9.7,
        ),
        # Row 2: Cole Caufield at fan (dec 2.9); fresh file has moved price 2.7
        _make_card_row(
            "Cole Caufield", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="fan", american=190, decimal=2.9,
            print_ts="2026-12-12T14:35:00+00:00", ev_pct=10.2,
        ),
        # Row 3: Lane Hutson at bov (dec 3.2); absent from fresh live file & API
        _make_card_row(
            "Lane Hutson", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="bov", american=220, decimal=3.2,
            print_ts="2026-12-12T14:30:00+00:00", ev_pct=15.2,
        ),
    ])

    deduped = run_card.dedupe_card_rows(cand)
    assert len(deduped) == 3
    wer_row = deduped[deduped["player"] == "Zach Werenski"].iloc[0]
    assert wer_row["books_all"] == ["fd", "pb"]
    assert wer_row["book_label"] == "FanDuel / pb"

    fresh_live = tmp_path / "fresh_live.jsonl"
    with open(fresh_live, "w", encoding="utf-8") as f:
        # Alias-resolved tape name "Zachary Werenski": fd moved, pb still 2.6 (newer than bank_ts)
        f.write(json.dumps(_make_print(
            "Zachary Werenski", line=3.5, book="fd", side="yes",
            decimal=2.45, american=145, ts="2026-12-12T14:43:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Zachary Werenski", line=3.5, book="pb", side="yes",
            decimal=2.6, american=160, ts="2026-12-12T14:43:30+00:00",
        )) + "\n")
        # Cole Caufield moved
        f.write(json.dumps(_make_print(
            "Cole Caufield", line=3.5, book="fan", side="yes",
            decimal=2.7, american=170, ts="2026-12-12T14:42:00+00:00",
        )) + "\n")
        # Lane Hutson absent from tape

    tape_names_by_model = {
        "zach werenski": {"zachary werenski"},
        "cole caufield": {"cole caufield"},
        "lane hutson": {"lane hutson"},
    }
    bank_ts_by_book = {
        ("zach werenski", 3.5, "Over", "fd"): "2026-12-12T14:40:00+00:00",
        ("zach werenski", 3.5, "Over", "pb"): "2026-12-12T14:41:00+00:00",
        ("cole caufield", 3.5, "Over", "fan"): "2026-12-12T14:35:00+00:00",
        ("lane hutson", 2.5, "Over", "bov"): "2026-12-12T14:30:00+00:00",
    }
    fake_api = _FakeParlayVerifier({
        ek: {
            "id": "ev1",
            "bookmakers": [
                {
                    "key": "bovada",
                    "last_update": "2026-12-12T14:44:00Z",
                    "markets": [
                        {
                            "key": "player_shots_on_goal",
                            "last_update": "2026-12-12T14:44:00Z",
                            "outcomes": [],
                        }
                    ],
                }
            ],
        }
    })

    verified, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        tape_names_by_model=tape_names_by_model,
        live_tape_path=fresh_live,
        enabled=True,
        now_dt=now_dt,
        bank_ts_by_book=bank_ts_by_book,
        api_verifier=fake_api,
        cleared_floor=4,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=4)
    assert vcounts["verify_on_hit"] == "on"
    assert vcounts["verify_checked"] == 3
    assert vcounts["verify_kept"] == 1
    assert vcounts["verify_kept_confirmed_tape"] == 1
    assert vcounts["verify_kept_confirmed_api"] == 0
    assert vcounts["verify_api_calls_burned"] == 1
    assert vcounts["verify_drop_price_moved"] == 1
    assert vcounts["verify_drop_api_missing"] == 1
    assert len(verified) == 1
    assert verified.iloc[0]["player"] == "Zach Werenski"
    # book_label rebuilt from verifying books only (pb, not FanDuel / pb)
    assert verified.iloc[0]["book_label"] == "pb"
    assert verified.iloc[0]["books_all"] == ["pb"]

    dropped_txt = " | ".join(vcounts["verify_dropped"])
    assert "Cole Caufield 3.5 Over @ Fanatics (DROP_PRICE_MOVED)" in dropped_txt
    assert "Lane Hutson 2.5 Over @ bov (DROP_API_MISSING)" in dropped_txt

    # --no-verify-on-hit equivalent leaves rows untouched and marks skipped
    skipped_df, scounts = run_card.verify_card_rows(
        deduped,
        date=date,
        tape_names_by_model=tape_names_by_model,
        live_tape_path=fresh_live,
        enabled=False,
    )
    _check_verify_accounting(scounts, expected_cleared_floor=0)
    assert scounts["verify_on_hit"] == "skipped"
    assert scounts["verify_checked"] == 0
    assert scounts["verify_kept"] == 0
    assert scounts["verify_dropped"] == []
    assert len(skipped_df) == 3

    # Missing/unreadable fresh file fails closed (no API calls)
    no_call_api = _FakeParlayVerifier({})
    failed_df, fcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        tape_names_by_model=tape_names_by_model,
        live_tape_path=tmp_path / "nonexistent.jsonl",
        enabled=True,
        now_dt=now_dt,
        api_verifier=no_call_api,
    )
    _check_verify_accounting(fcounts)
    assert len(failed_df) == 0
    assert fcounts["verify_kept"] == 0
    assert fcounts["verify_checked"] == 3
    assert fcounts["verify_drop_tape_silent"] == 3
    assert fcounts["verify_api_calls_burned"] == 0
    assert no_call_api.calls_burned == 0
    assert all(d.endswith("(DROP_TAPE_SILENT)") for d in fcounts["verify_dropped"])
    assert "verify_error" in fcounts


def test_verify_heartbeat_dead_fails_closed(tmp_path: Path):
    date = "2026-12-12"
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)
    cand = pd.DataFrame([
        _make_card_row(
            "Cole Caufield", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="fan", american=190, decimal=2.9,
            print_ts="2026-12-12T14:50:00+00:00",
        ),
        _make_card_row(
            "Lane Hutson", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="fd", american=220, decimal=3.2,
            print_ts="2026-12-12T14:51:00+00:00",
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Cole Caufield", line=3.5, book="fan", side="yes",
            decimal=2.9, american=190, ts="2026-12-12T14:57:00+00:00",
        )) + "\n")
    # Set file mtime and print ts both > 120s older than now_dt (e.g. 180s old)
    stale_epoch = (now_dt - timedelta(seconds=180)).timestamp()
    os.utime(live_file, (stale_epoch, stale_epoch))

    fake_api = _FakeParlayVerifier({})
    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        api_verifier=fake_api,
        cleared_floor=2,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=2)
    assert len(out_df) == 0
    assert vcounts["verify_kept"] == 0
    assert vcounts["verify_drop_tape_silent"] == 2
    assert vcounts["verify_api_calls_burned"] == 0
    assert fake_api.calls_burned == 0
    assert "verify_error" in vcounts
    assert all(d.endswith("(DROP_TAPE_SILENT)") for d in vcounts["verify_dropped"])


def test_verify_fold_confirmation_and_diag_absent_4m(tmp_path: Path):
    date = "2026-12-12"
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)
    # Banked print at T-18m, confirming print in rotation chunk at T-12m (> bank_ts, > 4m ago)
    # Book is fd (a fallback-covered book): since the Dec 14, 2026
    # coverage-gap fix, a tape keep at fan/dk/hr is CONFIRMED_TAPE_ONLY,
    # so the plain CONFIRMED_TAPE fold path is exercised at fd.
    cand = pd.DataFrame([
        _make_card_row(
            "Cole Caufield", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="fd", american=190, decimal=2.9,
            print_ts="2026-12-12T14:42:00+00:00",
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)

    chunk = tmp_path / "bestbook_books.jsonl.20261212T145000Z.jsonl.gz"
    with gzip.open(chunk, "wt", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Cole Caufield", line=3.5, book="fd", side="yes",
            decimal=2.9, american=190, ts="2026-12-12T14:48:00+00:00",
        )) + "\n")

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        # Unrelated recent slate print keeps heartbeat fresh
        f.write(json.dumps(_make_print(
            "Other Player", line=2.5, book="dk", side="yes",
            decimal=2.0, american=100, ts="2026-12-12T14:59:30+00:00",
        )) + "\n")

    fake_api = _FakeParlayVerifier({})
    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        bank_ts_by_book={
            ("cole caufield", 3.5, "Over", "fd"): "2026-12-12T14:42:00+00:00",
        },
        api_verifier=fake_api,
        cleared_floor=1,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=1)
    assert len(out_df) == 1
    assert vcounts["verify_kept"] == 1
    assert vcounts["verify_kept_confirmed_tape"] == 1
    assert vcounts["verify_kept_confirmed_api"] == 0
    assert vcounts["verify_diag_absent_4m_present_20m"] == 1
    assert vcounts["verify_api_calls_burned"] == 0
    assert fake_api.calls_burned == 0


def test_verify_bank_ts_routes_to_api_and_dedupes_event(tmp_path: Path):
    date = "2026-12-12"
    ek = run_card.event_key("MTL", "CBJ")
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)

    # Two rows on the SAME event whose tape print_ts <= bank_ts.
    # Caufield's book is mgm (a fallback-covered book): since the
    # Dec 14, 2026 coverage-gap fix, fan/dk/hr never route to the API
    # fallback, so the API-routing case is exercised at mgm.
    cand = pd.DataFrame([
        _make_card_row(
            "Cole Caufield", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="mgm", american=190, decimal=2.9,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=12.0,
        ),
        _make_card_row(
            "Lane Hutson", team="MTL", opp="CBJ", line=2.5, side="Under",
            book="fd", american=-115, decimal=1.8696,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=8.0,
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        # Identical price in tape, but ts <= bank_ts -> cannot confirm by tape alone
        f.write(json.dumps(_make_print(
            "Cole Caufield", line=3.5, book="mgm", side="yes",
            decimal=2.9, american=190, ts="2026-12-12T14:50:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Lane Hutson", line=2.5, book="fd", side="no",
            decimal=1.8696, american=-115, ts="2026-12-12T14:48:00+00:00",
        )) + "\n")
        # Heartbeat keepalive print
        f.write(json.dumps(_make_print(
            "Other Player", line=1.5, book="dk", side="yes",
            decimal=2.0, american=100, ts="2026-12-12T14:59:30+00:00",
        )) + "\n")

    fake_api = _FakeParlayVerifier({
        ek: {
            "id": "ev_mtl_cbj",
            "bookmakers": [
                {
                    "key": "betmgm",
                    "last_update": "2026-12-12T14:58:00Z",
                    "markets": [
                        {
                            "key": "player_shots_on_goal",
                            "last_update": "2026-12-12T14:58:00Z",
                            "outcomes": [
                                {
                                    "name": "Over Cole Caufield",
                                    "description": "Cole Caufield (MTL)",
                                    "price": 190,
                                    "point": 3.5,
                                },
                            ],
                        }
                    ],
                },
                {
                    "key": "fanduel",
                    "last_update": "2026-12-12T14:58:30Z",
                    "markets": [
                        {
                            "key": "player_shots_on_goal",
                            "last_update": "2026-12-12T14:58:30Z",
                            "outcomes": [
                                {
                                    "name": "Under Lane Hutson",
                                    "description": "Lane Hutson (MTL)",
                                    "price": -115,
                                    "point": 2.5,
                                },
                            ],
                        }
                    ],
                },
            ],
        }
    })

    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        api_verifier=fake_api,
        cleared_floor=2,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=2)
    assert len(out_df) == 2
    assert vcounts["verify_kept"] == 2
    assert vcounts["verify_kept_confirmed_tape"] == 0
    assert vcounts["verify_kept_confirmed_api"] == 2
    assert vcounts["verify_api_calls_burned"] == 1
    assert fake_api.calls_burned == 1


def test_verify_api_stale_rejection(tmp_path: Path):
    date = "2026-12-12"
    ek = run_card.event_key("MTL", "CBJ")
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)

    # Book is mgm (fallback-covered): since the Dec 14, 2026
    # coverage-gap fix, fan never reaches the API leg, so the stale
    # rejection is exercised at mgm.
    cand = pd.DataFrame([
        _make_card_row(
            "Cole Caufield", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="mgm", american=190, decimal=2.9,
            print_ts="2026-12-12T14:50:00+00:00",
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Other Player", line=1.5, book="dk", side="yes",
            decimal=2.0, american=100, ts="2026-12-12T14:59:30+00:00",
        )) + "\n")

    # last_update is 25 minutes before now_dt (> 20m limit)
    fake_api = _FakeParlayVerifier({
        ek: {
            "id": "ev_stale",
            "bookmakers": [
                {
                    "key": "betmgm",
                    "last_update": "2026-12-12T14:35:00Z",
                    "markets": [
                        {
                            "key": "player_shots_on_goal",
                            "last_update": "2026-12-12T14:35:00Z",
                            "outcomes": [
                                {
                                    "name": "Over Cole Caufield",
                                    "description": "Cole Caufield",
                                    "price": 190,
                                    "point": 3.5,
                                }
                            ],
                        }
                    ],
                }
            ],
        }
    })

    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        api_verifier=fake_api,
        cleared_floor=1,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=1)
    assert len(out_df) == 0
    assert vcounts["verify_kept"] == 0
    assert vcounts["verify_drop_api_stale"] == 1
    assert vcounts["verify_dropped"] == [
        "Cole Caufield 3.5 Over @ BetMGM (DROP_API_STALE)"
    ]


def test_verify_mixed_slate_accounting(tmp_path: Path):
    date = "2026-12-12"
    ek1 = run_card.event_key("MTL", "CBJ")
    ek2 = run_card.event_key("VAN", "LAK")
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)

    cand = pd.DataFrame([
        # 1. CONFIRMED_TAPE (newer print at same decimal)
        _make_card_row(
            "Player One", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="fd", american=150, decimal=2.5,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=16.0,
        ),
        # 2. DROP_PRICE_MOVED (newer print at different decimal)
        _make_card_row(
            "Player Two", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="dk", american=180, decimal=2.8,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=15.0,
        ),
        # 3. DROP_OFF_BOARD (latest print removed=True)
        _make_card_row(
            "Player Three", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="mgm", american=170, decimal=2.7,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=14.0,
        ),
        # 4. DROP_API_MOVED (absent from tape, API returns different american price)
        _make_card_row(
            "Player Four", team="MTL", opp="CBJ", line=1.5, side="Under",
            book="czr", american=-110, decimal=1.909,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=13.0,
        ),
        # 5. DROP_API_MISSING (absent from tape, outcome missing on API).
        # Book is mgm (fallback-covered): since the Dec 14, 2026
        # coverage-gap fix, fan resolves tape-only and can no longer
        # produce an API drop, so this case sits at mgm.
        _make_card_row(
            "Player Five", team="MTL", opp="CBJ", line=4.5, side="Over",
            book="mgm", american=300, decimal=4.0,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=12.0,
        ),
        # 6. DROP_NO_RECENT_PRINT (unmappable book 'pb', no window print)
        _make_card_row(
            "Player Six", team="VAN", opp="LAK", line=2.5, side="Over",
            book="pb", american=160, decimal=2.6,
            print_ts="2026-12-12T14:30:00+00:00", ev_pct=11.0,
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)
    assert len(deduped) == 6

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Player One", away="MTL", home="CBJ", line=2.5, book="fd", side="yes",
            decimal=2.5, american=150, ts="2026-12-12T14:59:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Player Two", away="MTL", home="CBJ", line=3.5, book="dk", side="yes",
            decimal=2.6, american=160, ts="2026-12-12T14:59:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Player Three", away="MTL", home="CBJ", line=3.5, book="mgm", side="yes",
            decimal=2.7, american=170, ts="2026-12-12T14:59:00+00:00", removed=True,
        )) + "\n")
        # Player Six has a print outside the 20m window (25m old) -> ignored
        f.write(json.dumps(_make_print(
            "Player Six", away="VAN", home="LAK", line=2.5, book="pb", side="yes",
            decimal=2.6, american=160, ts="2026-12-12T14:35:00+00:00",
        )) + "\n")

    fake_api = _FakeParlayVerifier({
        ek1: {
            "id": "ev_1",
            "bookmakers": [
                {
                    "key": "caesars",
                    "last_update": "2026-12-12T14:58:00Z",
                    "markets": [
                        {
                            "key": "player_shots_on_goal",
                            "last_update": "2026-12-12T14:58:00Z",
                            "outcomes": [
                                {
                                    "name": "Under Player Four",
                                    "description": "Player Four (MTL)",
                                    "price": -125,
                                    "point": 1.5,
                                }
                            ],
                        }
                    ],
                },
                {
                    "key": "betmgm",
                    "last_update": "2026-12-12T14:58:00Z",
                    "markets": [
                        {
                            "key": "player_shots_on_goal",
                            "last_update": "2026-12-12T14:58:00Z",
                            "outcomes": [],
                        }
                    ],
                },
            ],
        }
    })

    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        api_verifier=fake_api,
        cleared_floor=9,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=9)
    assert len(out_df) == 1
    assert out_df.iloc[0]["player"] == "Player One"
    assert vcounts["verify_checked"] == 6
    assert vcounts["verify_kept"] == 1
    assert vcounts["verify_kept_confirmed_tape"] == 1
    assert vcounts["verify_kept_confirmed_api"] == 0
    assert vcounts["verify_api_calls_burned"] == 1
    assert fake_api.called_events == [ek1]
    assert ek2 not in fake_api.called_events
    assert vcounts["verify_dropped_total"] == 5
    assert vcounts["verify_drop_price_moved"] == 1
    assert vcounts["verify_drop_off_board"] == 1
    assert vcounts["verify_drop_tape_silent"] == 0
    assert vcounts["verify_drop_no_recent_print"] == 1
    assert vcounts["verify_drop_api_moved"] == 1
    assert vcounts["verify_drop_api_missing"] == 1
    assert vcounts["verify_drop_api_stale"] == 0

    line = run_card._format_verify_funnel_line(vcounts)
    assert line == (
        "Verify funnel: cleared_floor 9; verify_checked 6; kept 1 "
        "(tape 1, tape_only 0, api 0, api_calls_burned 1); dropped_total 5 "
        "(price_moved 1, off_board 1, tape_silent 0, no_recent_print 1, "
        "api_moved 1, api_missing 1, api_stale 0, coverage_gap 0); "
        "diag_absent_4m_present_20m 0."
    )


def test_verify_t60_window_and_empty_card(tmp_path: Path):
    date = "2026-12-12"
    ek = run_card.event_key("MTL", "CBJ")
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)

    # Empty card still returns all keys and funnel
    empty_df, ecounts = run_card.verify_card_rows(
        pd.DataFrame(), date=date, now_dt=now_dt, cleared_floor=0
    )
    assert len(empty_df) == 0
    _check_verify_accounting(ecounts, expected_cleared_floor=0)

    # Event starts in 30m (within T-60m -> 15m window). Print at T-17m is outside 15m window.
    cand = pd.DataFrame([
        _make_card_row(
            "Cole Caufield", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="pb", american=190, decimal=2.9,
            print_ts="2026-12-12T14:40:00+00:00",
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Cole Caufield", line=3.5, book="pb", side="yes",
            decimal=2.9, american=190, ts="2026-12-12T14:43:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Other Player", line=1.5, book="dk", side="yes",
            decimal=2.0, american=100, ts="2026-12-12T14:59:30+00:00",
        )) + "\n")

    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        event_starts={ek: "2026-12-12T15:30:00+00:00"},
        cleared_floor=1,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=1)
    assert len(out_df) == 0
    assert vcounts["verify_drop_no_recent_print"] == 1


def test_parlay_event_verifier_resolution_and_retry(monkeypatch):
    class _FakeResp:
        def __init__(self, status_code: int, payload=None):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise run_card.requests.HTTPError(f"HTTP {self.status_code}")

    class _FakeSession:
        def __init__(self, handler):
            self.handler = handler
            self.calls = []

        def get(self, url, params=None, headers=None, timeout=None):
            self.calls.append((url, params, headers, timeout))
            return self.handler(url, params, len(self.calls))

    ek = run_card.event_key("MTL", "CBJ")
    monkeypatch.setattr(run_card.time, "sleep", lambda _: None)

    def _handler(url, params, call_num):
        if url.endswith("/sports/icehockey_nhl/odds"):
            return _FakeResp(200, [
                {
                    "id": "parlay_ev_1",
                    "away_team": "Montréal Canadiens",
                    "home_team": "Columbus Blue Jackets",
                }
            ])
        if call_num == 2:
            # Transient 500 on first props attempt -> retries once
            return _FakeResp(500, {})
        return _FakeResp(200, {"id": "parlay_ev_1", "bookmakers": []})

    sess = _FakeSession(_handler)
    verifier = run_card.ParlayEventVerifier(
        team_names={ek: ("Montreal Canadiens", "Columbus Blue Jackets")},
        api_key="dummy-test-key",
        session=sess,
    )
    assert verifier.book_key("dk") == "draftkings"
    assert verifier.book_key("pb") is None

    props1 = verifier.get_event_props(ek)
    props2 = verifier.get_event_props(ek)  # cached
    assert props1 == {"id": "parlay_ev_1", "bookmakers": []}
    assert props2 == props1
    assert verifier.calls_burned == 3  # 1 discovery + 2 attempts for props

    # 403 does not retry
    sess_403 = _FakeSession(lambda u, p, c: _FakeResp(403, {}))
    v403 = run_card.ParlayEventVerifier(
        team_names={ek: ("Montreal Canadiens", "Columbus Blue Jackets")},
        api_key="dummy-test-key",
        session=sess_403,
    )
    assert v403.get_event_props(ek) is None
    assert v403.calls_burned == 1
    assert "403" in (v403.last_error or "")
    assert "dummy-test-key" not in (v403.last_error or "")


def test_unpriced_with_lines_list():
    ek = run_card.event_key("VAN", "LAK")
    probs = pd.DataFrame([
        _make_probs_row("Elias Pettersson", "VAN", "LAK", ek, 2.5),
    ])
    tape_df = pd.DataFrame([
        _make_print("Elias Pettersson", away="VAN", home="LAK", line=2.5),
        _make_print("Quinn Hughes", away="VAN", home="LAK", line=2.5),
        _make_print("Quinn Hughes", away="VAN", home="LAK", line=3.5),
        _make_print("Mark Stone", away="VAN", home="LAK", line=2.5),
    ])
    _, jcounts, _ = run_card.resolve_tape_player_lines(tape_df, probs)
    _check_join_invariant(jcounts)
    assert jcounts["unpriced_with_lines"] == ["Mark Stone", "Quinn Hughes"]


def test_truncated_gzip_chunk_does_not_fail_snapshot(tmp_path: Path):
    date = "2026-12-12"

    # Valid chunk 1
    c1 = tmp_path / "bestbook_books.jsonl.20261212T110000Z.jsonl.gz"
    with gzip.open(c1, "wt", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Valid One", line=2.5, book="fd", side="yes",
            ts="2026-12-12T10:55:00+00:00",
        )) + "\n")

    # Truncated chunk 2: valid gzip stream cut in half
    c2 = tmp_path / "bestbook_books.jsonl.20261212T120000Z.jsonl.gz"
    payload = "".join(
        json.dumps(_make_print(
            f"Truncated Player {i}", line=2.5, book="pb", side="yes",
            ts="2026-12-12T11:55:00+00:00",
        )) + "\n"
        for i in range(10)
    ).encode("utf-8")
    gz_bytes = gzip.compress(payload)
    c2.write_bytes(gz_bytes[: len(gz_bytes) // 2])

    # Valid chunk 3
    c3 = tmp_path / "bestbook_books.jsonl.20261212T130000Z.jsonl.gz"
    with gzip.open(c3, "wt", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Valid Three", line=3.5, book="fan", side="yes",
            ts="2026-12-12T12:55:00+00:00",
        )) + "\n")

    live, counts = run_card.banked_snapshot(date, tape_dir=tmp_path)
    assert counts["snapshot_chunks_read"] == 3
    assert counts["snapshot_chunks_failed"] == 1
    players = {r["player"] for r in live}
    assert "Valid One" in players
    assert "Valid Three" in players


def test_truncated_json_final_line_skipped(tmp_path: Path):
    date = "2026-12-12"
    live_file = tmp_path / "bestbook_books.jsonl"
    valid_line = json.dumps(_make_print(
        "Zachary Werenski", line=3.5, book="pb", side="yes",
        ts="2026-12-12T14:40:00+00:00",
    ))
    truncated_line = (
        f'{{"ts": "2026-12-12T14:41:00+00:00", "bb_event": "nhl:{date}-MTL-CBJ", '
        f'"market": "player_shots_on_goal", "player": "Half Written'
    )
    live_file.write_text(valid_line + "\n" + truncated_line, encoding="utf-8")

    # Merged snapshot path
    live_m, counts_m = run_card.banked_snapshot(date, tape_dir=tmp_path)
    assert counts_m["tape_lines_unparseable"] >= 1
    assert counts_m["live_prints"] == 1
    assert live_m[0]["player"] == "Zachary Werenski"

    # Single-file snapshot path
    live_f, counts_f = run_card.tape_snapshot(date, tape_path=live_file)
    assert counts_f["tape_lines_unparseable"] >= 1
    assert counts_f["live_prints"] == 1
    assert live_f[0]["player"] == "Zachary Werenski"


def test_verify_tape_only_books_skip_api_fallback(tmp_path: Path):
    """Dec 14, 2026 coverage-gap fix: fan/dk/hr are never consulted
    via the ParlayAPI props fallback (its payload never carries them);
    they resolve on the tape fold alone and keep as
    kept_confirmed_tape_only, never as independently verified."""
    date = "2026-12-12"
    ek = run_card.event_key("MTL", "CBJ")
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)

    cand = pd.DataFrame([
        _make_card_row(
            "Player Fan", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="fan", american=160, decimal=2.6,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=16.0,
        ),
        _make_card_row(
            "Player Dk", team="MTL", opp="CBJ", line=3.5, side="Over",
            book="dk", american=180, decimal=2.8,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=15.0,
        ),
        _make_card_row(
            "Player Hr", team="MTL", opp="CBJ", line=1.5, side="Under",
            book="hr", american=-110, decimal=1.91,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=14.0,
        ),
        # Tape check itself fails on price: still drops, existing code
        _make_card_row(
            "Player Moved", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="fan", american=160, decimal=2.6,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=13.0,
        ),
        # No tape print in window and no API leg to fall back on
        _make_card_row(
            "Player Absent", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="dk", american=160, decimal=2.6,
            print_ts="2026-12-12T14:30:00+00:00", ev_pct=12.0,
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)
    assert len(deduped) == 5

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        f.write(json.dumps(_make_print(
            "Player Fan", line=2.5, book="fan", side="yes",
            decimal=2.6, american=160, ts="2026-12-12T14:59:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Player Dk", line=3.5, book="dk", side="yes",
            decimal=2.8, american=180, ts="2026-12-12T14:59:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Player Hr", line=1.5, book="hr", side="no",
            decimal=1.91, american=-110, ts="2026-12-12T14:59:00+00:00",
        )) + "\n")
        f.write(json.dumps(_make_print(
            "Player Moved", line=2.5, book="fan", side="yes",
            decimal=2.4, american=140, ts="2026-12-12T14:59:00+00:00",
        )) + "\n")

    # A payload that WOULD confirm every row via the API if the gate
    # failed: the gate must keep the verifier entirely unconsulted.
    def _bm(key, outcomes):
        return {
            "key": key,
            "last_update": "2026-12-12T14:58:00Z",
            "markets": [{
                "key": "player_shots_on_goal",
                "last_update": "2026-12-12T14:58:00Z",
                "outcomes": outcomes,
            }],
        }

    def _out(name, desc, price, point):
        return {"name": name, "description": desc,
                "price": price, "point": point}

    fake_api = _FakeParlayVerifier({
        ek: {
            "id": "ev_tape_only",
            "bookmakers": [
                _bm("fanatics", [
                    _out("Over Player Fan", "Player Fan", 160, 2.5),
                    _out("Over Player Moved", "Player Moved", 160, 2.5),
                ]),
                _bm("draftkings", [
                    _out("Over Player Dk", "Player Dk", 180, 3.5),
                    _out("Over Player Absent", "Player Absent", 160, 2.5),
                ]),
                _bm("hardrock", [
                    _out("Under Player Hr", "Player Hr", -110, 1.5),
                ]),
            ],
        }
    })

    bank_ts_by_book = {
        ("player fan", 2.5, "Over", "fan"): "2026-12-12T14:50:00+00:00",
        ("player dk", 3.5, "Over", "dk"): "2026-12-12T14:50:00+00:00",
        ("player hr", 1.5, "Under", "hr"): "2026-12-12T14:50:00+00:00",
    }
    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        bank_ts_by_book=bank_ts_by_book,
        api_verifier=fake_api,
        cleared_floor=5,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=5)
    assert fake_api.calls_burned == 0
    assert fake_api.called_events == []
    assert vcounts["verify_api_calls_burned"] == 0
    assert len(out_df) == 3
    assert set(out_df["player"]) == {"Player Fan", "Player Dk", "Player Hr"}
    assert vcounts["verify_kept"] == 3
    assert vcounts["verify_kept_confirmed_tape_only"] == 3
    assert vcounts["verify_kept_confirmed_tape"] == 0
    assert vcounts["verify_kept_confirmed_api"] == 0
    assert vcounts["verify_drop_price_moved"] == 1
    assert vcounts["verify_drop_no_recent_print"] == 1
    assert vcounts["verify_drop_api_missing"] == 0
    assert vcounts["verify_drop_coverage_gap"] == 0
    dropped_txt = " | ".join(vcounts["verify_dropped"])
    assert "Player Moved 2.5 Over @ Fanatics (DROP_PRICE_MOVED)" in dropped_txt
    assert "Player Absent 2.5 Over @ DraftKings (DROP_NO_RECENT_PRINT)" \
        in dropped_txt
    line = run_card._format_verify_funnel_line(vcounts)
    assert "tape_only 3" in line
    assert "coverage_gap 0" in line


def test_verify_coverage_gap_and_covered_book_api_missing(tmp_path: Path):
    """A covered book whose bookmaker is absent from the fallback
    payload drops as DROP_COVERAGE_GAP (naming the book), while a
    covered book that IS in the payload but lacks the player still
    drops as DROP_API_MISSING via the API leg."""
    date = "2026-12-12"
    ek = run_card.event_key("MTL", "CBJ")
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)

    cand = pd.DataFrame([
        _make_card_row(
            "Gap Player", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="bov", american=200, decimal=3.0,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=12.0,
        ),
        _make_card_row(
            "Missing Player", team="MTL", opp="CBJ", line=2.5, side="Over",
            book="mgm", american=170, decimal=2.7,
            print_ts="2026-12-12T14:50:00+00:00", ev_pct=11.0,
        ),
    ])
    deduped = run_card.dedupe_card_rows(cand)

    live_file = tmp_path / "bestbook_books.jsonl"
    with open(live_file, "w", encoding="utf-8") as f:
        # Heartbeat keepalive only; neither row has a tape print
        f.write(json.dumps(_make_print(
            "Other Player", line=1.5, book="dk", side="yes",
            decimal=2.0, american=100, ts="2026-12-12T14:59:30+00:00",
        )) + "\n")

    # Payload carries betmgm (fresh, but no Missing Player outcome)
    # and does NOT carry bovada at all.
    fake_api = _FakeParlayVerifier({
        ek: {
            "id": "ev_gap",
            "bookmakers": [
                {
                    "key": "betmgm",
                    "last_update": "2026-12-12T14:58:00Z",
                    "markets": [
                        {
                            "key": "player_shots_on_goal",
                            "last_update": "2026-12-12T14:58:00Z",
                            "outcomes": [],
                        }
                    ],
                }
            ],
        }
    })

    out_df, vcounts = run_card.verify_card_rows(
        deduped,
        date=date,
        live_tape_path=live_file,
        now_dt=now_dt,
        api_verifier=fake_api,
        cleared_floor=2,
    )
    _check_verify_accounting(vcounts, expected_cleared_floor=2)
    assert len(out_df) == 0
    assert vcounts["verify_api_calls_burned"] == 1
    assert fake_api.called_events == [ek]
    assert vcounts["verify_drop_coverage_gap"] == 1
    assert vcounts["verify_drop_api_missing"] == 1
    dropped_txt = " | ".join(vcounts["verify_dropped"])
    assert "Gap Player 2.5 Over @ bov (DROP_COVERAGE_GAP)" in dropped_txt
    assert "Missing Player 2.5 Over @ BetMGM (DROP_API_MISSING)" in dropped_txt
    line = run_card._format_verify_funnel_line(vcounts)
    assert "coverage_gap 1" in line


def _make_deduped_card(ev_pcts: list[float]) -> pd.DataFrame:
    cand = pd.DataFrame([
        {
            "player": f"Player {i}",
            "team": "CBJ",
            "opp": "MTL",
            "line": 2.5,
            "side": "Over",
            "book": "pb",
            "decimal": 2.0,
            "ev_pct": ev,
            "gap_pp": 5.0,
        }
        for i, ev in enumerate(ev_pcts)
    ])
    return run_card.dedupe_card_rows(cand)


def test_cap_card_rows_trims_to_top_10_by_ev_pct():
    deduped = _make_deduped_card(
        [3.0, 25.0, 8.0, 40.0, 12.0, 1.0, 30.0, 18.0, 22.0, 6.0, 35.0, 15.0])
    assert len(deduped) == 12
    capped, trimmed = run_card.cap_card_rows(deduped)
    assert trimmed == 2
    assert len(capped) == run_card.CARD_SLATE_CAP == 10
    assert capped["ev_pct"].tolist() == [
        40.0, 35.0, 30.0, 25.0, 22.0, 18.0, 15.0, 12.0, 8.0, 6.0]
    assert capped["player"].tolist() == [
        "Player 3", "Player 10", "Player 6", "Player 1", "Player 8",
        "Player 7", "Player 11", "Player 4", "Player 2", "Player 9"]


def test_cap_card_rows_at_or_under_cap_is_unchanged():
    for ev_pcts in ([20.0, 10.0, 5.0],
                    [10.0, 9.0, 8.0, 7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0]):
        deduped = _make_deduped_card(list(ev_pcts))
        capped, trimmed = run_card.cap_card_rows(deduped)
        assert trimmed == 0
        pd.testing.assert_frame_equal(capped, deduped)


def test_eval_api_book_hardrock_key_and_coverage_gap():
    """PARLAY_BOOK_KEYS hr resolves to ParlayAPI's own "hardrock" key
    (Dec 14, 2026 diagnosis: it was "hardrockbet", the Odds API key),
    and _eval_api_book splits bookmaker-absent (coverage gap) from
    player-absent (API missing)."""
    now_dt = datetime(2026, 12, 12, 15, 0, 0, tzinfo=timezone.utc)
    assert run_card.PARLAY_BOOK_KEYS["hr"] == "hardrock"
    assert run_card.ParlayEventVerifier.book_key("hr") == "hardrock"

    event_obj = {
        "bookmakers": [
            {
                "key": "hardrock",
                "last_update": "2026-12-12T14:58:00Z",
                "markets": [
                    {
                        "key": "player_shots_on_goal",
                        "last_update": "2026-12-12T14:58:00Z",
                        "outcomes": [
                            {
                                "name": "Over Test Player",
                                "description": "Test Player",
                                "price": 150,
                                "point": 2.5,
                            }
                        ],
                    }
                ],
            }
        ]
    }
    assert run_card._eval_api_book(
        event_obj, "hardrock", {"test player"}, 2.5, "yes", 150, now_dt
    ) == "CONFIRMED_API"
    # Bookmaker absent from the payload: coverage gap, not missing
    assert run_card._eval_api_book(
        {"bookmakers": []}, "hardrock", {"test player"}, 2.5, "yes",
        150, now_dt
    ) == "DROP_COVERAGE_GAP"
    # Bookmaker present, player absent: still API missing
    assert run_card._eval_api_book(
        event_obj, "hardrock", {"other player"}, 2.5, "yes", 150, now_dt
    ) == "DROP_API_MISSING"
