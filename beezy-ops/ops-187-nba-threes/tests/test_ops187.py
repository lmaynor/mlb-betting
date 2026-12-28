import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent.parent))
import model, features

ROW = {"min_mean": 28.0, "min_sd": 4.0, "dnp_rate": 0.02, "pa3_per_min": 0.22,
       "career_makes": 800.0, "career_att": 2100.0, "make_ewm": 0.37,
       "pace": 101.0, "opp_pa3_conc": 31.0, "opp_pct_allowed": 0.36,
       "pm3_per_min": 0.08}
PARAMS = {"pa3_size": 6.0, "direct_size": 4.0, "pooled_size": 3.0}

def test_pmf_normalizes():
    pmf = model.threes_pmf(ROW, PARAMS)
    assert abs(pmf.sum() - 1.0) < 1e-9 and (pmf >= 0).all()

def test_p_over_monotone_decreasing():
    pmf = model.threes_pmf(ROW, PARAMS)
    ps = [model.p_over(pmf, r) for r in (0.5, 1.5, 2.5, 3.5, 4.5)]
    assert all(a > b for a, b in zip(ps, ps[1:]))

def test_log_shift_direction():
    a = model.threes_pmf(ROW, PARAMS, log_shift=0.0)
    b = model.threes_pmf(ROW, PARAMS, log_shift=0.2)
    assert model.p_over(b, 2.5) > model.p_over(a, 2.5)

def test_shrinkage_bounds():
    p = model.shrunk_make_rate(3, 5, np.nan)   # tiny history -> near league
    assert abs(p - model.LEAGUE_PCT) < 0.05
    p2 = model.shrunk_make_rate(900, 2000, 0.44)
    assert 0.35 < p2 < 0.46

def test_dnp_mass_at_zero():
    r = dict(ROW, dnp_rate=0.5)
    pmf = model.threes_pmf(r, PARAMS)
    assert pmf[0] >= 0.5

def test_active_conditional_removes_dnp():
    pmf = model.threes_pmf(ROW, PARAMS)
    ac = model.active_conditional(pmf, 0.02)
    assert abs(ac.sum() - 1.0) < 1e-9 and ac[0] <= pmf[0] + 1e-12

def _sample_rows(n=300, seed=7):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        rows.append({"min_mean": float(rng.uniform(5, 38)), "min_sd": float(rng.uniform(0.5, 9)),
                     "dnp_rate": float(rng.uniform(0, 0.55)), "pa3_per_min": float(rng.uniform(0.02, 0.35)),
                     "career_makes": float(rng.uniform(0, 2500)), "career_att": float(rng.uniform(0, 6000)),
                     "make_ewm": float(rng.uniform(0.25, 0.45)) if i % 5 else np.nan,
                     "pace": float(rng.uniform(92, 108)), "opp_pa3_conc": float(rng.uniform(24, 36)),
                     "opp_pct_allowed": float(rng.uniform(0.3, 0.42)),
                     "pm3_per_min": float(rng.uniform(0.01, 0.12))})
    return rows

def test_batched_parity_threes():
    rows = _sample_rows()
    for shift in (0.0, 0.13):
        ref = np.array([model.threes_pmf(r, PARAMS, shift) for r in rows])
        got = model.threes_pmf_batch(rows, PARAMS, shift, batch_size=256)
        assert np.abs(ref - got).max() < 1e-12

def test_batched_parity_direct_and_incumbent():
    rows = _sample_rows()
    ref = np.array([model.direct_nb_pmf(r, PARAMS, 0.0) for r in rows])
    assert np.abs(ref - model.direct_nb_pmf_batch(rows, PARAMS)).max() < 1e-12
    ref = np.array([model.incumbent_pmf(r, PARAMS) for r in rows])
    assert np.abs(ref - model.incumbent_pmf_batch(rows, PARAMS)).max() < 1e-12

def test_batched_batch_size_invariance():
    rows = _sample_rows()
    a = model.threes_pmf_batch(rows, PARAMS, batch_size=256)
    b = model.threes_pmf_batch(rows, PARAMS, batch_size=7)
    c = model.threes_pmf_batch(rows, PARAMS, batch_size=100000)
    assert np.abs(a - b).max() < 1e-12 and np.abs(a - c).max() < 1e-12

def test_batched_parity_nan_rows():
    # Rows carrying stored NaNs (e.g. opp_pct_allowed before any opponent
    # state accumulates) must propagate identically in both paths.
    rows = _sample_rows(20)
    for r in rows[:5]:
        r["opp_pct_allowed"] = np.nan
    for r in rows[5:8]:
        r["opp_pa3_conc"] = np.nan
    ref = np.array([model.threes_pmf(r, PARAMS, 0.0) for r in rows])
    got = model.threes_pmf_batch(rows, PARAMS, 0.0, batch_size=256)
    assert np.allclose(ref, got, atol=1e-12, equal_nan=True)
    assert np.isnan(got[:8]).all() and not np.isnan(got[8:]).any()

def test_p_over_batch_matches():
    rows = _sample_rows(50)
    pm = model.threes_pmf_batch(rows, PARAMS)
    lines = np.array([0.5, 1.5, 2.5, 3.5, 4.5] * 10)
    ref = np.array([model.p_over(p, l) for p, l in zip(pm, lines)])
    assert np.abs(ref - model.p_over_batch(pm, lines)).max() < 1e-12

def test_leakage_features_ignore_own_game():
    base = dict(game_id=1, game_date=pd.Timestamp("2026-01-01"), athlete_id=7,
                minutes=30.0, fg3a=8, fg3=3, fga=15, fta=4, tov=2, starter=True,
                did_not_play=False, team_fga=88, team_fta=20, team_oreb=10, team_tov=12)
    g2 = dict(base, game_id=2, game_date=pd.Timestamp("2026-01-03"))
    a = features.build_features(pd.DataFrame([base, g2]))
    corrupt = dict(g2, fg3a=99, fg3=99, minutes=48.0)
    b = features.build_features(pd.DataFrame([base, corrupt]))
    cols = ["min_mean", "pa3_per_min", "make_ewm", "career_att"]
    assert np.allclose(a.iloc[1][cols].astype(float), b.iloc[1][cols].astype(float))

# --- MOD-43 opponent-feature repair (Dec 11, 2026 amendment) ---
# Regression tests for the defect that left opp_pa3_conc / opp_pa3_share /
# opp_pct_allowed NaN on all 182,065 assembled rows: build_features read
# them from per-athlete state that was never written, and assemble_features
# never passed team_id / opponent_team_id through.

def _team_game_rows(game_id, date, team, opp, athletes, allowed_3pa, allowed_fga,
                    allowed_3pm, allowed_fta=20, allowed_oreb=10, allowed_tov=12):
    """Player rows for `team` facing `opp`; opp_* carry the OPPONENT's
    offensive totals, i.e. what `team` allowed (assemble_features semantics)."""
    rows = []
    for a in athletes:
        rows.append(dict(game_id=game_id, game_date=pd.Timestamp(date), athlete_id=a,
                         team_id=team, opponent_team_id=opp, minutes=30.0,
                         fg3a=8, fg3=3, fga=15, fta=4, tov=2, starter=True,
                         did_not_play=False, team_fga=88, team_fta=20, team_oreb=10,
                         team_tov=12, opp_fg3a=allowed_3pa, opp_fga=allowed_fga,
                         opp_fg3=allowed_3pm, opp_fta=allowed_fta,
                         opp_oreb=allowed_oreb, opp_tov=allowed_tov))
    return rows

def _two_team_box(n_games=4):
    rows = []
    for g in range(1, n_games + 1):
        d = f"2026-01-{2*g-1:02d}"
        # team 1 allows a LOT of threes; team 2 allows very few
        rows += _team_game_rows(g, d, 1, 2, [11, 12], allowed_3pa=50, allowed_fga=90, allowed_3pm=20)
        rows += _team_game_rows(g, d, 2, 1, [21, 22], allowed_3pa=10, allowed_fga=90, allowed_3pm=2)
    return pd.DataFrame(rows)

def test_opponent_features_populated_and_directional():
    f = features.build_features(_two_team_box())
    opp_cols = ["opp_pa3_conc", "opp_pa3_share", "opp_pct_allowed"]
    assert f[opp_cols].notna().all().all(), "opponent columns must be populated on every row"
    # players facing team 1 (athletes 21/22) must see HIGHER concession than
    # players facing team 2, once prior games exist (game 2 onward)
    later = f[f["game_id"] >= 2]
    vs1 = later[later["athlete_id"].isin([21, 22])]["opp_pa3_conc"].mean()
    vs2 = later[later["athlete_id"].isin([11, 12])]["opp_pa3_conc"].mean()
    assert vs1 > vs2
    pct1 = later[later["athlete_id"].isin([21, 22])]["opp_pct_allowed"].mean()
    pct2 = later[later["athlete_id"].isin([11, 12])]["opp_pct_allowed"].mean()
    assert pct1 > pct2

def test_opponent_features_causal_own_game():
    box = _two_team_box()
    a = features.build_features(box)
    corrupt = box.copy()
    m = corrupt["game_id"] == 3
    corrupt.loc[m, ["opp_fg3a", "opp_fg3"]] = 999  # game 3's own allowed totals
    b = features.build_features(corrupt)
    g3 = a["game_id"] == 3
    cols = ["opp_pa3_conc", "opp_pa3_share", "opp_pct_allowed"]
    assert np.allclose(a.loc[g3, cols].astype(float), b.loc[g3, cols].astype(float)), \
        "a game's opponent features must not depend on that game's own box score"

def test_opponent_features_populated_on_real_assembled_data():
    # The test that would have caught the Dec 11 defect: the assembled
    # features parquet on disk must carry populated opponent columns.
    import pytest
    path = Path(__file__).parent.parent / "outputs" / "features.parquet"
    if not path.exists():
        pytest.skip("assembled features.parquet not present in this checkout")
    f = pd.read_parquet(path, columns=["opp_pa3_conc", "opp_pa3_share", "opp_pct_allowed"])
    for c in f.columns:
        share = float(f[c].notna().mean())
        assert share > 0.99, f"{c} populated on only {share:.3%} of assembled rows"
