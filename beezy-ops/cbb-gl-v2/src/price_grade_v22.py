#!/usr/bin/env python3
"""Re-grade the surviving v2 config on the BNK-17 closing archive through
the backtest frame (RUL-20261202-F section 4 decision read).

Conventions copied from gl-wave3/price_grade.py: POWER-devig consensus
panels (K >= 3 real books, Consensus-row fallbacks counted), frozen links,
frame paired LL / blend uplift / calibration, median-book and best-book
ROI on +EV fires, D3 phase buckets by min-team games-before
(<= 11 EARLY_NONCONF, 12-25 MID_CONF, > 25 LATE_TOURNEY; SHARD_TAXONOMY
v1.0 as implemented in the v1 grade).

Decision read (ruling section 4): GO for V2_3 iff the surviving config
clears Tier-2 on the priced ML population (ECE < 0.022, slope in
[0.85, 1.15], |bias| < 1.25pp) AND MID_CONF blend uplift vs the closing
consensus is non-negative with bootstrap 95% lower bound > 0. Otherwise
the ruling's kill condition for CBB-GL Month 1-2 is met.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import common as C  # noqa: E402
import grade as G  # noqa: E402

F = C.F
B, SEED = 2000, 7


def make_frame(d, ycol, pcol, ccol, med_o, med_u, best_o, best_u, family, strike):
    return pd.DataFrame({
        "date": pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d"),
        "cluster": d["game_id"].astype(str),
        "season": (d["season"] - 1).astype(int),
        "family": family,
        "entity": "home" if family != "cbb_total" else "over",
        "strike": (strike.astype(float) if strike is not None else np.nan),
        "y": d[ycol].astype(float),
        "p_model": d[pcol].astype(float),
        "p_cons": d[ccol].astype(float),
        "best_over_dec": d[best_o].astype(float),
        "best_under_dec": d[best_u].astype(float),
        "med_over_dec": d[med_o].astype(float),
        "med_under_dec": d[med_u].astype(float),
        # start-year convention, per fold: fold season s fit on seasons < s,
        # whose last season starts in year s-2
        "fit_max_season": (d["season"] - 2).astype(int),
    })


def bet_block(d, p_side, dec_med_home, dec_med_away, dec_best_home, dec_best_away, y_home):
    """Copied from gl-wave3/price_grade.py: fire where model p x price > 1,
    flat 1u, game-clustered bootstrap ROI; plus log growth at w=0.25 blend,
    best price, quarter-Kelly."""
    cl = d["game_id"].astype(str).to_numpy()
    out = {}
    for tag, dh, da in [("med", dec_med_home, dec_med_away), ("best", dec_best_home, dec_best_away)]:
        ids, rets, wins_l = [], [], []
        for i in range(len(d)):
            for side in (0, 1):
                p = p_side[i] if side == 0 else 1 - p_side[i]
                price = dh[i] if side == 0 else da[i]
                if not np.isfinite(price) or not np.isfinite(p):
                    continue
                if p * price > 1.0:
                    win = (y_home[i] == 1) if side == 0 else (y_home[i] == 0)
                    ids.append(cl[i])
                    rets.append(price - 1.0 if win else -1.0)
                    wins_l.append(win)
        if rets:
            r = np.array(rets)
            roi, _, lo, hi = F.cluster_boot_mean(np.array(ids), r, B, SEED)
            out[tag] = {"fires": int(len(r)), "win_rate": float(np.mean(wins_l)),
                        "roi": roi, "roi_lo": lo, "roi_hi": hi}
        else:
            out[tag] = {"fires": 0, "roi": np.nan}
    lg = []
    for i in range(len(d)):
        for side in (0, 1):
            p = p_side[i] if side == 0 else 1 - p_side[i]
            price = dec_best_home[i] if side == 0 else dec_best_away[i]
            if not np.isfinite(price) or not np.isfinite(p):
                continue
            p = np.clip(p, 1e-6, 1 - 1e-6)
            if p * price > 1.0:
                f = 0.25 * (p * price - 1.0) / (price - 1.0)
                win = (y_home[i] == 1) if side == 0 else (y_home[i] == 0)
                lg.append(np.log(1 + f * (price - 1.0)) if win else np.log(1 - f))
    out["loggrowth_rawp"] = ({"fires": int(len(lg)), "mean_log": float(np.mean(lg)),
                              "total_log": float(np.sum(lg))} if lg else {"fires": 0})
    return out


def grade_market(df, kind, ycol, pcol, ccol, med_o, med_u, best_o, best_u,
                 family, strike_col):
    res = {}
    for scope, sub in [("pooled", df), ("2025", df[df.season == 2025]),
                       ("2026", df[df.season == 2026])]:
        sub = sub.dropna(subset=[ccol, ycol]) if kind != "ml" else sub.dropna(subset=[ccol])
        if len(sub) == 0:
            continue
        fr = make_frame(sub, ycol, pcol, ccol, med_o, med_u, best_o, best_u,
                        family, sub[strike_col] if strike_col else None)
        pl = F.paired_ll(fr)
        slope, _ = F.calib_slope_bias(fr["y"].to_numpy(), fr["p_model"].to_numpy())
        bias_pp = float((fr["p_model"].mean() - fr["y"].mean()) * 100)
        res[scope] = {"paired": pl, "slope": float(slope), "bias_pp": bias_pp,
                      "blend": F.blend_uplift(fr)}
        if scope == "pooled":
            res[scope]["bets"] = bet_block(
                sub, sub[pcol].to_numpy(),
                sub[med_o].to_numpy(), sub[med_u].to_numpy(),
                sub[best_o].to_numpy(), sub[best_u].to_numpy(),
                sub[ycol].to_numpy())
    return res


def d3_bucket(n):
    if pd.isna(n):
        return "UNKNOWN"
    if n <= 11:
        return "EARLY_NONCONF"
    if n <= 25:
        return "MID_CONF"
    return "LATE_TOURNEY"


def main():
    v22 = json.loads((C.OUT / "v22.json").read_text())
    final_step = v22["final_step"]
    if final_step == "v21a":
        preds = pd.read_parquet(C.OUT / "preds_v21a.parquet")
        label = "V2_1 config A (uniform h_0; V2_2 killed at S1, chain never started)"
    else:
        preds = pd.read_parquet(C.OUT / "preds_v22_final.parquet")
        label = f"V2_2 surviving chain (last surviving step: {final_step})"
    print("grading:", label, flush=True)
    panels = C.build_panels()
    df = G.priced_join(preds, panels)
    df["min_games_before"] = np.minimum(df.gp_h, df.gp_a)
    df["d3"] = df.min_games_before.map(d3_bucket)

    out = {"label": label, "final_step": final_step}
    out["ml"] = grade_market(df, "ml", "home_win", "p_model_ml", "p_cons_ml",
                             "ml_med_h", "ml_med_a", "ml_best_h", "ml_best_a",
                             "cbb_ml", None)
    out["spread"] = grade_market(df, "spread", "y_sp", "p_model_sp", "p_cons_sp",
                                 "sp_med_h", "sp_med_a", "sp_best_h", "sp_best_a",
                                 "cbb_spread", "cons_spread")
    out["total"] = grade_market(df, "total", "y_to", "p_model_to", "p_cons_to",
                                "to_med_o", "to_med_u", "to_best_o", "to_best_u",
                                "cbb_total", "cons_total")

    # D3 decision read on ML
    shards = {}
    for shard, sub in df.groupby("d3"):
        sub = sub.dropna(subset=["p_cons_ml"])
        fr = make_frame(sub, "home_win", "p_model_ml", "p_cons_ml",
                        "ml_med_h", "ml_med_a", "ml_best_h", "ml_best_a",
                        "cbb_ml", None)
        shards[shard] = {"n": int(len(sub)), "paired": F.paired_ll(fr),
                         "blend": F.blend_uplift(fr)}
    out["d3_ml"] = shards

    pooled_ml = out["ml"]["pooled"]
    tier2 = {"ece": pooled_ml["paired"]["ece_model"],
             "slope": pooled_ml["slope"], "bias_pp": pooled_ml["bias_pp"]}
    tier2["clear"] = bool(tier2["ece"] < 0.022 and 0.85 <= tier2["slope"] <= 1.15
                          and abs(tier2["bias_pp"]) < 1.25)
    out["tier2"] = tier2
    mid = shards.get("MID_CONF", {}).get("blend", {}).get("best", {})
    mid_ok = bool(mid.get("gain", -1) >= 0 and mid.get("ci_lo", -1) > 0)
    out["decision"] = {
        "tier2_clear": tier2["clear"],
        "mid_conf_blend_best": mid,
        "mid_conf_blend_ok": mid_ok,
        "go_v2_3": bool(tier2["clear"] and mid_ok),
    }
    for m in ["ml", "spread", "total"]:
        p = out[m]["pooled"]["paired"]
        print(f"{m}: n={p['n']} paired gain {p['gain']:+.4f} (SE {p['paired_SE']:.4f}) "
              f"ECE {p['ece_model']:.4f} slope {out[m]['pooled']['slope']:.3f} "
              f"bias {out[m]['pooled']['bias_pp']:+.2f}pp blend best w={out[m]['pooled']['blend']['best']['w']} "
              f"gain {out[m]['pooled']['blend']['best']['gain']:+.4f} LB {out[m]['pooled']['blend']['best']['ci_lo']:+.4f}",
              flush=True)
    for s, r in shards.items():
        b = r["blend"]["best"]
        print(f"D3 {s}: n={r['n']} paired {r['paired']['gain']:+.4f} blend best w={b['w']} "
              f"gain {b['gain']:+.4f} [{b['ci_lo']:+.4f}, {b['ci_hi']:+.4f}]", flush=True)
    print("Tier-2:", tier2, flush=True)
    print("DECISION:", out["decision"], flush=True)
    (C.OUT / "price_grade_v22.json").write_text(json.dumps(out, indent=1, default=float))
    print("wrote price_grade_v22.json", flush=True)


if __name__ == "__main__":
    main()
