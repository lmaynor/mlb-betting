"""MOD-45 forward prediction producer for the price-outlier shadow card.

Runs the FROZEN ATTD v2 walk-forward one step forward: fold parameters fit
on train seasons <= 2025 exactly as in fold B, then the 2026 season is
predicted causally week by week and the target week's predictions are
written as a parquet (game_id, player_id, position, p_anytime) for
outlier_card.py. The position column carries the model's own row position
so the card's RB revert (frozen_blend.py; AI Studio ruling section 6) can
be applied from the prediction rows themselves as well as the registry.
Nothing is refit beyond the model's own causal fold procedure; the card's
band recalibration and blend weight stay frozen in outlier_card.py.

Forward-slate construction (the historical grader's slate is conditional
on same-week participation, which does not exist pregame — build report
deviation 3). For the target week this producer injects:
  - team_games rows from the schedules bank (identity columns only;
    off_tds/plays are read only by the post-prediction observer),
  - a candidate player universe = the most recent banked participation
    week (snap_counts/player_stats identities), remapped to the target
    week's game_ids, plus target-week injury-report names,
  - target-week injury rows from the injury poller's timestamped snapshot
    (detection-time source; vacate fractions via the model's own
    injury_vacate_fraction).

CONDITIONING CAVEAT (recorded wherever the output is used): the nflverse
bank currently ends at Week 12 of 2026, so model state and the candidate
universe condition on data through Week 12; Week 13 participation is not
yet banked. The actual_tds columns in the fold output for the target week
are remapped-universe artifacts and are NEVER read — only p_anytime is
exported.

Memory: governed by the standing gate — run only at >= 1.5 GB
MemAvailable (this script checks and refuses below it).
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

import attd_v2
from attd_v2 import ATTDv2Model, AttdV2Config, build_league_table_from_cache, \
    injury_vacate_fraction, normalize_position

PKG = Path(__file__).resolve().parent
CACHE = Path("/home/hatch/workspace/beezy/modeling-build1-cache")
NFLVERSE = CACHE / "NFL" / "nflverse"
INJ_DIR = Path("/home/hatch/workspace/beezy/nfl-injuries/upstream")
MEM_GATE_MB = 1536


def mem_available_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def inject_forward_week(tables, season: int, week: int) -> dict:
    sched = tables["schedules"]
    day = sched[(sched["season"] == season) & (sched["week"] == week)
                & (sched["game_type"] == "REG")]
    game_by_team = {}
    tg_rows = []
    for r in day.itertuples(index=False):
        for team, opp in ((r.away_team, r.home_team), (r.home_team, r.away_team)):
            game_by_team[team] = r.game_id
            tg_rows.append({"game_id": r.game_id, "season": season, "week": week,
                            "team": team, "opponent": opp, "off_tds": np.nan,
                            "plays": np.nan, "home_team": r.home_team,
                            "away_team": r.away_team, "location": r.location,
                            "gameday": r.gameday,
                            "is_home": int(team == r.home_team), "is_neutral": 0})
    tables["team_games"] = pd.concat(
        [tables["team_games"], pd.DataFrame(tg_rows)], ignore_index=True)

    # Candidate universe: most recent banked participation week, remapped.
    ps = tables["player_stats"]; sc = tables["snap_counts"]
    last_week = int(ps[ps["season"] == season]["week"].max())
    for name, df in (("player_stats", ps), ("snap_counts", sc)):
        sub = df[(df["season"] == season) & (df["week"] == last_week)].copy()
        sub["week"] = week
        sub["game_id"] = sub["team"].map(game_by_team)
        sub = sub[sub["game_id"].notna()]
        tables[name] = pd.concat([df, sub], ignore_index=True)

    # Target-week injuries from the poller's latest timestamped snapshot.
    snaps = sorted(glob.glob(str(INJ_DIR / "snapshots" / f"injuries_{season}__*.csv")))
    snap = pd.read_csv(snaps[-1], low_memory=False)
    wk = snap[(snap["season"] == season) & (snap["week"] == week)].copy()
    wk["gsis_id"] = wk["gsis_id"].astype(str)
    wk["pos_norm"] = wk["position"].map(normalize_position)
    wk["vacate_frac"] = [injury_vacate_fraction(r, p) for r, p in
                         zip(wk["report_status"], wk["practice_status"])]
    inj_cols = ["season", "week", "game_type", "team", "gsis_id", "position",
                "report_status", "practice_status", "pos_norm", "vacate_frac"]
    tables["injuries"] = pd.concat(
        [tables["injuries"], wk[inj_cols]], ignore_index=True)
    return {"games": sorted(day["game_id"].unique().tolist()),
            "universe_source_week": last_week,
            "injury_snapshot": snaps[-1], "injury_rows": int(len(wk))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, default=14)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    avail = mem_available_mb()
    if avail < MEM_GATE_MB:
        raise SystemExit(f"memory gate: {avail} MB available < {MEM_GATE_MB} MB; "
                         "fit not started (standing gate, no fleet process touched)")
    print(f"memory gate OK: {avail} MB available", flush=True)

    tables = build_league_table_from_cache(
        NFLVERSE, seasons=[2021, 2022, 2023, 2024, 2025, args.season],
        season_types=("REG",))
    info = inject_forward_week(tables, args.season, args.week)
    print(f"forward week injected: {json.dumps(info)}", flush=True)

    model = ATTDv2Model(AttdV2Config())
    preds = model.fit_and_predict_fold(
        tables, train_seasons=[2021, 2022, 2023, 2024, 2025],
        grade_season=args.season)
    wk = preds[preds["week"] == args.week]
    out = wk[["game_id", "player_id", "position", "p_anytime"]].copy()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(args.out, index=False)
    print(f"wrote {len(out)} predictions for {args.season} week {args.week} "
          f"to {args.out}", flush=True)


if __name__ == "__main__":
    main()
