#!/usr/bin/env python3
"""Enrich the built v3 events with the two sibling shufinskiy families
and cross-check the stitcher against the CDN feed's own segmentation.

1. Shot fields from the raw nbastatsv3 CSVs (same rows the events were
   built from): shot_distance_ft, shot_x_legacy, shot_y_legacy, joined
   on (game_id, action_id). These columns existed in the source but
   were not carried into the first events build.
2. time_actual_utc from the cdnnba family (cdn.nba.com liveData PBP):
   real UTC timestamps per action, joined on (game_id, action_number).
   The CDN feed folds block/steal credits into the parent row, so v3
   annotation rows that share the parent's actionNumber inherit its
   timestamp. Join quality (match rate, period/clock agreement) is
   measured per file and recorded; a file below 95% match is skipped.
3. Possession cross-check: the CDN `possession` team field segments
   each game into league-feed possessions. Per-game segment counts
   (split on period boundaries and possession==0 separators) are
   compared with the stitched possession counts.

Holdout (ESPN) partitions receive the new columns as nulls: the ESPN
feed carries neither shot coordinates nor UTC action timestamps.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")
RAW = BASE / "raw" / "shufinskiy"
FILES = [
    ("2022-23", "regular_season", "nbastatsv3_2022.csv", "cdnnba_2022.csv"),
    ("2022-23", "playoffs", "nbastatsv3_po_2022.csv", "cdnnba_po_2022.csv"),
    ("2023-24", "regular_season", "nbastatsv3_2023.csv", "cdnnba_2023.csv"),
    ("2023-24", "playoffs", "nbastatsv3_po_2023.csv", "cdnnba_po_2023.csv"),
    ("2024-25", "regular_season", "nbastatsv3_2024.csv", "cdnnba_2024.csv"),
    ("2024-25", "playoffs", "nbastatsv3_po_2024.csv", "cdnnba_po_2024.csv"),
    ("2025-26", "regular_season", "nbastatsv3_2025.csv", "cdnnba_2025.csv"),
    ("2025-26", "playoffs", "nbastatsv3_po_2025.csv", "cdnnba_po_2025.csv"),
]
NEW_COLS = ["shot_distance_ft", "shot_x_legacy", "shot_y_legacy",
            "time_actual_utc"]


def cdn_segments(cdn):
    """Per (game, team) possession-segment counts from the CDN feed,
    using the validator's counting (C-17): within a game, possession==0
    is forward-filled, and a segment starts whenever the filled
    possession team changes."""
    cdn = cdn.sort_values(["gameId", "orderNumber"], kind="mergesort")
    fill = cdn.groupby("gameId")["possession"].transform(
        lambda s: s.replace(0, np.nan).ffill())
    counts = {}
    prev_g, prev_v = None, 0
    for g, v in zip(cdn["gameId"].values, fill.values):
        if v != v:  # still NaN (leading zeros)
            continue
        v = int(v)
        if g != prev_g or v != prev_v:
            counts[(int(g), v)] = counts.get((int(g), v), 0) + 1
            prev_g, prev_v = g, v
    return counts


def main():
    report = {"files": {}, "possession_crosscheck": {}}
    seg_all = {}
    for season, stype, v3f, cdnf in FILES:
        ev_path = BASE / "events" / f"season={season}" / \
            f"season_type={stype}" / "data.parquet"
        ev = pd.read_parquet(ev_path)
        # 1) shot fields from raw v3
        raw = pd.read_csv(RAW / v3f, usecols=["gameId", "actionId",
                                              "shotDistance", "xLegacy",
                                              "yLegacy"], low_memory=False)
        raw = raw.drop_duplicates(subset=["gameId", "actionId"])
        ev = ev.merge(raw.rename(columns={
            "gameId": "game_id", "actionId": "action_id",
            "shotDistance": "shot_distance_ft", "xLegacy": "shot_x_legacy",
            "yLegacy": "shot_y_legacy"}),
            on=["game_id", "action_id"], how="left", sort=False)
        # 2) cdnnba timestamps + possession segments
        cdn = pd.read_csv(RAW / cdnf, usecols=[
            "gameId", "actionNumber", "orderNumber", "period", "clock",
            "timeActual", "possession"], low_memory=False)
        dup = int(cdn.duplicated(subset=["gameId", "actionNumber"]).sum())
        cmap = cdn.drop_duplicates(subset=["gameId", "actionNumber"]) \
            .set_index(["gameId", "actionNumber"])
        key = pd.MultiIndex.from_frame(ev[["game_id", "action_number"]])
        matched = key.isin(cmap.index)
        match_rate = float(matched.mean())
        agree = np.nan
        if matched.sum() > 1000:
            samp = ev[matched].sample(min(20000, int(matched.sum())),
                                      random_state=1)
            csub = cmap.loc[pd.MultiIndex.from_frame(
                samp[["game_id", "action_number"]])]
            agree = float((csub["period"].values == samp["period"].values)
                          .mean())
        # Per-game gating: a game is enriched only when >=95% of its
        # rows find a CDN twin (the 2025-26 playoffs CDN file covers
        # only 60 of 85 games; the other 25 keep null timestamps
        # rather than dropping the whole partition's enrichment).
        ev["_matched"] = matched
        per_game = ev.groupby("game_id")["_matched"].mean()
        good_games = per_game[per_game >= 0.95].index
        ev["time_actual_utc"] = cmap["timeActual"].reindex(key).values
        ev["time_actual_utc"] = pd.to_datetime(
            ev["time_actual_utc"], utc=True, format="ISO8601")
        ev.loc[~ev["game_id"].isin(good_games), "time_actual_utc"] = pd.NaT
        ev = ev.drop(columns=["_matched"])
        entry = {"cdn_rows": int(len(cdn)), "cdn_dup_action_numbers": dup,
                 "time_join_match_rate": match_rate,
                 "period_agreement_on_matched_sample": agree,
                 "games_total": int(ev["game_id"].nunique()),
                 "games_enriched": int(len(good_games)),
                 "enriched": bool(len(good_games) > 0)}
        ev.to_parquet(ev_path, index=False)
        report["files"][f"{season}|{stype}"] = entry
        seg_all.update(cdn_segments(cdn))
        print(season, stype, entry, flush=True)

    # 3) possession cross-check vs stitched counts
    diffs, per_team_diffs, n_games = [], [], 0
    for season, stype, *_ in FILES:
        poss = pd.read_parquet(BASE / "possessions" / f"season={season}" /
                               f"season_type={stype}" / "data.parquet",
                               columns=["game_id", "offense_team_id"])
        mine = poss.groupby(["game_id", "offense_team_id"]).size()
        cdn_games = {gg for (gg, _) in seg_all}
        games = [g for g in poss["game_id"].unique() if g in cdn_games]
        for g in games:
            cdn_tot = sum(v for (gg, _), v in seg_all.items() if gg == g)
            my_tot = int(mine.loc[g].sum()) if g in mine.index else 0
            diffs.append(abs(cdn_tot - my_tot))
            n_games += 1
            for t in mine.loc[g].index if g in mine.index else []:
                per_team_diffs.append(abs(
                    seg_all.get((int(g), int(t)), 0) - int(mine.loc[(g, t)])))
    d = np.array(diffs)
    report["possession_crosscheck"] = {
        "games_compared": n_games,
        "mean_abs_total_diff": float(d.mean()),
        "median_abs_total_diff": float(np.median(d)),
        "pct_games_within_3": float((d <= 3).mean() * 100),
        "pct_games_within_6": float((d <= 6).mean() * 100),
        "max_abs_total_diff": int(d.max()),
        "mean_abs_per_team_diff": float(np.mean(per_team_diffs)),
    }
    (BASE / "cdnnba_crosscheck.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report["possession_crosscheck"], indent=1))

    # holdout partitions: add null columns for schema consistency
    hpath = BASE / "events" / "season=2026-27" / \
        "season_type=regular_season" / "data.parquet"
    if hpath.exists():
        h = pd.read_parquet(hpath)
        for c in ["shot_distance_ft", "shot_x_legacy", "shot_y_legacy"]:
            if c not in h.columns:
                h[c] = np.float64(np.nan)
        if "time_actual_utc" not in h.columns:
            h["time_actual_utc"] = pd.Series(
                pd.NaT, index=h.index, dtype="datetime64[ns, UTC]")
        h.to_parquet(hpath, index=False)
        print("holdout events: null enrichment columns added")


if __name__ == "__main__":
    main()
