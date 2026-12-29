"""D2 prep helper: turns the NHL-16 grade outputs into the pack's table shell.

Read-only post-processing. It changes no model and no fit. It reuses the
bootstrap's own logloss, calib_slope and day_bootstrap_ci so the seed and the
resampling are identical to the preregistered grade. It does NOT run the fit.

Inputs (produced by the desktop run of nhl16_bootstrap.py):
  per_game_rows.csv   columns: game_id,date,season_year,home_id,away_id,
                      home_win,x,nohist,p_A0,p_A1,p_A2,beta
  grade.json          optional; if given, the pooled A1-A0 and A2-A1 rows are
                      cross-checked against it.

Usage:
  python D2-nhl16-table-fill.py --rows per_game_rows.csv --grade grade.json \
      --bootstrap-dir <folder holding nhl16_bootstrap.py> \
      --expect-n 4536 --expect-weeks 95

Output: markdown rows in the pack's "Landed grade" format plus a checks block.
Rows marked DESCRIPTIVE are not in the preregistered grade.json.
"""
import argparse
import json
import sys

import pandas as pd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--grade")
    ap.add_argument("--bootstrap-dir", required=True)
    ap.add_argument("--expect-n", type=int)
    ap.add_argument("--expect-weeks", type=int)
    args = ap.parse_args()

    sys.path.insert(0, args.bootstrap_dir)
    import nhl16_bootstrap as nb  # noqa: E402

    df = pd.read_csv(args.rows, parse_dates=["date"]).sort_values("date")
    for arm in ("A0", "A1", "A2"):
        df["ll_" + arm] = nb.logloss(df["home_win"].to_numpy(),
                                     df["p_" + arm].to_numpy())

    def row(label, sub, a, b):
        """paired delta (a - b), CI, bar, slopes a / b."""
        lo, hi = nb.day_bootstrap_ci(sub, "ll_" + a, "ll_" + b)
        d = float((sub["ll_" + a] - sub["ll_" + b]).mean())
        sa = nb.calib_slope(sub["home_win"].to_numpy(),
                            sub["p_" + a].to_numpy())
        sb = nb.calib_slope(sub["home_win"].to_numpy(),
                            sub["p_" + b].to_numpy())
        met = "YES" if hi < 0 else "NO"
        return (f"| {label} | {len(sub)} | {d:+.6f} | [{lo:+.6f}, {hi:+.6f}] "
                f"| {met} | {sa:.4f} / {sb:.4f} |"), d, lo, hi

    lines = []
    out_pooled, d1, lo1, hi1 = row("Covariate vs none, pooled", df, "A1", "A0")
    lines.append(out_pooled)
    for s in (2023, 2024, 2025, 2026):
        sub = df[df["season_year"] == s]
        label = f"Covariate vs none, {s}" + (" partial" if s == 2026 else "")
        if len(sub) == 0:
            lines.append(f"| {label} | 0 | NO ROWS | | | |")
            continue
        lines.append(row(label, sub, "A1", "A0")[0])
    out_b5, d2, lo2, hi2 = row("Borrow 5 variant (posterior mean), pooled "
                               "[paired vs A1, as the bootstrap grades it]",
                               df, "A2", "A1")
    lines.append(out_b5)
    lines.append(row("DESCRIPTIVE, not preregistered: Borrow 5 vs none "
                     "(A2 vs A0), pooled", df, "A2", "A0")[0])

    print("| Row | n games | Paired delta log loss | 95% interval "
          "(day-clustered, 2,000, seed 20261224) | Bar met (entirely below "
          "zero)? | Calibration slope, with / without |")
    print("|---|---|---|---|---|---|")
    print("\n".join(lines))

    # ---- checks
    tue = df["date"] - pd.to_timedelta((df["date"].dt.weekday - 1) % 7,
                                       unit="D")
    weeks = int(tue.dt.normalize().nunique())
    checks = {
        "n_rows": int(len(df)),
        "unique_game_id": int(df["game_id"].nunique()),
        "refit_weeks_with_games": weeks,
        "seasons": {str(k): int(v) for k, v in
                    df.groupby("season_year").size().items()},
        "nohist_games": int(df["nohist"].sum()),
        "mean_ll": {a: float(df["ll_" + a].mean())
                    for a in ("A0", "A1", "A2")},
    }
    ok = checks["n_rows"] == checks["unique_game_id"]
    if args.expect_n is not None:
        ok &= checks["n_rows"] == args.expect_n
    if args.expect_weeks is not None:
        ok &= weeks == args.expect_weeks
    if args.grade:
        g = json.load(open(args.grade))
        a = g["delta_ll_A1_minus_A0"]
        b = g["delta_ll_A2_minus_A1"]
        tol = 1e-9
        same = (abs(a["mean"] - d1) < tol
                and abs(a["ci95_day_clustered"][0] - lo1) < tol
                and abs(a["ci95_day_clustered"][1] - hi1) < tol
                and abs(b["mean"] - d2) < tol
                and abs(b["ci95_day_clustered"][0] - lo2) < tol
                and abs(b["ci95_day_clustered"][1] - hi2) < tol
                and g["n"] == checks["n_rows"])
        checks["matches_grade_json"] = bool(same)
        ok &= same
    checks["all_checks_pass"] = bool(ok)
    print()
    print(json.dumps(checks, indent=1))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
