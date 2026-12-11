#!/usr/bin/env python
"""DUCK-01 verification: fresh session, reload outputs, reconcile vs source."""
import duckdb
con = duckdb.connect()
con.execute("SET memory_limit='1.2GB'"); con.execute("SET threads=2")
con.execute("SET temp_directory='/home/hatch/workspace/.tmp-duckdb'")
NB = '/home/hatch/workspace/beezy/live-sniper-signals/nba/data'
CB = '/home/hatch/workspace/beezy/cbb/data'
O = '/home/hatch/workspace/beezy/refit-program/duck01'
EV = f"read_parquet('{NB}/events/*/*/data.parquet', hive_partitioning=true)"
PO = f"read_parquet('{NB}/possessions/*/*/data.parquet', hive_partitioning=true)"

print("== row counts ==")
for f in ['player_game','lineup_stint','hunting_inputs','jump_ball_log','period_splits','cbb_team_game']:
    n = con.execute(f"SELECT count(*) FROM read_parquet('{O}/{f}.parquet')").fetchone()[0]
    print(f"  {f}: {n}")

print("== player_game sanity ==")
print("  distinct games:", con.execute(f"SELECT count(DISTINCT game_id) FROM read_parquet('{O}/player_game.parquet')").fetchone()[0])
print("  null minutes rows:", con.execute(f"SELECT count(*) FROM read_parquet('{O}/player_game.parquet') WHERE minutes IS NULL").fetchone()[0])
print("  team minutes per game (should be 240 + 25/OT-period): min/max of per-team sums")
r = con.execute(f"""SELECT min(s), max(s) FROM (SELECT game_id, team_id, sum(minutes) s
  FROM read_parquet('{O}/player_game.parquet') GROUP BY 1,2)""").fetchone()
print("   ", r)
print("  total pts in player_game vs events points_scored (core games):")
a = con.execute(f"SELECT sum(pts) FROM read_parquet('{O}/player_game.parquet')").fetchone()[0]
b = con.execute(f"SELECT sum(points_scored) FROM {EV} e JOIN read_parquet('{NB}/games.parquet') g USING (game_id) WHERE g.split IN ('train','oos')").fetchone()[0]
print(f"    player_game={a}  events={b}  diff={a-b}")
print("  total ast credited:", con.execute(f"SELECT sum(ast) FROM read_parquet('{O}/player_game.parquet')").fetchone()[0])

print("== stint reconciliation ==")
a = con.execute(f"SELECT sum(n_poss) FROM read_parquet('{O}/lineup_stint.parquet')").fetchone()[0]
b = con.execute(f"SELECT count(*) FROM {PO} p JOIN read_parquet('{NB}/games.parquet') g USING (game_id) WHERE g.split IN ('train','oos')").fetchone()[0]
print(f"    stint poss sum={a}  source possessions={b}  diff={a-b}")
print("  stint pts check (home_pts+away_pts vs poss_points_exact):")
a = con.execute(f"SELECT sum(home_pts)+sum(away_pts) FROM read_parquet('{O}/lineup_stint.parquet')").fetchone()[0]
b = con.execute(f"SELECT sum(poss_points_exact) FROM {PO} p JOIN read_parquet('{NB}/games.parquet') g USING (game_id) WHERE g.split IN ('train','oos')").fetchone()[0]
print(f"    stints={a}  source={b}  diff={a-b}")

print("== period splits check vs events (period-end scores) ==")
# Q1 total from events: score at PERIOD_END period=1 per game; compare q1_total summed over the 2 team rows /1
r = con.execute(f"""
WITH evq AS (SELECT game_id, max(score_home + score_away) AS q1tot
             FROM {EV} WHERE period = 1 AND event_type = 'PERIOD_END' GROUP BY game_id),
     ps AS (SELECT game_id, max(q1_total) AS q1tot FROM read_parquet('{O}/period_splits.parquet') GROUP BY game_id)
SELECT count(*), sum(abs(evq.q1tot - ps.q1tot)), max(abs(evq.q1tot - ps.q1tot))
FROM evq JOIN ps USING (game_id)""").fetchone()
print("    games compared, sum|diff|, max|diff|:", r)

print("== jump ball ==")
print("  opening tips:", con.execute(f"SELECT count(*) FROM read_parquet('{O}/jump_ball_log.parquet') WHERE is_opening_tip").fetchone()[0])
print("  tip_to resolved share:", con.execute(f"SELECT avg(tip_to_resolved::int) FROM read_parquet('{O}/jump_ball_log.parquet')").fetchone()[0])
print("  total jump ball groups:", con.execute(f"SELECT count(*) FROM read_parquet('{O}/jump_ball_log.parquet')").fetchone()[0])

print("== hunting ==")
print("  rows:", con.execute(f"SELECT count(*) FROM read_parquet('{O}/hunting_inputs.parquet')").fetchone()[0])
for r in con.execute(f"SELECT game_id, player_name, pts_in, reb_in, ast_in, pts_final, reb_final, ast_final FROM read_parquet('{O}/hunting_inputs.parquet') ORDER BY pts_in DESC LIMIT 5").fetchall():
    print("   ", r)

print("== 3-game spot check: player_game team pts vs games.parquet finals ==")
for gid in [22200001, 22300555, 42400101]:
    rows = con.execute(f"""SELECT pg.team_id, sum(pg.pts) AS ppts, g.final_home, g.final_away, g.home_team_id
      FROM read_parquet('{O}/player_game.parquet') pg JOIN read_parquet('{NB}/games.parquet') g USING (game_id)
      WHERE pg.game_id = {gid} GROUP BY ALL""").fetchall()
    ev = con.execute(f"SELECT sum(points_scored) FROM {EV} WHERE game_id={gid}").fetchone()[0]
    print(f"  game {gid}: player_game by team={rows}  events total pts={ev}")

print("== CBB reconciliation ==")
n = con.execute(f"SELECT count(*) FROM read_parquet('{O}/cbb_team_game.parquet')").fetchone()[0]
print("  cbb_team_game rows:", n)
r = con.execute(f"""SELECT sum(poss_pbp), sum(pts_pbp), sum(points), sum(pts_pbp - points)
  FROM read_parquet('{O}/cbb_team_game.parquet')""").fetchone()
print("  sum poss_pbp, pts_pbp, box points, pts diff:", r)
b = con.execute(f"SELECT count(*), sum(points) FROM read_parquet('{CB}/possessions/*/data.parquet', hive_partitioning=true)").fetchone()
print("  source possessions rows/points:", b)
r = con.execute(f"SELECT count(*) FROM read_parquet('{O}/cbb_team_game.parquet') WHERE poss_pbp IS NULL").fetchone()[0]
print("  team-games with no PBP possession match:", r)
