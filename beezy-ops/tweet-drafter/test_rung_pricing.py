"""Tests for rung_pricing: alt-line probabilities off a sanctioned
count distribution.

The cross-checks pin the module to the fitted families' own math:
- the mixture survival function against MOD-REB-v2's raw_probs
  (fit_grade.py: sum over nodes of WT * nbinom.sf(floor(L), r, p));
- the Platt map against fit_grade.apply_platt;
- the hinge map against MOD-AST-v2 / MOD-3PM-v2's M5 hinge
  (build_refits.py: expit(a + b*x + c*clip(x, 0, None)), x = logit(p));
- the blend arithmetic against drafter.blend_probability.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.special import expit, logit
from scipy.stats import nbinom

import drafter
import rung_pricing as rp


# A synthetic REB-v2-shaped node tensor: 3 regimes x foul branch x
# 9 Gauss-Hermite nodes = 54 (mu, w) pairs, built the way fit_grade
# builds MU / WT from a row's T2 minutes mixture and rate.
def _reb_shaped_nodes():
    from numpy.polynomial.hermite import hermgauss
    gx, gw = hermgauss(9)
    gx = gx * np.sqrt(2.0)
    gw = gw / np.sqrt(np.pi)
    rate = 0.31  # rebounds per minute
    regimes = [(28.0, 4.0, 0.62), (24.0, 6.0, 0.30), (33.0, 2.0, 0.08)]
    p_foul, mu_foul, sd_foul = 0.11, 18.0, 5.0
    mus, wts = [], []
    for mu_r, sd_r, w_r in regimes:
        for bmu, bsd, bw in ((mu_r, sd_r, 1 - p_foul), (mu_foul, sd_foul, p_foul)):
            nodes = np.clip(bmu + bsd * gx, 0.0, None) * rate
            mus.extend(nodes.tolist())
            wts.extend((w_r * bw * gw).tolist())
    return np.array(mus), np.array(wts)


def test_mixture_survival_matches_reb_v2_raw_probs():
    mus, wts = _reb_shaped_nodes()
    alpha = 0.024102472988290373  # REB-v2 alpha_S1 from its fit record
    dist = rp.CountDistribution.from_negbin_mixture(
        mus, wts, alpha, family="rebounds", lane="MOD-REB-v2")
    r = 1.0 / alpha
    for line in (4.5, 5.5, 6.5, 7.5, 8.5, 10.5, 12.5):
        direct = float(np.sum(wts * nbinom.sf(np.floor(line), r, r / (r + mus))))
        assert dist.prob_over_raw(line) == pytest.approx(direct, abs=1e-9)


def test_negbin_single_matches_scipy():
    dist = rp.CountDistribution.from_negbin(
        mu=5.2, alpha=0.13, family="threes", lane="MOD-3PM-v2")
    r = 1.0 / 0.13
    for line in (1.5, 2.5, 3.5, 4.5):
        assert dist.prob_over_raw(line) == pytest.approx(
            float(nbinom.sf(np.floor(line), r, r / (r + 5.2))), abs=1e-9)
        assert dist.prob_under_raw(line) == pytest.approx(
            float(nbinom.cdf(np.ceil(line) - 1, r, r / (r + 5.2))), abs=1e-9)


def test_pmf_sums_and_mean():
    dist = rp.CountDistribution.from_negbin(
        mu=8.0, alpha=0.08, family="rebounds", lane="x")
    assert float(dist.pmf.sum()) == pytest.approx(1.0, abs=1e-9)
    assert dist.mean == pytest.approx(8.0, abs=0.05)


def test_half_line_sides_partition():
    dist = rp.CountDistribution.from_negbin(
        mu=6.4, alpha=0.1, family="rebounds", lane="x")
    for line in (3.5, 5.5, 6.5, 9.5):
        assert dist.prob_over_raw(line) + dist.prob_under_raw(line) \
            == pytest.approx(1.0, abs=1e-9)
        assert dist.prob_push_raw(line) == 0.0


def test_integer_line_push_mass():
    dist = rp.CountDistribution.from_negbin(
        mu=6.4, alpha=0.1, family="rebounds", lane="x")
    for line in (5.0, 6.0, 7.0):
        total = (dist.prob_over_raw(line) + dist.prob_under_raw(line)
                 + dist.prob_push_raw(line))
        assert total == pytest.approx(1.0, abs=1e-9)
        assert dist.prob_push_raw(line) > 0.0


def test_prob_over_decreases_along_the_ladder():
    dist = rp.CountDistribution.from_negbin_mixture(
        *_reb_shaped_nodes(), alpha=0.0241, family="rebounds", lane="x")
    probs = [dist.prob_side(L, "over") for L in np.arange(2.5, 16.5, 1.0)]
    assert all(a > b for a, b in zip(probs, probs[1:]))


def test_platt_map_matches_fit_grade():
    cal = {"type": "platt", "a": -0.05449287584632148, "b": 0.32825598690709423}
    for p in (0.05, 0.2, 0.42, 0.5, 0.71, 0.95):
        expected = float(expit(cal["a"] + cal["b"] * logit(p)))
        assert rp.calibrate_prob(p, cal) == pytest.approx(expected, abs=1e-12)


def test_hinge_map_matches_build_refits():
    cal = {"type": "hinge", "a": 0.05448680951034816,
           "b": 0.2998378837814303, "c": 0.32956265373282595}  # MOD-AST-v2
    for p in (0.05, 0.2, 0.42, 0.5, 0.71, 0.95):
        x = logit(p)
        expected = float(1 / (1 + np.exp(-(cal["a"] + cal["b"] * x
                                           + cal["c"] * np.clip(x, 0, None)))))
        assert rp.calibrate_prob(p, cal) == pytest.approx(expected, abs=1e-12)


def test_complement_under_matches_reb_v2_grading_convention():
    cal = {"type": "platt", "a": -0.0545, "b": 0.3283}
    dist = rp.CountDistribution.from_negbin(
        mu=7.0, alpha=0.0241, family="rebounds", lane="MOD-REB-v2",
        calibration=cal, complement_under=True)
    for line in (5.5, 6.5, 7.5):
        over = dist.prob_side(line, "over")
        under = dist.prob_side(line, "under")
        assert over == pytest.approx(rp.calibrate_prob(dist.prob_over_raw(line), cal))
        assert under == pytest.approx(1.0 - over, abs=1e-9)


def test_calibrated_sides_partition_on_half_lines():
    cal = {"type": "hinge", "a": 0.0369, "b": 0.6028, "c": 0.0185}
    dist = rp.CountDistribution.from_negbin(
        mu=2.2, alpha=0.13, family="threes", lane="MOD-3PM-v2", calibration=cal)
    for line in (0.5, 1.5, 2.5, 3.5):
        over = dist.prob_side(line, "over")
        under = dist.prob_side(line, "under")
        assert 0.0 < over < 1.0 and 0.0 < under < 1.0


def test_bank_round_trip(tmp_path):
    mus, wts = _reb_shaped_nodes()
    bank = {
        "slate": "2026-12-02", "generated_by": "test",
        "families": {"rebounds": {"players": {"Test Player": {
            "kind": "negbin_mixture", "mu_nodes": mus.tolist(),
            "w_nodes": wts.tolist(), "alpha": 0.0241,
            "calibration": {"type": "platt", "a": -0.0545, "b": 0.3283},
            "complement_under": True, "projection": 8.1,
            "lane": "MOD-REB-v2"}}}},
    }
    (tmp_path / "2026-12-02.json").write_text(json.dumps(bank))
    loaded = rp.load_distribution_bank("2026-12-02", bank_dir=tmp_path)
    dist = rp.distribution_for(loaded, "rebounds", "Test Player")
    assert dist is not None
    assert dist.projection == 8.1
    assert dist.lane == "MOD-REB-v2"
    ladder = dist.ladder([5.5, 6.5, 7.5])
    assert set(ladder) == {5.5, 6.5, 7.5}
    assert rp.distribution_for(loaded, "rebounds", "Nobody") is None
    assert rp.distribution_for(loaded, "assists", "Test Player") is None


def test_missing_bank_is_empty_not_an_error(tmp_path):
    assert rp.load_distribution_bank("2026-12-02", bank_dir=tmp_path) == {}


def test_price_rung_blend_matches_drafter_blend():
    dist = rp.CountDistribution.from_negbin(
        mu=5.0, alpha=0.08, family="assists", lane="MOD-AST-v2",
        calibration={"type": "hinge", "a": 0.0545, "b": 0.2998, "c": 0.3296})
    rung = rp.price_rung(dist, "assists", 4.5, "over",
                         panel_prob=0.47, blend_weight=0.21)
    model_p = dist.prob_side(4.5, "over")
    assert rung.model_probability == pytest.approx(model_p)
    assert rung.probability == pytest.approx(
        drafter.blend_probability(model_p, 0.47, 0.21))
    assert rung.panel_prob == 0.47 and rung.blend_weight == 0.21


def test_price_rung_plain_family():
    dist = rp.CountDistribution.from_negbin(
        mu=7.0, alpha=0.0241, family="rebounds", lane="MOD-REB-v2")
    rung = rp.price_rung(dist, "rebounds", 6.5, "under")
    assert rung.probability == pytest.approx(dist.prob_side(6.5, "under"))
    assert rung.blend_weight is None


def test_price_rung_blend_requires_panel():
    dist = rp.CountDistribution.from_negbin(
        mu=5.0, alpha=0.08, family="assists", lane="MOD-AST-v2")
    with pytest.raises(ValueError):
        rp.price_rung(dist, "assists", 4.5, "over", blend_weight=0.21)


def _cr(player, side, line, edge, implied):
    return rp.CompletedRung(player=player, market="rebounds", side=side,
                            line=line, edge_pp=edge, implied=implied)


def test_cap_keeps_best_rung_per_side_only():
    done = [
        _cr("A", "over", 5.5, 4.0, 0.40),   # implied within 3pp of best: dropped
        _cr("A", "over", 6.5, 6.0, 0.38),   # best edge
        _cr("A", "over", 7.5, 2.0, 0.365),  # implied within 3pp of best: dropped
        _cr("A", "under", 5.5, 3.0, 0.52),
        _cr("B", "over", 4.5, 5.0, 0.47),
    ]
    kept = rp.cap_rung_drafts(done)
    assert [(c.player, c.side, c.line) for c in kept] == [
        ("A", "over", 6.5), ("B", "over", 4.5), ("A", "under", 5.5)]
    assert [c.edge_pp for c in kept] == sorted(
        [c.edge_pp for c in kept], reverse=True)


def test_cap_admits_second_rung_with_materially_different_price():
    done = [
        _cr("A", "over", 5.5, 6.0, 0.40),
        _cr("A", "over", 8.5, 4.5, 0.20),   # price far from best: kept
        _cr("A", "over", 9.5, 4.0, 0.16),   # third rung: never kept
    ]
    kept = rp.cap_rung_drafts(done)
    assert [c.line for c in kept] == [5.5, 8.5]
