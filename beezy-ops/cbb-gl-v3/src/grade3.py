#!/usr/bin/env python3
"""Grading machinery for MOD-CBB-GL-v3 (RUL-20261202-H contract).

At-close: BNK-17 POWER-devig consensus panels, frozen links, frame
paired machinery (identical conventions to the v2 price grade).
At-open: the banked single-book timestamped opens (opens.parquet).
Model probabilities at open are computed from states cut off at the
ET date of the opening stamp (strict causality, see snapshots.py).
Firing rule (pre-registered): ask_open in [0.15, 0.85] and
net_edge = p_model_side - ask_open - cost >= +0.025, cost = 0 (the
vig is inside the single book's ask; ROI is settled at the actual
quoted decimal odds, so it is net of vig by construction).
Quarter-Kelly log growth uses the program convention: stake fraction
f = 0.25 * (p*dec - 1) / (dec - 1) of a frozen bankroll, p = model.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BEEZY = Path.home() / "workspace/beezy"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs"
sys.path.insert(0, str(BEEZY / "cbb-gl-v2" / "src"))
sys.path.insert(0, str(BEEZY / "backtest-frame"))
import common as C  # noqa: E402
import grade as G  # noqa: E402
import frame as F  # noqa: E402

B, SEED = 2000, 7
EDGE_MIN = 0.025
ASK_LO, ASK_HI = 0.15, 0.85


def dec(am):
    return F.american_to_decimal(am) if pd.notna(am) and abs(am) >= 100 else np.nan


def close_frame(preds, panels):
    """preds: game frame with pred_margin / pred_total (HCA included)."""
    return G.priced_join(preds, panels)


def market_reads(df, pcol_prefix="p_model"):
    """Paired LL vs closing consensus + calibration, pooled and per fold,
    for ML / spread / total on a priced_join frame."""
    out = {}
    specs = [("ml", "home_win", f"{pcol_prefix}_ml", "p_cons_ml"),
             ("spread", "y_sp", f"{pcol_prefix}_sp", "p_cons_sp"),
             ("total", "y_to", f"{pcol_prefix}_to", "p_cons_to")]
    for name, ycol, pcol, ccol in specs:
        res = {}
        for scope, sub in [("pooled", df), ("2025", df[df.season == 2025]),
                           ("2026", df[df.season == 2026])]:
            d = sub.dropna(subset=[ccol, ycol, pcol])
            if len(d) == 0:
                continue
            diff = C.ll_of(d[ccol], d[ycol]) - C.ll_of(d[pcol], d[ycol])
            mean, se, lo, hi = C.paired(np.asarray(diff), d.game_id.values)
            slope, _ = F.calib_slope_bias(d[ycol].values.astype(float), d[pcol].values)
            res[scope] = {"n": int(len(d)), "gain": mean, "se": se, "lo": lo, "hi": hi,
                          "z": float(mean / se) if se > 0 else np.nan,
                          "ll_model": float(C.ll_of(d[pcol], d[ycol]).mean()),
                          "ece": float(F.ece(d[ycol].values.astype(float), d[pcol].values)),
                          "slope": float(slope),
                          "bias_pp": float((d[pcol].mean() - d[ycol].mean()) * 100)}
        out[name] = res
    return out


def paired_configs(new, old, ycol, pcol_n, pcol_o, req_cols):
    """Paired LL gain of NEW vs OLD on identical rows (game-clustered)."""
    m = new[["game_id", pcol_n]].merge(old[["game_id", pcol_o]], on="game_id",
                                       suffixes=("_n", "_o"))
    cn = pcol_n + "_n" if pcol_n == pcol_o else pcol_n
    co = pcol_o + "_o" if pcol_n == pcol_o else pcol_o
    base = new.set_index("game_id")
    m["y"] = base[ycol][m.game_id.values].values
    for c in req_cols:
        m[c] = base[c][m.game_id.values].values
    d = m.dropna(subset=["y", cn, co] + req_cols)
    diff = C.ll_of(d[co], d["y"]) - C.ll_of(d[cn], d["y"])
    mean, se, lo, hi = C.paired(np.asarray(diff), d.game_id.values)
    return {"n": int(len(d)), "gain": mean, "se": se, "lo": lo, "hi": hi,
            "z": float(mean / se) if se > 0 else np.nan}, d


# ------------------------------------------------------------------ opens
def load_opens():
    op = pd.read_parquet(OUT / "opens.parquet")
    op["usable"] = ((op.hrs_before_tip > 0) & (op.hrs_before_tip <= 96)
                    & op.odds_0.notna() & op.odds_1.notna()
                    & (op.odds_0.abs() >= 100) & (op.odds_1.abs() >= 100))
    return op


def open_frame(preds_open, opens, market, games_meta):
    """preds_open: per-game pred_margin / pred_total computed at this
    market's open-stamp cutoff. Returns the at-open grading frame."""
    o = opens[(opens.market == market) & (opens.usable)].copy()
    d = games_meta.set_index("game_id")
    o["season"] = d.season[o.game_id.values].values
    o["date"] = d.date[o.game_id.values].values
    o["home_win"] = d.home_win[o.game_id.values].values
    o["margin"] = d.margin[o.game_id.values].values
    o["total"] = d.total[o.game_id.values].values
    p = preds_open.set_index("game_id")
    o["pred_margin"] = p.pred_margin[o.game_id.values].values
    o["pred_total"] = p.pred_total[o.game_id.values].values
    o["dec_0"] = o.odds_0.map(dec)
    o["dec_1"] = o.odds_1.map(dec)
    if market == "moneyline":
        o["p_open"] = [F.power_devig(a, b) for a, b in zip(o.dec_0, o.dec_1)]
        o["p_model"] = C.wp(o.pred_margin.values)
        o["y"] = o.home_win.astype(float)
        o["ask_0"] = 1.0 / o.dec_0
        o["ask_1"] = 1.0 / o.dec_1
    elif market == "spread":
        T = -o.line_0.values
        o["T"] = T
        o["p_model"] = C.cover_prob(o.pred_margin.values, T)
        o["y"] = np.where(o.margin.values > T, 1.0, np.where(o.margin.values < T, 0.0, np.nan))
        o["p_open"] = [F.power_devig(a, b) for a, b in zip(o.dec_0, o.dec_1)]
    else:
        L = o.line_0.values
        o["p_model"] = C.over_prob(o.pred_total.values, L)
        o["y"] = np.where(o.total.values > L, 1.0, np.where(o.total.values < L, 0.0, np.nan))
        o["p_open"] = [F.power_devig(a, b) for a, b in zip(o.dec_0, o.dec_1)]
    return o


def open_reads(o):
    """Paired LL of model vs devigged single-book open + calibration."""
    out = {}
    for scope, sub in [("pooled", o), ("2025", o[o.season == 2025]),
                       ("2026", o[o.season == 2026])]:
        d = sub.dropna(subset=["y", "p_model", "p_open"])
        if len(d) == 0:
            continue
        diff = C.ll_of(d.p_open, d.y) - C.ll_of(d.p_model, d.y)
        mean, se, lo, hi = C.paired(np.asarray(diff), d.game_id.values)
        slope, _ = F.calib_slope_bias(d.y.values.astype(float), d.p_model.values)
        out[scope] = {"n": int(len(d)), "gain_vs_open": mean, "se": se, "lo": lo, "hi": hi,
                      "z": float(mean / se) if se > 0 else np.nan,
                      "ll_model": float(C.ll_of(d.p_model, d.y).mean()),
                      "ll_open": float(C.ll_of(d.p_open, d.y).mean()),
                      "ece": float(F.ece(d.y.values.astype(float), d.p_model.values)),
                      "slope": float(slope),
                      "bias_pp": float((d.p_model.mean() - d.y.mean()) * 100)}
    return out


def blend_vs_open(o, weights=np.arange(0.10, 0.351, 0.05)):
    """Logit blend of model with the devigged open; per-weight paired
    gain vs the open alone (game-clustered)."""
    d = o.dropna(subset=["y", "p_model", "p_open"])
    y = d.y.values.astype(float)
    lm = F._logit(np.clip(d.p_model.values, 1e-6, 1 - 1e-6))
    lo_ = F._logit(np.clip(d.p_open.values, 1e-6, 1 - 1e-6))
    ll_o = C.ll_of(d.p_open, y)
    out = {}
    for w in weights:
        pb = 1.0 / (1.0 + np.exp(-(w * lm + (1 - w) * lo_)))
        diff = ll_o - C.ll_of(pb, y)
        mean, se, lo, hi = C.paired(diff, d.game_id.values)
        out[f"{w:.2f}"] = {"gain": mean, "se": se, "lo": lo, "hi": hi}
    return out


def fires(o_ml, panels):
    """Apply the pre-registered firing rule on the ML at-open frame.
    Returns fires with flat-stake return, quarter-Kelly log growth, and
    CLV vs the closing consensus (panels p_cons_ml, home prob)."""
    rows = []
    pan = panels["p_cons_ml"] if "p_cons_ml" in panels else None
    for r in o_ml.itertuples():
        for side in (0, 1):
            p = r.p_model if side == 0 else 1 - r.p_model
            ask = r.ask_0 if side == 0 else r.ask_1
            d = r.dec_0 if side == 0 else r.dec_1
            if not (ASK_LO <= ask <= ASK_HI):
                continue
            if p - ask < EDGE_MIN:
                continue
            win = (r.home_win == 1) if side == 0 else (r.home_win == 0)
            f = 0.25 * (p * d - 1.0) / (d - 1.0)
            f = min(max(f, 0.0), 0.25)
            clv_devig = np.nan
            clv_ask = np.nan
            if pan is not None and r.game_id in pan.index and pd.notna(pan[r.game_id]):
                p_close = pan[r.game_id] if side == 0 else 1 - pan[r.game_id]
                p_open_devig = r.p_open if side == 0 else 1 - r.p_open
                clv_devig = (p_close - p_open_devig) * 100
                clv_ask = (p_close - ask) * 100
            rows.append({"game_id": r.game_id, "season": int(r.season),
                         "date": str(r.date)[:10], "side": "home" if side == 0 else "away",
                         "p_model": p, "ask": ask, "dec": d, "win": bool(win),
                         "ret": (d - 1.0) if win else -1.0,
                         "qk_log": float(np.log(1 + f * (d - 1.0)) if win else np.log(1 - f)),
                         "clv_devig_c": clv_devig, "clv_ask_c": clv_ask})
    return pd.DataFrame(rows)


def fire_reads(fr):
    """ROI with date-clustered SE + quarter-Kelly log growth, pooled
    and per fold; CLV means with game-clustered CIs."""
    out = {}
    for scope, sub in [("pooled", fr), ("2025", fr[fr.season == 2025]),
                       ("2026", fr[fr.season == 2026])]:
        if len(sub) == 0:
            out[scope] = {"fires": 0}
            continue
        roi, se, lo, hi = F.cluster_boot_mean(sub.date.values.astype(str), sub.ret.values, B, SEED)
        e = {"fires": int(len(sub)), "roi": roi, "roi_se_datecl": se, "roi_lo": lo, "roi_hi": hi,
             "z_datecl": float(roi / se) if se > 0 else np.nan,
             "qk_mean_log": float(sub.qk_log.mean()), "qk_total_log": float(sub.qk_log.sum()),
             "win_rate": float(sub.win.mean())}
        for c in ["clv_devig_c", "clv_ask_c"]:
            d = sub.dropna(subset=[c])
            if len(d):
                m, s2, l2, h2 = C.paired(d[c].values, d.game_id.values)
                e[c] = {"n": int(len(d)), "mean": m, "se": s2, "lo": l2, "hi": h2}
        out[scope] = e
    return out
