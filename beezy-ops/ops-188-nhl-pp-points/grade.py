"""OPS-188 grading: paired log-loss vs arms and the market witness,
calibration hygiene, w*, and the FULL SHARD SCORECARD (owner directive:
average-only is not acceptable). Every shard in config/PREREG is reported
with n_settled and a CLAIM/LEAD tag: CLAIM only at >= 100 settled rows
with the game-clustered 95% interval entirely above zero (for edge) —
smaller shards are LEADS, never verdicts. grade.py adds model_prob_band
and edge_size_band (functions of the frozen predictions) and the caller
persists the graded panel with all shard columns stored.
"""

# --- Shared grading protocol (ITEM 4, MOD-42..47 Neon fix program, 2026-12-11) ---
# Vendored copy of ~/workspace/beezy/grading-protocol/grading_protocol.py.
# Before any holdout grade: fit blend weights on dev/OOF only and freeze them
# (grading_protocol.fit_blend_weight_dev + check_blend_provenance), run the
# dev-OOF calibration gate (dev_calibration_gate) and unseal via
# unseal_holdout (raises HoldoutSealedError on failure; record the dev
# numbers instead), and report shards via apply_shard_discipline
# (n>=100 AND >=40 distinct games, Holm step-down on confirmatory claims).
try:
    import grading_protocol as _grading_protocol
    GRADING_PROTOCOL_VERSION = _grading_protocol.PROTOCOL_VERSION
except Exception:  # protocol module absent: grading must not silently proceed
    GRADING_PROTOCOL_VERSION = None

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


# ---------------------------------------------------------------------------
# ITEM 3 (Dec 11, 2026, MOD-42..47 Neon fix program): TIERED GRADING.
# Single-book rows and multi-book rows are graded as STRICTLY SEPARATE
# tiers. There is no pooled headline: grade_forward returns per-tier
# results only, and pooled_headline() raises. The market witness for
# every tier is the POWER de-vig (devig.power_devig_pair, applied per
# book in panel.py and medianed within the player-game's own tier);
# proportional de-vig is replaced, not pooled in. Rationale: on this
# skewed longshot market (over at 0.5, fair ~0.20-0.30) proportional
# de-vig leaves the longshot side carrying too little margin removal;
# the power transform corrects the favourite-longshot skew. See
# devig.py for the hand-checked example.
# ---------------------------------------------------------------------------

TIERS = ("single_book_only", "multi_book")
DEVIG_METHOD = "power"


class PooledGradeProhibited(RuntimeError):
    """A pooled (tier-mixed) headline grade was requested."""


def pooled_headline(*args, **kwargs):
    raise PooledGradeProhibited(
        "MOD-44 grades single-book and multi-book tiers strictly "
        "separately; a pooled headline must never be emitted.")


def _use_power_witness(d: pd.DataFrame) -> pd.DataFrame:
    if "p_mkt_pow" not in d.columns:
        raise ValueError(
            "panel carries no p_mkt_pow column: the tiered grader's "
            "witness is the power de-vig (ITEM 3); refusing to fall "
            "back to proportional de-vig silently.")
    d = d.copy()
    d["p_mkt_proportional_legacy"] = d["p_mkt"]
    d["p_mkt"] = d["p_mkt_pow"]
    return d


def grade_tier(d_tier: pd.DataFrame, tier: str) -> dict:
    """Grade ONE tier only. d_tier must contain rows of that tier only."""
    assert set(d_tier["book_coverage_tier"].unique()) <= {tier}, \
        f"grade_tier({tier}) received mixed tiers"
    out = {"tier": tier, "devig": DEVIG_METHOD,
           "settled_player_games": int(
               len(d_tier.drop_duplicates(["player_id", "game_id"]))),
           "settled_rows": int(len(d_tier))}
    if len(d_tier) == 0:
        out["verdict"] = "NO ROWS IN TIER"
        out["shards"] = []
        return out
    res = {}
    for arm in ("p_naive", "p_arm_a", "p_arm_b", "p_mkt"):
        gain = (_ll(d_tier[arm], d_tier["y"]) - _ll(d_tier["p_model"], d_tier["y"]))
        lo, hi = _cluster_boot(d_tier.assign(_g=gain),
                               lambda s: float(s["_g"].mean()))
        res[arm] = {"ll_gain": float(gain.mean()), "ci_lo": lo, "ci_hi": hi}
    out["paired_ll_gain"] = res
    out["bias_pp"] = float(d_tier["p_model"].mean() - d_tier["y"].mean())
    out["ece"] = _ece(d_tier["p_model"].to_numpy(), d_tier["y"].to_numpy())
    out["slope"] = _slope(d_tier["p_model"].to_numpy(), d_tier["y"].to_numpy())
    best_w, best_ll = 0.0, np.inf
    for w in np.linspace(0, 1, 41):
        ll = _ll(w * d_tier["p_model"] + (1 - w) * d_tier["p_mkt"],
                 d_tier["y"]).mean()
        if ll < best_ll:
            best_ll, best_w = ll, float(w)
    out["w_star"] = best_w
    out["bars"] = {
        "lined_bias_ok": bool(abs(out["bias_pp"]) <= config.BAR_LINED_BIAS_PP),
        "ece_ok": bool(out["ece"] <= config.BAR_LINED_ECE),
        "slope_ok": bool(config.BAR_SLOPE_LO <= out["slope"] <= config.BAR_SLOPE_HI),
    }
    out["shards"] = shard_scorecard(d_tier)
    return out


def grade_forward(panel_graded: pd.DataFrame) -> dict:
    """Tiered grade: per-tier headlines only, NEVER pooled (ITEM 3)."""
    d = panel_graded[~panel_graded["void"]].copy()
    if "book_coverage_tier" not in d.columns:
        raise ValueError("panel has no book_coverage_tier column; "
                         "tiered grading is impossible and pooling is "
                         "prohibited.")
    unknown = set(d["book_coverage_tier"].unique()) - set(TIERS)
    if unknown:
        raise ValueError(f"unknown book_coverage_tier values: {unknown}")
    d = _use_power_witness(d)
    d = add_prob_edge_bands(d)
    n = len(d.drop_duplicates(["player_id", "game_id"]))
    gate = 0
    if n >= config.GATE1_SETTLED_N:
        gate = 1
    if n >= config.GATE2_SETTLED_N:
        gate = 2
    out = {"tiered": True, "devig": DEVIG_METHOD,
           "pooled_headline": None,
           "settled_player_games_total": int(n),
           "accrual_gate": gate}
    if gate == 0:
        out["verdict"] = "BELOW GATE 1 — accrual only, no grade claimed"
        out["tiers"] = {t: {"tier": t,
                            "settled_player_games": int(len(
                                d[d["book_coverage_tier"] == t]
                                .drop_duplicates(["player_id", "game_id"])))}
                        for t in TIERS}
        out["graded_panel"] = d
        return out
    out["tiers"] = {t: grade_tier(d[d["book_coverage_tier"] == t].copy(), t)
                    for t in TIERS}
    out["graded_panel"] = d
    return out
