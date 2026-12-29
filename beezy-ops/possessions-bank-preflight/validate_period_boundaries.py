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

Checks (each finding carries game_id, poss_seq, check, detail):
  P0_SCHEMA            required column missing (raises, no findings table)
  P0_DUP_SEQ           duplicate (game_id, poss_seq)
  P1_FIRST_PERIOD      first possession of a game is not period 1
  P1_PERIOD_REGRESS    start_period decreases within a game
  P1_PERIOD_GAP        start_period jumps by more than 1
  P2_CLOCK_RANGE       start_clock_seconds outside [0, period length]
  P3_ABS_MISMATCH      start_abs disagrees with (start_period, start_clock)
                       by more than ABS_TOL seconds. This is the check that
                       catches an OT-opening possession labeled period 4.
  P4_ABS_REGRESS       start_abs decreases within a game
  P5_BOUNDARY_SCORE    at a period change, the first new-period possession's
                       start score total != last old-period possession's
                       start score total + its poss_points_exact. This is
                       the check that catches a dead-ball OT-opening free
                       throw absorbed into the period-5 start score.
  P6_REG_TIE           in a game with OT, the score at the FIRST possession
                       with start_period >= 5 (the way MOD-68 reconstructs
                       regulation) must be tied.
  P7_N_PERIODS         (only with a games frame) max start_period in the bank
                       != games.n_periods.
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
FINDING_COLS = ["game_id", "poss_seq", "check", "detail"]


class PeriodBoundaryError(RuntimeError):
    """Raised by assert_clean when the bank has period-boundary findings."""

    def __init__(self, findings: pd.DataFrame):
        self.findings = findings
        n_games = findings["game_id"].nunique()
        super().__init__(
            f"possessions bank FAILED period-boundary pre-flight: "
            f"{len(findings)} findings in {n_games} games "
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
    return [dict(game_id=int(r.game_id), poss_seq=int(r.poss_seq),
                 check=check, detail=detail_fn(r))
            for r in sub.itertuples(index=False)]


def validate(poss: pd.DataFrame, games: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return a findings DataFrame (empty means clean). Deterministic."""
    missing = [c for c in REQUIRED if c not in poss.columns]
    if missing:
        raise ValueError(f"P0_SCHEMA: possessions frame missing columns {missing}")
    df = poss[REQUIRED].copy()
    df = df.sort_values(["game_id", "poss_seq"], kind="mergesort").reset_index(drop=True)
    out: list[dict] = []

    dup = df.duplicated(["game_id", "poss_seq"], keep=False)
    out += _f(df, dup, "P0_DUP_SEQ", lambda r: "duplicate (game_id, poss_seq)")

    g = df.groupby("game_id", sort=False)
    prev_period = g["start_period"].shift(1)
    prev_abs = g["start_abs"].shift(1)
    prev_total = (g["score_home_start"].shift(1) + g["score_away_start"].shift(1)
                  + g["poss_points_exact"].shift(1))
    total = df["score_home_start"] + df["score_away_start"]
    first = prev_period.isna()

    out += _f(df, first & (df["start_period"] != 1), "P1_FIRST_PERIOD",
              lambda r: f"first possession has start_period={r.start_period}")
    out += _f(df, ~first & (df["start_period"] < prev_period), "P1_PERIOD_REGRESS",
              lambda r: f"start_period {r.start_period} below the previous possession")
    out += _f(df, ~first & (df["start_period"] - prev_period > 1), "P1_PERIOD_GAP",
              lambda r: f"start_period {r.start_period} skips a period")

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

    out += _f(df, ~first & (df["start_abs"] < prev_abs - 1e-6), "P4_ABS_REGRESS",
              lambda r: f"start_abs {r.start_abs} below the previous possession")

    boundary = ~first & (df["start_period"] != prev_period)
    bad_b = boundary & (total != prev_total)
    out += _f(df.assign(prevtot=prev_total), bad_b, "P5_BOUNDARY_SCORE",
              lambda r: (f"period {r.start_period} opens at score total {r.score_home_start + r.score_away_start} "
                         f"but prior possession ends at {r.prevtot}"))

    ot = df[df["start_period"] >= 5]
    if not ot.empty:
        first_ot = ot.groupby("game_id", sort=False).head(1)
        untied = first_ot["score_home_start"] != first_ot["score_away_start"]
        out += _f(first_ot, untied, "P6_REG_TIE",
                  lambda r: (f"first start_period>=5 possession opens at "
                             f"{r.score_home_start}-{r.score_away_start}, not tied"))

    if games is not None:
        if not {"game_id", "n_periods"} <= set(games.columns):
            raise ValueError("P0_SCHEMA: games frame needs game_id, n_periods")
        mx = df.groupby("game_id")["start_period"].max().rename("max_p").reset_index()
        m = mx.merge(games[["game_id", "n_periods"]], on="game_id", how="inner")
        bad = m[m["max_p"] != m["n_periods"]]
        out += [dict(game_id=int(r.game_id), poss_seq=-1, check="P7_N_PERIODS",
                     detail=f"max start_period {r.max_p} != games.n_periods {r.n_periods}")
                for r in bad.itertuples(index=False)]

    res = pd.DataFrame(out, columns=FINDING_COLS)
    return res.sort_values(["game_id", "poss_seq", "check"], kind="mergesort").reset_index(drop=True)


def assert_clean(poss: pd.DataFrame, games: pd.DataFrame | None = None) -> None:
    """Pre-flight gate: raise PeriodBoundaryError if any finding exists."""
    f = validate(poss, games)
    if len(f):
        raise PeriodBoundaryError(f)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--possessions", required=True,
                    help="parquet file, directory, or glob of possessions parquet")
    ap.add_argument("--games", help="optional games.parquet (adds P7)")
    ap.add_argument("--out", help="write findings CSV here")
    a = ap.parse_args(argv)
    import glob
    import os
    src = a.possessions
    files = sorted(glob.glob(os.path.join(src, "**", "*.parquet"), recursive=True)) \
        if os.path.isdir(src) else sorted(glob.glob(src)) or [src]
    poss = pd.concat([pd.read_parquet(p, columns=REQUIRED) for p in files], ignore_index=True)
    games = pd.read_parquet(a.games, columns=["game_id", "n_periods"]) if a.games else None
    f = validate(poss, games)
    if a.out:
        f.to_csv(a.out, index=False)
    n_games = poss["game_id"].nunique()
    if len(f):
        print(f"FAIL: {len(f)} findings in {f['game_id'].nunique()} of {n_games} games")
        print(f.groupby("check").size().to_string())
        print(f.head(50).to_string(index=False))
        return 1
    print(f"PASS: {n_games} games, {len(poss)} possessions, 0 findings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
