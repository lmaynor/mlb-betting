"""B4 (fleet 2026-12-28): ECE function audit helpers. ASCII only. Offline.

Loads ECE functions straight out of git (no checkout of the other branch, no
import of the heavy host modules) by extracting the FunctionDef source with
ast and exec'ing it in a numpy-only namespace. Also holds two independent,
pure-python reference implementations of the locked v5 Section 6.4 definition:

  ECE = sum_{k=1..10} (n_k / n) * | mean(y in bin k) - mean(p in bin k) |
  with 10 equal-frequency bins on p (rank based).

The locked text does not say how to size bins when n % 10 != 0 or how to
treat tied p values; the references therefore come in named conventions so the
audit can show how much that choice matters.
"""
from __future__ import annotations

import ast
import math
import subprocess

import numpy as np

REPO = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()

FIX_REF = "origin/beezy-ops/mod48-ece-function-fix"
DOCS_REF = "origin/beezy-ops/reference-docs-2026-12-27"

# name -> (git ref, path, function name, argument order)
CANDIDATES = {
    "mod03e_FIXED(mod48 branch)": (FIX_REF, "beezy-ops/mod03e/code/step2_core_model.py", "ece", "py"),
    "mod03e_DOCS_BASE(pre-fix)": (DOCS_REF, "beezy-ops/mod03e/code/step2_core_model.py", "ece", "py"),
    "frame.ece(backtest-frame)": (DOCS_REF, "beezy-ops/backtest-frame/frame.py", "ece", "yp"),
    "res07-frame.ece": (DOCS_REF, "beezy-ops/res07-work/frame.py", "ece", "yp"),
    "engine-build.ece_equal_mass": (DOCS_REF, "beezy-ops/engine-build/code/common.py", "ece_equal_mass", "py"),
    "mod-ast-3pm-v2.ece_eqmass": (DOCS_REF, "beezy-ops/mod-ast-3pm-v2/build_refits.py", "ece_eqmass", "py"),
    "mod-reb-v2.ece": (DOCS_REF, "beezy-ops/mod-reb-v2/code/fit_grade.py", "ece", "yp"),
    "cbb-props-v3.ece": (DOCS_REF, "beezy-ops/cbb-props-model-v3/build_model.py", "ece", "py"),
    # not equal-frequency as written; kept as negative controls
    "bakeoff-score.ece(EQUAL-WIDTH)": (DOCS_REF, "beezy-ops/bakeoff-outputs/code/score.py", "ece", "py"),
    "goalie-diagnostic.ece(n<400->5bins)": (DOCS_REF, "beezy-ops/goalie-diagnostic/run_goalie_diagnostic.py", "ece", "py"),
    "mod-per-v1.ece(lo,hi]": (DOCS_REF, "beezy-ops/mod-per-v1/code/build.py", "ece", "py"),
}


def git_show(ref: str, path: str) -> str:
    return subprocess.check_output(["git", "-C", REPO, "show", f"{ref}:{path}"], text=True)


def resolve(ref: str) -> str:
    return subprocess.check_output(["git", "-C", REPO, "rev-parse", ref], text=True).strip()


def extract_function(src: str, name: str):
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            seg = ast.get_source_segment(src, node)
            ns = {"np": np, "numpy": np}
            exec(compile(seg, f"<{name}>", "exec"), ns)  # noqa: S102 (audit of our own repo code)
            return ns[name], seg
    raise KeyError(name)


def load_candidates():
    """Return {label: (callable(p, y), source_text, ref_sha)}."""
    out = {}
    for label, (ref, path, fn, order) in CANDIDATES.items():
        f, seg = extract_function(git_show(ref, path), fn)
        if order == "py":
            call = (lambda f_: (lambda p, y: float(f_(np.asarray(p, float), np.asarray(y, float)))))(f)
        else:
            call = (lambda f_: (lambda p, y: float(f_(np.asarray(y, float), np.asarray(p, float)))))(f)
        out[label] = (call, seg, resolve(ref))
    return out


# ----------------------------------------------------------------- references
def _sizes_arraysplit(n: int, bins: int):
    q, r = divmod(n, bins)
    return [q + 1] * r + [q] * (bins - r)  # first r bins get the extra row


def _sizes_floor(n: int, bins: int):
    edges = [(k * n) // bins for k in range(bins + 1)]
    return [edges[i + 1] - edges[i] for i in range(bins)]


def ref_ece_rank(p, y, bins: int = 10, sizes: str = "arraysplit", tiebreak: str = "stable"):
    """Pure python rank-based equal-frequency ECE (no numpy).

    sizes: 'arraysplit' (first n % bins bins get one extra row) or 'floor'
           (edges at floor(k * n / bins)).
    tiebreak: 'stable' = ties keep input order (python sort is stable);
              'y_asc' / 'y_desc' = ties ordered by outcome (best / worst case
              spread of tied rows across bins, for the tie sensitivity test).
    """
    n = len(p)
    if n == 0:
        return float("nan")
    idx = list(range(n))
    if tiebreak == "stable":
        idx.sort(key=lambda i: p[i])
    elif tiebreak == "y_asc":
        idx.sort(key=lambda i: (p[i], y[i]))
    elif tiebreak == "y_desc":
        idx.sort(key=lambda i: (p[i], -y[i]))
    else:
        raise ValueError(tiebreak)
    sz = _sizes_arraysplit(n, bins) if sizes == "arraysplit" else _sizes_floor(n, bins)
    total, pos = 0.0, 0
    for s in sz:
        if s > 0:
            chunk = idx[pos:pos + s]
            mp = math.fsum(p[i] for i in chunk) / s
            my = math.fsum(y[i] for i in chunk) / s
            total += (s / n) * abs(my - mp)
        pos += s
    return total


def ref_ece_quantile_digitize(p, y, bins: int = 10):
    """Pure python version of the quantile-edge convention (np.quantile edges,
    bin = number of interior edges <= p). Tied values never straddle a bin
    boundary, so bins can be unequal or empty."""
    n = len(p)
    if n == 0:
        return float("nan")
    sp = sorted(p)

    def quant(q):  # numpy 'linear' quantile
        pos = q * (n - 1)
        lo = int(math.floor(pos))
        hi = min(lo + 1, n - 1)
        return sp[lo] + (sp[hi] - sp[lo]) * (pos - lo)

    edges = [quant(k / bins) for k in range(1, bins)]
    groups = [[] for _ in range(bins)]
    for i in range(n):
        b = sum(1 for e in edges if p[i] >= e)  # == np.digitize(p, edges), right=False
        groups[b].append(i)
    total = 0.0
    for g in groups:
        if g:
            mp = math.fsum(p[i] for i in g) / len(g)
            my = math.fsum(y[i] for i in g) / len(g)
            total += (len(g) / n) * abs(my - mp)
    return total
