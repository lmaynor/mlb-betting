"""Tests for ev.ladder_extrapolation (stdlib + pytest only)."""

from __future__ import annotations

import math
import statistics

from ev.ladder_extrapolation import (
    LadderConfig,
    LadderOutcome,
    Refusal,
    Rung,
    derive_from_ladder,
)

_ND = statistics.NormalDist()


def _normal_p(x: float, mu: float, sigma: float) -> float:
    return _ND.cdf(-((x - mu) / sigma))


def _quad_p(x: float, a: float, b: float, c: float) -> float:
    return _ND.cdf(-(a + b * x + c * x * x))


def _make_normal_rungs(
    strikes: list[float], mu: float = 225.0, sigma: float = 17.0, age_s: float = 60.0
) -> list[Rung]:
    return [Rung(strike=s, p=_normal_p(s, mu, sigma), age_s=age_s) for s in strikes]


def test_synthetic_normal_ladder_recovery() -> None:
    mu, sigma = 225.0, 17.0
    strikes = [209.5, 214.5, 219.5, 224.5, 229.5, 234.5, 239.5, 244.5]
    rungs = _make_normal_rungs(strikes, mu=mu, sigma=sigma, age_s=60.0)
    cfg = LadderConfig()

    x_alt = 222.0
    outcome = derive_from_ladder(rungs, x_alt=x_alt, x_main=225.0, p_main=0.50, cfg=cfg)
    assert outcome.refusal is None
    assert outcome.result is not None
    res = outcome.result

    assert res.form == "normal"
    assert res.mu is not None and abs(res.mu - mu) < 1e-6
    assert res.sigma is not None and abs(res.sigma - sigma) < 1e-6
    assert abs(res.p_fair - _normal_p(x_alt, mu, sigma)) < 0.005
    assert res.n_rungs == 8
    assert res.n_dropped == 0
    assert res.probit_rmse < 1e-9
    assert res.probit_rmse_pre < 1e-9
    assert res.max_rung_age_used_s == 60.0


def test_synthetic_skew_ladder_selected_and_beats_linear() -> None:
    # Monotone quadratic probit around x0 = 225.0:
    # z(x) = 0.0 + 0.055 * (x - 225) + 0.0012 * (x - 225)^2
    x0 = 225.0
    b0 = 0.055
    c0 = 0.0012
    a = -b0 * x0 + c0 * x0 * x0
    b = b0 - 2.0 * c0 * x0
    c = c0

    strikes = [207.5, 212.5, 217.5, 222.5, 227.5, 232.5, 237.5, 242.5]
    # Verify test fixture itself is strictly monotone across the span.
    assert b + 2.0 * c * strikes[0] > 0.0
    assert b + 2.0 * c * strikes[-1] > 0.0

    rungs = [Rung(strike=s, p=_quad_p(s, a, b, c), age_s=45.0) for s in strikes]
    cfg = LadderConfig()

    # Alt strike near the edge of the span where curvature matters.
    x_alt = 240.5
    p_true = _quad_p(x_alt, a, b, c)

    skew_out = derive_from_ladder(rungs, x_alt=x_alt, x_main=225.0, p_main=0.50, cfg=cfg)
    assert skew_out.refusal is None
    assert skew_out.result is not None
    assert skew_out.result.form == "skew"
    assert skew_out.result.mu is None
    assert skew_out.result.sigma is None
    assert skew_out.result.n_rungs == 8
    assert skew_out.result.n_dropped == 0
    skew_err = abs(skew_out.result.p_fair - p_true)

    # Compare against forcing the linear form via an impossibly high skew_t_min.
    lin_cfg = LadderConfig(skew_t_min=1e30, max_probit_rmse=1.0)
    lin_out = derive_from_ladder(rungs, x_alt=x_alt, x_main=225.0, p_main=0.50, cfg=lin_cfg)
    assert lin_out.refusal is None
    assert lin_out.result is not None
    assert lin_out.result.form == "normal"
    lin_err = abs(lin_out.result.p_fair - p_true)

    assert skew_err < 0.001
    assert skew_err < lin_err


def test_refusal_too_few_rungs_and_empty() -> None:
    cfg = LadderConfig()
    out_empty = derive_from_ladder([], x_alt=225.5, x_main=225.0, p_main=0.50, cfg=cfg)
    assert out_empty.result is None
    assert out_empty.refusal == Refusal.TOO_FEW_RUNGS

    rungs_3 = _make_normal_rungs([220.5, 224.5, 228.5])
    out_3 = derive_from_ladder(rungs_3, x_alt=225.5, x_main=225.0, p_main=0.50, cfg=cfg)
    assert out_3.result is None
    assert out_3.refusal == Refusal.TOO_FEW_RUNGS


def test_refusal_ladder_stale() -> None:
    rungs = _make_normal_rungs([215.5, 220.5, 225.5, 230.5, 235.5], age_s=3600.0)
    cfg = LadderConfig(max_rung_age_s=1800.0)
    out = derive_from_ladder(rungs, x_alt=222.5, x_main=225.0, p_main=0.50, cfg=cfg)
    assert out.result is None
    assert out.refusal == Refusal.LADDER_STALE


def test_refusal_anchor_moved_p_main_and_fitted() -> None:
    rungs = _make_normal_rungs([215.5, 220.5, 225.5, 230.5, 235.5], mu=225.0, sigma=17.0)
    cfg = LadderConfig()

    out_print = derive_from_ladder(rungs, x_alt=222.5, x_main=225.0, p_main=0.80, cfg=cfg)
    assert out_print.result is None
    assert out_print.refusal == Refusal.ANCHOR_MOVED

    # Fitted p at x_main=245.0 is well below 0.35 even when p_main=None.
    out_fit = derive_from_ladder(rungs, x_alt=222.5, x_main=245.0, p_main=None, cfg=cfg)
    assert out_fit.result is None
    assert out_fit.refusal == Refusal.ANCHOR_MOVED


def test_scrambled_rung_dropped_or_high_residual() -> None:
    mu, sigma = 225.0, 17.0
    strikes = [211.0, 215.0, 219.0, 223.0, 227.0, 231.0, 235.0, 239.0]
    clean_rungs = _make_normal_rungs(strikes, mu=mu, sigma=sigma, age_s=60.0)
    cfg = LadderConfig()
    x_alt = 220.5

    clean_out = derive_from_ladder(clean_rungs, x_alt=x_alt, x_main=225.0, p_main=0.50, cfg=cfg)
    assert clean_out.result is not None
    p_clean = clean_out.result.p_fair

    scrambled = list(clean_rungs)
    scrambled[3] = Rung(strike=223.0, p=min(0.95, scrambled[3].p + 0.30), age_s=60.0)

    out = derive_from_ladder(scrambled, x_alt=x_alt, x_main=225.0, p_main=0.50, cfg=cfg)
    if out.refusal is not None:
        assert out.result is None
        assert out.refusal == Refusal.FIT_RESIDUAL_HIGH
    else:
        assert out.result is not None
        assert out.result.n_dropped == 1
        assert abs(out.result.p_fair - p_clean) < 0.01
        assert out.result.probit_rmse < out.result.probit_rmse_pre


def test_refusal_flat_ladder_sigma_implausible_or_fit_failed() -> None:
    strikes = [200.0, 210.0, 220.0, 230.0, 240.0, 250.0]
    # Nearly flat around 0.50 => huge sigma (positive tiny slope) or non-positive slope.
    ps = [0.502, 0.501, 0.5005, 0.4995, 0.499, 0.498]
    rungs = [Rung(strike=s, p=p, age_s=30.0) for s, p in zip(strikes, ps)]
    cfg = LadderConfig()

    out = derive_from_ladder(rungs, x_alt=225.0, x_main=225.0, p_main=0.50, cfg=cfg)
    assert out.result is None
    assert out.refusal in (Refusal.SIGMA_IMPLAUSIBLE, Refusal.FIT_FAILED)


def test_boundary_prices_dropped_not_error() -> None:
    strikes = [215.5, 220.5, 225.5, 230.5, 235.5]
    rungs = _make_normal_rungs(strikes, mu=225.0, sigma=17.0)
    rungs.extend([Rung(strike=180.0, p=0.999, age_s=10.0), Rung(strike=270.0, p=0.001, age_s=10.0)])
    out = derive_from_ladder(rungs, x_alt=222.5, x_main=225.0, p_main=0.50, cfg=LadderConfig())
    assert out.refusal is None
    assert out.result is not None
    assert out.result.n_rungs == 5


def test_duplicate_strikes_keep_freshest_and_negative_age_clamped() -> None:
    mu, sigma = 225.0, 17.0
    strikes = [215.5, 220.5, 225.5, 230.5, 235.5]
    rungs = _make_normal_rungs(strikes, mu=mu, sigma=sigma, age_s=120.0)
    # Add a stale bad print and a fresh negative-age print for the same strike.
    rungs.append(Rung(strike=225.5, p=0.80, age_s=500.0))
    rungs.append(Rung(strike=220.5, p=_normal_p(220.5, mu, sigma), age_s=-15.0))

    out = derive_from_ladder(rungs, x_alt=222.5, x_main=225.0, p_main=0.50, cfg=LadderConfig())
    assert out.refusal is None
    assert out.result is not None
    assert out.result.n_rungs == 5
    assert out.result.mu is not None and abs(out.result.mu - mu) < 1e-6
    assert out.result.max_rung_age_used_s == 120.0


def test_x_alt_on_rung_uses_fit_not_raw_rung() -> None:
    mu, sigma = 225.0, 17.0
    strikes = [215.5, 220.5, 225.5, 230.5, 235.5]
    rungs = _make_normal_rungs(strikes, mu=mu, sigma=sigma, age_s=30.0)
    # Slightly perturb the rung at 225.5 so raw p differs from the fitted curve.
    perturbed_p = 0.56
    rungs[2] = Rung(strike=225.5, p=perturbed_p, age_s=30.0)

    out = derive_from_ladder(rungs, x_alt=225.5, x_main=225.0, p_main=0.50, cfg=LadderConfig())
    assert out.refusal is None
    assert out.result is not None
    assert out.result.form == "normal"
    assert abs(out.result.p_fair - perturbed_p) > 0.01
    assert out.result.mu is not None and out.result.sigma is not None
    expected_fit_p = _normal_p(225.5, out.result.mu, out.result.sigma)
    assert math.isclose(out.result.p_fair, expected_fit_p, rel_tol=1e-12, abs_tol=1e-12)


def test_skew_non_monotone_at_x_alt_refuses() -> None:
    # Negative c curves downward for large x so derivative turns <= 0 well past the span.
    x0, b0, c0 = 225.0, 0.06, -0.0011
    a = -b0 * x0 + c0 * x0 * x0
    b = b0 - 2.0 * c0 * x0
    c = c0
    strikes = [207.5, 212.5, 217.5, 222.5, 227.5, 232.5, 237.5, 242.5]
    assert b + 2.0 * c * strikes[0] > 0.0
    assert b + 2.0 * c * strikes[-1] > 0.0

    rungs = [Rung(strike=s, p=_quad_p(s, a, b, c), age_s=30.0) for s in strikes]
    x_alt = 265.0  # derivative = 0.06 - 0.0022 * 40 = -0.028 < 0
    out = derive_from_ladder(rungs, x_alt=x_alt, x_main=225.0, p_main=0.50, cfg=LadderConfig())
    assert out.result is None
    assert out.refusal == Refusal.NON_MONOTONE


def test_determinism() -> None:
    rungs = _make_normal_rungs([213.5, 218.5, 223.5, 228.5, 233.5, 238.5], age_s=90.0)
    cfg = LadderConfig()
    out1: LadderOutcome = derive_from_ladder(rungs, x_alt=226.0, x_main=225.0, p_main=0.50, cfg=cfg)
    out2: LadderOutcome = derive_from_ladder(list(reversed(rungs)), x_alt=226.0, x_main=225.0, p_main=0.50, cfg=cfg)
    assert out1 == out2


def test_beyond_range_refusal_and_near_edge_service() -> None:
    # Normal ladder, sigma 17, strikes span 213.5..238.5, mu 225.
    # x_alt 260: distance (260-225)/17 = 2.06 sd > the 1.5 dist cap ->
    # BEYOND_RANGE. x_alt 244.5: dist 1.15 sd, 0.35 sd past the span edge
    # (inside the 1.0 extrapolation cap) -> served.
    rungs = _make_normal_rungs([213.5, 218.5, 223.5, 228.5, 233.5, 238.5], age_s=60.0)
    cfg = LadderConfig()
    far = derive_from_ladder(rungs, x_alt=260.0, x_main=225.0, p_main=0.50, cfg=cfg)
    assert far.result is None and far.refusal == Refusal.BEYOND_RANGE
    near = derive_from_ladder(rungs, x_alt=244.5, x_main=225.0, p_main=0.50, cfg=cfg)
    assert near.result is not None
    inside = derive_from_ladder(rungs, x_alt=230.5, x_main=225.0, p_main=0.50, cfg=cfg)
    assert inside.result is not None


def test_beyond_range_distance_cap_inside_span() -> None:
    # Wide ladder so x_alt sits INSIDE the span; only the distance-from-main
    # cap can refuse it. sigma 17, main 225: x_alt 251.5 is 1.56 sd away.
    strikes = [199.5, 209.5, 219.5, 229.5, 239.5, 249.5, 259.5]
    rungs = _make_normal_rungs(strikes, age_s=60.0)
    out = derive_from_ladder(rungs, x_alt=251.5, x_main=225.0, p_main=0.50, cfg=LadderConfig())
    assert out.result is None and out.refusal == Refusal.BEYOND_RANGE
    ok = derive_from_ladder(rungs, x_alt=249.5, x_main=225.0, p_main=0.50, cfg=LadderConfig())
    assert ok.result is not None
