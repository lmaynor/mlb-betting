"""Shared-latent-minutes v2 for OPS-185 / MOD-47 (ITEM 7, Dec 11, 2026).

Construction (per both Neon/NotebookLM rulings):
  * Discrete Rebounds and Assists marginals: Negative Binomial counts whose
    means scale with minutes, (calib, r) fit on DEV training folds only
    (fit.fit_nb_component, the package's T2-mixture-marginalized NB fit).
  * Coupling: a SHARED DISCRETE MINUTES DISTRIBUTION. Each player-game's
    pre-game T2 mixture (competitive / blowout / OT regimes, weights
    w_*) is discretized to integer minutes 0..53: P(M=m) is the regime
    mixture of Normal(mu_regime, sd_regime) mass on [m-0.5, m+0.5).
    The SAME minutes value drives both counts:
        Reb | M=m ~ NB(mean = calib_r * reb36 * m/36, r_r)
        Ast | M=m ~ NB(mean = calib_a * ast36 * m/36, r_a)
    conditionally independent given m. All Reb-Ast dependence therefore
    comes from shared playing time, exactly as directed -- there is no
    Gaussian copula on the counts in the v2 arm.
  * RA pmf = sum_m P(M=m) * (pmf_reb(.|m) (*) pmf_ast(.|m)) on the
    0..60 + 61+ grid, computed by batched FFT convolution (deterministic,
    no Monte Carlo).

Comparator arms (same marginals / same folds):
  * Gaussian copula arm: the minutes-MARGINALIZED discrete Reb and Ast
    marginals (each already a mixture over the minutes distribution, so
    each marginal is used on its own) coupled by a Gaussian copula with
    rho fit on the training fold (log-residual correlation, clipped to
    [0, 0.6]; the notebook's empirical prior rho ~ 0.22, measured
    +0.248 +/- 0.005 in prior work, is the starting reference and is
    recorded alongside the fitted value). Monte Carlo with a fixed seed,
    matching the package's 4,000-draw convention. This arm stays in code
    as the comparator; it is NOT the default.
  * Direct arm: NB fit directly on RA (fit.fit_nb_component on ra).
  * Naive arm: analytic Poisson baseline (fit.predict_pmfs convention,
    rate = (reb36+ast36) * exp_minutes / 36).
"""

from typing import Any, Dict

import numpy as np
import pandas as pd
from scipy.stats import norm

PMF_BINS = 62  # 0..60 + 61+ tail
MINUTES_GRID = np.arange(0, 54)  # integer minutes 0..53
RHO_PRIOR_REFERENCE = 0.22  # notebook empirical prior (measured +0.248)


def minutes_pmf(df: pd.DataFrame) -> np.ndarray:
    """(N, 54) shared discrete minutes distribution from the T2 mixture."""
    w = np.column_stack([df[c].to_numpy(dtype=float) for c in
                         ("w_competitive", "w_blowout", "w_ot")])
    w = np.maximum(w, 0.0)
    w = w / np.maximum(w.sum(axis=1, keepdims=True), 1e-12)
    mu = np.column_stack([df[c].to_numpy(dtype=float) for c in
                          ("mu_comp", "mu_blow", "mu_ot")])
    sd = np.maximum(np.column_stack([df[c].to_numpy(dtype=float) for c in
                                     ("sd_comp", "sd_blow", "sd_ot")]), 0.25)
    m = MINUTES_GRID.astype(float)
    lo = (m[None, None, :] - 0.5 - mu[:, :, None]) / sd[:, :, None]
    hi = (m[None, None, :] + 0.5 - mu[:, :, None]) / sd[:, :, None]
    mass = norm.cdf(hi) - norm.cdf(lo)  # (N, 3, 54)
    # Capped support, mirroring fit.py's MIN_CLIP_MAX = 53: the first
    # bucket absorbs all mass below 0.5 and the last bucket (53) absorbs
    # all mass at/above 52.5, so the distribution sums to 1 even for the
    # bank's corrupt T2 rows with regime means far above any real game
    # length (dev carries mu up to 240 on a handful of rows).
    mass[:, :, 0] = norm.cdf(hi[:, :, 0])
    mass[:, :, -1] = 1.0 - norm.cdf(lo[:, :, -1])
    pmf = np.einsum("nr,nrk->nk", w, mass)
    pmf = np.maximum(pmf, 0.0)
    pmf /= np.maximum(pmf.sum(axis=1, keepdims=True), 1e-12)
    return pmf


def _nb_pmf(lam: np.ndarray, r: float) -> np.ndarray:
    """NB pmf on 0..60 + tail for mean array lam (...,) -> (..., 62)."""
    from scipy.special import gammaln
    k = np.arange(PMF_BINS - 1, dtype=float)
    lam_b = np.maximum(lam, 1e-9)[..., None]
    log_pmf = (gammaln(k + r) - gammaln(r) - gammaln(k + 1.0)
               + r * np.log(r / (r + lam_b))
               + k * np.log(lam_b / (r + lam_b)))
    pmf = np.exp(log_pmf)
    tail = np.maximum(0.0, 1.0 - pmf.sum(axis=-1, keepdims=True))
    return np.concatenate([pmf, tail], axis=-1)


def _convolve_rows(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Row-wise convolution of (N,62) pmfs, truncated back to (N,62)
    with overflow mass folded into the 61+ tail bucket."""
    n = a.shape[0]
    size = 128
    fa = np.fft.rfft(a, n=size, axis=1)
    fb = np.fft.rfft(b, n=size, axis=1)
    full = np.fft.irfft(fa * fb, n=size, axis=1)
    conv = full[:, :PMF_BINS].copy()
    conv[:, -1] += full[:, PMF_BINS:].sum(axis=1)
    conv = np.maximum(conv, 0.0)
    conv /= np.maximum(conv.sum(axis=1, keepdims=True), 1e-12)
    return conv


def v2_pmfs(df: pd.DataFrame, params: Dict[str, Any],
            chunk: int = 2000) -> Dict[str, np.ndarray]:
    """Return {'pmf_v2', 'pmf_reb_marg', 'pmf_ast_marg'} for the frame."""
    m_pmf = minutes_pmf(df)
    reb36 = np.maximum(df["reb36_mu"].to_numpy(dtype=float), 0.0)
    ast36 = np.maximum(df["ast36_mu"].to_numpy(dtype=float), 0.0)
    cr, rr = float(params["reb"]["calib"]), float(params["reb"]["r"])
    ca, ra_ = float(params["ast"]["calib"]), float(params["ast"]["r"])
    n = len(df)
    pmf_v2 = np.zeros((n, PMF_BINS))
    pmf_rm = np.zeros((n, PMF_BINS))
    pmf_am = np.zeros((n, PMF_BINS))
    scale = MINUTES_GRID.astype(float) / 36.0  # (54,)
    for s in range(0, n, chunk):
        e = min(s + chunk, n)
        w = m_pmf[s:e]  # (B,54)
        lam_r = cr * reb36[s:e, None] * scale[None, :]  # (B,54)
        lam_a = ca * ast36[s:e, None] * scale[None, :]
        pr = _nb_pmf(lam_r, rr)  # (B,54,62)
        pa = _nb_pmf(lam_a, ra_)
        pmf_rm[s:e] = np.einsum("bk,bkj->bj", w, pr)
        pmf_am[s:e] = np.einsum("bk,bkj->bj", w, pa)
        joint = np.zeros((e - s, PMF_BINS))
        for k in range(pr.shape[1]):
            if w[:, k].max() <= 0.0:
                continue
            joint += w[:, k][:, None] * _convolve_rows(pr[:, k, :], pa[:, k, :])
        joint /= np.maximum(joint.sum(axis=1, keepdims=True), 1e-12)
        pmf_v2[s:e] = joint
    return {"pmf_v2": pmf_v2, "pmf_reb_marg": pmf_rm, "pmf_ast_marg": pmf_am}


def copula_pmf(pmf_r: np.ndarray, pmf_a: np.ndarray, rho: float,
               n_draws: int = 4000, seed: int = 185) -> np.ndarray:
    """Gaussian-copula comparator: couple the two discrete marginals with
    correlated standard normals, inverse-CDF sample each count, sum."""
    rng = np.random.default_rng(seed)
    n = len(pmf_r)
    out = np.zeros((n, PMF_BINS), dtype=np.float64)
    cdf_r = np.cumsum(pmf_r, axis=1)
    cdf_a = np.cumsum(pmf_a, axis=1)
    z1 = rng.standard_normal((n_draws, n))
    z2 = rho * z1 + np.sqrt(max(1.0 - rho * rho, 0.0)) * rng.standard_normal((n_draws, n))
    u1 = norm.cdf(z1)
    u2 = norm.cdf(z2)
    for j in range(n):
        r_draws = np.searchsorted(cdf_r[j], u1[:, j], side="left")
        a_draws = np.searchsorted(cdf_a[j], u2[:, j], side="left")
        ra = np.minimum(r_draws + a_draws, PMF_BINS - 1)
        out[j] = np.bincount(ra, minlength=PMF_BINS) / float(n_draws)
    return out


def direct_pmf(df: pd.DataFrame, params: Dict[str, Any]) -> np.ndarray:
    """Direct RA arm: NB on RA with the shared minutes distribution."""
    m_pmf = minutes_pmf(df)
    rate = (np.maximum(df["reb36_mu"].to_numpy(dtype=float), 0.0)
            + np.maximum(df["ast36_mu"].to_numpy(dtype=float), 0.0))
    c, r = float(params["ra_direct"]["calib"]), float(params["ra_direct"]["r"])
    lam = c * rate[:, None] * (MINUTES_GRID.astype(float) / 36.0)[None, :]
    pmf = _nb_pmf(lam, r)
    return np.einsum("bk,bkj->bj", m_pmf, pmf)


def naive_pmf(df: pd.DataFrame) -> np.ndarray:
    from scipy.stats import poisson
    lam = np.maximum(
        (df["reb36_mu"].to_numpy(dtype=float) + df["ast36_mu"].to_numpy(dtype=float))
        * np.maximum(df["exp_minutes"].to_numpy(dtype=float), 0.0) / 36.0, 0.0)
    k = np.arange(PMF_BINS - 1)[None, :]
    probs = poisson.pmf(k, lam[:, None])
    tail = np.maximum(0.0, 1.0 - probs.sum(axis=1, keepdims=True))
    return np.hstack([probs, tail])


def fit_rho_copula(df: pd.DataFrame) -> float:
    """Log-residual Reb-Ast correlation on a training fold (copula rho)."""
    import dependence_check
    work = dependence_check.compute_log_residuals(df)
    zr = work["z_reb"].to_numpy(dtype=float)
    za = work["z_ast"].to_numpy(dtype=float)
    ok = np.isfinite(zr) & np.isfinite(za)
    if ok.sum() < 10:
        return RHO_PRIOR_REFERENCE
    rho = float(np.corrcoef(zr[ok], za[ok])[0, 1])
    return float(np.clip(rho, 0.0, 0.6))


def pmf_moments(pmf_r: np.ndarray, pmf_a: np.ndarray, pmf_ra: np.ndarray) -> Dict[str, float]:
    """Model-implied dependence from pmfs: mean per-row corr and the
    variance ratio Var(RA) / (Var(R) + Var(A))."""
    k = np.arange(PMF_BINS, dtype=float)
    mr = pmf_r @ k
    ma = pmf_a @ k
    vr = pmf_r @ (k ** 2) - mr ** 2
    va = pmf_a @ (k ** 2) - ma ** 2
    vra = pmf_ra @ (k ** 2) - (pmf_ra @ k) ** 2
    cov = 0.5 * (vra - vr - va)
    denom = np.sqrt(np.maximum(vr * va, 1e-12))
    corr = np.clip(np.where(denom > 1e-9, cov / denom, 0.0), -1.0, 1.0)
    vratio = vra / np.maximum(vr + va, 1e-12)
    # Rows with a near-degenerate marginal (a zero rate makes one count
    # almost surely 0) carry no dependence information; the filtered
    # mean uses rows where both marginal variances exceed 0.25.
    ok = (vr > 0.25) & (va > 0.25)
    return {"implied_corr_mean": float(np.mean(corr[ok])) if ok.any() else float("nan"),
            "implied_corr_median": float(np.median(corr[ok])) if ok.any() else float("nan"),
            "implied_corr_n_rows_used": int(ok.sum()),
            "implied_variance_ratio_mean": float(np.mean(vratio[ok])) if ok.any() else float("nan"),
            "implied_variance_ratio_median": float(np.median(vratio[ok])) if ok.any() else float("nan")}
