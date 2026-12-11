"""NBA-05 shared analysis: decay-weighted blend fit, ECE, production-gate application, metrics."""
import os, sys, math, json
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nba05")
os.chdir("/home/hatch/workspace/mlb-betting-nba05")

import numpy as np
import pandas as pd
from ev import daily_projections as DP
from ev import prd04_officials as PRD04
from mlb_core.odds import model_vs_market as MVM
from mlb_core.odds.utils import american_to_decimal, clv_pct_from_prices
from nhl.props import market as M
from nba.props import engine_eval as EE

CLIP = (0.005, 0.995)

def logit(p):
    p = np.clip(np.asarray(p, dtype=float), *CLIP)
    return np.log(p / (1 - p))

def fit_blend_w(y, p_mkt, p_model, w):
    """Decay-weighted twin of nhl.props.market.blend_regression (Newton MLE, sample weights)."""
    y = np.asarray(y, dtype=float); w = np.asarray(w, dtype=float)
    lm, ld = logit(p_mkt), logit(p_model) - logit(p_mkt)
    X = np.column_stack([np.ones(len(y)), lm, ld])
    beta = np.array([0.0, 1.0, 0.0])
    for _ in range(60):
        z = X @ beta
        pr = 1 / (1 + np.exp(-z))
        ww = w * pr * (1 - pr)
        H = X.T @ (X * ww[:, None]) + 1e-9 * np.eye(3)
        step = np.linalg.solve(H, X.T @ (w * (y - pr)))
        beta = beta + step
        if np.abs(step).max() < 1e-9:
            break
    return float(beta[0]), float(beta[1]), float(beta[2])

def ece(y, p, bins=10):
    y = np.asarray(y, dtype=float); p = np.asarray(p, dtype=float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    out = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum():
            out += (m.sum() / len(y)) * abs(p[m].mean() - y[m].mean())
    return float(out)

def ll(y, p):
    p = np.clip(np.asarray(p, dtype=float), *CLIP)
    y = np.asarray(y, dtype=float)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())

def paired_dll(y, p_a, p_b, dates):
    """mean LL(a) - LL(b) with date-clustered SE (negative = a better)."""
    pa = np.clip(np.asarray(p_a, dtype=float), *CLIP)
    pb = np.clip(np.asarray(p_b, dtype=float), *CLIP)
    y = np.asarray(y, dtype=float)
    d = pd.Series(-(y * np.log(pa) + (1 - y) * np.log(1 - pa)) + (y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    se = EE._cluster_se(d, pd.Series(np.asarray(dates).astype(str)).reset_index(drop=True))
    return float(d.mean()), float(se)

def roi_stats(profits, dates, n_boot=600):
    profits = np.asarray(profits, dtype=float)
    if len(profits) == 0:
        return {"n": 0, "roi": None, "lo": None, "hi": None}
    lo, hi = MVM._cluster_boot_mean(profits, np.asarray(dates).astype(str), n_boot)
    return {"n": int(len(profits)), "roi": float(profits.mean()), "lo": float(lo), "hi": float(hi)}

def gate(df, p_blend_over, sharp_mode):
    """Apply the PRD-04 Tier-1 shadow gate (ev.prd04_officials.shadow_verdict) row by row.

    df needs: player, stat, line, n_books, p_model, p_mkt, best_over (book, dec, am),
    best_under, game_key, commence, mins_to_start, p_sharp_ref_over (may be None).
    sharp_mode: 'full' keeps the fail-closed sharp check; 'strip' removes sharp_check_*
    reasons (panels with no sharp book). Returns (passed: bool array, reasons: list).
    """
    p_blend_over = np.asarray(p_blend_over, dtype=float)
    passed, all_reasons = [], []
    for i, r in enumerate(df.itertuples(index=False)):
        best = {"over": r.best_over, "under": r.best_under}
        ef = DP.edge_fields(r.p_model, r.p_mkt, best, int(r.n_books))
        side = ef["side"]
        if side is None:
            passed.append(False); all_reasons.append(["no_side"]); continue
        p_model_side = r.p_model if side == "over" else 1.0 - r.p_model
        p_mkt_side = r.p_mkt if side == "over" else 1.0 - r.p_mkt
        score, _basis = DP.score_inputs(ef, int(r.n_books), p_model_side, p_mkt_side)
        _ps, blend_ev = DP.blend_side_ev(p_blend_over[i], side, best)
        row = {
            "sport": "nba", "player": r.player, "player_norm": str(r.player).lower(),
            "stat": r.stat, "side": side,
            "line": float(r.line), "n_books": int(r.n_books),
            "market_ev": ef["market_ev"], "model_edge": ef["model_edge"],
            "blend_ev": blend_ev, "beezy_score": score,
            "best_over_odds": r.best_over[2] if r.best_over else None,
            "best_over_book": r.best_over[0] if r.best_over else None,
            "best_under_odds": r.best_under[2] if r.best_under else None,
            "best_under_book": r.best_under[0] if r.best_under else None,
            "p_sharp_ref_over": r.p_sharp_ref_over, "p_blend_side": _ps,
            "p_model_side": p_model_side, "p_mkt_side": p_mkt_side,
            "engine": "empirical_ewm_v2", "game_key": r.game_key,
            "commence": r.commence, "mins_to_start": r.mins_to_start,
        }
        v = PRD04.shadow_verdict(row)
        reasons = list(v["reasons"])
        if sharp_mode == "strip":
            reasons = [x for x in reasons if not x.startswith("sharp_check")]
        all_reasons.append(reasons)
        passed.append(len(reasons) == 0)
    return np.array(passed), all_reasons

def blend_vec(p_model, p_mkt, a, b, c, clamp):
    """Vectorized replica of ev.daily_projections.blend_p_over (scalar-only in the repo).
    _PRE_BLEND is empty by default, so pre-blend calibration is a passthrough; math otherwise
    identical: clip to [0.01, 0.99], z = a + b*logit(mkt) + c*(logit(model)-logit(mkt)),
    +/-BLEND_MAX_SHIFT clamp around the market iff a refit (a, b) was passed."""
    pm = np.clip(np.asarray(p_model, dtype=float), 0.01, 0.99)
    pk = np.clip(np.asarray(p_mkt, dtype=float), 0.01, 0.99)
    lk = np.log(pk / (1 - pk))
    z = a + b * lk + c * (np.log(pm / (1 - pm)) - lk)
    p = 1 / (1 + np.exp(-z))
    if clamp:
        p = np.minimum(np.maximum(p, pk - DP.BLEND_MAX_SHIFT), pk + DP.BLEND_MAX_SHIFT)
    return p
