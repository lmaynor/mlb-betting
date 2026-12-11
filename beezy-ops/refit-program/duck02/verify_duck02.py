"""DUCK-02 fresh-session verification: reload outputs only, check invariants."""
import duckdb

con = duckdb.connect()
con.execute("SET memory_limit='1.2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='/home/hatch/workspace/tmp-duck02'")

OUT = '/home/hatch/workspace/beezy/refit-program/duck02'
NB = '/home/hatch/workspace/beezy/live-sniper-signals/nba/data'
PG = f"read_parquet('{OUT}/player_game_repaired.parquet')"
ST = f"read_parquet('{OUT}/lineup_stint_repaired.parquet')"
RL = f"read_parquet('{OUT}/repair_log.parquet')"
QZ = f"read_parquet('{OUT}/quarantine.parquet')"
GM = f"read_parquet('{NB}/games.parquet')"
EV = f"read_parquet('{NB}/events/*/*/data.parquet', hive_partitioning=true, union_by_name=true)"
BX = "read_csv_auto('/home/hatch/workspace/beezy/nba05-work/player_boxscores_master.csv')"

def show(title, sql):
    print(f"\n== {title} ==")
    for r in con.execute(sql).fetchall():
        print("  ", r)

print("== 1. points reconciliation (must be EXACT 1,199,926) ==")
print("   player_game pts:", con.execute(f"SELECT sum(pts) FROM {PG}").fetchone()[0])
print("   source events pts:", con.execute(
    f"SELECT sum(points_scored) FROM {EV} WHERE game_id IN (SELECT game_id FROM {GM} WHERE split IN ('train','oos'))").fetchone()[0])

show("2. stint possessions (must be EXACT 1,045,567) and points",
     f"SELECT sum(n_poss), sum(home_pts) + sum(away_pts) FROM {ST}")
print("   NOTE: stint home_pts/away_pts are NULL (not 0) when a stint has no")
print("   possessions for that side -- inherited from DUCK-01's convention.")

show("3. repaired player_game row count and NULL minutes rows",
     f"SELECT count(*), count(*) FILTER (WHERE minutes IS NULL) FROM {PG}")

show("4. team-minute deviation vs official (repaired possession-clock minutes)",
     f"""WITH g AS (SELECT game_id, n_periods FROM {GM} WHERE split IN ('train','oos')),
         t AS (SELECT p.game_id, p.is_home, sum(p.minutes) AS mins FROM {PG} p GROUP BY ALL)
         SELECT count(*) AS team_games,
                round(avg(abs(t.mins - (240 + 25 * (g.n_periods - 4)))), 3) AS mean_abs_dev,
                round(quantile_cont(abs(t.mins - (240 + 25 * (g.n_periods - 4))), 0.5), 3) AS p50,
                round(quantile_cont(abs(t.mins - (240 + 25 * (g.n_periods - 4))), 0.95), 3) AS p95,
                round(max(abs(t.mins - (240 + 25 * (g.n_periods - 4)))), 2) AS max_dev,
                count(*) FILTER (WHERE abs(t.mins - (240 + 25 * (g.n_periods - 4))) <= 1.0) AS within_1min,
                count(*) FILTER (WHERE abs(t.mins - (240 + 25 * (g.n_periods - 4))) < 0.01) AS exact
         FROM t JOIN g USING (game_id)""")

show("5. worst game 22300835 before/after",
     f"""SELECT game_id, route, round(stored_total_before, 1) AS stored_s,
                round(recomputed_total, 1) AS recomputed_s,
                official_seconds, round(scale_factor, 4) AS scale, n_stray_events_dropped
         FROM {RL} WHERE game_id = 22300835""")
show("   22300835 repaired team minutes (official = 240 each)",
     f"SELECT is_home, round(sum(minutes), 2) FROM {PG} WHERE game_id = 22300835 GROUP BY ALL ORDER BY 1")
show("   22300835 top player minutes (repaired poss-clock vs official box)",
     f"""SELECT player_name, round(minutes, 2) AS poss_clock, minutes_official
         FROM {PG} WHERE game_id = 22300835 ORDER BY minutes DESC LIMIT 4""")

show("6. repair routes and scale-factor distribution",
     f"""SELECT route, count(*), round(min(scale_factor), 4), round(max(scale_factor), 4),
                sum(n_stray_events_dropped)
         FROM {RL} GROUP BY ALL""")
show("   quarantine rows", f"SELECT count(*) FROM {QZ}")

show("7. assists totals: DUCK-01 recovered 261,545 of 274,538 description credits",
     f"SELECT round(sum(ast), 0) FROM {PG}")
show("   per-rule recovery (game level)",
     f"""SELECT sum(ast_recovered_unique_base) AS norm_rule, sum(ast_recovered_disambiguator) AS disambig_rule,
                sum(ast_recovered_on_floor) AS floor_rule, sum(ast_recovered_only_played) AS game_rule,
                sum(ast_still_dropped) AS still_dropped FROM {RL}""")

show("8. games outside DUCK-01's stored band (2,700-3,400s), OT-adjusted check",
     f"""SELECT count(*) FILTER (WHERE stored_total_before < 2700 OR stored_total_before > 3400) AS raw_band_all,
                count(*) FILTER (WHERE (n_periods = 4 AND (stored_total_before < 2700 OR stored_total_before > 3400))
                                  OR (n_periods > 4 AND abs(stored_total_before - official_seconds) > 0.1 * official_seconds)) AS ot_adjusted
         FROM {RL}""")

print("\n== 9. box-score coverage (owner clarification) ==")
show("   exposure_source distribution over 112,345 player-games",
     f"SELECT exposure_source, count(*) FROM {PG} GROUP BY ALL ORDER BY 2 DESC")
show("   player-games with official minutes, by played flag",
     f"""SELECT played_official, count(*) FROM {PG}
         WHERE minutes_official IS NOT NULL GROUP BY ALL ORDER BY 1""")
show("   official team-minute sums sanity (should be ~240 + 25 per OT period)",
     f"""WITH t AS (SELECT p.game_id, p.is_home, sum(p.minutes_official) AS mins
                    FROM {PG} p WHERE p.minutes_official IS NOT NULL GROUP BY ALL)
         SELECT count(*) AS team_games_with_official,
                round(min(mins), 1) AS min_sum, round(max(mins), 1) AS max_sum,
                count(*) FILTER (WHERE mins BETWEEN 235 AND 305) AS plausible
         FROM t""")

ABBR = """CASE team_abbr WHEN 'SA' THEN 'SAS' WHEN 'NO' THEN 'NOP' WHEN 'GS' THEN 'GSW'
          WHEN 'NY' THEN 'NYK' WHEN 'PHO' THEN 'PHX' ELSE team_abbr END"""
con.execute(f"""
CREATE OR REPLACE TEMP TABLE bxg AS
WITH s AS (
  SELECT game_id AS bx_game, any_value(date) AS bx_date,
         max(CASE WHEN is_home THEN {ABBR} END) AS home_abbr,
         max(CASE WHEN NOT is_home THEN {ABBR} END) AS away_abbr,
         sum(points) FILTER (WHERE is_home) AS home_pts,
         sum(points) FILTER (WHERE NOT is_home) AS away_pts,
         any_value(season_type) AS season_type
  FROM {BX} GROUP BY game_id
),
cand AS (
  SELECT s.bx_game, g.game_id AS our_game_id,
         abs(CAST(g.game_date AS DATE) - s.bx_date) AS date_diff
  FROM s JOIN (SELECT * FROM {GM} WHERE split IN ('train','oos')) g
    ON g.home_tricode = s.home_abbr AND g.away_tricode = s.away_abbr
   AND abs(CAST(g.game_date AS DATE) - s.bx_date) <= 1
  WHERE s.season_type IN ('Regular Season','Playoffs')
    AND s.home_pts = g.final_home_score AND s.away_pts = g.final_away_score
)
SELECT bx_game, our_game_id FROM (
  SELECT *, row_number() OVER (PARTITION BY bx_game ORDER BY date_diff) AS rn_bx,
            row_number() OVER (PARTITION BY our_game_id ORDER BY date_diff) AS rn_our
  FROM cand) WHERE rn_bx = 1 AND rn_our = 1
""")
show("   master played rows inside bridged games, and how many our archive carries",
     f"""WITH m AS (SELECT count(*) AS master_played
                    FROM {BX} b JOIN bxg ON bxg.bx_game = b.game_id WHERE b.played),
              o AS (SELECT count(*) AS ours_with_official FROM {PG} WHERE minutes_official IS NOT NULL)
         SELECT master_played, ours_with_official, master_played - ours_with_official AS master_rows_not_carried
         FROM m, o""")

print("\n== 10. assists validation vs official box totals ==")
show("   per player-game agreement (rows with official assists)",
     f"""SELECT count(*) AS n,
                count(*) FILTER (WHERE ast = ast_official) AS exact,
                round(avg(abs(ast - ast_official)), 3) AS mean_abs_diff,
                round(max(abs(ast - ast_official)), 1) AS max_abs_diff,
                round(sum(ast), 0) AS recon_total, round(sum(ast_official), 0) AS official_total
         FROM {PG} WHERE ast_official IS NOT NULL""")
show("   game level: (official - reconstructed) vs still-dropped credits",
     f"""WITH pg AS (SELECT game_id, sum(ast_official) - sum(ast) AS diff
                     FROM {PG} WHERE ast_official IS NOT NULL GROUP BY ALL)
         SELECT count(*) AS games,
                count(*) FILTER (WHERE pg.diff = r.ast_still_dropped) AS diff_equals_still_dropped,
                round(avg(pg.diff - r.ast_still_dropped), 3) AS mean_residual,
                round(max(abs(pg.diff - r.ast_still_dropped)), 1) AS max_abs_residual
         FROM pg JOIN {RL} r USING (game_id)""")

print("\n== 11. box divergence cross-check on the duration defect ==")
show("   divergence distribution (DUCK-01 poss-clock team minutes vs official)",
     f"""SELECT count(*) AS games,
                round(quantile_cont(box_divergence_orig_max_pct, 0.5), 3) AS p50,
                round(quantile_cont(box_divergence_orig_max_pct, 0.95), 3) AS p95,
                round(max(box_divergence_orig_max_pct), 2) AS max_div,
                count(*) FILTER (WHERE box_divergence_flag) AS flagged_gt3pct
         FROM {RL}""")
show("   stored-band games (raw 2,700-3,400s) that are also extreme box divergence (>25%)",
     f"""SELECT count(*) FROM {RL}
         WHERE (stored_total_before < 2700 OR stored_total_before > 3400)
           AND box_divergence_orig_max_pct > 0.25""")
show("   games NOT in the stored band whose poss-clock minutes EXCEED official by >10% on a side",
     f"""WITH t AS (SELECT p.game_id,
                          sum(p.seconds_on_floor_orig) FILTER (WHERE p.is_home) / 60.0 AS orig_home,
                          sum(p.minutes_official) FILTER (WHERE p.is_home) AS off_home,
                          sum(p.seconds_on_floor_orig) FILTER (WHERE NOT p.is_home) / 60.0 AS orig_away,
                          sum(p.minutes_official) FILTER (WHERE NOT p.is_home) AS off_away
                   FROM {PG} p GROUP BY ALL)
         SELECT count(*) FROM t JOIN {RL} r USING (game_id)
         WHERE r.stored_total_before BETWEEN 2700 AND 3400
           AND (t.orig_home > 1.10 * t.off_home OR t.orig_away > 1.10 * t.off_away)""")
