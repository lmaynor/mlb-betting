"""B4 audit runner. Offline, seeded, deterministic. Usage:
  /path/to/python run_audit.py > audit_output.txt
Needs numpy and a git checkout that has the origin/ refs named in ece_audit.py.
"""
from __future__ import annotations

import warnings

import numpy as np

import ece_audit as A

warnings.simplefilter("ignore")
C = A.load_candidates()
LOCK = [k for k in C if k.startswith(("mod03e_FIXED", "frame", "res07", "engine", "mod-ast", "mod-reb", "cbb"))]
RANK_FAMILY = ["mod03e_FIXED(mod48 branch)", "engine-build.ece_equal_mass", "mod-ast-3pm-v2.ece_eqmass"]
DIGI_FAMILY = ["frame.ece(backtest-frame)", "res07-frame.ece", "mod-reb-v2.ece", "cbb-props-v3.ece"]

print("REFS resolved:")
print("  fix branch :", A.resolve(A.FIX_REF))
print("  docs branch:", A.resolve(A.DOCS_REF))
print()


def worked():
    centers = [.05, .15, .25, .35, .45, .55, .65, .75, .85, .95]
    m = [0, 1, 2, 2, 4, 6, 6, 8, 9, 10]
    off = np.linspace(-0.04, 0.04, 10)
    p, y = [], []
    for k in range(10):
        for j in range(10):
            p.append(centers[k] + off[j]); y.append(1.0 if j < m[k] else 0.0)
    return np.array(p), np.array(y)


print("== B. Worked example 1: n=100, 10 bins of 10, hand value 0.06 (mean-form would be 0.006)")
p, y = worked()
print("  hand value                              : 0.060000000000")
for k, (f, _, sha) in C.items():
    print(f"  {k:40s}: {f(p, y):.12f}")
print(f"  {'ref pure-python rank (arraysplit)':40s}: {A.ref_ece_rank(list(p), list(y)):.12f}")
print(f"  {'ref pure-python rank (floor edges)':40s}: {A.ref_ece_rank(list(p), list(y), sizes='floor'):.12f}")
print(f"  {'ref pure-python quantile-digitize':40s}: {A.ref_ece_quantile_digitize(list(p), list(y)):.12f}")
print()

print("== C. Worked example 2: slate-sized synthetic, n=281 (size of the first banked MOD-35 slate), seed 1, p~Beta(4,5), y~Bernoulli(p)")
rng = np.random.default_rng(1)
p = rng.beta(4, 5, 281); y = (rng.random(281) < p).astype(float)
for k, (f, _, _) in C.items():
    print(f"  {k:40s}: {f(p, y):.9f}")
print(f"  {'ref rank arraysplit':40s}: {A.ref_ece_rank(list(p), list(y)):.9f}")
print(f"  {'ref rank floor edges':40s}: {A.ref_ece_rank(list(p), list(y), sizes='floor'):.9f}")
print(f"  {'ref quantile-digitize':40s}: {A.ref_ece_quantile_digitize(list(p), list(y)):.9f}")
print()

print("== D. Bin-size convention spread when n % 10 != 0 (continuous p, no ties, calibrated; 300 seeds per n)")
for n in (281, 1732, 3001, 3007, 3000):
    diffs = []
    for s in range(300):
        r = np.random.default_rng(1000 + s)
        p = r.beta(4, 5, n); y = (r.random(n) < p).astype(float)
        a = A.ref_ece_rank(list(p), list(y), sizes="arraysplit")
        b = A.ref_ece_rank(list(p), list(y), sizes="floor")
        diffs.append(abs(a - b))
    print(f"  n={n:6d}: |arraysplit - floor| mean {np.mean(diffs):.6f}  max {np.max(diffs):.6f}")
print()

print("== E. Tie sensitivity: step-function p (462 levels, like a 462-threshold isotonic map), calibrated, n=3000")
levels = np.sort(np.random.default_rng(5).beta(4, 5, 462))
tab = {k: [] for k in LOCK}
tb = {"y_asc": [], "y_desc": [], "digitize": []}
for s in range(20):
    r = np.random.default_rng(200 + s)
    p = levels[r.integers(0, 462, 3000)]; y = (r.random(3000) < p).astype(float)
    for k in LOCK:
        tab[k].append(C[k][0](p, y))
    tb["y_asc"].append(A.ref_ece_rank(list(p), list(y), tiebreak="y_asc"))
    tb["y_desc"].append(A.ref_ece_rank(list(p), list(y), tiebreak="y_desc"))
    tb["digitize"].append(A.ref_ece_quantile_digitize(list(p), list(y)))
for k in LOCK:
    print(f"  {k:40s}: mean over 20 draws {np.mean(tab[k]):.5f}")
print(f"  ref rank, ties ordered y ascending (lowest possible)  : {np.mean(tb['y_asc']):.5f}")
print(f"  ref rank, ties ordered y descending (highest possible): {np.mean(tb['y_desc']):.5f}")
print(f"  ref quantile-digitize                                 : {np.mean(tb['digitize']):.5f}")
print("  row-order dependence on ONE fixed draw, 40 random row permutations:")
r = np.random.default_rng(200)
p = levels[r.integers(0, 462, 3000)]; y = (r.random(3000) < p).astype(float)
for k in LOCK:
    v = []
    for s in range(40):
        o = np.random.default_rng(900 + s).permutation(3000)
        v.append(C[k][0](p[o], y[o]))
    print(f"  {k:40s}: min {min(v):.6f} max {max(v):.6f} spread {max(v)-min(v):.6f}")
print()
print("  extreme tie case: all p = 0.2, y = 30 ones then 70 zeros (true ECE = |bias| = 0.10)")
p = np.full(100, 0.2); y = np.concatenate([np.ones(30), np.zeros(70)])
for k in LOCK:
    print(f"  {k:40s}: {C[k][0](p, y):.4f}")
print()

print("== F. Edge cases (LOCKED-compatible set)")
cases = {
    "n=0": ([], []),
    "n=1 (p=.3,y=1)": ([0.3], [1.0]),
    "n=7": (list(np.linspace(.1, .9, 7)), [0, 1, 0, 1, 1, 0, 1]),
    "NaN in p": ([0.1, np.nan] + [.5] * 18, [0, 1] * 10),
}
for nm, (pp, yy) in cases.items():
    out = {}
    for k in LOCK:
        try:
            out[k] = round(C[k][0](np.array(pp, float), np.array(yy, float)), 4)
        except Exception as e:  # noqa: BLE001
            out[k] = "ERR:" + type(e).__name__
    print(f"  {nm}: {out}")
print("  (ref pure-python n=7 rank:", round(A.ref_ece_rank([.1, .2, .3, .4, .5, .6, .7][:0] or list(np.linspace(.1, .9, 7)), [0, 1, 0, 1, 1, 0, 1]), 4), ")")
print()

print("== G. Null floor: ECE of a PERFECTLY calibrated model (sum form, frame.ece) vs sample size; p~Beta(4,5); 400 draws")
f = C["frame.ece(backtest-frame)"][0]
for n in (281, 1732, 3000, 15515):
    v = []
    for s in range(400):
        r = np.random.default_rng(7000 + s)
        p = r.beta(4, 5, n); y = (r.random(n) < p).astype(float)
        v.append(f(p, y))
    v = np.array(v)
    print(f"  n={n:6d}: mean {v.mean():.4f}  p05 {np.quantile(v, .05):.4f}  p95 {np.quantile(v, .95):.4f}   (mean-form would read {v.mean()/10:.5f})")
print()

print("== H. Negative controls: functions that are NOT the locked definition")
for k in C:
    if k in LOCK or k.startswith("mod03e_DOCS"):
        continue
    f = C[k][0]
    rng = np.random.default_rng(1)
    p = rng.beta(4, 5, 281); y = (rng.random(281) < p).astype(float)
    print(f"  {k:40s}: n=281 value {f(p, y):.6f}  vs locked(frame) {C['frame.ece(backtest-frame)'][0](p, y):.6f}")
f0 = C["mod03e_DOCS_BASE(pre-fix)"][0]; f1 = C["mod03e_FIXED(mod48 branch)"][0]
rng = np.random.default_rng(1)
p = rng.beta(4, 5, 3000); y = (rng.random(3000) < p).astype(float)
print(f"  mod03e pre-fix (docs lineage) vs fix on same n=3000 data: {f0(p, y):.6f} vs {f1(p, y):.6f} ratio {f1(p, y)/f0(p, y):.6f}")
