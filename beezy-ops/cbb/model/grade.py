"""Grade CBB model v1 predictions.

Two blocks:
1. Accuracy/calibration vs outcomes (all games, no market data).
2. Market grading on the Action Network matched subset — the ONLY place
   odds enter, as the benchmark: paired log loss vs the de-vigged close,
   spread/total CLV on the model-chosen side, flat-bet ROI at closing
   prices, and calibration by probability band.

Usage: grade.py 2022 2023 2024 2025 [--market]
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "..", "benchmark")


def logloss(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def american_to_dec(o):
    o = np.asarray(o, dtype=float)
    return np.where(o > 0, 1 + o / 100.0, 1 + 100.0 / np.abs(o))


def accuracy_block(preds):
    out = {}
    for season, p in preds.groupby("season"):
        y = p["home_win"].astype(float).to_numpy()
        ph = p["p_home_win"].to_numpy()
        rec = {
            "n": int(len(p)),
            "wp_logloss": float(logloss(ph, y).mean()),
            "wp_brier": float(np.mean((ph - y) ** 2)),
            "wp_accuracy": float(np.mean((ph > 0.5) == (y > 0.5))),
            "margin_mae": float(np.abs(p["act_margin"] - p["margin_mean"]).mean()),
            "margin_rmse": float(np.sqrt(np.mean((p["act_margin"] - p["margin_mean"]) ** 2))),
            "total_mae": float(np.abs(p["act_total"] - p["total_mean"]).mean()),
            "total_rmse": float(np.sqrt(np.mean((p["act_total"] - p["total_mean"]) ** 2))),
        }
        late = p[p["game_date"] >= f"{season-1}-12-15"]
        if len(late):
            yl = late["home_win"].astype(float).to_numpy()
            rec["from_dec15"] = {
                "n": int(len(late)),
                "wp_logloss": float(logloss(late["p_home_win"].to_numpy(), yl).mean()),
                "margin_mae": float(np.abs(late["act_margin"] - late["margin_mean"]).mean()),
                "total_mae": float(np.abs(late["act_total"] - late["total_mean"]).mean()),
            }
        out[str(season)] = rec
    return out


def calibration_block(preds, col="p_home_win", ycol="home_win"):
    p = preds.copy()
    p["band"] = pd.cut(p[col], [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0])
    g = p.groupby("band", observed=True).agg(
        n=(ycol, "size"), pred=(col, "mean"), actual=(ycol, "mean"))
    return {str(k): {"n": int(v["n"]), "pred": round(float(v["pred"]), 4),
                     "actual": round(float(v["actual"]), 4)}
            for k, v in g.iterrows() if v["n"] > 0}


def market_block(preds):
    an = pd.read_parquet(os.path.join(BENCH, "an_matched.parquet"))
    m = preds.merge(an, on="game_id", how="inner", suffixes=("", "_an"))
    res = {"n_matched": int(len(m))}
    # --- moneyline: paired log loss vs de-vigged close
    ml = m.dropna(subset=["ml_home", "ml_away"]).copy()
    dec_h = american_to_dec(ml["ml_home"])
    dec_a = american_to_dec(ml["ml_away"])
    raw_h, raw_a = 1 / dec_h, 1 / dec_a
    mkt_p = raw_h / (raw_h + raw_a)
    y = ml["home_win"].astype(float).to_numpy()
    ll_model = logloss(ml["p_home_win"].to_numpy(), y)
    ll_mkt = logloss(np.asarray(mkt_p), y)
    d = ll_mkt - ll_model  # positive = model better
    res["moneyline"] = {
        "n": int(len(ml)),
        "model_logloss": float(ll_model.mean()),
        "close_logloss": float(ll_mkt.mean()),
        "paired_diff_close_minus_model": float(d.mean()),
        "paired_diff_ci95": [float(d.mean() - 1.96 * d.std(ddof=1) / np.sqrt(len(d))),
                             float(d.mean() + 1.96 * d.std(ddof=1) / np.sqrt(len(d)))],
        "calibration_model": calibration_block(ml),
        "calibration_close": calibration_block(ml.assign(p_close=mkt_p), col="p_close"),
    }
    # --- spreads
    sp = m.dropna(subset=["spread_home", "spread_home_price", "spread_away_price"]).copy()
    line = sp["spread_home"].to_numpy()  # points for home (neg = home favored)
    mkt_margin = -line
    p_cover_home = norm.cdf((sp["margin_mean"].to_numpy() + line) / sp["margin_sd"].to_numpy())
    dec_h = american_to_dec(sp["spread_home_price"])
    dec_a = american_to_dec(sp["spread_away_price"])
    raw_h, raw_a = 1 / dec_h, 1 / dec_a
    imp_h = raw_h / (raw_h + raw_a)
    edge_h = p_cover_home - imp_h
    edge_a = (1 - p_cover_home) - (1 - imp_h)
    take_home = edge_h >= edge_a
    edge = np.where(take_home, edge_h, edge_a)
    bet = edge > 0
    act = sp["act_margin"].to_numpy()
    cover_home = act > -line
    push = act == -line
    won = np.where(take_home, cover_home, ~cover_home) & ~push
    lost = ~np.where(take_home, cover_home, ~cover_home) & ~push
    dec_taken = np.where(take_home, dec_h, dec_a)
    profit = np.where(won, dec_taken - 1, np.where(lost, -1.0, 0.0))
    clv = np.where(take_home, sp["margin_mean"].to_numpy() - mkt_margin,
                   mkt_margin - sp["margin_mean"].to_numpy())
    realized_clv = np.where(take_home, act - mkt_margin, mkt_margin - act)
    res["spread"] = _bet_block(bet, profit, clv, push, realized_clv)
    res["spread"]["market_margin_mae"] = float(np.abs(act - mkt_margin).mean())
    res["spread"]["model_margin_mae_subset"] = float(np.abs(act - sp["margin_mean"]).mean())
    # --- totals
    to = m.dropna(subset=["total", "over_price", "under_price"]).copy()
    tline = to["total"].to_numpy()
    p_over = norm.cdf((to["total_mean"].to_numpy() - tline) / to["total_sd"].to_numpy())
    dec_o = american_to_dec(to["over_price"])
    dec_u = american_to_dec(to["under_price"])
    raw_o, raw_u = 1 / dec_o, 1 / dec_u
    imp_o = raw_o / (raw_o + raw_u)
    edge_o = p_over - imp_o
    edge_u = (1 - p_over) - (1 - imp_o)
    take_over = edge_o >= edge_u
    edge_t = np.where(take_over, edge_o, edge_u)
    bet_t = edge_t > 0
    act_t = to["act_total"].to_numpy()
    over_hit = act_t > tline
    push_t = act_t == tline
    won_t = np.where(take_over, over_hit, ~over_hit) & ~push_t
    lost_t = ~np.where(take_over, over_hit, ~over_hit) & ~push_t
    dec_t = np.where(take_over, dec_o, dec_u)
    profit_t = np.where(won_t, dec_t - 1, np.where(lost_t, -1.0, 0.0))
    clv_t = np.where(take_over, to["total_mean"].to_numpy() - tline,
                     tline - to["total_mean"].to_numpy())
    realized_clv_t = np.where(take_over, act_t - tline, tline - act_t)
    res["total"] = _bet_block(bet_t, profit_t, clv_t, push_t, realized_clv_t)
    res["total"]["market_total_mae"] = float(np.abs(act_t - tline).mean())
    res["total"]["model_total_mae_subset"] = float(np.abs(act_t - to["total_mean"]).mean())
    return res


def _bet_block(bet, profit, clv, push, realized_clv=None):
    """clv here is model-minus-close (disagreement, mechanically positive on
    the taken side — reported for the record, NOT a value measure).
    realized_clv is what the taken side beat the closing number by on the
    field — the honest CLV for bets placed at the close."""
    b = bet.astype(bool)
    out = {"n_games": int(len(bet)), "n_bets": int(b.sum()), "pushes_on_bets": int((push & b).sum())}
    if b.sum() > 0:
        pr = profit[b]
        cv = clv[b]
        out.update({
            "roi_per_bet": float(pr.mean()),
            "roi_ci95": [float(pr.mean() - 1.96 * pr.std(ddof=1) / np.sqrt(len(pr))),
                         float(pr.mean() + 1.96 * pr.std(ddof=1) / np.sqrt(len(pr)))] if len(pr) > 1 else None,
            "model_minus_close_points_mean": float(cv.mean()),
            "win_rate_nonpush": float((pr > 0).sum() / max((pr != 0).sum(), 1)),
        })
        if realized_clv is not None:
            rc = realized_clv[b]
            out["realized_clv_points_mean"] = float(rc.mean())
            out["realized_clv_ci95"] = [float(rc.mean() - 1.96 * rc.std(ddof=1) / np.sqrt(len(rc))),
                                        float(rc.mean() + 1.96 * rc.std(ddof=1) / np.sqrt(len(rc)))] if len(rc) > 1 else None
    return out


def residual_diagnostics(preds):
    mr = (preds["act_margin"] - preds["margin_mean"]).to_numpy()
    tr = (preds["act_total"] - preds["total_mean"]).to_numpy()
    diag = {
        "margin_resid_sd": float(np.std(mr)), "total_resid_sd": float(np.std(tr)),
        "margin_resid_skew": float(skew(mr)), "margin_resid_kurtosis": float(kurtosis(mr)),
        "total_resid_skew": float(skew(tr)), "total_resid_kurtosis": float(kurtosis(tr)),
    }
    bands = pd.cut(preds["margin_mean"].abs(), [0, 3, 7, 12, 20, 60])
    g = preds.assign(r=mr).groupby(bands, observed=True)["r"].agg(["size", "std", "mean"])
    diag["margin_resid_sd_by_abs_pred"] = {str(k): {"n": int(v["size"]), "sd": round(float(v["std"]), 2),
                                                    "bias": round(float(v["mean"]), 2)}
                                           for k, v in g.iterrows()}
    return diag


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    seasons = [int(x) for x in args]
    suffix = os.environ.get("CBB_PRED_SUFFIX", "")
    preds = pd.concat([pd.read_parquet(os.path.join(HERE, "predictions", f"preds_{s}{suffix}.parquet"))
                       for s in seasons], ignore_index=True)
    out = {"seasons": seasons, "accuracy": accuracy_block(preds),
           "calibration_pooled": calibration_block(preds),
           "residual_diagnostics": residual_diagnostics(preds)}
    if "--market" in sys.argv:
        out["market"] = market_block(preds)
    tag = "_".join(str(s) for s in seasons) + suffix
    with open(os.path.join(HERE, f"metrics_{tag}.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
