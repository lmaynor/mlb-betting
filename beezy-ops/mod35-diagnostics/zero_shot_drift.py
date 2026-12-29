#!/usr/bin/env python3
"""Zero-shot regime-drift table for the NHL SOG arms (MOD-34 comb Borrow 1,
carried to MOD-35 by the Dec 28, 2026 rulings).

Read-only diagnostic, banked rows only, 0 arms added, changes no model.
Per the MOD-34 ruling (Question 3, execution rule) it tabulates, for each arm
and each group: predicted vs actual zero-shot rate, mean SOG (predicted vs
actual), pooled bias, and ECE, grouped by (a) season, (b) calendar month
(use it on the 2025-26 outside set for the by-outside-month view), and (c)
decile of the arm's own P(over). The settling reading is the ruling's, not
this script's: concentration in older seasons or early outside months
supports level drift; flat across season and month falsifies it.

Frame (one row per priced player-game, from banked data):
  --date-col     game date (default date)
  --game-col     game id, used for the game-clustered bootstrap (default game_id)
  --target       realized shots on goal (default sog)
  --line-col     the prop line (default line); realized over = sog > line
Arms, repeatable:
  --arm NAME:P_OVER_COL[:P_ZERO_COL[:MU_COL]]
    P_OVER_COL  the arm's P(over) at the row's line (used for bias, ECE, deciles)
    P_ZERO_COL  the arm's P(0 shots) for the player-game (optional)
    MU_COL      the arm's predicted mean SOG (optional)
  --zero-from-over-line L   if an arm has no P_ZERO_COL, use 1 - P(over) on rows
                whose line equals L (use 0.5: P(over 0.5) = P(>=1 shot)). Other
                rows get no predicted zero rate. Whether this is the right
                zero-shot definition for a pooled-isotonic arm (MOD-35 Variant B)
                is an owner decision, see the C2 report.
Season is derived from the date (NHL season label, Aug-Dec belong to the
season that starts that year) unless --season-col names a column.

ECE is the locked v5 Section 6.4 form as quoted in the Dec 28 MOD-35 ruling:
10 equal-count (quantile) bins on p, ECE = sum_k (n_k/n)|mean(y_k)-mean(p_k)|
(the SUM, not the mean; see beezy-ops/mod48-ece-function-fix). Ties in p are
broken by a stable sort so reruns are identical.

Small groups are flagged (n_small) at --min-n rows (default 200), a display
convention only, not a gate. --bootstrap B adds game-clustered 95% intervals
for the zero-shot gap and the bias (seeded, deterministic).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def ece_equal_count(p, y, bins: int = 10) -> float:
    """Locked form: sum over equal-count bins of (n_k/n)*|mean(y_k)-mean(p_k)|."""
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    if len(p) == 0:
        return float("nan")
    o = np.argsort(p, kind="mergesort")
    p, y = p[o], y[o]
    n = len(p)
    tot = 0.0
    for b in np.array_split(np.arange(n), bins):
        if len(b):
            tot += abs(p[b].mean() - y[b].mean()) * len(b) / n
    return float(tot)


def nhl_season(dates: pd.Series) -> pd.Series:
    d = pd.to_datetime(dates)
    start = np.where(d.dt.month >= 8, d.dt.year, d.dt.year - 1)
    return pd.Series([f"{s}-{(s + 1) % 100:02d}" for s in start],
                     index=dates.index)


def _boot_ci(df: pd.DataFrame, game_col: str, num_cols: tuple, fn, B: int,
             seed: int):
    """Game-clustered bootstrap of fn(sums) where sums are per-game totals of
    num_cols (plus row count). Returns (lo, hi) or (nan, nan)."""
    if B <= 0 or df[game_col].nunique() < 2:
        return float("nan"), float("nan")
    g = df.groupby(game_col)[list(num_cols)].sum()
    g["n"] = df.groupby(game_col).size()
    arr = g.to_numpy(float)
    rng = np.random.default_rng(seed)
    k = len(arr)
    vals = np.empty(B)
    for i in range(B):
        s = arr[rng.integers(0, k, k)].sum(axis=0)
        vals[i] = fn(s)
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def group_stats(d: pd.DataFrame, a: dict, game_col: str, min_n: int,
                B: int, seed: int) -> dict:
    """Stats for one arm on one group of rows `d` (already filtered)."""
    out = {"n_rows": int(len(d)),
           "n_games": int(d[game_col].nunique()),
           "n_small": bool(len(d) < min_n)}
    po, yo = d[a["p_over"]].astype(float), d["_y_over"].astype(float)
    out["mean_p_over"] = float(po.mean())
    out["actual_over_rate"] = float(yo.mean())
    out["bias_pp"] = float((po.mean() - yo.mean()) * 100.0)
    out["ece"] = ece_equal_count(po, yo)
    out["actual_mean_sog"] = float(d["_sog"].mean())
    if a.get("mu"):
        mm = d[a["mu"]].astype(float)
        out["pred_mean_sog"] = float(mm.mean())
    # zero-shot view: only rows where the arm has a predicted zero rate, so
    # predicted and actual are over the same rows.
    pz = d[a["_pz"]]
    z = d[pz.notna()]
    out["n_rows_zero_view"] = int(len(z))
    if len(z):
        out["pred_zero_rate"] = float(z[a["_pz"]].mean())
        out["actual_zero_rate"] = float((z["_sog"] == 0).mean())
        out["zero_gap_pp"] = float(
            (out["pred_zero_rate"] - out["actual_zero_rate"]) * 100.0)
    else:
        out["pred_zero_rate"] = out["actual_zero_rate"] = None
        out["zero_gap_pp"] = None
    if B > 0:
        dd = d.assign(_po=po, _yo=yo)
        lo, hi = _boot_ci(dd, game_col, ("_po", "_yo"),
                          lambda s: (s[0] - s[1]) / s[2] * 100.0, B, seed)
        out["bias_pp_ci95"] = [lo, hi]
        if len(z):
            zz = z.assign(_pz2=z[a["_pz"]].astype(float),
                          _az=(z["_sog"] == 0).astype(float))
            lo, hi = _boot_ci(zz, game_col, ("_pz2", "_az"),
                              lambda s: (s[0] - s[1]) / s[2] * 100.0, B, seed)
            out["zero_gap_pp_ci95"] = [lo, hi]
    return out


def build_tables(df: pd.DataFrame, arms: list[dict], *, date_col: str,
                 game_col: str, target: str, line_col: str,
                 season_col: str | None, zero_line: float | None,
                 min_n: int = 200, bootstrap: int = 0, seed: int = 20261228
                 ) -> dict:
    d = df.copy()
    d["_sog"] = pd.to_numeric(d[target], errors="coerce")
    d["_line"] = pd.to_numeric(d[line_col], errors="coerce")
    d = d[d["_sog"].notna() & d["_line"].notna()].copy()
    d["_y_over"] = (d["_sog"] > d["_line"]).astype(float)
    d["_season"] = (d[season_col].astype(str) if season_col
                    else nhl_season(d[date_col]))
    d["_month"] = pd.to_datetime(d[date_col]).dt.strftime("%Y-%m")
    tables: dict = {"n_rows_frame": int(len(df)), "n_rows_used": int(len(d)),
                    "date_min": str(pd.to_datetime(d[date_col]).min().date()),
                    "date_max": str(pd.to_datetime(d[date_col]).max().date()),
                    "arms": {}}
    for a in arms:
        a = dict(a)
        need = [a["p_over"]] + ([a["p_zero"]] if a.get("p_zero") else []) + \
               ([a["mu"]] if a.get("mu") else [])
        miss = [c for c in need if c not in d.columns]
        if miss:
            raise KeyError(f"arm {a['name']}: missing columns {miss}")
        dd = d[d[a["p_over"]].notna()].copy()
        if a.get("p_zero"):
            dd["_pz_" + a["name"]] = dd[a["p_zero"]].astype(float)
        elif zero_line is not None:
            ok = np.isclose(dd["_line"], zero_line)
            dd["_pz_" + a["name"]] = np.where(
                ok, 1.0 - dd[a["p_over"]].astype(float), np.nan)
        else:
            dd["_pz_" + a["name"]] = np.nan
        a["_pz"] = "_pz_" + a["name"]
        # deciles of the arm's own P(over), equal-count, stable order
        order = np.argsort(dd[a["p_over"]].to_numpy(float), kind="mergesort")
        dec = np.empty(len(dd), int)
        for i, b in enumerate(np.array_split(np.arange(len(dd)), 10), 1):
            dec[order[b]] = i
        dd["_decile"] = dec
        t: dict = {"pooled": group_stats(dd, a, game_col, min_n, bootstrap,
                                         seed)}
        for key, col in (("by_season", "_season"), ("by_month", "_month"),
                         ("by_decile", "_decile")):
            t[key] = {str(g): group_stats(x, a, game_col, min_n, bootstrap,
                                          seed)
                      for g, x in sorted(dd.groupby(col), key=lambda kv: kv[0])}
        tables["arms"][a["name"]] = t
    return tables


def parse_arm(s: str) -> dict:
    parts = s.split(":")
    if len(parts) < 2 or not parts[0] or not parts[1]:
        raise argparse.ArgumentTypeError(
            "arm must be NAME:P_OVER_COL[:P_ZERO_COL[:MU_COL]]")
    return {"name": parts[0], "p_over": parts[1],
            "p_zero": parts[2] if len(parts) > 2 and parts[2] else None,
            "mu": parts[3] if len(parts) > 3 and parts[3] else None}


def _flat_rows(tables: dict) -> pd.DataFrame:
    rows = []
    for arm, t in tables["arms"].items():
        rows.append({"arm": arm, "view": "pooled", "group": "all",
                     **t["pooled"]})
        for view in ("by_season", "by_month", "by_decile"):
            for g, s in t[view].items():
                rows.append({"arm": arm, "view": view, "group": g, **s})
    out = pd.DataFrame(rows)
    for c in ("bias_pp_ci95", "zero_gap_pp_ci95"):
        if c in out.columns:
            out[c] = out[c].apply(
                lambda v: "" if not isinstance(v, list)
                else f"[{v[0]:.3f}, {v[1]:.3f}]")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--frame", required=True)
    ap.add_argument("--arm", action="append", type=parse_arm, required=True)
    ap.add_argument("--date-col", default="date")
    ap.add_argument("--game-col", default="game_id")
    ap.add_argument("--target", default="sog")
    ap.add_argument("--line-col", default="line")
    ap.add_argument("--season-col", default=None)
    ap.add_argument("--zero-from-over-line", type=float, default=None)
    ap.add_argument("--min-n", type=int, default=200)
    ap.add_argument("--bootstrap", type=int, default=0)
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--out-dir", default=None)
    a = ap.parse_args(argv)
    if not Path(a.frame).exists():
        print(f"input frame not found: {a.frame}", file=sys.stderr)
        return 2
    df = (pd.read_parquet(a.frame) if a.frame.endswith(".parquet")
          else pd.read_csv(a.frame))
    tables = build_tables(df, a.arm, date_col=a.date_col, game_col=a.game_col,
                          target=a.target, line_col=a.line_col,
                          season_col=a.season_col,
                          zero_line=a.zero_from_over_line, min_n=a.min_n,
                          bootstrap=a.bootstrap, seed=a.seed)
    tables["frame"] = a.frame
    flat = _flat_rows(tables)
    if a.out_dir:
        od = Path(a.out_dir)
        od.mkdir(parents=True, exist_ok=True)
        (od / "zero_shot_drift.json").write_text(
            json.dumps(tables, indent=2, default=str) + "\n")
        flat.to_csv(od / "zero_shot_drift.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30,
                           "display.max_rows", 500):
        print(flat.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
