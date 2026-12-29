"""D1 post-run renderer for the MOD-68 grade run (reads outputs only).

Turns the two files the grade run writes (grade.json, per_game_rows.csv) into
(1) the pack's "Landed grade" table, (2) the pack's "Also record" lines, and
(3) the Q1 statistic sheet (squared error versus RMSE, same resamples).
It computes nothing about the variant that the grade run did not write, and it
does not decide anything: bar_met is the grade script's own mechanical value.

Usage (desktop or Mac, after the grade run):
  python d1_mod68_fill_table.py --out OUT_DIR [--inputs IN_DIR]
    OUT_DIR holds grade.json and per_game_rows.csv written by
    mod68_bootstrap.py --local IN_DIR OUT_DIR
    --inputs is optional; with it the vault-fence line is computed.

Resampling mirrors mod68_bootstrap.py day_bootstrap exactly: day clusters,
default_rng(20261224) rebuilt per slice, 2000 resamples, percentile 2.5/97.5.
The dSE interval it recomputes must equal grade.json's delta_se interval; a
mismatch is printed as CHECK-FAIL. ASCII only.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

SEED = 20261224
N_BOOT = 2000
SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26"]
SMALL_SLICE_GAMES = 30  # label only: flags slices too small for a day bootstrap


def fmt(x, nd=4):
    return "n/a" if x is None else ("%." + str(nd) + "f") % x


def fmt_ci(ci, nd=4):
    return "[" + fmt(ci[0], nd) + ", " + fmt(ci[1], nd) + "]"


def resample_stats(sub):
    """Per-slice day-cluster bootstrap of dSE and dRMSE on identical picks."""
    days = sub.groupby("game_date").indices
    keys = list(days.keys())
    sv = sub["se_var"].to_numpy()
    sc = sub["se_comp"].to_numpy()
    sums_v = np.array([sv[days[k]].sum() for k in keys])
    sums_c = np.array([sc[days[k]].sum() for k in keys])
    ns = np.array([len(days[k]) for k in keys], dtype=float)
    rng = np.random.default_rng(SEED)
    pick = rng.integers(0, len(keys), size=(N_BOOT, len(keys)))
    den = ns[pick].sum(axis=1)
    mse_v = sums_v[pick].sum(axis=1) / den
    mse_c = sums_c[pick].sum(axis=1) / den
    d_se = mse_v - mse_c
    d_rmse = np.sqrt(mse_v) - np.sqrt(mse_c)
    return {
        "dse_ci": [float(np.percentile(d_se, 2.5)),
                   float(np.percentile(d_se, 97.5))],
        "drmse_ci": [float(np.percentile(d_rmse, 2.5)),
                     float(np.percentile(d_rmse, 97.5))],
        "n_pos_dse": int((d_se > 0).sum()),
        "n_pos_drmse": int((d_rmse > 0).sum()),
        "n_days": len(keys),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--inputs", default=None)
    a = ap.parse_args()

    g = json.load(open(os.path.join(a.out, "grade.json")))
    ev = pd.read_csv(os.path.join(a.out, "per_game_rows.csv"),
                     parse_dates=["game_date"])
    ev = ev.reset_index(drop=True)
    for c in ("ae_comp", "ae_var", "se_comp", "se_var", "d_ae", "d_se"):
        assert c in ev.columns, "per_game_rows.csv missing " + c
    slices = [s for s in SEASONS if s in g["delta_mae"]] + ["pooled"]

    print("## Landed grade (rendered from grade.json; n per slice from the"
          " run)\n")
    print("| Slice | n games | Paired delta MAE | 95% interval | Paired delta"
          " squared error or RMSE | 95% interval | Season condition ok"
          " (interval not entirely above zero)? |")
    print("|---|---|---|---|---|---|---|")
    for s in slices:
        dm = g["delta_mae"][s]
        ds = g["delta_se"][s]
        label = "Pooled (n = %d)" % dm["n"] if s == "pooled" else s
        if s == "pooled":
            cond = "n/a (pooled MAE must be entirely below zero: %s)" % (
                "yes" if dm["ci95"][1] < 0 else "no")
        else:
            cond = "yes" if not (ds["ci95"][0] > 0) else "NO"
        print("| %s | %d | %s | %s | %s (squared error; RMSE point delta %s)"
              " | %s | %s |" % (
                  label, dm["n"], fmt(dm["mean"]), fmt_ci(dm["ci95"]),
                  fmt(ds["mean"], 3),
                  fmt(g["rmse_by_season"][s]["variant"]
                      - g["rmse_by_season"][s]["comparator"])
                  if s != "pooled" else
                  fmt(g["rmse"]["variant"] - g["rmse"]["comparator"]),
                  fmt_ci(ds["ci95"], 3), cond))
    print("\nGrade script verdict (mechanical, unedited): bar_met = %s;"
          " bar text: %s" % (g["bar_met"], g["bar"]))
    small = [s for s in slices if s != "pooled"
             and g["delta_mae"][s]["n"] < SMALL_SLICE_GAMES]
    if small:
        print("FLAG: slice(s) with fewer than %d games, bar as coded still"
              " includes them (handling is for Neon/Luc, not decided here): "
              "%s" % (SMALL_SLICE_GAMES,
                      ", ".join("%s n=%d" % (s, g["delta_mae"][s]["n"])
                                for s in small)))

    print("\n## Also record\n")
    print("- T1 baseline MAE pooled: %s; RMSE pooled: %s (n = %d)" % (
        fmt(g["mae"]["comparator"]), fmt(g["rmse"]["comparator"]), g["n"]))
    for s in slices:
        if s == "pooled":
            continue
        sub = ev[ev["season"] == s]
        print("- T1 baseline %s: MAE %s, RMSE %s, n = %d" % (
            s, fmt(sub["ae_comp"].mean()),
            fmt(float(np.sqrt(sub["se_comp"].mean()))), len(sub)))
    print("- Variant MAE pooled: %s; variant RMSE pooled: %s" % (
        fmt(g["mae"]["variant"]), fmt(g["rmse"]["variant"])))
    print("- Games excluded by the input guards:", json.dumps(g["excluded"]))
    iv = g.get("inputs_resolved") or []
    if iv:
        print("- Manifest input vintage (GCS generations): %d objects"
              % len(iv))
    else:
        print("- Manifest input vintage: grade.json inputs_resolved is EMPTY"
              " (--local mode does not query GCS). Use the sha256 values the"
              " preflight verified (d1_mod68_preflight.py).")
    dates = pd.to_datetime(ev["game_date"])
    tue = dates - pd.to_timedelta((dates.dt.day_of_week - 1) % 7, unit="D")
    print("- Refit weeks (distinct Tuesday anchors among graded games): %d;"
          " first %s, last %s. The script has no skipped-week counter; a"
          " refit happens at the first frame game of each anchor week."
          % (tue.nunique(), tue.min().date(), tue.max().date()))
    if a.inputs:
        vault = set(json.load(open(os.path.join(a.inputs,
                                                "vault_game_ids.json"))))
        print("- Vault fence: %d vault ids; graded games that are vault ids:"
              " %d" % (len(vault), len(set(ev["game_id"]) & vault)))
    else:
        print("- Vault fence: pass --inputs to compute")
    print("- Direction versus the VM smoke check: NOT PRODUCED by this run;"
          " the VM owner must supply the smoke numbers. UNPROVEN until then.")

    print("\n## Q1 statistic sheet (same resamples; frame = graded games"
          " above)\n")
    print("| Slice | n games | n game-days | dSE mean | dSE 95% CI | RMSE"
          " variant minus T1 | dRMSE 95% CI | dSE CI entirely above 0 | dRMSE"
          " CI entirely above 0 | resamples with delta > 0 (dSE / dRMSE) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    disagree = []
    for s in slices:
        sub = ev if s == "pooled" else ev[ev["season"] == s]
        sub = sub.reset_index(drop=True)
        r = resample_stats(sub)
        dse_mean = float(sub["se_var"].mean() - sub["se_comp"].mean())
        rmse_d = float(np.sqrt(sub["se_var"].mean())
                       - np.sqrt(sub["se_comp"].mean()))
        gci = g["delta_se"][s]["ci95"]
        if (abs(gci[0] - r["dse_ci"][0]) > 1e-9
                or abs(gci[1] - r["dse_ci"][1]) > 1e-9):
            print("CHECK-FAIL: recomputed dSE CI differs from grade.json for "
                  + s + ": " + str(r["dse_ci"]) + " vs " + str(gci))
        up_se = r["dse_ci"][0] > 0
        up_rm = r["drmse_ci"][0] > 0
        if up_se != up_rm:
            disagree.append(s)
        print("| %s | %d | %d | %s | %s | %s | %s | %s | %s | %d / %d |" % (
            s, len(sub), r["n_days"], fmt(dse_mean, 3),
            fmt_ci(r["dse_ci"], 3), fmt(rmse_d), fmt_ci(r["drmse_ci"]),
            "yes" if up_se else "no", "yes" if up_rm else "no",
            r["n_pos_dse"], r["n_pos_drmse"]))
    print("\nSlices where the two statistics disagree on 'entirely above"
          " zero': " + (", ".join(disagree) if disagree else "none"))
    print("Per-resample signs of dSE and dRMSE are identical by construction"
          " (same resample, sqrt is monotone), so a disagreement can occur"
          " only when exactly 50 of 2000 resamples are non-positive"
          " (percentile interpolation knife edge).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
