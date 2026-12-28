"""Tests for the MOD-45 frozen served blend + RB revert (Dec 11, 2026).

Evidence: AI Studio ruling MOD-45-WRTE-AISTUDIO-RULING-2026-12-11.md
section 6; RB shard of the frozen blend on 2025 was -0.00476
[-0.00856, -0.00117], n=1,876 (exploratory_shards_2025.json).
"""
import numpy as np

from frozen_blend import FROZEN_BLEND_W, apply_frozen_blend, blend_one, is_reverted

RECAL = np.array([0.10, 0.30, 0.50, 0.20, 0.40])
MKT = np.array([0.20, 0.25, 0.45, 0.15, 0.35])
POS = ["RB", "WR", "TE", "QB", "rb"]


def test_rb_rows_pass_through_at_market_price():
    out = apply_frozen_blend(RECAL, MKT, positions=POS)
    assert out[0] == MKT[0]           # RB: exactly the market probability
    assert out[4] == MKT[4]           # position match is case-insensitive


def test_non_rb_rows_unchanged_from_frozen_blend():
    out = apply_frozen_blend(RECAL, MKT, positions=POS)
    expected = FROZEN_BLEND_W * RECAL + (1 - FROZEN_BLEND_W) * MKT
    assert np.allclose(out[1:4], expected[1:4], atol=0)  # WR, TE, QB identical


def test_no_positions_is_the_plain_frozen_blend():
    out = apply_frozen_blend(RECAL, MKT)
    expected = FROZEN_BLEND_W * RECAL + (1 - FROZEN_BLEND_W) * MKT
    assert np.allclose(out, expected, atol=0)


def test_unknown_position_blends_normally():
    out = apply_frozen_blend(RECAL, MKT, positions=[None, "", "FB", "WR", "TE"])
    expected = FROZEN_BLEND_W * RECAL + (1 - FROZEN_BLEND_W) * MKT
    assert np.allclose(out, expected, atol=0)


def test_blend_one_rb_and_scalar_paths():
    assert blend_one(0.30, 0.25, position="RB") == 0.25
    assert blend_one(0.30, 0.25, position="WR") == \
        FROZEN_BLEND_W * 0.30 + (1 - FROZEN_BLEND_W) * 0.25
    assert blend_one(0.30, 0.25) == blend_one(0.30, 0.25, position="TE")
    assert is_reverted("RB") and is_reverted(" rb ")
    assert not is_reverted("WR") and not is_reverted(None)
