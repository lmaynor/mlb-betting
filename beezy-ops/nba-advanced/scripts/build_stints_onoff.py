#!/usr/bin/env python3
"""BNK: NBA advanced layer, part 1. Clean 5-man stint bank + on/off.

Source: DUCK-02 repaired tables (~/workspace/beezy/refit-program/duck02/),
which repaired the quarantined ramirobentes stint archive (durations rebuilt
from event clocks, rescaled to official game length, points and possessions
reconciled exactly). This script re-exports a clean, validated stint bank for
the target seasons and derives player on/off.

Outputs (~/workspace/beezy/nba-advanced/tables/):
  stints.parquet       clean 5v5 stints, target seasons, reg season + playoffs
  on_off.parquet       player x season x team on/off (regular season) + TOT rows
  team_game.parquet    team-game totals derived from stints (validation aid)
Prints a validation summary JSON to stdout.
"""
import json
import duckdb
import pandas as pd

BEEZY = "/home/hatch/workspace/beezy"
DUCK02 = f"{BEEZY}/refit-program/duck02"
NB = f"{BEEZY}/live-sniper-signals/nba/data"
OUT = f"{BEEZY}/nba-advanced/tables"
SEASONS = ("2023-24", "2024-25", "2025-26")

con = duckdb.connect()
con.execute("set memory_limit='3GB'; set threads=2")

# ---------- stint bank ----------
con.execute(f"""
create or replace temp view stint_raw as
select s.game_id, s.season, s.season_type, s.stint_seq,
       g.home_team_id, g.away_team_id, g.home_tricode, g.away_tricode,
       g.n_periods,
       string_split(s.home_lineup, '-') as home_ids,
       string_split(s.away_lineup, '-') as away_ids,
       s.lineup_resolved, s.duration_seconds,
       s.n_home_poss, s.n_away_poss,
       coalesce(s.home_pts, 0) as home_pts,
       coalesce(s.away_pts, 0) as away_pts,
       (s.home_pts is null) as home_pts_was_null,
       (s.away_pts is null) as away_pts_was_null
from '{DUCK02}/lineup_stint_repaired.parquet' s
join '{NB}/games.parquet' g on g.game_id = s.game_id
where s.season in {SEASONS}
""")

qc = {}
qc["stints_total_target_seasons"] = con.execute("select count(*) from stint_raw").fetchone()[0]
qc["stints_pts_null_with_poss"] = con.execute(
    "select count(*) from stint_raw where (home_pts_was_null and n_home_poss > 0)"
    " or (away_pts_was_null and n_away_poss > 0)").fetchone()[0]

con.execute("""
create or replace temp view stints_clean as
select * from stint_raw
where lineup_resolved
  and len(home_ids) = 5 and len(away_ids) = 5
  and len(list_distinct(home_ids)) = 5 and len(list_distinct(away_ids)) = 5
  and (n_home_poss + n_away_poss) > 0
""")
qc["stints_clean"] = con.execute("select count(*) from stints_clean").fetchone()[0]
qc["stints_dropped"] = qc["stints_total_target_seasons"] - qc["stints_clean"]
qc["drop_reasons"] = con.execute("""
select
  sum(case when not lineup_resolved then 1 else 0 end) as unresolved,
  sum(case when lineup_resolved and (len(home_ids) <> 5 or len(away_ids) <> 5
        or len(list_distinct(home_ids)) <> 5 or len(list_distinct(away_ids)) <> 5)
      then 1 else 0 end) as not_5v5,
  sum(case when lineup_resolved and len(home_ids) = 5 and len(away_ids) = 5
        and (n_home_poss + n_away_poss) = 0 then 1 else 0 end) as zero_poss
from stint_raw""").fetchone()

con.execute(f"""
copy (select game_id, season, season_type, stint_seq,
             home_team_id, away_team_id,
             list_transform(home_ids, lambda x: cast(x as bigint)) as home_players,
             list_transform(away_ids, lambda x: cast(x as bigint)) as away_players,
             duration_seconds, n_home_poss, n_away_poss,
             (n_home_poss + n_away_poss) / 2.0 as poss,
             home_pts, away_pts
      from stints_clean order by game_id, stint_seq)
to '{OUT}/stints.parquet' (format parquet)
""")

# ---------- validation: durations and points per game ----------
val = con.execute("""
with per_game as (
  select s.game_id, s.season, s.season_type,
         sum(s.duration_seconds) as dur,
         sum(s.home_pts) as hpts, sum(s.away_pts) as apts,
         sum(s.n_home_poss) as hposs, sum(s.n_away_poss) as aposs,
         g.final_home_score as fh, g.final_away_score as fa,
         g.n_periods,
         2880 + 300 * (g.n_periods - 4) as official_seconds
  from stints_clean s join games_placeholder g on g.game_id = s.game_id
  group by all
)
select count(*) as games,
       sum(case when abs(dur - official_seconds) < 1.0 then 1 else 0 end) as dur_ok,
       max(abs(dur - official_seconds)) as dur_max_dev,
       sum(case when hpts = fh and apts = fa then 1 else 0 end) as score_exact,
       sum(case when hpts <> fh or apts <> fa then 1 else 0 end) as score_off
from per_game
""".replace("games_placeholder", f"read_parquet('{NB}/games.parquet')")).fetchone()
qc["validation_games"] = val[0]
qc["games_duration_within_1s"] = val[1]
qc["duration_max_dev_s"] = val[2]
qc["games_score_exact_from_clean_stints"] = val[3]
qc["games_score_mismatch"] = val[4]

qc["poss_coverage_clean"] = con.execute("""
select sum((n_home_poss + n_away_poss) / 2.0) as clean_poss,
       (select sum((n_home_poss + n_away_poss) / 2.0) from stint_raw) as raw_poss
from stints_clean""").fetchone()
qc["games_with_unresolved_stints"] = con.execute(
    "select count(distinct game_id) from stint_raw where not lineup_resolved").fetchone()[0]
qc["raw_stints_vs_finals"] = con.execute(f"""
with raw as (
  select game_id, sum(coalesce(home_pts, 0)) as h, sum(coalesce(away_pts, 0)) as a
  from '{DUCK02}/lineup_stint_repaired.parquet'
  where season in {SEASONS} group by 1)
select sum(case when raw.h = g.final_home_score and raw.a = g.final_away_score
             then 1 else 0 end) as exact,
       avg(abs(raw.h - g.final_home_score) + abs(raw.a - g.final_away_score)) as mean_abs_diff,
       max(abs(raw.h - g.final_home_score) + abs(raw.a - g.final_away_score)) as max_abs_diff
from raw join '{NB}/games.parquet' g using (game_id)""").fetchone()

# sample of games for the report
sample = con.execute(f"""
select s.game_id, sum(s.duration_seconds) as dur,
       2880 + 300 * (g.n_periods - 4) as official
from stints_clean s join '{NB}/games.parquet' g on g.game_id = s.game_id
group by all order by random() limit 8
""").fetchall()
qc["duration_sample"] = [(int(a), round(float(b), 1), int(c)) for a, b, c in sample]

# ---------- team-game totals ----------
con.execute(f"""
create or replace temp view team_game as
select game_id, season, home_team_id as team_id, true as is_home,
       sum(n_home_poss) as poss_for, sum(n_away_poss) as poss_against,
       sum(home_pts) as pts_for, sum(away_pts) as pts_against,
       sum(duration_seconds) / 60.0 as game_minutes
from stints_clean group by all
union all
select game_id, season, away_team_id, false,
       sum(n_away_poss), sum(n_home_poss),
       sum(away_pts), sum(home_pts),
       sum(duration_seconds) / 60.0
from stints_clean group by all
""")
con.execute(f"copy (select * from team_game order by game_id, team_id) to '{OUT}/team_game.parquet' (format parquet)")

# ---------- on/off (regular season) ----------
pg = con.execute(f"""
select person_id, season, team_id, game_id,
       coalesce(minutes_official, minutes) as minutes,
       team_pts_on_floor as pts_for_on, opp_pts_on_floor as pts_against_on,
       team_poss_on_floor as poss_for_on, opp_poss_on_floor as poss_against_on
from '{DUCK02}/player_game_repaired.parquet'
where season in {SEASONS} and season_type = 'regular_season'
""").fetchdf()
tg = con.execute("select * from team_game where season in {}".format(SEASONS)).fetchdf()
tg = tg[tg["game_id"].isin(set(pg["game_id"]))]  # regular season games only via pg membership

on = pg.groupby(["person_id", "season", "team_id"], as_index=False).agg(
    games=("game_id", "nunique"), minutes_on=("minutes", "sum"),
    pts_for_on=("pts_for_on", "sum"), pts_against_on=("pts_against_on", "sum"),
    poss_for_on=("poss_for_on", "sum"), poss_against_on=("poss_against_on", "sum"),
    game_ids=("game_id", lambda s: list(s)))
# team totals over exactly the games the player has a row for (rostered games)
tg_idx = tg.set_index(["game_id", "team_id"])
tot_rows = []
for r in on.itertuples():
    sub = tg_idx.loc[[(g, r.team_id) for g in r.game_ids]]
    tot_rows.append((sub["pts_for"].sum(), sub["pts_against"].sum(),
                     sub["poss_for"].sum(), sub["poss_against"].sum(),
                     sub["game_minutes"].sum()))
on[["pts_for_team", "pts_against_team", "poss_for_team", "poss_against_team",
    "team_game_minutes"]] = tot_rows
on = on.drop(columns=["game_ids"])

def ratings(df, suffix):
    df[f"ortg_{suffix}"] = 100 * df[f"pts_for_{suffix}"] / df[f"poss_for_{suffix}"]
    df[f"drtg_{suffix}"] = 100 * df[f"pts_against_{suffix}"] / df[f"poss_against_{suffix}"]
    df[f"net_{suffix}"] = df[f"ortg_{suffix}"] - df[f"drtg_{suffix}"]
    return df

on["pts_for_off"] = on["pts_for_team"] - on["pts_for_on"]
on["pts_against_off"] = on["pts_against_team"] - on["pts_against_on"]
on["poss_for_off"] = on["poss_for_team"] - on["poss_for_on"]
on["poss_against_off"] = on["poss_against_team"] - on["poss_against_on"]
on["minutes_off"] = on["team_game_minutes"] - on["minutes_on"]
on = ratings(on, "on")
on = ratings(on, "off")
on["on_off_net"] = on["net_on"] - on["net_off"]
on["row_type"] = "team"

# TOT rows for traded players (sum across teams; off is still well defined)
multi = on.groupby(["person_id", "season"]).filter(lambda d: len(d) > 1)
if len(multi):
    tot = multi.groupby(["person_id", "season"], as_index=False).agg(
        games=("games", "sum"), minutes_on=("minutes_on", "sum"),
        pts_for_on=("pts_for_on", "sum"), pts_against_on=("pts_against_on", "sum"),
        poss_for_on=("poss_for_on", "sum"), poss_against_on=("poss_against_on", "sum"),
        pts_for_team=("pts_for_team", "sum"), pts_against_team=("pts_against_team", "sum"),
        poss_for_team=("poss_for_team", "sum"), poss_against_team=("poss_against_team", "sum"),
        team_game_minutes=("team_game_minutes", "sum"))
    tot["team_id"] = -1
    tot["pts_for_off"] = tot["pts_for_team"] - tot["pts_for_on"]
    tot["pts_against_off"] = tot["pts_against_team"] - tot["pts_against_on"]
    tot["poss_for_off"] = tot["poss_for_team"] - tot["poss_for_on"]
    tot["poss_against_off"] = tot["poss_against_team"] - tot["poss_against_on"]
    tot["minutes_off"] = tot["team_game_minutes"] - tot["minutes_on"]
    tot = ratings(tot, "on")
    tot = ratings(tot, "off")
    tot["on_off_net"] = tot["net_on"] - tot["net_off"]
    tot["row_type"] = "tot"
    on = pd.concat([on, tot[on.columns]], ignore_index=True)

names = con.execute(f"""
select person_id, any_value(player_name) as player_name
from '{DUCK02}/player_game_repaired.parquet' group by 1
""").fetchdf()
on = on.merge(names, on="person_id", how="left")
on = on.sort_values(["season", "person_id", "row_type", "team_id"])
on.to_parquet(f"{OUT}/on_off.parquet", index=False)
qc["on_off_rows"] = len(on)
qc["on_off_players"] = int(on["person_id"].nunique())
qc["onoff_minutes_check"] = {
    "max_abs_min_on_plus_off_minus_team": float((on["minutes_on"] + on["minutes_off"] - on["team_game_minutes"]).abs().max())
}
print(json.dumps(qc, indent=1, default=str))
