"""Tests for the NHL SOG prospective evidence bank."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import prospective_bank as pb  # noqa: E402


# ------------------------------------------------------------------
# slice math + kill rule (adjudicated absolute form)
# ------------------------------------------------------------------
def _slate(n_broad=200, n_other=3000, b2=-0.06, b5=-0.02, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_broad + n_other):
        broad = i < n_broad
        realized = float(rng.random() < 0.5)
        rows.append({
            "game_id": 1000 + i // 20, "player_id": 5000 + i,
            "line": 1.5, "is_main_line": True, "pos_group": "F",
            "p_over_served": 0.5, "p_over_v2_frozen": 0.5 + b2,
            "p_over_v5_frozen": 0.5 + b5,
            "lineup_state": "GRADED", "line_change": False,
            "pp_change": False, "mate_out": broad,
            "mate_out_strict": broad and i % 4 == 0,
            "pp_move": 0, "returning": False,
            "any_change": broad, "control": not broad,
        })
    slate = pd.DataFrame(rows)
    # force exact biases: realized all 0.5-mean via construction below
    slate["p_over_v2_frozen"] = 0.5 + b2
    slate["p_over_v5_frozen"] = 0.5 + b5
    out = slate[["game_id", "player_id"]].copy()
    out["sog"] = 2  # realized = 1.0 for every row at line 1.5
    # with realized == 1, bias = p - 1; shift probs so biases match:
    slate["p_over_v2_frozen"] = 1.0 + b2
    slate["p_over_v5_frozen"] = 1.0 + b5
    slate["p_over_served"] = 1.0
    return slate, out


def test_kill_rule_absolute_survives():
    slate, out = _slate(b2=-0.06, b5=-0.02)
    res = pb.compute_slices(slate, out)
    assert res["kill_rule"]["B2_pp"] == pytest.approx(-6.0)
    assert res["kill_rule"]["B5_pp"] == pytest.approx(-2.0)
    assert res["kill_rule"]["verdict"] == "SURVIVES"


def test_kill_rule_absolute_kills():
    slate, out = _slate(b2=-0.06, b5=-0.04)
    res = pb.compute_slices(slate, out)
    assert res["kill_rule"]["verdict"] == "KILLED"


def test_kill_rule_positive_overshoot_kills():
    # absolute form: an overshoot to +4pp against B2 -6pp also dies
    slate, out = _slate(b2=-0.06, b5=0.04)
    res = pb.compute_slices(slate, out)
    assert res["kill_rule"]["verdict"] == "KILLED"


def test_kill_rule_floors_not_met():
    slate, out = _slate(n_broad=40, n_other=200, b2=-0.06, b5=-0.02)
    res = pb.compute_slices(slate, out)
    assert "DESCRIPTIVE ONLY" in res["kill_rule"]["verdict"]


def test_kill_rule_moot():
    slate, out = _slate(b2=-0.002, b5=-0.001)
    res = pb.compute_slices(slate, out)
    assert res["kill_rule"]["verdict"].startswith("MOOT")


def test_slice_membership_counts():
    slate, out = _slate()
    res = pb.compute_slices(slate, out)
    assert res["slices"]["mate_out_broad"]["rows"] == 200
    assert res["slices"]["control"]["rows"] == 3000
    assert res["slices"]["pooled"]["rows"] == 3200


# ------------------------------------------------------------------
# capture: schema, main-line flag, append-only, prediction-time state
# ------------------------------------------------------------------
@pytest.fixture()
def fixture_bank(tmp_path, monkeypatch):
    """A two-game BNK-23-format lineup bank: in game 1, players A and
    B share a line; in game 2 (the slate), B is newly OUT, so A's
    mate_out must be True as known at prediction time."""
    bank = tmp_path / "bank"
    bank.mkdir()
    # real identities so name2id resolves against players_master
    pm = pd.read_csv(pb.RES07_NHL / "players_master.csv")
    tor = pm[pm.team == "TOR"].head(3)
    names = list(tor.full_name)
    ids = {n: int(i) for n, i in zip(tor.full_name, tor.player_id)}
    d1, d2 = "2026-12-16", "2026-12-18"
    line_rows, inj_rows, idx_rows, gb_rows = [], [], [], []
    for d, stamp in ((d1, "20261216T140000Z"), (d2, "20261218T140000Z")):
        for j, n in enumerate(names):
            if d == d2 and j == 1:
                continue  # B absent from slate lines (he is OUT)
            line_rows.append({
                "date": d, "team": "TOR", "snapshot_stamp": stamp,
                "captured_utc": f"{d}T14:00:00+00:00", "section": "F",
                "unit": "Forwards 1", "unit_no": 1, "slot": "", "pos": "",
                "player": n, "dfo_id": "", "gtd": "",
                "injury_status": "", "source_file": "fixture"})
        idx_rows.append({
            "date": d, "team": "TOR", "snapshot_stamp": stamp,
            "captured_utc": f"{d}T14:00:00+00:00", "hash": "fixturehash",
            "n_line_rows": 3, "n_injuries": 0, "n_players": 3,
            "source_file": "fixture"})
        gb_rows.append({"date": d, "team": "TOR",
                        "start_utc": f"{d}T23:00:00.000Z"})
    inj_rows.append({
        "date": d2, "team": "TOR", "snapshot_stamp": "20261218T140000Z",
        "captured_utc": f"{d2}T14:00:00+00:00", "player": names[1],
        "dfo_id": "", "status": "OUT", "gtd": "", "news": "",
        "source_file": "fixture"})
    pd.DataFrame(line_rows).to_csv(bank / "lineup_lines.csv", index=False)
    pd.DataFrame(inj_rows).to_csv(bank / "lineup_injuries.csv",
                                  index=False)
    pd.DataFrame(idx_rows).to_csv(bank / "lineup_snapshot_index.csv",
                                  index=False)
    pd.DataFrame(gb_rows).to_csv(bank / "goalie_board.csv", index=False)
    monkeypatch.setattr(pb, "GOALIE_BANK", bank)

    box = pd.DataFrame([
        {"game_id": 2026020501, "date": pd.Timestamp(d1), "team_id": 10,
         "team_abbr": "TOR", "season_year": 2026},
        {"game_id": 2026020501, "date": pd.Timestamp(d1), "team_id": 7,
         "team_abbr": "BUF", "season_year": 2026},
        {"game_id": 2026020570, "date": pd.Timestamp(d2), "team_id": 10,
         "team_abbr": "TOR", "season_year": 2026},
        {"game_id": 2026020570, "date": pd.Timestamp(d2), "team_id": 7,
         "team_abbr": "BUF", "season_year": 2026},
    ])
    monkeypatch.setattr(pb, "_team_seq_box", lambda date, fx: box)
    return {"names": names, "ids": ids, "d2": d2}


def _capture_args(fx_ids):
    names, ids, d2 = fx_ids["names"], fx_ids["ids"], fx_ids["d2"]
    probs = pd.DataFrame([
        {"player": n, "player_norm": pb._load_module(
            "sog_v5_model", pb.V5_DIR / "sog_v5_model.py").norm(n),
         "team": "TOR", "opp": "BUF", "is_home": True,
         "game_id": 2026020570, "event_key": "BUF@TOR", "mu": 2.0,
         "line": ln, "p_over": 0.5}
        for n in names for ln in (0.5, 1.5, 2.5)])
    priced = pd.DataFrame([
        {"game_id": 2026020570, "player_id": ids[n], "player_name": n,
         "position": "C"} for n in names])
    fx = pd.DataFrame([{"game_id_fx": 2026020570, "away_abbr": "BUF",
                        "home_abbr": "TOR",
                        "start_utc": f"{d2}T23:00:00.000Z"}])
    counts = {"box_max_date": "2026-12-11", "served_level": 1.0,
              "served_alpha": 0.06, "served_fit_n": 100,
              "snapshot_source": "fixture"}
    return probs, priced, fx, counts


def test_capture_schema_and_state(fixture_bank, tmp_path):
    probs, priced, fx, counts = _capture_args(fixture_bank)
    man = pb.capture_slate(
        fixture_bank["d2"], probs=probs, ev_df=pd.DataFrame(),
        priced=priced, counts=counts, fx=fx, starters={}, flag_of={},
        out_root=tmp_path / "root", refresh=False)
    slate = pd.read_parquet(
        tmp_path / "root" / "slates" / f"{fixture_bank['d2']}.parquet")
    for col in ("prediction_ts_utc", "model_config_hash",
                "price_snapshot_id", "lineup_state", "mate_out",
                "opp_goalie_class", "avail_box_through",
                "p_over_v2_frozen", "role_multiplier"):
        assert col in slate.columns
    main = slate[slate.is_main_line]
    a = main[main.player_name == fixture_bank["names"][0]].iloc[0]
    assert a.lineup_state == "GRADED"
    assert bool(a.mate_out) is True  # B newly OUT, known pre-game
    assert man["mode"] == "production"
    assert "No earlier slate is backfilled" in man["bank_start_note"]


def test_capture_append_only(fixture_bank, tmp_path):
    probs, priced, fx, counts = _capture_args(fixture_bank)
    kw = dict(probs=probs, ev_df=pd.DataFrame(), priced=priced,
              counts=counts, fx=fx, starters={}, flag_of={},
              out_root=tmp_path / "root", refresh=False)
    pb.capture_slate(fixture_bank["d2"], **kw)
    with pytest.raises(FileExistsError):
        pb.capture_slate(fixture_bank["d2"], **kw)


def test_manifest_written(fixture_bank, tmp_path):
    probs, priced, fx, counts = _capture_args(fixture_bank)
    pb.capture_slate(fixture_bank["d2"], probs=probs,
                     ev_df=pd.DataFrame(), priced=priced, counts=counts,
                     fx=fx, starters={}, flag_of={},
                     out_root=tmp_path / "root", refresh=False)
    man = json.loads((tmp_path / "root" / "slates" /
                      f"{fixture_bank['d2']}.manifest.json").read_text())
    assert man["schema_version"] == pb.SCHEMA_VERSION


def test_capture_card_arm_selections(fixture_bank, tmp_path):
    """Schema v2: each card arm's selections bank on the rung rows,
    labelled by arm, so the model card and the consensus-only
    control card can be graded against each other on one universe."""
    probs, priced, fx, counts = _capture_args(fixture_bank)
    names = fixture_bank["names"]
    card_model = pd.DataFrame([
        {"player": names[0], "event_key": "BUF@TOR", "line": 1.5,
         "side": "Over", "book": "dk", "american": 130,
         "decimal": 2.30}])
    card_control = pd.DataFrame([
        {"player": names[0], "event_key": "BUF@TOR", "line": 1.5,
         "side": "Under", "book": "mgm", "american": 130,
         "decimal": 2.30},
        {"player": names[1], "event_key": "BUF@TOR", "line": 2.5,
         "side": "Over", "book": "fd", "american": -105,
         "decimal": 1.95}])
    man = pb.capture_slate(
        fixture_bank["d2"], probs=probs, ev_df=pd.DataFrame(),
        priced=priced, counts=counts, fx=fx, starters={}, flag_of={},
        out_root=tmp_path / "root", refresh=False,
        card_model=card_model, card_control=card_control)
    assert man["cards"]["model_rows"] == 1
    assert man["cards"]["control_rows"] == 2
    slate = pd.read_parquet(
        tmp_path / "root" / "slates" / f"{fixture_bank['d2']}.parquet")

    def sel(player, line, col):
        row = slate[(slate.player_name == player)
                    & (slate.line == line)].iloc[0]
        return json.loads(row[col]) if row[col] else None

    assert sel(names[0], 1.5, "card_model_sel") == {
        "over": {"book": "dk", "american": 130.0, "decimal": 2.30}}
    assert sel(names[0], 1.5, "card_control_sel") == {
        "under": {"book": "mgm", "american": 130.0, "decimal": 2.30}}
    assert sel(names[1], 2.5, "card_control_sel")["over"]["book"] == "fd"
    assert sel(names[1], 2.5, "card_model_sel") is None
    assert sel(names[2], 1.5, "card_model_sel") is None
    assert sel(names[2], 1.5, "card_control_sel") is None


def test_capture_without_cards_banks_null_selections(
        fixture_bank, tmp_path):
    probs, priced, fx, counts = _capture_args(fixture_bank)
    man = pb.capture_slate(
        fixture_bank["d2"], probs=probs, ev_df=pd.DataFrame(),
        priced=priced, counts=counts, fx=fx, starters={}, flag_of={},
        out_root=tmp_path / "root", refresh=False)
    slate = pd.read_parquet(
        tmp_path / "root" / "slates" / f"{fixture_bank['d2']}.parquet")
    assert slate.card_model_sel.isna().all()
    assert slate.card_control_sel.isna().all()
    assert man["cards"]["model_rows"] is None
    assert man["cards"]["control_rows"] is None
    assert man["model"]["v5_params_matches_freeze"] is True
