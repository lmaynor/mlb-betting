"""Offline unit tests for W-C1 (MAK-02 / OPS-134 shadow-pair closure audit).

No network or GCS access: every test injects synthetic records, temporary files,
or temporary SQLite ledgers.
"""

from __future__ import annotations

import json
import math
import sqlite3
import sys
from pathlib import Path

import pytest

AUDIT_DIR = Path(__file__).resolve().parents[1]
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

import common_stats  # noqa: E402
import w_c1_audit as wc1  # noqa: E402


# ---- Helpers for synthetic records -----------------------------------------------------

def _blend_note(
    rho_derived=0.16,
    rho_market=0.22,
    rho_blend=0.19,
    *,
    sport: str = "nba",
    stat1: str = "points",
    stat2: str = "rebounds",
) -> dict:
    pair_type = " x ".join(sorted((stat1, stat2)))
    return {
        "sgp_market_blend": {
            "table_version": "v1",
            "pairs": [
                {
                    "sport": sport,
                    "leg_family": f"{sport.upper()}_PROP",
                    "pair_type": pair_type,
                    "scope": "diff_player",
                    "rho_derived": rho_derived,
                    "rho_market": rho_market,
                    "rho_blend": rho_blend,
                    "weight_market": 0.5,
                    "n_market": 120,
                    "allowance_market": 1.4,
                    "capped": False,
                    "disagreement_rho": abs(rho_derived - rho_market),
                }
            ],
            "disagreement_rho_max": abs(rho_derived - rho_market),
            "flagged": False,
        }
    }


def _make_pair_record(
    idx: int,
    *,
    ts: str = "2026-12-20T22:00:00Z",
    lock_ts: str | None = "2026-12-20T23:00:00Z",
    game_id: str | None = None,
    sport: str = "nba",
    player1: str | None = None,
    player2: str | None = None,
    stat1: str = "points",
    stat2: str = "rebounds",
    line1: float = 20.5,
    line2: float = 8.5,
    side1: str = "yes",
    side2: str = "yes",
    p_quoted: float = 0.252,
    p_fair_est: float | None = 0.250,
    p_fair_pow: float | None = None,
    y_joint: int | None = None,
    close_leg1: tuple[float, float | None] | None = (0.52, 0.52),
    close_leg2: tuple[float, float | None] | None = (0.52, 0.52),
    with_blend_note: bool = True,
    slate_date: str | None = None,
    quote_id: str | None = None,
    extra_legs: list[dict] | None = None,
) -> dict:
    gid = game_id or f"{sport}:2026-12-20:AWAY{idx}@HOME{idx}"
    p1 = player1 or f"player_a_{idx}"
    p2 = player2 or f"player_b_{idx}"

    def _leg(player, stat, line, side, close):
        leg = {
            "market_class": "player_prop",
            "sport": sport,
            "game_key": gid,
            "player_norm": player,
            "stat": stat,
            "strike": line,
            "side": side,
        }
        if close is not None:
            cy, cn = close
            leg["close_yes"] = cy
            if cn is not None:
                leg["close_no"] = cn
        return leg

    legs = [
        _leg(p1, stat1, line1, side1, close_leg1),
        _leg(p2, stat2, line2, side2, close_leg2),
    ]
    if extra_legs:
        legs.extend(extra_legs)

    rec = {
        "quote_id": quote_id or f"q-{idx}",
        "rfq_id": f"rfq-{idx}",
        "ts": ts,
        "game_id": gid,
        "sport": sport,
        "p_quoted": p_quoted,
        "legs": legs,
    }
    if lock_ts is not None:
        rec["lock_ts"] = lock_ts
    if slate_date is not None:
        rec["slate_date"] = slate_date
    if p_fair_est is not None:
        rec["p_fair_witness"] = p_fair_est
    if p_fair_pow is not None:
        rec["p_fair_witness_power_devig"] = p_fair_pow
    if y_joint is not None:
        rec["y_joint"] = y_joint
    if with_blend_note:
        rec["notes"] = _blend_note(sport=sport, stat1=stat1, stat2=stat2)
    return rec


def _make_n_records(
    n: int,
    *,
    overpayment_est: float = 0.002,
    overpayment_pow: float | None = None,
    p_fair: float = 0.25,
    n_slates: int = 10,
    with_outcomes: bool = True,
    outcome_bias: float = 0.02,
    sport: str = "nba",
    stat1: str = "points",
    stat2: str = "rebounds",
    start_idx: int = 0,
) -> list[dict]:
    """Create ``n`` unique graded synthetic pair records across ``n_slates`` slates."""
    recs = []
    p_q = p_fair + overpayment_est
    p_pow = None if overpayment_pow is None else (p_q - overpayment_pow)
    hit_prob = min(max(p_q + outcome_bias, 0.0), 1.0)
    for i in range(n):
        idx = start_idx + i
        day = 14 + (i % n_slates)
        sdate = f"2026-12-{day:02d}"
        # Deterministic alternating outcome stream close to hit_prob.
        y = None
        if with_outcomes:
            target_hits = round((i + 1) * hit_prob)
            prev_hits = round(i * hit_prob)
            y = 1 if target_hits > prev_hits else 0
        recs.append(
            _make_pair_record(
                idx,
                ts=f"{sdate}T21:00:00Z",
                lock_ts=f"{sdate}T23:00:00Z",
                slate_date=sdate,
                game_id=f"{sport}:{sdate}:AW{idx}@HM{idx}",
                sport=sport,
                stat1=stat1,
                stat2=stat2,
                p_quoted=p_q,
                p_fair_est=p_fair,
                p_fair_pow=p_pow,
                y_joint=y,
            )
        )
    return recs


# ---- common_stats tests ----------------------------------------------------------------

def test_percentile_linear_and_edge_cases():
    assert common_stats.percentile([], 50) is None
    assert common_stats.percentile([None, float("nan")], 50) is None
    assert common_stats.percentile([42.0], 90) == 42.0
    xs = [10, 20, 30, 40]
    assert common_stats.percentile(xs, 0) == 10.0
    assert common_stats.percentile(xs, 50) == 25.0
    assert common_stats.percentile(xs, 100) == 40.0
    assert math.isclose(common_stats.percentile(xs, 90), 37.0, rel_tol=1e-9)
    with pytest.raises(ValueError):
        common_stats.percentile(xs, 101)


def test_clustered_bootstrap_ci_determinism_and_edges():
    vals = [0.01, 0.02, 0.03, -0.02, -0.01, 0.0]
    clusters = ["d1", "d1", "d1", "d2", "d2", "d2"]
    r1 = common_stats.clustered_bootstrap_ci(vals, clusters, n_boot=500, seed=123)
    r2 = common_stats.clustered_bootstrap_ci(
        list(reversed(vals)), list(reversed(clusters)), n_boot=500, seed=123
    )
    assert r1 == r2
    assert r1["ci_low"] <= r1["point"] <= r1["ci_high"]
    assert r1["n_clusters"] == 2
    assert r1["n_obs"] == 6

    empty = common_stats.clustered_bootstrap_ci([], [])
    assert empty["point"] is None and empty["ci_low"] is None and empty["ci_high"] is None

    single = common_stats.clustered_bootstrap_ci([0.1, 0.2], ["s1", "s1"])
    assert single["ci_low"] == single["point"] == single["ci_high"]


def test_holm_bonferroni_mapping_and_list():
    res = common_stats.holm_bonferroni([0.01, 0.04, 0.03], alpha=0.05)
    # sorted: 0.01 (x3=0.03 <= 0.05/3=0.0167 -> reject), 0.03 (x2=0.06 > 0.025 -> fail), 0.04 (x1=0.04 -> adj monotone 0.06)
    assert math.isclose(res[0]["p_adj"], 0.03)
    assert res[0]["reject"] is True
    assert math.isclose(res[1]["p_adj"], 0.06)
    assert res[1]["reject"] is False
    assert math.isclose(res[2]["p_adj"], 0.06)
    assert res[2]["reject"] is False

    mres = common_stats.holm_bonferroni({"a": 0.005, "b": 0.2, "c": None}, alpha=0.05)
    assert mres["a"]["reject"] is True
    assert mres["b"]["reject"] is False
    assert mres["c"]["p_adj"] is None and mres["c"]["reject"] is False


# ---- Marker detection & source rules ---------------------------------------------------

def test_marker_detection_counts_blend_note_and_rejects_venue_fire():
    blend_rec = _make_pair_record(1, with_blend_note=True)
    venue_fire = _make_pair_record(2, with_blend_note=False)
    venue_fire["kind"] = "rfq"
    venue_fire["is_fire"] = True

    src = wc1.SourceSpec(
        source_id="fake:mixed",
        source_type="records",
        countable=True,
        records=[blend_rec, venue_fire],
    )
    out = wc1.run_audit(run_date="2026-12-29", sources=[src])
    assert out["sources"][0]["rows_scanned"] == 2
    assert out["sources"][0]["marker_hits"] == 1
    assert out["sources"][0]["countable_emissions"] == 1
    assert out["n_unique_pairs"] == 1


def test_non_countable_venue_tape_never_counts_even_with_marker():
    blend_rec = _make_pair_record(1, with_blend_note=True)
    venue_rec = _make_pair_record(2, with_blend_note=False)
    src = wc1.SourceSpec(
        source_id="fake:gcs_venue_tape",
        source_type="gcs_derived_parquet",
        countable=False,
        records=[],
    )
    # Use records source type with countable=False to verify enforcement without GCS.
    src_nc = wc1.SourceSpec(
        source_id="fake:venue_tape",
        source_type="records",
        countable=False,
        records=[blend_rec, venue_rec],
    )
    assert src.countable is False
    out = wc1.run_audit(run_date="2026-12-29", sources=[src_nc])
    assert out["sources"][0]["rows_scanned"] == 2
    assert out["sources"][0]["marker_hits"] == 1
    assert out["sources"][0]["unexpected_marker_hits"] == 1
    assert out["sources"][0]["countable_emissions"] == 0
    assert out["n_unique_pairs"] == 0
    assert any("UNEXPECTED" in w for w in out["warnings"])


def test_sqlite_ledger_shadow_mode_counts_and_non_shadow_excluded(tmp_path: Path):
    db_path = tmp_path / "ledger.sqlite"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """CREATE TABLE rfq_quotes (
            quote_id TEXT PRIMARY KEY, rfq_id TEXT, mode TEXT, state TEXT,
            ts TEXT, ts_epoch REAL, kind TEXT, market_ticker TEXT, held_side TEXT,
            yes_bid REAL, no_bid REAL, contracts REAL, collateral REAL, ev REAL,
            p_yes_true REAL, games_json TEXT, players_json TEXT, legs_json TEXT, note TEXT
        )"""
    )
    legs_json = json.dumps([
        {
            "ticker": "KXNBAPTS-26DEC20-LAL-LJ-25",
            "game_key": "nba:2026-12-20:BOS@LAL",
            "player_norm": "lebron james",
            "sport": "nba",
            "market_class": "player_prop",
            "stat": "points",
            "strike": 24.5,
            "side": "yes",
        },
        {
            "ticker": "KXNBAREB-26DEC20-LAL-AD-10",
            "game_key": "nba:2026-12-20:BOS@LAL",
            "player_norm": "anthony davis",
            "sport": "nba",
            "market_class": "player_prop",
            "stat": "rebounds",
            "strike": 9.5,
            "side": "yes",
        },
    ])
    ts_after = wc1.parse_timestamp_epoch("2026-12-20T22:00:00Z")
    # Row 1: shadow mode -> MUST count. (Note: raw sqlite legs use legs_json.)
    conn.execute(
        "INSERT INTO rfq_quotes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("q1", "r1", "shadow", "open", "2026-12-20T22:00:00Z", ts_after, "combo",
         "MVE-1", "no", 0.0, 0.74, 10.0, 7.4, 0.02, 0.24, "[]", "[]", legs_json, ""),
    )
    # Row 2: record mode -> MUST NOT count.
    conn.execute(
        "INSERT INTO rfq_quotes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("q2", "r2", "record", "open", "2026-12-20T22:05:00Z", ts_after + 300, "combo",
         "MVE-2", "no", 0.0, 0.74, 10.0, 7.4, 0.02, 0.24, "[]", "[]", legs_json, ""),
    )
    conn.commit()
    conn.close()

    # Read-only sqlite row dict uses legs_json; verify detect_marker directly and via loader.
    src = wc1.SourceSpec(
        source_id="test:ledger",
        source_type="ledger_sqlite",
        path_or_uri=str(db_path),
        countable=True,
    )
    # Also ensure _extract_legs handles legs_json cleanly!
    row = {"legs_json": legs_json, "mode": "shadow", "ts_epoch": ts_after}
    assert wc1.detect_marker(row, from_ledger=True) == "ledger_shadow"
    assert wc1.detect_marker({"mode": "record"}, from_ledger=True) is None
    assert wc1.detect_marker({"mode": "shadow"}, from_ledger=False) is None

    out = wc1.run_audit(run_date="2026-12-29", sources=[src])
    assert out["sources"][0]["rows_scanned"] == 2
    assert out["sources"][0]["marker_hits"] == 1
    assert out["sources"][0]["countable_emissions"] == 1
    assert out["n_unique_pairs"] == 1


def test_cutoff_strictly_after_and_3plus_legs_excluded():
    at_cutoff = _make_pair_record(1, ts="2026-12-13T18:42:00Z", lock_ts="2026-12-13T20:00:00Z")
    before_cutoff = _make_pair_record(2, ts="2026-12-13T18:41:59Z", lock_ts="2026-12-13T20:00:00Z")
    after_cutoff = _make_pair_record(3, ts="2026-12-13T18:42:01Z", lock_ts="2026-12-13T20:00:00Z")
    three_leg = _make_pair_record(
        4,
        ts="2026-12-14T18:00:00Z",
        lock_ts="2026-12-14T20:00:00Z",
        extra_legs=[{
            "market_class": "player_prop",
            "sport": "nba",
            "game_key": "nba:2026-12-20:AWAY4@HOME4",
            "player_norm": "player_c_4",
            "stat": "assists",
            "strike": 5.5,
            "side": "yes",
            "close_yes": 0.5,
            "close_no": 0.54,
        }],
    )
    src = wc1.SourceSpec(
        source_id="fake:cutoff",
        source_type="records",
        countable=True,
        records=[at_cutoff, before_cutoff, after_cutoff, three_leg],
    )
    out = wc1.run_audit(run_date="2026-12-29", sources=[src])
    assert out["n_excluded_pre_cutoff"] == 2
    assert out["n_excluded_3plus_legs"] == 1
    assert out["n_unique_pairs"] == 1


# ---- Dedup, pre-lock aggregation & grading ---------------------------------------------

def test_dedup_reversed_legs_and_last_pre_lock_aggregation():
    # Same pair, leg order reversed, three quotes: two pre-lock and one post-lock.
    r1 = _make_pair_record(
        1,
        quote_id="q1",
        ts="2026-12-20T20:00:00Z",
        lock_ts="2026-12-20T23:00:00Z",
        game_id="nba:2026-12-20:BOS@LAL",
        player1="lebron james",
        player2="anthony davis",
        stat1="points",
        stat2="rebounds",
        line1=24.5,
        line2=9.5,
        p_quoted=0.250,
        p_fair_est=0.250,
    )
    r2_rev = _make_pair_record(
        2,
        quote_id="q2",
        ts="2026-12-20T22:30:00Z",
        lock_ts="2026-12-20T23:00:00Z",
        game_id="nba:2026-12-20:BOS@LAL",
        player1="anthony davis",
        player2="lebron james",
        stat1="rebounds",
        stat2="points",
        line1=9.5,
        line2=24.5,
        p_quoted=0.260,
        p_fair_est=0.250,
    )
    r3_post_lock = _make_pair_record(
        3,
        quote_id="q3",
        ts="2026-12-20T23:10:00Z",
        lock_ts="2026-12-20T23:00:00Z",
        game_id="nba:2026-12-20:BOS@LAL",
        player1="lebron james",
        player2="anthony davis",
        stat1="points",
        stat2="rebounds",
        line1=24.5,
        line2=9.5,
        p_quoted=0.350,
        p_fair_est=0.250,
    )
    # Distinct line -> must NOT collapse.
    r4_diff_line = _make_pair_record(
        4,
        quote_id="q4",
        ts="2026-12-20T21:00:00Z",
        lock_ts="2026-12-20T23:00:00Z",
        game_id="nba:2026-12-20:BOS@LAL",
        player1="lebron james",
        player2="anthony davis",
        stat1="points",
        stat2="rebounds",
        line1=25.5,
        line2=9.5,
        p_quoted=0.220,
        p_fair_est=0.220,
    )
    src = wc1.SourceSpec(
        source_id="fake:dedup",
        source_type="records",
        countable=True,
        records=[r1, r2_rev, r3_post_lock, r4_diff_line],
    )
    out = wc1.run_audit(run_date="2026-12-29", sources=[src])
    assert out["n_raw_emissions"] == 4
    assert out["n_unique_pairs"] == 2

    # Check _aggregate_pairs directly for exact primary vs quote-mean sensitivity.
    collected = []
    rep = wc1._empty_source_report(src)
    for r in [r1, r2_rev, r3_post_lock]:
        wc1._process_record(r, src, rep, collected)
    agg = wc1._aggregate_pairs(collected)
    assert len(agg) == 1
    assert agg[0]["quote_id"] == "q2"  # last pre-lock quote, ignoring post-lock q3
    assert math.isclose(agg[0]["overpayment_est"], 0.010, rel_tol=1e-9)
    assert math.isclose(agg[0]["overpayment_est_mean"], 0.005, rel_tol=1e-9)


def test_grading_requires_witness_on_both_legs():
    both_ok = _make_pair_record(1, close_leg1=(0.52, 0.52), close_leg2=(0.50, 0.54))
    missing_one = _make_pair_record(2, close_leg1=(0.52, 0.52), close_leg2=None)
    yes_only = _make_pair_record(
        3, close_leg1=(0.52, None), close_leg2=(0.30, None), p_fair_est=None
    )
    src = wc1.SourceSpec(
        source_id="fake:grade",
        source_type="records",
        countable=True,
        records=[both_ok, missing_one, yes_only],
    )
    out = wc1.run_audit(run_date="2026-12-29", sources=[src])
    assert out["n_unique_pairs"] == 3
    assert out["n_graded_pairs"] == 2
    assert out["n_ungraded_pairs"] == 1


# ---- Low-flow & full-bar branches (n = 0, 55, 120) -------------------------------------

def test_branch_n0_unverified_low_flow():
    out = wc1.run_audit(
        run_date="2026-12-29",
        sources=[wc1.SourceSpec("fake:empty", "records", countable=True, records=[])],
    )
    assert out["n_unique_pairs"] == 0
    assert out["n_graded_pairs"] == 0
    assert out["track"] == "UNVERIFIED_LOW_FLOW"
    assert out["bars_evaluated"] is False
    assert out["closure_claim"] == "NONE"
    assert out["bar_evaluation"] is None
    assert out["review_date"] == "2027-01-19"


def test_branch_n55_provisional_low_n_tighter_bars():
    # 0.2c overpayment -> passes tighter 0.25c / 0.5c / 2.0c provisional bars.
    pass_recs = _make_n_records(55, overpayment_est=0.002, overpayment_pow=0.002)
    out_pass = wc1.run_audit(
        run_date="2026-12-29",
        sources=[wc1.SourceSpec("fake:p55", "records", countable=True, records=pass_recs)],
    )
    assert out_pass["n_graded_pairs"] == 55
    assert out_pass["track"] == "PROVISIONAL_LOW_N_AUDIT"
    assert out_pass["bars_evaluated"] is True
    assert out_pass["closure_claim"] == "PROVISIONAL_PASS"
    assert out_pass["bar_evaluation"]["thresholds"]["median_c"] == 0.25
    assert out_pass["review_date"] == "2027-01-19"

    # 0.4c overpayment -> would pass full 0.5c bar, MUST fail provisional 0.25c bar.
    fail_recs = _make_n_records(55, overpayment_est=0.004, overpayment_pow=0.004)
    out_fail = wc1.run_audit(
        run_date="2026-12-29",
        sources=[wc1.SourceSpec("fake:f55", "records", countable=True, records=fail_recs)],
    )
    assert out_fail["track"] == "PROVISIONAL_LOW_N_AUDIT"
    assert out_fail["closure_claim"] == "PROVISIONAL_FAIL"
    assert out_fail["bar_evaluation"]["overpayment_checks"]["median_pass"] is False


def test_branch_n120_full_closure_bar_and_convention_risk():
    recs = _make_n_records(
        120,
        overpayment_est=0.004,    # 0.4c <= 0.5c
        overpayment_pow=-0.003,   # -0.3c -> divergence 0.7c > 0.5c => convention_risk
        outcome_bias=0.02,        # realized hit rate >= quoted => CI upper >= 0
    )
    out = wc1.run_audit(
        run_date="2026-12-29",
        sources=[wc1.SourceSpec("fake:p120", "records", countable=True, records=recs)],
    )
    assert out["n_graded_pairs"] == 120
    assert out["track"] == "FULL_CLOSURE_BAR"
    assert out["bars_evaluated"] is True
    assert out["closure_claim"] == "PASS"
    ev = out["bar_evaluation"]
    assert ev["overpayment_checks"]["all_pass"] is True
    assert ev["realized_joint_hit_rate"]["status"] == "PASS"
    assert ev["vig_convention_sensitivity"]["convention_risk"] is True
    assert ev["vig_convention_sensitivity"]["median_divergence_c"] > 0.5
    assert any("CONVENTION_RISK" in w for w in out["warnings"])

    # Hit-rate failure case: realized outcomes far below quoted price -> CI upper < 0.
    hr_fail_recs = _make_n_records(
        120,
        overpayment_est=0.002,
        overpayment_pow=0.002,
        p_fair=0.50,
        outcome_bias=-0.45,
    )
    out_hr_fail = wc1.run_audit(
        run_date="2026-12-29",
        sources=[wc1.SourceSpec("fake:hrfail", "records", countable=True, records=hr_fail_recs)],
    )
    assert out_hr_fail["bar_evaluation"]["overpayment_checks"]["all_pass"] is True
    assert out_hr_fail["bar_evaluation"]["realized_joint_hit_rate"]["status"] == "FAIL"
    assert out_hr_fail["closure_claim"] == "FAIL"


# ---- Per-class scoping & determinism ---------------------------------------------------

def test_per_class_scoping_and_scope_guards():
    # Class A: 30 graded pairs (>= 25 -> eligible & PASS).
    # Class B: 10 graded pairs (< 25 -> INSUFFICIENT_CLASS_N).
    recs_a = _make_n_records(
        30, sport="nba", stat1="points", stat2="rebounds", overpayment_est=0.002, start_idx=0
    )
    recs_b = _make_n_records(
        10, sport="nfl", stat1="pass_yds", stat2="rec_yds", overpayment_est=0.002, start_idx=100
    )
    out = wc1.run_audit(
        run_date="2026-12-29",
        sources=[wc1.SourceSpec("fake:cls", "records", countable=True, records=recs_a + recs_b)],
    )
    assert len(out["per_class"]) == 2
    cls_a = out["per_class"]["nba|diff_player:points_x_rebounds"]
    cls_b = out["per_class"]["nfl|diff_player:pass_yds_x_rec_yds"]
    assert cls_a["n_graded_pairs"] == 30
    assert cls_a["closure_eligible"] is True
    assert cls_b["n_graded_pairs"] == 10
    assert cls_b["closure_eligible"] is False
    assert cls_b["status"] == "INSUFFICIENT_CLASS_N"
    assert out["scope_guard"]["unmeasured_classes_closed"] is False
    assert out["scope_guard"]["three_plus_leg_combos_closed"] is False
    assert out["scope_guard"]["venue_tape_countable"] is False


def test_determinism_and_cli_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    recs = _make_n_records(12, overpayment_est=0.003)
    src = wc1.SourceSpec("fake:det", "records", countable=True, records=recs)
    r1 = wc1.run_audit(run_date="2026-12-29", sources=[src])
    r2 = wc1.run_audit(run_date="2026-12-29", sources=[src])
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)

    # CLI smoke test with default sources monkeypatched to empty list (no disk/GCS scan).
    monkeypatch.setattr(wc1, "discover_default_sources", lambda skip_gcs=False: [src])
    rc = wc1.main(["--run-date", "2026-12-29", "--out", str(tmp_path), "--skip-gcs"])
    assert rc == 0
    written = json.loads((tmp_path / "w_c1_result.json").read_text(encoding="utf-8"))
    assert written["audit_id"] == "W-C1"
    assert written["review_date"] == "2027-01-19"
    assert written["n_unique_pairs"] == 12
