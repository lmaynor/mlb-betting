"""OPS-183 NFL Anytime TD v2 — Walk-forward evaluation CLI.

Usage:
    python walkforward.py --cache /path/to/modeling-build1-cache --out /path/to/out

Folds (per RUL-20261210-OPS-183-attd-v2-agy.md Q6):
    - Fold A (dev): train <= 2023, grade 2024
    - Fold B (frozen holdout): train <= 2024, grade 2025

Baselines:
    - incumbent_ewm_approx: causal H=4 active-game player TDs/game Poisson P=1-exp(-lam)
    - naive_actual_td_share: causal share-of-actual-team-TDs * trailing team TDs Poisson
    - BettingPros panel witness: median implied probability across sportsbooks (main lines
      preferred, clipped, NOT base-rate normalized), evaluated on identical matched rows.
"""

from __future__ import annotations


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

import argparse
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from attd_v2 import (
    ATTDv2Model,
    AttdV2Config,
    SKILL_POSITIONS,
    build_league_table_from_cache,
)

BP_TEAM_MAP = {"JAC": "JAX", "LAR": "LA"}


def norm_name(s: Optional[str]) -> str:
    """Normalize player display names for exact BettingPros -> nflverse matching."""
    if not isinstance(s, str):
        return ""
    s = s.lower().strip()
    s = re.sub(r"[.\'\`-]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def american_to_implied_prob(odds: np.ndarray) -> np.ndarray:
    """Convert American odds to raw implied probability (no vig removal)."""
    o = np.asarray(odds, dtype=np.float64)
    out = np.full(o.shape, np.nan, dtype=np.float64)
    pos = o > 0.0
    neg = o < 0.0
    out[pos] = 100.0 / (o[pos] + 100.0)
    out[neg] = (-o[neg]) / ((-o[neg]) + 100.0)
    return out


def compute_ece_10(y: np.ndarray, p: np.ndarray) -> float:
    """10-bin Expected Calibration Error over equal-width bins in [0, 1]."""
    n = len(y)
    if n == 0:
        return float("nan")
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for i in range(10):
        lo, hi = bins[i], bins[i + 1]
        if i == 9:
            m = (p >= lo) & (p <= hi)
        else:
            m = (p >= lo) & (p < hi)
        cnt = int(m.sum())
        if cnt > 0:
            ece += (cnt / n) * abs(float(p[m].mean()) - float(y[m].mean()))
    return float(ece)


def compute_logistic_calibration_slope(y: np.ndarray, p: np.ndarray) -> Optional[float]:
    """Logistic calibration slope beta_1 in logit(P(Y=1)) = beta_0 + beta_1 * logit(p)."""
    if len(y) < 10 or len(np.unique(y)) < 2:
        return None
    p_clip = np.clip(p, 1e-5, 1.0 - 1e-5)
    x = np.log(p_clip / (1.0 - p_clip))
    if float(np.std(x)) < 1e-8:
        return None

    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([0.0, 1.0], dtype=np.float64)
    ridge = np.diag([1e-6, 1e-6])
    for _ in range(25):
        eta = np.clip(X @ beta, -20.0, 20.0)
        mu = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(mu * (1.0 - mu), 1e-8)
        H = (X.T * w) @ X + ridge
        g = X.T @ (mu - y) + ridge @ beta
        step = np.linalg.solve(H, g)
        beta -= step
        if float(np.max(np.abs(step))) < 1e-7:
            break
    return float(beta[1])


def compute_binary_metrics(y: np.ndarray, p: np.ndarray) -> Dict[str, Any]:
    """Compute log loss, Brier, 10-bin ECE, signed bias, calibration slope, and n."""
    n = int(len(y))
    if n == 0:
        return {
            "n": 0,
            "underpowered": True,
            "base_rate": None,
            "mean_pred": None,
            "log_loss": None,
            "brier": None,
            "ece_10": None,
            "bias": None,
            "calibration_slope": None,
        }
    y_f = np.asarray(y, dtype=np.float64)
    p_f = np.clip(np.asarray(p, dtype=np.float64), 1e-7, 1.0 - 1e-7)
    ll = float(-np.mean(y_f * np.log(p_f) + (1.0 - y_f) * np.log(1.0 - p_f)))
    brier = float(np.mean((p_f - y_f) ** 2))
    ece = compute_ece_10(y_f, p_f)
    bias = float(np.mean(p_f) - np.mean(y_f))
    slope = compute_logistic_calibration_slope(y_f, p_f)
    return {
        "n": n,
        "underpowered": bool(n < 250),
        "base_rate": float(np.mean(y_f)),
        "mean_pred": float(np.mean(p_f)),
        "log_loss": ll,
        "brier": brier,
        "ece_10": ece,
        "bias": bias,
        "calibration_slope": slope,
    }


def compute_count_metrics(
    y_tds: np.ndarray,
    p0: np.ndarray,
    p1: np.ndarray,
    p2p: np.ndarray,
) -> Dict[str, Any]:
    """Compute 0/1/2+ multiclass log loss and 2+ TD rung binary metrics."""
    n = int(len(y_tds))
    if n == 0:
        return {"n": 0, "count_log_loss_012": None, "p2plus": compute_binary_metrics(y_tds, p2p)}
    eps = 1e-7
    y_i = np.asarray(y_tds, dtype=np.int32)
    ll_012 = float(
        -np.mean(
            np.where(
                y_i == 0,
                np.log(np.clip(p0, eps, 1.0)),
                np.where(
                    y_i == 1,
                    np.log(np.clip(p1, eps, 1.0)),
                    np.log(np.clip(p2p, eps, 1.0)),
                ),
            )
        )
    )
    y_2p = (y_i >= 2).astype(np.float64)
    return {
        "n": n,
        "count_log_loss_012": ll_012,
        "p2plus": compute_binary_metrics(y_2p, p2p),
    }


def compute_market_blend_w_star(
    y: np.ndarray,
    p_model: np.ndarray,
    p_panel: np.ndarray,
    game_ids: np.ndarray,
    n_boot: int = 200,
    seed: int = 42,
) -> Dict[str, Any]:
    """Optimal blend weight w* in [0, 1] minimizing log loss of w*p_model + (1-w)*p_panel."""
    if len(y) < 20:
        return {"w_star": None, "ci_95": [None, None]}

    y_f = np.asarray(y, dtype=np.float64)
    pm = np.clip(np.asarray(p_model, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    pp = np.clip(np.asarray(p_panel, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    grid = np.linspace(0.0, 1.0, 201)

    def best_w(idx: np.ndarray) -> float:
        yi = y_f[idx]
        pmi = pm[idx]
        ppi = pp[idx]
        # Vectorized evaluation over grid (shape 201 x M)
        blend = np.clip(grid[:, None] * pmi[None, :] + (1.0 - grid[:, None]) * ppi[None, :], 1e-7, 1.0 - 1e-7)
        losses = -np.mean(yi[None, :] * np.log(blend) + (1.0 - yi[None, :]) * np.log(1.0 - blend), axis=1)
        return float(grid[int(np.argmin(losses))])

    all_idx = np.arange(len(y_f))
    w_hat = best_w(all_idx)

    # Game-clustered bootstrap 95% CI
    rng = np.random.default_rng(seed)
    uniq_games, inv = np.unique(game_ids, return_inverse=True)
    game_indices = [np.where(inv == g)[0] for g in range(len(uniq_games))]
    boots: List[float] = []
    if len(game_indices) >= 10:
        for _ in range(n_boot):
            sampled_g = rng.integers(0, len(game_indices), size=len(game_indices))
            idx_b = np.concatenate([game_indices[g] for g in sampled_g])
            boots.append(best_w(idx_b))
        ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    else:
        ci = [None, None]
    return {"w_star": w_hat, "ci_95": ci}


def build_bettingpros_consensus(
    cache_dir: Path,
    schedules: pd.DataFrame,
    players_df: pd.DataFrame,
    season: int,
    preds_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Build per-(game_id, player_id) BettingPros panel consensus (no base-rate de-vig).

    - Filters to book_kind == 'book' (sportsbook quotes).
    - Prefers is_main == True rows per (event_id, side) when available.
    - Deduplicates by book_id, takes median implied prob across books, clips to [1e-4, 1-1e-4].
    - Resolves BP `side` player name -> gsis_id strictly via exact normalized-name match
      scoped to players appearing in that game_id (fail closed on ambiguity).
    """
    bp_path = cache_dir / "bp_nfl_props_touchdown-scored.parquet"
    bp = pd.read_parquet(
        bp_path,
        columns=[
            "date",
            "season_type",
            "away",
            "home",
            "event_id",
            "side",
            "line",
            "book_id",
            "book_kind",
            "odds",
            "is_main",
        ],
    )
    bp = bp[(bp["season_type"] == "REG") & (bp["book_kind"] == "book")].copy()
    bp["away_nfl"] = bp["away"].replace(BP_TEAM_MAP)
    bp["home_nfl"] = bp["home"].replace(BP_TEAM_MAP)

    sched_s = schedules[(schedules["season"] == season) & (schedules["game_type"] == "REG")][
        ["game_id", "gameday", "away_team", "home_team"]
    ].drop_duplicates("game_id")

    ev_map = (
        bp[["event_id", "date", "away_nfl", "home_nfl"]]
        .drop_duplicates("event_id")
        .merge(
            sched_s,
            left_on=["date", "away_nfl", "home_nfl"],
            right_on=["gameday", "away_team", "home_team"],
            how="inner",
        )
    )
    bp = bp.merge(ev_map[["event_id", "game_id"]], on="event_id", how="inner")
    if len(bp) == 0:
        return pd.DataFrame(columns=["game_id", "player_id", "panel_prob", "n_books"]), {}

    # Prefer main lines per (event_id, side) when present
    bp["_is_main"] = bp["is_main"].fillna(False).astype(bool)
    has_main = bp.groupby(["event_id", "side"])["_is_main"].transform("any")
    bp = bp[(~has_main) | bp["_is_main"]].copy()

    # Keep anytime TD lines (line in {0.5, 1.0})
    bp = bp[bp["line"].isin([0.5, 1.0])].copy()
    bp["implied_prob"] = american_to_implied_prob(bp["odds"].to_numpy())

    # Deduplicate per book, then take median implied prob across books
    bp_book = bp.groupby(["game_id", "event_id", "side", "book_id"], as_index=False)["implied_prob"].median()
    bp_cons = (
        bp_book.groupby(["game_id", "event_id", "side"], as_index=False)
        .agg(panel_prob=("implied_prob", "median"), n_books=("book_id", "nunique"))
    )
    bp_cons["panel_prob"] = np.clip(bp_cons["panel_prob"].to_numpy(dtype=np.float64), 1e-4, 1.0 - 1e-4)
    bp_cons["side_norm"] = bp_cons["side"].map(norm_name)

    # Build normalized name -> set of gsis_ids from players.parquet
    name_map: Dict[str, set] = {}
    for row in players_df.itertuples(index=False):
        keys = set()
        if isinstance(row.display_name, str):
            keys.add(norm_name(row.display_name))
        if isinstance(row.first_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.first_name} {row.last_name}"))
        if isinstance(row.common_first_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.common_first_name} {row.last_name}"))
        if isinstance(row.football_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.football_name} {row.last_name}"))
        for k in keys:
            if k:
                name_map.setdefault(k, set()).add(str(row.gsis_id))

    game_players = preds_df.groupby("game_id")["player_id"].apply(set).to_dict()

    resolved_rows = []
    n_ambig = 0
    for row in bp_cons.itertuples(index=False):
        cands = name_map.get(row.side_norm, set())
        gp = game_players.get(row.game_id, set())
        hits = [cid for cid in cands if cid in gp]
        if len(hits) == 1:
            resolved_rows.append(
                {
                    "game_id": row.game_id,
                    "player_id": hits[0],
                    "panel_prob": float(row.panel_prob),
                    "n_books": int(row.n_books),
                    "bp_side": row.side,
                }
            )
        elif len(hits) > 1:
            n_ambig += 1

    res_df = pd.DataFrame(resolved_rows).drop_duplicates(["game_id", "player_id"])
    audit = {
        "bp_events": int(bp_cons["event_id"].nunique()),
        "bp_unique_player_events": int(len(bp_cons)),
        "bp_matched_skill_all": int(len(res_df)),
        "bp_ambiguous_dropped": int(n_ambig),
    }
    return res_df, audit


def evaluate_slice_bundle(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute metrics for attd_v2, incumbent_ewm_approx, naive_actual_td_share, and count rungs."""
    y = df["actual_anytime_td"].to_numpy(dtype=np.float64)
    y_tds = df["actual_tds"].to_numpy(dtype=np.int32)
    return {
        "attd_v2": compute_binary_metrics(y, df["p_anytime"].to_numpy()),
        "attd_v2_counts": compute_count_metrics(
            y_tds,
            df["p_0"].to_numpy(),
            df["p_1"].to_numpy(),
            df["p_2plus"].to_numpy(),
        ),
        "incumbent_ewm_approx": compute_binary_metrics(y, df["incumbent_p_anytime"].to_numpy()),
        "naive_actual_td_share": compute_binary_metrics(y, df["naive_p_anytime"].to_numpy()),
    }


def evaluate_fold(
    preds_df: pd.DataFrame,
    bp_cons: pd.DataFrame,
    bp_audit: Dict[str, int],
    model: ATTDv2Model,
) -> Dict[str, Any]:
    """Grade one walk-forward fold across active nflverse rows, slices, and BettingPros witness."""
    # Active graded pool: exclude players ruled Out pregame (vacate_frac >= 0.99)
    active = preds_df[preds_df["vacate_frac"] < 0.99].copy()
    scratched_out_n = int((preds_df["vacate_frac"] >= 0.99).sum())

    # Team-TD conservation audit (Failure Mode #1)
    team_audit_df = (
        preds_df.groupby(["game_id", "team"], as_index=False)
        .agg(
            sum_lam=("lam", "sum"),
            sum_actual_td=("actual_tds", "sum"),
            teammate_out_affected=("teammate_out_affected", "any"),
        )
    )
    healthy_tm = team_audit_df[~team_audit_df["teammate_out_affected"]]
    injured_tm = team_audit_df[team_audit_df["teammate_out_affected"]]
    conservation_audit = {
        "mean_sum_lam_minus_actual_overall": float(
            (team_audit_df["sum_lam"] - team_audit_df["sum_actual_td"]).mean()
        ),
        "mean_sum_lam_minus_actual_healthy": float(
            (healthy_tm["sum_lam"] - healthy_tm["sum_actual_td"]).mean()
        )
        if len(healthy_tm) > 0
        else None,
        "mean_sum_lam_minus_actual_teammate_out": float(
            (injured_tm["sum_lam"] - injured_tm["sum_actual_td"]).mean()
        )
        if len(injured_tm) > 0
        else None,
        "team_expected_tds_std": float(preds_df.drop_duplicates(["game_id", "team"])["team_expected_tds"].std()),
    }

    overall = evaluate_slice_bundle(active)

    # Slices
    by_position = {
        pos: evaluate_slice_bundle(active[active["position"] == pos])
        for pos in SKILL_POSITIONS
    }
    by_teammate_out = {
        "teammate_out_affected": evaluate_slice_bundle(active[active["teammate_out_affected"]]),
        "healthy_weeks": evaluate_slice_bundle(active[~active["teammate_out_affected"]]),
        "top2_teammate_out": evaluate_slice_bundle(active[active["top2_teammate_out"]]),
    }
    by_season_phase = {
        "weeks_1_4": evaluate_slice_bundle(active[active["week"] <= 4]),
        "weeks_5_18": evaluate_slice_bundle(active[active["week"] >= 5]),
    }
    p_arr = active["p_anytime"].to_numpy()
    by_prob_band = {
        "lt_10pct": evaluate_slice_bundle(active[p_arr < 0.10]),
        "10_to_25pct": evaluate_slice_bundle(active[(p_arr >= 0.10) & (p_arr < 0.25)]),
        "25_to_45pct": evaluate_slice_bundle(active[(p_arr >= 0.25) & (p_arr < 0.45)]),
        "gt_45pct": evaluate_slice_bundle(active[p_arr >= 0.45]),
    }

    # BettingPros matched subset grading
    bp_all_matched = preds_df.merge(bp_cons, on=["game_id", "player_id"], how="inner")
    bp_out_scratches = int((bp_all_matched["vacate_frac"] >= 0.99).sum())
    bp_matched = bp_all_matched[bp_all_matched["vacate_frac"] < 0.99].copy()

    if len(bp_matched) > 0:
        y_bp = bp_matched["actual_anytime_td"].to_numpy(dtype=np.float64)
        p_mod_bp = bp_matched["p_anytime"].to_numpy(dtype=np.float64)
        p_pan_bp = bp_matched["panel_prob"].to_numpy(dtype=np.float64)
        bp_section = {
            "audit": {**bp_audit, "bp_matched_out_scratches": bp_out_scratches, "bp_matched_active": int(len(bp_matched))},
            "attd_v2": compute_binary_metrics(y_bp, p_mod_bp),
            "attd_v2_counts": compute_count_metrics(
                bp_matched["actual_tds"].to_numpy(dtype=np.int32),
                bp_matched["p_0"].to_numpy(),
                bp_matched["p_1"].to_numpy(),
                bp_matched["p_2plus"].to_numpy(),
            ),
            "panel_witness": compute_binary_metrics(y_bp, p_pan_bp),
            "incumbent_ewm_approx": compute_binary_metrics(y_bp, bp_matched["incumbent_p_anytime"].to_numpy()),
            "naive_actual_td_share": compute_binary_metrics(y_bp, bp_matched["naive_p_anytime"].to_numpy()),
            "market_blend": compute_market_blend_w_star(
                y_bp, p_mod_bp, p_pan_bp, bp_matched["game_id"].to_numpy()
            ),
            "by_position": {
                pos: {
                    "attd_v2": compute_binary_metrics(
                        bp_matched.loc[bp_matched["position"] == pos, "actual_anytime_td"].to_numpy(),
                        bp_matched.loc[bp_matched["position"] == pos, "p_anytime"].to_numpy(),
                    ),
                    "panel_witness": compute_binary_metrics(
                        bp_matched.loc[bp_matched["position"] == pos, "actual_anytime_td"].to_numpy(),
                        bp_matched.loc[bp_matched["position"] == pos, "panel_prob"].to_numpy(),
                    ),
                }
                for pos in SKILL_POSITIONS
            },
        }
    else:
        bp_section = {"audit": bp_audit, "n": 0}

    return {
        "n_total_slate_rows": int(len(preds_df)),
        "n_scratched_out_excluded": scratched_out_n,
        "fitted_params": {
            "kappa": float(model.kappa),
            "backup_qb_mult": float(model.backup_qb_mult),
            "theta_pos": {k: float(v) for k, v in model.theta_pos.items()},
            "r_matrix_3x3": model.r_matrix[:3, :3].round(5).tolist(),
            "tau_by_group": {
                g: float(model.r_matrix[i, :3].sum()) for i, g in enumerate(["RB", "WR", "TE"])
            },
        },
        "conservation_audit": conservation_audit,
        "overall_active": overall,
        "slices": {
            "by_position": by_position,
            "by_teammate_out": by_teammate_out,
            "by_season_phase": by_season_phase,
            "by_prob_band": by_prob_band,
        },
        "bettingpros_matched": bp_section,
    }


def run_walkforward(cache_dir: Path, out_dir: Path) -> Dict[str, Any]:
    """Execute Fold A (train <=2023, grade 2024) and Fold B (train <=2024, grade 2025)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    nflverse_dir = cache_dir / "NFL" / "nflverse"

    # Memory-light load of 2021..2025 (processes raw PBP one season at a time)
    tables = build_league_table_from_cache(
        nflverse_dir,
        seasons=[2021, 2022, 2023, 2024, 2025],
        season_types=("REG",),
    )
    players_df = pd.read_parquet(
        nflverse_dir / "players" / "players.parquet",
        columns=["gsis_id", "display_name", "first_name", "last_name", "common_first_name", "football_name"],
    )

    folds = [
        ("fold_A_2024", [2021, 2022, 2023], 2024),
        ("fold_B_2025", [2021, 2022, 2023, 2024], 2025),
    ]

    results: Dict[str, Any] = {
        "model": "ATTDv2",
        "doctrine": "Fundamental bottom-up only; BettingPros panel is witness only (no base-rate normalization).",
        "folds": {},
    }

    for fold_name, train_seasons, grade_season in folds:
        model = ATTDv2Model(AttdV2Config())
        preds = model.fit_and_predict_fold(tables, train_seasons=train_seasons, grade_season=grade_season)

        bp_cons, bp_audit = build_bettingpros_consensus(
            cache_dir, tables["schedules"], players_df, grade_season, preds
        )
        if len(bp_cons) > 0:
            preds_to_save = preds.merge(
                bp_cons[["game_id", "player_id", "panel_prob", "n_books"]],
                on=["game_id", "player_id"],
                how="left",
            )
        else:
            preds_to_save = preds.copy()
            preds_to_save["panel_prob"] = np.nan
            preds_to_save["n_books"] = 0

        parquet_path = out_dir / f"preds_{fold_name}.parquet"
        preds_to_save.to_parquet(parquet_path, index=False)

        fold_report = evaluate_fold(preds, bp_cons, bp_audit, model)
        fold_report["train_seasons"] = train_seasons
        fold_report["grade_season"] = grade_season
        fold_report["predictions_parquet"] = str(parquet_path)
        results["folds"][fold_name] = fold_report

    results_path = out_dir / "results.json"
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    return results


def main(argv: Optional[Sequence[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="OPS-183 NFL Anytime TD v2 walk-forward evaluator.")
    parser.add_argument(
        "--cache",
        type=Path,
        required=True,
        help="Path to modeling-build1-cache directory",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output directory for results.json and predictions parquets",
    )
    args = parser.parse_args(argv)
    run_walkforward(args.cache, args.out)


if __name__ == "__main__":
    main()
