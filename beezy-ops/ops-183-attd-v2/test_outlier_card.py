"""Tests for the MOD-45 price-outlier shadow card runner."""
import numpy as np

import outlier_card as oc
from band_recalibration import BandTable


def test_band_recal_matches_frozen_module():
    bt = oc.load_frozen_band_table()
    table = BandTable(
        edges=tuple(bt["edges"]), n=bt["n"], mean_pred=bt["mean_pred"],
        base_rate=bt["base_rate"], shrunk_rate=bt["shrunk_rate_prior_m50"],
        anchor_pred=bt["anchor_pred"], anchor_cal=bt["anchor_cal_isotonic"])
    p = np.array([0.02, 0.07, 0.16, 0.32, 0.48, 0.80])
    # BandTable.apply via a record-free path: interp through the same anchors
    expected = np.clip(np.interp(p, table.anchor_pred, table.anchor_cal), 1e-6, 1 - 1e-6)
    # band_recalibration uses EPS clip; allow tiny tolerance at the extremes
    got = oc.band_recal_apply(p, bt)
    assert np.allclose(got, expected, atol=1e-5)


def test_band_recal_shape_nonmonotone_corrections():
    bt = oc.load_frozen_band_table()
    # low band corrected down, 25-45% band corrected up (the frozen finding)
    assert oc.band_recal_apply(np.array([0.0709]), bt)[0] < 0.0709
    assert oc.band_recal_apply(np.array([0.3200]), bt)[0] > 0.3200


def test_blend_uses_frozen_weight():
    bt = oc.load_frozen_band_table()
    recal = float(oc.band_recal_apply(np.array([0.30]), bt)[0])
    expected = 0.32 * recal + 0.68 * 0.40
    assert abs(oc.blend_prob(0.30, 0.40, bt) - expected) < 1e-12


def test_blend_prob_rb_reverts_to_market_median():
    # RB revert (AI Studio ruling section 6): an RB row's served blend is
    # the cross-book median exactly, whatever the model says; non-RB rows
    # keep the frozen blend.
    bt = oc.load_frozen_band_table()
    assert oc.blend_prob(0.30, 0.40, bt, position="RB") == 0.40
    assert oc.blend_prob(0.90, 0.40, bt, position="RB") == 0.40
    assert oc.blend_prob(0.30, 0.40, bt, position="WR") == \
        oc.blend_prob(0.30, 0.40, bt)
    assert oc.blend_prob(0.30, 0.40, bt, position="TE") == \
        oc.blend_prob(0.30, 0.40, bt)


def test_qualification_boundary_is_exact_claim_definition():
    # best <= median - 0.05 qualifies; 0.0499 gap does not
    assert (0.50 - 0.45) >= oc.CLAIM_GAP - 1e-12
    assert (0.50 - 0.4501) < oc.CLAIM_GAP


def test_exclusion_statuses_are_out_and_doubtful():
    assert oc.EXCLUDE_STATUSES == {"Out", "Doubtful"}
