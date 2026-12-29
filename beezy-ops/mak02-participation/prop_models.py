"""Sanctioned NBA player-prop serving generators (MOD-REB-v2, MOD-AST-v2, MOD-3PM-v2).

Pure numpy + scipy functions over plain Python dicts (no pandas at runtime).
Mirrors the reference offline grading implementations verbatim:

Provenance:
- Rebounds ("reb", MOD-REB-v2):
    Math mirrors ``~/workspace/beezy/mod-reb-v2/code/fit_grade.py`` and
    ``~/workspace/beezy/rebounds-shadow-arms/reb_row_builder.py``
    (``node_tensor``, ``raw_probs``, ``apply_platt``).
    League constants: ``miss_lg`` from ``mod-reb-v2/outputs/bridge_meta.json``
    (key ``miss_per_poss_lg``); ``lg_pace`` computed from
    ``engine-build/tables/team_game.parquet`` for ``game_date < 2023-10-01``
    (same definition as ``fit_grade.py`` and ``reb_row_builder.py``).
    Chain links: ``2024-25`` (alpha_F1/platt_F1) and ``2025-26``
    (alpha_S1/platt_S1) from ``mod-reb-v2/outputs/metrics.json`` ``fit_record``;
    ``2026-27`` from ``reb_row_builder.fit_chain`` / ``reb_chain_fit.json``.
- Assists ("ast", MOD-AST-v2) and Made Threes ("tpm", MOD-3PM-v2):
    Math mirrors ``~/workspace/beezy/mod-ast-3pm-v2/build_refits.py``
    (``alpha_eff_of``, ``p_over_mixture``, Beta recalibration, M5 hinge map).
    Parameters from ``~/workspace/beezy/mod-ast-3pm-v2/outputs/fitted_params.json``
    keys ``"MOD-AST-v2"`` and ``"MOD-3PM-v2"``.

Important implementation notes:
- **Anchor exclusion (MOD-AST-v2):** ``fitted_params.json`` contains an
  ``"anchor": {"k_a": 5.0, "adopted": true}`` entry under ``MOD-AST-v2`` from
  the separate early-season ablation in ``build_refits.py``. That anchor is
  NOT part of the graded probabilities (``p_raw_new``, ``p_cal_new``,
  ``p_hinge_new``) and is intentionally NOT implemented here; including it
  would break reproduction of the graded holdout artifact.
- **Probability clipping EPS:** Both reference scripts clip probabilities to
  ``[1e-6, 1 - 1e-6]`` before ``logit`` (and ``build_refits.py`` also clips
  calibrated outputs to ``[1e-6, 1 - 1e-6]``). This module mirrors
  ``EPS = 1e-6`` verbatim to match the graded artifacts exactly.
- **AST/3PM minutes mixture:** ``build_refits.py`` integrates over the 3 macro
  regimes (competitive, blowout, OT) with NO foul branch (27 Gauss-Hermite
  nodes total), using probabilists' Gauss-Hermite (``hermegauss(9)``).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from numpy.polynomial.hermite import hermgauss
from numpy.polynomial.hermite_e import hermegauss
from scipy.special import expit, logit
from scipy.stats import nbinom

DEFAULT_PARAMS_PATH = Path(__file__).resolve().parent / "prop_model_params.json"

# Matches EPS = 1e-6 in mod-reb-v2/code/fit_grade.py and reb_row_builder.py.
EPS_REB = 1e-6

# Matches clip(p, lo=1e-6, hi=1 - 1e-6) in mod-ast-3pm-v2/build_refits.py.
EPS_AST3PM = 1e-6

# Rebounds quadrature: physicists' Hermite, 9 points (54 nodes = 3 regimes x 2 foul branches x 9).
_reb_gx_raw, _reb_gw_raw = hermgauss(9)
_REB_GX = _reb_gx_raw * math.sqrt(2.0)
_REB_GW = _reb_gw_raw / math.sqrt(math.pi)

# AST/3PM quadrature: probabilists' Hermite, 9 points (27 nodes = 3 regimes x 9, no foul branch).
_ast_gx_raw, _ast_gw_raw = hermegauss(9)
_AST_GX = _ast_gx_raw
_AST_GW = _ast_gw_raw / _ast_gw_raw.sum()

_REGIMES = (
    ("mu_comp", "sd_comp", "w_competitive"),
    ("mu_blow", "sd_blow", "w_blowout"),
    ("mu_ot", "sd_ot", "w_ot"),
)


def load_params(path: str | Path | None = None) -> dict[str, Any]:
    """Load serving parameters JSON from ``path`` or ``prop_model_params.json`` next to this module."""
    p = DEFAULT_PARAMS_PATH if path is None else Path(path)
    return json.loads(p.read_text())


def _reb_platt(raw: float | np.ndarray, ab: list[float] | tuple[float, float]) -> np.ndarray | float:
    a, b = float(ab[0]), float(ab[1])
    z = logit(np.clip(raw, EPS_REB, 1.0 - EPS_REB))
    out = expit(a + b * z)
    return float(out) if np.ndim(out) == 0 else out


def reb_platt_map(raw: float, ab: list[float] | tuple[float, float]) -> float:
    """Apply the MOD-REB-v2 Platt-on-logit calibration map to a raw tail probability."""
    return float(_reb_platt(raw, ab))


def reb_nodes(row: dict[str, Any], lg: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """Single-row MOD-REB-v2 node tensor mirroring ``reb_row_builder.node_tensor``.

    Returns ``(mu, wt)``, each a float ndarray of shape ``(54,)``.
    """
    lg_pace = float(lg["lg_pace"])
    miss_lg = float(lg["miss_lg"])
    denom = lg_pace * miss_lg

    pace_g = float(row["pace_g"])
    env_o = pace_g * float(row["fga_poss_hat"]) * (1.0 - float(row["fg_pct_hat"])) / denom
    env_d = pace_g * float(row["opp_fga_poss_hat"]) * (1.0 - float(row["opp_fg_pct_hat"])) / denom
    share = float(row["oreb_share_hat"])
    rate = (float(row["reb36_mu"]) / 36.0) * (share * env_o + (1.0 - share) * env_d)

    pf = float(row["p_foul"])
    mu_f = float(row["mu_foul"])
    sd_f = float(row["sd_foul"])

    mu = np.zeros(54, dtype=float)
    wt = np.zeros(54, dtype=float)
    col = 0
    for mc, sc, wc in _REGIMES:
        mu_r = float(row[mc])
        sd_r = float(row[sc])
        w_r = float(row[wc])
        for branch_mu, branch_sd, branch_w in ((mu_r, sd_r, 1.0 - pf), (mu_f, sd_f, pf)):
            m_nodes = np.clip(branch_mu + branch_sd * _REB_GX, 0.0, None)
            mu[col:col + 9] = m_nodes * rate
            wt[col:col + 9] = (w_r * branch_w) * _REB_GW
            col += 9
    return mu, wt


def _nb_tail_from_nodes(
    mu: np.ndarray,
    wt: np.ndarray,
    alpha: float,
    line: float,
    scale: float = 1.0,
) -> float:
    r = 1.0 / float(alpha)
    mu_s = mu * float(scale)
    pnb = r / (r + mu_s)
    sf = nbinom.sf(math.floor(float(line)), r, pnb)
    return float(np.sum(wt * sf))


def reb_raw_tail(
    row: dict[str, Any],
    lg: dict[str, Any],
    alpha: float,
    line: float,
    scale: float = 1.0,
) -> float:
    """Uncalibrated P(Y > line) for MOD-REB-v2."""
    mu, wt = reb_nodes(row, lg)
    return _nb_tail_from_nodes(mu, wt, alpha, line, scale=scale)


def reb_tail(
    row: dict[str, Any],
    lg: dict[str, Any],
    link: dict[str, Any],
    line: float,
    scale: float = 1.0,
) -> float:
    """Calibrated P(Y > line) for MOD-REB-v2 using chain ``link = {"alpha": ..., "platt": [a, b]}``."""
    raw = reb_raw_tail(row, lg, link["alpha"], line, scale=scale)
    return float(_reb_platt(raw, link["platt"]))


def reb_pmf(
    row: dict[str, Any],
    lg: dict[str, Any],
    link: dict[str, Any],
    kmax: int,
) -> tuple[np.ndarray, float]:
    """Calibrated discrete PMF on ``0..kmax`` and tail mass ``P(Y > kmax)`` for MOD-REB-v2."""
    mu, wt = reb_nodes(row, lg)
    r = 1.0 / float(link["alpha"])
    pnb = r / (r + mu)
    ks = np.arange(0, int(kmax) + 1, dtype=float)
    sf_mat = nbinom.sf(ks[:, None], r, pnb[None, :])
    raw_t = sf_mat @ wt
    cal_t = np.asarray(_reb_platt(raw_t, link["platt"]), dtype=float)

    pmf = np.empty(int(kmax) + 1, dtype=float)
    pmf[0] = 1.0 - cal_t[0]
    pmf[1:] = cal_t[:-1] - cal_t[1:]
    return pmf, float(cal_t[-1])


# ----------------------------------------------------------------- AST / 3PM
# NOTE: MOD-AST-v2's "anchor" component is intentionally NOT implemented here.
# See module docstring.

def ast3pm_rate_used(row: dict[str, Any], fam: dict[str, Any]) -> float:
    """Shrunk per-36 rate ``r_pop + s_hat * (rate36_mu - r_pop)``."""
    r_pop = float(fam["r_pop"])
    s_hat = float(fam["s_hat"])
    return float(r_pop + s_hat * (float(row["rate36_mu"]) - r_pop))


def ast3pm_alpha_eff(
    row: dict[str, Any],
    fam: dict[str, Any],
    rate_used: float | None = None,
) -> float:
    """Effective Negative Binomial dispersion mirroring ``build_refits.alpha_eff_of``."""
    if rate_used is None:
        rate_used = ast3pm_rate_used(row, fam)
    alpha_base = float(fam["alpha_base"])
    s_hat = float(fam["s_hat"])
    var_r = float(row["rate36_var"])
    denom = max(float(rate_used), 0.05) ** 2
    rel = float(np.clip((s_hat ** 2) * var_r / denom, 0.0, 0.50))
    return float(np.clip(alpha_base + rel, alpha_base, 0.65))


def ast3pm_nodes(
    row: dict[str, Any],
    fam: dict[str, Any],
    scale: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Single-row MOD-AST-v2 / MOD-3PM-v2 node tensor (3 regimes, no foul branch).

    Returns ``(mu, wt, alpha_eff)`` where ``mu`` and ``wt`` have shape ``(27,)``.
    """
    rate_used = ast3pm_rate_used(row, fam)
    alpha_eff = ast3pm_alpha_eff(row, fam, rate_used=rate_used)
    scaled_rate = rate_used * float(scale)

    mu = np.zeros(27, dtype=float)
    wt = np.zeros(27, dtype=float)
    col = 0
    for mc, sc, wc in _REGIMES:
        w_r = float(row[wc])
        mm = float(row[mc])
        ss = float(row[sc])
        mins = np.clip(mm + ss * _AST_GX, 0.25, None)
        mu[col:col + 9] = scaled_rate * mins / 36.0
        wt[col:col + 9] = w_r * _AST_GW
        col += 9
    return mu, wt, alpha_eff


def _ast3pm_beta(raw: float | np.ndarray, beta_cal: dict[str, Any]) -> np.ndarray | float:
    x = logit(np.clip(raw, EPS_AST3PM, 1.0 - EPS_AST3PM))
    z = float(beta_cal["a"]) + float(beta_cal["b"]) * x
    out = np.clip(expit(z), EPS_AST3PM, 1.0 - EPS_AST3PM)
    return float(out) if np.ndim(out) == 0 else out


def _ast3pm_hinge(raw: float | np.ndarray, hinge: dict[str, Any]) -> np.ndarray | float:
    x = logit(np.clip(raw, EPS_AST3PM, 1.0 - EPS_AST3PM))
    z = float(hinge["a"]) + float(hinge["b"]) * x + float(hinge["c"]) * np.clip(x, 0.0, None)
    out = np.clip(expit(z), EPS_AST3PM, 1.0 - EPS_AST3PM)
    return float(out) if np.ndim(out) == 0 else out


def ast3pm_beta_cal(raw: float, beta_cal: dict[str, Any]) -> float:
    """Apply the Beta (logit-linear) calibration map from ``build_refits.py``."""
    return float(_ast3pm_beta(raw, beta_cal))


def ast3pm_hinge_cal(raw: float, hinge: dict[str, Any]) -> float:
    """Apply the M5 hinge-on-logit calibration map from ``build_refits.py``."""
    return float(_ast3pm_hinge(raw, hinge))


def _ast3pm_calibrate(raw: float | np.ndarray, fam: dict[str, Any]) -> np.ndarray | float:
    chosen = fam.get("chosen_calibration", "new_hinge")
    if chosen == "new_hinge":
        return _ast3pm_hinge(raw, fam["hinge"])
    if chosen == "new_cal":
        return _ast3pm_beta(raw, fam["beta_cal"])
    raise ValueError(f"Unsupported chosen_calibration: {chosen!r}")


def ast3pm_raw_tail(
    row: dict[str, Any],
    fam: dict[str, Any],
    line: float,
    scale: float = 1.0,
) -> float:
    """Uncalibrated P(Y > line) for MOD-AST-v2 / MOD-3PM-v2."""
    mu, wt, alpha_eff = ast3pm_nodes(row, fam, scale=scale)
    return _nb_tail_from_nodes(mu, wt, alpha_eff, line, scale=1.0)


def ast3pm_tail(
    row: dict[str, Any],
    fam: dict[str, Any],
    line: float,
    scale: float = 1.0,
) -> float:
    """Calibrated P(Y > line) for MOD-AST-v2 / MOD-3PM-v2 (hinge by default)."""
    raw = ast3pm_raw_tail(row, fam, line, scale=scale)
    return float(_ast3pm_calibrate(raw, fam))


def ast3pm_pmf(
    row: dict[str, Any],
    fam: dict[str, Any],
    kmax: int,
) -> tuple[np.ndarray, float]:
    """Calibrated discrete PMF on ``0..kmax`` and tail mass ``P(Y > kmax)`` for AST/3PM."""
    mu, wt, alpha_eff = ast3pm_nodes(row, fam, scale=1.0)
    r = 1.0 / float(alpha_eff)
    pnb = r / (r + mu)
    ks = np.arange(0, int(kmax) + 1, dtype=float)
    sf_mat = nbinom.sf(ks[:, None], r, pnb[None, :])
    raw_t = sf_mat @ wt
    cal_t = np.asarray(_ast3pm_calibrate(raw_t, fam), dtype=float)

    pmf = np.empty(int(kmax) + 1, dtype=float)
    pmf[0] = 1.0 - cal_t[0]
    pmf[1:] = cal_t[:-1] - cal_t[1:]
    return pmf, float(cal_t[-1])


# ---------------------------------------------------------------- dispatcher

def _reb_link(reb_cfg: dict[str, Any]) -> dict[str, Any]:
    if "link" in reb_cfg and reb_cfg["link"] is not None:
        return reb_cfg["link"]
    return reb_cfg["links"]["2026-27"]


def tail(
    family: str,
    row: dict[str, Any],
    params: dict[str, Any],
    line: float,
    scale: float = 1.0,
) -> float:
    """Generic calibrated tail probability dispatcher for ``family`` in ``{"reb", "ast", "tpm"}``."""
    if family == "reb":
        reb_cfg = params["reb"]
        return reb_tail(row, reb_cfg["lg"], _reb_link(reb_cfg), line, scale=scale)
    if family in ("ast", "tpm"):
        return ast3pm_tail(row, params[family], line, scale=scale)
    raise ValueError(f"Unknown family: {family!r}; expected one of 'reb', 'ast', 'tpm'")


def pmf(
    family: str,
    row: dict[str, Any],
    params: dict[str, Any],
    kmax: int,
) -> tuple[np.ndarray, float]:
    """Generic calibrated PMF dispatcher for ``family`` in ``{"reb", "ast", "tpm"}``."""
    if family == "reb":
        reb_cfg = params["reb"]
        return reb_pmf(row, reb_cfg["lg"], _reb_link(reb_cfg), kmax)
    if family in ("ast", "tpm"):
        return ast3pm_pmf(row, params[family], kmax)
    raise ValueError(f"Unknown family: {family!r}; expected one of 'reb', 'ast', 'tpm'")
