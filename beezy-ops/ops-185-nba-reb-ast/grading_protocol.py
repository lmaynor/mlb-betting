"""Shared grading protocol for the thick-model program (MOD-42..47 Neon fix
program, ITEM 4, owner-directed Dec 11, 2026).

Implements the four batch-level protocol changes from the MOD-42..47 Neon
ruling and the NotebookLM ruling's batch-level methodological risks:

(a) Blend weights are fit strictly on prior out-of-fold / dev data and frozen
    before holdout scoring. A weight whose fit rows intersect the graded rows
    (or whose provenance is not dev/OOF) is flagged and refused.
(b) Paired log-loss gains and blend weights carry game-date-clustered
    intervals (cluster bootstrap over game-date clusters). A shard is a
    CLAIM only at n >= 100 rows AND >= 40 distinct games with its clustered
    interval entirely above zero; anything else is a LEAD.
(c) Holm step-down correction across confirmatory shard survivors within a
    grade. Exploratory shards are leads only, never claims.
(d) A hard dev-OOF calibration gate runs BEFORE any holdout unseal:
    calibration slope within [0.85, 1.15], ECE <= 0.02 (10 equal-width bins),
    and CDF unit tests green. If the gate fails, the holdout stays sealed and
    the caller records the dev numbers instead of a holdout grade.

ECE threshold rationale: 0.02 is the batch's own standing bar. MOD-44's
preregistration already set lined ECE <= 0.020; MOD-43's hygiene bar was
ECE < 0.022; the MOD-46 incumbents ran ECE 0.012-0.021 on the same rows the
thick model scored 0.0807 on. A gate looser than 0.02 would have waved
through every calibration failure this batch produced except MOD-46's.

This module is the canonical copy. Byte-identical vendored copies live in
each model package (see VENDORED-INTO in the dispatch-state protocol
section); packages import it as `grading_protocol`.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

PROTOCOL_VERSION = "grading-protocol-1.0 (2026-12-11)"

# --- Gate thresholds (standing; change only by owner ruling) ---
SLOPE_LO = 0.85
SLOPE_HI = 1.15
ECE_MAX = 0.02
ECE_BINS = 10
SHARD_MIN_N = 100
SHARD_MIN_GAMES = 40
ALPHA = 0.05


class BlendLeakError(RuntimeError):
    """A blend weight was fit on (or cannot be proven disjoint from) graded rows."""


class HoldoutSealedError(RuntimeError):
    """The dev-OOF calibration gate failed; the holdout must not be unsealed."""


# --------------------------------------------------------------------------
# Basic calibration metrics (self-contained; logistic slope by Newton steps)
# --------------------------------------------------------------------------

def _logit(p: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def logloss(p: np.ndarray, y: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def ece(p: np.ndarray, y: np.ndarray, bins: int = ECE_BINS) -> float:
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(p) == 0:
        return float("nan")
    edges = np.linspace(0.0, 1.0, bins + 1)
    total = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= edges[i + 1])
        if m.any():
            total += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(total)


def calibration_slope(p: np.ndarray, y: np.ndarray) -> float:
    """Logistic regression slope of y on logit(p) (intercept + slope, Newton)."""
    x = _logit(p)
    y = np.asarray(y, dtype=float)
    if len(np.unique(x)) < 2:
        return float("nan")
    beta = np.zeros(2)
    X = np.column_stack([np.ones_like(x), x])
    for _ in range(50):
        eta = X @ beta
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = mu * (1.0 - mu)
        if W.sum() <= 0:
            break
        grad = X.T @ (y - mu)
        hess = (X * W[:, None]).T @ X
        try:
            step = np.linalg.solve(hess, grad)
        except np.linalg.LinAlgError:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(beta[1])


# --------------------------------------------------------------------------
# (d) CDF unit tests: a count model's pmf rows must form valid CDFs
# --------------------------------------------------------------------------

def check_pmf_cdfs(pmf: np.ndarray, tol: float = 1e-6) -> Tuple[bool, List[str]]:
    """Unit checks on a 2D array of per-row probability mass functions.

    Green requires: finite, non-negative entries; each row sums to 1; each
    row's cumulative sum is non-decreasing and ends at 1.
    """
    failures: List[str] = []
    a = np.asarray(pmf, dtype=float)
    if a.ndim != 2 or a.shape[0] == 0:
        return False, ["pmf must be a non-empty 2D array"]
    if not np.all(np.isfinite(a)):
        failures.append("pmf contains non-finite values")
    if (a < -tol).any():
        failures.append("pmf contains negative masses")
    row_sums = a.sum(axis=1)
    if not np.allclose(row_sums, 1.0, atol=1e-4):
        failures.append("pmf rows do not sum to 1")
    cdf = np.cumsum(a, axis=1)
    if (np.diff(cdf, axis=1) < -tol).any():
        failures.append("CDF is not non-decreasing")
    if not np.allclose(cdf[:, -1], 1.0, atol=1e-4):
        failures.append("CDF does not end at 1")
    return (len(failures) == 0), failures


# --------------------------------------------------------------------------
# (a) Blend weights: dev/OOF fit, frozen, provenance-checked
# --------------------------------------------------------------------------

def _row_key_digest(keys: Iterable) -> str:
    h = hashlib.sha256()
    for k in sorted(str(x) for x in keys):
        h.update(k.encode())
        h.update(b"\n")
    return h.hexdigest()


@dataclass
class BlendWeightRecord:
    """Provenance for a frozen blend weight.

    fit_source must be 'dev_oof' (prior walk-forward folds / dev split).
    fit_row_keys are stable row identifiers (e.g. 'date|game_id|player_id')
    for exactly the rows the weight was fit on.
    """

    weight: float
    fit_source: str
    fit_row_keys: Tuple[str, ...]
    frozen: bool = True

    @property
    def fit_digest(self) -> str:
        return _row_key_digest(self.fit_row_keys)


def fit_blend_weight_dev(p_model, p_mkt, y, fit_row_keys,
                         grid: Optional[np.ndarray] = None) -> BlendWeightRecord:
    """Grid-search the blend weight on DEV/OOF rows only and freeze it."""
    if grid is None:
        grid = np.round(np.arange(0.0, 1.0001, 0.02), 4)
    pm = np.asarray(p_model, dtype=float)
    pk = np.asarray(p_mkt, dtype=float)
    yy = np.asarray(y, dtype=float)
    losses = [logloss(w * pm + (1.0 - w) * pk, yy).mean() for w in grid]
    w_star = float(grid[int(np.argmin(losses))])
    return BlendWeightRecord(weight=w_star, fit_source="dev_oof",
                             fit_row_keys=tuple(str(k) for k in fit_row_keys),
                             frozen=True)


def check_blend_provenance(record: BlendWeightRecord,
                           graded_row_keys: Iterable) -> None:
    """Refuse (raise BlendLeakError) if the weight was fit on graded rows.

    Flags: non-dev/OOF fit source, an unfrozen weight, or any overlap
    between the fit rows and the rows being graded.
    """
    if record.fit_source != "dev_oof":
        raise BlendLeakError(
            f"blend weight fit_source={record.fit_source!r}, must be 'dev_oof'")
    if not record.frozen:
        raise BlendLeakError("blend weight is not frozen before holdout scoring")
    overlap = set(record.fit_row_keys) & {str(k) for k in graded_row_keys}
    if overlap:
        raise BlendLeakError(
            f"blend weight was fit on {len(overlap)} graded row(s); "
            "weights must be fit on prior OOF/dev rows only")


# --------------------------------------------------------------------------
# (b) Game-date-clustered intervals + shard claim floor
# --------------------------------------------------------------------------

def clustered_paired_interval(diff, clusters, reps: int = 1000, seed: int = 42,
                              alpha: float = ALPHA) -> Dict[str, float]:
    """Cluster bootstrap (resampling whole game-date clusters) for mean(diff).

    Returns the mean, percentile interval, cluster-robust SE (clustered mean,
    Student-t style), and a two-sided bootstrap p-value for mean == 0.
    """
    d = np.asarray(diff, dtype=float)
    c = np.asarray(clusters)
    uniq = np.unique(c)
    by = {g: d[c == g] for g in uniq}
    rng = np.random.default_rng(seed)
    boot = np.empty(reps)
    for r in range(reps):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        boot[r] = np.concatenate([by[g] for g in pick]).mean()
    lo, hi = np.percentile(boot, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    # Clustered SE of the mean (sums per cluster, G-1 dof scaling).
    sums = np.array([by[g].sum() for g in uniq])
    counts = np.array([len(by[g]) for g in uniq], dtype=float)
    n = counts.sum()
    g_bar = sums / counts
    resid = sums - counts * d.mean()
    var_mean = (len(uniq) / (len(uniq) - 1.0)) * float((resid ** 2).sum()) / (n ** 2) \
        if len(uniq) > 1 else float("nan")
    p_two = float(2 * min((boot <= 0).mean(), (boot >= 0).mean()))
    return {"mean": float(d.mean()), "lo": float(lo), "hi": float(hi),
            "se_clustered": float(math.sqrt(var_mean)) if var_mean == var_mean else float("nan"),
            "p_value": min(1.0, p_two), "n": int(n), "n_clusters": int(len(uniq))}


def shard_verdict(n_rows: int, n_games: int, interval_lo: float,
                  confirmatory: bool) -> str:
    """'claim' only for a confirmatory shard clearing BOTH floors with its
    clustered interval entirely above zero; otherwise 'lead'."""
    if (confirmatory and n_rows >= SHARD_MIN_N and n_games >= SHARD_MIN_GAMES
            and interval_lo is not None and interval_lo > 0.0):
        return "claim"
    return "lead"


# --------------------------------------------------------------------------
# (c) Holm step-down across confirmatory shard survivors
# --------------------------------------------------------------------------

def holm_stepdown(p_values: Sequence[float], alpha: float = ALPHA) -> List[bool]:
    """Holm step-down: returns rejection flags in the ORIGINAL order."""
    m = len(p_values)
    order = np.argsort(np.asarray(p_values, dtype=float))
    rejected = [False] * m
    stopped = False
    for rank, idx in enumerate(order):
        if not stopped and p_values[idx] <= alpha / (m - rank):
            rejected[idx] = True
        else:
            stopped = True
    return rejected


def apply_shard_discipline(shards: List[Dict]) -> List[Dict]:
    """Full (b)+(c) discipline for one grade's shard table.

    Each shard dict needs: name, n, n_games, interval (from
    clustered_paired_interval), confirmatory (bool). Survivors of the
    n/games/interval screen that are confirmatory get Holm-adjusted claim
    status across the grade's confirmatory family; exploratory shards are
    leads only. Mutates and returns the list with 'verdict' and
    'holm_rejected' set.
    """
    for s in shards:
        s["verdict"] = shard_verdict(s["n"], s["n_games"], s["interval"]["lo"],
                                     bool(s.get("confirmatory", False)))
        s["holm_rejected"] = False
    fam = [s for s in shards if s["verdict"] == "claim"]
    if fam:
        flags = holm_stepdown([s["interval"]["p_value"] for s in fam])
        for s, ok in zip(fam, flags):
            s["holm_rejected"] = bool(ok)
            if not ok:
                s["verdict"] = "lead"
    return shards


# --------------------------------------------------------------------------
# (d) Dev-OOF calibration gate — must pass BEFORE holdout unseal
# --------------------------------------------------------------------------

@dataclass
class GateResult:
    passed: bool
    slope: float
    ece: float
    cdf_ok: Optional[bool]
    reasons: List[str] = field(default_factory=list)
    n_dev: int = 0

    def as_dict(self) -> Dict:
        return {"protocol": PROTOCOL_VERSION, "gate_passed": self.passed,
                "dev_slope": self.slope, "dev_ece": self.ece,
                "cdf_ok": self.cdf_ok, "n_dev": self.n_dev,
                "thresholds": {"slope": [SLOPE_LO, SLOPE_HI], "ece_max": ECE_MAX},
                "reasons": list(self.reasons)}


def dev_calibration_gate(dev_p, dev_y, dev_pmf: Optional[np.ndarray] = None) -> GateResult:
    """Evaluate the hard gate on DEV / OOF predictions only."""
    p = np.asarray(dev_p, dtype=float)
    y = np.asarray(dev_y, dtype=float)
    s = calibration_slope(p, y)
    e = ece(p, y)
    reasons: List[str] = []
    if not (SLOPE_LO <= s <= SLOPE_HI):
        reasons.append(f"dev calibration slope {s:.3f} outside [{SLOPE_LO}, {SLOPE_HI}]")
    if not (e <= ECE_MAX):
        reasons.append(f"dev ECE {e:.4f} above {ECE_MAX}")
    cdf_ok: Optional[bool] = None
    if dev_pmf is not None:
        cdf_ok, cdf_failures = check_pmf_cdfs(dev_pmf)
        if not cdf_ok:
            reasons.append("CDF unit tests failed: " + "; ".join(cdf_failures))
    return GateResult(passed=len(reasons) == 0, slope=float(s), ece=float(e),
                      cdf_ok=cdf_ok, reasons=reasons, n_dev=int(len(p)))


def unseal_holdout(gate: GateResult) -> str:
    """Return an unseal token, or raise HoldoutSealedError with the dev numbers.

    On failure the caller must record gate.as_dict() in the grade report in
    place of any holdout numbers.
    """
    if not gate.passed:
        raise HoldoutSealedError(
            "dev-OOF calibration gate FAILED; holdout stays sealed. "
            f"dev slope={gate.slope:.3f}, dev ECE={gate.ece:.4f}, "
            f"cdf_ok={gate.cdf_ok}; reasons: " + "; ".join(gate.reasons))
    return f"unsealed:{gate.fit_digest if hasattr(gate, 'fit_digest') else ''}" \
        f"slope={gate.slope:.3f}:ece={gate.ece:.4f}:n={gate.n_dev}"
