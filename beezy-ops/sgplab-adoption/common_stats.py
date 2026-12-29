"""Shared statistical helpers for beezy-ops/sgplab-adoption audits.

Dependency-light (Python stdlib only) and deterministic given an explicit seed.
Provides:
  - percentile(values, q)
  - clustered_bootstrap_ci(values, clusters, ...)
  - holm_bonferroni(p_values, alpha=0.05)
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Callable, Mapping, Sequence


def _finite_floats(values: Sequence[float | int | None]) -> list[float]:
    """Filter out None, NaN, and infinite values, returning finite floats."""
    out: list[float] = []
    for v in values:
        if v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(fv):
            out.append(fv)
    return out


def percentile(values: Sequence[float | int | None], q: float) -> float | None:
    """Linear-interpolation percentile matching NumPy's default ``method='linear'``.

    Parameters
    ----------
    values:
        Sequence of numeric values (None/NaN/inf values are ignored).
    q:
        Percentile in ``[0, 100]``.

    Returns
    -------
    float | None
        The interpolated percentile, or ``None`` if no finite values remain.
    """
    if not (0.0 <= q <= 100.0):
        raise ValueError(f"q must be in [0, 100], got {q!r}")
    xs = sorted(_finite_floats(values))
    n = len(xs)
    if n == 0:
        return None
    if n == 1:
        return xs[0]
    pos = (n - 1) * (q / 100.0)
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return xs[lo] + frac * (xs[hi] - xs[lo])


def mean(values: Sequence[float | int | None]) -> float | None:
    """Arithmetic mean of finite values, or ``None`` when empty."""
    xs = _finite_floats(values)
    if not xs:
        return None
    return sum(xs) / len(xs)


def clustered_bootstrap_ci(
    values: Sequence[float | int | None],
    clusters: Sequence[object],
    *,
    stat_fn: Callable[[list[float]], float] | None = None,
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 20261229,
) -> dict:
    """Nonparametric cluster-bootstrap two-sided ``(1 - alpha)`` confidence interval.

    Observations with non-finite/None values are dropped together with their cluster
    labels. Clusters are sorted canonically before resampling so results are
    deterministic regardless of input ordering (given the same ``seed``).

    Parameters
    ----------
    values:
        Observation values.
    clusters:
        Cluster key per observation (e.g. slate date or game_id). Must have the
        same length as ``values``.
    stat_fn:
        Statistic over a list of resampled floats. Defaults to arithmetic mean.
    n_boot:
        Number of bootstrap replicates (must be >= 1).
    alpha:
        Two-sided significance level in ``(0, 1)``. Default ``0.05`` (95% CI).
    seed:
        PRNG seed for reproducibility.

    Returns
    -------
    dict
        JSON-serializable summary with ``point``, ``ci_low``, ``ci_high``,
        ``n_obs``, ``n_clusters``, ``n_boot``, ``alpha``, ``seed``, and ``method``.
    """
    if len(values) != len(clusters):
        raise ValueError(
            f"values and clusters must have equal length ({len(values)} != {len(clusters)})"
        )
    if n_boot < 1:
        raise ValueError(f"n_boot must be >= 1, got {n_boot!r}")
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be in (0, 1), got {alpha!r}")

    fn = stat_fn if stat_fn is not None else (lambda xs: sum(xs) / len(xs))
    by_cluster: dict[str, list[float]] = defaultdict(list)
    all_vals: list[float] = []

    for v, c in zip(values, clusters):
        if v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(fv):
            continue
        ck = str(c) if c is not None else "__unknown__"
        by_cluster[ck].append(fv)
        all_vals.append(fv)

    n_obs = len(all_vals)
    cluster_keys = sorted(by_cluster.keys())
    n_clusters = len(cluster_keys)
    base = {
        "n_obs": n_obs,
        "n_clusters": n_clusters,
        "n_boot": n_boot,
        "alpha": alpha,
        "seed": seed,
        "method": "cluster_bootstrap_percentile",
    }
    if n_obs == 0:
        return {**base, "point": None, "ci_low": None, "ci_high": None}

    point = float(fn(all_vals))
    if n_clusters == 1:
        return {**base, "point": point, "ci_low": point, "ci_high": point}

    rng = random.Random(seed)
    groups = [by_cluster[k] for k in cluster_keys]
    boots: list[float] = []
    for _ in range(n_boot):
        sample: list[float] = []
        for idx in rng.choices(range(n_clusters), k=n_clusters):
            sample.extend(groups[idx])
        boots.append(float(fn(sample)))

    lo_q = 100.0 * (alpha / 2.0)
    hi_q = 100.0 * (1.0 - alpha / 2.0)
    return {
        **base,
        "point": point,
        "ci_low": percentile(boots, lo_q),
        "ci_high": percentile(boots, hi_q),
    }


def holm_bonferroni(
    p_values: Sequence[float | None] | Mapping[str, float | None],
    alpha: float = 0.05,
) -> list[dict] | dict[str, dict]:
    """Holm-Bonferroni step-down multiple-testing correction.

    Accepts either a sequence of p-values or a mapping ``{label: p_value}``.
    Returns entries in the same shape containing ``p_raw``, ``p_adj``,
    ``reject``, and ``rank`` (1-indexed among valid tests). Entries with
    ``None``/NaN p-values are preserved with ``p_adj=None`` and ``reject=False``.
    """
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be in (0, 1), got {alpha!r}")

    is_mapping = isinstance(p_values, Mapping)
    if is_mapping:
        items = list(p_values.items())
    else:
        items = [(i, p) for i, p in enumerate(p_values)]

    valid: list[tuple[int, float]] = []
    raw_list: list[float | None] = []
    for idx, (_key, p) in enumerate(items):
        if p is None:
            raw_list.append(None)
            continue
        fp = float(p)
        if not math.isfinite(fp):
            raw_list.append(None)
            continue
        if not (0.0 <= fp <= 1.0):
            raise ValueError(f"p-value must be in [0, 1], got {p!r}")
        raw_list.append(fp)
        valid.append((idx, fp))

    m = len(valid)
    # Deterministic tie-breaking by original index.
    valid.sort(key=lambda pair: (pair[1], pair[0]))

    results: list[dict] = [
        {"p_raw": p, "p_adj": None, "reject": False, "rank": None}
        for p in raw_list
    ]

    running_max = 0.0
    still_rejecting = True
    for rank0, (orig_idx, p_raw) in enumerate(valid):
        scale = m - rank0
        p_adj = min(1.0, max(running_max, p_raw * scale))
        running_max = p_adj
        threshold = alpha / scale
        if still_rejecting and p_raw <= threshold:
            reject = True
        else:
            still_rejecting = False
            reject = False
        results[orig_idx] = {
            "p_raw": p_raw,
            "p_adj": p_adj,
            "reject": reject,
            "rank": rank0 + 1,
        }

    if is_mapping:
        return {str(key): res for (key, _), res in zip(items, results)}
    return results
