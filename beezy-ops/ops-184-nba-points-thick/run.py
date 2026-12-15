"""Staged pipeline runner for OPS-184 NBA Points thick model.

Stages (--stage):
    assemble   -- Build causal hoopR features, join panel + incumbent, write data/joined_points.parquet.
    diagnostic -- Run pre-fit location diagnostic on fit/dev, write outputs/diagnostic.json.
    fit        -- Fit PointsModel and ComponentModel on fit window, settle fork on dev, lock config.
    grade      -- Score locked winner on dev and holdout paired sets, write grade.json + parquet.
    all        -- Run assemble -> diagnostic -> fit -> grade in order.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from diagnostic import run_location_diagnostic  # noqa: E402
from features import build_features  # noqa: E402
from grade import (  # noqa: E402
    STRIKES_DIAG,
    close_witness_metrics,
    grade_predictions,
    log_loss,
    rung_bias_table,
    single_arm_metrics,
)
from model import ComponentModel, PointsModel  # noqa: E402

PANEL_PATH = Path(
    "/home/hatch/workspace/beezy/modeling-build1-cache/joined_nba_props_points.parquet"
)
INCUMBENT_PATH = Path(
    "/home/hatch/workspace/beezy/modeling-build1-cache/preds_fold2_clean_nba_props_points.parquet"
)
DEFAULT_LANE_DIR = Path(os.path.expanduser("~/workspace/beezy/ops-184-nba-points"))

PANEL_COLUMNS: list[str] = [
    "row_id",
    "game_id",
    "native_id",
    "season",
    "g_date",
    "date",
    "open_line",
    "p_close_modal",
    "close_modal_line",
    "actual",
    "is_dnp",
    "is_home",
    "rest_days",
    "is_b2b",
    "own_inj_listed",
    "own_inj_q_or_worse",
    "team_out_count",
    "team_missing_min_l10",
    "has_form",
]
INCUMBENT_COLUMNS: list[str] = ["row_id", "p_calib", "p_glm", "p_lgb", "y_open"]

FIT_SEASONS: tuple[int, ...] = (2021, 2022, 2023, 2024)
DEV_START = "2025-10-21"
DEV_END = "2026-01-31"
HOLDOUT_START = "2026-02-01"
HOLDOUT_END = "2026-04-13"


def get_lane_dir() -> Path:
    """Resolve lane folder from OPS184_LANE env var or default path."""
    raw = os.environ.get("OPS184_LANE")
    if raw:
        return Path(os.path.expanduser(raw))
    return DEFAULT_LANE_DIR


def _joined_path(lane_dir: Path) -> Path:
    return lane_dir / "data" / "joined_points.parquet"


def _diagnostic_path(lane_dir: Path) -> Path:
    return lane_dir / "outputs" / "diagnostic.json"


def _config_path(lane_dir: Path) -> Path:
    return lane_dir / "outputs" / "model_config.json"


def _grade_json_path(lane_dir: Path) -> Path:
    return lane_dir / "outputs" / "grade.json"


def _graded_holdout_path(lane_dir: Path) -> Path:
    return lane_dir / "outputs" / "graded_holdout.parquet"


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=False)


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_fit_df(joined: pd.DataFrame) -> pd.DataFrame:
    """Select fit-window rows (seasons 2021..2024) with valid prior features."""
    mask = (
        joined["season"].isin(FIT_SEASONS)
        & joined["min_mean"].notna()
        & (joined["min_mean"] > 0.0)
        & joined["ppm"].notna()
        & (joined["ppm"] > 0.0)
    )
    return joined.loc[mask].copy()


def get_dev_df(joined: pd.DataFrame) -> pd.DataFrame:
    """Select dev-window rows (2025-10-21..2026-01-31) where features exist or fallbacks apply."""
    g_date = joined["g_date"].astype(str)
    mask = (g_date >= DEV_START) & (g_date <= DEV_END) & joined["actual"].notna()
    return joined.loc[mask].copy()


def get_holdout_df(joined: pd.DataFrame) -> pd.DataFrame:
    """Select holdout-window rows (2026-02-01..2026-04-13) where features exist or fallbacks apply."""
    g_date = joined["g_date"].astype(str)
    mask = (g_date >= HOLDOUT_START) & (g_date <= HOLDOUT_END) & joined["actual"].notna()
    return joined.loc[mask].copy()


def get_paired_grading_df(window_df: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    """Restrict to strict panel-incumbent intersection, exclude pushes, and compute y_eval."""
    paired = window_df.loc[window_df["in_incumbent"].fillna(False).astype(bool)].copy()
    n_total = int(len(paired))
    is_push = paired["actual"] == paired["open_line"]
    n_pushes = int(is_push.sum())
    graded = paired.loc[~is_push].copy()
    graded["y_eval"] = (graded["actual"] > graded["open_line"]).astype(np.int64)
    return graded, n_total, n_pushes


def stage_assemble(lane_dir: Path) -> Path:
    """Build features and join panel + incumbent into data/joined_points.parquet."""
    feats = build_features().drop(columns=["game_date"], errors="ignore")
    panel = pd.read_parquet(PANEL_PATH, columns=PANEL_COLUMNS)
    inc = pd.read_parquet(INCUMBENT_PATH, columns=INCUMBENT_COLUMNS)
    inc["in_incumbent"] = True

    joined = panel.merge(
        feats,
        left_on=["game_id", "native_id"],
        right_on=["game_id", "athlete_id"],
        how="left",
    ).drop(columns=["athlete_id"], errors="ignore")

    joined = joined.merge(inc, on="row_id", how="left")
    joined["in_incumbent"] = joined["in_incumbent"].fillna(False).astype(bool)

    out_path = _joined_path(lane_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joined.to_parquet(out_path, index=False)
    print(f"[assemble] Wrote {len(joined)} rows to {out_path}")
    return out_path


def stage_diagnostic(lane_dir: Path) -> Path:
    """Run pre-fit location diagnostic on fit/dev and save chosen_shift."""
    joined = pd.read_parquet(_joined_path(lane_dir))
    fit_df = get_fit_df(joined)
    dev_df = get_dev_df(joined)
    diag = run_location_diagnostic(fit_df=fit_df, dev_df=dev_df)

    out_path = _diagnostic_path(lane_dir)
    _write_json(out_path, diag)
    print(
        f"[diagnostic] chosen_shift={diag['chosen_shift']:+.2f}, "
        f"k_pool={diag['k_pool']:.2f}, wrote {out_path}"
    )
    return out_path


def stage_fit(lane_dir: Path) -> Path:
    """Fit primary and component fork models on fit window, settle fork on dev, lock config."""
    diag_path = _diagnostic_path(lane_dir)
    if not diag_path.exists():
        raise FileNotFoundError(
            f"Diagnostic output not found at {diag_path}. Run --stage diagnostic first."
        )
    diag = _read_json(diag_path)
    # ITEM 6 (MOD-42..47 Neon fix program, Dec 11, 2026): the +0.50
    # dev-locked shift is REMOVED entirely. The CDF boundary audit found
    # the shift's measured rung-bias removal was partly an artifact of
    # the interpolated-CDF defect (every shifted half-integer strike was
    # overstated by 0.5 * P(Y = line - 0.5)); the diagnostic's chosen
    # shift is recorded in the config for provenance but never applied.
    frozen_shift = 0.0

    joined = pd.read_parquet(_joined_path(lane_dir))
    fit_df = get_fit_df(joined)
    dev_graded, n_dev_total, n_dev_pushes = get_paired_grading_df(get_dev_df(joined))

    primary = PointsModel(shift=frozen_shift).fit(fit_df)
    fork = ComponentModel(shift=frozen_shift).fit(fit_df)

    y_dev = dev_graded["y_eval"].to_numpy(dtype=np.float64)
    lines_dev = dev_graded["open_line"].to_numpy(dtype=np.float64)
    p_primary = primary.prob_over_batch(dev_graded, lines_dev)
    p_fork = fork.prob_over_batch(dev_graded, lines_dev)

    ll_primary = log_loss(y_dev, p_primary)
    ll_fork = log_loss(y_dev, p_fork)
    chosen_arm = "primary" if ll_primary <= ll_fork else "component"

    config = {
        "chosen_arm": chosen_arm,
        "frozen_shift": frozen_shift,
        "diagnostic_chosen_shift_not_applied": float(diag["chosen_shift"]),
        "n_fit_rows": int(len(fit_df)),
        "dev_fork_settlement": {
            "n_total": n_dev_total,
            "n_pushes": n_dev_pushes,
            "n_graded": int(len(dev_graded)),
            "primary": single_arm_metrics(y_dev, p_primary),
            "component": single_arm_metrics(y_dev, p_fork),
        },
        "primary_model": primary.to_dict(),
        "component_model": fork.to_dict(),
    }

    out_path = _config_path(lane_dir)
    _write_json(out_path, config)
    print(
        f"[fit] shift={frozen_shift:+.2f}, dev ll primary={ll_primary:.5f} vs "
        f"component={ll_fork:.5f} -> locked {chosen_arm} at {out_path}"
    )
    return out_path


def _load_locked_model(
    config: dict[str, Any], shift_override: float | None = None
) -> PointsModel | ComponentModel:
    arm = config["chosen_arm"]
    if arm == "primary":
        payload = dict(config["primary_model"])
        if shift_override is not None:
            payload["shift"] = float(shift_override)
        return PointsModel.from_dict(payload)
    if arm == "component":
        payload = dict(config["component_model"])
        if shift_override is not None:
            payload["shift"] = float(shift_override)
        return ComponentModel.from_dict(payload)
    raise ValueError(f"Unknown chosen_arm in config: {arm}")


def _grade_window(
    window_df: pd.DataFrame,
    model: PointsModel | ComponentModel,
    unshifted_model: PointsModel | ComponentModel,
) -> tuple[dict[str, Any], pd.DataFrame, np.ndarray]:
    """Grade open-line predictions, unshifted rung bias, and close-line witness for one window."""
    paired = window_df.loc[window_df["in_incumbent"].fillna(False).astype(bool)].copy()
    graded, n_total, n_pushes = get_paired_grading_df(window_df)

    p_open = model.prob_over_batch(graded, graded["open_line"].to_numpy(dtype=np.float64))
    strikes_served = 1.0 - model.cdf_grid_batch(graded, STRIKES_DIAG)
    report = grade_predictions(graded, p_open, prob_over_strikes=strikes_served)
    report["n_total"] = n_total
    report["n_pushes"] = n_pushes
    report["n_graded"] = int(len(graded))

    strikes_unshifted = 1.0 - unshifted_model.cdf_grid_batch(graded, STRIKES_DIAG)
    report["rung_bias_unshifted"] = rung_bias_table(
        graded["actual"].to_numpy(dtype=np.float64),
        strikes_unshifted,
        strikes=STRIKES_DIAG,
    )

    paired_close = paired.loc[paired["close_modal_line"].notna()].copy()
    p_close = (
        model.prob_over_batch(
            paired_close, paired_close["close_modal_line"].to_numpy(dtype=np.float64)
        )
        if not paired_close.empty
        else np.empty(0, dtype=np.float64)
    )
    report["close_witness"] = close_witness_metrics(paired_close, p_close)
    return report, graded, p_open


def stage_grade(lane_dir: Path) -> Path:
    """Apply locked model config to paired dev and holdout sets and write grading artifacts."""
    config = _read_json(_config_path(lane_dir))
    model = _load_locked_model(config)
    unshifted_model = _load_locked_model(config, shift_override=0.0)
    joined = pd.read_parquet(_joined_path(lane_dir))

    dev_report, _, _ = _grade_window(get_dev_df(joined), model, unshifted_model)
    hold_report, hold_graded, p_hold = _grade_window(
        get_holdout_df(joined), model, unshifted_model
    )

    grade_payload = {
        "chosen_arm": config["chosen_arm"],
        "frozen_shift": config["frozen_shift"],
        "dev": dev_report,
        "holdout": hold_report,
    }
    grade_path = _grade_json_path(lane_dir)
    _write_json(grade_path, grade_payload)

    hold_out_cols = [
        "row_id",
        "game_id",
        "native_id",
        "season",
        "g_date",
        "open_line",
        "p_close_modal",
        "close_modal_line",
        "actual",
        "y_eval",
        "p_calib",
        "p_glm",
        "p_lgb",
        "min_mean",
        "min_sd",
        "ppm",
        "dnp_rate",
        "n_prior",
        "pace_team",
        "opp_conc",
    ]
    keep_cols = [c for c in hold_out_cols if c in hold_graded.columns]
    graded_holdout = hold_graded[keep_cols].copy()
    graded_holdout["p_model"] = p_hold
    hold_parquet_path = _graded_holdout_path(lane_dir)
    hold_parquet_path.parent.mkdir(parents=True, exist_ok=True)
    graded_holdout.to_parquet(hold_parquet_path, index=False)

    print(
        f"[grade] arm={config['chosen_arm']} shift={config['frozen_shift']:+.2f} "
        f"holdout_ll={hold_report['model']['log_loss']:.5f}, wrote {grade_path}"
    )
    return grade_path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="OPS-184 NBA Points thick model pipeline.")
    parser.add_argument(
        "--stage",
        required=True,
        choices=("assemble", "diagnostic", "fit", "grade", "all"),
        help="Pipeline stage to execute.",
    )
    args = parser.parse_args(argv)
    lane_dir = get_lane_dir()

    if args.stage in ("assemble", "all"):
        stage_assemble(lane_dir)
    if args.stage in ("diagnostic", "all"):
        stage_diagnostic(lane_dir)
    if args.stage in ("fit", "all"):
        stage_fit(lane_dir)
    if args.stage in ("grade", "all"):
        stage_grade(lane_dir)


if __name__ == "__main__":
    main()
