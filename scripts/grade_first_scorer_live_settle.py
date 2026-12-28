#!/usr/bin/env python3
"""scripts/grade_first_scorer_live_settle.py -- DEC-09 grade run on the OPS-94 merged view.

Runs the UNCHANGED DEC-09 grader (scripts/grade_first_scorer.py's run_sport) against a
storage view in which the NBA outcomes are the mirror bank (FirstScorer/outcomes/) PLUS
the OPS-94 parallel live outcomes (FirstScorer/outcomes_live/) for games the mirror bank
does not have. The mirror path stays authoritative: on any game_id present in both, the
mirror row wins and the live row is dropped. No grader code is modified and no classifier
calls are made -- banked Decision 1 distributions are reused by event_id (D8), so this
run can only settle and grade games whose distributions already exist, plus count the
rest as settled for accrual.

Guard: the artifact is written only with BOTH --execute AND FIRST_SCORER_GRADER_ENABLED=1
(the DEC-09 grader's own gate). Without both, the run is plan-mode: full funnel printed,
nothing written. The artifact lands at FirstScorer/grades/dec09_grade_live_<ts>.json and
carries settlement_path + per-game settlement_source so no later reader can mistake
which path settled a game.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mlb_core import storage  # noqa: E402
from ev import first_scorer_grader as G  # noqa: E402


def _load_runner():
    """scripts/grade_first_scorer.py loaded by path (the repo's script convention)."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "grade_first_scorer", Path(__file__).resolve().parent / "grade_first_scorer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


runner = _load_runner()  # noqa: E402

logger = logging.getLogger("grade_first_scorer_live_settle")
ENV_GATE = "FIRST_SCORER_GRADER_ENABLED"
MIRROR_PREFIX = "FirstScorer/outcomes/basketball_nba/"
LIVE_PREFIX = "FirstScorer/outcomes_live/basketball_nba/"


class MergedOutcomesStorage:
    """Storage proxy: NBA outcomes reads see mirror rows + live-only rows merged.

    Only keys under the mirror outcomes prefix are intercepted; every other read or
    list passes through untouched. Merge rule: mirror wins on game_id."""

    def __init__(self, base):
        self.base = base

    def list_keys(self, prefix):
        return self.base.list_keys(prefix)

    def read_bytes(self, key):
        return self.base.read_bytes(key)

    def read_parquet(self, key):
        df = self.base.read_parquet(key)
        if not (key.startswith(MIRROR_PREFIX) and key.endswith(".parquet")):
            return df
        live_key = LIVE_PREFIX + key.rsplit("/", 1)[-1]
        try:
            live = self.base.read_parquet(live_key)
        except Exception:  # noqa: BLE001 -- no live file for the season: mirror only
            return df
        import pandas as pd
        live_only = live[~live["game_id"].astype(str).isin(set(df["game_id"].astype(str)))]
        if len(live_only) == 0:
            return df
        return pd.concat([df, live_only], ignore_index=True)

    def write_parquet(self, df, key):
        return self.base.write_parquet(df, key)

    def write_bytes(self, data, key):
        return self.base.write_bytes(data, key)


def settlement_sources(storage, games) -> dict:
    """{event_id: 'mirror' | 'live' | None} for priced games, by which bank joins."""
    mirror = G.load_outcomes(storage, G.SPORT_NBA)
    merged = G.load_outcomes(MergedOutcomesStorage(storage), G.SPORT_NBA)
    out = {}
    for g in games:
        if "listed" not in g:
            continue
        if G.join_outcome(g, mirror, G.SPORT_NBA) is not None:
            out[g["event_id"]] = "mirror"
        elif G.join_outcome(g, merged, G.SPORT_NBA) is not None:
            out[g["event_id"]] = "live"
        else:
            out[g["event_id"]] = None
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--execute", action="store_true",
                    help="write the grade artifact (env gate also required)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    execute = bool(args.execute and os.environ.get(ENV_GATE) == "1")
    if args.execute and not execute:
        logger.warning("execute requested but %s != 1: running in PLAN mode", ENV_GATE)

    merged_storage = MergedOutcomesStorage(storage)
    prior = runner.load_prior_classifier(storage)
    games, _ = G.assemble_games(storage, G.SPORT_NBA)
    sources = settlement_sources(storage, games)

    res = runner.run_sport(merged_storage, G.SPORT_NBA, client=None,
                           execute=False, prior=prior)
    for rec in res.get("records", []):
        rec["settlement_source"] = sources.get(rec["event_id"])
    artifact = {"run_at": datetime.now(timezone.utc).isoformat(), "execute": execute,
                "settlement_path": "ops94_live_per_game (parallel; mirror authoritative)",
                "sports": {G.SPORT_NBA: res}}
    print(json.dumps({G.SPORT_NBA: {k: v for k, v in res.items() if k != "records"}},
                     indent=1, default=str))
    settled_by_source = {}
    for rec in res.get("records", []):
        src = rec.get("settlement_source")
        if src:
            settled_by_source[src] = settled_by_source.get(src, 0) + 1
    print("priced games by settlement source:", settled_by_source)
    if execute:
        flat = artifact["sports"][G.SPORT_NBA].pop("records")
        artifact["records"] = flat
        key = f"{runner.GRADES_PREFIX}dec09_grade_live_" \
              f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
        storage.write_bytes(json.dumps(artifact, default=str).encode(), key)
        logger.info("wrote %s", key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
