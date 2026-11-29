"""Stage 1 retest, step 4: score both stacks with the identical Stage 1 scorer.

Primary population: clean-era panel rows with >= 2 closing books at the open line.
Head-to-head: the COMMON rows both stacks priced (allowlist families).
Also reported: each stack on its own priced rows; sensitivities at >= 1 / >= 3 close books and
the same-line-only subset; the ML no-injury-columns sensitivity when priced.
Writes stage1_results.json and prints markdown tables for the memo.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from nfl.stage1.score import score_family

HIER_STATS = ("rec_yds", "rush_yds", "pass_tds")
ML_STATS = ("rec_yds", "receptions", "rush_yds", "pass_tds", "pass_yds", "pass_attempts",
            "pass_completions", "rush_attempts")


def frame(df: pd.DataFrame) -> pd.DataFrame:
    d = df[df["p_fund"].notna()].copy()
    d = d.rename(columns={"p_close_at_open": "p_close"})
    return d[["season", "week", "game_id", "gsis_id", "stat", "p_open", "p_close", "p_fund",
              "n_close_at_open", "is_same_line"]]


def run(frame_df: pd.DataFrame, label: str, results: dict, n_boot: int) -> dict:
    m, _ = score_family(frame_df, n_boot=n_boot)
    results[label] = m
    return m


def fmt(label: str, m: dict) -> str:
    if "ss_kl" not in m:
        return f"| {label} | - | - | - | - | - | - | - | {m.get('verdict')} ({m.get('reason', '')}) |"
    return (f"| {label} | {m['n']} | {m['n_weeks']} | {m['ss_kl']:+.3f} [{m.get('ss_kl_ci_lo', float('nan')):+.3f}, "
            f"{m.get('ss_kl_ci_hi', float('nan')):+.3f}] | {m['bss']:+.3f} [{m.get('bss_ci_lo', float('nan')):+.3f}, "
            f"{m.get('bss_ci_hi', float('nan')):+.3f}] | {m['w_median']:.2f} | {m['beta']:+.3f} (p {m['beta_p']:.3f}) | "
            f"{m['hit_rate']:.3f} (n {m['hit_n']}) | {m['verdict']} |")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(Path.home() / "workspace/beezy/stage1-retest-data"))
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    data = Path(a.data)
    results: dict = {}
    lines = ["| family / population | n | weeks | SS_KL [95% CI] | BSS [95% CI] | w med | beta (p) | hit rate | verdict |",
             "|---|---|---|---|---|---|---|---|---|"]

    hier = {s: frame(pd.read_parquet(data / f"priced_hier_{s}.parquet")) for s in HIER_STATS}
    ml = {s: frame(pd.read_parquet(data / f"priced_ml_{s}.parquet")) for s in ML_STATS if (data / f"priced_ml_{s}.parquet").exists()}
    ml_noinj = {}
    for s in ML_STATS:
        p = data / f"priced_ml_noinj_{s}.parquet"
        if p.exists():
            ml_noinj[s] = frame(pd.read_parquet(p))

    for stat in HIER_STATS:
        h, m = hier[stat], ml[stat]
        common = h.merge(m[["gsis_id", "game_id"]], on=["gsis_id", "game_id"], how="inner")
        common_ml = m.merge(h[["gsis_id", "game_id"]], on=["gsis_id", "game_id"], how="inner")
        for tag, d in (("hier", h), ("ml", m)):
            d2 = d[d["n_close_at_open"] >= 2]
            lines.append(fmt(f"{stat} {tag} own rows, >=2 books", run(d2, f"{stat}_{tag}_own_ge2", results, a.n_boot)))
        ch = common[common["n_close_at_open"] >= 2]
        cm = common_ml[common_ml["n_close_at_open"] >= 2]
        lines.append(fmt(f"{stat} HIER head-to-head common, >=2 books", run(ch, f"{stat}_hier_common_ge2", results, a.n_boot)))
        lines.append(fmt(f"{stat} ML head-to-head common, >=2 books", run(cm, f"{stat}_ml_common_ge2", results, a.n_boot)))
        for ge in (1, 3):
            d2 = h[h["n_close_at_open"] >= ge]
            lines.append(fmt(f"{stat} hier own rows, >={ge} books (sens)", run(d2, f"{stat}_hier_own_ge{ge}", results, a.n_boot)))
            d2 = m[m["n_close_at_open"] >= ge]
            lines.append(fmt(f"{stat} ml own rows, >={ge} books (sens)", run(d2, f"{stat}_ml_own_ge{ge}", results, a.n_boot)))
        for tag, d in (("hier", h), ("ml", m)):
            d2 = d[(d["n_close_at_open"] >= 2) & (d["is_same_line"] == True)]  # noqa: E712
            lines.append(fmt(f"{stat} {tag} same-line only, >=2 books (sens)", run(d2, f"{stat}_{tag}_sameline_ge2", results, a.n_boot)))
        if stat in ml_noinj:
            d2 = ml_noinj[stat][ml_noinj[stat]["n_close_at_open"] >= 2]
            lines.append(fmt(f"{stat} ml NO-INJURY-COLS own rows, >=2 books (sens)", run(d2, f"{stat}_ml_noinj_ge2", results, a.n_boot)))

    for stat in ML_STATS:
        if stat in HIER_STATS:
            continue
        d2 = ml[stat][ml[stat]["n_close_at_open"] >= 2]
        lines.append(fmt(f"{stat} ml own rows, >=2 books (ML-only family)", run(d2, f"{stat}_ml_own_ge2", results, a.n_boot)))

    (data / "stage1_results.json").write_text(json.dumps(results, indent=1, default=str))
    table = "\n".join(lines)
    (data / "stage1_tables.md").write_text(table + "\n")
    print(table)
    print(f"\n[score] results -> {data / 'stage1_results.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
