"""RES-07 uniform promotion-audit frame.

One metric set for every candidate, computed on a per-prop row frame with columns:
  date (str, game date), cluster (game id or date), y (1 = over won),
  p_cons (multi-book consensus fair P(over)), p_model (candidate model P(over)),
  best_over_odds / best_under_odds (American, best quoted in the panel snapshot),
  med_over_dec / med_under_dec (decimal odds at the median book, same snapshot).

Production form: p_blend comes from the repo's own ev.daily_projections.blend_p_over
(c-only form, a=0, b=1, per-stat live weight), imported, never re-implemented.
Profitability selections (two conventions, both reported):
  TASK  : side with the larger (p_blend_side - implied(best price)) gap, kept if gap >= 5pp
          (secondary: >= 3pp). Priced at best (softest) and at the median book.
  RES01 : house ROI5 convention (bp_eval.disagreement_roi): side where p_model - p_cons
          >= 5pp in absolute value, model's side. Priced at best and at the median book.
  CAP   : TASK selections whose blended EV at the best price exceeds the production
          +10% cap are dropped (PRD-04 MAX_BLEND_EV), ROI at best reported.
CIs: date-cluster bootstrap (1000 reps, seed fixed) for ROIs; the blend c refit uses
mlb_core.odds.model_vs_market.score_model_vs_market (game-clustered t), as in the studies.
ECE: 10 equal-frequency bins on P(over) vs the over outcome.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-main")
from ev.daily_projections import blend_p_over  # noqa: E402
from mlb_core.odds import model_vs_market as MVM  # noqa: E402
from mlb_core.odds.utils import american_to_decimal  # noqa: E402

EPS = 1e-9


def logloss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    if len(y) == 0:
        return float("nan")
    qs = np.quantile(p, np.linspace(0, 1, bins + 1))
    qs[0], qs[-1] = -np.inf, np.inf
    idx = np.clip(np.digitize(p, qs[1:-1]), 0, bins - 1)
    out = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            out += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(out)


def _ret(win: np.ndarray, dec: np.ndarray) -> np.ndarray:
    return np.where(win, dec - 1.0, -1.0)


def boot_roi(dates: pd.Series, rets: np.ndarray, reps: int = 1000, seed: int = 7):
    """Date-cluster bootstrap CI for mean return (flat 1u stakes)."""
    rets = np.asarray(rets, float)
    if len(rets) == 0:
        return float("nan"), float("nan"), float("nan")
    point = float(rets.mean())
    d = pd.Series(rets).groupby(np.asarray(dates)).sum()
    cnt = pd.Series(rets).groupby(np.asarray(dates)).count()
    days = d.index.to_numpy()
    sums, ns = d.to_numpy(), cnt.to_numpy()
    rng = np.random.default_rng(seed)
    boots = np.empty(reps)
    for i in range(reps):
        pick = rng.integers(0, len(days), len(days))
        boots[i] = sums[pick].sum() / ns[pick].sum()
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return point, float(lo), float(hi)


def _price_block(d: pd.DataFrame, sel: pd.Series, is_over: pd.Series) -> dict:
    """ROI at best and at median book for a boolean selection + side assignment."""
    s = d[sel]
    io = is_over[sel].to_numpy()
    if len(s) == 0:
        return {"n": 0, "roi_best": np.nan, "roi_best_lo": np.nan, "roi_best_hi": np.nan,
                "roi_med": np.nan, "roi_med_lo": np.nan, "roi_med_hi": np.nan, "n_med": 0}
    y = s["y"].to_numpy()
    win = np.where(io, y == 1, y == 0)
    dec_best = np.where(io, s["best_over_dec"].to_numpy(), s["best_under_dec"].to_numpy())
    r_best = _ret(win, dec_best)
    roi, lo, hi = boot_roi(s["date"], r_best)
    out = {"n": int(len(s)), "roi_best": roi, "roi_best_lo": lo, "roi_best_hi": hi}
    med_dec = np.where(io, s["med_over_dec"].to_numpy(), s["med_under_dec"].to_numpy())
    ok = np.isfinite(med_dec)
    out["n_med"] = int(ok.sum())
    if ok.any():
        r_med = _ret(win[ok], med_dec[ok])
        roi_m, lo_m, hi_m = boot_roi(s["date"].to_numpy()[ok], r_med)
        out.update(roi_med=roi_m, roi_med_lo=lo_m, roi_med_hi=hi_m)
    else:
        out.update(roi_med=np.nan, roi_med_lo=np.nan, roi_med_hi=np.nan)
    return out


def frame_metrics(df: pd.DataFrame, c_live: float, label: str,
                  blend_override: np.ndarray | None = None) -> dict:
    d = df.dropna(subset=["y", "p_cons", "p_model"]).copy()
    d["best_over_dec"] = d["best_over_odds"].map(american_to_decimal)
    d["best_under_dec"] = d["best_under_odds"].map(american_to_decimal)
    if blend_override is not None:
        d["p_blend"] = np.asarray(blend_override, float)
    else:
        d["p_blend"] = [blend_p_over(pm, pk, c=c_live) for pm, pk in zip(d["p_model"], d["p_cons"])]
    y, pc, pm, pb = d["y"].to_numpy(), d["p_cons"].to_numpy(), d["p_model"].to_numpy(), d["p_blend"].to_numpy()
    res = {"label": label, "n": int(len(d)), "c_live": c_live,
           "ll_cons": logloss(y, pc), "ll_model": logloss(y, pm), "ll_blend": logloss(y, pb),
           "ll_gain_blend": logloss(y, pc) - logloss(y, pb),
           "ll_gain_model": logloss(y, pc) - logloss(y, pm),
           "ece_blend": ece(y, pb), "ece_cons": ece(y, pc), "ece_model": ece(y, pm),
           "over_rate": float(y.mean())}
    sc = MVM.score_model_vs_market(d["y"], d["p_model"], d["p_cons"], d["cluster"])
    b = sc.get("blend") or {}
    res.update(c_refit=b.get("c"), c_refit_se=b.get("se_c"), c_refit_t=b.get("t_c"),
               blend_a=b.get("a"), blend_b=b.get("b"))
    # TASK-frame selections: blended fair vs best quoted price
    imp_o = 1.0 / d["best_over_dec"].to_numpy()
    imp_u = 1.0 / d["best_under_dec"].to_numpy()
    gap_o = pb - imp_o
    gap_u = (1.0 - pb) - imp_u
    is_over = pd.Series(gap_o >= gap_u, index=d.index)
    gap_max = pd.Series(np.maximum(gap_o, gap_u), index=d.index)
    for thr, tag in ((0.05, "task5"), (0.03, "task3")):
        blk = _price_block(d, gap_max >= thr, is_over)
        blk["sel_rate"] = blk["n"] / len(d) if len(d) else np.nan
        res[tag] = blk
    # production EV cap on the TASK5 set
    sel5 = gap_max >= 0.05
    dec_best = np.where(is_over.to_numpy(), d["best_over_dec"].to_numpy(), d["best_under_dec"].to_numpy())
    p_side = np.where(is_over.to_numpy(), pb, 1.0 - pb)
    ev_blend = p_side * dec_best - 1.0
    capped = sel5 & pd.Series(ev_blend <= 0.10, index=d.index)
    res["task5_cap"] = _price_block(d, capped, is_over)
    # RES-01 house ROI5 selections: model-vs-consensus disagreement >= 5pp
    diff = pd.Series(pm - pc, index=d.index)
    sel_r = diff.abs() >= 0.05
    res["res01_5"] = _price_block(d, sel_r, diff > 0)
    # blind references at best price
    win_u = y == 0
    res["blind_under_best"] = float(_ret(win_u, d["best_under_dec"].to_numpy()).mean())
    res["blind_over_best"] = float(_ret(y == 1, d["best_over_dec"].to_numpy()).mean())
    res["under_share_task5"] = float((~is_over[sel5]).mean()) if sel5.any() else np.nan
    return res


def season_of(date_str: pd.Series) -> pd.Series:
    dt = pd.to_datetime(date_str)
    return np.where(dt.dt.month >= 9, dt.dt.year, dt.dt.year - 1)
