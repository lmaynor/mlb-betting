"""Common frame for the Dec 2 fleet backtest (BACKTEST-PROGRAM-2026-12-02).

One frame for every family. This module is SCAFFOLDING: loaders, the frame
rules, and the metric machinery the grading lanes will call. It computes
nothing about any real family by itself and emits no verdicts; grading lanes
dispatch only when wave 4 is parent-verified.

ROW SCHEMA (one row per priced, settled proposition; ALL rungs, not just the
main line — Luc's Dec 2 standing rule):
  date          str   game date (YYYY-MM-DD, venue-local)
  cluster       str   game id (bootstrap resampling unit)
  season        int   season start year (NBA/NHL/CBB: Oct-Jun season -> start year)
  family        str   e.g. 'nba_rebounds', 'nhl_saves', 'cbb_game_lines'
  entity        str   player or team key
  strike        float the line (NaN for moneyline-style rows)
  bucket        str   strike bucket label (per-strike where the family has strikes)
  y             float 1 = the 'over/home' side won, 0 = lost (pushes excluded upstream)
  p_model       float model P(over/home), AS SHIPPED (calibrated output only)
  p_model_raw   float optional raw model P (slope_before source)
  p_cons        float POWER-devigged multi-book consensus P(over/home)
  best_over_dec / best_under_dec   float  softest quoted decimal odds at decision time
  med_over_dec  / med_under_dec    float  median-book decimal odds, same snapshot
  kalshi_entry_dec / kalshi_close_dec  float optional Kalshi touch at entry / close
  fit_max_season int  newest season any fitted parameter of the producing model saw

FRAME RULES enforced here:
  <s rule: assert_walk_forward() refuses any row whose fit_max_season is not
  strictly before the row's scored season. No refitting inside the backtest.
  Consensus pairing is POWER-devigged (power_devig / consensus_from_panel).
  All uncertainty is game-clustered bootstrap, B=2000 by default.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

EPS = 1e-9
BOOT_B = 2000

REQUIRED_COLS = ["date", "cluster", "season", "family", "y", "p_model", "p_cons"]
KILL_LEDGER_SCHEMA = ["slot", "baseline_LL", "treatment_LL", "paired_SE",
                      "slope_before", "slope_after", "verdict"]


# ---------------------------------------------------------------- odds utils
def american_to_decimal(am: float) -> float:
    am = float(am)
    return 1.0 + (am / 100.0 if am > 0 else 100.0 / abs(am))


def implied(dec):
    return 1.0 / np.asarray(dec, float)


def power_devig(over_dec: float, under_dec: float) -> float:
    """POWER devig of a two-way market: find k with io^k + iu^k = 1, return io^k.

    The panel-fair service's mandatory method (RUL-20261201-B/C proxy addendum:
    translated probabilities are POWER-devigged). Bisection on k in (0, 20].
    """
    io, iu = implied(over_dec), implied(under_dec)
    if io + iu <= 1.0:  # no vig (or arb): normalize proportionally
        return io / (io + iu)
    lo, hi = 0.0, 20.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if io ** mid + iu ** mid > 1.0:
            lo = mid
        else:
            hi = mid
    return float(io ** (0.5 * (lo + hi)))


def consensus_from_panel(book_pairs: list[tuple[float, float]]) -> float:
    """POWER-devig each book's (over_dec, under_dec), then average the fairs.

    Caller enforces the panel rule (K >= 3 fresh non-self books); this helper
    refuses a thinner panel rather than silently degrading the consensus.
    """
    if len(book_pairs) < 3:
        raise ValueError(f"panel too thin for consensus: {len(book_pairs)} books (need >= 3)")
    return float(np.mean([power_devig(o, u) for o, u in book_pairs]))


# ---------------------------------------------------------------- frame rules
def season_of(date_str) -> np.ndarray:
    dt = pd.to_datetime(pd.Series(date_str))
    return np.where(dt.dt.month >= 9, dt.dt.year, dt.dt.year - 1).astype(int)


def assert_walk_forward(df: pd.DataFrame) -> None:
    """The <s rule: every fitted parameter from seasons strictly before the
    scored season. Rows must carry fit_max_season; a missing column is itself
    a violation (the producing build must state its fit window)."""
    if "fit_max_season" not in df.columns:
        raise AssertionError("<s rule: frame rows must carry fit_max_season")
    bad = df[df["fit_max_season"] >= df["season"]]
    if len(bad):
        raise AssertionError(
            f"<s rule violated on {len(bad)} rows: fit_max_season >= scored season "
            f"(e.g. season {bad['season'].iloc[0]} fit through {bad['fit_max_season'].iloc[0]})")


def validate_frame(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"frame missing required columns: {missing}")
    d = df.dropna(subset=["y", "p_model", "p_cons"]).copy()
    for c in ("p_model", "p_cons"):
        d[c] = d[c].clip(1e-6, 1 - 1e-6)
    assert_walk_forward(d)
    return d


# ---------------------------------------------------------------- metrics
def logloss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    """Expected calibration error, 10 equal-frequency bins (RES-07 convention)."""
    y = np.asarray(y, float); p = np.asarray(p, float)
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


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def calib_slope_bias(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    """Logistic recalibration fit y ~ a + b*logit(p) (Newton, no deps).
    Returns (slope b, bias in pp = mean(p) - mean(y), signed model-minus-truth)."""
    y = np.asarray(y, float); x = _logit(p)
    a, b = 0.0, 1.0
    for _ in range(50):
        z = a + b * x
        mu = 1.0 / (1.0 + np.exp(-z))
        w = np.clip(mu * (1 - mu), 1e-9, None)
        g = np.array([np.sum(y - mu), np.sum((y - mu) * x)])
        h = np.array([[np.sum(w), np.sum(w * x)], [np.sum(w * x), np.sum(w * x * x)]])
        try:
            step = np.linalg.solve(h + 1e-9 * np.eye(2), g)
        except np.linalg.LinAlgError:
            break
        a, b = a + step[0], b + step[1]
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(b), float((np.mean(p) - np.mean(y)) * 100.0)


def _cluster_sums(clusters: np.ndarray, vals: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    s = pd.Series(vals).groupby(clusters)
    return s.sum().to_numpy(), s.count().to_numpy(), s.sum().index.to_numpy()


def cluster_boot_mean(clusters: np.ndarray, vals: np.ndarray,
                      reps: int = BOOT_B, seed: int = 7) -> tuple[float, float, float, float]:
    """Cluster bootstrap of a per-row mean: (point, SE, CI lo, CI hi)."""
    vals = np.asarray(vals, float)
    point = float(vals.mean())
    sums, ns, _ = _cluster_sums(np.asarray(clusters), vals)
    rng = np.random.default_rng(seed)
    boots = np.empty(reps)
    for i in range(reps):
        pick = rng.integers(0, len(sums), len(sums))
        boots[i] = sums[pick].sum() / ns[pick].sum()
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return point, float(boots.std(ddof=1)), float(lo), float(hi)


def paired_ll(df: pd.DataFrame, reps: int = BOOT_B, seed: int = 7) -> dict:
    """Paired log-loss of model vs consensus on identical rows, cluster SEs.
    gain = LL(cons) - LL(model); positive means the model is better."""
    d = validate_frame(df)
    y = d["y"].to_numpy()
    ll_m = -(y * np.log(d["p_model"]) + (1 - y) * np.log(1 - d["p_model"]))
    ll_c = -(y * np.log(d["p_cons"]) + (1 - y) * np.log(1 - d["p_cons"]))
    diff = (ll_c - ll_m).to_numpy()
    gain, se, lo, hi = cluster_boot_mean(d["cluster"].to_numpy(), diff, reps, seed)
    return {"n": int(len(d)), "ll_cons": float(ll_c.mean()), "ll_model": float(ll_m.mean()),
            "gain": gain, "paired_SE": se, "ci_lo": lo, "ci_hi": hi,
            "ece_model": ece(y, d["p_model"].to_numpy()), "ece_cons": ece(y, d["p_cons"].to_numpy())}


def blend_uplift(df: pd.DataFrame, weights=(0.15, 0.20, 0.25, 0.30, 0.35, 0.40),
                 reps: int = BOOT_B, seed: int = 7) -> dict:
    """Tier-2 blend test: logit-space blend p_b = sigmoid(w*logit(p_model) +
    (1-w)*logit(p_cons)) for w in [0.15, 0.40]; report the best w and whether
    its bootstrap 95% lower bound on LL gain vs the panel alone is above 0."""
    d = validate_frame(df)
    y = d["y"].to_numpy()
    lm, lc = _logit(d["p_model"].to_numpy()), _logit(d["p_cons"].to_numpy())
    ll_c = -(y * np.log(d["p_cons"]) + (1 - y) * np.log(1 - d["p_cons"]))
    out = {}
    best = None
    for w in weights:
        pb = 1.0 / (1.0 + np.exp(-(w * lm + (1 - w) * lc)))
        pb = np.clip(pb, 1e-6, 1 - 1e-6)
        ll_b = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
        gain, se, lo, hi = cluster_boot_mean(d["cluster"].to_numpy(), (ll_c - ll_b).to_numpy(), reps, seed)
        out[f"w={w:.2f}"] = {"gain": gain, "se": se, "ci_lo": lo, "ci_hi": hi}
        if best is None or gain > best["gain"]:
            best = {"w": float(w), "gain": gain, "se": se, "ci_lo": lo, "ci_hi": hi}
    best["lb_above_zero"] = bool(best["ci_lo"] > 0)
    return {"by_weight": out, "best": best}


def _ret(win: np.ndarray, dec: np.ndarray) -> np.ndarray:
    return np.where(win, dec - 1.0, -1.0)


def roi_block(df: pd.DataFrame, sel: pd.Series, is_over: pd.Series,
              reps: int = BOOT_B, seed: int = 7) -> dict:
    """Softest-line ROI (best quoted price at decision time) + median-book ROI,
    flat 1u stakes, game-clustered bootstrap CIs. No after-the-fact line
    shopping: prices are the row's own snapshot columns."""
    d = df[sel]
    io = is_over[sel].to_numpy()
    if len(d) == 0:
        return {"n": 0, "roi_best": np.nan, "roi_best_lo": np.nan, "roi_best_hi": np.nan,
                "roi_med": np.nan, "roi_med_lo": np.nan, "roi_med_hi": np.nan, "n_med": 0}
    y = d["y"].to_numpy()
    win = np.where(io, y == 1, y == 0)
    dec_best = np.where(io, d["best_over_dec"].to_numpy(), d["best_under_dec"].to_numpy())
    roi, _, lo, hi = cluster_boot_mean(d["cluster"].to_numpy(), _ret(win, dec_best), reps, seed)
    out = {"n": int(len(d)), "roi_best": roi, "roi_best_lo": lo, "roi_best_hi": hi}
    med = np.where(io, d["med_over_dec"].to_numpy(), d["med_under_dec"].to_numpy())
    ok = np.isfinite(med)
    out["n_med"] = int(ok.sum())
    if ok.any():
        r, _, l2, h2 = cluster_boot_mean(d["cluster"].to_numpy()[ok], _ret(win[ok], med[ok]), reps, seed)
        out.update(roi_med=r, roi_med_lo=l2, roi_med_hi=h2)
    else:
        out.update(roi_med=np.nan, roi_med_lo=np.nan, roi_med_hi=np.nan)
    return out


def clv_block(df: pd.DataFrame, sel: pd.Series, is_over: pd.Series,
              reps: int = BOOT_B, seed: int = 7) -> dict:
    """CLV vs the Kalshi closing touch, in cents of probability, on selected
    rows carrying entry/close touches. Positive = beat the close."""
    d = df[sel].copy()
    need = ["kalshi_entry_dec", "kalshi_close_dec"]
    if not all(c in d.columns for c in need) or len(d) == 0:
        return {"n": 0, "clv_c": np.nan, "clv_lo": np.nan, "clv_hi": np.nan}
    io = is_over[sel].to_numpy()
    p_entry = np.where(io, implied(d["kalshi_entry_dec"].to_numpy()),
                       1 - implied(d["kalshi_entry_dec"].to_numpy()))
    p_close = np.where(io, implied(d["kalshi_close_dec"].to_numpy()),
                       1 - implied(d["kalshi_close_dec"].to_numpy()))
    clv = (p_close - p_entry) * 100.0
    m, _, lo, hi = cluster_boot_mean(d["cluster"].to_numpy(), clv, reps, seed)
    return {"n": int(len(d)), "clv_c": m, "clv_lo": lo, "clv_hi": hi}


def strike_buckets(df: pd.DataFrame, reps: int = 500, seed: int = 7) -> pd.DataFrame:
    """Per-strike paired metrics where the family has strikes (lighter default
    reps; grading lanes pass reps=2000 for the headline numbers)."""
    d = validate_frame(df)
    rows = []
    for strike, sub in d.groupby("strike"):
        r = paired_ll(sub, reps=reps, seed=seed)
        r["strike"] = strike
        rows.append(r)
    return pd.DataFrame(rows)


def kill_ledger_row(slot: str, df: pd.DataFrame, verdict: str,
                    reps: int = BOOT_B, seed: int = 7) -> dict:
    """Assemble one kill-ledger row in the program schema
    {slot, baseline_LL, treatment_LL, paired_SE, slope_before, slope_after,
    verdict}. slope_before reads p_model_raw when present (else p_model);
    slope_after reads the as-shipped p_model. The verdict string is supplied
    by the grading lane against the standing bars — this helper never
    invents one."""
    d = validate_frame(df)
    r = paired_ll(d, reps=reps, seed=seed)
    raw = d["p_model_raw"].to_numpy() if "p_model_raw" in d.columns else d["p_model"].to_numpy()
    slope_before, _ = calib_slope_bias(d["y"].to_numpy(), raw)
    slope_after, _ = calib_slope_bias(d["y"].to_numpy(), d["p_model"].to_numpy())
    return {"slot": slot, "baseline_LL": r["ll_cons"], "treatment_LL": r["ll_model"],
            "paired_SE": r["paired_SE"], "slope_before": slope_before,
            "slope_after": slope_after, "verdict": verdict}
