"""Unit tests for the fleet backtest frame scaffolding.

Synthetic tests pin the frame rules; the rebounds test is PLUMBING ONLY —
it proves the loader + metrics run end to end on real banked rows and makes
no assertion about model quality, and writes no kill-ledger row.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import frame as F  # noqa: E402


def synth(n_games=40, rows_per=6, edge=0.0, seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    for g in range(n_games):
        for _ in range(rows_per):
            p_true = rng.uniform(0.2, 0.8)
            y = float(rng.random() < p_true)
            p_cons = np.clip(p_true + rng.normal(0, 0.03), 0.02, 0.98)
            p_model = np.clip(p_true + rng.normal(0, 0.03) - edge * (p_true - 0.5), 0.02, 0.98)
            rows.append({"date": "2025-11-01", "cluster": f"g{g}", "season": 2025,
                         "family": "synthetic", "entity": "x", "strike": 5.5, "y": y,
                         "p_model": p_model, "p_cons": p_cons,
                         "best_over_dec": 1 / p_cons * 1.02, "best_under_dec": 1 / (1 - p_cons) * 1.02,
                         "med_over_dec": 1 / p_cons * 1.03, "med_under_dec": 1 / (1 - p_cons) * 1.03,
                         "fit_max_season": 2024})
    return pd.DataFrame(rows)


def test_power_devig_removes_vig():
    # -110/-110: implied 0.5238 each; POWER fair must be 0.5
    assert abs(F.power_devig(1.9091, 1.9091) - 0.5) < 1e-3
    # heavy favorite: fair < raw implied, and the pair's fairs sum to 1
    fo = F.power_devig(1.25, 4.5)
    fu = 1 - F.power_devig(4.5, 1.25)
    assert abs(fo - (1 - fu)) < 1e-9 or abs(fo + F.power_devig(4.5, 1.25) - 1.0) < 1e-9
    assert fo < 0.80  # raw implied is 0.80; devig must shade it down


def test_consensus_requires_three_books():
    with pytest.raises(ValueError):
        F.consensus_from_panel([(1.91, 1.91), (1.95, 1.87)])
    p = F.consensus_from_panel([(1.91, 1.91), (1.95, 1.87), (1.90, 1.92)])
    assert 0.45 < p < 0.55


def test_less_than_s_rule_enforced():
    d = synth()
    F.assert_walk_forward(d)  # fit 2024 < scored 2025: fine
    bad = d.copy(); bad["fit_max_season"] = 2025
    with pytest.raises(AssertionError):
        F.assert_walk_forward(bad)
    with pytest.raises(AssertionError):
        F.assert_walk_forward(d.drop(columns=["fit_max_season"]))


def test_paired_ll_and_blend_run():
    d = synth(edge=0.06)
    r = F.paired_ll(d, reps=200)
    assert r["n"] == len(d) and np.isfinite(r["paired_SE"]) and r["paired_SE"] > 0
    b = F.blend_uplift(d, reps=200)
    assert set(b["by_weight"]) == {f"w={w:.2f}" for w in (0.15, 0.20, 0.25, 0.30, 0.35, 0.40)}
    assert 0.15 <= b["best"]["w"] <= 0.40


def test_roi_and_clv_blocks():
    d = synth()
    sel = pd.Series(True, index=d.index)
    over = pd.Series(d["p_model"] >= d["p_cons"], index=d.index)
    blk = F.roi_block(d, sel, over, reps=200)
    assert blk["n"] == len(d) and np.isfinite(blk["roi_best"])
    d2 = d.assign(kalshi_entry_dec=d["best_over_dec"], kalshi_close_dec=d["best_over_dec"] * 0.99)
    clv = F.clv_block(d2, sel, over, reps=200)
    assert clv["n"] == len(d) and np.isfinite(clv["clv_c"])


def test_kill_ledger_schema_on_synthetic():
    row = F.kill_ledger_row("synthetic|test", synth(edge=0.05), verdict="SYNTHETIC", reps=200)
    assert list(row) == F.KILL_LEDGER_SCHEMA
    assert np.isfinite(row["baseline_LL"]) and np.isfinite(row["paired_SE"])


def test_strike_buckets_cover_all_rows():
    d = synth()
    d.loc[d.index[:50], "strike"] = 3.5
    bk = F.strike_buckets(d, reps=100)
    assert bk["n"].sum() == len(d)


def test_rebounds_plumbing_only():
    """End-to-end plumbing on real banked rebounds rows. Asserts structure
    only — never quality, never a verdict."""
    import loaders
    d = loaders.load_rebounds()
    assert len(d) > 20000
    assert d["family"].eq("nba_rebounds").all()
    priced = d["best_over_dec"].notna().mean()
    assert priced > 0.3  # panel bridge matched a substantial share
    r = F.paired_ll(d, reps=200)
    assert r["n"] == len(d) and np.isfinite(r["paired_SE"])
    bk = F.strike_buckets(d, reps=50)
    assert bk["n"].sum() == len(d) and len(bk) >= 5
