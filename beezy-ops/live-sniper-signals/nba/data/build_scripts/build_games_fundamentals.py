#!/usr/bin/env python3
"""Games table + pre-tip fundamentals + verification.

- Home/away teams and final scores from the built PBP events (home team
  re-derived from the raw v3 location column).
- Game dates + independent final-score verification from the ESPN
  scoreboard sweep (raw/espn_scoreboard_days.jsonl), matched on
  (home tricode, away tricode, final score).
- Pre-tip fundamentals: rolling prior-10-game and expanding prior means
  of ORtg/DRtg/pace/3PA rate/FT rate/TOV rate/OREB rate per team-game,
  computed strictly from games before tipoff (history carries across
  season boundaries within the assembled dataset; nothing before
  2022-23 exists by the ruling's cutoff). Rest days / back-to-back from
  game dates.

Outputs: games.parquet, pretip_fundamentals.parquet, verification.json
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")
RAW = BASE / "raw" / "shufinskiy"

# teamId -> tricode derived empirically from the source CSVs'
# (teamId, teamTricode) co-occurrence; a from-memory map used in the
# first run of this script was wrong (e.g. GSW is 1610612744).
TEAM_TRI = {int(k): v for k, v in json.loads(
    (Path(__file__).parent / "team_id_map.json").read_text()).items()}
ESPN_ABBR = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA",
             "NO": "NOP", "WSH": "WAS"}

SEASON_FILES = [
    ("2022-23", "train", "nbastatsv3_2022.csv", "nbastatsv3_po_2022.csv"),
    ("2023-24", "train", "nbastatsv3_2023.csv", "nbastatsv3_po_2023.csv"),
    ("2024-25", "train", "nbastatsv3_2024.csv", "nbastatsv3_po_2024.csv"),
    ("2025-26", "oos", "nbastatsv3_2025.csv", "nbastatsv3_po_2025.csv"),
]


def espn_index():
    rows = []
    errors = 0
    for line in (BASE / "raw" / "espn_scoreboard_days.jsonl").open():
        rec = json.loads(line)
        if rec.get("error"):
            errors += 1
        for ev in rec.get("events", []):
            if not ev.get("completed"):
                continue
            h, a = ev.get("home") or {}, ev.get("away") or {}
            try:
                hs, as_ = int(h.get("score")), int(a.get("score"))
            except (TypeError, ValueError):
                continue
            rows.append({
                "espn_game_id": str(ev["espn_game_id"]),
                "espn_date": pd.Timestamp(ev["date"]),
                "home_tri": ESPN_ABBR.get(h.get("abbr"), h.get("abbr")),
                "away_tri": ESPN_ABBR.get(a.get("abbr"), a.get("abbr")),
                "espn_home_score": hs, "espn_away_score": as_,
                "season": rec["season"],
            })
    df = pd.DataFrame(rows)
    df["game_date"] = df["espn_date"].dt.tz_convert("America/New_York").dt.date
    print(f"ESPN index: {len(df)} completed games, {errors} day errors")
    return df


def pbp_games():
    """Game list from built events + raw location pass for home team."""
    frames = []
    for season, split, reg, po in SEASON_FILES:
        for fname, stype in [(reg, "regular_season"), (po, "playoffs")]:
            raw = pd.read_csv(RAW / fname,
                              usecols=["gameId", "teamId", "location",
                                       "scoreHome", "scoreAway"],
                              low_memory=False)
            raw["scoreHome"] = pd.to_numeric(raw["scoreHome"], errors="coerce")
            raw["scoreAway"] = pd.to_numeric(raw["scoreAway"], errors="coerce")
            raw[["scoreHome", "scoreAway"]] = raw.groupby("gameId")[
                ["scoreHome", "scoreAway"]].ffill()
            g = raw.groupby("gameId")
            home = raw[(raw["location"] == "h") & (raw["teamId"] > 0)] \
                .groupby("gameId")["teamId"].first()
            last = g.tail(1).set_index("gameId")
            teams = raw[raw["teamId"] > 0].groupby("gameId")["teamId"].unique()
            rows = pd.DataFrame({
                "game_id": last.index.astype(np.int64),
                "season": season, "season_type": stype, "split": split,
                "home_team_id": home.reindex(last.index).values,
                "final_home_score": last["scoreHome"].ffill().values,
                "final_away_score": last["scoreAway"].ffill().values,
            })
            rows["away_team_id"] = [
                int([t for t in teams[gid] if t != h][0])
                if len(teams[gid]) == 2 else 0
                for gid, h in zip(rows["game_id"], rows["home_team_id"])]
            frames.append(rows)
    df = pd.concat(frames, ignore_index=True)
    df["home_tricode"] = df["home_team_id"].map(TEAM_TRI)
    df["away_tricode"] = df["away_team_id"].map(TEAM_TRI)
    return df


def match_dates(games: pd.DataFrame, espn: pd.DataFrame, stats=None):
    games = games.copy()
    games["game_date"] = pd.Series([None] * len(games), dtype=object,
                                    index=games.index)
    games["espn_game_id"] = None
    games["espn_final_home"] = np.nan
    games["espn_final_away"] = np.nan
    key = ["home_tri", "away_tri", "espn_home_score", "espn_away_score"]
    espn = espn.sort_values("espn_date").reset_index(drop=True)
    espn["_used"] = False
    lookup = {}
    for i, r in espn.iterrows():
        lookup.setdefault((r["home_tri"], r["away_tri"],
                           r["espn_home_score"], r["espn_away_score"]),
                          []).append(i)
    matched = 0
    for gi, g in games.sort_values("game_id").iterrows():
        k = (g["home_tricode"], g["away_tricode"],
             int(g["final_home_score"]), int(g["final_away_score"]))
        for ci in lookup.get(k, []):
            if not espn.at[ci, "_used"]:
                espn.at[ci, "_used"] = True
                games.at[gi, "game_date"] = espn.at[ci, "game_date"]
                games.at[gi, "espn_game_id"] = espn.at[ci, "espn_game_id"]
                games.at[gi, "espn_final_home"] = espn.at[ci, "espn_home_score"]
                games.at[gi, "espn_final_away"] = espn.at[ci, "espn_away_score"]
                matched += 1
                break
    games["final_score_source"] = "score_columns"
    if stats is not None:
        # Second pass for games whose raw score columns are defective:
        # match on stitched totals (possession points + orphan FT
        # points) with <=2 pts tolerance per team, unique unused ESPN
        # candidate only. The event stream and ESPN are independent
        # witnesses here; the column finals are the broken witness.
        # Known cases: 22301202 (columns 119-112, stitched/ESPN
        # 122-112) and 22500232 (columns frozen at 60-55, stitched
        # 124-113 vs ESPN 123-112).
        pts = {(int(g), int(t)): float(v) for g, t, v in
               zip(stats["game_id"], stats["team_id"], stats["points_for"])}
        for gi, g in games[games["espn_game_id"].isna()].iterrows():
            sh = pts.get((int(g["game_id"]), int(g["home_team_id"])))
            sa = pts.get((int(g["game_id"]), int(g["away_team_id"])))
            if sh is None or sa is None:
                continue
            cand = espn[(espn["home_tri"] == g["home_tricode"])
                        & (espn["away_tri"] == g["away_tricode"])
                        & (~espn["_used"])
                        & ((espn["espn_home_score"] - sh).abs() <= 2)
                        & ((espn["espn_away_score"] - sa).abs() <= 2)]
            if len(cand) == 1:
                ci = cand.index[0]
                espn.at[ci, "_used"] = True
                games.at[gi, "game_date"] = espn.at[ci, "game_date"]
                games.at[gi, "espn_game_id"] = espn.at[ci, "espn_game_id"]
                games.at[gi, "espn_final_home"] = espn.at[ci, "espn_home_score"]
                games.at[gi, "espn_final_away"] = espn.at[ci, "espn_away_score"]
                games.at[gi, "final_home_score"] = espn.at[ci, "espn_home_score"]
                games.at[gi, "final_away_score"] = espn.at[ci, "espn_away_score"]
                games.at[gi, "final_score_source"] = "stitched_tolerance_espn"
                matched += 1
    games["score_match"] = (
        (games["espn_final_home"] == games["final_home_score"])
        & (games["espn_final_away"] == games["final_away_score"]))
    games["game_date"] = pd.to_datetime(games["game_date"])
    print(f"matched {matched}/{len(games)} PBP games to ESPN dates")
    return games, espn


def team_game_aggregates(games):
    """Per team-game counting stats, computed partition by partition
    to bound memory (the full event set is ~2.6M rows; loading it at
    once OOM-killed this build on the 6 GB VM). Games never span
    partitions, so per-partition aggregates are exact.
    Returns (stats, totals, cnt, pcnt, per)."""
    # Load orphan points per season WITHOUT qc.update(): the QC files
    # are keyed by season_type at top level, so update() would keep
    # only the last season's orphans (a bug that silently dropped
    # orphan points for 2022-23..2024-25 until the reconciliation
    # check caught it).
    orphans = {}
    for season, split, *_ in SEASON_FILES:
        qc_s = json.loads((BASE / f"qc_core_{season}.json").read_text())
        for stype_qc in qc_s.values():
            for gid, v in stype_qc["per_game"].items():
                orphans[int(gid)] = v["orphan_points"]
    stats_frames, cnt_l, pcnt_l, per_l = [], [], [], []
    total_events = total_poss = 0
    poss_by_split = {}
    for season, split, *_ in SEASON_FILES:
        for stype in ["regular_season", "playoffs"]:
            ev = pd.read_parquet(
                BASE / "events" / f"season={season}" / f"season_type={stype}" / "data.parquet")
            poss = pd.read_parquet(
                BASE / "possessions" / f"season={season}" / f"season_type={stype}" / "data.parquet")
            stats_frames.append(aggregates(ev, poss, orphans, games))
            cnt_l.append(ev.groupby("game_id").size().rename("n_events"))
            pcnt_l.append(poss.groupby("game_id").size()
                          .rename("n_possessions"))
            per_l.append(ev.groupby("game_id")["period"].max()
                         .rename("n_periods"))
            total_events += len(ev)
            total_poss += len(poss)
            poss_by_split[split] = poss_by_split.get(split, 0) + len(poss)
            del ev, poss
    stats = pd.concat(stats_frames, ignore_index=True)
    totals = {"events": total_events, "possessions": total_poss,
              "possessions_by_split": poss_by_split}
    return stats, totals, pd.concat(cnt_l), pd.concat(pcnt_l), \
        pd.concat(per_l)


def aggregates(ev, poss, orphans, games):
    gm = games.set_index("game_id")
    rows = []
    poss = poss.rename(columns={"offense_team_id": "team_id"})
    poss_g = poss.groupby(["game_id", "team_id"])
    poss_cnt = poss_g.size().rename("possessions")
    poss_pts = poss_g["poss_points_exact"].sum().rename("poss_points")
    ev_fg = ev[ev["event_type"].isin(
        ["FG_MAKE_2PT", "FG_MAKE_3PT", "FG_MISS_2PT", "FG_MISS_3PT"])]
    fga = ev_fg.groupby(["game_id", "team_id"]).size().rename("fga")
    fgm = ev[ev["event_type"].isin(["FG_MAKE_2PT", "FG_MAKE_3PT"])] \
        .groupby(["game_id", "team_id"]).size().rename("fgm")
    tpa = ev[ev["event_type"].isin(["FG_MAKE_3PT", "FG_MISS_3PT"])] \
        .groupby(["game_id", "team_id"]).size().rename("tpa")
    ft = ev[(ev["event_type"] == "FREE_THROW") & (ev["ft_kind"] != "technical")]
    fta = ft.groupby(["game_id", "team_id"]).size().rename("fta")
    ftm = ft[ft["ft_made"] == True].groupby(["game_id", "team_id"]).size().rename("ftm")  # noqa: E712
    tov = ev[ev["event_type"] == "TURNOVER"].groupby(
        ["game_id", "team_id"]).size().rename("tov")
    oreb = ev[(ev["event_type"] == "REBOUND") & (ev["reb_offensive"] == True)] \
        .groupby(["game_id", "team_id"]).size().rename("oreb")  # noqa: E712
    dreb = ev[(ev["event_type"] == "REBOUND") & (ev["reb_offensive"] == False)] \
        .groupby(["game_id", "team_id"]).size().rename("dreb")  # noqa: E712
    periods = ev.groupby("game_id")["period"].max().rename("n_periods")
    stats = pd.concat([poss_cnt, poss_pts, fga, fgm, tpa, fta, ftm, tov,
                       oreb, dreb], axis=1).fillna(0).reset_index()
    # Drop stitcher-artifact rows with offense team 0 (2 possessions in
    # the whole dataset, games 22200323 and 42300303, where a possession
    # opened on an event with no team). They stay in the possessions
    # parquet, flagged by offense_team_id=0, but must not enter stats.
    stats = stats[stats["team_id"] > 0]
    # NOTE: stats team_id is float64 after the concat/fillna, so the
    # orphan lookup must cast to int before stringifying — without the
    # cast, str(float) never matches the QC JSON keys and every orphan
    # point is silently dropped (caught by the reconciliation check).
    stats["points_for"] = stats["poss_points"] + [
        orphans.get(int(g), {}).get(str(int(t)), 0)
        for g, t in zip(stats["game_id"], stats["team_id"])]
    stats = stats.merge(periods, on="game_id", how="left")
    stats["minutes"] = 48 + 5 * (stats["n_periods"] - 4)
    # opponent mirror for against-stats
    opp = stats[["game_id", "team_id", "possessions", "points_for", "dreb"]] \
        .rename(columns={"team_id": "opp_team_id", "possessions": "opp_possessions",
                         "points_for": "points_against", "dreb": "opp_dreb"})
    stats = stats.merge(opp, on=["game_id"], how="left")
    stats = stats[stats["team_id"] != stats["opp_team_id"]]
    stats["ortg"] = 100 * stats["points_for"] / stats["possessions"]
    stats["drtg"] = 100 * stats["points_against"] / stats["opp_possessions"]
    stats["pace"] = stats["possessions"] * 48 / stats["minutes"]
    stats["tpa_rate"] = stats["tpa"] / stats["fga"]
    stats["ft_rate"] = stats["fta"] / stats["fga"]
    stats["tov_rate"] = stats["tov"] / stats["possessions"]
    stats["oreb_rate"] = stats["oreb"] / (stats["oreb"] + stats["opp_dreb"])
    return stats


METRICS = ["ortg", "drtg", "pace", "tpa_rate", "ft_rate", "tov_rate", "oreb_rate"]


def fundamentals(stats, games):
    g = games[["game_id", "season", "season_type", "split", "game_date",
               "home_team_id", "away_team_id"]]
    df = stats.merge(g, on="game_id", how="left")
    df["is_home"] = df["team_id"] == df["home_team_id"]
    df["opponent_team_id"] = np.where(df["is_home"], df["away_team_id"],
                                      df["home_team_id"])
    df["game_date"] = pd.to_datetime(df["game_date"])
    df = df.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
    grp = df.groupby("team_id", sort=False)
    df["days_rest"] = grp["game_date"].diff().dt.days - 1
    df["is_back_to_back"] = df["days_rest"] == 0
    df["prior_games_used"] = grp.cumcount()
    for m in METRICS:
        prior = grp[m].shift(1)
        df[f"roll10_{m}"] = prior.groupby(df["team_id"]).transform(
            lambda s: s.rolling(10, min_periods=1).mean())
        df[f"exp_{m}"] = prior.groupby(df["team_id"]).transform(
            lambda s: s.expanding(min_periods=1).mean())
    keep = ["game_id", "season", "season_type", "split", "game_date",
            "team_id", "opponent_team_id", "is_home", "days_rest",
            "is_back_to_back", "prior_games_used"] + \
        [f"roll10_{m}" for m in METRICS] + [f"exp_{m}" for m in METRICS]
    out = df[keep].copy()
    out["tricode"] = out["team_id"].map(TEAM_TRI)
    return out.sort_values(["game_date", "game_id", "team_id"])


def _reconciliation(stats, games):
    """Stitched points (possessions + orphan FTs) vs final score, per
    team-game. The end-to-end arithmetic check on the whole pipeline."""
    fin = games.set_index("game_id")
    diffs = []
    for _, r in stats.iterrows():
        g = fin.loc[r["game_id"]]
        f = g["final_home_score"] if r["team_id"] == g["home_team_id"] \
            else g["final_away_score"]
        diffs.append(abs(float(r["points_for"]) - float(f)))
    return {"team_games": len(diffs),
            "exact": int(sum(1 for d in diffs if d == 0)),
            "off_by_1": int(sum(1 for d in diffs if d == 1)),
            "off_by_2": int(sum(1 for d in diffs if d == 2)),
            "off_by_more": int(sum(1 for d in diffs if d > 2)),
            "max_abs_diff": float(max(diffs)) if diffs else 0.0}


def main():
    espn = espn_index()
    games = pbp_games()
    # team-game stats + per-game counts from built partitions
    stats, totals, cnt, pcnt, per = team_game_aggregates(games)
    games, espn = match_dates(games, espn, stats)
    games = games.merge(cnt, on="game_id", how="left") \
                 .merge(pcnt, on="game_id", how="left") \
                 .merge(per, on="game_id", how="left")
    games["source"] = "nbastats_v3"
    games.to_parquet(BASE / "games.parquet", index=False)

    stats_out = stats.merge(
        games[["game_id", "game_date"]], on="game_id", how="left")
    stats_out.to_parquet(BASE / "team_game_stats.parquet", index=False)
    fund = fundamentals(stats, games)
    fund.to_parquet(BASE / "pretip_fundamentals.parquet", index=False)

    ver = {
        "pbp_games_by_season_type": {
            f"{k[0]}|{k[1]}": int(v) for k, v in games.groupby(
                ["season", "season_type"]).size().items()},
        "espn_games_total": int(len(espn)),
        "espn_games_unmatched_to_pbp": int((~espn["_used"]).sum()),
        "pbp_games_matched_to_espn": int(games["espn_game_id"].notna().sum()),
        "pbp_games_total": int(len(games)),
        "score_match_all_matched": bool(games.loc[
            games["espn_game_id"].notna(), "score_match"].all()),
        "total_events": int(totals["events"]),
        "total_possessions": int(totals["possessions"]),
        "possessions_by_split": {
            str(k): int(v) for k, v in totals["possessions_by_split"].items()},
        "fundamentals_rows": int(len(fund)),
        "final_score_source_counts": games["final_score_source"]
            .value_counts().to_dict(),
        "reconciliation": _reconciliation(stats, games),
    }
    (BASE / "verification.json").write_text(json.dumps(ver, indent=1, default=str))
    print(json.dumps(ver, indent=1, default=str))


if __name__ == "__main__":
    main()
