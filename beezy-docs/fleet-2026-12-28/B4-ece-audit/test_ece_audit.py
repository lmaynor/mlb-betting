"""B4 audit tests: ECE implementations on git vs the locked v5 Sec 6.4 definition.

Run: /path/to/python -m pytest -q test_ece_audit.py   (from this directory)
Offline; reads function source from local git objects only (needs origin/ refs
named in ece_audit.py to exist locally). Synthetic inputs only. ASCII only.
"""
import warnings

import numpy as np
import pytest

import ece_audit as A

warnings.simplefilter("ignore")
C = A.load_candidates()

FIXED = "mod03e_FIXED(mod48 branch)"
PRE = "mod03e_DOCS_BASE(pre-fix)"
# implementation families (verified by reading the source in the report)
ARRAYSPLIT = [FIXED, "engine-build.ece_equal_mass"]            # argsort + np.array_split
FLOOR = ["mod-ast-3pm-v2.ece_eqmass"]                          # argsort + linspace(0,n,11).astype(int)
DIGITIZE = ["frame.ece(backtest-frame)", "res07-frame.ece",    # np.quantile edges + np.digitize
            "mod-reb-v2.ece", "cbb-props-v3.ece"]
LOCK = ARRAYSPLIT + FLOOR + DIGITIZE


def f(label, p, y):
    return C[label][0](p, y)


def worked():
    centers = [.05, .15, .25, .35, .45, .55, .65, .75, .85, .95]
    m = [0, 1, 2, 2, 4, 6, 6, 8, 9, 10]
    off = np.linspace(-0.04, 0.04, 10)
    p, y = [], []
    for k in range(10):
        for j in range(10):
            p.append(centers[k] + off[j]); y.append(1.0 if j < m[k] else 0.0)
    return np.array(p), np.array(y)


def draw(n, seed):
    r = np.random.default_rng(seed)
    p = r.beta(4, 5, n)
    return p, (r.random(n) < p).astype(float)


@pytest.mark.parametrize("label", LOCK)
def test_worked_example_hand_value(label):
    # bin gaps .05 x9 and .15 x1 -> sum 0.60 -> x (1/10) = 0.06 exactly
    p, y = worked()
    assert abs(f(label, p, y) - 0.06) < 1e-12
    assert abs(A.ref_ece_rank(list(p), list(y)) - 0.06) < 1e-12
    assert abs(A.ref_ece_quantile_digitize(list(p), list(y)) - 0.06) < 1e-12


def test_pre_fix_function_in_docs_lineage_is_ten_times_low():
    p, y = worked()
    assert abs(f(PRE, p, y) - 0.006) < 1e-12
    p, y = draw(3000, 1)
    assert abs(f(FIXED, p, y) / f(PRE, p, y) - 10.0) < 1e-9


def test_fix_branch_closed_forms():
    # same cases as the regression test shipped on the fix branch
    p = np.full(100, 0.2); y = np.tile([1.0, 0.0], 50)
    assert abs(f(FIXED, p, y) - 0.30) < 1e-12
    p = np.concatenate([np.full(100, .25), np.full(100, .75)])
    y = np.concatenate([np.tile([1.0, 0.0], 50)] * 2)
    assert abs(f(FIXED, p, y) - 0.25) < 1e-12
    p = np.concatenate([np.zeros(50), np.ones(50)])
    assert f(FIXED, p, p.copy()) == 0.0


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("label", LOCK)
def test_n_divisible_untied_all_match_rank_reference(label, seed):
    p, y = draw(3000, seed)
    ref = A.ref_ece_rank(list(p), list(y))
    # every convention coincides when n % 10 == 0 except quantile-digitize, which
    # coincides only up to bin-edge placement; allow its own reference instead
    if label in DIGITIZE:
        assert abs(f(label, p, y) - A.ref_ece_quantile_digitize(list(p), list(y))) < 1e-12
    else:
        assert abs(f(label, p, y) - ref) < 1e-12


@pytest.mark.parametrize("n", [281, 1732, 3007])
def test_each_family_matches_its_own_independent_reference(n):
    p, y = draw(n, 11)
    lp, ly = list(p), list(y)
    for label in ARRAYSPLIT:
        assert abs(f(label, p, y) - A.ref_ece_rank(lp, ly, sizes="arraysplit")) < 1e-12
    for label in FLOOR:
        assert abs(f(label, p, y) - A.ref_ece_rank(lp, ly, sizes="floor")) < 1e-12
    for label in DIGITIZE:
        assert abs(f(label, p, y) - A.ref_ece_quantile_digitize(lp, ly)) < 1e-12


def test_bin_size_convention_changes_value_when_n_not_multiple_of_10():
    # documented, not a bug: the locked text does not fix the convention
    p, y = draw(3007, 11)
    a = A.ref_ece_rank(list(p), list(y), sizes="arraysplit")
    b = A.ref_ece_rank(list(p), list(y), sizes="floor")
    assert a != b
    assert abs(a - b) < 0.01  # bounded at this n; see audit_output.txt section D


def test_ties_constant_p_digitize_family_returns_abs_bias_rank_family_does_not():
    p = np.full(100, 0.2); y = np.concatenate([np.ones(30), np.zeros(70)])
    for label in DIGITIZE:
        assert abs(f(label, p, y) - 0.10) < 1e-12      # = |0.2 - 0.3|
    for label in ARRAYSPLIT + FLOOR:
        assert abs(f(label, p, y) - 0.10) > 0.05       # arbitrary: depends on row order of ties


def test_row_order_invariance_with_ties():
    levels = np.sort(np.random.default_rng(5).beta(4, 5, 462))
    r = np.random.default_rng(200)
    p = levels[r.integers(0, 462, 3000)]; y = (r.random(3000) < p).astype(float)
    for label in LOCK:
        vals = []
        for s in range(15):
            o = np.random.default_rng(900 + s).permutation(3000)
            vals.append(f(label, p[o], y[o]))
        spread = max(vals) - min(vals)
        if label in DIGITIZE:
            assert spread < 1e-12
        else:
            assert spread > 1e-4   # same rows, different order, different ECE


def test_untied_row_order_invariance_all():
    p, y = draw(1000, 4)
    o = np.random.default_rng(0).permutation(1000)
    for label in LOCK:
        assert abs(f(label, p, y) - f(label, p[o], y[o])) < 1e-12


def test_edge_cases():
    e = np.array([])
    assert np.isnan(f("frame.ece(backtest-frame)", e, e))
    assert f(FIXED, e, e) == 0.0                         # silent 0.0 on empty input (reads as perfect)
    with pytest.raises(IndexError):
        f("mod-reb-v2.ece", e, e)
    for label in LOCK:                                   # n = 1: single bin, ECE = |p - y|
        assert abs(f(label, np.array([0.3]), np.array([1.0])) - 0.7) < 1e-12
    pn = np.array([0.1, np.nan] + [0.5] * 18); yn = np.array([0.0, 1.0] * 10)
    for label in LOCK:                                   # NaN propagates loudly, never dropped
        assert np.isnan(f(label, pn, yn))
    p7 = np.linspace(.1, .9, 7); y7 = np.array([0, 1, 0, 1, 1, 0, 1], float)
    for label in LOCK:                                   # n < 10: empty bins skipped, all agree
        assert abs(f(label, p7, y7) - A.ref_ece_rank(list(p7), list(y7))) < 1e-12


def test_negative_controls_are_not_the_locked_definition():
    p, y = draw(281, 1)
    locked = f("frame.ece(backtest-frame)", p, y)
    assert abs(f("goalie-diagnostic.ece(n<400->5bins)", p, y) - locked) > 0.005
    assert abs(f("bakeoff-score.ece(EQUAL-WIDTH)", p, y) - locked) > 0.003
    # and the goalie diagnostic collapses to 5 bins below n=400 (worked example: 0.04, not 0.06)
    pw, yw = worked()
    assert abs(f("goalie-diagnostic.ece(n<400->5bins)", pw, yw) - 0.04) < 1e-12


def test_recorded_forward_ece_scale_is_sum_not_mean():
    # A perfectly calibrated model at n=1732 reads ~0.028 on the sum form; the mean form
    # would read ~0.0028. The recorded forward values (0.0247, 0.0291) sit at the sum-form
    # noise floor, so they cannot have been produced by the 10x-deflated copy.
    v = []
    for s in range(100):
        p, y = draw(1732, 7000 + s)
        v.append(f("frame.ece(backtest-frame)", p, y))
    assert 0.022 < np.mean(v) < 0.034
