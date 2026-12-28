"""ITEM 3 tests (Dec 11, 2026): tiered grading + power de-vig.

- Power de-vig math on the hand-checked example from devig.py.
- Tier separation: grade_forward emits per-tier headlines only; a
  pooled headline is impossible to emit (pooled_headline raises, the
  result carries pooled_headline=None and no pooled metric keys).
- The tiered grader refuses a panel without the power-de-vig witness.
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grade as grade_mod  # noqa: E402
from devig import power_devig_pair  # noqa: E402

# The tier-separation tests are about structure, not bootstrap accuracy:
# stub the (slow, pandas-concat) cluster bootstrap with a fixed interval
# so the suite stays fast. Bootstrap behaviour itself is unchanged code.
grade_mod._cluster_boot = lambda df, stat_fn, reps=1000, seed=188: (0.001, 0.002)  # noqa: E731


def test_power_devig_hand_checked():
    # over +250 -> q=2/7=0.285714; under -350 -> q=7/9=0.777778 (hand calc)
    p_over, p_under, k = power_devig_pair(2 / 7, 7 / 9)
    assert abs(k - 1.121019) < 1e-5
    assert abs(p_over - 0.245521) < 1e-5
    assert abs(p_under - 0.754479) < 1e-5
    assert abs(p_over + p_under - 1.0) < 1e-9
    # vs proportional (0.268657 / 0.731343): power moves mass OFF the
    # longshot over and ONTO the favourite under
    assert p_over < 2 / 7 / (2 / 7 + 7 / 9)
    assert p_under > 7 / 9 / (2 / 7 + 7 / 9)


def test_power_devig_fair_pair_unchanged():
    p_over, p_under, k = power_devig_pair(0.25, 0.75)
    assert k == 1.0 and abs(p_over - 0.25) < 1e-12


def _synthetic_graded_panel(n_per_tier=80, seed=44):
    rng = np.random.default_rng(seed)
    rows = []
    pid = 0
    for tier, n_books in (("single_book_only", 1), ("multi_book", 3)):
        for i in range(n_per_tier):
            pid += 1
            gid = 2026020000 + pid
            y_over = int(rng.random() < 0.25)
            for side in ("over", "under"):
                p_mkt_pow = 0.2455 if side == "over" else 0.7545
                rows.append({
                    "player_id": pid, "game_id": gid, "void": False,
                    "book_coverage_tier": tier, "n_books": n_books,
                    "side": side, "line": 0.5, "line_rung": 0.5,
                    "p_model": 0.27 if side == "over" else 0.73,
                    "p_mkt": 0.2687 if side == "over" else 0.7313,
                    "p_mkt_pow": p_mkt_pow,
                    "p_naive": 0.22 if side == "over" else 0.78,
                    "p_arm_a": 0.24 if side == "over" else 0.76,
                    "p_arm_b": 0.23 if side == "over" else 0.77,
                    "y": y_over if side == "over" else 1 - y_over,
                    "american": 250.0 if side == "over" else -350.0,
                    "price_band": ">+175" if side == "over" else "<-150",
                    "home_away": "home", "pp_unit_proxy_tier": "PP1_proxy",
                    "opponent_pk_tier": "avg", "rest_days": 1,
                    "game_total_env_band": "mid", "position_group": "F",
                    "snapshot_lead_time_band": "close",
                })
    return pd.DataFrame(rows)


def test_tier_separation_no_pooled_headline():
    panel = _synthetic_graded_panel()
    out = grade_mod.grade_forward(panel)
    assert out["tiered"] is True
    assert out["pooled_headline"] is None
    # no pooled metric keys at the top level
    for key in ("paired_ll_gain", "bias_pp", "ece", "slope", "w_star", "bars"):
        assert key not in out, f"pooled key leaked: {key}"
    assert set(out["tiers"]) == {"single_book_only", "multi_book"}
    for tier, res in out["tiers"].items():
        assert res["tier"] == tier
        assert res["settled_player_games"] == 80
        assert res["devig"] == "power"
        assert "paired_ll_gain" in res and "ece" in res
    # tier counts partition the total
    assert sum(r["settled_player_games"] for r in out["tiers"].values()) \
        == out["settled_player_games_total"]


def test_pooled_headline_raises():
    with pytest.raises(grade_mod.PooledGradeProhibited):
        grade_mod.pooled_headline(_synthetic_graded_panel())


def test_grade_tier_rejects_mixed_tiers():
    panel = _synthetic_graded_panel()
    with pytest.raises(AssertionError):
        grade_mod.grade_tier(panel, "multi_book")


def test_tiered_grader_requires_power_witness():
    panel = _synthetic_graded_panel().drop(columns=["p_mkt_pow"])
    with pytest.raises(ValueError, match="p_mkt_pow"):
        grade_mod.grade_forward(panel)


if __name__ == "__main__":
    test_power_devig_hand_checked()
    test_power_devig_fair_pair_unchanged()
    test_tier_separation_no_pooled_headline()
    test_pooled_headline_raises()
    test_grade_tier_rejects_mixed_tiers()
    test_tiered_grader_requires_power_witness()
    print("all ITEM-3 tiered-grading tests passed")
