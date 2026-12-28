#!/usr/bin/env python3
"""NFL landing-mass (w_k) and bracket-gap measurement from nflverse schedules (analysis script, not production code).

Input: schedules.parquet (copy of gs://.../NFL/nflverse/schedules/schedules.parquet).
Definitions (fixed before looking at results):
  * fav margin fm = sign(spread_line) * result  (nflverse: spread_line > 0 means the home team is favored by that
    much; result = home_score - away_score).  Games with spread_line == 0 or missing result/spread are dropped.
  * w_k = share of games whose favorite margin equals k.  Conditional w_k(N) uses games whose closing |spread|
    lies within +/- WIN of N.
  * Bracket gap (Neon ruling, Q3): G_N = P(over N-1.5) - P(over N+0.5) = P(fm in {N-1, N}) = w_{N-1} + w_N.
  * Split fraction r_N = w_N / (w_{N-1} + w_N), the share of the gap the ruling's rule assigns to N.
  * Push rate at integer closing spread L = P(fm == L | |spread| == L).
Bootstrap intervals are percentile intervals over games (1,000 resamples, seed fixed).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WIN = 1.5
KEY = [3, 4, 7, 10]
SECONDARY = [6, 14]
TRIGGER = 0.045
ERAS = {"1999-2026": (1999, 2026), "2015-2026": (2015, 2026), "2021-2026": (2021, 2026)}


def load(path):
    s = pd.read_parquet(path)
    g = s[s.result.notna() & s.spread_line.notna() & (s.spread_line != 0)].copy()
    g["fm"] = np.sign(g.spread_line) * g.result
    g["al"] = g.spread_line.abs()
    return g


def boot(a, fn, rng, B=1000):
    n = len(a)
    vals = np.array([fn(a[rng.integers(0, n, n)]) for _ in range(B)], dtype=float)
    return np.nanpercentile(vals, [2.5, 97.5])


def at_N(g, N, rng):
    d = g[(g.al >= N - WIN) & (g.al <= N + WIN)]
    a = d.fm.values
    n = len(a)
    if n < 40:
        return None
    wN, wm = float((a == N).mean()), float((a == N - 1).mean())
    gap = lambda x: float(((x == N) | (x == N - 1)).mean())
    ratio = lambda x: float((x == N).mean() / max(((x == N) | (x == N - 1)).mean(), 1e-12))
    return {"n": n, "w_N": wN, "w_Nm1": wm, "G": gap(a), "G_ci": boot(a, gap, rng).tolist(),
            "r": ratio(a), "r_ci": boot(a, ratio, rng).tolist()}


def main(path):
    g = load(path)
    rng = np.random.default_rng(7)
    out = {"games": int(len(g)), "seasons": [int(g.season.min()), int(g.season.max())]}
    for name, (a, b) in ERAS.items():
        d = g[(g.season >= a) & (g.season <= b)]
        e = {"games": int(len(d)),
             "abs_margin": {int(k): float((d.result.abs() == k).mean()) for k in range(0, 15)},
             "fav_margin": {int(k): float((d.fm == k).mean()) for k in range(-7, 15)},
             "push_at_integer_spread": {}, "N": {}}
        for L in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 13, 14]:
            x = d[d.al == L]
            if len(x) >= 30:
                e["push_at_integer_spread"][L] = {"n": int(len(x)), "p": float((x.fm == L).mean())}
        for N in list(range(1, 16)):
            e["N"][N] = at_N(d, N, rng)
        out[name] = e
    Path("landing_mass.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({"games": out["games"], "seasons": out["seasons"]}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "schedules.parquet")
