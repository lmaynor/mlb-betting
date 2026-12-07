"""Hillclimb attempt analysis: paired before/after on the same games.

Compares two graded game-row frames (before = MOD-32 v1, after = the
attempt's configuration) on the folds they share. Reports the target
and guard prongs with paired noise: per-game paired differences for
OT / exact-3, and a 500-resample game-cluster bootstrap for RMSE and
calibration deltas. A prong moves past noise at |delta| > 2 * SE.

    python -m nfl.drive_sim_v2.hillclimb_compare BEFORE.parquet AFTER.parquet
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "workspace" / "mlb-betting-main"))
from nfl.drive_sim.grade import ece_slope_bias  # noqa: E402

FOLDS = (2021, 2022, 2023, 2024)


def _cond(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["ml_p"] = df["p_win"] / (1 - df["p_tie"])
    df["ml_y"] = (df["margin_actual"] > 0).astype(float)
    df["sp_p"] = df["p_cover"] / (1 - df["p_push_spread"])
    df["sp_y"] = (df["margin_actual"] > -df["spread_line"]).astype(float)
    df["to_p"] = df["p_over"] / (1 - df["p_push_total"])
    df["to_y"] = (df["total_actual"] > df["total_line"]).astype(float)
    return df


def _metrics(df: pd.DataFrame) -> dict:
    out = {
        "margin_rmse": float(np.sqrt(np.mean(
            (df["e_margin"] - df["margin_actual"]) ** 2))),
        "total_rmse": float(np.sqrt(np.mean(
            (df["e_total"] - df["total_actual"]) ** 2))),
        "ot": float(df["p_ot"].mean()),
        "abs3": float(df["p_abs3"].mean()),
        "abs7": float(df["p_abs7"].mean()),
    }
    ml = df[df["margin_actual"] != 0]
    sp = df[df["margin_actual"] != -df["spread_line"]]
    to = df[df["total_actual"] != df["total_line"]]
    for name, sub, pc, yc in (("ml", ml, "ml_p", "ml_y"),
                              ("spread", sp, "sp_p", "sp_y"),
                              ("total", to, "to_p", "to_y")):
        c = ece_slope_bias(sub[pc].to_numpy(), sub[yc].to_numpy())
        out[f"{name}_ece"] = c["ece"]
        out[f"{name}_slope"] = c["slope"]
        out[f"{name}_bias"] = c["bias_pp"] / 100.0
    return out


def main() -> None:
    before = _cond(pd.read_parquet(sys.argv[1]))
    after = _cond(pd.read_parquet(sys.argv[2]))
    key = ["game_id"]
    b = before[before["season"].isin(FOLDS)].set_index(key)
    a = after[after["season"].isin(FOLDS)].set_index(key)
    common = b.index.intersection(a.index)
    b, a = b.loc[common], a.loc[common]
    print(f"paired games: {len(common)} (folds {FOLDS})")
    mb, ma = _metrics(b.reset_index()), _metrics(a.reset_index())
    # paired per-game deltas for ot / abs3
    paired = {}
    for col in ("p_ot", "p_abs3"):
        d = (a[col] - b[col]).to_numpy()
        paired[col] = (float(d.mean()), float(d.std(ddof=1) / np.sqrt(len(d))))
    # bootstrap for the rest
    rng = np.random.default_rng(20261203)
    n = len(common)
    boots = {k: [] for k in mb}
    idx_all = np.arange(n)
    bb = b.reset_index()
    aa = a.reset_index()
    for _ in range(500):
        ii = rng.choice(idx_all, size=n, replace=True)
        mb_r = _metrics(bb.iloc[ii])
        ma_r = _metrics(aa.iloc[ii])
        for k in mb:
            boots[k].append(ma_r[k] - mb_r[k])
    print(f"{'metric':<14} {'before':>9} {'after':>9} {'delta':>9} {'SE':>8}  verdict")
    for k in mb:
        delta = ma[k] - mb[k]
        if k in ("ot", "abs3"):
            _, se = paired["p_ot" if k == "ot" else "p_abs3"]
        else:
            se = float(np.std(boots[k], ddof=1))
        flag = "PAST NOISE" if abs(delta) > 2 * se else "within noise"
        print(f"{k:<14} {mb[k]:>9.4f} {ma[k]:>9.4f} {delta:>+9.4f} "
              f"{se:>8.4f}  {flag}")


if __name__ == "__main__":
    main()
