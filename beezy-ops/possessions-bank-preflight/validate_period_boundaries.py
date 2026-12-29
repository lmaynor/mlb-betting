"""Deterministic pre-flight period-boundary validator for the NBA possessions bank.

Why this exists: the Dec 28, 2026 MOD-39 Neon ruling (Q2) made an upstream
possessions-bank repair OR a deterministic pre-flight validation MANDATORY
before MOD-68 runs or any MOD-65 refit. The known defects are 3 OT-opening
possessions labeled start_period = 4 and 1 dead-ball OT-opening free throw
sitting inside the first period-5 start score. This module is the
validation route. It reads a possessions frame and FAILS LOUDLY (exception or
non-zero exit) on any period-boundary inconsistency, before any
reconstruction reads the bank.

STATUS: built and tested on SYNTHETIC fixtures only. It has NOT been run
against the real bank (the bank is not on the Mac that built this). False
positive rate on real data is UNKNOWN.

Columns used (names per live-sniper-signals/nba/data/DATA_DICTIONARY.md and
build_core.py): game_id, poss_seq, start_period, start_clock_seconds,
start_abs, score_home_start, score_away_start, poss_points_exact.
Optional games frame: game_id, n_periods.

Checks. Each finding carries game_id, poss_seq, check, severity, detail. Only
severity ERROR fails the pre-flight (exit 1, PeriodBoundaryError); WARN findings are
reported but do not gate. Severities were set AFTER a first run on the real
bank (see A2 report): the order-dependent checks I first wrote (period regress,
start_abs monotone, per-possession boundary score) fired thousands of times on the
real bank because poss_seq is the stitcher's feed order, not clock order, so
they were removed or demoted. That tuning means the real-bank result is NOT an
out-of-sample test of those checks.
  ERROR P0_SCHEMA          required column missing (raises, no findings table)
  ERROR P0_DUP_SEQ         duplicate (game_id, poss_seq)
  ERROR P1_FIRST_PERIOD    first possession (by poss_seq) of a game is not period 1
  ERROR P1_PERIOD_SET      the set of start_period values in a game is not 1..max
  ERROR P3_ABS_MISMATCH    start_abs disagrees with (start_period, start_clock) by
                           more than ABS_TOL seconds
  ERROR P6_REG_TIE         in a game with OT, the score at the FIRST possession with
                           start_period >= 5 (how MOD-68 reconstructs regulation per
                           the ruling) must be tied. Label-independent, so it catches
                           both the OT-opening start_period=4 defect and a dead-ball
                           OT-opening FT folded into the period-5 start score.
  ERROR P7_N_PERIODS       (only with a games frame) max start_period != games.n_periods
  WARN  P2_CLOCK_RANGE     start_clock_seconds outside [0, period length]
  WARN  P5_OT_OPEN_SCORE   score total at the first start_period>=5 possession differs
                           from (start total + poss_points_exact) of the last
                           start_period<=4 possession by poss_seq
  WARN  P8_REG_TO_OT_CROSS a start_period=4 possession whose end_period >= 5
                           (needs optional column end_period). Some are benign
                           (possession starting with under 1 s left).
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

REG_LEN = 720.0
OT_LEN = 300.0
REG_END_ABS = 4 * REG_LEN
ABS_TOL = 1.0

REQUIRED = ["game_id", "poss_seq", "start_period", "start_clock_seconds",
            "start_abs", "score_home_start", "score_away_start",
            "poss_points_exact"]
OPTIONAL = ["end_period"]
FINDING_COLS = ["game_id", "poss_seq", "check", "severity", "detail"]
ERROR_CHECKS = {"P0_DUP_SEQ", "P1_FIRST_PERIOD", "P1_PERIOD_SET",
                "P3_ABS_MISMATCH", "P6_REG_TIE", "P7_N_PERIODS"}


class PeriodBoundaryError(RuntimeError):
    """Raised by assert_clean when the bank has ERROR-severity findings."""

    def __init__(self, findings: pd.DataFrame):
        self.findings = findings
        n_games = findings["game_id"].nunique()
        super().__init__(
            f"possessions bank FAILED period-boundary pre-flight: "
            f"{len(findings)} ERROR findings in {n_games} games "
            f"(first: {findings.iloc[0].to_dict()})")


def period_len(period):
    return np.where(np.asarray(period) <= 4, REG_LEN, OT_LEN)


def expected_abs(period, clock):
    """Seconds from tip for (period, seconds remaining), as build_core.abs_seconds."""
    p = np.asarray(period, dtype=float)
    ot_periods_before = np.clip(p - 5, 0, None)
    reg_periods_before = np.minimum(p - 1, 4)
    return (reg_periods_before * REG_LEN + ot_periods_before * OT_LEN
            + (period_len(p) - np.asarray(clock, dtype=float)))


def _f(df, mask, check, detail_fn):
    sub = df.loc[mask]
    if sub.empty:
        return []
    sev = "ERROR" if check in ERROR_CHECKS else "WARN"
    return [dict(game_id=int(r.game_id), poss_seq=int(r.poss_seq), check=check,
                 severity=sev, detail=detail_fn(r))
            for r in sub.itertuples(index=False)]


def validate(poss: pd.DataFrame, games: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return a findings DataFrame (empty means clean). Deterministic."""
    missing = [c for c in REQUIRED if c not in poss.columns]
    if missing:
        raise ValueError(f"P0_SCHEMA: possessions frame missing columns {missing}")
    cols = REQUIRED + [c for c in OPTIONAL if c in poss.columns]
    df = poss[cols].copy()
    df = df.sort_values(["game_id", "poss_seq"], kind="mergesort").reset_index(drop=True)
    out: list[dict] = []

    dup = df.duplicated(["game_id", "poss_seq"], keep=False)
    out += _f(df, dup, "P0_DUP_SEQ", lambda r: "duplicate (game_id, poss_seq)")

    g = df.groupby("game_id", sort=False)
    first = g.cumcount() == 0
    out += _f(df, first & (df["start_period"] != 1), "P1_FIRST_PERIOD",
              lambda r: f"first possession has start_period={r.start_period}")

    pmax = g["start_period"].transform("max")
    npd = g["start_period"].transform("nunique")
    pmin = g["start_period"].transform("min")
    bad_set = first & ((npd != pmax - pmin + 1) | (pmin != 1))
    out += _f(df, bad_set, "P1_PERIOD_SET",
              lambda r: "start_period values in this game are not a contiguous 1..max set")

    plen = period_len(df["start_period"])
    bad_clock = (df["start_clock_seconds"] < -ABS_TOL) | (df["start_clock_seconds"] > plen + ABS_TOL)
    out += _f(df, bad_clock, "P2_CLOCK_RANGE",
              lambda r: f"start_clock_seconds={r.start_clock_seconds} outside period {r.start_period}")

    exp = expected_abs(df["start_period"], df["start_clock_seconds"])
    bad_abs = (df["start_abs"] - exp).abs() > ABS_TOL
    out += _f(df, bad_abs, "P3_ABS_MISMATCH",
              lambda r: (f"start_abs={r.start_abs} but start_period={r.start_period}, "
                         f"clock={r.start_clock_seconds} implies "
                         f"{float(expected_abs(r.start_period, r.start_clock_seconds)):.1f}"))

    total = df["score_home_start"] + df["score_away_start"]
    end_total = total + df["poss_points_exact"]
    is_ot = df["start_period"] >= 5
    if is_ot.any():
        ot = df[is_ot]
        first_ot = ot.groupby("game_id", sort=False).head(1)
        untied = first_ot["score_home_start"] != first_ot["score_away_start"]
        out += _f(first_ot, untied, "P6_REG_TIE",
                  lambda r: (f"first start_period>=5 possession opens at "
                             f"{r.score_home_start}-{r.score_away_start}, not tied"))
        reg_last = df[~is_ot].assign(end_total=end_total[~is_ot]) \
            .groupby("game_id", sort=False).tail(1).set_index("game_id")["end_total"]
        fo = first_ot.assign(tot=total[first_ot.index])
        fo = fo[fo["game_id"].isin(reg_last.index)]
        fo = fo.assign(prev_end=fo["game_id"].map(reg_last))
        out += _f(fo, fo["tot"] != fo["prev_end"], "P5_OT_OPEN_SCORE",
                  lambda r: (f"first OT possession opens at score total {r.tot} but the last "
                             f"regulation-labeled possession ends at {r.prev_end}"))

    if "end_period" in df.columns:
        cross = (df["start_period"] == 4) & (df["end_period"] >= 5)
        out += _f(df, cross, "P8_REG_TO_OT_CROSS",
                  lambda r: f"start_period=4 possession ends in period {r.end_period}")

    if games is not None:
        if not {"game_id", "n_periods"} <= set(games.columns):
            raise ValueError("P0_SCHEMA: games frame needs game_id, n_periods")
        mx = df.groupby("game_id")["start_period"].max().rename("max_p").reset_index()
        m = mx.merge(games[["game_id", "n_periods"]], on="game_id", how="inner")
        bad = m[m["max_p"] != m["n_periods"]]
        out += [dict(game_id=int(r.game_id), poss_seq=-1, check="P7_N_PERIODS", severity="ERROR",
                     detail=f"max start_period {r.max_p} != games.n_periods {r.n_periods}")
                for r in bad.itertuples(index=False)]

    res = pd.DataFrame(out, columns=FINDING_COLS)
    return res.sort_values(["severity", "game_id", "poss_seq", "check"],
                           kind="mergesort").reset_index(drop=True)


def assert_clean(poss: pd.DataFrame, games: pd.DataFrame | None = None) -> None:
    """Pre-flight gate: raise PeriodBoundaryError if any ERROR finding exists."""
    f = validate(poss, games)
    errs = f[f["severity"] == "ERROR"]
    if len(errs):
        raise PeriodBoundaryError(errs)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--possessions", required=True,
                    help="parquet file, directory, or glob of possessions parquet")
    ap.add_argument("--games", help="optional parquet with game_id, n_periods (adds P7)")
    ap.add_argument("--out", help="write findings CSV here")
    a = ap.parse_args(argv)
    import glob
    import os
    src = a.possessions
    files = sorted(glob.glob(os.path.join(src, "**", "*.parquet"), recursive=True)) \
        if os.path.isdir(src) else sorted(glob.glob(src)) or [src]
    frames = []
    for p in files:
        import pyarrow.parquet as pq
        names = set(pq.ParquetFile(p).schema.names)
        frames.append(pd.read_parquet(p, columns=[c for c in REQUIRED + OPTIONAL if c in names]))
    poss = pd.concat(frames, ignore_index=True)
    games = pd.read_parquet(a.games, columns=["game_id", "n_periods"]).drop_duplicates("game_id") \
        if a.games else None
    f = validate(poss, games)
    if a.out:
        f.to_csv(a.out, index=False)
    n_games = poss["game_id"].nunique()
    errs = f[f["severity"] == "ERROR"]
    print(f"{n_games} games, {len(poss)} possessions; ERROR {len(errs)} in "
          f"{errs['game_id'].nunique()} games; WARN {int((f['severity'] == 'WARN').sum())}")
    if len(f):
        print(f.groupby(["severity", "check"]).size().to_string())
        print(errs.head(50).to_string(index=False))
    if len(errs):
        print("FAIL")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
