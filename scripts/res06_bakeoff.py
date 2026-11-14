#!/usr/bin/env python3
"""
scripts/res06_bakeoff.py -- RES-06 Power (log) vs Prelec bake-off, per
RUL-20261114-res06-v0-review (Argon review of the v0 spike). Evaluation only:
no production defaults change, nothing is routed anywhere.

Spec implemented (from the ruling, rulings 1-3 + defects section):
  * Panel: the spike's frozen skewed LADDER quote panel. The skew mask is frozen
    on each quote's own PROPORTIONAL fair (p_prop <= 0.35 or p_prop >= 0.65), so
    proportional, Power and Prelec are scored on the exact same quote rows (the
    spike's quote path already built the mask this way; this script verifies the
    rebuild reproduces the spike's saved eval rows before scoring anything).
    Eval window: game dates after the fit window (Oct 25) through Nov 14, 2026 --
    the spike window (Oct 26-Nov 12) extended with any banked Nov 13-14 ladder
    snapshots the spike's data path can read. Nov 15 games (priced by Nov 13-14
    snapshots) are unplayed at run time and have no outcomes, so they contribute
    zero evaluable quotes; the script counts and reports them.
  * Candidates: method="log" (parameter-free power devig) vs method="prelec"
    with alpha fit strictly out-of-sample on the fit window (Oct 4-25). The fit
    is re-run on the rebuilt fit set; if it does not reproduce alpha = 0.92 the
    refit value is used and the difference reported.
  * Inference: ALL p-values game-clustered (cluster = game_key): cluster block
    bootstrap (primary) + cluster-robust (CR1) t-test (cross-check). No
    unclustered significance is reported as evidence.
  * Diagnostics for proportional / Power / Prelec, pooled ladders and per-stat:
    log-loss, overall ECE, tail-decile ECE, tail signed bias (y-bar - p-bar),
    and Bar 3(a) signed bias in the p <= 0.20 tail and the [0.20, 0.35] band.
  * Decision rule (ruling 3, applied exactly): Adopt Power if game-clustered
    dLL_power-prelec <= 0 AND Power's clustered p < 0.05 vs proportional AND
    Power clears adjusted Bar 2 at quote level (ECE_overall <= ECE_prop - 0.005;
    ECE_tail <= 0.020; ECE_tail <= ECE_tail_prop - 0.010; tail signed bias
    >= -0.015) AND Power degrades no individual continuous stat (n >= 50) by
    more than +0.003 nats vs proportional. Adopt Prelec only if Power violates
    a calibration or per-stat guardrail that Prelec passes. Otherwise the
    verdict is NO PROMOTION.
  * Adjusted Bar 1 quote-level sample conditions (n >= 1,000 skewed quotes,
    >= 35 game dates) are judged for the record, not relaxed.

Reads the spike's cached panels.parquet / outcomes.parquet (zero new spend).
Writes bakeoff_results.json into the spike data dir.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sstats

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from res06_prelec_spike import DATA_DIR, EVAL_STATS, FIT_END, SKEW_HI, SKEW_LO, _ece, _logloss
from mlb_core.odds.utils import devig_two_way

EVAL_END = "2026-11-14"      # spike window extended through banked Nov 13-14 snapshots
SPIKE_EVAL_END = "2026-11-12"
BOOT_B = 10000
BOOT_SEED = 20261114
CONT_STATS = ("pass_yds", "rec_yds", "receptions", "rush_yds")
SHOW_STATS = CONT_STATS + ("pass_tds",)


# ------------------------------------------------------------------ panel build
def build_quote_rows(panels: pd.DataFrame, outcomes: pd.DataFrame) -> pd.DataFrame:
    """Replicates the spike's quote-level path exactly: units are every
    (game, player, stat, point) in the closing panels (no book-count floor);
    family by modal point; outcome y = actual > point; a quote row is kept iff
    the quoting book's own PROPORTIONAL fair is skewed (frozen mask)."""
    oc = outcomes.set_index(["game_key", "player_norm"])
    out = []
    for (gk, pn, stat), g in panels.groupby(["game_key", "player_norm", "stat"]):
        by_point = g.groupby("point")["book"].nunique()
        modal_point = float(by_point.idxmax())
        try:
            orow = oc.loc[(gk, pn)]
        except KeyError:
            continue
        if isinstance(orow, pd.DataFrame):
            orow = orow.iloc[0]
        for point, pg in g.groupby("point"):
            fam = "main" if float(point) == modal_point and not pg["alt"].any() else "ladder"
            y = int(float(orow[stat]) > float(point))
            for r in pg.drop_duplicates("book").itertuples():
                f_prop, _ = devig_two_way(r.imp_over, r.imp_under, "proportional")
                if SKEW_LO < f_prop < SKEW_HI:
                    continue  # frozen mask on proportional fair: same rows all methods
                out.append({"game_key": gk, "game_date": gk.split(":")[1],
                            "player_norm": pn, "stat": stat, "point": float(point),
                            "family": fam, "book": r.book, "y": y,
                            "imp_over": float(r.imp_over), "imp_under": float(r.imp_under),
                            "fair_proportional": float(f_prop)})
    return pd.DataFrame(out)


def fit_alpha_quotes(d: pd.DataFrame) -> float:
    """Spike's quote-level fit: grid search minimizing fit-window mean log-loss
    of each quote's own Prelec fair."""
    grid = np.arange(0.50, 1.301, 0.005)
    best = (None, np.inf)
    for a in grid:
        lls = [_logloss(float(devig_two_way(r.imp_over, r.imp_under, "prelec",
                                            alpha=float(a))[0]), int(r.y))
               for r in d.itertuples()]
        m = float(np.mean(lls))
        if m < best[1]:
            best = (float(a), m)
    return best[0]


# ------------------------------------------------------------------ diagnostics
def _ece_full(rows: pd.DataFrame, pred_col: str) -> dict:
    """Spike-identical equal-frequency decile ECE, plus signed tail bias.
    Cross-checked against the spike's _ece in main()."""
    d = rows.sort_values(pred_col).reset_index(drop=True)
    d["bin"] = pd.qcut(d.index, 10, labels=False)
    tot = 0.0
    tail = {}
    for b, g in d.groupby("bin"):
        gap = abs(g["y"].mean() - g[pred_col].mean())
        tot += len(g) / len(d) * gap
        if b == 0:
            tail = {"tail_ece": float(gap), "tail_n": int(len(g)),
                    "tail_bias": float(g["y"].mean() - g[pred_col].mean())}
    return {"ece": float(tot), **tail}


def _band_bias(rows: pd.DataFrame, pred_col: str, lo: float, hi: float,
               include_hi: bool) -> dict:
    if include_hi:
        m = (rows[pred_col] >= lo) & (rows[pred_col] <= hi)
    else:
        m = (rows[pred_col] >= lo) & (rows[pred_col] < hi)
    g = rows[m]
    if not len(g):
        return {"n": 0, "bias": None}
    return {"n": int(len(g)), "bias": float(g["y"].mean() - g[pred_col].mean())}


def diagnostics(rows: pd.DataFrame, methods: list[str]) -> dict:
    out = {"n": int(len(rows)), "games": int(rows["game_key"].nunique()),
           "dates": int(rows["game_date"].nunique())}
    for m in methods:
        e = _ece_full(rows, f"fair_{m}")
        out[m] = {
            "mean_ll": float(rows[f"ll_{m}"].mean()),
            "ece": e["ece"], "tail_ece": e["tail_ece"], "tail_n": e["tail_n"],
            "tail_bias": e["tail_bias"],
            "bias_le_020": _band_bias(rows, f"fair_{m}", -np.inf, 0.20, True),
            "bias_020_035": _band_bias(rows, f"fair_{m}", 0.20, 0.35, True),
        }
    return out


# ------------------------------------------------------------------ clustered inference
def clustered_p(diffs: pd.Series, clusters: pd.Series) -> dict:
    """Game-clustered inference on a per-quote paired difference series:
    cluster block bootstrap (primary) + CR1 cluster-robust t-test."""
    d = diffs.to_numpy(dtype=float)
    cl = clusters.to_numpy()
    games, inverse = np.unique(cl, return_inverse=True)
    G = len(games)
    N = len(d)
    mean = float(d.mean())
    # cluster bootstrap: resample games with replacement, all their quotes ride along
    rng = np.random.default_rng(BOOT_SEED)
    by_game = [d[inverse == gi] for gi in range(G)]
    boot = np.empty(BOOT_B)
    for b in range(BOOT_B):
        idx = rng.integers(0, G, size=G)
        tot, cnt = 0.0, 0
        for gi in idx:
            tot += by_game[gi].sum()
            cnt += len(by_game[gi])
        boot[b] = tot / cnt
    p_le = (np.sum(boot <= 0) + 1) / (BOOT_B + 1)
    p_ge = (np.sum(boot >= 0) + 1) / (BOOT_B + 1)
    p_boot = float(min(1.0, 2.0 * min(p_le, p_ge)))
    ci = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
    # CR1 cluster-robust t-test on the mean
    sums = np.array([by_game[gi].sum() for gi in range(G)])
    ns = np.array([len(by_game[gi]) for gi in range(G)], dtype=float)
    var = (G / (G - 1.0)) * float(np.sum((sums - ns * mean) ** 2)) / (N ** 2)
    se = math.sqrt(var)
    t = mean / se if se > 0 else float("nan")
    p_cr = float(2.0 * sstats.t.sf(abs(t), df=G - 1)) if se > 0 else float("nan")
    return {"mean_diff": mean, "n": int(N), "games": int(G),
            "boot_p": p_boot, "boot_ci95": ci, "cr_se": float(se),
            "cr_t": float(t), "cr_p": p_cr}


# ------------------------------------------------------------------ main
def main() -> int:
    panels = pd.read_parquet(DATA_DIR / "panels.parquet")
    outcomes = pd.read_parquet(DATA_DIR / "outcomes.parquet")
    panels = panels[panels["stat"].isin(EVAL_STATS)]

    q_all = build_quote_rows(panels, outcomes)
    q_fit = q_all[q_all["game_date"] <= FIT_END]
    print(f"rebuilt quote rows: total {len(q_all)}, fit window {len(q_fit)} "
          f"(spike record: 920 fit quotes)")

    # ---- alpha: refit on the rebuilt fit window (fit quotes pooled, as the spike fit)
    alpha = fit_alpha_quotes(q_fit)
    alpha_ladder_fit = fit_alpha_quotes(q_fit[q_fit["family"] == "ladder"])
    print(f"alpha refit on rebuilt fit set: pooled {alpha} (spike used 0.92), "
          f"ladder-only {alpha_ladder_fit} (spike diagnostic 0.95)")
    alpha_used = alpha

    # ---- score every eval quote under all three methods (identical rows)
    ev = q_all[(q_all["game_date"] > FIT_END) & (q_all["game_date"] <= EVAL_END)].copy()
    for meth, a in (("log", 1.0), ("prelec", alpha_used)):
        key = "power" if meth == "log" else "prelec"
        ev[f"fair_{key}"] = [float(devig_two_way(r.imp_over, r.imp_under, meth,
                                                 alpha=a)[0]) for r in ev.itertuples()]
    for m in ("proportional", "power", "prelec"):
        ev[f"ll_{m}"] = [_logloss(p, int(y)) for p, y in zip(ev[f"fair_{m}"], ev["y"])]
    ev.to_parquet(DATA_DIR / "bakeoff_eval_rows.parquet")

    # ---- self-check: reproduce the spike's saved eval rows on the spike window
    spike = pd.read_parquet(DATA_DIR / "quote_eval_rows.parquet")
    mine = ev[ev["game_date"] <= SPIKE_EVAL_END]
    keys = ["game_key", "player_norm", "stat", "point", "book"]
    chk = mine.merge(spike, on=keys, suffixes=("_new", "_spike"), how="inner")
    selfcheck = {
        "spike_rows_in_window": int(len(spike[spike["game_date"] <= SPIKE_EVAL_END])),
        "rebuilt_rows_in_window": int(len(mine)),
        "merged_rows": int(len(chk)),
        "max_abs_fair_diff_prop": float((chk["fair_proportional_new"] - chk["fair_proportional_spike"]).abs().max()) if len(chk) else None,
        "max_abs_fair_diff_prelec": float((chk["fair_prelec_new"] - chk["fair_prelec_spike"]).abs().max()) if len(chk) else None,
    }
    print(f"self-check vs spike eval rows: {json.dumps(selfcheck)}")

    # cross-check _ece_full reproduces the spike's _ece tail/ECE on proportional
    lad_chk = mine[mine["family"] == "ladder"]
    e_spike = _ece(lad_chk, "fair_proportional")
    e_full = _ece_full(lad_chk, "fair_proportional")
    print(f"ECE cross-check (spike ladder window, proportional): spike _ece "
          f"({e_spike[0]:.6f}, {e_spike[1]:.6f}) vs _ece_full "
          f"({e_full['ece']:.6f}, {e_full['tail_ece']:.6f})")

    # ---- the bake-off panel: frozen skewed LADDER quotes in the eval window
    lad = ev[ev["family"] == "ladder"].copy()
    methods = ["proportional", "power", "prelec"]
    panel = {
        "quotes": int(len(lad)), "games": int(lad["game_key"].nunique()),
        "dates": sorted(lad["game_date"].unique().tolist()),
        "n_dates": int(lad["game_date"].nunique()),
        "books": {k: int(v) for k, v in lad.groupby("book").size().items()},
        "extension_quotes_added": int((lad["game_date"] > SPIKE_EVAL_END).sum()),
        "nov15_game_quotes_in_panels_no_outcomes": int(
            ((panels["game_date"] == "2026-11-15")).sum()),
    }
    print(f"panel: {json.dumps(panel)}")

    diag = diagnostics(lad, methods)
    per_stat = {}
    for s in SHOW_STATS:
        sub = lad[lad["stat"] == s]
        if not len(sub):
            per_stat[s] = {"n": 0}
            continue
        d = {"n": int(len(sub)), "games": int(sub["game_key"].nunique())}
        for m in methods:
            d[f"ll_{m}"] = float(sub[f"ll_{m}"].mean())
        d["dll_power_minus_prop"] = d["ll_power"] - d["ll_proportional"]
        d["dll_prelec_minus_prop"] = d["ll_prelec"] - d["ll_proportional"]
        per_stat[s] = d

    contrasts = {}
    for name, a, b in (("power_minus_prop", "power", "proportional"),
                       ("prelec_minus_prop", "prelec", "proportional"),
                       ("power_minus_prelec", "power", "prelec")):
        contrasts[name] = clustered_p(lad[f"ll_{a}"] - lad[f"ll_{b}"], lad["game_key"])
    print("clustered contrasts:")
    for k, v in contrasts.items():
        print(f"  {k}: mean {v['mean_diff']:+.5f}, boot p {v['boot_p']:.4g}, "
              f"CI95 [{v['boot_ci95'][0]:+.5f}, {v['boot_ci95'][1]:+.5f}], "
              f"CR t {v['cr_t']:.2f}, CR p {v['cr_p']:.4g} (G={v['games']})")

    # ---- Bar 2 (adjusted, quote level) per candidate
    def bar2(cand: str) -> dict:
        p, c = diag["proportional"], diag[cand]
        checks = {
            "ece_overall_le_prop_minus_0.005": c["ece"] <= p["ece"] - 0.005,
            "ece_tail_le_0.020": c["tail_ece"] <= 0.020,
            "ece_tail_le_prop_tail_minus_0.010": c["tail_ece"] <= p["tail_ece"] - 0.010,
            "tail_signed_bias_ge_-0.015": c["tail_bias"] >= -0.015,
        }
        return {"checks": checks, "pass": all(checks.values())}

    def stat_guardrail(cand: str) -> dict:
        bad = {}
        for s in CONT_STATS:
            d = per_stat[s]
            if d.get("n", 0) >= 50 and d[f"dll_{cand}_minus_prop"] > 0.003:
                bad[s] = d[f"dll_{cand}_minus_prop"]
        return {"violations": bad, "pass": not bad}

    bar2_power, bar2_prelec = bar2("power"), bar2("prelec")
    guard_power, guard_prelec = stat_guardrail("power"), stat_guardrail("prelec")

    # ---- decision rule, applied exactly as written in ruling 3
    power_conditions = {
        "dll_power_minus_prelec_le_0": contrasts["power_minus_prelec"]["mean_diff"] <= 0,
        "power_clustered_p_vs_prop_lt_0.05": contrasts["power_minus_prop"]["boot_p"] < 0.05,
        "power_bar2_pass": bar2_power["pass"],
        "power_per_stat_guardrail_pass": guard_power["pass"],
    }
    if all(power_conditions.values()):
        verdict = "ADOPT POWER"
        winner = "power"
    elif (not (bar2_power["pass"] and guard_power["pass"])) and bar2_prelec["pass"] \
            and guard_prelec["pass"]:
        verdict = "ADOPT PRELEC (Power violated a guardrail Prelec passes)"
        winner = "prelec"
    else:
        verdict = "NO PROMOTION"
        winner = None

    bar1 = {"n_skewed_quotes": panel["quotes"], "n_ge_1000": panel["quotes"] >= 1000,
            "n_game_dates": panel["n_dates"], "dates_ge_35": panel["n_dates"] >= 35,
            "n_games": panel["games"], "games_ge_35": panel["games"] >= 35}
    bar3a = None
    if winner:
        w = diag[winner]
        bar3a = {"candidate": winner,
                 "tail_le_020_bias": w["bias_le_020"],
                 "band_020_035_bias": w["bias_020_035"],
                 "pass": (w["bias_le_020"]["bias"] is not None
                          and w["bias_le_020"]["bias"] >= -0.015
                          and w["bias_020_035"]["bias"] is not None
                          and w["bias_020_035"]["bias"] >= -0.015)}

    results = {
        "alpha_refit_pooled": alpha, "alpha_refit_ladder_only": alpha_ladder_fit,
        "alpha_used": alpha_used, "selfcheck_vs_spike": selfcheck,
        "panel": panel, "diagnostics_pooled_ladders": diag,
        "per_stat": per_stat, "contrasts_clustered": contrasts,
        "bar2_power": bar2_power, "bar2_prelec": bar2_prelec,
        "guardrail_power": guard_power, "guardrail_prelec": guard_prelec,
        "power_conditions": power_conditions, "bar1_sample_conditions": bar1,
        "bar3a_winner": bar3a, "verdict": verdict,
    }
    (DATA_DIR / "bakeoff_results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({"diagnostics": diag, "per_stat": per_stat, "bar2_power": bar2_power,
                      "bar2_prelec": bar2_prelec, "guardrail_power": guard_power,
                      "guardrail_prelec": guard_prelec, "bar1": bar1,
                      "bar3a": bar3a, "verdict": verdict}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
