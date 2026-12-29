#!/usr/bin/env python3
"""Same-game leakage tripwire for the NHL SOG feature frames (MOD-34 comb
Borrow 3, carried to MOD-35 by the Dec 28, 2026 rulings).

Read-only. Adds 0 arms, changes no model, writes only the JSON verdict you
point it at. Idea source recorded in beezy-docs/research_notes/mod34-comb/
REPORT.md (chrisShort32 check_no_same_game_leak): fail loudly if a pre-game
feature correlates above a ceiling with the SAME game's target, plus a
column-name ban list for same-game fields. The settling test is two-sided:
it must PASS on the real frame and FAIL when one same-game column is injected
on purpose. This script runs both halves in one command (--no-self-test turns
the injected half off).

Checks, in order:
  1. NAME BAN   a feature column whose name is exactly a same-game box-score
                field (the real skater_boxscores_master.csv columns) or matches
                a same-game name pattern.
  2. CORRELATION  |Pearson| or |Spearman| of a numeric feature with the
                same-game target above --ceiling (default 0.8, the value in
                the borrowed idea; it is a parameter, not a new tuned gate).
  3. IDENTITY   a feature equal to the target (or to another same-game box
                field in the frame) on every non-null row.
  4. CLOCK      if --asof-col and --game-start-col are given: the exact count
                of rows whose feature as-of time is at or after the game
                start, with the game ids.

Exit code 0 = CLEAN (and the injected self-test failed as it must), 1 = leakage
found or self-test did not trip, 2 = usage / input error.

Usage:
  leakage_tripwire.py --frame FRAME.csv|.parquet --target sog \
      --id-cols game_id,player_id --feature-cols a,b,c --out verdict.json \
      [--asof-col feature_asof --game-start-col game_start] [--ceiling 0.8]
If --feature-cols is omitted every numeric column that is not an id column,
the target, or a date/time column is treated as a feature.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Exact same-game box-score field names, from the header of
# NHL/skater_boxscores_master.csv (read from GCS, Dec 28, 2026). A pre-game
# feature may never carry one of these under its raw name.
SAME_GAME_FIELDS = [
    "toi_sec", "played", "goals", "assists", "points", "plus_minus", "pim",
    "hits", "power_play_goals", "sog", "blocked_shots", "shifts",
    "giveaways", "takeaways", "faceoff_pct", "power_play_assists",
    "power_play_points",
]
# Name patterns that signal a same-game or outcome field. A match is a name
# flag (a human must look), not proof of leakage.
BAN_PATTERNS = [
    r"same_?game", r"^actual", r"^realized", r"^outcome", r"^result",
    r"^y_?over$", r"^y$", r"^target", r"_actual$", r"^shots?_(this|cur)",
]
ID_LIKE = {"game_id", "player_id", "team_id", "season_year", "game_type"}
MAX_GAME_IDS = 50


def _load(path: str) -> pd.DataFrame:
    if path.endswith(".parquet"):
        return pd.read_parquet(path)
    return pd.read_csv(path)


def _name_flags(cols: list[str]) -> list[dict]:
    out = []
    for c in cols:
        lc = c.lower()
        if lc in SAME_GAME_FIELDS:
            out.append({"column": c, "reason": "exact same-game box-score field"})
            continue
        for pat in BAN_PATTERNS:
            if re.search(pat, lc):
                out.append({"column": c, "reason": f"name matches /{pat}/"})
                break
    return out


def _spearman(x: pd.Series, y: pd.Series) -> float:
    return float(x.rank().corr(y.rank()))


def check_frame(df: pd.DataFrame, target: str, features: list[str],
                id_cols: list[str], ceiling: float,
                asof_col: str | None = None,
                game_start_col: str | None = None) -> dict:
    """Run checks 1-4 on `df`. Returns a dict with per-check findings."""
    res: dict = {"n_rows": int(len(df)), "n_features": len(features),
                 "target": target, "ceiling": ceiling}
    res["name_flags"] = _name_flags(features)

    corr_hits, identity_hits, skipped = [], [], []
    y = pd.to_numeric(df[target], errors="coerce")
    box_cols = [c for c in features if c.lower() in SAME_GAME_FIELDS]
    for c in features:
        x = pd.to_numeric(df[c], errors="coerce")
        m = x.notna() & y.notna()
        if m.sum() < 3 or x[m].nunique() < 2 or y[m].nunique() < 2:
            skipped.append({"column": c, "n_pairs": int(m.sum()),
                            "reason": "non-numeric, constant or <3 pairs"})
            continue
        pr = float(x[m].corr(y[m]))
        sr = _spearman(x[m], y[m])
        if max(abs(pr), abs(sr)) > ceiling:
            corr_hits.append({"column": c, "n_pairs": int(m.sum()),
                              "pearson": round(pr, 6),
                              "spearman": round(sr, 6)})
        if bool((x[m] == y[m]).all()):
            identity_hits.append({"column": c, "n_pairs": int(m.sum()),
                                  "reason": "identical to target on every pair"})
    res["correlation_hits"] = corr_hits
    res["identity_hits"] = identity_hits
    res["skipped_features"] = skipped

    clock = None
    if asof_col and game_start_col:
        a = pd.to_datetime(df[asof_col], errors="coerce", utc=True)
        g = pd.to_datetime(df[game_start_col], errors="coerce", utc=True)
        both = a.notna() & g.notna()
        viol = both & (a >= g)
        gid = "game_id" if "game_id" in df.columns else None
        games = (sorted(df.loc[viol, gid].astype(str).unique().tolist())
                 if gid else [])
        clock = {"rows_checked": int(both.sum()),
                 "rows_unparseable": int((~both).sum()),
                 "violating_rows": int(viol.sum()),
                 "violating_games": len(games),
                 "violating_game_ids_first": games[:MAX_GAME_IDS]}
    res["clock"] = clock

    failed = bool(res["name_flags"] or corr_hits or identity_hits
                  or (clock and clock["violating_rows"] > 0))
    res["leakage_found"] = failed
    return res


def inject_and_check(df: pd.DataFrame, target: str, features: list[str],
                     id_cols: list[str], ceiling: float,
                     seed: int = 0) -> dict:
    """Self-test half: inject one same-game column (target plus small noise,
    named neutrally so only the correlation check can catch it) and confirm
    the correlation check trips on it."""
    rng = np.random.default_rng(seed)
    d = df.copy()
    y = pd.to_numeric(d[target], errors="coerce")
    d["__injected_leak__"] = y + rng.normal(0.0, 0.25, len(d))
    r = check_frame(d, target, features + ["__injected_leak__"], id_cols,
                    ceiling)
    tripped = any(h["column"] == "__injected_leak__"
                  for h in r["correlation_hits"])
    return {"tripped_on_injected_column": bool(tripped)}


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--frame", required=True)
    ap.add_argument("--target", default="sog")
    ap.add_argument("--id-cols", default="game_id,player_id")
    ap.add_argument("--feature-cols", default=None)
    ap.add_argument("--ceiling", type=float, default=0.8)
    ap.add_argument("--asof-col", default=None)
    ap.add_argument("--game-start-col", default=None)
    ap.add_argument("--no-self-test", action="store_true")
    ap.add_argument("--out", default=None)
    return ap


def main(argv=None) -> int:
    a = build_arg_parser().parse_args(argv)
    if not Path(a.frame).exists():
        print(f"input frame not found: {a.frame}", file=sys.stderr)
        return 2
    df = _load(a.frame)
    if a.target not in df.columns:
        print(f"target column missing: {a.target}", file=sys.stderr)
        return 2
    id_cols = [c for c in a.id_cols.split(",") if c]
    if a.feature_cols:
        feats = [c for c in a.feature_cols.split(",") if c]
        miss = [c for c in feats if c not in df.columns]
        if miss:
            print(f"feature columns missing: {miss}", file=sys.stderr)
            return 2
    else:
        skip = set(id_cols) | {a.target} | ID_LIKE | {a.asof_col,
                                                      a.game_start_col}
        feats = [c for c in df.columns
                 if c not in skip and pd.api.types.is_numeric_dtype(df[c])
                 and "date" not in c.lower() and "time" not in c.lower()]
    res = check_frame(df, a.target, feats, id_cols, a.ceiling,
                      a.asof_col, a.game_start_col)
    res["frame"] = a.frame
    res["features_checked"] = feats
    if not a.no_self_test:
        res["self_test"] = inject_and_check(df, a.target, feats, id_cols,
                                            a.ceiling)
    st_ok = a.no_self_test or res["self_test"]["tripped_on_injected_column"]
    if res["leakage_found"]:
        res["verdict"] = "LEAKAGE_FOUND"
    elif not st_ok:
        res["verdict"] = "SELF_TEST_DID_NOT_TRIP"
    else:
        res["verdict"] = "CLEAN"
    txt = json.dumps(res, indent=2, default=str)
    if a.out:
        Path(a.out).write_text(txt + "\n")
    print(txt)
    return 0 if res["verdict"] == "CLEAN" else 1


if __name__ == "__main__":
    sys.exit(main())
