#!/usr/bin/env python3
"""Build the CBB advanced layer (BNK-21) from banked ESPN data.

Sources (all free, all already in the workspace except 2019-2021, banked by
download_sdv_2019_2021.py):
  - sportsdataverse-data release files (ESPN team box, player box, schedule,
    play-by-play): ~/workspace/beezy/cbb/raw/ for seasons ending 2022..2027,
    ~/workspace/beezy/cbb-advanced/raw_sdv/ for 2019..2021.
  - Torvik published team results: ~/workspace/beezy/cbb-advanced/torvik/
    (joined as reference columns via the beezy team matcher).

Everything in the factor/shot/style tables is COMPUTED from box scores and
play-by-play, not copied from a ratings site. Definitions:
  - possessions (per team-game) = FGA + 0.44*FTA - ORB + TOV  (standard
    box-formula estimate; the same formula MOD-06 used for its poss_formula
    column, with the same turnover-column rule: total_turnovers when it has
    more non-null values than turnovers, else turnovers)
  - eFG% = (FGM + 0.5*3PM) / FGA ; TOV% = TOV / poss ;
    ORB% = ORB / (ORB + opponent DRB) ; FTR = FTA / FGA
  - defensive factors are the opponent's offensive factors
  - shot location: ESPN CBB play-by-play coordinates are unusable (73% null,
    the rest synthetic placeholders - dunks sit at a median 15.7 ft), so
    location comes from the play type text, which is present for every FG
    attempt: rim = LayUpShot + DunkShot + TipShot; midrange = 2pt JumpShot;
    three = any 3pt attempt. Labeled a proxy wherever it appears.
  - game minutes = 40 + 5 * max(0, status_period - 2) from the schedule.

Outputs (tables/):
  team_game_factors.parquet   one row per team-game, 2019..2027
  team_season_factors.parquet one row per team-season, factors from summed
                              counting stats, both ends, + Torvik reference
  team_season_style.parquet   bench minutes %, minutes continuity,
                              experience proxy, position-minute shares
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BEEZY = ROOT.parent
RAW_OLD = BEEZY / "cbb" / "raw"
RAW_NEW = ROOT / "raw_sdv"
TABLES = ROOT / "tables"
YEARS = list(range(2019, 2028))

sys.path.insert(0, str(BEEZY / "cbb-odds-backfill" / "team_match"))
from cbb_team_match import match_teams  # noqa: E402

TB_COLS = [
    "game_id", "season", "game_date", "team_id", "team_location",
    "team_display_name", "team_abbreviation", "team_home_away", "team_score",
    "opponent_team_id", "field_goals_made", "field_goals_attempted",
    "three_point_field_goals_made", "three_point_field_goals_attempted",
    "free_throws_made", "free_throws_attempted", "offensive_rebounds",
    "defensive_rebounds", "assists", "steals", "blocks", "fouls",
    "turnovers", "total_turnovers", "points_in_paint",
]
PBP_COLS = ["game_id", "team_id", "shooting_play", "scoring_play",
            "points_attempted", "type_text", "text"]
PB_COLS = ["season", "athlete_id", "team_id", "team_location", "minutes",
           "starter", "did_not_play", "athlete_position_abbreviation"]


def src_dir(year: int) -> Path:
    return RAW_NEW if year <= 2021 else RAW_OLD


def read_pruned(path: Path, wanted: list) -> pd.DataFrame:
    import pyarrow.parquet as pq

    have = set(pq.ParquetFile(path).schema_arrow.names)
    return pd.read_parquet(path, columns=[c for c in wanted if c in have])


def season_label(y: int) -> str:
    return f"{y - 1}-{str(y)[-2:]}"


def game_factors(year: int) -> pd.DataFrame:
    d = src_dir(year)
    tb = read_pruned(d / f"team_box_{year}.parquet", TB_COLS)
    sch = read_pruned(d / f"mbb_schedule_{year}.parquet",
                      ["id", "status_period", "neutral_site"])
    pbp = read_pruned(d / f"play_by_play_{year}.parquet", PBP_COLS)

    # turnover column rule, identical to MOD-06 build_data.py
    if "total_turnovers" in tb and tb["total_turnovers"].notna().sum() > tb["turnovers"].notna().sum():
        tb["tov"] = tb["total_turnovers"]
    else:
        tb["tov"] = tb["turnovers"]
    tb = tb.rename(columns={
        "team_location": "team_name", "team_score": "points",
        "field_goals_made": "fgm", "field_goals_attempted": "fga",
        "three_point_field_goals_made": "fg3m",
        "three_point_field_goals_attempted": "fg3a",
        "free_throws_made": "ftm", "free_throws_attempted": "fta",
        "offensive_rebounds": "orb", "defensive_rebounds": "drb",
        "assists": "ast", "steals": "stl", "blocks": "blk",
    })
    if "points_in_paint" not in tb:
        tb["points_in_paint"] = np.nan
    # some seasons ship box stats as strings; force numeric (post-rename names)
    for c in ["points", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "orb",
              "drb", "ast", "stl", "blk", "fouls", "points_in_paint", "tov"]:
        if c in tb:
            tb[c] = pd.to_numeric(tb[c], errors="coerce")

    sch = sch.rename(columns={"id": "game_id"})
    sch["game_minutes"] = 40 + 5 * (sch["status_period"].fillna(2) - 2).clip(lower=0)
    tb = tb.merge(sch[["game_id", "game_minutes", "neutral_site"]],
                  on="game_id", how="left")
    tb["game_minutes"] = tb["game_minutes"].fillna(40)

    # play-type shot profile per team-game. Two PBP formats exist in the
    # bank: 2025+ carries points_attempted; 2019-2024 does not, so shot
    # value comes from the play text there ("Three Point Jumper") - on made
    # shots that text flag agrees with score_value 100% of the time.
    if "points_attempted" in pbp.columns and pbp["points_attempted"].notna().any():
        fg = pbp[(pbp["shooting_play"] == True) & (pbp["points_attempted"] >= 2)].copy()  # noqa: E712
        fg["p3"] = fg["points_attempted"] == 3
    else:
        fg = pbp[(pbp["shooting_play"] == True)  # noqa: E712
                 & ~pbp["text"].str.contains("Free Throw", na=False)].copy()
        fg["p3"] = fg["text"].str.contains("Three Point", na=False)
    fg = fg.assign(
        rim=fg["type_text"].isin(["LayUpShot", "DunkShot", "TipShot"]),
        j2=(fg["type_text"] == "JumpShot") & ~fg["p3"],
        made=fg["scoring_play"] == True,  # noqa: E712
    )
    fg["rim_made"] = fg["rim"] & fg["made"]
    fg["j2_made"] = fg["j2"] & fg["made"]
    fg["p3_made"] = fg["p3"] & fg["made"]
    agg = fg.groupby(["game_id", "team_id"]).agg(
        pbp_fga=("made", "size"), rim_att=("rim", "sum"),
        rim_made=("rim_made", "sum"), j2_att=("j2", "sum"),
        j2_made=("j2_made", "sum"), p3_att=("p3", "sum"),
        p3_made=("p3_made", "sum")).reset_index()
    tb = tb.merge(agg, on=["game_id", "team_id"], how="left")

    # opponent counting stats via self-join
    opp_cols = ["fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "orb", "drb",
                "tov", "points", "rim_att", "rim_made", "j2_att", "j2_made",
                "p3_att", "p3_made", "pbp_fga"]
    opp = tb[["game_id", "team_id"] + opp_cols].rename(
        columns={"team_id": "opponent_team_id",
                 **{c: f"opp_{c}" for c in opp_cols}})
    tb = tb.merge(opp, on=["game_id", "opponent_team_id"], how="left")
    tb = tb.rename(columns={"points": "pts", "opp_points": "opp_pts"})

    tb["fg2m"] = tb["fgm"] - tb["fg3m"]
    tb["fg2a"] = tb["fga"] - tb["fg3a"]
    tb["opp_fg2m"] = tb["opp_fgm"] - tb["opp_fg3m"]
    tb["opp_fg2a"] = tb["opp_fga"] - tb["opp_fg3a"]
    tb["poss"] = tb["fga"] + 0.44 * tb["fta"] - tb["orb"] + tb["tov"]
    tb["opp_poss"] = tb["opp_fga"] + 0.44 * tb["opp_fta"] - tb["opp_orb"] + tb["opp_tov"]

    tb["efg"] = (tb["fgm"] + 0.5 * tb["fg3m"]) / tb["fga"]
    tb["tov_pct"] = tb["tov"] / tb["poss"]
    tb["orb_pct"] = tb["orb"] / (tb["orb"] + tb["opp_drb"])
    tb["ftr"] = tb["fta"] / tb["fga"]
    tb["def_efg"] = (tb["opp_fgm"] + 0.5 * tb["opp_fg3m"]) / tb["opp_fga"]
    tb["def_tov_pct"] = tb["opp_tov"] / tb["opp_poss"]
    tb["def_orb_pct"] = tb["opp_orb"] / (tb["opp_orb"] + tb["drb"])
    tb["def_ftr"] = tb["opp_fta"] / tb["opp_fga"]
    tb["pip_avail"] = tb["points_in_paint"].notna().astype(int)
    tb["season"] = year
    tb["season_label"] = season_label(year)
    keep = ["game_id", "season", "season_label", "game_date", "team_id",
            "team_name", "team_display_name", "team_abbreviation",
            "team_home_away", "opponent_team_id", "neutral_site",
            "game_minutes", "pts", "opp_pts", "poss", "opp_poss",
            "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta",
            "orb", "drb", "tov", "ast", "stl", "blk", "fouls",
            "points_in_paint", "pip_avail", "opp_fgm", "opp_fga", "opp_fg2m", "opp_fg2a",
            "opp_fg3m", "opp_fg3a", "opp_ftm", "opp_fta", "opp_orb",
            "opp_drb", "opp_tov", "pbp_fga", "rim_att", "rim_made",
            "j2_att", "j2_made", "p3_att", "p3_made", "opp_pbp_fga",
            "opp_rim_att", "opp_rim_made", "opp_j2_att", "opp_j2_made",
            "opp_p3_att", "opp_p3_made", "efg", "tov_pct", "orb_pct", "ftr",
            "def_efg", "def_tov_pct", "def_orb_pct", "def_ftr"]
    return tb[keep]


def add_profile(df: pd.DataFrame, prefix: str, att: str, made_cols: dict) -> None:
    pass  # profile ratios are computed inline in season_factors


def season_factors(games: pd.DataFrame) -> pd.DataFrame:
    sum_cols = ["poss", "opp_poss", "game_minutes", "pts", "opp_pts", "fgm",
                "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "orb",
                "drb", "tov", "ast", "stl", "blk", "fouls", "points_in_paint",
                "opp_fgm", "opp_fga", "opp_fg2m", "opp_fg2a", "opp_fg3m",
                "opp_fg3a", "opp_ftm", "opp_fta", "opp_orb", "opp_drb",
                "opp_tov", "pbp_fga", "rim_att", "rim_made", "j2_att",
                "j2_made", "p3_att", "p3_made", "opp_pbp_fga", "opp_rim_att",
                "opp_rim_made", "opp_j2_att", "opp_j2_made", "opp_p3_att",
                "opp_p3_made", "pip_avail"]
    g = games.groupby(["season", "season_label", "team_id"]).agg(
        games=("game_id", "nunique"),
        team_name=("team_name", "first"),
        team_display_name=("team_display_name", "first"),
        **{c: (c, "sum") for c in sum_cols}).reset_index()

    def ratios(p: str, fgm, fga, fg3m, fg3a, ftm, fta, tov, poss, orb, odrb,
               fg2m, fg2a, rim_a, rim_m, j2_a, j2_m, p3_a, p3_m, pfga):
        return {
            f"{p}efg": (fgm + 0.5 * fg3m) / fga,
            f"{p}tov_pct": tov / poss,
            f"{p}orb_pct": orb / (orb + odrb),
            f"{p}ftr": fta / fga,
            f"{p}fg_pct": fgm / fga,
            f"{p}fg2_pct": fg2m / fg2a,
            f"{p}fg3_pct": fg3m / fg3a,
            f"{p}ft_pct": ftm / fta,
            f"{p}three_pt_rate": fg3a / fga,
            f"{p}rim_share_pbp": rim_a / pfga,
            f"{p}rim_fg_pct": rim_m / rim_a,
            f"{p}mid_share_pbp": j2_a / pfga,
            f"{p}mid_fg_pct": j2_m / j2_a,
            f"{p}three_share_pbp": p3_a / pfga,
        }

    off = ratios("", g.fgm, g.fga, g.fg3m, g.fg3a, g.ftm, g.fta, g.tov,
                 g.poss, g.orb, g.opp_drb, g.fg2m, g.fg2a, g.rim_att,
                 g.rim_made, g.j2_att, g.j2_made, g.p3_att, g.p3_made,
                 g.pbp_fga)
    dfn = ratios("def_", g.opp_fgm, g.opp_fga, g.opp_fg3m, g.opp_fg3a,
                 g.opp_ftm, g.opp_fta, g.opp_tov, g.opp_poss, g.opp_orb,
                 g.drb, g.opp_fg2m, g.opp_fg2a, g.opp_rim_att, g.opp_rim_made,
                 g.opp_j2_att, g.opp_j2_made, g.opp_p3_att, g.opp_p3_made,
                 g.opp_pbp_fga)
    for k, v in {**off, **dfn}.items():
        g[k] = v
    g["ortg_raw"] = 100 * g.pts / g.poss
    g["drtg_raw"] = 100 * g.opp_pts / g.opp_poss
    g["poss_per_game"] = g.poss / g.games
    g["poss_per_40"] = 40 * g.poss / g.game_minutes
    # points_in_paint exists in the ESPN team box only from 2024 on; before
    # that the share is null, never a silent zero
    g["pip_share"] = np.where(g.pip_avail > 0,
                              g.points_in_paint / g.pts, np.nan)
    g["pbp_shot_coverage"] = g.pbp_fga / g.fga
    return g


def read_torvik(year: int) -> pd.DataFrame:
    """Torvik team results with the 2019-2021 malformed-header repair.

    Those three files merge the last two header columns ("Fun Rk, adjt")
    while data rows carry both values, so a named read silently shifts
    every column (the 'team' column returns conference names). Positional
    repair per the wave-3 build's verified fix: team = col 1, conf = col 2,
    adjoe = col 4, adjde = col 6, barthag = col 8, WAB = 4th from last,
    adjt = last column.
    """
    path = ROOT / "torvik" / f"{year}_team_results.csv"
    tv = pd.read_csv(path)
    if "adjt" in tv.columns:
        return tv[["team", "conf", "adjoe", "adjde", "adjt", "barthag", "WAB"]]
    raw = pd.read_csv(path, header=None, skiprows=1)
    n = raw.shape[1]
    out = pd.DataFrame({"team": raw[1], "conf": raw[2], "adjoe": raw[4],
                        "adjde": raw[6], "barthag": raw[8],
                        "WAB": raw[n - 4], "adjt": raw[n - 1]})
    for c in ["adjoe", "adjde", "barthag", "WAB", "adjt"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


# Documented one-off name-form overrides, applied only where the matcher
# leaves a Torvik team unmatched: Torvik's pre-2023 name for St. Francis
# Brooklyn (ESPN team_id 2597), and ESPN's pre-2023 short name for
# Tarleton State (team_id 2627). Verified by hand against both sources.
TORVIK_OVERRIDES = {"St. Francis NY": 2597, "Tarleton St.": 2627}


def torvik_join(season_df: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for year, sdf in season_df.groupby("season"):
        tv = read_torvik(year)
        name2id = {}
        for _, r in sdf.iterrows():
            name2id.setdefault(str(r.team_name), r.team_id)
            name2id.setdefault(str(r.team_display_name), r.team_id)
        res = match_teams(list(tv.team), list(name2id))
        tv["team_id"] = tv.team.map(
            {t: name2id[ref] for t, ref in res["mapping"].items()})
        for tname, tid in TORVIK_OVERRIDES.items():
            mask = (tv.team == tname) & tv.team_id.isna() & (sdf.team_id == tid).any()
            tv.loc[mask, "team_id"] = tid
        dup = tv.team_id.notna() & tv.team_id.duplicated()
        if dup.any():
            print(f"WARN {year}: Torvik collisions on team_id: "
                  f"{tv.loc[dup, 'team'].tolist()}")
            tv.loc[dup, "team_id"] = np.nan
        cols = tv[["team_id", "team", "conf", "adjoe", "adjde", "adjt",
                   "barthag", "WAB"]].rename(columns={
                       "team": "torvik_team", "conf": "torvik_conf",
                       "WAB": "torvik_wab"})
        frames.append(sdf.merge(cols, on="team_id", how="left"))
        matched = tv.team_id.notna().sum()
        print(f"torvik {year}: {matched}/{len(tv)} matched; "
              f"unmatched: {res['unmatched']}")
    return pd.concat(frames, ignore_index=True)


def style_tables() -> pd.DataFrame:
    per_season = {}
    athlete_minutes = []  # (season, athlete_id, team_id, minutes)
    for year in YEARS:
        d = src_dir(year)
        pb = read_pruned(d / f"player_box_{year}.parquet", PB_COLS)
        pb["minutes"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0)
        played = pb[(pb["did_not_play"] != True) & (pb["minutes"] > 0)]  # noqa: E712
        am = played.groupby(["athlete_id", "team_id"], as_index=False).agg(
            minutes=("minutes", "sum"),
            starter_min=("minutes", lambda s: 0))  # replaced below
        st = played[played["starter"] == True].groupby(  # noqa: E712
            ["athlete_id", "team_id"], as_index=False).agg(
            starter_minutes=("minutes", "sum"))
        am = am.drop(columns=["starter_min"]).merge(
            st, on=["athlete_id", "team_id"], how="left")
        am["starter_minutes"] = am["starter_minutes"].fillna(0)
        am["season"] = year
        athlete_minutes.append(am)
        per_season[year] = played
    am_all = pd.concat(athlete_minutes, ignore_index=True)

    rows = []
    for year in YEARS:
        played = per_season[year]
        am = am_all[am_all.season == year]
        prev_team = {}
        prior_seasons = {}
        if year > YEARS[0]:
            prev = am_all[am_all.season == year - 1]
            prev_team = {(r.athlete_id, r.team_id): r.minutes
                         for r in prev.itertuples()}
            hist = am_all[am_all.season < year]
            prior_seasons = hist.groupby("athlete_id")["season"].nunique().to_dict()
        for team_id, grp in played.groupby("team_id"):
            total = grp["minutes"].sum()
            bench = grp.loc[grp["starter"] != True, "minutes"].sum()  # noqa: E712
            am_t = am[am.team_id == team_id].set_index("athlete_id")
            cont_min = sum(m for a, m in am_t["minutes"].items()
                           if (a, team_id) in prev_team)
            exp_w = sum(m * prior_seasons.get(a, 0)
                        for a, m in am_t["minutes"].items())
            pos = grp.groupby("athlete_position_abbreviation")["minutes"].sum()
            rows.append({
                "season": year, "season_label": season_label(year),
                "team_id": team_id,
                "team_minutes": total,
                "bench_minutes": bench,
                "bench_min_pct": bench / total if total else np.nan,
                "n_players": int((am_t["minutes"] > 0).sum()),
                "n_distinct_starters": int(grp.loc[
                    grp["starter"] == True, "athlete_id"].nunique()),  # noqa: E712
                "minutes_continuity": (cont_min / total
                                       if year > YEARS[0] and total else np.nan),
                "experience_proxy_min_wtd": (exp_w / total if total else np.nan),
                "pos_g_min_share": pos.get("G", 0) / total if total else np.nan,
                "pos_f_min_share": pos.get("F", 0) / total if total else np.nan,
                "pos_c_min_share": pos.get("C", 0) / total if total else np.nan,
            })
    return pd.DataFrame(rows)


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    game_frames = [game_factors(y) for y in YEARS]
    games = pd.concat(game_frames, ignore_index=True)
    games.to_parquet(TABLES / "team_game_factors.parquet", index=False)
    print("team_game_factors rows:", len(games))

    season = season_factors(games)
    season = torvik_join(season)
    season.to_parquet(TABLES / "team_season_factors.parquet", index=False)
    print("team_season_factors rows:", len(season))

    style = style_tables()
    names = season[["season", "team_id", "team_name"]].drop_duplicates()
    style = style.merge(names, on=["season", "team_id"], how="left")
    # a handful of team-seasons have player-box minutes but no team-box row;
    # name them from the player box instead of leaving nulls
    pb_names = {}
    for year in YEARS:
        pb = read_pruned(src_dir(year) / f"player_box_{year}.parquet",
                         ["team_id", "team_location"])
        for tid, nm in pb.drop_duplicates("team_id").itertuples(index=False):
            pb_names[(year, tid)] = nm
    missing = style.team_name.isna()
    style.loc[missing, "team_name"] = [
        pb_names.get((r.season, r.team_id)) for r in style[missing].itertuples()]
    style.to_parquet(TABLES / "team_season_style.parquet", index=False)
    print("team_season_style rows:", len(style))


if __name__ == "__main__":
    main()
