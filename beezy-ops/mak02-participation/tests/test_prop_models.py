"""Unit tests for prop_models (MOD-REB-v2, MOD-AST-v2, MOD-3PM-v2 serving math)."""

import math
from pathlib import Path

import numpy as np
import pytest

import prop_models


SAMPLE_REB_ROW = {
    "reb36_mu": 8.4,
    "oreb_share_hat": 0.25,
    "pace_g": 100.2,
    "fga_poss_hat": 0.89,
    "fg_pct_hat": 0.47,
    "opp_fga_poss_hat": 0.88,
    "opp_fg_pct_hat": 0.46,
    "mu_comp": 31.0,
    "sd_comp": 3.5,
    "mu_blow": 26.0,
    "sd_blow": 4.0,
    "mu_ot": 35.0,
    "sd_ot": 4.0,
    "w_competitive": 0.72,
    "w_blowout": 0.22,
    "w_ot": 0.06,
    "p_foul": 0.08,
    "mu_foul": 21.0,
    "sd_foul": 3.0,
}

SAMPLE_AST_ROW = {
    "rate36_mu": 6.2,
    "rate36_var": 0.35,
    "mu_comp": 32.0,
    "sd_comp": 3.2,
    "mu_blow": 27.0,
    "sd_blow": 3.8,
    "mu_ot": 36.0,
    "sd_ot": 3.5,
    "w_competitive": 0.70,
    "w_blowout": 0.24,
    "w_ot": 0.06,
}

SAMPLE_TPM_ROW = {
    "rate36_mu": 2.9,
    "rate36_var": 0.18,
    "mu_comp": 30.0,
    "sd_comp": 3.5,
    "mu_blow": 25.0,
    "sd_blow": 4.0,
    "mu_ot": 34.0,
    "sd_ot": 3.8,
    "w_competitive": 0.68,
    "w_blowout": 0.26,
    "w_ot": 0.06,
}

HAND_PARAMS = {
    "reb": {
        "lg": {"lg_pace": 99.5, "miss_lg": 0.465},
        "links": {
            "2025-26": {"alpha": 0.024, "platt": [-0.05, 0.33]},
            "2026-27": {"alpha": 0.020, "platt": [-0.04, 0.29]},
        },
    },
    "ast": {
        "r_pop": 3.8,
        "s_hat": 0.90,
        "alpha_base": 0.08,
        "beta_cal": {"a": 0.05, "b": 0.41},
        "hinge": {"a": 0.00, "b": 0.30, "c": 0.33},
        "chosen_calibration": "new_hinge",
    },
    "tpm": {
        "r_pop": 1.9,
        "s_hat": 0.97,
        "alpha_base": 0.13,
        "beta_cal": {"a": 0.04, "b": 0.61},
        "hinge": {"a": 0.03, "b": 0.60, "c": 0.02},
        "chosen_calibration": "new_hinge",
    },
}


def test_node_weights_sum_to_one():
    mu_r, wt_r = prop_models.reb_nodes(SAMPLE_REB_ROW, HAND_PARAMS["reb"]["lg"])
    assert mu_r.shape == (54,)
    assert wt_r.shape == (54,)
    assert abs(float(wt_r.sum()) - 1.0) < 1e-9
    assert np.all(mu_r >= 0.0)

    mu_a, wt_a, ae_a = prop_models.ast3pm_nodes(SAMPLE_AST_ROW, HAND_PARAMS["ast"])
    assert mu_a.shape == (27,)
    assert wt_a.shape == (27,)
    assert abs(float(wt_a.sum()) - 1.0) < 1e-9
    assert ae_a >= HAND_PARAMS["ast"]["alpha_base"]

    mu_t, wt_t, ae_t = prop_models.ast3pm_nodes(SAMPLE_TPM_ROW, HAND_PARAMS["tpm"])
    assert mu_t.shape == (27,)
    assert wt_t.shape == (27,)
    assert abs(float(wt_t.sum()) - 1.0) < 1e-9
    assert ae_t >= HAND_PARAMS["tpm"]["alpha_base"]


def test_tails_bounds_monotone_in_line_and_scale():
    cases = [
        ("reb", SAMPLE_REB_ROW, [3.5, 5.5, 7.5, 9.5]),
        ("ast", SAMPLE_AST_ROW, [2.5, 4.5, 6.5, 8.5]),
        ("tpm", SAMPLE_TPM_ROW, [0.5, 1.5, 2.5, 3.5]),
    ]
    for fam, row, lines in cases:
        vals = [prop_models.tail(fam, row, HAND_PARAMS, ln) for ln in lines]
        for v in vals:
            assert 0.0 < v < 1.0
        for a, b in zip(vals, vals[1:]):
            assert a > b, f"{fam} tail not strictly decreasing: {vals}"

        mid = lines[1]
        lo = prop_models.tail(fam, row, HAND_PARAMS, mid, scale=0.8)
        eq = prop_models.tail(fam, row, HAND_PARAMS, mid, scale=1.0)
        hi = prop_models.tail(fam, row, HAND_PARAMS, mid, scale=1.2)
        assert 0.0 < lo < eq < hi < 1.0


def test_pmf_sums_to_one_and_matches_tail():
    for fam, row, line in [
        ("reb", SAMPLE_REB_ROW, 6.5),
        ("ast", SAMPLE_AST_ROW, 4.5),
        ("tpm", SAMPLE_TPM_ROW, 2.5),
    ]:
        p, tail_beyond = prop_models.pmf(fam, row, HAND_PARAMS, kmax=40)
        assert p.shape == (41,)
        assert np.all(np.isfinite(p))
        assert np.all(p >= 0.0)
        assert math.isfinite(tail_beyond) and 0.0 <= tail_beyond <= 1.0
        assert abs(float(p.sum()) + tail_beyond - 1.0) < 1e-6

        k = math.floor(line)
        t_from_pmf = 1.0 - float(p[:k + 1].sum())
        t_direct = prop_models.tail(fam, row, HAND_PARAMS, line)
        assert abs(t_from_pmf - t_direct) < 1e-12


def test_calibration_maps_are_monotone():
    ps = np.linspace(1e-5, 1.0 - 1e-5, 200)

    platt_vals = [prop_models.reb_platt_map(float(p), [-0.05, 0.31]) for p in ps]
    assert all(b >= a for a, b in zip(platt_vals, platt_vals[1:]))

    beta_vals = [prop_models.ast3pm_beta_cal(float(p), {"a": 0.05, "b": 0.40}) for p in ps]
    assert all(b >= a for a, b in zip(beta_vals, beta_vals[1:]))

    hinge_vals = [
        prop_models.ast3pm_hinge_cal(float(p), {"a": 0.0, "b": 0.30, "c": 0.33})
        for p in ps
    ]
    assert all(b >= a for a, b in zip(hinge_vals, hinge_vals[1:]))


def test_dispatcher_link_override_and_invalid_family():
    reb_override = {
        "reb": {
            "lg": HAND_PARAMS["reb"]["lg"],
            "links": HAND_PARAMS["reb"]["links"],
            "link": HAND_PARAMS["reb"]["links"]["2025-26"],
        }
    }
    t_override = prop_models.tail("reb", SAMPLE_REB_ROW, reb_override, 6.5)
    t_direct = prop_models.reb_tail(
        SAMPLE_REB_ROW,
        HAND_PARAMS["reb"]["lg"],
        HAND_PARAMS["reb"]["links"]["2025-26"],
        6.5,
    )
    assert t_override == t_direct

    t_default = prop_models.tail("reb", SAMPLE_REB_ROW, HAND_PARAMS, 6.5)
    assert t_default != t_override

    with pytest.raises(ValueError):
        prop_models.tail("pts", SAMPLE_AST_ROW, HAND_PARAMS, 10.5)
    with pytest.raises(ValueError):
        prop_models.pmf("pts", SAMPLE_AST_ROW, HAND_PARAMS, 30)


def test_ast_anchor_key_is_ignored():
    fam_with_anchor = dict(HAND_PARAMS["ast"], anchor={"k_a": 5.0, "adopted": True})
    assert prop_models.ast3pm_rate_used(SAMPLE_AST_ROW, fam_with_anchor) == prop_models.ast3pm_rate_used(
        SAMPLE_AST_ROW, HAND_PARAMS["ast"]
    )
    assert prop_models.ast3pm_tail(SAMPLE_AST_ROW, fam_with_anchor, 4.5) == prop_models.ast3pm_tail(
        SAMPLE_AST_ROW, HAND_PARAMS["ast"], 4.5
    )


def test_real_params_file_schema_if_present():
    params_path = Path(prop_models.__file__).resolve().parent / "prop_model_params.json"
    if not params_path.exists():
        pytest.skip("prop_model_params.json not built yet")
    params = prop_models.load_params(params_path)
    assert {"reb", "ast", "tpm", "provenance"} <= set(params.keys())
    assert {"lg_pace", "miss_lg"} <= set(params["reb"]["lg"].keys())
    assert {"2024-25", "2025-26", "2026-27"} <= set(params["reb"]["links"].keys())
    for lk in ("2024-25", "2025-26", "2026-27"):
        assert {"alpha", "platt"} <= set(params["reb"]["links"][lk].keys())
        assert len(params["reb"]["links"][lk]["platt"]) == 2
    for fam in ("ast", "tpm"):
        assert {"r_pop", "s_hat", "alpha_base", "beta_cal", "hinge", "chosen_calibration"} <= set(
            params[fam].keys()
        )
        assert {"a", "b"} <= set(params[fam]["beta_cal"].keys())
        assert {"a", "b", "c"} <= set(params[fam]["hinge"].keys())
