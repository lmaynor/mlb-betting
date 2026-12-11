#!/usr/bin/env python
"""DUCK-01: one-pass out-of-core materialization for the per-market refit program.

Sources (read-only):
  NBA: ~/workspace/beezy/live-sniper-signals/nba/data/{events,possessions,games.parquet}
  CBB: ~/workspace/beezy/cbb/data/{possessions,team_game_logs.parquet,games.parquet}
Outputs (zstd parquet) under ~/workspace/beezy/refit-program/duck01/.
No pandas anywhere; DuckDB streaming SQL only.
"""
import duckdb, os, time

NB = '/home/hatch/workspace/beezy/live-sniper-signals/nba/data'
CB = '/home/hatch/workspace/beezy/cbb/data'
OUT = '/home/hatch/workspace/beezy/refit-program/duck01'
os.makedirs(OUT, exist_ok=True)

con = duckdb.connect()
con.execute("SET memory_limit='1.2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='/home/hatch/workspace/.tmp-duckdb'")
con.execute("SET preserve_insertion_order=false")

EV = f"read_parquet('{NB}/events/*/*/data.parquet', hive_partitioning=true)"
PO = f"read_parquet('{NB}/possessions/*/*/data.parquet', hive_partitioning=true)"
GM = f"read_parquet('{NB}/games.parquet')"
CPO = f"read_parquet('{CB}/possessions/*/data.parquet', hive_partitioning=true)"
CLG = f"read_parquet('{CB}/team_game_logs.parquet')"

def run(label, sql):
    t = time.time()
    con.execute(sql)
    print(f"{label}: done in {time.time()-t:.1f}s", flush=True)

# ---------------------------------------------------------------- roster
# One row per (game, player): published last name + team (modal team_id).
con.execute(f"""
CREATE OR REPLACE TEMP TABLE roster AS
SELECT game_id, person_id,
       arg_max(player_name, cnt) AS player_name,
       arg_max(team_id, cnt) AS team_id
FROM (SELECT game_id, person_id, player_name, team_id, count(*) AS cnt
      FROM {EV}
      WHERE person_id > 0 AND player_name IS NOT NULL AND team_id > 0
      GROUP BY ALL)
GROUP BY game_id, person_id
""")
print("roster built", flush=True)

# ---------------------------------------------------------------- assists
# Assists exist only as "(<Lastname> N AST)" credits on FG_MAKE descriptions.
# Resolve the assister within the shooter's team in that game; unresolved
# credits (0 or >1 roster matches) are counted, never guessed.
con.execute(f"""
CREATE OR REPLACE TEMP TABLE ast_credits AS
SELECT e.game_id,
       CASE WHEN count(DISTINCT r.person_id) = 1 THEN max(r.person_id) END AS assister_id,
       count(*) AS n_makes_credited
FROM {EV} e
LEFT JOIN roster r
  ON r.game_id = e.game_id AND r.team_id = e.team_id
 AND r.player_name = regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1)
WHERE e.event_type IN ('FG_MAKE_2PT','FG_MAKE_3PT')
  AND e.description LIKE '% AST)%'
GROUP BY e.game_id, regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1), e.team_id
""")
# NOTE: grouping above is per (game, assister-name, team); rebuild cleanly below.
con.execute("DROP TABLE ast_credits")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE ast_by_player AS
SELECT game_id, assister_id, sum(n_makes) AS ast
FROM (
  SELECT e.game_id,
         (SELECT person_id FROM roster r
           WHERE r.game_id = e.game_id AND r.team_id = e.team_id
             AND r.player_name = regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1)
           LIMIT 1) AS assister_id,
         count(*) AS n_makes,
         count(DISTINCT r2.person_id) AS n_matches
  FROM {EV} e
  LEFT JOIN roster r2
    ON r2.game_id = e.game_id AND r2.team_id = e.team_id
   AND r2.player_name = regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1)
  WHERE e.event_type IN ('FG_MAKE_2PT','FG_MAKE_3PT')
    AND e.description LIKE '% AST)%'
  GROUP BY e.game_id, regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1), e.team_id
) WHERE n_matches = 1 AND assister_id IS NOT NULL
GROUP BY game_id, assister_id
""")
tot_cred = con.execute(f"""SELECT count(*) FROM {EV} WHERE event_type IN ('FG_MAKE_2PT','FG_MAKE_3PT') AND description LIKE '% AST)%'""").fetchone()[0]
res_cred = con.execute("SELECT coalesce(sum(ast),0) FROM ast_by_player").fetchone()[0]
print(f"assist credits: {res_cred} resolved of {tot_cred} credited makes", flush=True)

# ---------------------------------------------------------------- 1. player_game
run("player_game", f"""
COPY (
WITH ev AS (
  SELECT game_id, person_id,
    sum(points_scored)::FLOAT AS pts,
    count(*) FILTER (WHERE event_type='FG_MAKE_2PT')::FLOAT AS fgm2,
    count(*) FILTER (WHERE event_type IN ('FG_MAKE_2PT','FG_MISS_2PT'))::FLOAT AS fga2,
    count(*) FILTER (WHERE event_type='FG_MAKE_3PT')::FLOAT AS fgm3,
    count(*) FILTER (WHERE event_type IN ('FG_MAKE_3PT','FG_MISS_3PT'))::FLOAT AS fga3,
    count(*) FILTER (WHERE event_type='FREE_THROW' AND ft_made)::FLOAT AS ftm,
    count(*) FILTER (WHERE event_type='FREE_THROW')::FLOAT AS fta,
    count(*) FILTER (WHERE event_type='FREE_THROW' AND coalesce(ft_kind,'') <> 'technical')::FLOAT AS fta_nontech,
    count(*) FILTER (WHERE event_type='REBOUND' AND reb_offensive AND NOT reb_is_team)::FLOAT AS oreb,
    count(*) FILTER (WHERE event_type='REBOUND' AND NOT reb_offensive AND NOT reb_is_team)::FLOAT AS dreb,
    count(*) FILTER (WHERE event_type='STEAL')::FLOAT AS stl,
    count(*) FILTER (WHERE event_type='BLOCK')::FLOAT AS blk,
    count(*) FILTER (WHERE event_type='TURNOVER')::FLOAT AS tov,
    count(*) FILTER (WHERE event_type='FOUL')::FLOAT AS pf
  FROM {EV} WHERE person_id > 0 GROUP BY game_id, person_id
),
expo_raw AS (
  SELECT game_id, pid AS person_id, is_home_side,
         duration_seconds, offense_team_id, poss_points_exact
  FROM (SELECT *, unnest(home_on_court) AS pid, true AS is_home_side FROM {PO}
        UNION ALL
        SELECT *, unnest(away_on_court) AS pid, false AS is_home_side FROM {PO})
),
expo AS (
  SELECT p.game_id, p.person_id,
    any_value(p.is_home_side) AS is_home_side,
    sum(p.duration_seconds)::FLOAT AS seconds_on_floor,
    count(*)::FLOAT AS poss_on_floor,
    count(*) FILTER (WHERE (p.offense_team_id = g.home_team_id) = p.is_home_side)::FLOAT AS team_poss_on_floor,
    count(*) FILTER (WHERE (p.offense_team_id = g.home_team_id) <> p.is_home_side)::FLOAT AS opp_poss_on_floor,
    sum(p.poss_points_exact) FILTER (WHERE (p.offense_team_id = g.home_team_id) = p.is_home_side)::FLOAT AS team_pts_on_floor,
    sum(p.poss_points_exact) FILTER (WHERE (p.offense_team_id = g.home_team_id) <> p.is_home_side)::FLOAT AS opp_pts_on_floor
  FROM expo_raw p JOIN {GM} g ON g.game_id = p.game_id
  GROUP BY p.game_id, p.person_id
),
universe AS (
  SELECT game_id, person_id FROM roster
  UNION
  SELECT game_id, person_id FROM expo
),
starters AS (
  SELECT game_id, pid FROM (
    SELECT game_id, unnest(home_on_court) AS pid FROM {PO} WHERE poss_seq = 1
    UNION ALL
    SELECT game_id, unnest(away_on_court) AS pid FROM {PO} WHERE poss_seq = 1)
)
SELECT g.game_id, g.season, g.season_type, g.split,
       u.person_id, r.player_name,
       coalesce(r.team_id, CASE WHEN x.is_home_side THEN g.home_team_id ELSE g.away_team_id END) AS team_id,
       CASE WHEN coalesce(r.team_id, CASE WHEN x.is_home_side THEN g.home_team_id ELSE g.away_team_id END) = g.home_team_id
            THEN g.away_team_id ELSE g.home_team_id END AS opp_team_id,
       (coalesce(r.team_id, CASE WHEN x.is_home_side THEN g.home_team_id ELSE g.away_team_id END) = g.home_team_id) AS is_home,
       (s.pid IS NOT NULL) AS started,
       coalesce(ev.pts,0) AS pts, coalesce(ev.fgm2,0) AS fgm2, coalesce(ev.fga2,0) AS fga2,
       coalesce(ev.fgm3,0) AS fgm3, coalesce(ev.fga3,0) AS fga3,
       (coalesce(ev.fgm2,0) + coalesce(ev.fgm3,0)) AS fgm, (coalesce(ev.fga2,0) + coalesce(ev.fga3,0)) AS fga,
       coalesce(ev.ftm,0) AS ftm, coalesce(ev.fta,0) AS fta, coalesce(ev.fta_nontech,0) AS fta_nontech,
       coalesce(ev.oreb,0) AS oreb, coalesce(ev.dreb,0) AS dreb, (coalesce(ev.oreb,0) + coalesce(ev.dreb,0)) AS reb,
       coalesce(a.ast, 0)::FLOAT AS ast,
       coalesce(ev.stl,0) AS stl, coalesce(ev.blk,0) AS blk, coalesce(ev.tov,0) AS tov, coalesce(ev.pf,0) AS pf,
       x.seconds_on_floor, (x.seconds_on_floor / 60.0)::FLOAT AS minutes,
       x.poss_on_floor, x.team_poss_on_floor, x.opp_poss_on_floor,
       x.team_pts_on_floor, x.opp_pts_on_floor
FROM universe u
JOIN {GM} g ON g.game_id = u.game_id AND g.split IN ('train','oos')
LEFT JOIN ev ON ev.game_id = u.game_id AND ev.person_id = u.person_id
LEFT JOIN roster r ON r.game_id = u.game_id AND r.person_id = u.person_id
LEFT JOIN ast_by_player a ON a.game_id = u.game_id AND a.assister_id = u.person_id
LEFT JOIN expo x ON x.game_id = u.game_id AND x.person_id = u.person_id
LEFT JOIN starters s ON s.game_id = u.game_id AND s.pid = u.person_id
) TO '{OUT}/player_game.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# ---------------------------------------------------------------- 2. lineup_stint
run("lineup_stint", f"""
COPY (
WITH seq AS (
  SELECT p.*,
    array_to_string(list_sort(home_on_court), '-') AS home_key,
    array_to_string(list_sort(away_on_court), '-') AS away_key
  FROM {PO} p
),
marked AS (
  SELECT *,
    CASE WHEN home_key IS DISTINCT FROM lag(home_key) OVER w
           OR away_key IS DISTINCT FROM lag(away_key) OVER w
         THEN 1 ELSE 0 END AS is_new
  FROM seq WINDOW w AS (PARTITION BY game_id ORDER BY poss_seq)
),
grp AS (
  SELECT *, sum(is_new) OVER (PARTITION BY game_id ORDER BY poss_seq) AS stint_seq
  FROM marked
)
SELECT g.game_id, g.season, g.season_type, g.split,
       grp.stint_seq,
       any_value(grp.home_key) AS home_lineup,
       any_value(grp.away_key) AS away_lineup,
       bool_and(grp.lineup_resolved) AS lineup_resolved,
       count(*)::FLOAT AS n_poss,
       count(*) FILTER (WHERE grp.offense_team_id = g.home_team_id)::FLOAT AS n_home_poss,
       count(*) FILTER (WHERE grp.offense_team_id = g.away_team_id)::FLOAT AS n_away_poss,
       sum(grp.duration_seconds)::FLOAT AS duration_seconds,
       min(grp.start_abs)::FLOAT AS start_abs,
       max(grp.start_abs + grp.duration_seconds)::FLOAT AS end_abs,
       sum(grp.poss_points_exact) FILTER (WHERE grp.offense_team_id = g.home_team_id)::FLOAT AS home_pts,
       sum(grp.poss_points_exact) FILTER (WHERE grp.offense_team_id = g.away_team_id)::FLOAT AS away_pts
FROM grp JOIN {GM} g ON g.game_id = grp.game_id AND g.split IN ('train','oos')
GROUP BY g.game_id, g.season, g.season_type, g.split, grp.stint_seq
) TO '{OUT}/lineup_stint.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# ---------------------------------------------------------------- 3a. hunting inputs
run("hunting_inputs", f"""
COPY (
WITH win AS (  -- state entering the final 6:00 of Q4
  SELECT game_id, person_id,
    sum(points_scored)::FLOAT AS pts_in,
    count(*) FILTER (WHERE event_type='REBOUND' AND NOT reb_is_team)::FLOAT AS reb_in,
    count(*) FILTER (WHERE event_type='STEAL')::FLOAT AS stl_in,
    count(*) FILTER (WHERE event_type='BLOCK')::FLOAT AS blk_in
  FROM {EV}
  WHERE person_id > 0 AND (period < 4 OR (period = 4 AND clock_seconds > 360))
  GROUP BY game_id, person_id
),
ast_in AS (
  SELECT game_id, assister_id, sum(n_makes) AS ast_in
  FROM (
    SELECT e.game_id,
           (SELECT person_id FROM roster r
             WHERE r.game_id = e.game_id AND r.team_id = e.team_id
               AND r.player_name = regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1)
             LIMIT 1) AS assister_id,
           count(*) AS n_makes,
           count(DISTINCT r2.person_id) AS n_matches
    FROM {EV} e
    LEFT JOIN roster r2
      ON r2.game_id = e.game_id AND r2.team_id = e.team_id
     AND r2.player_name = regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1)
    WHERE e.event_type IN ('FG_MAKE_2PT','FG_MAKE_3PT') AND e.description LIKE '% AST)%'
      AND (e.period < 4 OR (e.period = 4 AND e.clock_seconds > 360))
    GROUP BY e.game_id, regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1), e.team_id
  ) WHERE n_matches = 1 AND assister_id IS NOT NULL
  GROUP BY game_id, assister_id
),
bnd AS (  -- score at the last event before the Q4 6:00 boundary
  SELECT game_id, score_home, score_away FROM (
    SELECT game_id, score_home, score_away,
           row_number() OVER (PARTITION BY game_id ORDER BY event_seq DESC) AS rn
    FROM {EV}
    WHERE (period < 4 OR (period = 4 AND clock_seconds > 360)) AND score_home IS NOT NULL
  ) WHERE rn = 1
),
fin AS (
  SELECT t.game_id, t.person_id, t.pts AS pts_final, t.reb AS reb_final, a.ast AS ast_final
  FROM (SELECT game_id, person_id, sum(points_scored)::FLOAT AS pts,
               count(*) FILTER (WHERE event_type='REBOUND' AND NOT reb_is_team)::FLOAT AS reb
        FROM {EV} WHERE person_id > 0 GROUP BY game_id, person_id) t
  LEFT JOIN ast_by_player a ON a.game_id = t.game_id AND a.assister_id = t.person_id
)
SELECT w.game_id, g.season, g.season_type, r.person_id, r.player_name, r.team_id,
       w.pts_in, w.reb_in, coalesce(ai.ast_in, 0)::FLOAT AS ast_in, w.stl_in, w.blk_in,
       b.score_home AS home_score_at_boundary, b.score_away AS away_score_at_boundary,
       (CASE WHEN r.team_id = g.home_team_id THEN b.score_home - b.score_away
             ELSE b.score_away - b.score_home END)::FLOAT AS margin_for_at_boundary,
       f.pts_final, f.reb_final, coalesce(f.ast_final, 0)::FLOAT AS ast_final
FROM win w
JOIN roster r ON r.game_id = w.game_id AND r.person_id = w.person_id
JOIN {GM} g ON g.game_id = w.game_id AND g.split IN ('train','oos')
LEFT JOIN ast_in ai ON ai.game_id = w.game_id AND ai.assister_id = w.person_id
LEFT JOIN bnd b ON b.game_id = w.game_id
LEFT JOIN fin f ON f.game_id = w.game_id AND f.person_id = w.person_id
WHERE (w.pts_in >= 10 AND (w.reb_in BETWEEN 8 AND 9 OR coalesce(ai.ast_in,0) BETWEEN 8 AND 9))
   OR (w.reb_in >= 10 AND (w.pts_in BETWEEN 8 AND 9 OR coalesce(ai.ast_in,0) BETWEEN 8 AND 9))
   OR (coalesce(ai.ast_in,0) >= 10 AND (w.pts_in BETWEEN 8 AND 9 OR w.reb_in BETWEEN 8 AND 9))
) TO '{OUT}/hunting_inputs.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# ---------------------------------------------------------------- 3b. jump ball log
run("jump_ball_log", f"""
COPY (
WITH jb AS (
  SELECT game_id, action_number, period, clock_seconds, event_seq,
         person_id, team_id, description
  FROM {EV} WHERE event_type = 'JUMP_BALL'
),
grp AS (
  SELECT game_id, action_number,
         min(period) AS period, max(clock_seconds) AS clock_seconds,
         min(event_seq) AS first_event_seq,
         list(person_id ORDER BY event_seq) AS jumper_ids,
         arg_min(team_id, event_seq) AS first_jumper_team_id,
         arg_min(description, event_seq) AS description,
         regexp_extract(arg_min(description, event_seq), 'Tip to (.+)$', 1) AS tip_to_name
  FROM jb GROUP BY game_id, action_number
),
res AS (
  SELECT g.*,
         (SELECT person_id FROM roster r WHERE r.game_id = g.game_id
            AND r.player_name = g.tip_to_name LIMIT 1) AS tip_to_person_id,
         (SELECT team_id FROM roster r WHERE r.game_id = g.game_id
            AND r.player_name = g.tip_to_name LIMIT 1) AS winner_team_id,
         (SELECT count(DISTINCT person_id) FROM roster r WHERE r.game_id = g.game_id
            AND r.player_name = g.tip_to_name) AS tip_to_matches
  FROM grp g
)
SELECT r.game_id, gm.season, gm.season_type, r.period,
       (r.period = 1 AND r.first_event_seq = (SELECT min(first_event_seq) FROM res r2 WHERE r2.game_id = r.game_id)) AS is_opening_tip,
       r.jumper_ids[1] AS jumper1_id,
       CASE WHEN len(r.jumper_ids) > 1 THEN r.jumper_ids[2] END AS jumper2_id,
       r.tip_to_name, r.tip_to_person_id, r.winner_team_id,
       (r.tip_to_matches = 1) AS tip_to_resolved,
       r.description
FROM res r JOIN {GM} gm ON gm.game_id = r.game_id AND gm.split IN ('train','oos')
) TO '{OUT}/jump_ball_log.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# ---------------------------------------------------------------- 3c. period splits
run("period_splits", f"""
COPY (
WITH pp AS (
  SELECT p.game_id, p.offense_team_id,
    count(*) FILTER (WHERE p.start_period = 1)::FLOAT AS q1_poss,
    sum(p.poss_points_exact) FILTER (WHERE p.start_period = 1)::FLOAT AS q1_pts,
    sum(p.duration_seconds) FILTER (WHERE p.start_period = 1)::FLOAT AS q1_seconds,
    count(*) FILTER (WHERE p.start_period <= 2)::FLOAT AS h1_poss,
    sum(p.poss_points_exact) FILTER (WHERE p.start_period <= 2)::FLOAT AS h1_pts,
    sum(p.duration_seconds) FILTER (WHERE p.start_period <= 2)::FLOAT AS h1_seconds,
    count(*)::FLOAT AS game_poss,
    sum(p.poss_points_exact)::FLOAT AS game_pts
  FROM {PO} p GROUP BY p.game_id, p.offense_team_id
)
SELECT g.game_id, g.season, g.season_type, g.split,
       t.offense_team_id AS team_id, (t.offense_team_id = g.home_team_id) AS is_home, t.opp_id AS opp_team_id,
       t.q1_poss, t.q1_pts, o.q1_pts AS q1_opp_pts, (t.q1_pts - o.q1_pts) AS q1_margin,
       (t.q1_pts + o.q1_pts) AS q1_total, (t.q1_seconds / 60.0)::FLOAT AS q1_minutes,
       t.h1_poss, t.h1_pts, o.h1_pts AS h1_opp_pts, (t.h1_pts - o.h1_pts) AS h1_margin,
       (t.h1_pts + o.h1_pts) AS h1_total, (t.h1_seconds / 60.0)::FLOAT AS h1_minutes,
       t.game_poss, t.game_pts, o.game_pts AS game_opp_pts
FROM (SELECT pp.*, CASE WHEN pp.offense_team_id = g2.home_team_id THEN g2.away_team_id ELSE g2.home_team_id END AS opp_id
      FROM pp JOIN {GM} g2 ON g2.game_id = pp.game_id) t
JOIN pp o ON o.game_id = t.game_id AND o.offense_team_id = t.opp_id
JOIN {GM} g ON g.game_id = t.game_id AND g.split IN ('train','oos')
) TO '{OUT}/period_splits.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# ---------------------------------------------------------------- 4. cbb team game
run("cbb_team_game", f"""
COPY (
WITH pa AS (
  SELECT game_id, season, team_id,
    count(*)::FLOAT AS poss_pbp,
    sum(points)::FLOAT AS pts_pbp,
    sum(fgm2)::FLOAT AS fgm2_pbp, sum(fga2)::FLOAT AS fga2_pbp,
    sum(fgm3)::FLOAT AS fgm3_pbp, sum(fga3)::FLOAT AS fga3_pbp,
    sum(ftm)::FLOAT AS ftm_pbp, sum(fta)::FLOAT AS fta_pbp,
    sum(orb)::FLOAT AS orb_pbp
  FROM {CPO} GROUP BY game_id, season, team_id
)
SELECT l.game_id, l.season, l.season_label, l.game_date, l.season_type,
       l.team_id, l.team_name, l.team_abbrev, l.home_away, l.opp_id, l.neutral_site,
       l.poss::FLOAT AS poss, l.poss_source,
       p.poss_pbp, p.pts_pbp,
       l.points::FLOAT AS points, l.opp_points::FLOAT AS opp_points,
       l.fgm::FLOAT AS fgm, l.fga::FLOAT AS fga,
       l.fg3m::FLOAT AS fg3m, l.fg3a::FLOAT AS fg3a,
       l.ftm::FLOAT AS ftm, l.fta::FLOAT AS fta,
       l.orb::FLOAT AS orb, l.drb::FLOAT AS drb, l.tov::FLOAT AS tov,
       l.ast::FLOAT AS ast, l.stl::FLOAT AS stl, l.blk::FLOAT AS blk, l.fouls::FLOAT AS fouls,
       p.fgm2_pbp, p.fga2_pbp, p.fgm3_pbp, p.fga3_pbp, p.ftm_pbp, p.fta_pbp, p.orb_pbp,
       l.ppp::FLOAT AS ppp, l.efg::FLOAT AS efg_pct, l.tov_pct::FLOAT AS tov_pct,
       l.orb_pct::FLOAT AS orb_pct, l.ftr::FLOAT AS ft_rate,
       ((p.fgm2_pbp + p.fgm3_pbp + 0.5 * p.fgm3_pbp) / nullif(p.fga2_pbp + p.fga3_pbp, 0))::FLOAT AS efg_pct_pbp,
       (p.fta_pbp / nullif(p.fga2_pbp + p.fga3_pbp, 0))::FLOAT AS ft_rate_pbp
FROM {CLG} l
LEFT JOIN pa p ON p.game_id = l.game_id AND p.team_id = l.team_id
) TO '{OUT}/cbb_team_game.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

print("ALL BUILDS DONE", flush=True)
