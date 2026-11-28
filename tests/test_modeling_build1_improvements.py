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
from modeling.build1.models import attach_close_target, grade_bet_rule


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
