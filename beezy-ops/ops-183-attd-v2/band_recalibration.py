"""Band-wise monotone recalibration for MOD-45 ATTD v2 (Lane C, Dec 11, 2026).

Replaces the single logit temperature of ITEM 5. The ITEM 5 finding was that
the miscalibration is NON-MONOTONE in logit space: the low probability band
overpredicts (2024 <10% band: mean pred 0.067 vs base rate 0.040) while the
25-45% band underpredicts (0.320 vs 0.419), so no single scale can fix both.

Method (fit on prior/dev OOF rows ONLY, frozen, provenance-checked exactly
like recalibration.RecalibrationRecord):
- Bands are the preregistered probability bands from the build report:
  [0, .10), [.10, .25), [.25, .45), [.45, 1].
- Per band, the target rate is the band's empirical rate shrunk toward the
  overall dev rate with a Beta-style prior of strength PRIOR_M=50.
- The recalibration map is the piecewise-linear interpolation through the
  band anchors (band mean prediction -> shrunk band rate), with the anchors
  passed through a weighted pool-adjacent-violators (isotonic) step so the
  map is monotone non-decreasing by construction. Endpoints are anchored at
  (0, 0) and (1, 1) only if they do not break monotonicity; in practice the
  outer anchors sit inside (0, 1) and np.interp clamps outside them, which is
  also monotone.
- An optional shrinkage strength s in [0, 1] interpolates every anchor
  between the identity (s=0) and the full band correction (s=1); it exists
  for the joint recalibration+blend fit (hillclimb step 4) and defaults to
  the full correction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, List, Tuple

import numpy as np

import grading_protocol as gp

EPS = 1e-6
BAND_EDGES = (0.0, 0.10, 0.25, 0.45, 1.0)
PRIOR_M = 50.0


def _pava(values: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Weighted isotonic (non-decreasing) fit via pool-adjacent-violators."""
    v = np.asarray(values, dtype=float).copy()
    w = np.asarray(weights, dtype=float).copy()
    n = len(v)
    blocks: List[Tuple[int, int]] = [(i, i) for i in range(n)]
    vals = list(v)
    wts = list(w)
    i = 0
    stack_v: List[float] = []
    stack_w: List[float] = []
    stack_n: List[int] = []
    for val, wt in zip(vals, wts):
        cv, cw, cn = val, wt, 1
        while stack_v and stack_v[-1] > cv:
            pv, pw, pn = stack_v.pop(), stack_w.pop(), stack_n.pop()
            cv = (cv * cw + pv * pw) / (cw + pw)
            cw += pw
            cn += pn
        stack_v.append(cv)
        stack_w.append(cw)
        stack_n.append(cn)
    out = np.empty(n)
    idx = 0
    for cv, cn in zip(stack_v, stack_n):
        out[idx:idx + cn] = cv
        idx += cn
    return out


@dataclass
class BandTable:
    edges: Tuple[float, ...]
    n: List[int]
    mean_pred: List[float]
    base_rate: List[float]
    shrunk_rate: List[float]
    anchor_pred: List[float]
    anchor_cal: List[float]

    def as_dict(self):
        return {
            "edges": list(self.edges),
            "n": self.n,
            "mean_pred": self.mean_pred,
            "base_rate": self.base_rate,
            "shrunk_rate_prior_m50": self.shrunk_rate,
            "anchor_pred": self.anchor_pred,
            "anchor_cal_isotonic": self.anchor_cal,
            "correction_at_anchor": [
                c - p for p, c in zip(self.anchor_pred, self.anchor_cal)
            ],
        }


@dataclass
class BandRecalibrationRecord:
    """Frozen band-wise recalibration with dev/OOF provenance."""

    table: BandTable
    strength: float = 1.0
    fit_row_keys: Tuple[str, ...] = ()
    fit_source: str = "dev_oof"
    frozen: bool = True

    def check_against(self, graded_row_keys: Iterable) -> None:
        rec = gp.BlendWeightRecord(weight=0.0, fit_source=self.fit_source,
                                   fit_row_keys=self.fit_row_keys, frozen=self.frozen)
        gp.check_blend_provenance(rec, graded_row_keys)

    def apply(self, p: np.ndarray) -> np.ndarray:
        p = np.asarray(p, dtype=float)
        anchors_p = np.asarray(self.table.anchor_pred, dtype=float)
        anchors_c = np.asarray(self.table.anchor_cal, dtype=float)
        if self.strength != 1.0:
            anchors_c = anchors_p + self.strength * (anchors_c - anchors_p)
            anchors_c = _pava(anchors_c, np.maximum(self.table.n, 1))
        out = np.interp(p, anchors_p, anchors_c)
        return np.clip(out, EPS, 1.0 - EPS)


def _band_index(p: np.ndarray) -> np.ndarray:
    edges = np.asarray(BAND_EDGES)
    idx = np.searchsorted(edges, p, side="right") - 1
    return np.clip(idx, 0, len(edges) - 2)


def fit_band_table(p_dev, y_dev) -> BandTable:
    p = np.asarray(p_dev, dtype=float)
    y = np.asarray(y_dev, dtype=float)
    if len(p) < 100 or len(np.unique(y)) < 2:
        raise ValueError("need >= 100 dev rows with both outcomes to fit band recalibration")
    overall = float(y.mean())
    idx = _band_index(p)
    n_b = len(BAND_EDGES) - 1
    ns, mps, brs, srs = [], [], [], []
    for b in range(n_b):
        m = idx == b
        n = int(m.sum())
        ns.append(n)
        if n == 0:
            lo, hi = BAND_EDGES[b], BAND_EDGES[b + 1]
            mps.append(0.5 * (lo + hi))
            brs.append(overall)
            srs.append(overall)
        else:
            mps.append(float(p[m].mean()))
            brs.append(float(y[m].mean()))
            srs.append(float((y[m].sum() + PRIOR_M * overall) / (n + PRIOR_M)))
    anchors_cal = _pava(np.asarray(srs), np.maximum(np.asarray(ns, dtype=float), 1.0))
    return BandTable(edges=BAND_EDGES, n=ns, mean_pred=mps, base_rate=brs,
                     shrunk_rate=srs, anchor_pred=mps, anchor_cal=[float(x) for x in anchors_cal])


def fit_band_recalibration_oof(p_dev, y_dev, dev_row_keys, graded_row_keys,
                               strength: float = 1.0) -> BandRecalibrationRecord:
    """Fit the band map on prior OOF rows ONLY and verify disjointness."""
    table = fit_band_table(p_dev, y_dev)
    record = BandRecalibrationRecord(table=table, strength=float(strength),
                                     fit_row_keys=tuple(str(k) for k in dev_row_keys))
    record.check_against(graded_row_keys)
    return record


# ---------------------------------------------------------------------------
# Two-parameter Platt (intercept + slope on logit) comparator, dev-fit only.
# ---------------------------------------------------------------------------

def fit_platt(p_dev, y_dev) -> Tuple[float, float]:
    """Newton fit of logit(y) ~ a + b * logit(p). Returns (a, b)."""
    p = np.clip(np.asarray(p_dev, dtype=float), EPS, 1.0 - EPS)
    y = np.asarray(y_dev, dtype=float)
    x = np.log(p / (1.0 - p))
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(100):
        eta = X @ beta
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = mu * (1.0 - mu)
        grad = X.T @ (y - mu)
        hess = (X * W[:, None]).T @ X
        try:
            step = np.linalg.solve(hess + 1e-9 * np.eye(2), grad)
        except np.linalg.LinAlgError:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(beta[0]), float(beta[1])


def apply_platt(p, a: float, b: float) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    z = a + b * np.log(p / (1.0 - p))
    return np.clip(1.0 / (1.0 + np.exp(-z)), EPS, 1.0 - EPS)
