"""Unit tests for Modeling Build 1 improvements (Changes A-E)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from modeling.build1.consensus_open import (
    build_open_consensus_features,
    stale_open_guard_stats,
)
from modeling.build1.datasets import assert_open_asof_discipline
from modeling.build1.line_move_pairs import (
    attach_paired_close_target,
    build_line_move_train_mask,
    grade_line_move_price_clv,
    pair_counts_summary,
)
from modeling.build1.models import (
    DesignPreprocessor,
    SHARED_OPEN_FEATURES,
    WeightedOffsetGLM,
    attach_close_target,
    grade_bet_rule,
)
from modeling.build1.outcome_conjunction import (
    MOD02_CONJUNCTION_MIN_EDGE,
    OpenAsofOutcomeEngine,
    _build_hoopr_cockpit_rows,
    conjunction_availability,
    grade_conjunction_rule,
)
from modeling.build1.rebounds_hardening import (
    apply_side_aware_rule,
    grade_side_aware_rule,
    select_rebounds_hardening_inner,
)
from modeling.build1.shrinkage_interactions import (
    INTERACTION_FEATURES,
    HierarchicalOffsetGLM,
    add_predeclared_interactions,
)
from nba.props import team_context as _tc


def _make_dedup(parent_ids: list[int]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "book_id": parent_ids,
            "parent_book_id": parent_ids,
            "parent_book_name": [f"Book{b}" for b in parent_ids],
            "is_reference_book": [True] * len(parent_ids),
            "is_sharp_book": [False] * len(parent_ids),
        }
    )


def test_change_a_open_consensus_window_and_age_rank() -> None:
    panel = pd.DataFrame(
        {
            "event_id": [101, 102],
            "bp_player_id": [10, 20],
            "open_line": [20.5, 10.5],
            "open_upd_utc": pd.to_datetime(
                ["2025-01-10T18:00:00Z", "2025-01-10T18:00:00Z"], utc=True
            ),
            "open_parent_book_id": [1, 1],
            "p_open": [0.55, 0.50],
        }
    )
    # Peers for event 101:
    # - book 2 at 17:45 (-15m, inside W=30): older
    # - book 3 at 18:00 (0m, tied): tied
    # - book 4 at 18:05 (+5m, strictly after open): MUST BE EXCLUDED
    # - book 5 at 17:10 (-50m, outside W=30): MUST BE EXCLUDED
    # - book 1 at 17:50 (same parent book as open): MUST BE EXCLUDED
    # Peers for event 102: none within 30m (book 2 is at 18:01)
    rows = []
    specs = [
        (101, 10, 20.5, 1, "2025-01-10T17:50:00Z", -110, -110),
        (101, 10, 20.5, 2, "2025-01-10T17:45:00Z", -130, 110),  # stronger over (~0.5417)
        (101, 10, 20.5, 3, "2025-01-10T18:00:00Z", -120, 100),  # moderate over
        (101, 10, 20.5, 4, "2025-01-10T18:05:00Z", -200, 160),  # future -> excluded
        (101, 10, 20.5, 5, "2025-01-10T17:10:00Z", -200, 160),  # too old for W=30
        (102, 20, 10.5, 2, "2025-01-10T18:01:00Z", -150, 130),  # 1m after -> excluded
    ]
    for ev, pid, line, bid, upd, o_over, o_under in specs:
        rows.append(
            {
                "event_id": ev,
                "player_id": pid,
                "line": line,
                "book_id": bid,
                "book": f"Book{bid}",
                "is_open": False,
                "side": "over",
                "odds": o_over,
                "updated": upd,
                "scheduled": "2025-01-11T00:00:00Z",
                "season_type": "REG",
            }
        )
        rows.append(
            {
                "event_id": ev,
                "player_id": pid,
                "line": line,
                "book_id": bid,
                "book": f"Book{bid}",
                "is_open": False,
                "side": "under",
                "odds": o_under,
                "updated": upd,
                "scheduled": "2025-01-11T00:00:00Z",
                "season_type": "REG",
            }
        )
    raw = pd.DataFrame(rows)
    dedup = _make_dedup([1, 2, 3, 4, 5])

    out30 = build_open_consensus_features(raw, panel, dedup, window_min=30)
    assert out30.loc[0, "has_open_peer_cons"] == 1.0
    assert out30.loc[0, "open_peer_depth"] == 2.0
    # n_older=1 (book 2), n_tied=1 (book 3) -> (1 + 0.5*(1+1)) / (1+2) = 2/3
    assert np.isclose(out30.loc[0, "open_age_rank"], 2.0 / 3.0)
    assert out30.loc[0, "open_peer_max_upd_utc"] == pd.Timestamp("2025-01-10T18:00:00Z")
    assert out30.loc[0, "open_cons_dist"] == pytest.approx(0.55 - out30.loc[0, "p_peer_cons_open"])

    assert out30.loc[1, "has_open_peer_cons"] == 0.0
    assert out30.loc[1, "open_peer_depth"] == 0.0
    assert out30.loc[1, "open_age_rank"] == 0.5
    assert pd.isna(out30.loc[1, "open_peer_max_upd_utc"])

    # With W=60, book 5 (-50m) enters depth=3
    out60 = build_open_consensus_features(raw, panel, dedup, window_min=60)
    assert out60.loc[0, "open_peer_depth"] == 3.0


def test_change_a_stale_open_guard_and_asof_assertion() -> None:
    df = pd.DataFrame(
        {
            "p_hat": [0.56, 0.56, 0.56],
            "imp_open_over": [0.53, 0.53, 0.53],
            "imp_open_under": [0.49, 0.49, 0.49],
            "p_open": [0.51, 0.51, 0.51],
            "has_open_peer_cons": [1.0, 1.0, 0.0],
            # Row 0: peer already at 0.55 -> share=(0.55-0.51)/(0.56-0.51)=0.80 >= 0.70 -> dropped
            # Row 1: peer at 0.52 -> share=(0.52-0.51)/(0.56-0.51)=0.20 < 0.70 -> kept
            # Row 2: no peers -> kept
            "p_peer_cons_open": [0.55, 0.52, np.nan],
        }
    )
    keep, stale = stale_open_guard_stats(df, "p_hat", threshold=0.01, max_edge=0.08, off_cons_tau=0.70)
    assert list(stale) == [True, False, False]
    assert list(keep) == [False, True, True]

    # assert_open_asof_discipline must reject open_peer_max_upd_utc > open_upd_utc
    asof_df = pd.DataFrame(
        {
            "open_upd_utc": pd.to_datetime(["2025-01-10T18:00:00Z"], utc=True),
            "inj_covered": [0.0],
            "inj_asof_utc": [pd.NaT],
            "has_form": [1.0],
            "prior_boxscore_end_utc": pd.to_datetime(["2025-01-09T03:00:00Z"], utc=True),
            "open_peer_max_upd_utc": pd.to_datetime(["2025-01-10T18:05:00Z"], utc=True),
            "max_feature_upd_utc": pd.to_datetime(["2025-01-09T03:00:00Z"], utc=True),
        }
    )
    with pytest.raises(AssertionError, match="OPEN_ASOF_VIOLATION"):
        assert_open_asof_discipline(asof_df, label="leak_peer")


def test_change_b_line_move_pairs_target_counts_and_price_clv() -> None:
    df = pd.DataFrame(
        {
            "date": ["2025-01-10", "2025-01-11", "2025-01-12", "2025-01-13"],
            "is_same_line": [True, False, False, False],
            "p_close_modal": [0.55, 0.50, 0.50, 0.50],
            "p_close_at_open": [np.nan, 0.62, 0.58, np.nan],
            "n_close_at_open": [0, 1, 3, 0],
            "line_move": [0.0, 1.0, 1.0, 1.0],
            "p_hat": [0.56, 0.60, 0.59, 0.55],
            "imp_open_over": [0.50, 0.52, 0.52, 0.52],
            "imp_open_under": [0.52, 0.50, 0.50, 0.50],
            "dec_open_over": [2.0, 1.923, 1.923, 1.923],
            "dec_open_under": [1.923, 2.0, 2.0, 2.0],
            "open_over_odds": [-100.0, -108.0, -108.0, -108.0],
            "open_under_odds": [-108.0, -100.0, -100.0, -100.0],
            "med_close_over_at_open": [-120.0, -140.0, -135.0, np.nan],
            "med_close_under_at_open": [100.0, 115.0, 110.0, np.nan],
            "y_open": [1.0, 1.0, 0.0, 1.0],
        }
    )

    counts = pair_counts_summary(df)
    assert counts["n_same_line"] == 1
    assert counts["n_line_move_total"] == 3
    assert counts["n_line_move_ge1"] == 2
    assert counts["n_line_move_ge3"] == 1
    assert counts["pairs_added_ge1_vs_ge3"] == 1

    t_default = attach_close_target(df, line_shift_beta=-0.5, min_n_close_at_open=3)
    t_paired = attach_paired_close_target(df, line_shift_beta=-0.5, min_n_close_at_open=1)
    # Row 0 (same_line): identical; Row 1 (n=1): t_paired uses 0.62, t_default uses linear adj
    assert t_paired.iloc[0] == pytest.approx(0.55)
    assert t_paired.iloc[1] == pytest.approx(0.62)
    assert t_default.iloc[1] < 0.50  # adj shifted down because line_shift_beta=-0.5 * dline=1

    assert list(build_line_move_train_mask(df, "same_only")) == [True, False, False, False]
    assert list(build_line_move_train_mask(df, "direct_1")) == [True, True, True, False]
    assert list(build_line_move_train_mask(df, "all")) == [True, True, True, True]

    df["p_close_target"] = t_paired
    b_base = grade_bet_rule(df, "p_hat", threshold=0.01, max_edge=0.08, include_line_move_at_open=False)
    b_pair = grade_bet_rule(df, "p_hat", threshold=0.01, max_edge=0.08, include_line_move_at_open=True)
    assert b_base["mean_price_clv_vs_med_pct"]["n"] == 1
    assert b_pair["mean_price_clv_vs_med_pct"]["n"] == 3

    lm_clv = grade_line_move_price_clv(df, np.ones(len(df), dtype=bool), np.ones(len(df), dtype=bool))
    assert lm_clv["n_lm_fires"] == 3
    assert lm_clv["n_lm_priced_at_open"] == 2


def test_change_c_availability_asof_and_conjunction_rule() -> None:
    # MOD-02 availability map
    av_reb, _, c_reb = conjunction_availability("nba/props/rebounds")
    av_ast, r_ast, c_ast = conjunction_availability("nba/props/assists")
    assert av_reb is True and c_reb == pytest.approx(0.14)
    assert av_ast is False and c_ast == 0.0 and "0.00" in r_ast

    # Synthetic boxscores: 6 prior games <= open_upd_utc + 1 future game AFTER open_upd_utc
    pb_rows = []
    for k in range(7):
        gd = f"2025-01-{2 + k:02d}"
        tip = f"{gd}T00:00:00Z"  # pb_end_utc = +3h
        pb_rows.append(
            {
                "athlete_id": 9001,
                "game_id": 500 + k,
                "game_date": gd,
                "game_date_time": tip,
                "team_abbreviation": "BOS",
                "opponent_team_abbreviation": "LAL",
                "athlete_position_abbreviation": "PF",
                "did_not_play": False,
                "minutes": 32.0,
                "points": 22.0,
                "rebounds": 12.0 if k < 6 else 50.0,  # extreme outlier in future game!
                "assists": 4.0,
                "three_point_field_goals_made": 1.0,
                "three_point_field_goals_attempted": 3.0,
                "free_throws_made": 3.0,
                "free_throws_attempted": 4.0,
                "field_goals_made": 9.0,
                "field_goals_attempted": 16.0,
                "steals": 1.0,
                "blocks": 1.0,
                "fouls": 2.0,
            }
        )
    pb_df = pd.DataFrame(pb_rows)
    by_ath, by_ns, _ = _build_hoopr_cockpit_rows(pb_df)

    eng = OpenAsofOutcomeEngine.__new__(OpenAsofOutcomeEngine)
    eng.by_ath = by_ath
    eng.by_ns = by_ns
    eng.team_games = _tc.TeamGames({str(aid): rows for aid, rows in by_ath.items()})
    eng.pt_map = {(506, 9001): "BOS"}
    eng.game_teams = {506: ("2025-01-08", "BOS", "LAL")}
    eng.team_players = {"BOS": {9001}}
    eng.reports_res = pd.DataFrame()
    eng.open_spreads = {}
    eng._month_ctx_cache = {}

    open_ts = pd.Timestamp("2025-01-08T18:00:00Z")
    # Last prior game is 2025-01-07T03:00Z (<= open_ts), future game is 2025-01-08T03:00Z (wait: 03:00Z <= 18:00Z! Make future game 2025-01-08T23:00Z so pb_end=2025-01-09T02:00Z > open_ts!)
    pb_df.loc[6, "game_date_time"] = "2025-01-08T23:00:00Z"
    by_ath, by_ns, _ = _build_hoopr_cockpit_rows(pb_df)
    eng.by_ath, eng.by_ns = by_ath, by_ns

    qdf = pd.DataFrame(
        {
            "game_id": [506],
            "native_id": [9001],
            "g_date": ["2025-01-08"],
            "open_upd_utc": [open_ts],
            "open_line": [9.5],
            "p_open": [0.50],
        }
    )
    out = eng.score_frame(qdf, "nba/props/rebounds")
    assert len(out) == 1
    assert np.isfinite(out.loc[0, "p_outcome_model"])
    assert np.isfinite(out.loc[0, "p_outcome_blend"])
    assert out.loc[0, "outcome_max_pb_ns"] <= open_ts.value
    # Must reflect 2025-01-07T03:00Z, NOT 2025-01-09T02:00Z future game
    assert out.loc[0, "outcome_max_pb_ns"] == pd.Timestamp("2025-01-07T03:00:00Z").value

    # Conjunction fire rule: requires BOTH close edge >= 1pp and outcome edge >= 2pp same side
    conj_df = pd.DataFrame(
        {
            "date": ["2025-01-08", "2025-01-09", "2025-01-10"],
            "is_same_line": [True, True, True],
            "p_close_target": [0.56, 0.54, 0.45],
            "y_open": [1.0, 0.0, 0.0],
            "p_glm": [0.56, 0.56, 0.56],  # always fires Over (+4pp vs 0.52)
            "p_outcome_blend": [0.55, 0.53, 0.40],  # edges vs 0.52: +3pp (keep), +1pp (drop), -12pp (drop)
            "imp_open_over": [0.52, 0.52, 0.52],
            "imp_open_under": [0.50, 0.50, 0.50],
            "dec_open_over": [1.923, 1.923, 1.923],
            "dec_open_under": [2.0, 2.0, 2.0],
            "open_over_odds": [-108.0, -108.0, -108.0],
            "open_under_odds": [-100.0, -100.0, -100.0],
            "med_close_over_at_open": [-125.0, -120.0, 110.0],
            "med_close_under_at_open": [105.0, 100.0, -130.0],
            "outcome_conj_available": [True, True, True],
            "outcome_conj_reason": ["ok", "ok", "ok"],
        }
    )
    res_ok = grade_conjunction_rule(conj_df, close_col="p_glm", outcome_min_edge=MOD02_CONJUNCTION_MIN_EDGE)
    assert res_ok["available"] is True
    assert res_ok["n_close_fires"] == 3
    assert res_ok["n_conj_fires"] == 1
    assert res_ok["bet_metrics"]["n_bets"] == 1

    conj_unavail = conj_df.assign(outcome_conj_available=False, outcome_conj_reason="MOD-02 served blend weight c=0.00")
    res_no = grade_conjunction_rule(conj_unavail, close_col="p_glm")
    assert res_no["available"] is False
    assert res_no["n_conj_fires"] == 0


def test_change_d_predeclared_interactions_and_hierarchical_shrinkage() -> None:
    df_int = pd.DataFrame(
        {
            "z_form_l10": [1.5, -2.0, np.nan],
            "open_cons_dist": [0.04, 0.02, -0.05],
            "rest_days": [1.0, 3.0, np.nan],
        }
    )
    out_int = add_predeclared_interactions(df_int)
    for c in INTERACTION_FEATURES:
        assert c in out_int.columns
    assert out_int["int_gap_x_side"].tolist() == pytest.approx([1.5, 0.0, 0.0])
    assert out_int["int_gap_x_cons_dist"].tolist() == pytest.approx([0.06, -0.04, 0.0])
    assert out_int["int_rest_x_form"].tolist() == pytest.approx([1.5, -6.0, 0.0])

    # Build a synthetic training panel with deep vs rare players and verify shrinkage monotonicity
    rng = np.random.default_rng(42)
    n = 120
    rows = []
    for i in range(n):
        nid = 1 if i < 80 else (2 if i < 100 else 3)  # player 1: 80 rows, player 2: 20 rows, player 3: 20 rows
        bid = 10 if i % 2 == 0 else 11
        y_t = 0.62 if nid == 1 else (0.68 if nid == 2 else 0.50)
        d = {c: float(rng.normal(0.0, 0.2)) for c in SHARED_OPEN_FEATURES}
        d["book_id"] = bid
        d["open_parent_book_id"] = bid
        d["native_id"] = nid
        d["z_open"] = 0.0
        d["p_close_target"] = y_t
        rows.append(d)
    tr = pd.DataFrame(rows)
    w = np.ones(len(tr))

    prep = DesignPreprocessor.fit(tr, SHARED_OPEN_FEATURES[:6])
    X_dense, is_bk = prep.transform_glm(tr)
    pen = np.where(is_bk, 100.0, 100.0)
    base_glm = WeightedOffsetGLM(penalty=pen, max_iter=30).fit(
        X_dense, tr["p_close_target"].to_numpy(), tr["z_open"].to_numpy(), w
    )
    h_none = HierarchicalOffsetGLM(prep, lam_main=100.0, lam_book=100.0, lam_player=None, lam_pb=None).fit(
        tr, tr["p_close_target"].to_numpy(), w
    )
    assert np.allclose(base_glm.predict(X_dense, tr["z_open"].to_numpy()), h_none.predict(tr), atol=1e-6)

    # Strong player shrinkage must pull player 2 prediction closer to 0.5 than weak shrinkage
    h_weak = HierarchicalOffsetGLM(
        prep, lam_main=100.0, lam_book=100.0, lam_player=10.0, lam_pb=50.0, min_cell_obs=15
    ).fit(tr, tr["p_close_target"].to_numpy(), w)
    h_strong = HierarchicalOffsetGLM(
        prep, lam_main=100.0, lam_book=100.0, lam_player=1000.0, lam_pb=5000.0, min_cell_obs=15
    ).fit(tr, tr["p_close_target"].to_numpy(), w)
    assert 1 in h_weak.p_vocab and 2 in h_weak.p_vocab
    p2_mask = tr["native_id"] == 2
    assert float(h_weak.predict(tr[p2_mask]).mean()) > float(h_strong.predict(tr[p2_mask]).mean())

    # min_cell_obs filtering drops rare players (< min_cell_obs)
    h_strict = HierarchicalOffsetGLM(
        prep, lam_main=100.0, lam_book=100.0, lam_player=100.0, lam_pb=300.0, min_cell_obs=30
    ).fit(tr, tr["p_close_target"].to_numpy(), w)
    assert 1 in h_strict.p_vocab
    assert 2 not in h_strict.p_vocab


def test_change_e_side_aware_thresholds_and_betmgm_inner_check() -> None:
    # Build synthetic inner OOS frame where:
    # - Over [0.75pp, 1.0pp) wins (positive EV)
    # - Under [1.0pp, 2.0pp) loses (negative EV)
    # - BetMGM has only 1 positive fire at 0.5pp -> should NOT be excluded
    rows = []
    for i in range(6):
        # Over edge = 0.0085 >= 0.0075 (positive p_close_target=0.56 vs imp=0.52 -> +ev)
        rows.append(
            {
                "date": f"2025-02-{10 + i:02d}",
                "is_same_line": True,
                "p_glm": 0.5285,
                "imp_open_over": 0.52,
                "imp_open_under": 0.50,
                "dec_open_over": 1.923,
                "dec_open_under": 2.00,
                "open_over_odds": -108.0,
                "open_under_odds": -100.0,
                "med_close_over_at_open": -125.0,
                "med_close_under_at_open": 105.0,
                "p_close_target": 0.56,
                "y_open": 1.0,
                "open_parent_book_name": "FanDuel",
            }
        )
    for i in range(6):
        # Under edge in {1.2pp, 1.7pp} (both < 2.0pp), bad close (p_close_target=0.55 -> p_close_under=0.45 vs imp=0.52)
        rows.append(
            {
                "date": f"2025-02-{20 + i:02d}",
                "is_same_line": True,
                "p_glm": 0.468 if i < 3 else 0.463,  # edge_u = +1.2pp or +1.7pp
                "imp_open_over": 0.50,
                "imp_open_under": 0.52,
                "dec_open_over": 2.00,
                "dec_open_under": 1.923,
                "open_over_odds": -100.0,
                "open_under_odds": -108.0,
                "med_close_over_at_open": -120.0,
                "med_close_under_at_open": 100.0,
                "p_close_target": 0.55,
                "y_open": 1.0,
                "open_parent_book_name": "DraftKings",
            }
        )
    for i in range(6):
        # Under edge = 0.025 (>= 2.0pp), good close (p_close_target=0.42 -> p_close_under=0.58)
        rows.append(
            {
                "date": f"2025-03-{10 + i:02d}",
                "is_same_line": True,
                "p_glm": 0.455,  # 1 - p_glm = 0.545 vs imp_u=0.52 -> edge_u=+2.5pp
                "imp_open_over": 0.50,
                "imp_open_under": 0.52,
                "dec_open_over": 2.00,
                "dec_open_under": 1.923,
                "open_over_odds": -100.0,
                "open_under_odds": -108.0,
                "med_close_over_at_open": 115.0,
                "med_close_under_at_open": -135.0,
                "p_close_target": 0.42,
                "y_open": 0.0,
                "open_parent_book_name": "Caesars",
            }
        )
    # 1 BetMGM positive row at 0.6pp (below 0.75pp/1pp)
    rows.append(
        {
            "date": "2025-03-20",
            "is_same_line": True,
            "p_glm": 0.526,
            "imp_open_over": 0.52,
            "imp_open_under": 0.50,
            "dec_open_over": 1.923,
            "dec_open_under": 2.00,
            "open_over_odds": -108.0,
            "open_under_odds": -100.0,
            "med_close_over_at_open": -120.0,
            "med_close_under_at_open": 100.0,
            "p_close_target": 0.56,
            "y_open": 1.0,
            "open_parent_book_name": "BetMGM",
        }
    )
    df = pd.DataFrame(rows)

    fire_asym, bet_o = apply_side_aware_rule(df, "p_glm", over_thr=0.0075, under_thr=0.020, max_edge=0.08)
    assert int(fire_asym.sum()) == 12
    assert int((fire_asym & bet_o).sum()) == 6
    assert int((fire_asym & (~bet_o)).sum()) == 6

    sel = select_rebounds_hardening_inner(df, model_col="p_glm", max_edge=0.08, min_inner_bets=10)
    assert sel["betmgm_exclusion_test"]["excluded"] is False
    assert sel["selected_excluded_books"] == []
    assert sel["selected_over_thr"] == pytest.approx(0.0075)
    assert sel["selected_under_thr"] == pytest.approx(0.020)

    bm_ex = grade_side_aware_rule(df, "p_glm", over_thr=0.005, under_thr=0.020, excluded_books=["BetMGM"])
    assert bm_ex["n_bets"] == 12  # 6 Over + 6 Under>=2pp, BetMGM dropped
