"""OPS-102 bottom_up_v1 acceptance guards.

Leakage suite (brief Step 3):
  - future-corruption invariance: features for games up to a cutoff are
    bit-identical when every post-cutoff input row is randomized;
  - price isolation: no price/odds vocabulary in the feature/model modules and
    no odds-shaped columns in the assembler's input tables;
  - temporal firewall: stage fits ignore rows at/after the training end date;
  - variant-settlement pairing: the book-to-variant map and the BettingPros
    grading map agree, and unverified books grade against neither variant.
Plus: projection simplex/floor, and the guarded runners' no-op behavior.
"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import pytest

PKG = os.path.join(os.path.dirname(__file__), "..", "beezy-ops",
                   "first-basket-v1")
sys.path.insert(0, os.path.abspath(PKG))

from first_basket_v1 import features as F  # noqa: E402
from first_basket_v1 import model as M  # noqa: E402
from first_basket_v1 import stages as S  # noqa: E402

TEAMS = ["AAA", "BBB", "CCC", "DDD"]
PLAYERS = {t: [f"{t} Player {i}" for i in range(1, 9)] for t in TEAMS}
POS = ["PG", "SG", "SF", "PF", "C", "PG", "SF", "C"]


def synth_tables(seed=7, corrupt_after=None):
    """A tiny internally-consistent league: 2 seasons x 24 games."""
    rng = np.random.default_rng(seed)
    games, tips, early, earlyshot, earlyposs, poss, stints, pgame = [], [], [], [], [], [], [], []
    outcomes = []
    gid = 1000
    for season, dates in ((2025, pd.date_range("2024-10-22", periods=24, freq="3D")),
                          (2026, pd.date_range("2025-10-21", periods=24, freq="3D"))):
        for d in dates:
            gid += 1
            home, away = rng.choice(TEAMS, size=2, replace=False)
            gdate = d.date().isoformat()
            games.append({"game_id": str(gid), "season": season, "season_type": 2,
                          "game_date": gdate, "home_team": home, "away_team": away})
            corrupt = corrupt_after is not None and gdate > corrupt_after
            for team, opp in ((home, away), (away, home)):
                starters = PLAYERS[team][:5]
                nposs = int(rng.integers(90, 110))
                spt = int(nposs * rng.uniform(0.45, 0.58)) + (3 if corrupt else 0)
                sfg = int(nposs * rng.uniform(0.36, 0.48))
                poss.append({"game_id": str(gid), "team": team, "poss": nposs,
                             "spt": spt, "sfg": sfg, "first3_scored": int(rng.integers(0, 3)),
                             "first_poss_scored": float(rng.integers(0, 2))})
                ev_players = []
                for seq in range(1, 6):
                    pl = starters[rng.integers(0, 5)] if rng.random() < 0.9 else PLAYERS[team][6]
                    if corrupt:
                        pl = PLAYERS[opp][0]
                    ev_players.append(pl)
                    early.append({"game_id": str(gid), "team": team, "seq": seq,
                                  "player": pl, "kind": "fga"})
                    earlyshot.append({"game_id": str(gid), "team": team, "seq": seq,
                                      "player": pl, "made": bool(rng.integers(0, 2)),
                                      "paint": bool(rng.integers(0, 2))})
                    earlyposs.append({"game_id": str(gid), "team": team,
                                      "def_team": opp, "poss_idx": seq,
                                      "fg_scorer": pl if rng.random() < 0.43 else None,
                                      "fg_bucket": "G", "any_pt": bool(rng.integers(0, 2))})
                for i, pl in enumerate(PLAYERS[team]):
                    starter = i < 5
                    pgame.append({"game_id": str(gid), "season": season,
                                  "season_type": 2, "game_date": gdate, "team": team,
                                  "athlete_id": None, "player": pl,
                                  "starter": starter,
                                  "minutes": 30.0 if starter else 12.0,
                                  "fga": 12.0, "fgm": 5.0, "fta": 3.0, "ftm": 2.0,
                                  "oreb": 1.0, "tov": 1.0, "pts": 13.0,
                                  "pos": POS[i], "dnp": False})
                    if starter:
                        stints.append({"game_id": str(gid), "player": pl, "team": team,
                                       "q1_stint_seconds": 500.0, "survival6": 1})
            hj, aj = PLAYERS[home][4], PLAYERS[away][4]
            home_wins = (gid % 2 == 0)
            tips.append({"game_id": str(gid), "home_jumper": hj, "away_jumper": aj,
                         "recovery": hj if home_wins else aj,
                         "winner_side": "home" if home_wins else "away"})
            fp_team = home if rng.random() < 0.55 else away
            fp_player = PLAYERS[fp_team][int(rng.integers(0, 5))]
            outcomes.append({
                "game_id": str(gid), "season": season, "season_type": 2,
                "game_date": gdate, "home_team": home, "away_team": away,
                "first_point_player_id": None,
                "first_point_player": fp_player if not corrupt else PLAYERS[away][0],
                "first_point_team": fp_team, "first_point_method": "jump shot",
                "first_point_period": 1, "first_point_text": "",
                "first_fg_player_id": None, "first_fg_player": fp_player,
                "first_fg_team": fp_team, "first_fg_method": "jump shot",
                "first_fg_period": 1, "first_fg_text": "",
                "first_team_point_home_player": fp_player if fp_team == home else PLAYERS[home][1],
                "first_team_point_away_player": fp_player if fp_team == away else PLAYERS[away][1],
                "first_team_fg_home_player": fp_player if fp_team == home else PLAYERS[home][1],
                "first_team_fg_away_player": fp_player if fp_team == away else PLAYERS[away][1]})
    tables = {"games": pd.DataFrame(games), "tips": pd.DataFrame(tips),
              "early": pd.DataFrame(early), "earlyshot": pd.DataFrame(earlyshot),
              "earlyposs": pd.DataFrame(earlyposs), "poss": pd.DataFrame(poss),
              "stints": pd.DataFrame(stints), "pgame": pd.DataFrame(pgame),
              "hmap": {F.norm(p): 79.0 for t in TEAMS for p in PLAYERS[t]},
              "outcomes": pd.DataFrame(outcomes)}
    return tables


def test_future_corruption_invariance():
    cutoff = "2025-01-15"
    base = F.Assembler(synth_tables()).run()
    corrupt = F.Assembler(synth_tables(corrupt_after=cutoff)).run()
    for a, b in zip(base, corrupt):
        keep_a = a[a.game_date <= cutoff].reset_index(drop=True)
        keep_b = b[b.game_date <= cutoff].reset_index(drop=True)
        assert len(keep_a) == len(keep_b) and len(keep_a) > 0
        pd.testing.assert_frame_equal(keep_a, keep_b, check_exact=True)


def test_price_isolation():
    """No price ever enters a feature path: (a) the feature/model modules do
    not import any price-carrying module; (b) no string literal in them names
    a price field; (c) the assembler's input tables carry no price columns."""
    import ast
    banned_fields = ("odds", "price", "implied", "devig")
    for mod in ("features", "stages", "model"):
        tree = ast.parse(open(os.path.join(PKG, "first_basket_v1", f"{mod}.py")).read())
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names]
                if isinstance(node, ast.ImportFrom):
                    names.append(node.module or "")
                for n in names:
                    assert "bp_prices" not in n and not n.startswith("ev"), \
                        f"{mod}.py imports price-carrying module {n}"
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                for tok in banned_fields:
                    assert tok not in node.value.lower(), \
                        f"{mod}.py references price field {tok!r}"
    tables = synth_tables()
    for name, df in tables.items():
        if isinstance(df, pd.DataFrame):
            for col in df.columns:
                for tok in banned_fields + ("book",):
                    assert tok not in col.lower(), f"{name}.{col}"


def _tiny_fit_tables():
    tables = synth_tables()
    asm = F.Assembler(tables)
    gf, pf = asm.run()
    pf = S.add_top_ft(pf)
    return tables, gf, pf


SPEC = {"model_version": "bottom_up_v1",
        "tip": {"h2h_residual": True, "height_cold_start": False},
        "stage2": {"form": "B"},
        "stage3": {"variant_form": "separate",
                   "features": ["log_early_share", "log_first_share", "log_fg_pct",
                                "log_ftr", "log_ft_pct", "log_fga36", "log_pts36",
                                "is_top_ft", "log_tfb_fg"],
                   "l2": 1.0, "lam_shared": 50.0, "lam_ft": 5.0}}


def test_temporal_firewall():
    tables, gf, pf = _tiny_fit_tables()
    end = "2025-10-21"
    art1 = M.fit_model(gf, pf, tables["tips"], tables["games"], tables["hmap"],
                       SPEC, "2024-10-22", end)
    assert art1["trained_through"] == end
    # flip every label at/after the window end; the fit must not move
    gf2 = gf.copy()
    mask = gf2.game_date >= end
    gf2.loc[mask, "label_team_first_fg"] = np.where(
        gf2.loc[mask, "label_team_first_fg"] == "home", "away", "home")
    pf2 = pf.copy()
    pmask = pf2.game_date >= end
    pf2.loc[pmask, "label_team_first_fg"] = 1 - pf2.loc[pmask, "label_team_first_fg"]
    art2 = M.fit_model(gf2, pf2, tables["tips"], tables["games"], tables["hmap"],
                       SPEC, "2024-10-22", end)
    g0 = gf[gf.game_date < end].iloc[0]
    rows = pf[pf.game_id == g0.game_id]
    d1, _ = M.predict_game(art1, g0.to_dict(), rows.to_dict("records"))
    d2, _ = M.predict_game(art2, g0.to_dict(), rows.to_dict("records"))
    for v in ("pt", "fg"):
        for k in d1[v]:
            assert abs(d1[v][k] - d2[v][k]) < 1e-12


def test_variant_settlement_pairing():
    import re
    text = open(os.path.join(PKG, "config", "book_rules.yaml")).read()
    rules = {}
    current = None
    for line in text.splitlines():
        m = re.match(r"^  (\w+):\s*$", line)
        if m:
            current = m.group(1)
        m = re.match(r"^    variant: (\S+)", line)
        if m and current:
            rules[current] = m.group(1)
    assert rules["fanduel"] == "first_pt"
    assert rules["draftkings"] == "first_fg"
    assert rules["betmgm"] == "first_fg"
    assert rules["bovada"] == "unverified"
    sys.path.insert(0, os.path.join(PKG, "first_basket_v1"))
    import bp_prices
    assert bp_prices.BOOK_VARIANT == {"FanDuel": "pt", "DraftKings": "fg",
                                      "BetMGM": "fg"}
    assert "Bovada" not in bp_prices.BOOK_VARIANT  # unverified: graded neither way


def test_projection_simplex_and_floor():
    dist = {"a": 0.3, "b": 0.2, "c": 0.1, "bench_other:AAA": 0.25,
            "bench_other:BBB": 0.15}
    listed = ["a", "b", "x", "y"]
    team_of = {"x": "AAA", "y": "AAA"}
    out = M.project_onto_listed(dist, listed, team_of)
    assert set(out) == set(listed)
    assert abs(sum(out.values()) - 1.0) < 1e-9
    assert all(v > 0 for v in out.values())
    assert abs(out["x"] - out["y"]) < 1e-12  # equal split of the bench mass


def test_guarded_runners_noop():
    for mod_name in ("train_weekly", "predict_slate", "grade_bottom_up"):
        path = os.path.join(PKG, f"{mod_name}.py")
        spec = importlib.util.spec_from_file_location(mod_name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert hasattr(mod, "ENV_GATE") and hasattr(mod, "main")
    # train_weekly in plan mode touches nothing and returns 0
    spec = importlib.util.spec_from_file_location(
        "train_weekly", os.path.join(PKG, "train_weekly.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    os.environ.pop(mod.ENV_GATE, None)
    assert mod.main(["--execute"]) == 0  # env gate off -> plan mode, no writes


def test_zero_bank_reason_is_self_explaining():
    spec = importlib.util.spec_from_file_location(
        "predict_slate", os.path.join(PKG, "predict_slate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # no games at all on the slate date
    r = mod.zero_bank_reason("2026-12-11", [], [], 0, 0)
    assert "no banked events" in r
    # games exist but none priced: reason names the drop reason + board sizes
    g = {"event_id": "ev1", "drop_reason": "no_priced_book", "board_sizes": {"bovada": 2}}
    r = mod.zero_bank_reason("2026-12-11", [g], [], 0, 0)
    assert "no_priced_book" in r and "bovada" in r
    # priced games exist but all are already banked / tipped
    r = mod.zero_bank_reason("2026-12-11", [g], [g], 1, 0)
    assert "already banked" in r
