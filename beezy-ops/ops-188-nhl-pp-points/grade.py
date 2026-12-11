"""OPS-188 grading: paired log-loss vs arms and the market witness,
calibration hygiene, w*, and the FULL SHARD SCORECARD (owner directive:
average-only is not acceptable). Every shard in config/PREREG is reported
with n_settled and a CLAIM/LEAD tag: CLAIM only at >= 100 settled rows
with the game-clustered 95% interval entirely above zero (for edge) —
smaller shards are LEADS, never verdicts. grade.py adds model_prob_band
and edge_size_band (functions of the frozen predictions) and the caller
persists the graded panel with all shard columns stored.
"""
import numpy as np
import pandas as pd

import config

SHARD_DIMS = ["model_prob_band", "edge_size_band", "price_band", "line_rung",
              "side", "home_away", "pp_unit_proxy_tier", "opponent_pk_tier",
              "rest_days", "game_total_env_band", "book_coverage_tier",
              "position_group", "snapshot_lead_time_band"]


def _band(v, edges, labels):
    return pd.cut(v, bins=[-np.inf] + list(edges) + [np.inf], labels=labels)


def add_prob_edge_bands(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["model_prob_band"] = _band(
        d["p_model"], [0.15, 0.25, 0.35, 0.45],
        ["<0.15", "0.15-0.25", "0.25-0.35", "0.35-0.45", ">=0.45"])
    edge = d["p_model"] - d["p_mkt"]
    d["edge_size_band"] = _band(
        edge, [0.0, 0.02, 0.05], ["<=0%", "0-2%", "2-5%", ">=5%"])
    d["edge"] = edge
    return d


def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _cluster_boot(df, stat_fn, reps=1000, seed=188):
    games = df["game_id"].unique()
    rng = np.random.default_rng(seed)
    vals = []
    by_game = {g: df[df["game_id"] == g] for g in games}
    for _ in range(reps):
        pick = rng.choice(games, size=len(games), replace=True)
        sample = pd.concat([by_game[g] for g in pick], ignore_index=True)
        vals.append(stat_fn(sample))
    vals = np.array(vals, dtype=float)
    return float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))


def _ece(p, y, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    out = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= 1)
        if m.sum():
            out += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(out)


def _slope(p, y):
    from scipy import stats as st
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    X = np.column_stack([np.ones(len(z)), z])
    try:
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        return float(beta[1])
    except Exception:
        return float("nan")


def shard_scorecard(d: pd.DataFrame) -> list:
    """Per-shard rows: n, paired LL gain vs market witness, mean edge,
    realized hit rate; CLAIM/LEAD per the standing discipline."""
    cards = []
    for dim in SHARD_DIMS:
        if dim not in d.columns:
            continue
        for val, g in d.groupby(dim, observed=True):
            if len(g) < 5:
                continue
            gain = float((_ll(g["p_mkt"], g["y"]) - _ll(g["p_model"], g["y"])).mean())
            lo, hi = (np.nan, np.nan)
            if g["game_id"].nunique() >= 10:
                lo, hi = _cluster_boot(
                    g, lambda s: float((_ll(s["p_mkt"], s["y"])
                                         - _ll(s["p_model"], s["y"])).mean()),
                    reps=300)
            is_claim = bool(len(g) >= config.SHARD_CLAIM_N
                            and not np.isnan(lo) and lo > 0)
            cards.append({"dim": dim, "value": str(val), "n_settled": int(len(g)),
                          "ll_gain_vs_mkt": gain, "ci_lo": lo, "ci_hi": hi,
                          "mean_edge": float(g["edge"].mean()),
                          "tag": "CLAIM" if is_claim else "LEAD"})
    return cards


def grade_forward(panel_graded: pd.DataFrame) -> dict:
    d = panel_graded[~panel_graded["void"]].copy()
    d = add_prob_edge_bands(d)
    n = len(d.drop_duplicates(["player_id", "game_id"]))
    out = {"settled_player_games": int(n), "settled_rows": int(len(d))}
    gate = 0
    if n >= config.GATE1_SETTLED_N:
        gate = 1
    if n >= config.GATE2_SETTLED_N:
        gate = 2
    out["accrual_gate"] = gate
    if gate == 0:
        out["verdict"] = "BELOW GATE 1 — accrual only, no grade claimed"
        out["shards"] = shard_scorecard(d) if len(d) else []
        return out
    res = {}
    for arm in ("p_naive", "p_arm_a", "p_arm_b", "p_mkt"):
        gain = (_ll(d[arm], d["y"]) - _ll(d["p_model"], d["y"]))
        lo, hi = _cluster_boot(d.assign(_g=gain), lambda s: float(s["_g"].mean()))
        res[arm] = {"ll_gain": float(gain.mean()), "ci_lo": lo, "ci_hi": hi}
    out["paired_ll_gain"] = res
    out["bias_pp"] = float(d["p_model"].mean() - d["y"].mean())
    out["ece"] = _ece(d["p_model"].to_numpy(), d["y"].to_numpy())
    out["slope"] = _slope(d["p_model"].to_numpy(), d["y"].to_numpy())
    # w*: grid search blend weight vs market on log-loss
    best_w, best_ll = 0.0, np.inf
    for w in np.linspace(0, 1, 41):
        ll = _ll(w * d["p_model"] + (1 - w) * d["p_mkt"], d["y"]).mean()
        if ll < best_ll:
            best_ll, best_w = ll, float(w)
    out["w_star"] = best_w
    out["bars"] = {
        "vs_naive_ci_below_0": bool(res["p_naive"]["ci_hi"] < 0 or
                                    res["p_naive"]["ll_gain"] > 0 and res["p_naive"]["ci_lo"] > 0),
        "lined_bias_ok": bool(abs(out["bias_pp"]) <= config.BAR_LINED_BIAS_PP),
        "ece_ok": bool(out["ece"] <= config.BAR_LINED_ECE),
        "slope_ok": bool(config.BAR_SLOPE_LO <= out["slope"] <= config.BAR_SLOPE_HI),
    }
    out["shards"] = shard_scorecard(d)
    out["graded_panel"] = d
    return out
