"""ev.walkforward_bank (OPS-20 B): converters, PIT assertion, immutable
partitions, canary parity, gate read -- offline, on synthetic as-served records."""
import json

import pandas as pd
import pytest

from ev import walkforward_bank as WB
from nhl.props.hierarchical import NegBinDist

GK = "nhl:2026-11-23:TOR@NYI"
COMMENCE = "2026-11-24T00:00:00+00:00"
LAST_TS = "2026-11-23T23:10:00+00:00"
FIRST_TS = "2026-11-23T16:10:00+00:00"
MU, ALPHA, LINE = 24.0, 0.04, 23.5
P_MODEL = round(NegBinDist(MU, ALPHA).p_over(LINE), 5)
BANKED_AT = "2026-11-27T00:00:00+00:00"


def settled_row(**over):
    row = {"game_key": GK, "player_id": 11, "player": "Gus Goalie", "stat": "saves", "line": LINE,
           "version": "20261122T140537Z", "n_snaps": 9,
           "first": {"ts": FIRST_TS, "p_model": P_MODEL, "p_mkt": 0.51, "over_odds": -110, "under_odds": -110, "mu": MU},
           "last": {"ts": LAST_TS, "p_model": P_MODEL, "p_mkt": 0.49, "over_odds": -115, "under_odds": -105, "mu": MU},
           "actual": 27, "void": False, "won_over": 1.0, "settled_ts": "2026-11-24T13:30:00+00:00"}
    row.update(over)
    return row


def snapshot_row(**over):
    row = {"ts": LAST_TS, "game_key": GK, "commence": COMMENCE, "player_id": 11, "player": "Gus Goalie",
           "stat": "saves", "team": "TOR", "opp": "NYI", "line": LINE, "mu": MU, "alpha": ALPHA,
           "p_model": P_MODEL, "p_mkt": 0.49, "over_odds": -115, "under_odds": -105,
           "over_book": "dk", "under_book": "fd", "n_books": 5, "version": "20261122T140537Z"}
    row.update(over)
    return row


def convert_trained(rows=None, snaps=None):
    return WB.trained_records_from_paper_track(
        {"2026-11-23": rows if rows is not None else [settled_row()]},
        {"2026-11-23": snaps if snaps is not None else [snapshot_row()]},
        banked_at=BANKED_AT)


def test_trained_converter_stamps_provenance_and_pit():
    records, sidecars, cov = convert_trained()
    assert cov["rows_in"] == 1 and cov["rows_banked"] == 1 and cov["excluded"] == {}
    (rec,) = records
    assert rec["series"] == "trained" and rec["provenance"] == "paper_track_as_served"
    assert rec["p_model"] == P_MODEL and rec["p_market"] == 0.49
    assert rec["feature_cutoff_ts"] == LAST_TS and rec["event_start_ts"] == COMMENCE
    assert rec["graded"] is True and rec["won_over"] == 1.0 and rec["outcome_actual"] == 27.0
    assert rec["model_version"] == "20261122T140537Z" and rec["game_date"] == "2026-11-23"
    (side,) = sidecars
    assert side["prediction_id"] == rec["prediction_id"] and side["alpha_last"] == ALPHA
    assert side["mu_last"] == MU and side["n_snaps"] == 9
    WB.assert_pit(records)  # must not raise


def test_trained_converter_counts_void_and_missing_snapshot():
    records, _, cov = convert_trained(rows=[settled_row(actual=None, void=True, won_over=None)])
    assert records[0]["graded"] is False and records[0]["won_over"] is None
    records, _, cov = convert_trained(snaps=[])
    assert records == [] and cov["excluded"] == {"snapshot_join_missing": 1}


def test_prediction_id_is_deterministic():
    a = WB.prediction_id("nhl_saves", "trained", GK, "11", LINE)
    b = WB.prediction_id("nhl_saves", "trained", GK, "11", LINE)
    c = WB.prediction_id("nhl_saves", "board", GK, "11", LINE)
    assert a == b and a != c


def test_assert_pit_fails_loudly():
    base = {"prediction_id": "x", "feature_cutoff_ts": LAST_TS, "event_start_ts": COMMENCE}
    WB.assert_pit([base])
    with pytest.raises(WB.PITAssertionError):
        WB.assert_pit([dict(base, feature_cutoff_ts=COMMENCE)])            # equal is not before
    with pytest.raises(WB.PITAssertionError):
        WB.assert_pit([dict(base, feature_cutoff_ts="2026-11-24T01:00:00+00:00")])
    with pytest.raises(WB.PITAssertionError):
        WB.assert_pit([dict(base, feature_cutoff_ts=None)])


def test_board_converter_stamps_archive_time_and_joins_outcome():
    board = pd.DataFrame([{"day": "2026-11-23", "game_key": GK, "commence": COMMENCE, "player": "Gus Goalie",
                           "player_norm": "gus goalie", "team": "TOR", "opp": "NYI", "line": LINE,
                           "consensus_line": LINE, "is_alt": False, "proj_mean": 24.5, "p_model": 0.51,
                           "p_served": 0.50, "p_market": 0.49, "best_over_odds": -110, "best_over_book": "dk",
                           "best_under_odds": -110, "best_under_book": "fd", "n_books": 5,
                           "engine": "empirical_ewm_v2"}])
    records, sidecars, cov = WB.board_records_from_all_rows(
        board, {"2026-11-23": "2026-11-24T02:57:03+00:00"}, {(GK, "gus goalie"): 27.0}, banked_at=BANKED_AT)
    (rec,) = records
    assert rec["series"] == "board" and rec["p_served"] == 0.50 and rec["graded"] is True
    assert rec["won_over"] == 1.0 and rec["outcome_source"] == "paper_track_settled"
    # the archive stamp postdates commence: the PIT screen must reject this row
    assert WB.pit_passes(rec) is False
    assert sidecars[0]["archive_updated_at"] == "2026-11-24T02:57:03+00:00"


def _bank(tmp_path, records, sidecars):
    return WB.write_partition(records, sidecars, tmp_path, "nhl_saves", "abc123",
                              WB.feature_schema_hash(), manifest_extra={"test": True})


def test_write_partition_is_immutable_and_readable(tmp_path):
    records, sidecars, _ = convert_trained()
    pdir = _bank(tmp_path, records, sidecars)
    assert (pdir / "data.parquet").exists() and (pdir / "sidecar.parquet").exists()
    manifest = json.loads((pdir / "manifest.json").read_text())
    assert manifest["rows"] == 1 and manifest["code_git_sha"] == "abc123"
    with pytest.raises(FileExistsError):
        _bank(tmp_path, records, sidecars)
    main, side, manifests = WB.read_bank(tmp_path, "nhl_saves")
    assert len(main) == 1 and len(side) == 1 and manifests[0]["family"] == "nhl_saves"


def test_write_partition_refuses_pit_violation(tmp_path):
    records, sidecars, _ = convert_trained()
    records[0]["feature_cutoff_ts"] = COMMENCE
    with pytest.raises(WB.PITAssertionError):
        _bank(tmp_path, records, sidecars)


def _canary_bank(n_rows=8):
    records, sidecars = [], []
    for i in range(n_rows):
        mu, alpha, line = 22.0 + i, 0.04, 21.5 + i
        pid = WB.prediction_id("nhl_saves", "trained", f"nhl:2026-11-2{i % 10}:TOR@NYI", str(100 + i), line)
        records.append({"prediction_id": pid, "series": "trained", "line": line,
                        "p_model": round(NegBinDist(mu, alpha).p_over(line), 5)})
        sidecars.append({"prediction_id": pid, "mu_last": mu, "alpha_last": alpha})
    return pd.DataFrame(records), pd.DataFrame(sidecars)


def test_canary_passes_on_consistent_bank_and_fails_on_tamper():
    main, side = _canary_bank()
    result = WB.canary_check(main, side, n=5)
    assert result["passed"] is True and result["max_abs_diff"] <= 1e-6 and result["n"] == 5
    main.loc[0, "p_model"] = float(main.loc[0, "p_model"]) + 0.01
    result = WB.canary_check(main, side, n=50)
    assert result["passed"] is False and result["max_abs_diff"] > 1e-6


def test_gate_read_scores_from_table_only():
    rows, sides = [], []
    for i in range(40):
        won = 1.0 if i % 2 == 0 else 0.0
        rows.append({"series": "trained", "source_day": "2026-11-10", "won_over": won,
                     "p_model": 0.62 if won else 0.41, "p_market": 0.50,
                     "game_key": f"nhl:2026-11-10:T{i % 8}@NYI"})
    got = WB.gate_read(pd.DataFrame(rows), "trained", "2026-11-02", "2026-11-23")
    assert got["n"] == 40 and got["logloss_model"] < got["logloss_market"]
    assert WB.gate_read(pd.DataFrame(rows), "trained", "2026-12-01", "2026-12-31") == {"n": 0}
