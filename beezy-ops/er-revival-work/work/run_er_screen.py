"""MLB earned-runs revival: grade the AN earned_runs cell with the RES-09
discovery screen's own machinery (scripts/discovery_screen.py imported
unmodified), adding the one missing piece RES-09 lacked — an earned_runs
outcome column, sourced from the sports-leader export's MLB pitching game
logs (ESPN-derived), banked under Research/sportsleader_export/.

Nothing in the repo is modified; every screen definition (panel gate,
fail-closed settle, trailing features, walk-forward, scoring, verdict) is
the screen's own.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/workspace/mlb-betting-fixes/scripts"))
import discovery_screen as DS  # noqa: E402

WORK = os.path.expanduser("~/workspace/beezy/er-revival-work")
CACHE = os.path.join(WORK, "cache")
OUT = os.path.join(WORK, "outputs")
os.makedirs(OUT, exist_ok=True)


def build_er_adapter() -> dict:
    """Actuals frame in the screen's normalized shape, from the export logs.

    Identity is the screen's own convention: normalized player name
    (name_key); ESPN player_id retained only so _namesakes can fail-close
    shared names. Dates are the export's game_date (local game date — the
    convention the settle join rate itself validates against the AN slate
    date, and cross-checked against Statcast game_date in the fidelity
    script). game_map is built from the export's games file in ESPN team
    dialect; `alias` maps the AN panel's abbreviations to that dialect.
    """
    logs = pd.read_parquet(os.path.join(WORK, "work", "pitching_logs_all.parquet"))
    logs["date"] = logs["game_date"].astype(str)
    logs["name_key"] = logs["player_name"].map(DS.norm_name)
    a = logs.rename(columns={"earned_runs": "earned_runs"})[
        ["date", "name_key", "team_abbr", "game_id", "player_id", "earned_runs"]
    ].copy()
    a["played"] = True
    a["earned_runs"] = a["earned_runs"].astype(float)
    games = pd.concat(
        [pd.read_parquet(os.path.join(WORK, "data", "mlb", "games", f"{y}.parquet"))
         for y in range(2021, 2027)],
        ignore_index=True,
    )
    gmap = {r.game_id: frozenset({r.home_team_abbr, r.away_team_abbr})
            for r in games.itertuples(index=False)}
    # AN -> ESPN dialect, only where they differ (verified empirically in the
    # run log: AN's OAK is ESPN's ATH across all export seasons; ARI matches).
    alias = {"OAK": "ATH"}
    return {"actuals": a, "ambiguous": DS._namesakes(a), "game_map": gmap,
            "alias": alias}


def season_of(dates: pd.Series) -> pd.Series:
    return dates.str.slice(0, 4)


def main() -> int:
    frames = DS.load_market_frames(CACHE, "mlb", "earned_runs")
    raw = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    cov = {"raw_rows": int(len(raw))}
    if len(raw):
        cov["raw_dates"] = int(raw["date"].nunique())
        cov["raw_date_min"] = str(raw["date"].min())
        cov["raw_date_max"] = str(raw["date"].max())
        cov["raw_books"] = sorted(int(b) for b in raw["book_id"].unique())
        quoted = raw.drop_duplicates(["date", "event_id", "player_name"])
        cov["raw_pitcher_games_quoted"] = int(quoted.shape[0])
        cov["raw_by_season"] = quoted.groupby(season_of(quoted["date"])).size().to_dict()

    adapter = build_er_adapter()
    actuals = adapter["actuals"]
    cov["export_log_rows"] = int(len(actuals))
    cov["export_ambiguous_names"] = sorted(adapter["ambiguous"])

    result = {"coverage": cov, "runs": {}}
    for min_books in (1, 4):
        panel, counts = DS.build_panel(frames, min_books=min_books,
                                       date_mode=DS.DATE_MODE["mlb"])
        settled, scounts = DS.settle(panel, actuals, "earned_runs",
                                     game_map=adapter["game_map"],
                                     alias=adapter["alias"])
        s = settled[settled["y"].notna()].copy()
        run = {"min_books": min_books, "panel_counts": counts,
               "panel_rows": int(len(panel)), "settle_counts": scounts,
               "settled_rows": int(len(s)),
               "settled_by_season": (s.groupby(season_of(s["date"])).size().to_dict()
                                     if len(s) else {}),
               "panel_by_season": (panel.groupby(season_of(panel["date"])).size().to_dict()
                                   if len(panel) else {})}
        if min_books == 4:
            s.to_parquet(os.path.join(OUT, "er_settled_panel.parquet"))
            feat = DS.trailing_features(actuals, "earned_runs", s, adapter["ambiguous"])
            oos = DS.walk_forward(feat)
            oos.to_parquet(os.path.join(OUT, "er_oos.parquet"))
            m = DS.score_cell(oos)
            v, reasons = DS.verdict(m)
            run["n_oos_pre_floor"] = int(len(oos))
            run["metrics"] = {k: (None if isinstance(vv, float) and not np.isfinite(vv)
                                  else vv) for k, vv in m.items()}
            run["verdict"] = v
            run["verdict_reasons"] = reasons
            # settled outcome distribution for the memo
            if len(s):
                run["line_distribution"] = s["line"].value_counts().sort_index().to_dict()
                run["over_rate"] = float(s["y"].mean())
                run["mean_actual_er"] = float(s["actual"].mean())
        result["runs"][f"min_books_{min_books}"] = run
        print(f"min_books={min_books}: panel={len(panel)} settled={len(s)} "
              f"verdict={run.get('verdict', 'diagnostic only')}", flush=True)

    with open(os.path.join(OUT, "er_screen_result.json"), "w") as fh:
        json.dump(result, fh, indent=1, default=str)
    print(json.dumps(result["runs"]["min_books_4"].get("metrics", {}), indent=1, default=str))
    print("verdict:", result["runs"]["min_books_4"].get("verdict"),
          result["runs"]["min_books_4"].get("verdict_reasons"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
