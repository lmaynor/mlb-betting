"""ev.ladder_extrapolation -- ladder-fitted rung derivation for alternate strikes.

Replaces the fixed league-typical Normal sd anchor used in ``ev.kalshi_game_legs``
(18.0 totals / 12.0 margin) with a distribution fitted directly to the market's
own quoted ladder at derivation time. Fixed-sd extrapolation measured on Dec 31
failed totals past 0.5 sd (errors to -32c); see ALT-EXTRAPOLATION-GRADE-2027-01-01.md.

Approximation class: ladder-fitted rung derivation (weighted probit linear /
quadratic fit on consensus ladder rungs, ``p = P(X > x)``).

Pure stdlib module; no logging, no I/O, not wired into any runner.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
import statistics

_ND = statistics.NormalDist()
_P_FIT_LO = 0.001
_P_FIT_HI = 0.999
_P_CLAMP_LO = 1e-6
_P_CLAMP_HI = 1.0 - 1e-6
_SINGULAR_REL_TOL = 1e-12


class Refusal(str, Enum):
    TOO_FEW_RUNGS = "too_few_rungs"
    LADDER_STALE = "ladder_stale"
    ANCHOR_MOVED = "anchor_moved"
    FIT_RESIDUAL_HIGH = "fit_residual_high"
    NON_MONOTONE = "non_monotone"
    SIGMA_IMPLAUSIBLE = "sigma_implausible"
    FIT_FAILED = "fit_failed"
    BEYOND_RANGE = "beyond_range"


@dataclass(frozen=True)
class Rung:
    strike: float
    p: float
    age_s: float


@dataclass(frozen=True)
class LadderConfig:
    max_rung_age_s: float = 1800.0
    min_rungs_normal: int = 4
    min_rungs_skew: int = 6
    anchor_fair_lo: float = 0.35
    anchor_fair_hi: float = 0.65
    max_probit_rmse: float = 0.10
    skew_sse_gain: float = 0.20
    skew_t_min: float = 2.0
    robust_drop_z: float = 2.5
    recency_tau_s: float | None = 900.0
    sigma_lo: float = 3.0
    sigma_hi: float = 45.0
    # Refuse when x_alt lies outside the ladder's strike span by more than
    # this many fitted sigmas (local sigma at the nearer span edge for the
    # skew form). Calibrated in ALT-EXTRAPOLATION-GRADE-2027-01-01.md: the
    # residual gate does the measured protective work; this cap bounds the
    # range the grade actually proves.
    max_extrapolation_sd: float = 1.0
    # Refuse when |x_alt - x_main| exceeds this many fitted sigmas (local
    # sigma at x_main for the skew form). The caller sets the graded range
    # per market type (grade: 1.5 totals, 1.0 spreads).
    max_dist_sd: float = 1.5


@dataclass(frozen=True)
class LadderResult:
    p_fair: float
    form: str
    mu: float | None
    sigma: float | None
    n_rungs: int
    n_dropped: int
    probit_rmse: float
    probit_rmse_pre: float
    max_rung_age_used_s: float


@dataclass(frozen=True)
class LadderOutcome:
    result: LadderResult | None
    refusal: Refusal | None


@dataclass(frozen=True)
class _WlsFit:
    coeffs: tuple[float, ...]
    x0: float
    scale: float
    cov: tuple[tuple[float, ...], ...]
    sse: float
    rmse: float
    residuals: tuple[float, ...]


@dataclass(frozen=True)
class _RobustFit:
    fit: _WlsFit
    rungs: list[Rung]
    zs: list[float]
    ws: list[float]
    n_dropped: int
    rmse_pre: float


def _solve_linear_system(a: list[list[float]], b: list[float]) -> list[float] | None:
    """Solve A x = b via Gaussian elimination with partial pivoting."""
    n = len(b)
    aug = [list(a[i]) + [b[i]] for i in range(n)]
    max_entry = max((abs(v) for row in a for v in row), default=0.0)
    if max_entry == 0.0 or not math.isfinite(max_entry):
        return None
    tol = max_entry * _SINGULAR_REL_TOL

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        pivot_val = aug[pivot_row][col]
        if abs(pivot_val) <= tol or not math.isfinite(pivot_val):
            return None
        if pivot_row != col:
            aug[col], aug[pivot_row] = aug[pivot_row], aug[col]
        for row in range(col + 1, n):
            factor = aug[row][col] / aug[col][col]
            if factor == 0.0:
                continue
            for j in range(col, n + 1):
                aug[row][j] -= factor * aug[col][j]

    sol = [0.0] * n
    for i in range(n - 1, -1, -1):
        diag = aug[i][i]
        if abs(diag) <= tol or not math.isfinite(diag):
            return None
        total = aug[i][n]
        for j in range(i + 1, n):
            total -= aug[i][j] * sol[j]
        val = total / diag
        if not math.isfinite(val):
            return None
        sol[i] = val
    return sol


def _invert_matrix(a: list[list[float]]) -> list[list[float]] | None:
    """Invert a small square matrix by solving against standard basis vectors."""
    n = len(a)
    cols: list[list[float]] = []
    for k in range(n):
        e = [1.0 if i == k else 0.0 for i in range(n)]
        col = _solve_linear_system(a, e)
        if col is None:
            return None
        cols.append(col)
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def _prepare_rungs(rungs: list[Rung], cfg: LadderConfig) -> tuple[list[Rung], int]:
    """Filter un-fittable prices, clamp negative ages, deduplicate by strike, drop stale."""
    best_by_strike: dict[float, Rung] = {}
    for r in rungs:
        if not (math.isfinite(r.strike) and math.isfinite(r.p) and math.isfinite(r.age_s)):
            continue
        if not (_P_FIT_LO < r.p < _P_FIT_HI):
            continue
        age = max(0.0, float(r.age_s))
        cand = Rung(strike=float(r.strike), p=float(r.p), age_s=age)
        prev = best_by_strike.get(cand.strike)
        if prev is None or cand.age_s < prev.age_s:
            best_by_strike[cand.strike] = cand

    deduped = sorted(best_by_strike.values(), key=lambda r: r.strike)
    fresh = [r for r in deduped if r.age_s <= cfg.max_rung_age_s]
    n_age_dropped = len(deduped) - len(fresh)
    return fresh, n_age_dropped


def _rung_probit_and_weight(rung: Rung, recency_tau_s: float | None) -> tuple[float, float]:
    """Compute z = Phi^-1(1 - p) and probit WLS weight with optional recency decay."""
    z = _ND.inv_cdf(1.0 - rung.p)
    phi = _ND.pdf(z)
    w = (phi * phi) / (rung.p * (1.0 - rung.p))
    if recency_tau_s is not None and recency_tau_s > 0.0:
        w *= math.exp(-rung.age_s / recency_tau_s)
    return z, w


def _fit_wls(
    rungs: list[Rung],
    zs: list[float],
    ws: list[float],
    degree: int,
) -> _WlsFit | None:
    """Weighted least squares of z on centered/scaled polynomial basis [1, u, ..., u^degree]."""
    n = len(rungs)
    k = degree + 1
    if n < k:
        return None
    w_sum = sum(ws)
    if w_sum <= 0.0 or not math.isfinite(w_sum):
        return None

    w_max = max(ws)
    if w_max <= 0.0 or not math.isfinite(w_max):
        return None
    # Rescaling weights by a constant leaves coefficients, RMSE, t-stats, and SSE ratios invariant.
    w_scaled = [w / w_max for w in ws]

    xs = [r.strike for r in rungs]
    x0 = sum(xs) / n
    scale = max(abs(x - x0) for x in xs)
    if scale <= 0.0 or not math.isfinite(scale):
        return None

    xtwx = [[0.0] * k for _ in range(k)]
    xtwz = [0.0] * k
    rows_u: list[tuple[float, ...]] = []

    for i in range(n):
        u = (xs[i] - x0) / scale
        basis = tuple(u ** p for p in range(k))
        rows_u.append(basis)
        wi = w_scaled[i]
        zi = zs[i]
        for r in range(k):
            w_br = wi * basis[r]
            xtwz[r] += w_br * zi
            for c in range(r, k):
                xtwx[r][c] += w_br * basis[c]
    for r in range(k):
        for c in range(r):
            xtwx[r][c] = xtwx[c][r]

    coeffs_scaled = _solve_linear_system(xtwx, xtwz)
    inv_scaled = _invert_matrix(xtwx)
    if coeffs_scaled is None or inv_scaled is None:
        return None

    # Convert covariance back to the unscaled weight scale for diagnostics.
    inv_raw = [[v / w_max for v in row] for row in inv_scaled]

    residuals: list[float] = []
    sse = 0.0
    for i in range(n):
        pred = sum(coeffs_scaled[j] * rows_u[i][j] for j in range(k))
        res = zs[i] - pred
        residuals.append(res)
        sse += ws[i] * res * res

    rmse = math.sqrt(max(0.0, sse) / w_sum)
    if not (math.isfinite(sse) and math.isfinite(rmse)):
        return None

    return _WlsFit(
        coeffs=tuple(coeffs_scaled),
        x0=x0,
        scale=scale,
        cov=tuple(tuple(row) for row in inv_raw),
        sse=sse,
        rmse=rmse,
        residuals=tuple(residuals),
    )


def _fit_with_robust_pass(
    rungs: list[Rung],
    zs: list[float],
    ws: list[float],
    degree: int,
    min_rungs: int,
    robust_drop_z: float,
) -> _RobustFit | None:
    """Fit once; drop at most one high-residual rung and refit if eligible."""
    fit0 = _fit_wls(rungs, zs, ws, degree)
    if fit0 is None:
        return None

    if len(rungs) >= min_rungs + 2 and fit0.rmse > 0.0:
        scores = [abs(r) / fit0.rmse for r in fit0.residuals]
        worst_idx = max(range(len(scores)), key=lambda i: scores[i])
        if scores[worst_idx] > robust_drop_z:
            rungs_sub = [r for i, r in enumerate(rungs) if i != worst_idx]
            zs_sub = [z for i, z in enumerate(zs) if i != worst_idx]
            ws_sub = [w for i, w in enumerate(ws) if i != worst_idx]
            fit1 = _fit_wls(rungs_sub, zs_sub, ws_sub, degree)
            if fit1 is not None:
                return _RobustFit(
                    fit=fit1,
                    rungs=rungs_sub,
                    zs=zs_sub,
                    ws=ws_sub,
                    n_dropped=1,
                    rmse_pre=fit0.rmse,
                )

    return _RobustFit(
        fit=fit0,
        rungs=rungs,
        zs=zs,
        ws=ws,
        n_dropped=0,
        rmse_pre=fit0.rmse,
    )


def _eval_z(fit: _WlsFit, x: float) -> float:
    u = (x - fit.x0) / fit.scale
    return sum(fit.coeffs[j] * (u ** j) for j in range(len(fit.coeffs)))


def _eval_dz_dx(fit: _WlsFit, x: float) -> float:
    u = (x - fit.x0) / fit.scale
    if len(fit.coeffs) == 2:
        return fit.coeffs[1] / fit.scale
    return (fit.coeffs[1] + 2.0 * fit.coeffs[2] * u) / fit.scale


def _p_from_z(z: float) -> float:
    # 1 - Phi(z) == Phi(-z), avoiding cancellation in the upper tail.
    p = _ND.cdf(-z)
    if p < _P_CLAMP_LO:
        return _P_CLAMP_LO
    if p > _P_CLAMP_HI:
        return _P_CLAMP_HI
    return p


def _fail(refusal: Refusal) -> LadderOutcome:
    return LadderOutcome(result=None, refusal=refusal)


def _extrapolation_sd(rungs: list[Rung], x_alt: float, sigma_at: float) -> float:
    """Distance of x_alt beyond the ladder's strike span, in fitted sigmas.
    Zero when x_alt lies inside the span."""
    lo = min(r.strike for r in rungs)
    hi = max(r.strike for r in rungs)
    if lo <= x_alt <= hi:
        return 0.0
    if sigma_at <= 0.0 or not math.isfinite(sigma_at):
        return math.inf
    return abs(x_alt - (lo if x_alt < lo else hi)) / sigma_at


def derive_from_ladder(
    rungs: list[Rung],
    x_alt: float,
    x_main: float,
    p_main: float | None,
    cfg: LadderConfig,
) -> LadderOutcome:
    """Derive fair probability P(X > x_alt) from quoted market ladder rungs."""
    fresh, n_age_dropped = _prepare_rungs(rungs, cfg)
    if len(fresh) < cfg.min_rungs_normal:
        return _fail(Refusal.LADDER_STALE if n_age_dropped > 0 else Refusal.TOO_FEW_RUNGS)

    if p_main is not None and not (cfg.anchor_fair_lo <= p_main <= cfg.anchor_fair_hi):
        return _fail(Refusal.ANCHOR_MOVED)

    zs: list[float] = []
    ws: list[float] = []
    for r in fresh:
        z, w = _rung_probit_and_weight(r, cfg.recency_tau_s)
        zs.append(z)
        ws.append(w)

    lin_rob = _fit_with_robust_pass(
        fresh, zs, ws, degree=1, min_rungs=cfg.min_rungs_normal, robust_drop_z=cfg.robust_drop_z
    )
    if lin_rob is None:
        return _fail(Refusal.FIT_FAILED)

    b_lin = lin_rob.fit.coeffs[1] / lin_rob.fit.scale
    if b_lin <= 0.0 or not math.isfinite(b_lin):
        return _fail(Refusal.FIT_FAILED)

    sigma = 1.0 / b_lin
    if not (cfg.sigma_lo <= sigma <= cfg.sigma_hi):
        return _fail(Refusal.SIGMA_IMPLAUSIBLE)

    a_lin = lin_rob.fit.coeffs[0] - b_lin * lin_rob.fit.x0
    mu = -a_lin / b_lin

    p_main_fit = _ND.cdf(-((x_main - mu) / sigma))
    if not (cfg.anchor_fair_lo <= p_main_fit <= cfg.anchor_fair_hi):
        return _fail(Refusal.ANCHOR_MOVED)

    # Attempt quadratic (skew) fit when eligible, even if linear RMSE exceeded max_probit_rmse.
    if len(fresh) >= cfg.min_rungs_skew:
        quad_rob = _fit_with_robust_pass(
            fresh, zs, ws, degree=2, min_rungs=cfg.min_rungs_skew, robust_drop_z=cfg.robust_drop_z
        )
        if quad_rob is not None and len(quad_rob.rungs) > 3:
            if quad_rob.n_dropped == 0 and lin_rob.n_dropped == 0:
                lin_sse_cmp: float | None = lin_rob.fit.sse
            else:
                lin_on_quad = _fit_wls(quad_rob.rungs, quad_rob.zs, quad_rob.ws, degree=1)
                lin_sse_cmp = lin_on_quad.sse if lin_on_quad is not None else None

            if lin_sse_cmp is not None and lin_sse_cmp > 0.0:
                sse_gain = (lin_sse_cmp - quad_rob.fit.sse) / lin_sse_cmp
                dof = len(quad_rob.rungs) - 3
                var_r = max(0.0, quad_rob.fit.sse) / dof
                var_gamma = var_r * quad_rob.fit.cov[2][2]
                gamma = quad_rob.fit.coeffs[2]
                if var_gamma > 0.0:
                    t_c = abs(gamma) / math.sqrt(var_gamma)
                elif abs(gamma) > 0.0:
                    t_c = math.inf
                else:
                    t_c = 0.0

                x_min = quad_rob.rungs[0].strike
                x_max = quad_rob.rungs[-1].strike
                span_monotone = (
                    _eval_dz_dx(quad_rob.fit, x_min) > 0.0
                    and _eval_dz_dx(quad_rob.fit, x_max) > 0.0
                )

                if sse_gain >= cfg.skew_sse_gain and t_c >= cfg.skew_t_min and span_monotone:
                    if _eval_dz_dx(quad_rob.fit, x_alt) <= 0.0:
                        return _fail(Refusal.NON_MONOTONE)
                    if quad_rob.fit.rmse > cfg.max_probit_rmse:
                        return _fail(Refusal.FIT_RESIDUAL_HIGH)
                    dz_main = _eval_dz_dx(quad_rob.fit, x_main)
                    if dz_main <= 0.0 or abs(x_alt - x_main) * dz_main > cfg.max_dist_sd:
                        return _fail(Refusal.BEYOND_RANGE)
                    qlo = min(r.strike for r in quad_rob.rungs)
                    qhi = max(r.strike for r in quad_rob.rungs)
                    if not (qlo <= x_alt <= qhi):
                        edge = qlo if x_alt < qlo else qhi
                        dz_edge = _eval_dz_dx(quad_rob.fit, edge)
                        sig_edge = 1.0 / dz_edge if dz_edge > 0.0 else math.inf
                        if _extrapolation_sd(quad_rob.rungs, x_alt, sig_edge) > cfg.max_extrapolation_sd:
                            return _fail(Refusal.BEYOND_RANGE)
                    p_fair = _p_from_z(_eval_z(quad_rob.fit, x_alt))
                    return LadderOutcome(
                        result=LadderResult(
                            p_fair=p_fair,
                            form="skew",
                            mu=None,
                            sigma=None,
                            n_rungs=len(quad_rob.rungs),
                            n_dropped=quad_rob.n_dropped,
                            probit_rmse=quad_rob.fit.rmse,
                            probit_rmse_pre=quad_rob.rmse_pre,
                            max_rung_age_used_s=max(r.age_s for r in quad_rob.rungs),
                        ),
                        refusal=None,
                    )

    if lin_rob.fit.rmse > cfg.max_probit_rmse:
        return _fail(Refusal.FIT_RESIDUAL_HIGH)

    if abs(x_alt - x_main) / sigma > cfg.max_dist_sd:
        return _fail(Refusal.BEYOND_RANGE)

    if _extrapolation_sd(lin_rob.rungs, x_alt, sigma) > cfg.max_extrapolation_sd:
        return _fail(Refusal.BEYOND_RANGE)

    p_fair = _p_from_z((x_alt - mu) / sigma)
    return LadderOutcome(
        result=LadderResult(
            p_fair=p_fair,
            form="normal",
            mu=mu,
            sigma=sigma,
            n_rungs=len(lin_rob.rungs),
            n_dropped=lin_rob.n_dropped,
            probit_rmse=lin_rob.fit.rmse,
            probit_rmse_pre=lin_rob.rmse_pre,
            max_rung_age_used_s=max(r.age_s for r in lin_rob.rungs),
        ),
        refusal=None,
    )
