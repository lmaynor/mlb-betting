"""Stage 1 scorer (RUL-20261129 Q2), exactly as specified.

Question: does the engine's fundamental probability P_fund, produced as of the open, predict the
de-vigged closing probability P_close better than the opening probability P_open itself?

Competing forecasts of P_close:
  P^0 = P_open (baseline)
  P^1 = P_fund (standalone)
  P^2 = logit blend (1-w)*logit(P_open) + w*logit(P_fund), w fit on PRIOR weeks only, frozen per
        test week (walk-forward).

Metrics on the pooled out-of-sample rows:
  SS_KL = 1 - mean KL(P_close || P^2) / mean KL(P_close || P^0)   (Bernoulli KL, soft target)
  BSS   = 1 - MSE(P^2, P_close) / MSE(P^0, P_close)
  beta  = through-origin slope of (P_close - P_open) on (P_fund - P_open), game-clustered SE
  hit   = directional accuracy on rows with |P_fund - P_open| >= 3.0c and a non-zero closing move

Pass bars (Neon): n >= 400 markets over >= 12 game-weeks; SS_KL >= +3.0% AND BSS >= +3.0% with
95% game-clustered lower bounds > 0; median out-of-sample w >= 0.10; beta > 0 at clustered
p < 0.05; hit rate >= 54%. Below the sample minimums the verdict is INSUFFICIENT, not FAIL.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

CLIP = 1e-4           # probability clip for logit / cross-entropy (matches engine_eval scoring)
HIT_GAP = 0.03        # 3.0c directional-gap threshold
MIN_TRAIN = 100       # prior-week rows required before a test week is scored
BAR_SS_KL = 0.03
BAR_BSS = 0.03
BAR_W = 0.10
BAR_HIT = 0.54
MIN_MARKETS = 400
MIN_WEEKS = 12


def _clip(p):
    return np.clip(np.asarray(p, dtype=float), CLIP, 1.0 - CLIP)


def logit(p):
    p = _clip(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def soft_cross_entropy(q, p):
    """Mean Bernoulli cross-entropy of forecast p against the SOFT target q (a probability)."""
    q = np.asarray(q, dtype=float)
    p = _clip(p)
    return float(-np.mean(q * np.log(p) + (1.0 - q) * np.log(1.0 - p)))


def bernoulli_kl(q, p):
    """Mean Bernoulli KL divergence D_KL(q || p) for soft q."""
    q = np.clip(np.asarray(q, dtype=float), 1e-6, 1.0 - 1e-6)
    p = _clip(p)
    return float(np.mean(q * np.log(q / p) + (1.0 - q) * np.log((1.0 - q) / (1.0 - p))))


def blend(p_open, p_fund, w):
    return sigmoid((1.0 - w) * logit(p_open) + w * logit(p_fund))


def fit_blend_weight(p_open, p_fund, p_close) -> float:
    """Single scalar w in [0, 1] minimising soft cross-entropy of the blend vs P_close."""
    grid = np.arange(0.0, 1.0001, 0.005)
    losses = [soft_cross_entropy(p_close, blend(p_open, p_fund, w)) for w in grid]
    w0 = float(grid[int(np.argmin(losses))])
    lo, hi = max(0.0, w0 - 0.01), min(1.0, w0 + 0.01)
    fine = np.arange(lo, hi + 1e-9, 0.001)
    losses = [soft_cross_entropy(p_close, blend(p_open, p_fund, w)) for w in fine]
    return float(fine[int(np.argmin(losses))])


def _beta_clustered(x, y, groups):
    """Through-origin slope with game-clustered sandwich SE."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    sxx = float(np.sum(x * x))
    if sxx <= 0:
        return float("nan"), float("nan"), float("nan")
    beta = float(np.sum(x * y) / sxx)
    e = y - beta * x
    s = pd.Series(x * e).groupby(np.asarray(groups)).sum().to_numpy()
    g = len(s)
    var = (g / max(g - 1, 1)) * float(np.sum(s ** 2)) / (sxx ** 2) if g > 1 else float("nan")
    se = math.sqrt(var) if var == var and var >= 0 else float("nan")
    if se == 0.0:      # zero residual variance: the slope is exact, significance is total
        return beta, se, 0.0 if beta != 0 else float("nan")
    z = beta / se if se and se > 0 else float("nan")
    p = float(2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(z) / math.sqrt(2.0))))) if z == z else float("nan")
    return beta, se, p


def _metrics(rows: pd.DataFrame) -> dict:
    """Point metrics on scored rows (with frozen per-week blend weights in column `w`)."""
    q = rows["p_close"].to_numpy(dtype=float)
    p0 = rows["p_open"].to_numpy(dtype=float)
    p1 = rows["p_fund"].to_numpy(dtype=float)
    p2 = blend(p0, p1, rows["w"].to_numpy(dtype=float))
    kl0, kl2 = bernoulli_kl(q, p0), bernoulli_kl(q, p2)
    mse0 = float(np.mean((p0 - q) ** 2))
    mse1 = float(np.mean((p1 - q) ** 2))
    mse2 = float(np.mean((p2 - q) ** 2))
    x = p1 - p0
    y = q - p0
    beta, beta_se, beta_p = _beta_clustered(x, y, rows["game_id"].to_numpy())
    gap = np.abs(x) >= HIT_GAP
    move = np.abs(y) > 1e-9
    sel = gap & move
    hit = float(np.mean(np.sign(x[sel]) == np.sign(y[sel]))) if sel.sum() else float("nan")
    return {
        "n": int(len(rows)), "n_games": int(rows["game_id"].nunique()),
        "n_weeks": int(rows[["season", "week"]].drop_duplicates().shape[0]),
        "ce_open": soft_cross_entropy(q, p0), "ce_fund": soft_cross_entropy(q, p1),
        "ce_blend": soft_cross_entropy(q, p2),
        "kl_open": kl0, "kl_blend": kl2,
        "ss_kl": (1.0 - kl2 / kl0) if kl0 > 1e-9 else float("nan"),
        "bss": (1.0 - mse2 / mse0) if mse0 > 1e-12 else float("nan"),
        "bss_fund": (1.0 - mse1 / mse0) if mse0 > 1e-12 else float("nan"),
        "beta": beta, "beta_se": beta_se, "beta_p": beta_p,
        "hit_rate": hit, "hit_n": int(sel.sum()),
        "w_median": float(rows.groupby(["season", "week"])["w"].first().median()),
        "w_mean": float(rows.groupby(["season", "week"])["w"].first().mean()),
    }


def _bootstrap_ci(rows: pd.DataFrame, n_boot: int = 1000, seed: int = 20261129) -> dict:
    """Game-clustered percentile CIs for SS_KL / BSS / beta / hit rate (frozen weekly weights)."""
    rng = np.random.default_rng(seed)
    games = rows["game_id"].unique()
    by_game = {g: idx for g, idx in rows.groupby("game_id").groups.items()}
    stats = []
    for _ in range(n_boot):
        draw = rng.choice(games, size=len(games), replace=True)
        idx = np.concatenate([by_game[g] for g in draw])
        r = rows.iloc[idx]
        q = r["p_close"].to_numpy(dtype=float)
        p0 = r["p_open"].to_numpy(dtype=float)
        p1 = r["p_fund"].to_numpy(dtype=float)
        p2 = blend(p0, p1, r["w"].to_numpy(dtype=float))
        kl0, kl2 = bernoulli_kl(q, p0), bernoulli_kl(q, p2)
        mse0 = float(np.mean((p0 - q) ** 2))
        mse2 = float(np.mean((p2 - q) ** 2))
        x, y = p1 - p0, q - p0
        sxx = float(np.sum(x * x))
        beta = float(np.sum(x * y) / sxx) if sxx > 0 else float("nan")
        sel = (np.abs(x) >= HIT_GAP) & (np.abs(y) > 1e-9)
        hit = float(np.mean(np.sign(x[sel]) == np.sign(y[sel]))) if sel.sum() else float("nan")
        stats.append(((1.0 - kl2 / kl0) if kl0 > 1e-9 else np.nan,
                      (1.0 - mse2 / mse0) if mse0 > 1e-12 else np.nan, beta, hit))
    arr = np.array(stats, dtype=float)
    out = {}
    for i, name in enumerate(("ss_kl", "bss", "beta", "hit_rate")):
        col = arr[:, i]
        col = col[np.isfinite(col)]
        if len(col):
            out[f"{name}_ci_lo"] = float(np.percentile(col, 2.5))
            out[f"{name}_ci_hi"] = float(np.percentile(col, 97.5))
    return out


def score_family(df: pd.DataFrame, min_train: int = MIN_TRAIN, n_boot: int = 1000) -> tuple:
    """Walk-forward Stage 1 score for one family. Returns (metrics dict, scored rows).

    df needs: season, week, game_id, p_open, p_close, p_fund (NaNs already removed by caller).
    Weeks are ordered chronologically (season, week); a week's blend weight is fit on ALL rows
    from strictly earlier weeks and frozen for that week.
    """
    d = df.copy()
    d["_wk"] = d["season"].astype(int) * 100 + d["week"].astype(int)
    d = d.sort_values("_wk", kind="stable").reset_index(drop=True)
    scored_parts = []
    n_unscored = 0
    for wk, test in d.groupby("_wk", sort=True):
        train = d[d["_wk"] < wk]
        if len(train) < min_train:
            n_unscored += len(test)
            continue
        w = fit_blend_weight(train["p_open"], train["p_fund"], train["p_close"])
        t = test.copy()
        t["w"] = w
        scored_parts.append(t)
    if not scored_parts:
        return {"verdict": "INSUFFICIENT", "reason": f"no week had >= {min_train} prior rows",
                "n_input": int(len(d)), "n_unscored_no_history": int(n_unscored)}, d.iloc[0:0]
    scored = pd.concat(scored_parts, ignore_index=True)
    m = _metrics(scored)
    m.update(_bootstrap_ci(scored, n_boot=n_boot))
    m["n_input"] = int(len(d))
    m["n_unscored_no_history"] = int(n_unscored)
    sufficient = m["n"] >= MIN_MARKETS and m["n_weeks"] >= MIN_WEEKS
    bar_1a = (sufficient and m["ss_kl"] >= BAR_SS_KL and m["bss"] >= BAR_BSS
              and m.get("ss_kl_ci_lo", -1) > 0 and m.get("bss_ci_lo", -1) > 0 and m["w_median"] >= BAR_W)
    bar_1b = sufficient and m["beta"] > 0 and m["beta_p"] < 0.05 and m["hit_rate"] >= BAR_HIT
    m["bar_1a"] = bool(bar_1a)
    m["bar_1b"] = bool(bar_1b)
    m["sample_sufficient"] = bool(sufficient)
    m["verdict"] = "PASS" if (bar_1a and bar_1b) else ("INSUFFICIENT" if not sufficient else "FAIL")
    return m, scored
