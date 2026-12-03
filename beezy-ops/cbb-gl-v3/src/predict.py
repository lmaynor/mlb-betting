#!/usr/bin/env python3
"""Prediction from causal states (snapshots.py) for MOD-CBB-GL-v3.

A prediction for a game at cutoff date c uses the state row of the
first game date >= c (states hold games with date strictly before
their row date), so:
  - c = game date  -> the v1/v2 walk-forward discipline (at-close
    convention; reproduces preds_v21a for V3_0),
  - c = ET date of the opening stamp -> strict at-open causality
    (every feature game predates the open's calendar date, hence the
    open timestamp itself for the ~25h median lead).

Blending with the Torvik prior happens here: off_i = (gp_i * adj_i +
k_i * prior_i) / (gp_i + k_i), with k_i = G0 (V3_0 / Rank 1) or the
Rank 2 per-team prior-trust k_prior(i). The four-factor head blends
identically, its priors shifted by the league level gap (lg_x - lg)
so team deviations are preserved and totals stay level-correct.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BEEZY = Path.home() / "workspace/beezy"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs"
sys.path.insert(0, str(BEEZY / "cbb-gl-v2" / "src"))
import common as C  # noqa: E402

_cache = {}


def load_state(season):
    if season in _cache:
        return _cache[season]
    z = np.load(OUT / f"states_{season}.npz")
    meta = json.loads((OUT / "states_meta.json").read_text())[str(season)]
    st = {"z": z, "tix": {int(t): i for i, t in enumerate(z["team_ids"])},
          "dates": z["dates"], "lg": meta["lg"],
          "lg_x": {float(k): v for k, v in meta["lg_x"].items()},
          "fact_lg": meta["fact_lg"]}
    _cache[season] = st
    return st


def _row(st, cutoff_day):
    idx = int(np.searchsorted(st["dates"], cutoff_day, side="left"))
    return min(idx, len(st["dates"]) - 1)


def _blend(adj, gp, k, prior):
    return (gp * adj + k * prior) / (gp + k)


def predict_game(st, home_id, away_id, cutoff_day, k_h=None, k_a=None,
                 g0=3.0, s3=0.80, w_ff=0.0):
    """Returns dict with ex-HCA margin/total for spine and blended head,
    plus state features (gp, pace, factor rates, style shares)."""
    z = st["z"]
    r = _row(st, cutoff_day)
    ih, ia = st["tix"][int(home_id)], st["tix"][int(away_id)]
    gp = z["gp"][r]
    kh = g0 if k_h is None else k_h
    ka = g0 if k_a is None else k_a
    lg = st["lg"]
    out = {}
    for tag, ih_, ia_, k_ in [("h", ih, ia, kh), ("a", ia, ih, ka)]:
        g = gp[ih_]
        out[f"off_{tag}"] = _blend(z["adj_off"][r][ih_], g, k_, z["prior_off"][ih_])
        out[f"def_{tag}"] = _blend(z["adj_def"][r][ih_], g, k_, z["prior_def"][ih_])
        pace_raw = z["pace_sum"][r][ih_] / g if g > 0 else z["prior_pace"][ih_]
        out[f"pace_{tag}"] = (g * pace_raw + k_ * z["prior_pace"][ih_]) / (g + k_)
        out[f"gp_{tag}"] = int(g)
        lgx = st["lg_x"][s3]
        out[f"xoff_{tag}"] = _blend(z[f"xoff_{s3}"][r][ih_], g, k_,
                                    z["prior_off"][ih_] - lg["eff"] + lgx)
        out[f"xdef_{tag}"] = _blend(z[f"xdef_{s3}"][r][ih_], g, k_,
                                    z["prior_def"][ih_] - lg["eff"] + lgx)
        for f in ["tov", "orb", "ftr"]:
            out[f"{f}_o_{tag}"] = _blend(z[f"{f}_o"][r][ih_], g, k_, z[f"fp_{f}_o"][ih_])
            out[f"{f}_d_{tag}"] = _blend(z[f"{f}_d"][r][ih_], g, k_, z[f"fp_{f}_d"][ih_])
        bd, bn = z["bench_den"][r][ih_], z["bench_num"][r][ih_]
        out[f"bench_{tag}"] = bn / bd if bd > 0 else np.nan
        cd, cn = z["cont_den"][r][ih_], z["cont_num"][r][ih_]
        out[f"cont_{tag}"] = cn / cd if cd > 0 else np.nan
        rd, rn = z["r3_den"][r][ih_], z["r3_num"][r][ih_]
        out[f"r3_{tag}"] = rn / rd if rd > 0 else np.nan
    pe = out["pace_h"] * out["pace_a"] / lg["pace"]
    out["poss_exp"] = pe
    out["margin_spine"] = (out["off_h"] + out["def_a"] - out["off_a"] - out["def_h"]) * pe / 100.0
    out["total_spine"] = (out["off_h"] + out["def_a"] + out["off_a"] + out["def_h"]
                          - 2 * lg["eff"]) * pe / 100.0
    lgx = st["lg_x"][s3]
    out["margin_ff"] = (out["xoff_h"] + out["xdef_a"] - out["xoff_a"] - out["xdef_h"]) * pe / 100.0
    out["total_ff"] = (out["xoff_h"] + out["xdef_a"] + out["xoff_a"] + out["xdef_h"]
                       - 2 * lgx) * pe / 100.0
    out["margin_ex"] = (1 - w_ff) * out["margin_spine"] + w_ff * out["margin_ff"]
    out["total_ex"] = (1 - w_ff) * out["total_spine"] + w_ff * out["total_ff"]
    return out


def predict_frame(games, cutoff_dates, **kw):
    """games: frame with season/home_id/away_id. cutoff_dates: array of
    datetime64[D]-convertible dates, one per game. Returns DataFrame of
    predict_game outputs aligned to games.index."""
    rows = []
    by_season = {}
    for (i, g), c in zip(games.iterrows(), cutoff_dates):
        s = int(g.season)
        if s not in by_season:
            by_season[s] = load_state(s)
        cd = np.datetime64(pd.Timestamp(c).date(), "D").astype(np.int64)
        rows.append(predict_game(by_season[s], g.home_id, g.away_id, cd, **kw))
    return pd.DataFrame(rows, index=games.index)
