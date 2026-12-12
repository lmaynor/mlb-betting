"""Model fitting and Monte Carlo PMF prediction for OPS-185 (NBA Rebounds + Assists)."""

import os
import zlib
from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import poisson

import config

PACE_SD = 4.8
PACE_MIN = 70.0
MIN_CLIP_MAX = 53.0
PMF_BINS = 62  # integer 0..60 plus 61+ tail bucket


def _season_index(season: object) -> int:
    """Deterministic integer index for season string (e.g. '2025-26' -> 3)."""
    if season is None or (isinstance(season, float) and np.isnan(season)):
        return 3
    s = str(season).strip()
    if len(s) >= 4 and s[:4].isdigit():
        return int(s[:4]) - 2022
    return 3


def game_rng(game_id: object, season_index: int = 3) -> np.random.Generator:
    """Seed per-game RNG matching sibling sim convention."""
    try:
        gid_int = int(game_id)
    except (TypeError, ValueError):
        gid_int = zlib.crc32(str(game_id).encode("utf-8"))
    seed = (gid_int * 1000003 + int(season_index) * 7919) % (2**31)
    return np.random.default_rng(seed)


def _pos_group_map(person_map_path: str = config.PERSON_MAP_PATH) -> Dict[int, str]:
    pm = pd.read_parquet(person_map_path, columns=["person_id", "position"])
    return {
        int(r.person_id): (str(r.position)[0] if pd.notna(r.position) and len(str(r.position)) > 0 else "F")
        for r in pm.itertuples(index=False)
    }


def build_fit_frame(
    priors_path: str = config.PRIORS_V2_PATH,
    t2_path: str = config.T2_MIXTURE_PATH,
    t1_path: str = config.T1_GAME_PRIORS_PATH,
    outcomes_path: str = config.OUTCOMES_PATH,
    person_map_path: str = config.PERSON_MAP_PATH,
) -> pd.DataFrame:
    """Build the 2022-25 regular-season fit frame from banked priors, T2, T1, and outcomes."""
    lo, hi = config.FIT_WINDOW

    pri = pd.read_parquet(
        priors_path,
        columns=["game_id", "person_id", "team_id", "game_date", "season", "reb36_mu", "ast36_mu"],
    )
    pri["game_date_str"] = pd.to_datetime(pri["game_date"]).dt.strftime("%Y-%m-%d")
    pri = pri[(pri["game_date_str"] >= lo) & (pri["game_date_str"] <= hi)].copy()

    t2 = pd.read_parquet(
        t2_path,
        columns=[
            "game_id",
            "person_id",
            "w_competitive",
            "w_blowout",
            "w_ot",
            "mu_comp",
            "sd_comp",
            "mu_blow",
            "sd_blow",
            "mu_ot",
            "sd_ot",
            "p_foul",
            "exp_minutes",
            "role_starter",
            "season_type",
        ],
    )
    t2 = t2[t2["season_type"] == "regular_season"].copy()

    t1 = pd.read_parquet(
        t1_path,
        columns=["game_id", "team_id", "pace_g", "pts_pred", "margin_mean", "season_type"],
    )
    t1 = t1[t1["season_type"] == "regular_season"].drop(columns=["season_type"]).rename(
        columns={"pace_g": "t1_pace", "pts_pred": "t1_pts"}
    )

    oc = pd.read_parquet(
        outcomes_path,
        columns=["game_id", "person_id", "reb", "ast", "minutes", "started", "season_type"],
    )
    oc = oc[oc["season_type"] == "regular_season"].drop(columns=["season_type"]).rename(
        columns={"minutes": "realized_minutes"}
    )

    df = pri.merge(t2, on=["game_id", "person_id"], how="inner")
    df = df.merge(t1, on=["game_id", "team_id"], how="inner")
    df = df.merge(oc, on=["game_id", "person_id"], how="inner")

    pos_of = _pos_group_map(person_map_path)
    df["pos_group"] = df["person_id"].map(lambda p: pos_of.get(int(p), "F"))
    df["reb"] = df["reb"].astype(float)
    df["ast"] = df["ast"].astype(float)
    df["ra"] = df["reb"] + df["ast"]
    df["is_starter"] = df["role_starter"].fillna(False).astype(bool)
    df["game_date"] = df["game_date_str"]
    df = df.drop(columns=["game_date_str"])
    df = df.sort_values(["game_date", "game_id", "team_id", "person_id"]).reset_index(drop=True)
    return df


def build_eval_frame(
    path_frame: str = config.FRAME_2526_PATH,
    path_t2: str = config.T2_2526_PATH,
    t1_path: str = config.T1_GAME_PRIORS_PATH,
    outcomes_path: str = config.OUTCOMES_PATH,
) -> pd.DataFrame:
    """Build 2025-26 dev/holdout evaluation frame from pregame-pool frame + T2 + outcomes."""
    frame = pd.read_parquet(path_frame)
    t2 = pd.read_parquet(
        path_t2,
        columns=[
            "game_id",
            "person_id",
            "w_competitive",
            "w_blowout",
            "w_ot",
            "p_2ot_given_ot",
            "mu_comp",
            "sd_comp",
            "mu_blow",
            "sd_blow",
            "mu_ot",
            "sd_ot",
            "p_foul",
            "mu_foul",
            "sd_foul",
        ],
    )
    t1 = pd.read_parquet(
        t1_path,
        columns=["game_id", "team_id", "margin_mean", "season_type"],
    )
    t1 = t1[t1["season_type"] == "regular_season"].drop(columns=["season_type"])

    oc = pd.read_parquet(
        outcomes_path,
        columns=["game_id", "person_id", "reb", "ast", "minutes", "started", "season_type"],
    )
    oc = oc[oc["season_type"] == "regular_season"].drop(columns=["season_type"]).rename(
        columns={"minutes": "realized_minutes"}
    )

    df = frame.merge(t2, on=["game_id", "person_id"], how="inner")
    df = df.merge(t1, on=["game_id", "team_id"], how="left")
    df = df.merge(oc, on=["game_id", "person_id"], how="left")

    dnp_mask = df["reb"].isna() | df["ast"].isna()
    df["dnp"] = dnp_mask.astype(bool)
    df["reb"] = df["reb"].fillna(0.0).astype(float)
    df["ast"] = df["ast"].fillna(0.0).astype(float)
    df["ra"] = df["reb"] + df["ast"]
    df["realized_minutes"] = df["realized_minutes"].fillna(0.0).astype(float)
    df["started"] = df["started"].fillna(False).astype(bool)

    # Pregame starter proxy (frame_new_2526 'usual' is team rolling pts_pred, not starter flag)
    df["is_starter"] = (
        df.groupby(["game_id", "team_id"])["exp_minutes"]
        .rank(method="first", ascending=False)
        <= 5
    )
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d")
    df = df.sort_values(["game_date", "game_id", "team_id", "person_id"]).reset_index(drop=True)
    return df


def _gauss_hermite_normal(n: int) -> Tuple[np.ndarray, np.ndarray]:
    """Return standard normal quadrature (z_nodes, weights summing to 1)."""
    t, w = np.polynomial.hermite.hermgauss(n)
    return np.sqrt(2.0) * t, w / np.sqrt(np.pi)


_Z_MIN, _W_MIN = _gauss_hermite_normal(5)
_Z_PACE, _W_PACE = _gauss_hermite_normal(3)
_W_MP = (_W_MIN[:, None] * _W_PACE[None, :]).ravel()  # (15,)


def _chunk_quadrature_nodes(
    df_chunk: pd.DataFrame,
    rate36: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    """Build (N, 45) uncalibrated base lambda nodes and (N, 45) normalized weights."""
    n = len(df_chunk)
    w_reg = np.column_stack(
        [
            df_chunk["w_competitive"].to_numpy(dtype=float),
            df_chunk["w_blowout"].to_numpy(dtype=float),
            df_chunk["w_ot"].to_numpy(dtype=float),
        ]
    )
    w_sum = np.maximum(w_reg.sum(axis=1, keepdims=True), 1e-12)
    w_reg = np.maximum(w_reg, 0.0) / w_sum

    t1_pace = df_chunk["t1_pace"].to_numpy(dtype=float)
    pace_safe = np.maximum(t1_pace, 1.0)
    pace_nodes = np.maximum(t1_pace[:, None] + PACE_SD * _Z_PACE[None, :], PACE_MIN)  # (N, 3)
    env_nodes = pace_nodes / pace_safe[:, None]  # (N, 3)

    mu_cols = ("mu_comp", "mu_blow", "mu_ot")
    sd_cols = ("sd_comp", "sd_blow", "sd_ot")

    lam_parts = []
    w_parts = []
    for r_idx, (mc, sc) in enumerate(zip(mu_cols, sd_cols)):
        mu = df_chunk[mc].to_numpy(dtype=float)[:, None]
        sd = np.maximum(df_chunk[sc].to_numpy(dtype=float), 0.0)[:, None]
        m_nodes = np.clip(mu + sd * _Z_MIN[None, :], 0.0, MIN_CLIP_MAX)  # (N, 5)
        # (N, 5, 3) -> (N, 15)
        lam_r = (
            rate36[:, None, None]
            * (m_nodes[:, :, None] / 36.0)
            * env_nodes[:, None, :]
        ).reshape(n, 15)
        w_r = w_reg[:, r_idx : r_idx + 1] * _W_MP[None, :]  # (N, 15)
        lam_parts.append(lam_r)
        w_parts.append(w_r)

    base_lam = np.hstack(lam_parts)  # (N, 45)
    weights = np.hstack(w_parts)  # (N, 45)
    return base_lam, weights


def nb_mixture_loglik(
    df: pd.DataFrame,
    y_col: str,
    rate_col: str,
    calib: float,
    r: float,
    chunk_size: int = 4000,
) -> float:
    """Compute mixture-marginalized Negative Binomial log-likelihood via 45-node quadrature."""
    if calib <= 0.0 or r <= 0.0:
        return -np.inf

    total_ll = 0.0
    n_total = len(df)
    log_r = np.log(r)
    gammaln_r = gammaln(r)

    for start in range(0, n_total, chunk_size):
        chunk = df.iloc[start : start + chunk_size]
        y = chunk[y_col].to_numpy(dtype=float)
        rate36 = np.maximum(chunk[rate_col].to_numpy(dtype=float), 0.0)
        base_lam, weights = _chunk_quadrature_nodes(chunk, rate36)
        lam = np.maximum(calib * base_lam, 1e-9)

        const = (gammaln(y + r) - gammaln_r - gammaln(y + 1.0) + r * log_r)[:, None]
        log_nb = const + y[:, None] * np.log(lam) - (y[:, None] + r) * np.log(r + lam)
        with np.errstate(divide="ignore"):
            log_w = np.where(weights > 0.0, np.log(weights), -np.inf)
        log_terms = log_w + log_nb
        max_term = np.max(log_terms, axis=1, keepdims=True)
        chunk_ll = max_term[:, 0] + np.log(np.sum(np.exp(log_terms - max_term), axis=1))
        total_ll += float(np.sum(chunk_ll))

    return float(total_ll)


def fit_nb_component(
    df: pd.DataFrame,
    y_col: str,
    rate_col: str,
    chunk_size: int = 4000,
) -> Dict[str, Any]:
    """Fit (calib, r) by maximizing NB mixture log-likelihood using L-BFGS-B."""
    def neg_ll(theta: np.ndarray) -> float:
        calib = float(np.exp(theta[0]))
        r = float(np.exp(theta[1]))
        ll = nb_mixture_loglik(df, y_col, rate_col, calib, r, chunk_size=chunk_size)
        return -ll if np.isfinite(ll) else 1e30

    x0 = np.array([0.0, np.log(10.0)], dtype=float)
    res = minimize(
        neg_ll,
        x0,
        method="L-BFGS-B",
        bounds=[(-3.0, 3.0), (-3.0, 8.0)],
    )
    calib_hat = float(np.exp(res.x[0]))
    r_hat = float(np.exp(res.x[1]))
    return {
        "calib": calib_hat,
        "r": r_hat,
        "loglik": float(-res.fun),
        "success": bool(res.success),
        "n": int(len(df)),
    }


def fit_all_params(fit_df: pd.DataFrame, chunk_size: int = 4000) -> Dict[str, Any]:
    """Fit component (reb, ast) and direct (ra) NB mixture parameters on fit window."""
    work = fit_df.copy()
    if "ra" not in work.columns:
        work["ra"] = work["reb"].astype(float) + work["ast"].astype(float)
    work["rate36_ra"] = work["reb36_mu"].astype(float) + work["ast36_mu"].astype(float)

    reb_fit = fit_nb_component(work, "reb", "reb36_mu", chunk_size=chunk_size)
    ast_fit = fit_nb_component(work, "ast", "ast36_mu", chunk_size=chunk_size)
    direct_fit = fit_nb_component(work, "ra", "rate36_ra", chunk_size=chunk_size)

    return {
        "reb": reb_fit,
        "ast": ast_fit,
        "ra_direct": direct_fit,
        "fit_window": list(config.FIT_WINDOW),
        "n_fit_rows": int(len(work)),
    }


def _draws_to_pmf(draws: np.ndarray) -> np.ndarray:
    """Convert integer count matrix (n_draws, n_players) to (n_players, 62) float32 PMF."""
    n_draws, n_players = draws.shape
    pmf = np.zeros((n_players, PMF_BINS), dtype=np.float32)
    clipped = np.minimum(np.maximum(draws, 0), PMF_BINS - 1)
    inv_n = 1.0 / float(n_draws)
    for j in range(n_players):
        counts = np.bincount(clipped[:, j], minlength=PMF_BINS)
        pmf[j] = (counts * inv_n).astype(np.float32)
    return pmf


def _nb_draws(rng: np.random.Generator, lam: np.ndarray, r: float) -> np.ndarray:
    """Draw Negative Binomial counts with mean lam and dispersion r."""
    p = np.where(lam > 0.0, r / (r + np.maximum(lam, 0.0)), 1.0)
    return rng.negative_binomial(n=r, p=p)


def predict_pmfs(
    frame: pd.DataFrame,
    params: Dict[str, Any],
    n_draws: int = config.N_DRAWS,
    chunk_rows: int = 512,
) -> Dict[str, np.ndarray]:
    """Simulate joint, direct, component, and baseline PMFs on grid 0..60 + 61+."""
    n = len(frame)
    pmf_joint = np.zeros((n, PMF_BINS), dtype=np.float32)
    pmf_direct = np.zeros((n, PMF_BINS), dtype=np.float32)
    pmf_reb = np.zeros((n, PMF_BINS), dtype=np.float32)
    pmf_ast = np.zeros((n, PMF_BINS), dtype=np.float32)

    mean_reb = np.zeros(n, dtype=np.float32)
    mean_ast = np.zeros(n, dtype=np.float32)
    mean_ra_joint = np.zeros(n, dtype=np.float32)
    mean_ra_direct = np.zeros(n, dtype=np.float32)

    calib_r = float(params["reb"]["calib"])
    r_reb = float(params["reb"]["r"])
    calib_a = float(params["ast"]["calib"])
    r_ast = float(params["ast"]["r"])
    calib_ra = float(params["ra_direct"]["calib"])
    r_ra = float(params["ra_direct"]["r"])

    # Assign positional index so outputs align exactly with input frame row order
    work = frame.reset_index(drop=True)
    for gid, grp in work.groupby("game_id", sort=False):
        s_idx = _season_index(grp["season"].iloc[0]) if "season" in grp.columns else 3
        rng = game_rng(gid, s_idx)

        w = np.array(
            [
                float(grp["w_competitive"].iloc[0]),
                float(grp["w_blowout"].iloc[0]),
                float(grp["w_ot"].iloc[0]),
            ],
            dtype=float,
        )
        w = np.maximum(w, 0.0)
        w = w / max(w.sum(), 1e-12)
        regime = rng.choice(3, size=n_draws, p=w)

        t1_pace = float(grp["t1_pace"].iloc[0])
        pace_draw = np.maximum(rng.normal(t1_pace, PACE_SD, size=n_draws), PACE_MIN)
        env = pace_draw / max(t1_pace, 1.0)

        # Chunk player rows within a game if ever > chunk_rows
        pos_indices = grp.index.to_numpy()
        for start in range(0, len(grp), chunk_rows):
            sub = grp.iloc[start : start + chunk_rows]
            sub_idx = pos_indices[start : start + chunk_rows]

            mu_stack = np.vstack(
                [
                    sub["mu_comp"].to_numpy(dtype=float),
                    sub["mu_blow"].to_numpy(dtype=float),
                    sub["mu_ot"].to_numpy(dtype=float),
                ]
            )  # (3, m)
            sd_stack = np.maximum(
                np.vstack(
                    [
                        sub["sd_comp"].to_numpy(dtype=float),
                        sub["sd_blow"].to_numpy(dtype=float),
                        sub["sd_ot"].to_numpy(dtype=float),
                    ]
                ),
                0.0,
            )  # (3, m)

            mu_draw = mu_stack[regime]  # (n_draws, m)
            sd_draw = sd_stack[regime]  # (n_draws, m)
            minutes = np.clip(rng.normal(mu_draw, sd_draw), 0.0, MIN_CLIP_MAX)

            reb36 = np.maximum(sub["reb36_mu"].to_numpy(dtype=float), 0.0)
            ast36 = np.maximum(sub["ast36_mu"].to_numpy(dtype=float), 0.0)
            scale = (minutes / 36.0) * env[:, None]

            lam_reb = calib_r * reb36[None, :] * scale
            lam_ast = calib_a * ast36[None, :] * scale
            lam_dir = calib_ra * (reb36 + ast36)[None, :] * scale

            reb_draws = _nb_draws(rng, lam_reb, r_reb)
            ast_draws = _nb_draws(rng, lam_ast, r_ast)
            ra_joint_draws = reb_draws + ast_draws
            ra_dir_draws = _nb_draws(rng, lam_dir, r_ra)

            pmf_reb[sub_idx] = _draws_to_pmf(reb_draws)
            pmf_ast[sub_idx] = _draws_to_pmf(ast_draws)
            pmf_joint[sub_idx] = _draws_to_pmf(ra_joint_draws)
            pmf_direct[sub_idx] = _draws_to_pmf(ra_dir_draws)

            mean_reb[sub_idx] = reb_draws.mean(axis=0).astype(np.float32)
            mean_ast[sub_idx] = ast_draws.mean(axis=0).astype(np.float32)
            mean_ra_joint[sub_idx] = ra_joint_draws.mean(axis=0).astype(np.float32)
            mean_ra_direct[sub_idx] = ra_dir_draws.mean(axis=0).astype(np.float32)

    # Analytic Poisson baseline (no fitted parameters)
    lam_base = np.maximum(
        (work["reb36_mu"].to_numpy(dtype=float) + work["ast36_mu"].to_numpy(dtype=float))
        * np.maximum(work["exp_minutes"].to_numpy(dtype=float), 0.0)
        / 36.0,
        0.0,
    )
    pmf_baseline = np.zeros((n, PMF_BINS), dtype=np.float32)
    k_grid = np.arange(PMF_BINS - 1)[None, :]  # 0..60
    for start in range(0, n, chunk_rows):
        sl = slice(start, start + chunk_rows)
        lam_c = lam_base[sl, None]
        probs = poisson.pmf(k_grid, lam_c)
        tail = np.maximum(0.0, 1.0 - probs.sum(axis=1, keepdims=True))
        pmf_baseline[sl] = np.hstack([probs, tail]).astype(np.float32)

    return {
        "pmf_joint": pmf_joint,
        "pmf_direct": pmf_direct,
        "pmf_baseline": pmf_baseline,
        "pmf_reb": pmf_reb,
        "pmf_ast": pmf_ast,
        "mean_reb": mean_reb,
        "mean_ast": mean_ast,
        "mean_ra_joint": mean_ra_joint,
        "mean_ra_direct": mean_ra_direct,
        "mean_ra_baseline": lam_base.astype(np.float32),
    }
