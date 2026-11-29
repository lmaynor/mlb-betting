"""Leak purge + verification-gate assertions for the Stage 1 retest (RUL-20261129 follow-up, point 2/3).

The XGBoost stack (`nfl/features/props_features.py`) ships with market-context and realised-weather
columns in its default feature list. Under the ratified doctrine and the follow-up ruling, the retest
runs BOTH stacks market-free:

  * closing spread / total and the closing implied team totals derived from them -- REMOVED
  * realised outdoor temp / wind (schedules' post-game recorded values) -- REMOVED
  * static venue fields stay (roof as venue type -> the builder's `indoor` flag)
  * the opt-in PBP-context (pace) block is ENABLED instead (pc_* columns)

The hierarchical stack consumes no feature matrix, but its game-environment inputs are held to the
same standard: `strip_env` removes implied_total / team_spread / wind / temp from the env table and
reduces `roof` to a static venue type (only fixed-roof values survive; retractable game-day states
are dropped), and the replay runs with use_weather=False (the price_row default) and no LiveContext.

`assert_market_free` is the hard verification gate: it raises on ANY banned column, so a run whose
assertions fail does not count.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

# Columns the props_features builder derives from the CLOSING game lines (nflverse schedules
# spread_line / total_line are closing lines) -- market inputs, banned under the doctrine.
MARKET_COLUMNS = ("team_spread", "total_line", "implied_team_total", "implied_opp_total")
# Realised game-day weather recorded post-hoc in the schedules file -- post-kickoff information.
REALISED_WEATHER_COLUMNS = ("temp_f", "wind_mph")
PURGE_COLUMNS = MARKET_COLUMNS + REALISED_WEATHER_COLUMNS

# Regex scan applied on top of the explicit list: any surviving feature column matching one of
# these patterns fails the gate unless it is on the reviewed allowlist below.
BANNED_PATTERNS = (
    r"spread", r"implied", r"moneyline", r"prop_line", r"open_prob", r"close_prob",
    r"odds", r"temp", r"wind", r"total_line", r"closing", r"_close", r"close_",
)
# Reviewed false positives: none at build time. Add a column here ONLY with a written reason in
# the retest memo; the assertion report lists every allowlisted survivor.
ALLOWLIST: tuple = ()

# Columns that are labels / eligibility / meta, never model inputs (feature_columns excludes them
# already; the scan skips them so the gate judges the FEATURE matrix, not the frame).
NON_FEATURE_COLUMNS = ("is_upcoming",)


def purge_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Drop the banned market / realised-weather columns from a props_features frame."""
    drop = [c for c in PURGE_COLUMNS if c in df.columns]
    return df.drop(columns=drop)


def scan_columns(columns) -> dict:
    """Classify columns: explicit-banned present, regex-banned present, allowlisted survivors."""
    cols = [str(c) for c in columns]
    explicit = [c for c in cols if c in PURGE_COLUMNS]
    regex_hits = []
    for c in cols:
        if c in ALLOWLIST or c in NON_FEATURE_COLUMNS or c.startswith("y_") or c.startswith("elig_"):
            continue
        if any(re.search(p, c) for p in BANNED_PATTERNS):
            regex_hits.append(c)
    return {"explicit_banned_present": explicit, "regex_banned_present": regex_hits,
            "allowlisted_survivors": [c for c in cols if c in ALLOWLIST]}


def assert_market_free(columns, label: str) -> dict:
    """Hard gate: raise AssertionError if any banned column survives in a feature list."""
    rep = scan_columns(columns)
    bad = rep["explicit_banned_present"] + rep["regex_banned_present"]
    if bad:
        raise AssertionError(f"STAGE1 VERIFICATION GATE FAIL ({label}): banned columns present: {bad}")
    return rep


def assert_era(frame: pd.DataFrame, label: str, max_season: int = 2024) -> dict:
    """No un-timestamped-era (2025-2026) rows may enter any train or test matrix."""
    seasons = sorted(int(s) for s in pd.unique(frame["season"]))
    if seasons and max(seasons) > max_season:
        raise AssertionError(f"STAGE1 VERIFICATION GATE FAIL ({label}): seasons {seasons} exceed {max_season}")
    return {"seasons": seasons}


def strip_env(env_tbl: pd.DataFrame) -> pd.DataFrame:
    """Market-free, weather-free copy of the engine_eval env table for the hierarchical replay.

    implied_total / team_spread (closing game lines) and wind / temp (realised) become NaN, which
    the replay converts to None (no volume calibration context, no weather). `roof` is reduced to
    a static venue type: only the fixed-roof values 'dome' / 'outdoors' survive; retractable
    game-day states ('closed' / 'open') become NaN, so no actual roof state at kickoff is used.
    """
    out = env_tbl.copy()
    for c in ("implied_total", "team_spread", "wind", "temp"):
        if c in out.columns:
            out[c] = np.nan
    if "roof" in out.columns:
        out["roof"] = out["roof"].where(out["roof"].astype(str).str.lower().isin(["dome", "outdoors"]))
    return out


def assert_env_stripped(env_tbl: pd.DataFrame, label: str = "hierarchical env") -> dict:
    """Hard gate on the stripped env table: no finite market/weather values, roof is venue-type only."""
    bad = {}
    for c in ("implied_total", "team_spread", "wind", "temp"):
        if c in env_tbl.columns:
            n_finite = int(np.isfinite(pd.to_numeric(env_tbl[c], errors="coerce")).sum())
            if n_finite:
                bad[c] = n_finite
    if "roof" in env_tbl.columns:
        vals = sorted({str(v).lower() for v in env_tbl["roof"].dropna().unique()})
        extra = [v for v in vals if v not in ("dome", "outdoors")]
        if extra:
            bad["roof"] = extra
    if bad:
        raise AssertionError(f"STAGE1 VERIFICATION GATE FAIL ({label}): unstripped env values: {bad}")
    return {"finite_market_weather_values": 0, "roof_values": vals if "roof" in env_tbl.columns else []}
